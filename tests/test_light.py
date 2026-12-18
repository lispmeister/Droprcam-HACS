"""Status LED behavior when the feed and manual commands arrive at different times."""

import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
from go2rtc_client import Go2RtcRestClient

from custom_components.droprcam.const import DroprcamData
from custom_components.droprcam.pro_v3_light import DroprcamStatusLED


JPEG = b"\xff\xd8\xff\xd9"


class StatusLEDTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        session = MagicMock(spec=aiohttp.ClientSession)
        self.get = session.get
        self.response = self.get.return_value.__aenter__.return_value
        self.response.status = 200
        data = DroprcamData("192.0.2.1", "rtsp://localhost/test", "test_src",
                            "http://localhost:11984", session)
        self.light = DroprcamStatusLED("test", data, session)
        self.snapshot = self.enterContext(
            patch.object(Go2RtcRestClient, "get_jpeg_snapshot", new_callable=AsyncMock)
        )
        self.enterContext(patch.object(self.light, "async_write_ha_state"))

    def commands(self):
        return [call.args[0].rsplit("/", 1)[1] for call in self.get.call_args_list]

    async def test_unavailable_feed_then_first_frame(self):
        self.snapshot.side_effect = [TimeoutError(), b"no frame", JPEG]
        for _ in range(2):
            await self.light.async_update()
            self.assertFalse(self.light.is_on)
            self.get.assert_not_called()
        await self.light.async_update()
        self.assertTrue(self.light.is_on)
        await self.light.async_update()
        self.assertEqual(self.snapshot.await_count, 3)
        self.assertEqual(self.commands(), ["blue"])

    async def test_failed_led_request_is_retried(self):
        self.snapshot.return_value = JPEG
        self.response.status = 503
        with self.assertLogs("custom_components.droprcam.pro_v3_light", level="WARNING"):
            await self.light.async_update()
        self.assertFalse(self.light.is_on)
        self.response.status = 200
        await self.light.async_update()
        self.assertTrue(self.light.is_on)
        self.assertEqual(self.commands(), ["blue", "blue"])

    async def test_late_frame_after_disable_or_unload(self):
        pending = asyncio.Event()
        resume = asyncio.Event()

        async def get_frame(name):
            pending.set()
            await resume.wait()
            return JPEG

        self.snapshot.side_effect = get_frame
        for disable in (False, True):
            pending.clear()
            resume.clear()
            update = asyncio.create_task(self.light.async_update())
            await pending.wait()
            if disable:
                await self.light.async_will_remove_from_hass()
            else:
                self.light._data.closed = True
            resume.set()
            await update
            self.light._data.closed = False
            self.get.assert_not_called()

    async def test_manual_off_while_snapshot_is_pending(self):
        started = asyncio.Event()
        resume = asyncio.Event()

        async def get_frame(name):
            started.set()
            await resume.wait()
            return JPEG

        self.snapshot.side_effect = get_frame
        update = asyncio.create_task(self.light.async_update())
        await started.wait()
        await self.light.async_turn_off()
        resume.set()
        await update
        await self.light.async_update()
        self.assertFalse(self.light.is_on)
        self.assertEqual(self.commands(), ["off"])

    async def test_manual_color_and_off_after_automatic_blue(self):
        self.snapshot.return_value = JPEG
        await self.light.async_update()
        await self.light.async_turn_on(effect="red")
        await self.light.async_turn_off()
        await self.light.async_update()
        self.assertFalse(self.light.is_on)
        await self.light.async_turn_on()
        self.assertEqual(self.commands(), ["blue", "red", "off", "red"])
        self.snapshot.assert_awaited_once_with("test_src")

    async def test_white_automation_does_not_override_feed_check(self):
        from homeassistant.exceptions import HomeAssistantError

        with self.assertRaises(HomeAssistantError):
            await self.light.async_turn_on(effect="white")
        self.get.assert_not_called()
        self.assertFalse(self.light.is_on)
        self.snapshot.return_value = JPEG
        await self.light.async_update()
        self.assertEqual(self.commands(), ["blue"])

    async def test_no_probe_until_enabled_and_added(self):
        from types import SimpleNamespace
        from custom_components.droprcam import pro_v3_light

        add = MagicMock()
        entry = SimpleNamespace(entry_id="test", runtime_data=self.light._data)
        with patch.object(pro_v3_light, "async_get_clientsession", return_value=self.light._session):
            await pro_v3_light.async_setup_entry(None, entry, add)
        self.assertFalse(add.call_args.kwargs.get("update_before_add"))
        self.snapshot.assert_not_awaited()
        self.get.assert_not_called()
        self.snapshot.return_value = JPEG
        await add.call_args.args[0][0].async_added_to_hass()
        self.assertEqual(self.commands(), ["blue"])

    async def test_manual_failure_reaches_the_caller(self):
        from homeassistant.exceptions import HomeAssistantError

        await self.light.async_turn_on(effect="red")
        self.response.status = 500
        with self.assertRaisesRegex(HomeAssistantError, "HTTP 500"):
            await self.light.async_turn_off()
        self.assertTrue(self.light.is_on)
        self.assertEqual(self.light.effect, "red")
