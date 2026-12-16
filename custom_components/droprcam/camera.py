"""Camera platform for Droprcam."""
import logging

from homeassistant.components.camera import Camera
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.device_registry import DeviceInfo

from .const import DOMAIN, is_pro_v3

_LOGGER = logging.getLogger(__name__)

async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up the Droprcam camera from a config entry."""
    if is_pro_v3(entry):
        from .pro_v3_camera import async_setup_entry as async_setup_pro_v3

        await async_setup_pro_v3(hass, entry, async_add_entities)
        return

    ip_address = hass.data[DOMAIN][entry.entry_id]["ip_address"]
    rtsp_url = hass.data[DOMAIN][entry.entry_id]["rtsp_url"]
    
    async_add_entities([DroprcamCamera(entry.entry_id, ip_address, rtsp_url)])

class DroprcamCamera(Camera):
    """Representation of a Droprcam Camera."""

    def __init__(self, entry_id: str, ip_address: str, rtsp_url: str) -> None:
        """Initialize the camera."""
        super().__init__()
        self._ip_address = ip_address
        self._attr_unique_id = f"{entry_id}_camera"
        self._attr_name = "Droprcam"
        # Provide the RTSP stream directly
        self._stream_source = rtsp_url
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)},
            name=f"Droprcam ({ip_address})",
            manufacturer="Droprcam",
        )

    @property
    def supported_features(self) -> int:
        """Return supported features."""
        try:
            from homeassistant.components.camera import CameraEntityFeature
            return CameraEntityFeature.STREAM
        except ImportError:
            # Fallback for older HA versions
            from homeassistant.components.camera import SUPPORT_STREAM
            return SUPPORT_STREAM

    async def stream_source(self) -> str:
        """Return the source of the stream."""
        return self._stream_source
