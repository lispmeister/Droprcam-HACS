"""Model changes are visible in options before the old platforms unload."""

import asyncio
import traceback
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from aiohttp import ClientResponseError, ClientSession
from homeassistant.config_entries import OptionsFlowManager
from yarl import URL
from homeassistant.exceptions import ConfigEntryNotReady

from custom_components.droprcam import async_setup_entry, async_unload_entry
from custom_components.droprcam.config_flow import DroprcamConfigFlow
from custom_components.droprcam.const import DOMAIN
from custom_components.droprcam.pro_v3_camera import DroprcamCamera


class LifecycleTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.issues = self.enterContext(patch("custom_components.droprcam.pro_v3.ir"))
        self.timer = self.enterContext(
            patch("custom_components.droprcam.pro_v3.async_track_time_interval")
        )
        self.session = MagicMock(spec=ClientSession)
        self.session.request = AsyncMock(return_value=MagicMock())
        self.session.delete.return_value.__aenter__.return_value.status = 200
        self.manager = MagicMock()
        self.manager.async_forward_entry_setups = AsyncMock()
        self.manager.async_unload_platforms = AsyncMock()
        self.manager.async_unload_platforms.return_value = True
        self.hass = SimpleNamespace(
            data={"go2rtc": SimpleNamespace(
                url="http://localhost:11984/", session=self.session
            )},
            config_entries=self.manager,
            async_add_executor_job=AsyncMock(side_effect=lambda fn, name: fn(name)),
        )
        self.entry = SimpleNamespace(
            entry_id="test", update_listeners=[], data={"ip_address": "192.0.2.1"}, options={},
            add_update_listener=MagicMock(), async_on_unload=MagicMock(),
        )

        self.manager.async_get_known_entry.return_value = self.entry

    async def save_model(self, model):
        flow = DroprcamConfigFlow.async_get_options_flow(self.entry)
        flow.handler = self.entry.entry_id
        result = await flow.async_step_init({"model": model})
        await OptionsFlowManager.async_finish_flow(self, flow, result)
        self.manager.async_update_entry.assert_called_once_with(self.entry, options=result["data"])
        self.entry.options = result["data"]
        self.entry.add_update_listener.assert_not_called()
        self.manager.async_schedule_reload.assert_called_once_with("test")

    async def change_model(self, model):
        await self.save_model(model)
        self.assertTrue(await async_unload_entry(self.hass, self.entry))

    def test_managed_endpoint_matches_pinned_ha(self):
        from homeassistant.components.go2rtc.const import HA_MANAGED_URL
        from custom_components.droprcam.stream import MANAGED_API_URL

        self.assertEqual(MANAGED_API_URL, HA_MANAGED_URL)

    async def test_hd_to_pro(self):
        self.assertTrue(await async_setup_entry(self.hass, self.entry))
        self.assertEqual(self.hass.data[DOMAIN]["test"]["rtsp_url"], "rtsp://192.0.2.1/stream1")
        await self.change_model("pro_v3")
        self.assertNotIn("test", self.hass.data[DOMAIN])
        self.session.delete.assert_not_called()
        self.assertTrue(await async_setup_entry(self.hass, self.entry))
        self.session.request.assert_awaited_once()

    async def test_pro_to_hd(self):
        self.entry.options = {"model": "pro_v3"}
        self.assertTrue(await async_setup_entry(self.hass, self.entry))
        await self.change_model("hd")
        self.session.delete.assert_called_once()
        self.assertEqual(self.session.delete.call_args.kwargs["params"], {"src": "droprcam_test_src"})

    async def test_pro_unload_failure_preserves_stream(self):
        self.entry.data["model"] = "pro_v3"
        await async_setup_entry(self.hass, self.entry)
        self.manager.async_unload_platforms.return_value = False
        self.assertFalse(await async_unload_entry(self.hass, self.entry))
        self.session.delete.assert_not_called()

    async def test_pro_retries_missing_server_and_timeouts(self):
        self.entry.options = {"model": "pro_v3"}
        self.session.request.side_effect = TimeoutError
        with self.assertRaises(ConfigEntryNotReady):
            await async_setup_entry(self.hass, self.entry)
        self.hass.data.clear()
        with self.assertRaises(ConfigEntryNotReady):
            await async_setup_entry(self.hass, self.entry)
        self.manager.async_forward_entry_setups.assert_not_awaited()

    async def test_options_show_current_model_and_source(self):
        self.entry.options = {"model": "pro_v3", "rtsp_url": "rtsp://example/test"}
        flow = DroprcamConfigFlow.async_get_options_flow(self.entry)
        form = await flow.async_step_init()
        self.assertEqual(form["data_schema"]({}), self.entry.data | self.entry.options)

    async def test_source_must_match_selected_model(self):
        self.entry.options = {"model": "pro_v3", "rtsp_url": "ffmpeg:rtsp://example/test"}
        flow = DroprcamConfigFlow.async_get_options_flow(self.entry)
        form = await flow.async_step_init()
        saved = form["data_schema"]({"model": "hd"})
        invalid = await flow.async_step_init(saved)
        self.assertEqual(invalid["errors"]["rtsp_url"], "invalid_source")
        for url in ("", "rtsp://example/test"):
            result = await flow.async_step_init({"model": "hd", "rtsp_url": url})
            self.assertEqual(result["data"]["rtsp_url"], url)

    async def test_options_rescue_failed_pro_setup(self):
        self.hass.data.clear()
        self.entry.options = {"model": "pro_v3"}
        with self.assertRaises(ConfigEntryNotReady):
            await async_setup_entry(self.hass, self.entry)
        await self.save_model("hd")
        self.assertTrue(await async_setup_entry(self.hass, self.entry))
        self.assertTrue(await async_unload_entry(self.hass, self.entry))
        self.assertNotIn("test", self.hass.data[DOMAIN])

    async def test_failed_or_cancelled_forward_rolls_back_before_hd(self):
        for error in (RuntimeError, asyncio.CancelledError):
            self.entry.options = {"model": "pro_v3"}
            self.manager.async_forward_entry_setups.side_effect = error
            with self.assertRaises(error):
                await async_setup_entry(self.hass, self.entry)
            self.assertFalse(hasattr(self.entry, "runtime_data"))
            self.timer.return_value.assert_called_once()
            self.manager.async_forward_entry_setups.side_effect = None
            self.entry.options = {"model": "hd"}
            await async_setup_entry(self.hass, self.entry)
            await async_unload_entry(self.hass, self.entry)
            self.session.delete.assert_called_once()
            self.assertNotIn("test", self.hass.data[DOMAIN])
            self.session.reset_mock()
            self.timer.reset_mock()

    async def test_registration_traceback_excludes_source_credentials(self):
        secret = "dummy-private-password"
        source = f"rtsp://user:{secret}@192.0.2.1/stream1"
        self.entry.options = {"model": "pro_v3", "rtsp_url": source}
        info = SimpleNamespace(real_url=URL("http://localhost/api/streams").with_query(src=source))
        self.session.request.side_effect = ClientResponseError(info, (), status=400)
        with self.assertLogs("custom_components.droprcam", level="DEBUG") as records:
            try:
                await async_setup_entry(self.hass, self.entry)
            except ConfigEntryNotReady:
                trace = traceback.format_exc()
            else:
                self.fail("registration unexpectedly succeeded")
        self.assertNotIn(secret, trace + str(records.output))

    async def test_server_restart_snapshot_cached_url_and_concurrent_recovery(self):
        self.entry.options = {"model": "pro_v3"}
        registry = {}
        registrations = []

        async def request(method, url, **kwargs):
            await asyncio.sleep(0)
            response = MagicMock()
            if method == "PUT":
                name = kwargs["params"]["name"]
                registrations.append(name)
                registry[name] = {"producers": []}
            elif str(url).endswith("/api/streams"):
                response.json = AsyncMock(return_value=registry.copy())
            else:
                if not registry:
                    raise TimeoutError
                response.read = AsyncMock(return_value=b"\xff\xd8")
            return response

        self.session.request.side_effect = request
        await async_setup_entry(self.hass, self.entry)
        camera = DroprcamCamera(self.entry)
        url = await camera.stream_source()
        self.assertEqual(await camera.async_camera_image(), b"\xff\xd8")
        self.assertEqual(len(registrations), 1)
        registry.clear()
        self.assertEqual(await camera.async_camera_image(), b"\xff\xd8")
        self.assertEqual(len(registrations), 2)
        registry.clear()
        timer = self.timer.call_args.args[1]
        await asyncio.gather(timer(None), timer(None), camera.stream_source())
        self.assertEqual(await camera.stream_source(), url)
        self.assertEqual(len(registrations), 3)
        await async_unload_entry(self.hass, self.entry)
        self.timer.return_value.assert_called_once()
        registry.clear()
        await timer(None)
        self.assertEqual(len(registrations), 3)

    async def test_no_late_playback_during_source_or_preference_lookup(self):
        from homeassistant.components.camera.helper import async_stream_endpoint_url
        from homeassistant.exceptions import HomeAssistantError

        self.entry.options = {"model": "pro_v3"}
        await async_setup_entry(self.hass, self.entry)
        for stage in ("registry", "preferences"):
            with self.subTest(stage=stage):
                camera = DroprcamCamera(self.entry)
                camera.entity_id = "camera.test"
                camera.hass = self.hass
                pending = asyncio.Event()
                resume = asyncio.Event()
                stream = MagicMock(start=AsyncMock(), stop=AsyncMock())

                async def pause(*args, **kwargs):
                    pending.set()
                    await resume.wait()
                    return MagicMock()

                response = MagicMock()
                response.json = AsyncMock(return_value={})
                self.session.request = AsyncMock(return_value=response)
                if stage == "registry":
                    response.json.side_effect = pause
                prefs = AsyncMock(side_effect=pause if stage == "preferences" else None)
                with patch("homeassistant.components.camera.entity.create_stream", return_value=stream), patch(
                    "homeassistant.components.camera.entity.get_dynamic_camera_stream_settings", prefs
                ):
                    playback = asyncio.create_task(async_stream_endpoint_url(self.hass, camera, "hls"))
                    await asyncio.wait_for(pending.wait(), 2)
                    removal = asyncio.create_task(camera.async_will_remove_from_hass())
                    await asyncio.sleep(0)
                    resume.set()
                    with self.assertRaises(HomeAssistantError):
                        await playback
                    await removal
                    self.assertIsNone(camera.stream)
                    self.assertIsNone(await camera.async_create_stream())
                    stream.start.assert_not_awaited()
                    if stage == "preferences":
                        stream.stop.assert_awaited_once()

    async def test_delete_is_bounded_and_drained_before_reload(self):
        from custom_components.droprcam.pro_v3 import async_remove_stream

        self.entry.options = {"model": "pro_v3"}
        for statuses in ([503, 200], [404], [503, 503, 503]):
            await async_setup_entry(self.hass, self.entry)
            data = self.entry.runtime_data
            self.session.delete.reset_mock()
            self.session.delete.return_value.__aenter__.side_effect = [
                MagicMock(status=status) for status in statuses
            ]
            with patch("custom_components.droprcam.pro_v3._LOGGER.error") as error:
                await async_unload_entry(self.hass, self.entry)
                self.assertEqual(error.called, statuses[-1] == 503)
            self.assertEqual(self.issues.async_create_issue.called, statuses[-1] == 503)
            self.assertTrue(data.closed)
            self.assertEqual(data.deleted, statuses[-1] != 503)
            if data.deleted:
                self.assertTrue(await async_remove_stream(data))
            self.assertEqual(self.session.delete.call_count, len(statuses))

    async def test_old_cleanup_cannot_delete_replacement_after_permanent_failure(self):
        from custom_components.droprcam.pro_v3 import async_remove_stream

        self.entry.options = {"model": "pro_v3"}
        await async_setup_entry(self.hass, self.entry)
        original = self.entry.runtime_data
        self.session.delete.return_value.__aenter__.return_value.status = 403
        with self.assertLogs("custom_components.droprcam.pro_v3", level="ERROR"):
            await async_unload_entry(self.hass, self.entry)
        await async_setup_entry(self.hass, self.entry)
        self.assertEqual(self.entry.runtime_data.go2rtc_stream, original.go2rtc_stream)
        self.session.delete.return_value.__aenter__.return_value.status = 200
        self.assertFalse(await async_remove_stream(original))
        self.session.delete.assert_called_once()

    async def test_unacknowledged_registration_reconciled_before_switch(self):
        for error, expected in ((TimeoutError, ConfigEntryNotReady),
                                (asyncio.CancelledError, asyncio.CancelledError)):
            with self.subTest(error=error):
                registry = set()

                async def accept_then_fail(method, url, **kwargs):
                    self.assertEqual(method, "PUT")
                    registry.add(kwargs["params"]["name"])
                    raise error

                def delete(url, *, params, **kwargs):
                    registry.remove(params["src"])
                    return self.session.delete.return_value

                self.session.request.side_effect = accept_then_fail
                self.session.delete.side_effect = delete
                self.entry.options = {"model": "pro_v3"}
                with self.assertRaises(expected):
                    await async_setup_entry(self.hass, self.entry)
                self.assertFalse(hasattr(self.entry, "runtime_data"))
                self.entry.options = {"model": "hd"}
                await async_setup_entry(self.hass, self.entry)
                self.assertEqual(registry, set())
                await async_unload_entry(self.hass, self.entry)

    async def test_session_closed_before_or_during_cleanup(self):
        for closed in (True, False):
            with self.subTest(closed=closed):
                self.entry.options = {"model": "pro_v3"}
                self.session.closed = False
                await async_setup_entry(self.hass, self.entry)
                self.session.closed = closed

                def close(*args, **kwargs):
                    self.session.closed = True
                    raise RuntimeError("Session is closed")

                self.session.delete.side_effect = close
                self.issues.async_create_issue.reset_mock()
                with self.assertLogs("custom_components.droprcam", level="ERROR"):
                    self.assertTrue(await async_unload_entry(self.hass, self.entry))
                self.issues.async_create_issue.assert_called_once()
                self.assertIs(self.entry.runtime_data.deleted, False)
