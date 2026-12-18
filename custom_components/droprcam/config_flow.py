"""Config flow for Droprcam."""
from typing import Any, Dict, Optional

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback

from .const import (
    CONF_IP_ADDRESS,
    CONF_MODEL,
    CONF_RTSP_URL,
    DOMAIN,
    MODEL_HD,
    MODEL_PRO_V3,
    PRO_SUPPORTED,
)
from .validation import valid_host, valid_source

DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_IP_ADDRESS): str,
        vol.Optional(CONF_RTSP_URL, default=""): str,
        vol.Optional(CONF_MODEL, default=MODEL_HD): vol.In(
            {MODEL_HD: "Dropcam HD (default)", MODEL_PRO_V3: "Dropcam Pro v3"}
        ),
    }
)


def _errors(values: dict) -> dict[str, str]:
    """Reject model-specific sources that would break playback after reload."""
    errors = {}
    pro = values.get(CONF_MODEL, MODEL_HD) == MODEL_PRO_V3
    if pro and not PRO_SUPPORTED:
        errors[CONF_MODEL] = "unsupported_pro"
    if not valid_host(values.get(CONF_IP_ADDRESS, "")):
        errors[CONF_IP_ADDRESS] = "invalid_host"
    if not valid_source(values.get(CONF_RTSP_URL, "").strip(), pro):
        errors[CONF_RTSP_URL] = "invalid_source"
    return errors


OptionsBase = getattr(config_entries, "OptionsFlowWithReload", config_entries.OptionsFlow)


class DroprcamOptionsFlowHandler(OptionsBase):
    """Handle options."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Initialize options flow."""
        self._entry = config_entry

    async def async_step_init(
        self, user_input: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Manage the options."""
        errors = {}
        host = self._entry.options.get(CONF_IP_ADDRESS, self._entry.data[CONF_IP_ADDRESS])
        current_url = self._entry.options.get(
            CONF_RTSP_URL, self._entry.data.get(CONF_RTSP_URL, "")
        )
        current_model = self._entry.options.get(
            CONF_MODEL, self._entry.data.get(CONF_MODEL, MODEL_HD)
        )

        if user_input is not None:
            current_url = user_input.get(CONF_RTSP_URL, current_url).strip()
            current_model = user_input.get(CONF_MODEL, current_model)
            host = user_input.get(CONF_IP_ADDRESS, host)
            values = {CONF_IP_ADDRESS: host, CONF_RTSP_URL: current_url, CONF_MODEL: current_model}
            errors = _errors(values)
            if not errors:
                return self.async_create_entry(title="", data=values)

        options_schema = vol.Schema(
            {
                vol.Required(CONF_IP_ADDRESS, default=host): str,
                vol.Optional(CONF_RTSP_URL, default=current_url): str,
                vol.Optional(CONF_MODEL, default=current_model): vol.In(
                    {MODEL_HD: "Dropcam HD (default)", MODEL_PRO_V3: "Dropcam Pro v3"}
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=options_schema, errors=errors)

class DroprcamConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Droprcam."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Create the options flow."""
        return DroprcamOptionsFlowHandler(config_entry)

    async def async_step_user(
        self, user_input: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Handle the initial step."""
        errors: Dict[str, str] = {}

        if user_input is not None:
            errors = _errors(user_input)
            if not errors:
                ip_address = user_input[CONF_IP_ADDRESS]
                data = dict(user_input)
                data[CONF_RTSP_URL] = data.get(CONF_RTSP_URL, "").strip()
                return self.async_create_entry(title=f"Droprcam ({ip_address})", data=data)

        return self.async_show_form(
            step_id="user", data_schema=DATA_SCHEMA, errors=errors
        )
