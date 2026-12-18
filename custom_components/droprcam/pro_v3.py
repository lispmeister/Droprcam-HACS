"""Dropcam Pro v3 playback through Home Assistant's go2rtc.

Used only when the config entry selects the Dropcam Pro v3 model.
"""

import asyncio
from datetime import datetime, timedelta
import logging

from aiohttp import ClientError, ClientSession
from go2rtc_client import Go2RtcRestClient
from go2rtc_client.exceptions import Go2RtcClientError
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import async_track_time_interval
from yarl import URL

from . import PLATFORMS
from .const import (
    DOMAIN,
    GO2RTC_DOMAIN,
    DroprcamConfigEntry,
    DroprcamData,
)
from .stream import playback_rtsp_url, producer_url, source_stream_name

_LOGGER = logging.getLogger(__name__)
_STREAM_ERRORS = (ClientError, Go2RtcClientError, TimeoutError, ValueError)


def _go2rtc_connection(hass: HomeAssistant) -> tuple[str, ClientSession]:
    """Return the API URL and session for the running go2rtc server.

    Home Assistant stores this on the go2rtc integration. The session
    already carries the managed server's credentials.
    """
    config = hass.data.get(GO2RTC_DOMAIN)
    url = getattr(config, "url", None)
    session = getattr(config, "session", None)
    if not isinstance(url, str) or not isinstance(session, ClientSession):
        raise ConfigEntryNotReady(
            "go2rtc is not running. Home Assistant starts it from "
            "default_config on Home Assistant OS and Container. Other "
            "installs need a go2rtc URL in configuration.yaml"
        )
    return url, session


async def _async_register_stream(
    client: Go2RtcRestClient, stream_name: str, source: str
) -> None:
    """Register the camera producer. PUT replaces an existing name."""
    try:
        async with asyncio.timeout(10):
            await client.streams.add(stream_name, source)
    except _STREAM_ERRORS as err:
        # HTTP exceptions may include the whole source URL, including credentials.
        _LOGGER.debug("Stream registration failed (%s)", type(err).__name__)
        raise ConfigEntryNotReady(
            "Could not register the camera stream with go2rtc"
        ) from None


async def async_ensure_stream(data: DroprcamData) -> bool:
    """Restore a missing producer without replacing a working stream."""
    if data.closed or not data.source:
        return False
    try:
        async with asyncio.timeout(10), data.lock:
            if data.closed:
                return False
            client = Go2RtcRestClient(data.session, data.api_url)
            streams = await client.streams.list()
            if data.closed:
                return False
            if data.go2rtc_stream not in streams:
                await client.streams.add(data.go2rtc_stream, data.source)
            return True
    except _STREAM_ERRORS as err:
        _LOGGER.debug("Stream check failed (%s)", type(err).__name__)
        return False


async def async_snapshot(data: DroprcamData, *size: int | None) -> bytes | None:
    """Retry once after checking for a server restart."""
    client = Go2RtcRestClient(data.session, data.api_url)
    for attempt in range(2):
        if data.closed:
            return None
        try:
            return await client.get_jpeg_snapshot(data.go2rtc_stream, *size)
        except _STREAM_ERRORS as err:
            _LOGGER.debug("Snapshot failed (%s)", type(err).__name__)
            if attempt or not await async_ensure_stream(data):
                break
    return None


async def async_remove_stream(data: DroprcamData) -> bool:
    """Finish all attempts before reload can reuse the same stream name."""
    if data.cancel_check:
        data.cancel_check()
        data.cancel_check = None
    data.closed = True
    async with data.lock:
        # A later unload callback can refer to an old runtime after the same
        # producer name has been registered again. Cache even a failed result.
        if data.deleted is not None:
            return data.deleted
        data.deleted = False
        url = URL(data.api_url).with_path("/api/streams")
        for delay in (0, 0.25, 0.75):
            if delay:
                await asyncio.sleep(delay)
            if data.session.closed is True:
                reason = "HTTP session closed"
                break
            try:
                async with data.session.delete(
                    url, params={"src": data.go2rtc_stream}, timeout=3
                ) as resp:
                    if 200 <= resp.status < 300 or resp.status == 404:
                        data.deleted = True
                        return True
                    reason = f"HTTP {resp.status}"
                    if resp.status < 500 and resp.status not in (408, 429):
                        break
            except _STREAM_ERRORS as err:
                reason = type(err).__name__
            except RuntimeError:
                # The managed session can close between attempts during HA stop.
                if data.session.closed is not True:
                    raise
                reason = "HTTP session closed"
                break
        _LOGGER.error("go2rtc stream %s may still be registered (%s)", data.go2rtc_stream, reason)
        return False


async def async_release_pro_v3(hass: HomeAssistant, data: DroprcamData) -> None:
    """An unavailable remote server must not strand HA in FAILED_UNLOAD."""
    if not await async_remove_stream(data):
        ir.async_create_issue(
            hass, DOMAIN, data.go2rtc_stream,
            is_fixable=False, severity=ir.IssueSeverity.WARNING,
            translation_key="stream_cleanup",
            translation_placeholders={"stream": data.go2rtc_stream},
        )


async def async_setup_pro_v3(
    hass: HomeAssistant, entry: DroprcamConfigEntry, ip_address: str, custom_url: str
) -> None:
    """Set up Droprcam from a config entry."""
    source = producer_url(ip_address, custom_url)
    stream_name = source_stream_name(entry.entry_id)
    api_url, session = _go2rtc_connection(hass)
    try:
        playback = playback_rtsp_url(api_url, stream_name)
    except ValueError:
        raise ConfigEntryNotReady("go2rtc API URL has no host") from None

    data = DroprcamData(
        ip_address=ip_address,
        stream_source=playback,
        go2rtc_stream=stream_name,
        api_url=api_url,
        session=session,
        source=source,
    )

    async def check_stream(_now: datetime) -> None:
        # Cached playback URLs and active recordings may never call stream_source.
        await async_ensure_stream(data)

    # A timed-out or cancelled PUT may already have registered this entry's
    # producer. Reconcile it before HA can reload with the same stream name.
    try:
        await _async_register_stream(
            Go2RtcRestClient(session, api_url), stream_name, source
        )
        ir.async_delete_issue(hass, DOMAIN, stream_name)
        entry.runtime_data = data
        data.cancel_check = async_track_time_interval(
            hass, check_stream, timedelta(seconds=30)
        )
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except BaseException:
        if getattr(entry, "runtime_data", None) is data:
            object.__delattr__(entry, "runtime_data")
        await async_release_pro_v3(hass, data)
        raise
