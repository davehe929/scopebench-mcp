"""Pure Python tool handlers used by the MCP server and tests."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path
from typing import Callable, Iterator

from scope_mcp.capture import write_capture_report
from scope_mcp.drivers.rigol_dho import (
    capture_screen_image,
    identify,
    read_screen_waveform,
    read_status,
)
from scope_mcp.transports.base import BaseTransport
from scope_mcp.transports.tcp import TCPTransport
from scope_mcp.transports.visa import VisaTransport


TransportFactory = Callable[[dict], BaseTransport]


def parse_idn(raw: str) -> dict[str, str]:
    parts = [part.strip() for part in raw.split(",")]
    return {
        "vendor": parts[0] if len(parts) > 0 else "",
        "model": parts[1] if len(parts) > 1 else "",
        "serial": parts[2] if len(parts) > 2 else "",
        "firmware": parts[3] if len(parts) > 3 else "",
        "raw": raw,
    }


def scope_list(
    *,
    transport: str = "usb",
    resource: str | None = None,
    host: str | None = None,
    port: int = 5555,
    timeout_ms: int = 5000,
) -> dict:
    if transport == "usb":
        with VisaTransport(
            resource=resource,
            timeout_ms=timeout_ms,
            open_instrument=False,
        ) as scope:
            resources = scope.list_resources()
        return {
            "transport": "usb",
            "resources": [{"resource": item} for item in resources],
        }
    if transport == "lan":
        if not host:
            return {
                "transport": "lan",
                "resources": [],
                "verified": False,
                "error": "LAN listing requires an explicit host for v0.",
            }
        return {
            "transport": "lan",
            "resources": [{"host": host, "port": port, "verified": False}],
            "verified": False,
            "note": "LAN scope_list returns configured targets only; it does not open or verify the connection in v0.",
        }
    raise ValueError(f"Unsupported transport: {transport}")


def scope_identify(
    *,
    transport: str = "usb",
    resource: str | None = None,
    host: str | None = None,
    port: int = 5555,
    timeout_ms: int = 5000,
    transport_factory: TransportFactory | None = None,
) -> dict:
    target = _target_dict(
        transport=transport,
        resource=resource,
        host=host,
        port=port,
        timeout_ms=timeout_ms,
    )
    with open_transport(target, transport_factory) as scope:
        raw = identify(scope)
        resolved_resource = getattr(scope, "resource", resource) or ""
    return {
        "transport": transport,
        "resource": resolved_resource,
        "instrument": parse_idn(raw),
    }


def scope_status(
    *,
    channel: int = 1,
    transport: str = "usb",
    resource: str | None = None,
    host: str | None = None,
    port: int = 5555,
    timeout_ms: int = 5000,
    transport_factory: TransportFactory | None = None,
) -> dict:
    target = _target_dict(
        transport=transport,
        resource=resource,
        host=host,
        port=port,
        timeout_ms=timeout_ms,
    )
    with open_transport(target, transport_factory) as scope:
        status = read_status(scope, channel)
        resolved_resource = getattr(scope, "resource", resource) or ""
    return {
        "transport": transport,
        "resource": resolved_resource,
        "channel": channel,
        "status": status,
    }


def scope_acquire_screen(
    *,
    channel: int = 1,
    points: int = 1000,
    captures_dir: str = "captures",
    capture_name: str | None = None,
    transport: str = "usb",
    resource: str | None = None,
    host: str | None = None,
    port: int = 5555,
    timeout_ms: int = 5000,
    include_screenshot: bool = True,
    screenshot_method: str = "auto",
    transport_factory: TransportFactory | None = None,
) -> dict:
    if points <= 0:
        raise ValueError("points must be positive.")
    if points > 100_000:
        raise ValueError("screen acquisition is limited to 100000 points in the MVP.")

    target = _target_dict(
        transport=transport,
        resource=resource,
        host=host,
        port=port,
        timeout_ms=timeout_ms,
    )
    with open_transport(target, transport_factory) as scope:
        idn_raw = identify(scope)
        instrument = parse_idn(idn_raw)
        status = read_status(scope, channel)
        waveform = read_screen_waveform(scope, channel, points)
        screen_image = None
        resolved_screenshot_method = None
        screenshot_error = None
        if include_screenshot:
            try:
                screen_image, resolved_screenshot_method = capture_screen_image(
                    scope,
                    method=screenshot_method,
                )
            except Exception as exc:
                screenshot_error = str(exc)
        resolved_resource = getattr(scope, "resource", resource) or ""

    report = write_capture_report(
        Path(captures_dir),
        waveform,
        capture_name=capture_name,
        instrument=instrument,
        status=status,
        screen_image=screen_image,
        screen_image_format="png",
        screenshot_method=resolved_screenshot_method,
    )
    result = {
        "transport": transport,
        "resource": resolved_resource,
        "instrument": instrument,
        "channel": channel,
        "points": report.points,
        "time_span_s": report.time_span_s,
        "x_increment_s": report.x_increment_s,
        "summary": report.summary,
        "status": status,
        "files": asdict(report.files),
    }
    if resolved_screenshot_method:
        result["screenshot_method"] = resolved_screenshot_method
    if screenshot_error:
        result["screenshot_error"] = screenshot_error
    return result


@contextmanager
def open_transport(
    target: dict,
    transport_factory: TransportFactory | None = None,
) -> Iterator[BaseTransport]:
    if transport_factory is not None:
        scope = transport_factory(target)
    else:
        scope = create_transport(target)
    with scope:
        yield scope


def create_transport(target: dict) -> BaseTransport:
    transport = target["transport"]
    if transport == "usb":
        return VisaTransport(
            resource=target.get("resource"),
            timeout_ms=target.get("timeout_ms", 5000),
        )
    if transport == "lan":
        host = target.get("host")
        if not host:
            raise ValueError("LAN transport requires host.")
        timeout_ms = target.get("timeout_ms", 5000)
        return TCPTransport(
            host=host,
            port=target.get("port", 5555),
            timeout_s=timeout_ms / 1000,
        )
    raise ValueError(f"Unsupported transport: {transport}")


def _target_dict(
    *,
    transport: str,
    resource: str | None,
    host: str | None,
    port: int,
    timeout_ms: int,
) -> dict:
    return {
        "transport": transport,
        "resource": resource,
        "host": host,
        "port": port,
        "timeout_ms": timeout_ms,
    }
