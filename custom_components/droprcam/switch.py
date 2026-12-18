"""Switch platform for Droprcam."""
import aiohttp

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceInfo

from .const import DOMAIN, is_pro_v3
from .controls import async_send_control


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up the Droprcam switch from a config entry."""
    if is_pro_v3(entry):
        ip_address = entry.runtime_data.ip_address
    else:
        ip_address = hass.data[DOMAIN][entry.entry_id]["ip_address"]
    session = async_get_clientsession(hass)
    
    async_add_entities([DroprcamNightVisionSwitch(entry.entry_id, ip_address, session)])

class DroprcamNightVisionSwitch(SwitchEntity):
    """Representation of a Droprcam Night Vision Switch."""

    def __init__(self, entry_id: str, ip_address: str, session: aiohttp.ClientSession) -> None:
        """Initialize the switch."""
        self._ip_address = ip_address
        self._session = session
        self._attr_unique_id = f"{entry_id}_night_vision"
        self._attr_name = "Droprcam Night Vision"
        self._is_on: bool | None = None
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)},
            name=f"Droprcam ({ip_address})",
            manufacturer="Droprcam",
        )

    @property
    def is_on(self) -> bool | None:
        """State is unknown until the camera acknowledges a command."""
        return self._is_on

    async def async_turn_on(self, **kwargs) -> None:
        """Enable night vision."""
        await async_send_control(self._session, self._ip_address, "night_vision/on")
        self._is_on = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs) -> None:
        """Disable night vision."""
        await async_send_control(self._session, self._ip_address, "night_vision/off")
        self._is_on = False
        self.async_write_ha_state()
