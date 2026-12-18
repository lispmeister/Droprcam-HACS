"""Camera platform for Droprcam."""

from homeassistant.components.camera import CameraEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .camera import ManagedCamera
from .const import DOMAIN, DroprcamConfigEntry
from .pro_v3 import async_ensure_stream, async_snapshot


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DroprcamConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Droprcam camera from a config entry."""
    async_add_entities([DroprcamCamera(entry)])


class DroprcamCamera(ManagedCamera):
    """Representation of a Droprcam camera."""

    _attr_supported_features = CameraEntityFeature.STREAM

    def __init__(self, entry: DroprcamConfigEntry) -> None:
        """Initialize the camera."""
        super().__init__()
        self._data = data = entry.runtime_data
        self._attr_unique_id = f"{entry.entry_id}_camera"
        self._attr_name = "Droprcam"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=f"Droprcam ({data.ip_address})",
            manufacturer="Droprcam",
        )

    async def stream_source(self) -> str | None:
        """Return the go2rtc restream.

        Home Assistant's player, snapshots, and camera.record all open
        this URL. go2rtc is the only client of the camera.
        """
        if self._removing or self._data.closed:
            return None
        await async_ensure_stream(self._data)
        return None if self._removing or self._data.closed else self._data.stream_source

    async def async_camera_image(
        self, width: int | None = None, height: int | None = None
    ) -> bytes | None:
        """Return a JPEG from the re-encoded go2rtc stream."""
        return await async_snapshot(self._data, width, height)
