"""go2rtc source and playback URLs for one Droprcam."""

from urllib.parse import urlparse

# Home Assistant 2026.12 managed go2rtc endpoints. Keep both here so
# loading the HD profile never installs the optional server's dependencies.
MANAGED_API_URL = "http://localhost:11984/"
MANAGED_RTSP_BASE = "rtsp://127.0.0.1:18554"
EXTERNAL_RTSP_PORT = 8554


def camera_stream_url(ip_address: str) -> str:
    """Return the camera's own video-only RTSP URL."""
    return f"rtsp://{ip_address}/stream1"


def producer_url(ip_address: str, custom_url: str | None) -> str:
    """Return the source go2rtc should pull.

    A blank value re-encodes the camera. The stock LIVE555 server drops
    H.264 frame boundaries, and its timestamps jump, so copying the
    bitstream makes Home Assistant wait on the clock while VLC still
    shows frames as they arrive. ``#async`` makes go2rtc stamp those
    frames with the wall clock. The encoder also stops the picture at
    y=896 and smears the rest of the 1080-high frame. Two ``#raw``
    values become ffmpeg's ``-vf`` and ``crop=1920:896:0:0`` arguments.
    One value would need a space, and a space in this source is split
    before ffmpeg sees it. A custom value is used as the producer
    unchanged, so an existing ffmpeg source or an already clean
    restream is not transcoded a second time.
    """
    custom = (custom_url or "").strip()
    if custom:
        return custom
    return (
        f"ffmpeg:{camera_stream_url(ip_address)}"
        "#video=h264#async#raw=-vf#raw=crop=1920:896:0:0"
    )


def source_stream_name(entry_id: str) -> str:
    """Return the go2rtc stream name that owns the camera session.

    This must not be the name the WebRTC provider derives from the
    entity. That provider registers its own stream and would replace
    this producer.
    """
    return f"droprcam_{entry_id}_src"


def playback_rtsp_url(api_url: str, stream_name: str, *, managed_api_url: str = MANAGED_API_URL) -> str:
    """Return an RTSP URL PyAV and the WebRTC provider can both open.

    The managed server always publishes RTSP on 127.0.0.1:18554. An
    external go2rtc is assumed to use its default RTSP port on the
    same host as its API.
    """
    api = urlparse(api_url)
    managed = urlparse(managed_api_url)
    if api.hostname == managed.hostname and api.port == managed.port:
        return f"{MANAGED_RTSP_BASE}/{stream_name}"
    if not api.hostname:
        raise ValueError("go2rtc API URL has no host")
    host = f"[{api.hostname}]" if ":" in api.hostname else api.hostname
    return f"rtsp://{host}:{EXTERNAL_RTSP_PORT}/{stream_name}"
