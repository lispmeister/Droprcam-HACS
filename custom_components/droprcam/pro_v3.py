"""Dropcam Pro v3 playback through Home Assistant's go2rtc.

Used only when the config entry selects the Dropcam Pro v3 model.
"""

import logging

from aiohttp import ClientError, ClientSession
from go2rtc_client import Go2RtcRestClient
from go2rtc_client.exceptions import Go2RtcClientError
from homeassistant.components.go2rtc.const import HA_MANAGED_URL
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError, ConfigEntryNotReady
from yarl import URL

from .const import (
    CONF_IP_ADDRESS,
    CONF_RTSP_URL,
    GO2RTC_DOMAIN,
    DroprcamConfigEntry,
    DroprcamData,
)
from .stream import playback_rtsp_url, producer_url, source_stream_name

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.CAMERA, Platform.SWITCH, Platform.LIGHT]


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
        await client.streams.add(stream_name, source)
    except (ClientError, Go2RtcClientError) as err:
        _LOGGER.debug("go2rtc rejected stream %s", stream_name, exc_info=True)
        raise ConfigEntryNotReady(
            "Could not register the camera stream with go2rtc"
        ) from err


async def _async_remove_stream(data: DroprcamData) -> None:
    """Drop the producer so the camera's single RTSP session is released."""
    url = URL(data.api_url).with_path("/api/streams")
    try:
        async with data.session.delete(url, params={"src": data.go2rtc_stream}) as resp:
            if resp.status >= 400 and resp.status != 404:
                body = await resp.text()
                _LOGGER.warning(
                    "Could not remove go2rtc stream %s: %s %s",
                    data.go2rtc_stream,
                    resp.status,
                    body,
                )
    except ClientError:
        _LOGGER.warning(
            "Could not remove go2rtc stream %s", data.go2rtc_stream, exc_info=True
        )


async def async_setup_pro_v3(hass: HomeAssistant, entry: DroprcamConfigEntry) -> None:
    """Set up Droprcam from a config entry."""
    ip_address = entry.data[CONF_IP_ADDRESS]
    custom_url = entry.options.get(CONF_RTSP_URL, entry.data.get(CONF_RTSP_URL))
    source = producer_url(ip_address, custom_url)
    stream_name = source_stream_name(entry.entry_id)
    api_url, session = _go2rtc_connection(hass)
    try:
        playback = playback_rtsp_url(
            api_url, stream_name, managed_api_url=HA_MANAGED_URL
        )
    except ValueError as err:
        raise ConfigEntryNotReady("go2rtc API URL has no host") from err

    await _async_register_stream(
        Go2RtcRestClient(session, api_url), stream_name, source
    )
    entry.runtime_data = DroprcamData(
        ip_address=ip_address,
        stream_source=playback,
        go2rtc_stream=stream_name,
        api_url=api_url,
        session=session,
    )
    _LOGGER.debug(
        "Droprcam %s plays %s from go2rtc stream %s",
        ip_address,
        playback,
        stream_name,
    )

    try:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except Exception:
        await _async_remove_stream(entry.runtime_data)
        raise


async def async_unload_pro_v3(hass: HomeAssistant, entry: DroprcamConfigEntry) -> None:
    """Unload a config entry and release the go2rtc producer."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if not unload_ok:
        raise ConfigEntryError("Failed to unload Droprcam")
    await _async_remove_stream(entry.runtime_data)
