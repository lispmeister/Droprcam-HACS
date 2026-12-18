"""Light platform for Droprcam."""

import asyncio
import logging

import aiohttp

from homeassistant.components.light import ATTR_EFFECT, ColorMode, LightEntity, LightEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, DroprcamConfigEntry, DroprcamData
from .controls import async_send_control
from .pro_v3 import async_snapshot

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DroprcamConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Droprcam light from a config entry."""
    led = DroprcamStatusLED(entry.entry_id, entry.runtime_data, async_get_clientsession(hass))
    async_add_entities([led])


class DroprcamStatusLED(LightEntity):
    """Representation of a Droprcam Status LED."""

    def __init__(self, entry_id: str, data: DroprcamData, session: aiohttp.ClientSession) -> None:
        """Initialize the light."""
        self._ip_address = data.ip_address
        self._session = session
        self._data = data
        self._removed = False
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

    async def async_added_to_hass(self) -> None:
        """Only probe after Home Assistant accepts this enabled entity."""
        await super().async_added_to_hass()
        await self.async_update()

    async def async_will_remove_from_hass(self) -> None:
        """Discard late snapshots and drain any command already on the wire."""
        self._removed = True
        self._waiting_for_feed = False
        async with self._command_lock:
            await super().async_will_remove_from_hass()

    async def async_update(self) -> None:
        """Turn blue once a snapshot proves the configured feed is available."""
        if not self._waiting_for_feed:
            return
        frame = await async_snapshot(self._data)
        if not frame or not frame.startswith(b"\xff\xd8"):
            return

        async with self._command_lock:
            # A manual command may have arrived while go2rtc was opening the feed.
            if not self._waiting_for_feed or self._removed or self._data.closed:
                return
            try:
                await self._async_set_color("blue")
            except HomeAssistantError as err:
                _LOGGER.warning("Automatic LED update failed: %s", err)
                return
            self._waiting_for_feed = False

    async def _async_set_color(self, color: str) -> None:
        if self._removed or self._data.closed:
            raise HomeAssistantError("Camera is no longer available")
        await async_send_control(self._session, self._ip_address, f"led/{color}")
        self._is_on = color != "off"
        if self._is_on:
            self._attr_effect = color

    async def _async_manual_color(self, color: str) -> None:
        self._waiting_for_feed = False
        async with self._command_lock:
            await self._async_set_color(color)
            if not self._removed:
                self.async_write_ha_state()

    async def async_turn_on(self, **kwargs) -> None:
        """Turn the light on with the selected effect."""
        color = kwargs.get(ATTR_EFFECT, self._attr_effect)
        if color not in self._attr_effect_list:
            raise HomeAssistantError("Dropcam Pro v3 supports blue, yellow and red")
        await self._async_manual_color(color)

    async def async_turn_off(self, **kwargs) -> None:
        """Turn the light off until the next manual turn-on or integration load."""
        await self._async_manual_color("off")
