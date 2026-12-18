"""Camera platform for Droprcam."""
import asyncio
from copy import copy
from importlib import import_module

from homeassistant.components.camera import Camera
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.device_registry import DeviceInfo

from .const import DOMAIN, is_pro_v3

class ManagedCamera(Camera):
    """Stop the previous profile's playback before another client connects."""

    def __init__(self) -> None:
        super().__init__()
        self._removing = False
        self._playback_lock = asyncio.Lock()
        self._offers: dict[str, asyncio.Task] = {}
        # HA detects native WebRTC by comparing the class method with Camera's.
        # Wrap only the bound method so HA still selects its normal provider.
        if hasattr(Camera, "async_handle_async_webrtc_offer"):
            self.async_handle_async_webrtc_offer = self._async_guarded_offer
        self.async_on_remove(self._begin_removal)

    def _begin_removal(self) -> None:
        """Cancel pending offers before HA unregisters the WebRTC provider."""
        self._removing = True
        for task in tuple(self._offers.values()):
            task.cancel()

    async def _async_guarded_offer(self, offer_sdp, session_id, send_message) -> None:
        if self._removing:
            return
        provider = self.webrtc_provider
        task = asyncio.create_task(
            super().async_handle_async_webrtc_offer(offer_sdp, session_id, send_message)
        )
        self._offers[session_id] = task
        try:
            await task
        except asyncio.CancelledError:
            if asyncio.current_task().cancelling():
                raise
        finally:
            self._offers.pop(session_id, None)
            if provider and (self._removing or task.cancelled()):
                provider.async_close_session(session_id)

    def close_webrtc_session(self, session_id: str) -> None:
        """A viewer can disconnect while its offer is still being processed."""
        if task := self._offers.get(session_id):
            task.cancel()
        super().close_webrtc_session(session_id)

    async def async_create_stream(self):
        """Never hand out a stream created while this entity was being removed."""
        async with self._playback_lock:
            if self._removing:
                return None
            stream = await super().async_create_stream()
            return None if self._removing else stream

    async def async_will_remove_from_hass(self) -> None:
        """Wait for pending HA preference and source lookups before stopping."""
        self._begin_removal()
        if self._offers:
            await asyncio.gather(*self._offers.values(), return_exceptions=True)
        async with self._playback_lock:
            await self._stop_playback()
        await super().async_will_remove_from_hass()

    async def _stop_playback(self) -> None:
        """Release even a preloaded HLS worker without changing saved preferences."""
        if self.stream is not None:
            stream = self.stream
            stream.set_update_callback(lambda: None)
            stream.dynamic_stream_settings = copy(stream.dynamic_stream_settings)
            stream.dynamic_stream_settings.preload_stream = False
            # Stream.stop clears the output map without waking a recorder
            # blocked in recv(). Removing the last provider also stops HA's worker.
            providers = list(stream.outputs().values())
            if providers:
                for provider in providers:
                    await stream.remove_provider(provider)
            else:
                await stream.stop()
            self.stream = None


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up the Droprcam camera from a config entry."""
    if is_pro_v3(entry):
        platform = await hass.async_add_executor_job(
            import_module, f"{__package__}.pro_v3_camera"
        )
        await platform.async_setup_entry(hass, entry, async_add_entities)
        return

    ip_address = hass.data[DOMAIN][entry.entry_id]["ip_address"]
    rtsp_url = hass.data[DOMAIN][entry.entry_id]["rtsp_url"]
    
    async_add_entities([DroprcamCamera(entry.entry_id, ip_address, rtsp_url)])

class DroprcamCamera(ManagedCamera):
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

    async def stream_source(self) -> str | None:
        """Return the source of the stream."""
        return None if self._removing else self._stream_source
