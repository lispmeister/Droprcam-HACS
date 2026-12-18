"""Constants for the Droprcam integration."""

from asyncio import Lock
from collections.abc import Callable
from dataclasses import dataclass, field

from aiohttp import ClientSession
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import MAJOR_VERSION, MINOR_VERSION

DOMAIN = "droprcam"

CONF_IP_ADDRESS = "ip_address"
CONF_RTSP_URL = "rtsp_url"
DEFAULT_HTTP_PORT = 8080
DEFAULT_RTSP_PORT = 554

# Camera model. Entries without this option, including every entry created
# before it existed, use the upstream Dropcam HD behavior.
CONF_MODEL = "model"
MODEL_HD = "hd"
MODEL_PRO_V3 = "pro_v3"
GO2RTC_DOMAIN = "go2rtc"
PRO_SUPPORTED = (MAJOR_VERSION, MINOR_VERSION) >= (2026, 12)


def is_pro_v3(entry: ConfigEntry) -> bool:
    """Return True when the entry selects the Dropcam Pro v3 model."""
    model = entry.options.get(CONF_MODEL, entry.data.get(CONF_MODEL, MODEL_HD))
    return model == MODEL_PRO_V3


@dataclass(slots=True)
class DroprcamData:
    """Runtime data for one configured Pro v3 camera."""

    ip_address: str
    # RTSP URL Home Assistant plays. This is the go2rtc restream.
    stream_source: str
    # go2rtc stream that pulls and re-encodes the camera.
    go2rtc_stream: str
    api_url: str = field(repr=False)
    session: ClientSession = field(repr=False)
    source: str = field(default="", repr=False)
    lock: Lock = field(default_factory=Lock)
    cancel_check: Callable[[], None] | None = None
    closed: bool = False
    # None until cleanup starts. Only the original unload may delete this name.
    deleted: bool | None = None


DroprcamConfigEntry = ConfigEntry
