"""Run the default profile against both the minimum and current HA versions."""

import asyncio
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant import config_entries
from homeassistant.components.camera.prefs import DynamicStreamSettings
from homeassistant.components.stream import Stream

from custom_components.droprcam import (
    async_setup_entry,
    async_unload_entry,
    camera,
    config_flow,
    light,
    switch,
)
from custom_components.droprcam.const import DOMAIN, PRO_SUPPORTED


class HDTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.hass = SimpleNamespace(
            data={},
            async_add_executor_job=asyncio.to_thread,
            config_entries=AsyncMock(),
        )
        self.entry = SimpleNamespace(
            entry_id="test", data={"ip_address": "192.0.2.1"}, options={},
            add_update_listener=MagicMock(), async_on_unload=MagicMock(),
        )

    async def test_default_hd_entities_without_server(self):
        self.assertTrue(await async_setup_entry(self.hass, self.entry))
        entities = []
        with patch.object(light, "async_get_clientsession"), patch.object(
            switch, "async_get_clientsession"
        ):
            for platform in (camera, light, switch):
                await platform.async_setup_entry(self.hass, self.entry, entities.extend)
        self.assertEqual([e.unique_id for e in entities],
                         ["test_camera", "test_status_led", "test_night_vision"])
        self.assertIn("white", entities[1].effect_list)
        self.assertEqual(await entities[0].stream_source(), "rtsp://192.0.2.1/stream1")
        if not hasattr(config_entries, "OptionsFlowWithReload"):
            listener = self.entry.add_update_listener.call_args.args[0]
            await listener(self.hass, self.entry)
            self.hass.config_entries.async_reload.assert_awaited_once_with("test")
        self.assertTrue(await async_unload_entry(self.hass, self.entry))
        self.assertNotIn("test", self.hass.data[DOMAIN])

    async def test_unsupported_pro_rejected_in_both_flows(self):
        with patch.object(config_flow, "PRO_SUPPORTED", False):
            flow = config_flow.DroprcamConfigFlow()
            user = await flow.async_step_user({**self.entry.data, "model": "pro_v3"})
            options = await flow.async_get_options_flow(self.entry).async_step_init(
                {"model": "pro_v3"}
            )
            for form in (user, options):
                self.assertEqual(form["errors"]["model"], "unsupported_pro")

    async def test_preloaded_stream_releases_only_camera_session(self):
        entity = camera.DroprcamCamera("test", "192.0.2.1", "rtsp://192.0.2.1/stream1")
        prefs = DynamicStreamSettings(preload_stream=True)
        stream = entity.stream = Stream(
            self.hass, await entity.stream_source(), {}, MagicMock(), prefs
        )
        # Exercise HA's actual Stream.stop and thread join. The fake decoder
        # occupies the camera's one available slot until HA interrupts it.
        slot = threading.Lock()
        slot.acquire()
        quit_event = threading.Event()
        if hasattr(stream, "_worker_control"):
            stream._worker_control = SimpleNamespace(stop=quit_event.set)
        else:
            stream._thread_quit = quit_event

        def decoder():
            if quit_event.wait(5):
                slot.release()

        thread = stream._thread = threading.Thread(target=decoder)
        thread.start()
        self.assertFalse(slot.acquire(blocking=False))
        await entity.async_will_remove_from_hass()
        self.assertFalse(thread.is_alive())
        self.assertIsNone(entity.stream)
        self.assertTrue(prefs.preload_stream)
        self.assertTrue(slot.acquire(blocking=False))
        if PRO_SUPPORTED:
            from custom_components.droprcam.pro_v3_camera import DroprcamCamera
            self.entry.runtime_data = SimpleNamespace(ip_address="192.0.2.1")
            self.assertIsInstance(DroprcamCamera(self.entry), camera.ManagedCamera)

    async def test_legacy_and_invalid_settings_can_be_corrected_in_options(self):
        from homeassistant.exceptions import ConfigEntryError

        for host in ("[:]", "1..bogus", "999.999.999.999", "a-.example", "cam:8080"):
            form = await config_flow.DroprcamConfigFlow().async_step_user({"ip_address": host})
            self.assertEqual(form["errors"]["ip_address"], "invalid_host")
        self.entry.data["rtsp_url"] = "ffmpeg:rtsp://example/test"
        with self.assertRaises(ConfigEntryError):
            await async_setup_entry(self.hass, self.entry)
        self.hass.config_entries.async_forward_entry_setups.assert_not_awaited()
        options = config_flow.DroprcamConfigFlow.async_get_options_flow(self.entry)
        for host in ("cam-1.local", "[2001:db8::1]"):
            saved = await options.async_step_init({"ip_address": host, "rtsp_url": ""})
            self.entry.options = saved["data"]
            await async_setup_entry(self.hass, self.entry)
            data = self.hass.data[DOMAIN]["test"]
            self.assertEqual(data["rtsp_url"], f"rtsp://{host}/stream1")
            await async_unload_entry(self.hass, self.entry)

    async def test_controls_surface_failure_and_night_state_starts_unknown(self):
        from homeassistant.exceptions import HomeAssistantError

        session = MagicMock()
        response = session.get.return_value.__aenter__.return_value
        night = switch.DroprcamNightVisionSwitch("test", "192.0.2.1", session)
        self.assertIsNone(night.is_on)
        for entity in (night, light.DroprcamStatusLED("test", "192.0.2.1", session)):
            with patch.object(entity, "async_write_ha_state") as write:
                response.status = 200
                await entity.async_turn_on()
                response.status = 500
                with self.assertRaisesRegex(HomeAssistantError, "HTTP 500"):
                    await entity.async_turn_off()
                session.get.side_effect = TimeoutError("private URL")
                with self.assertRaises(HomeAssistantError) as caught:
                    await entity.async_turn_off()
                session.get.side_effect = None
                self.assertNotIn("private URL", str(caught.exception))
                self.assertTrue(entity.is_on)
                write.assert_called_once()
        replacement = switch.DroprcamNightVisionSwitch("test", "192.0.2.1", session)
        self.assertIsNone(replacement.is_on)
