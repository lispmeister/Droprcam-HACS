"""Validate saved settings as well as form input."""

from ipaddress import ip_address
import re
from urllib.parse import urlsplit


def valid_host(host: str) -> bool:
    """Accept IPv4, bracketed IPv6 and DNS hostnames suitable for URL interpolation."""
    if host.startswith("[") and host.endswith("]") and "%" not in host:
        try:
            return ip_address(host[1:-1]).version == 6
        except ValueError:
            return False
    if re.fullmatch(r"[0-9.]+", host):
        try:
            return ip_address(host).version == 4
        except ValueError:
            return False
    name = host.removesuffix(".")
    return len(name) <= 253 and all(
        re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?", label)
        for label in name.split(".")
    )


def valid_source(source: str, pro: bool) -> bool:
    """Only go2rtc can process a prefixed producer URL."""
    if not source:
        return True
    try:
        url = urlsplit(source.removeprefix("ffmpeg:") if pro else source)
        host = url.hostname or ""
        return (
            url.scheme in {"rtsp", "rtsps", "http", "https"}
            and valid_host(f"[{host}]" if ":" in host else host)
            and url.port != 0
            and not any(c.isspace() for c in source)
        )
    except ValueError:
        return False
