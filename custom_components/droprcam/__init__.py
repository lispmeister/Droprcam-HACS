"""The Droprcam component."""
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import DOMAIN, CONF_IP_ADDRESS, CONF_RTSP_URL, is_pro_v3

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.CAMERA, Platform.SWITCH, Platform.LIGHT]

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Droprcam from a config entry."""
    if is_pro_v3(entry):
        from .pro_v3 import async_setup_pro_v3

        await async_setup_pro_v3(hass, entry)
        return True

    hass.data.setdefault(DOMAIN, {})
    
    ip_address = entry.data[CONF_IP_ADDRESS]
    rtsp_url = entry.options.get(CONF_RTSP_URL, entry.data.get(CONF_RTSP_URL))
    if not rtsp_url:
        rtsp_url = f"rtsp://{ip_address}/stream1"

    _LOGGER.debug(f"Setting up Droprcam with IP: {ip_address}")

    # For this simple integration, we don't have a complex client connection to establish
    # at the component level, so we just pass the IP down to the platforms.
    hass.data[DOMAIN][entry.entry_id] = {
        "ip_address": ip_address,
        "rtsp_url": rtsp_url,
    }

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    
    entry.async_on_unload(entry.add_update_listener(async_update_options))

    return True

async def async_update_options(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Update options."""
    await hass.config_entries.async_reload(entry.entry_id)

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    if is_pro_v3(entry):
        from .pro_v3 import async_unload_pro_v3

        await async_unload_pro_v3(hass, entry)
        return True

    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id)

    return unload_ok
