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
