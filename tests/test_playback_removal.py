"""HA 2026.12 playback lifecycle with no actual media or network access."""

import asyncio
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.components.camera.prefs import DynamicStreamSettings
from homeassistant.components.camera.webrtc import DATA_COMPONENT, DATA_WEBRTC_PROVIDERS, ws_webrtc_offer
from homeassistant.components.go2rtc import Orientation, WebRTCProvider
from homeassistant.components.stream import Stream
from homeassistant.components.stream.const import RECORDER_PROVIDER

from custom_components.droprcam.camera import DroprcamCamera as HD
from custom_components.droprcam.const import DroprcamData
from custom_components.droprcam.pro_v3_camera import DroprcamCamera as Pro


class PlaybackRemovalTests(unittest.IsolatedAsyncioTestCase):
    async def test_recording_drained_with_and_without_first_segment(self):
        async def executor(fn, *args):
            if fn.__name__ in ("write_segment", "finish_writing"):
                return None
            return fn(*args)

        hass = SimpleNamespace(
            loop=asyncio.get_running_loop(), async_create_task=asyncio.create_task,
            async_add_executor_job=executor, config=MagicMock(),
        )
        work = self.enterContext(tempfile.TemporaryDirectory())
        for preload in (False, True):
            for started in (False, True):
                with self.subTest(preload=preload, started=started):
                    camera = HD("test", "192.0.2.1", "rtsp://192.0.2.1/stream1")
                    prefs = DynamicStreamSettings(preload_stream=preload)
                    stream = camera.stream = Stream(
                        hass, await camera.stream_source(), {}, MagicMock(), prefs
                    )
                    with patch.object(stream, "start", new_callable=AsyncMock), patch(
                        "homeassistant.components.stream.core.async_call_later",
                        return_value=lambda: None,
                    ):
                        task = asyncio.create_task(stream.async_record(f"{work}/unused.mp4", duration=30))
                        await asyncio.sleep(0)
                        recorder = stream.outputs()[RECORDER_PROVIDER]
                        if started:
                            recorder._async_put(MagicMock())
                            await asyncio.sleep(0)
                        self.assertFalse(task.done())
                        await camera.async_will_remove_from_hass()
                        await asyncio.wait_for(task, 1)
                        self.assertFalse(stream.outputs())
                        self.assertIsNone(camera.stream)
                        self.assertEqual(prefs.preload_stream, preload)

    async def test_offer_does_not_outlive_camera_or_subscription(self):
        for pro in (False, True):
            for end in ("remove", "unsubscribe", "normal"):
                with self.subTest(pro=pro, end=end):
                    await self._offer(pro, end)

    async def _offer(self, pro, end):
        hass = MagicMock()
        hass.loop = asyncio.get_running_loop()
        rest = MagicMock()
        pending = asyncio.Event()
        resume = asyncio.Event()

        async def delayed_list():
            pending.set()
            await resume.wait()
            return {}

        rest.streams.list = delayed_list
        rest.streams.add = AsyncMock()
        rest.preload.list = AsyncMock(return_value=set())
        provider = WebRTCProvider(hass, "http://localhost:11984", MagicMock(), rest)
        provider._supported_schemes = {"rtsp"}
        data = DroprcamData("192.0.2.1", "rtsp://localhost:18554/src", "src",
                            "http://localhost:11984", MagicMock())
        camera = (Pro(SimpleNamespace(entry_id="test", runtime_data=data)) if pro
                  else HD("test", "192.0.2.1", "rtsp://192.0.2.1/stream1"))
        camera.hass = hass
        camera.platform = SimpleNamespace(platform_name="droprcam")
        camera.entity_id = "camera.test"
        hass.data = {
            DATA_COMPONENT: SimpleNamespace(get_entity=lambda eid: camera),
            DATA_WEBRTC_PROVIDERS: {provider},
        }
        prefs = SimpleNamespace(orientation=Orientation.NO_TRANSFORM, preload_stream=False)
        tasks = []

        def schedule(coro, *args, **kwargs):
            tasks.append(asyncio.create_task(coro))
            return tasks[-1]

        hass.async_create_background_task = hass.async_create_task = schedule
        conn = MagicMock()
        conn.subscriptions = {}
        with (
            patch("homeassistant.components.go2rtc.get_dynamic_camera_stream_settings",
                  AsyncMock(return_value=prefs)),
            patch("homeassistant.components.go2rtc.Go2RtcWsClient") as ws,
            patch("homeassistant.components.camera.entity.async_get_ice_servers", return_value=[]),
            patch("homeassistant.helpers.entity.entity_sources", return_value={"camera.test": 1}),
        ):
            ws.return_value.send = AsyncMock()
            ws.return_value.close = AsyncMock()
            await camera.async_refresh_providers(write_state=False)
            self.assertIs(camera.webrtc_provider, provider)
            ws_webrtc_offer(hass, conn, {"id": 123, "entity_id": "camera.test",
                                         "offer": "x", "type": "camera/webrtc/offer"})
            await asyncio.wait_for(pending.wait(), 2)
            if end == "remove":
                await asyncio.wait_for(camera.async_remove(), 2)
            elif end == "unsubscribe":
                conn.subscriptions[123]()
            resume.set()
            await asyncio.gather(*tasks)
            if end != "unsubscribe":
                conn.subscriptions[123]()
            await asyncio.gather(*tasks)
            self.assertFalse(provider._sessions)
            self.assertFalse(camera._offers)
            if end == "normal":
                ws.return_value.send.assert_awaited_once()
                ws.return_value.close.assert_awaited_once()
            else:
                rest.streams.add.assert_not_awaited()
                ws.assert_not_called()
