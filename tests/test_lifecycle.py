"""Model changes are visible in options before the old platforms unload."""

from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, MagicMock

from aiohttp import ClientSession
from homeassistant.exceptions import ConfigEntryNotReady

from custom_components.droprcam import async_setup_entry, async_unload_entry
from custom_components.droprcam.config_flow import DroprcamConfigFlow
from custom_components.droprcam.const import DOMAIN


class LifecycleTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.session = MagicMock(spec=ClientSession)
        self.session.request = AsyncMock(return_value=MagicMock())
        self.session.delete.return_value.__aenter__.return_value.status = 200
        self.manager = AsyncMock()
        self.manager.async_unload_platforms.return_value = True
        self.hass = SimpleNamespace(
            data={"go2rtc": SimpleNamespace(
                url="http://localhost:11984/", session=self.session
            )},
            config_entries=self.manager,
            async_add_executor_job=AsyncMock(side_effect=lambda fn, name: fn(name)),
        )
        self.entry = SimpleNamespace(
            entry_id="test", data={"ip_address": "192.0.2.1"}, options={},
            add_update_listener=MagicMock(), async_on_unload=MagicMock(),
        )

    async def change_model(self, model):
        self.entry.options = {"model": model}
        listener = self.entry.add_update_listener.call_args.args[0]
        await listener(self.hass, self.entry)
        self.manager.async_reload.assert_awaited_once_with("test")
        self.assertTrue(await async_unload_entry(self.hass, self.entry))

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
        self.assertEqual(form["data_schema"]({}), self.entry.options)
