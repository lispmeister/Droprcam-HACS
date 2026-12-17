"""The Droprcam component."""

from importlib import import_module

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady

from .const import CONF_IP_ADDRESS, CONF_RTSP_URL, DOMAIN, GO2RTC_DOMAIN, DroprcamData, is_pro_v3

PLATFORMS = [Platform.CAMERA, Platform.SWITCH, Platform.LIGHT]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Droprcam from a config entry."""
    if is_pro_v3(entry):
        # The go2rtc integration provides its own optional client package.
        if not hass.data.get(GO2RTC_DOMAIN):
            raise ConfigEntryNotReady(
                "Dropcam Pro v3 needs the go2rtc integration running on "
                "Home Assistant 2026.12 or newer"
            )
        pro = await hass.async_add_executor_job(import_module, f"{__package__}.pro_v3")
        await pro.async_setup_pro_v3(hass, entry)
    else:
        ip_address = entry.data[CONF_IP_ADDRESS]
        rtsp_url = entry.options.get(CONF_RTSP_URL, entry.data.get(CONF_RTSP_URL))
        cameras = hass.data.setdefault(DOMAIN, {})
        cameras[entry.entry_id] = {
            "ip_address": ip_address,
            "rtsp_url": rtsp_url or f"rtsp://{ip_address}/stream1",
        }
        try:
            await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
        except Exception:
            cameras.pop(entry.entry_id, None)
            raise

    entry.async_on_unload(entry.add_update_listener(async_update_options))
    return True


async def async_update_options(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload either model when the camera source or model changes."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Release the resources of the loaded model, even after an options change."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False

    # Options already contain the new model when Home Assistant calls unload.
    data = getattr(entry, "runtime_data", None)
    if isinstance(data, DroprcamData):
        from .pro_v3 import async_remove_stream

        await async_remove_stream(data)
    else:
        hass.data[DOMAIN].pop(entry.entry_id)
    return True
