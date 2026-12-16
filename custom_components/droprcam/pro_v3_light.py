"""Light platform for Droprcam."""

import asyncio
import logging

import aiohttp
from go2rtc_client import Go2RtcRestClient
from go2rtc_client.exceptions import Go2RtcClientError

from homeassistant.components.light import ATTR_EFFECT, ColorMode, LightEntity, LightEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DEFAULT_HTTP_PORT, DOMAIN, DroprcamConfigEntry, DroprcamData

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DroprcamConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Droprcam light from a config entry."""
    led = DroprcamStatusLED(entry.entry_id, entry.runtime_data, async_get_clientsession(hass))
    async_add_entities([led], update_before_add=True)


class DroprcamStatusLED(LightEntity):
    """Representation of a Droprcam Status LED."""

    def __init__(self, entry_id: str, data: DroprcamData, session: aiohttp.ClientSession) -> None:
        """Initialize the light."""
        self._ip_address = data.ip_address
        self._session = session
        self._go2rtc = Go2RtcRestClient(data.session, data.api_url)
        self._stream_name = data.go2rtc_stream
        self._waiting_for_feed = True
        self._command_lock = asyncio.Lock()
        self._attr_unique_id = f"{entry_id}_status_led"
        self._attr_name = "Droprcam Status LED"
        self._is_on = False
        self._attr_supported_color_modes = {ColorMode.ONOFF}
        self._attr_color_mode = ColorMode.ONOFF
        self._attr_supported_features = LightEntityFeature.EFFECT
        self._attr_effect_list = ["blue", "yellow", "red"]
        self._attr_effect = "blue"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)},
            name=f"Droprcam ({self._ip_address})",
            manufacturer="Droprcam",
        )

    @property
    def is_on(self) -> bool:
        """Return true if light is on."""
        return self._is_on

    async def async_update(self) -> None:
        """Turn blue once a snapshot proves the configured feed is available."""
        if not self._waiting_for_feed:
            return
        try:
            frame = await self._go2rtc.get_jpeg_snapshot(self._stream_name)
        except (aiohttp.ClientError, Go2RtcClientError, TimeoutError) as err:
            _LOGGER.debug("Waiting for camera feed: %s", err)
            return
        if not frame.startswith(b"\xff\xd8"):
            return

        async with self._command_lock:
            # A manual command may have arrived while go2rtc was opening the feed.
            if self._waiting_for_feed and await self._async_set_color("blue"):
                self._waiting_for_feed = False

    async def _async_set_color(self, color: str) -> bool:
        url = f"http://{self._ip_address}:{DEFAULT_HTTP_PORT}/led/{color}"
        try:
            async with self._session.get(url, timeout=aiohttp.ClientTimeout(total=5)) as response:
                if response.status != 200:
                    _LOGGER.warning("Setting status LED to %s returned HTTP %s", color, response.status)
                    return False
        except (aiohttp.ClientError, TimeoutError) as err:
            _LOGGER.warning("Could not set status LED to %s: %s", color, err)
            return False
        self._is_on = color != "off"
        if self._is_on:
            self._attr_effect = color
        return True

    async def _async_manual_color(self, color: str) -> None:
        self._waiting_for_feed = False
        async with self._command_lock:
            if await self._async_set_color(color):
                self.async_write_ha_state()

    async def async_turn_on(self, **kwargs) -> None:
        """Turn the light on with the selected effect."""
        await self._async_manual_color(kwargs.get(ATTR_EFFECT, self._attr_effect))

    async def async_turn_off(self, **kwargs) -> None:
        """Turn the light off until the next manual turn-on or integration load."""
        await self._async_manual_color("off")
