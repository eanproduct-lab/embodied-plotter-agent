from __future__ import annotations

import ipaddress
import re


HOSTNAME_RE = re.compile(r"^(?=.{1,253}$)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)(?:\.(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?))*$")
NAME_RE = re.compile(r"^[A-Za-z0-9 _.-]{1,64}$")


def render_klipperscreen_printer(name: str, host: str, port: int = 7125) -> str:
    """Render only the installed KlipperScreen printer stanza, with no secrets."""
    if not NAME_RE.fullmatch(name):
        raise ValueError("unsafe KlipperScreen printer name")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        if not HOSTNAME_RE.fullmatch(host):
            raise ValueError("invalid Moonraker host")
    if not 1 <= int(port) <= 65535:
        raise ValueError("Moonraker port must be between 1 and 65535")
    return f"[printer {name}]\nmoonraker_host: {host}\nmoonraker_port: {int(port)}\nmoonraker_ssl: False\n"
