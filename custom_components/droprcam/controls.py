"""Camera control requests shared by the two profiles."""

import aiohttp

from homeassistant.exceptions import HomeAssistantError

from .const import DEFAULT_HTTP_PORT


async def async_send_control(session: aiohttp.ClientSession, host: str, action: str) -> None:
    """Return only on acknowledgement. Never include a URL in an error."""
    if session.closed is True:
        raise HomeAssistantError("Camera connection is closed")
    try:
        async with session.get(
            f"http://{host}:{DEFAULT_HTTP_PORT}/{action}",
            timeout=aiohttp.ClientTimeout(total=5),
            allow_redirects=False,
        ) as response:
            if response.status != 200:
                raise HomeAssistantError(f"Camera control failed (HTTP {response.status})")
    except (aiohttp.ClientError, TimeoutError) as err:
        raise HomeAssistantError(f"Camera control failed ({type(err).__name__})") from None
