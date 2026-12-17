"""Camera platform for Droprcam."""

import logging

from aiohttp import ClientError
from go2rtc_client import Go2RtcRestClient
from go2rtc_client.exceptions import Go2RtcClientError
from homeassistant.components.camera import Camera, CameraEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, DroprcamConfigEntry

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DroprcamConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Droprcam camera from a config entry."""
    async_add_entities([DroprcamCamera(entry)])


class DroprcamCamera(Camera):
    """Representation of a Droprcam camera."""

    _attr_supported_features = CameraEntityFeature.STREAM

    def __init__(self, entry: DroprcamConfigEntry) -> None:
        """Initialize the camera."""
        super().__init__()
        self._entry = entry
        data = entry.runtime_data
        self._attr_unique_id = f"{entry.entry_id}_camera"
        self._attr_name = "Droprcam"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=f"Droprcam ({data.ip_address})",
            manufacturer="Droprcam",
        )

    async def stream_source(self) -> str:
        """Return the go2rtc restream.

        Home Assistant's player, snapshots, and camera.record all open
        this URL. go2rtc is the only client of the camera.
        """
        return self._entry.runtime_data.stream_source

    async def async_camera_image(
        self, width: int | None = None, height: int | None = None
    ) -> bytes | None:
        """Return a JPEG from the re-encoded go2rtc stream."""
        data = self._entry.runtime_data
        client = Go2RtcRestClient(data.session, data.api_url)
        try:
            return await client.get_jpeg_snapshot(data.go2rtc_stream, width, height)
        except (ClientError, Go2RtcClientError, TimeoutError):
            _LOGGER.debug(
                "Could not grab a still from go2rtc stream %s",
                data.go2rtc_stream,
                exc_info=True,
            )
            return None
