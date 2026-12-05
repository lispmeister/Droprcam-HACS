"""Config flow for Droprcam."""

import asyncio
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback

from .const import CONF_IP_ADDRESS, CONF_RTSP_URL, DEFAULT_RTSP_PORT, DOMAIN

DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_IP_ADDRESS): str,
        vol.Optional(CONF_RTSP_URL, default=""): str,
    }
)


async def _async_port_open(host: str, port: int) -> bool:
    """Return True when a TCP connection to the camera is accepted."""
    try:
        _reader, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port),
            timeout=5,
        )
    except (TimeoutError, OSError):
        return False
    writer.close()
    try:
        await writer.wait_closed()
    except OSError:
        pass
    return True


class DroprcamOptionsFlowHandler(config_entries.OptionsFlowWithReload):
    """Handle options.

    The config entry is available as self.config_entry after the flow
    starts. Home Assistant 2026.12 rejects assigning that name, and it
    is not available from __init__.
    """

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(
                title="",
                data={CONF_RTSP_URL: user_input.get(CONF_RTSP_URL, "").strip()},
            )

        current_url = self.config_entry.options.get(
            CONF_RTSP_URL, self.config_entry.data.get(CONF_RTSP_URL, "")
        )
        options_schema = vol.Schema(
            {
                vol.Optional(CONF_RTSP_URL, default=current_url): str,
            }
        )
        return self.async_show_form(step_id="init", data_schema=options_schema)


class DroprcamConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Droprcam."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Create the options flow."""
        return DroprcamOptionsFlowHandler()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            ip_address = user_input[CONF_IP_ADDRESS].strip()
            if not ip_address:
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(ip_address)
                self._abort_if_unique_id_configured()
                if not await _async_port_open(ip_address, DEFAULT_RTSP_PORT):
                    errors["base"] = "cannot_connect"
                else:
                    return self.async_create_entry(
                        title=f"Droprcam ({ip_address})",
                        data={
                            CONF_IP_ADDRESS: ip_address,
                            CONF_RTSP_URL: user_input.get(CONF_RTSP_URL, "").strip(),
                        },
                    )

        return self.async_show_form(
            step_id="user", data_schema=DATA_SCHEMA, errors=errors
        )
