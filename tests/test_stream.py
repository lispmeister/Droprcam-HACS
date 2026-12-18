"""URL rules for the go2rtc producer and the playback restream.

Loads stream.py by path so the package __init__ is not imported.
That module imports Home Assistant, which is not installed here.
"""

import importlib.util
import unittest
from pathlib import Path

_STREAM_PATH = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "droprcam"
    / "stream.py"
)
_spec = importlib.util.spec_from_file_location("droprcam_stream_under_test", _STREAM_PATH)
if _spec is None or _spec.loader is None:
    raise RuntimeError(f"Cannot load {_STREAM_PATH}")
_stream = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_stream)

camera_stream_url = _stream.camera_stream_url
playback_rtsp_url = _stream.playback_rtsp_url
producer_url = _stream.producer_url
source_stream_name = _stream.source_stream_name

MANAGED = "http://localhost:11984/"


class StreamUrlTests(unittest.TestCase):
    def test_blank_source_reencodes_the_camera(self) -> None:
        self.assertEqual(
            producer_url("192.168.1.58", None),
            "ffmpeg:rtsp://192.168.1.58/stream1#video=h264#async"
            "#raw=-vf#raw=crop=1920:896:0:0",
        )
        self.assertNotIn(" ", producer_url("192.168.1.58", None))
        self.assertEqual(
            producer_url("192.168.1.58", "  "),
            "ffmpeg:rtsp://192.168.1.58/stream1#video=h264#async"
            "#raw=-vf#raw=crop=1920:896:0:0",
        )

    def test_custom_source_is_not_wrapped(self) -> None:
        custom = "ffmpeg:rtsp://10.0.0.8/stream1#video=h264"
        self.assertEqual(producer_url("192.168.1.58", custom), custom)
        self.assertEqual(producer_url("192.168.1.58", f"  {custom}  "), custom)
        raw = "rtsp://127.0.0.1:8554/already-clean"
        self.assertEqual(producer_url("192.168.1.58", raw), raw)

    def test_camera_url(self) -> None:
        self.assertEqual(camera_stream_url("192.168.1.58"), "rtsp://192.168.1.58/stream1")

    def test_source_name_is_not_the_entity_identifier(self) -> None:
        name = source_stream_name("abc123")
        self.assertEqual(name, "droprcam_abc123_src")
        self.assertNotIn("_camera", name)

    def test_managed_server_uses_the_local_rtsp_port(self) -> None:
        self.assertEqual(
            playback_rtsp_url(
                "http://localhost:11984/",
                "droprcam_abc_src",
                managed_api_url=MANAGED,
            ),
            "rtsp://127.0.0.1:18554/droprcam_abc_src",
        )
        self.assertEqual(
            playback_rtsp_url(
                "http://localhost:11984",
                "droprcam_abc_src",
                managed_api_url=MANAGED,
            ),
            "rtsp://127.0.0.1:18554/droprcam_abc_src",
        )

    def test_external_server_uses_port_8554_on_the_api_host(self) -> None:
        self.assertEqual(
            playback_rtsp_url(
                "http://192.168.1.20:1984/",
                "droprcam_abc_src",
                managed_api_url=MANAGED,
            ),
            "rtsp://192.168.1.20:8554/droprcam_abc_src",
        )

    def test_external_ipv6_host_is_bracketed(self) -> None:
        self.assertEqual(
            playback_rtsp_url(
                "http://[fe80::1]:1984/",
                "cam",
                managed_api_url=MANAGED,
            ),
            "rtsp://[fe80::1]:8554/cam",
        )

    def test_api_url_without_a_host_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            playback_rtsp_url("", "cam", managed_api_url=MANAGED)


if __name__ == "__main__":
    unittest.main()
