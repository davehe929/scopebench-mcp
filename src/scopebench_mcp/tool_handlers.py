"""Pure Python tool handlers used by the MCP server and tests."""

from __future__ import annotations

import ipaddress
import math
import time
import uuid
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path
from typing import Callable, Iterator

from scopebench_mcp.capture import (
    estimate_chunked_memory_capture_bytes,
    write_capture_report,
    write_chunked_memory_capture_report,
    write_multichannel_capture_report,
    write_screenshot_report,
    write_webcontrol_capture_report,
    write_webcontrol_input_report,
)
from scopebench_mcp.drivers.rigol_dho import (
    arm_single_and_wait,
    autoscale,
    capture_screen_image,
    configure_acquisition,
    configure_channel,
    configure_cursor_measurement,
    configure_lan_static,
    configure_measurement_statistics,
    configure_pulse_trigger,
    configure_timebase,
    configure_trigger,
    control_acquisition,
    identify,
    prepare_memory_waveform_capture,
    read_measurements,
    read_measurement_statistics,
    read_pulse_trigger,
    read_timing_measurements,
    read_lan_status,
    read_memory_waveform_chunk,
    read_screen_waveform,
    read_status,
    read_trigger_status,
    validate_single_wait_options,
    validate_cursor_options,
    validate_position_offset,
    validate_pulse_trigger_options,
    validate_measurement_channels,
    validate_measurement_names,
    validate_measurement_statistics_request,
    validate_timing_measurement_request,
)
from scopebench_mcp.models import Waveform
from scopebench_mcp.transports.base import BaseTransport
from scopebench_mcp.transports.tcp import TCPTransport
from scopebench_mcp.transports.visa import (
    VisaError,
    VisaTransport,
    describe_usb_resources,
    select_usb_resource,
)
from scopebench_mcp.webcontrol import probe_webcontrol
from scopebench_mcp.webcontrol_browser import (
    BrowserPanelCapture,
    BrowserPanelInteraction,
    capture_webcontrol_panel,
    interact_webcontrol_panel,
    validate_browser_channel,
    validate_control_page_origin,
    validate_webcontrol_action,
)


TransportFactory = Callable[[dict], BaseTransport]
ResourceLister = Callable[[], list[str]]
WebControlProbe = Callable[..., dict]
BrowserCapture = Callable[..., BrowserPanelCapture]
BrowserInteraction = Callable[..., BrowserPanelInteraction]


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
    serial: str | None = None,
    host: str | None = None,
    port: int = 5555,
    timeout_ms: int = 5000,
    resource_lister: ResourceLister | None = None,
) -> dict:
    if transport == "usb":
        if resource_lister is not None:
            resources = resource_lister()
        else:
            with VisaTransport(
                resource=resource,
                timeout_ms=timeout_ms,
                open_instrument=False,
            ) as scope:
                resources = scope.list_resources()
        if resource is not None:
            resources = [item for item in resources if item == resource]
        descriptions = describe_usb_resources(resources, serial_filter=serial)
        if serial is not None:
            descriptions = [
                item for item in descriptions if item.get("matches_serial") is True
            ]
        return {
            "transport": "usb",
            "resources": descriptions,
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


def scope_webcontrol_status(
    *,
    host: str,
    web_port: int = 80,
    timeout_ms: int = 3000,
    webcontrol_probe: WebControlProbe | None = None,
) -> dict:
    if not host or not host.strip():
        raise ValueError("WebControl status requires an explicit LAN host.")
    probe = webcontrol_probe or probe_webcontrol
    return probe(
        host=host,
        web_port=web_port,
        timeout_ms=timeout_ms,
    )


def scope_webcontrol_capture(
    *,
    host: str,
    web_port: int = 80,
    timeout_ms: int = 15_000,
    settle_ms: int = 1500,
    browser_channel: str = "chromium",
    captures_dir: str = "captures",
    capture_name: str | None = None,
    webcontrol_probe: WebControlProbe | None = None,
    browser_capture: BrowserCapture | None = None,
) -> dict:
    if isinstance(settle_ms, bool) or not 0 <= settle_ms <= 30_000:
        raise ValueError("settle_ms must be between 0 and 30000.")
    validate_browser_channel(browser_channel)
    discovery = scope_webcontrol_status(
        host=host,
        web_port=web_port,
        timeout_ms=timeout_ms,
        webcontrol_probe=webcontrol_probe,
    )
    control_page_url = discovery.get("control_page_url")
    if not discovery.get("reachable"):
        detail = discovery.get("error", "HTTP service did not respond")
        raise RuntimeError(f"WebControl HTTP probe failed: {detail}")
    if not discovery.get("webcontrol_detected") or not control_page_url:
        raise RuntimeError(
            "WebControl page evidence or control page URL was not found."
        )
    validate_control_page_origin(control_page_url, host, web_port)

    capture = (browser_capture or capture_webcontrol_panel)(
        url=control_page_url,
        timeout_ms=timeout_ms,
        settle_ms=settle_ms,
        browser_channel=browser_channel,
    )
    validate_control_page_origin(capture.page_url, host, web_port)
    if not capture.image.startswith(b"\x89PNG\r\n\x1a\n"):
        raise RuntimeError("Playwright WebControl capture did not return PNG data.")
    if capture.width <= 0 or capture.height <= 0:
        raise RuntimeError("Playwright WebControl capture has invalid dimensions.")
    if capture.keyframes_observed < 1 or capture.decoded_packets < 1:
        raise RuntimeError(
            "Playwright WebControl capture did not observe a decoded keyframe."
        )

    files = write_webcontrol_capture_report(
        Path(captures_dir),
        capture.image,
        host=host,
        web_port=web_port,
        control_page_url=capture.page_url,
        selector=capture.selector,
        width=capture.width,
        height=capture.height,
        browser_channel=capture.browser_channel,
        decoded_packets=capture.decoded_packets,
        keyframes_observed=capture.keyframes_observed,
        capture_name=capture_name,
    )
    return {
        "transport": "lan",
        "host": host,
        "web_port": web_port,
        "page_url": capture.page_url,
        "page_title": capture.page_title,
        "panel": {
            "selector": capture.selector,
            "width": capture.width,
            "height": capture.height,
            "browser_channel": capture.browser_channel,
            "decoded_packets": capture.decoded_packets,
            "keyframes_observed": capture.keyframes_observed,
        },
        "files": files,
        "discovery": discovery,
        "read_only": True,
        "note": (
            "The browser opened the instrument-provided WebControl page and "
            "captured its display canvas without sending pointer/touch input."
        ),
    }


def scope_webcontrol_input(
    *,
    host: str,
    action: str,
    x: float,
    y: float,
    expected_effect: str,
    confirm_input: bool = False,
    end_x: float | None = None,
    end_y: float | None = None,
    duration_ms: int = 500,
    web_port: int = 80,
    timeout_ms: int = 15_000,
    settle_ms: int = 1000,
    browser_channel: str = "chromium",
    captures_dir: str = "captures",
    capture_name: str | None = None,
    webcontrol_probe: WebControlProbe | None = None,
    browser_interaction: BrowserInteraction | None = None,
) -> dict:
    if confirm_input is not True:
        raise ValueError(
            "scope_webcontrol_input requires confirm_input=True because it "
            "sends remote front-panel input."
        )
    if not isinstance(expected_effect, str) or not expected_effect.strip():
        raise ValueError("expected_effect must describe the intended UI change.")
    expected_effect = expected_effect.strip()
    if len(expected_effect) > 500:
        raise ValueError("expected_effect must not exceed 500 characters.")
    if isinstance(settle_ms, bool) or not 0 <= settle_ms <= 30_000:
        raise ValueError("settle_ms must be between 0 and 30000.")
    validate_browser_channel(browser_channel)
    validate_webcontrol_action(action, x, y, end_x, end_y, duration_ms)

    discovery = scope_webcontrol_status(
        host=host,
        web_port=web_port,
        timeout_ms=timeout_ms,
        webcontrol_probe=webcontrol_probe,
    )
    control_page_url = discovery.get("control_page_url")
    if not discovery.get("reachable"):
        detail = discovery.get("error", "HTTP service did not respond")
        raise RuntimeError(f"WebControl HTTP probe failed: {detail}")
    if not discovery.get("webcontrol_detected") or not control_page_url:
        raise RuntimeError(
            "WebControl page evidence or control page URL was not found."
        )
    validate_control_page_origin(control_page_url, host, web_port)

    interaction = (browser_interaction or interact_webcontrol_panel)(
        url=control_page_url,
        action=action,
        x=x,
        y=y,
        end_x=end_x,
        end_y=end_y,
        duration_ms=duration_ms,
        timeout_ms=timeout_ms,
        settle_ms=settle_ms,
        browser_channel=browser_channel,
    )
    validate_control_page_origin(interaction.page_url, host, web_port)
    for label, image in (
        ("before", interaction.before_image),
        ("after", interaction.after_image),
    ):
        if not image.startswith(b"\x89PNG\r\n\x1a\n"):
            raise RuntimeError(
                f"Playwright WebControl {label} evidence is not PNG data."
            )
    if interaction.width <= 0 or interaction.height <= 0:
        raise RuntimeError("Playwright WebControl input has invalid dimensions.")
    if interaction.keyframes_before < 1:
        raise RuntimeError("WebControl input did not observe a pre-action keyframe.")
    if interaction.keyframes_after <= interaction.keyframes_before:
        raise RuntimeError(
            "WebControl input did not observe a new post-action keyframe."
        )
    if interaction.decoded_packets_after <= interaction.decoded_packets_before:
        raise RuntimeError("WebControl video did not advance after the input action.")

    files = write_webcontrol_input_report(
        Path(captures_dir),
        interaction.before_image,
        interaction.after_image,
        host=host,
        web_port=web_port,
        control_page_url=interaction.page_url,
        selector=interaction.selector,
        width=interaction.width,
        height=interaction.height,
        browser_channel=interaction.browser_channel,
        action=interaction.action,
        x=interaction.start_x,
        y=interaction.start_y,
        end_x=interaction.end_x,
        end_y=interaction.end_y,
        duration_ms=interaction.duration_ms,
        expected_effect=expected_effect,
        decoded_packets_before=interaction.decoded_packets_before,
        decoded_packets_after=interaction.decoded_packets_after,
        keyframes_before=interaction.keyframes_before,
        keyframes_after=interaction.keyframes_after,
        capture_name=capture_name,
    )
    visual_change_detected = interaction.before_image != interaction.after_image
    return {
        "transport": "lan",
        "host": host,
        "web_port": web_port,
        "page_url": interaction.page_url,
        "page_title": interaction.page_title,
        "action": {
            "type": interaction.action,
            "coordinate_space": "panel_pixels",
            "x": interaction.start_x,
            "y": interaction.start_y,
            "end_x": interaction.end_x,
            "end_y": interaction.end_y,
            "duration_ms": interaction.duration_ms,
            "expected_effect": expected_effect,
            "confirmed": True,
        },
        "panel": {
            "selector": interaction.selector,
            "width": interaction.width,
            "height": interaction.height,
            "browser_channel": interaction.browser_channel,
            "decoded_packets_before": interaction.decoded_packets_before,
            "decoded_packets_after": interaction.decoded_packets_after,
            "keyframes_before": interaction.keyframes_before,
            "keyframes_after": interaction.keyframes_after,
        },
        "files": files,
        "discovery": discovery,
        "visual_change_detected": visual_change_detected,
        "read_only": False,
        "note": (
            "One explicitly confirmed WebControl panel input was sent. "
            "Before/after images are evidence, not proof that the expected "
            "semantic effect occurred. Prefer SCPI readback where available."
        ),
    }


def scope_identify(
    *,
    transport: str = "usb",
    resource: str | None = None,
    serial: str | None = None,
    host: str | None = None,
    port: int = 5555,
    timeout_ms: int = 5000,
    transport_factory: TransportFactory | None = None,
    resource_lister: ResourceLister | None = None,
) -> dict:
    target = _target_dict(
        transport=transport,
        resource=resource,
        serial=serial,
        host=host,
        port=port,
        timeout_ms=timeout_ms,
    )
    with open_transport(target, transport_factory, resource_lister) as scope:
        raw = identify(scope)
        instrument = parse_idn(raw)
        _validate_serial(serial, instrument)
        resolved_resource = getattr(scope, "resource", resource) or ""
    return {
        "transport": transport,
        "resource": resolved_resource,
        "instrument": instrument,
    }


def scope_status(
    *,
    channel: int = 1,
    transport: str = "usb",
    resource: str | None = None,
    serial: str | None = None,
    host: str | None = None,
    port: int = 5555,
    timeout_ms: int = 5000,
    transport_factory: TransportFactory | None = None,
    resource_lister: ResourceLister | None = None,
) -> dict:
    target = _target_dict(
        transport=transport,
        resource=resource,
        serial=serial,
        host=host,
        port=port,
        timeout_ms=timeout_ms,
    )
    with open_transport(target, transport_factory, resource_lister) as scope:
        instrument = None
        if serial is not None:
            instrument = parse_idn(identify(scope))
            _validate_serial(serial, instrument)
        status = read_status(scope, channel)
        resolved_resource = getattr(scope, "resource", resource) or ""
    result = {
        "transport": transport,
        "resource": resolved_resource,
        "channel": channel,
        "status": status,
    }
    if instrument is not None:
        result["instrument"] = instrument
    return result


def scope_configure_channel(
    *,
    channel: int = 1,
    enabled: bool | None = None,
    coupling: str | None = None,
    scale_v_per_div: float | None = None,
    offset_v: float | None = None,
    probe_ratio: float | None = None,
    transport: str = "usb",
    resource: str | None = None,
    serial: str | None = None,
    host: str | None = None,
    port: int = 5555,
    timeout_ms: int = 5000,
    transport_factory: TransportFactory | None = None,
    resource_lister: ResourceLister | None = None,
) -> dict:
    validate_position_offset(offset_v, "offset_v")
    target = _target_dict(
        transport=transport,
        resource=resource,
        serial=serial,
        host=host,
        port=port,
        timeout_ms=timeout_ms,
    )
    with open_transport(target, transport_factory, resource_lister) as scope:
        instrument = _identify_if_requested(scope, serial)
        configure_channel(
            scope,
            channel=channel,
            enabled=enabled,
            coupling=coupling,
            scale_v_per_div=scale_v_per_div,
            offset_v=offset_v,
            probe_ratio=probe_ratio,
        )
        status = read_status(scope, channel)
        resolved_resource = getattr(scope, "resource", resource) or ""
    result = _configuration_result(
        transport=transport,
        resource=resolved_resource,
        channel=channel,
        status=status,
        instrument=instrument,
    )
    if offset_v is not None:
        result["position"] = _position_result(
            axis="vertical",
            requested=offset_v,
            unit="V",
            raw=status["channel_offset"],
        )
    return result


def scope_configure_timebase(
    *,
    scale_s_per_div: float | None = None,
    offset_s: float | None = None,
    channel: int = 1,
    transport: str = "usb",
    resource: str | None = None,
    serial: str | None = None,
    host: str | None = None,
    port: int = 5555,
    timeout_ms: int = 5000,
    transport_factory: TransportFactory | None = None,
    resource_lister: ResourceLister | None = None,
) -> dict:
    validate_position_offset(offset_s, "offset_s")
    target = _target_dict(
        transport=transport,
        resource=resource,
        serial=serial,
        host=host,
        port=port,
        timeout_ms=timeout_ms,
    )
    with open_transport(target, transport_factory, resource_lister) as scope:
        instrument = _identify_if_requested(scope, serial)
        configure_timebase(scope, scale_s_per_div=scale_s_per_div, offset_s=offset_s)
        status = read_status(scope, channel)
        resolved_resource = getattr(scope, "resource", resource) or ""
    result = _configuration_result(
        transport=transport,
        resource=resolved_resource,
        channel=channel,
        status=status,
        instrument=instrument,
    )
    if offset_s is not None:
        result["position"] = _position_result(
            axis="horizontal",
            requested=offset_s,
            unit="s",
            raw=status["time_offset"],
        )
    return result


def scope_configure_trigger(
    *,
    source_channel: int | None = None,
    source: str | None = None,
    level_v: float | None = None,
    slope: str | None = None,
    mode: str | None = "EDGE",
    channel: int = 1,
    transport: str = "usb",
    resource: str | None = None,
    serial: str | None = None,
    host: str | None = None,
    port: int = 5555,
    timeout_ms: int = 5000,
    transport_factory: TransportFactory | None = None,
    resource_lister: ResourceLister | None = None,
) -> dict:
    target = _target_dict(
        transport=transport,
        resource=resource,
        serial=serial,
        host=host,
        port=port,
        timeout_ms=timeout_ms,
    )
    with open_transport(target, transport_factory, resource_lister) as scope:
        instrument = _identify_if_requested(scope, serial)
        configure_trigger(
            scope,
            source_channel=source_channel,
            source=source,
            level_v=level_v,
            slope=slope,
            mode=mode,
        )
        status = read_status(scope, channel)
        resolved_resource = getattr(scope, "resource", resource) or ""
    return _configuration_result(
        transport=transport,
        resource=resolved_resource,
        channel=channel,
        status=status,
        instrument=instrument,
    )


def scope_configure_pulse_trigger(
    *,
    condition: str,
    source_channel: int = 1,
    polarity: str = "positive",
    width_s: float | None = None,
    lower_width_s: float | None = None,
    upper_width_s: float | None = None,
    level_v: float | None = None,
    transport: str = "usb",
    resource: str | None = None,
    serial: str | None = None,
    host: str | None = None,
    port: int = 5555,
    timeout_ms: int = 5000,
    transport_factory: TransportFactory | None = None,
    resource_lister: ResourceLister | None = None,
) -> dict:
    validate_pulse_trigger_options(
        source_channel=source_channel,
        polarity=polarity,
        condition=condition,
        width_s=width_s,
        lower_width_s=lower_width_s,
        upper_width_s=upper_width_s,
        level_v=level_v,
    )
    target = _target_dict(
        transport=transport,
        resource=resource,
        serial=serial,
        host=host,
        port=port,
        timeout_ms=timeout_ms,
    )
    with open_transport(target, transport_factory, resource_lister) as scope:
        instrument = _identify_if_requested(scope, serial)
        configure_pulse_trigger(
            scope,
            source_channel=source_channel,
            polarity=polarity,
            condition=condition,
            width_s=width_s,
            lower_width_s=lower_width_s,
            upper_width_s=upper_width_s,
            level_v=level_v,
        )
        pulse_trigger = read_pulse_trigger(scope)
        trigger_status = read_trigger_status(scope)
        resolved_resource = getattr(scope, "resource", resource) or ""
    result = {
        "transport": transport,
        "resource": resolved_resource,
        "channel": source_channel,
        "trigger_status": trigger_status,
        "pulse_trigger": pulse_trigger,
    }
    if instrument is not None:
        result["instrument"] = instrument
    return result


def scope_configure_acquisition(
    *,
    acquisition_type: str | None = None,
    memory_depth: str | int | None = None,
    averages: int | None = None,
    channel: int = 1,
    transport: str = "usb",
    resource: str | None = None,
    serial: str | None = None,
    host: str | None = None,
    port: int = 5555,
    timeout_ms: int = 5000,
    transport_factory: TransportFactory | None = None,
    resource_lister: ResourceLister | None = None,
) -> dict:
    target = _target_dict(
        transport=transport,
        resource=resource,
        serial=serial,
        host=host,
        port=port,
        timeout_ms=timeout_ms,
    )
    with open_transport(target, transport_factory, resource_lister) as scope:
        instrument = _identify_if_requested(scope, serial)
        configure_acquisition(
            scope,
            acquisition_type=acquisition_type,
            memory_depth=memory_depth,
            averages=averages,
        )
        status = read_status(scope, channel)
        resolved_resource = getattr(scope, "resource", resource) or ""
    return _configuration_result(
        transport=transport,
        resource=resolved_resource,
        channel=channel,
        status=status,
        instrument=instrument,
    )


def scope_measure(
    *,
    channel: int = 1,
    channels: list[int] | None = None,
    measurements: list[str] | None = None,
    transport: str = "usb",
    resource: str | None = None,
    serial: str | None = None,
    host: str | None = None,
    port: int = 5555,
    timeout_ms: int = 5000,
    transport_factory: TransportFactory | None = None,
    resource_lister: ResourceLister | None = None,
) -> dict:
    selected_channels = validate_measurement_channels(channel, channels)
    normalized_measurements = validate_measurement_names(measurements)
    target = _target_dict(
        transport=transport,
        resource=resource,
        serial=serial,
        host=host,
        port=port,
        timeout_ms=timeout_ms,
    )
    with open_transport(target, transport_factory, resource_lister) as scope:
        instrument = _identify_if_requested(scope, serial)
        channel_results = [
            {
                "channel": selected_channel,
                "measurements": read_measurements(
                    scope,
                    channel=selected_channel,
                    measurements=normalized_measurements,
                ),
            }
            for selected_channel in selected_channels
        ]
        resolved_resource = getattr(scope, "resource", resource) or ""
    if channels is None:
        result = {
            "transport": transport,
            "resource": resolved_resource,
            "channel": selected_channels[0],
            "measurements": channel_results[0]["measurements"],
        }
    else:
        result = {
            "transport": transport,
            "resource": resolved_resource,
            "channels": selected_channels,
            "channel_results": channel_results,
        }
    if instrument is not None:
        result["instrument"] = instrument
    return result


def scope_measure_statistics(
    *,
    action: str,
    channel: int = 1,
    measurement: str = "frequency",
    sample_count: int = 1000,
    transport: str = "usb",
    resource: str | None = None,
    serial: str | None = None,
    host: str | None = None,
    port: int = 5555,
    timeout_ms: int = 5000,
    transport_factory: TransportFactory | None = None,
    resource_lister: ResourceLister | None = None,
) -> dict:
    action, channel, measurement, sample_count = (
        validate_measurement_statistics_request(
            action=action,
            channel=channel,
            measurement=measurement,
            sample_count=sample_count,
        )
    )
    target = _target_dict(
        transport=transport,
        resource=resource,
        serial=serial,
        host=host,
        port=port,
        timeout_ms=timeout_ms,
    )
    with open_transport(target, transport_factory, resource_lister) as scope:
        instrument = _identify_if_requested(scope, serial)
        if action == "read":
            operation = read_measurement_statistics(
                scope,
                channel=channel,
                measurement=measurement,
            )
        else:
            operation = configure_measurement_statistics(
                scope,
                action=action,
                channel=channel,
                measurement=measurement,
                sample_count=sample_count,
            )
        resolved_resource = getattr(scope, "resource", resource) or ""

    result = {
        "transport": transport,
        "resource": resolved_resource,
        "action": action,
        **operation,
        "note": (
            "Statistics reads are immediate bounded snapshots; start and reset "
            "return without waiting for the configured sample count. Reset "
            "clears all active measurement statistics."
        ),
    }
    if instrument is not None:
        result["instrument"] = instrument
    return result


def scope_measure_timing(
    *,
    source_channel_a: int,
    source_channel_b: int,
    measurements: list[str] | None = None,
    transport: str = "usb",
    resource: str | None = None,
    serial: str | None = None,
    host: str | None = None,
    port: int = 5555,
    timeout_ms: int = 5000,
    transport_factory: TransportFactory | None = None,
    resource_lister: ResourceLister | None = None,
) -> dict:
    source_channel_a, source_channel_b, normalized_measurements = (
        validate_timing_measurement_request(
            source_channel_a=source_channel_a,
            source_channel_b=source_channel_b,
            measurements=measurements,
        )
    )
    target = _target_dict(
        transport=transport,
        resource=resource,
        serial=serial,
        host=host,
        port=port,
        timeout_ms=timeout_ms,
    )
    with open_transport(target, transport_factory, resource_lister) as scope:
        instrument = _identify_if_requested(scope, serial)
        values = read_timing_measurements(
            scope,
            source_channel_a=source_channel_a,
            source_channel_b=source_channel_b,
            measurements=normalized_measurements,
        )
        resolved_resource = getattr(scope, "resource", resource) or ""
    result = {
        "transport": transport,
        "resource": resolved_resource,
        "source_channel_a": source_channel_a,
        "source_channel_b": source_channel_b,
        "measurements": values,
    }
    if instrument is not None:
        result["instrument"] = instrument
    return result


def scope_cursor_measure(
    *,
    mode: str = "manual",
    axis: str = "time",
    source_channel: int = 1,
    source_channel_b: int | None = None,
    cursor_a: float | None = None,
    cursor_b: float | None = None,
    settle_s: float = 0.5,
    transport: str = "usb",
    resource: str | None = None,
    serial: str | None = None,
    host: str | None = None,
    port: int = 5555,
    timeout_ms: int = 5000,
    transport_factory: TransportFactory | None = None,
    resource_lister: ResourceLister | None = None,
) -> dict:
    validate_cursor_options(
        mode=mode,
        axis=axis,
        source_channel=source_channel,
        source_channel_b=source_channel_b,
        cursor_a=cursor_a,
        cursor_b=cursor_b,
        settle_s=settle_s,
    )
    target = _target_dict(
        transport=transport,
        resource=resource,
        serial=serial,
        host=host,
        port=port,
        timeout_ms=timeout_ms,
    )
    with open_transport(target, transport_factory, resource_lister) as scope:
        instrument = _identify_if_requested(scope, serial)
        cursor = configure_cursor_measurement(
            scope,
            mode=mode,
            axis=axis,
            source_channel=source_channel,
            source_channel_b=source_channel_b,
            cursor_a=cursor_a,
            cursor_b=cursor_b,
            settle_s=settle_s,
        )
        resolved_resource = getattr(scope, "resource", resource) or ""
    result = {
        "transport": transport,
        "resource": resolved_resource,
        "requested": {
            "mode": mode,
            "axis": axis,
            "source_channel": source_channel,
            "source_channel_b": source_channel_b,
            "cursor_a": cursor_a,
            "cursor_b": cursor_b,
            "settle_s": settle_s,
        },
        "cursor": cursor,
        "note": (
            "Cursor configuration changes the oscilloscope display. In track "
            "mode, selecting a source can automatically enable that channel."
        ),
    }
    if instrument is not None:
        result["instrument"] = instrument
    return result


def scope_configure_lan_static(
    *,
    ip_address: str,
    subnet_mask: str = "255.255.255.0",
    gateway: str | None = None,
    dns: str | None = None,
    confirm_network_change: bool = False,
    transport: str = "usb",
    resource: str | None = None,
    serial: str | None = None,
    host: str | None = None,
    port: int = 5555,
    timeout_ms: int = 5000,
    transport_factory: TransportFactory | None = None,
    resource_lister: ResourceLister | None = None,
) -> dict:
    if not confirm_network_change:
        raise ValueError(
            "scope_configure_lan_static changes oscilloscope network settings. "
            "Pass confirm_network_change=True only after the human operator "
            "confirms the target IP/subnet/gateway values."
        )
    target = _target_dict(
        transport=transport,
        resource=resource,
        serial=serial,
        host=host,
        port=port,
        timeout_ms=timeout_ms,
    )
    with open_transport(target, transport_factory, resource_lister) as scope:
        instrument = parse_idn(identify(scope))
        _validate_serial(serial, instrument)
        configure_lan_static(
            scope,
            ip_address=ip_address,
            subnet_mask=subnet_mask,
            gateway=gateway,
            dns=dns,
            apply=True,
        )
        lan_status = read_lan_status(scope)
        resolved_resource = getattr(scope, "resource", resource) or ""
    return {
        "transport": transport,
        "resource": resolved_resource,
        "instrument": instrument,
        "lan_status": lan_status,
        "note": "Static LAN settings were written and :LAN:APPLy was sent. Verify reachability from the host with ARP/ping and the expected SCPI port.",
    }


def scope_network_status(
    *,
    verify_lan: bool = True,
    transport: str = "usb",
    resource: str | None = None,
    serial: str | None = None,
    host: str | None = None,
    port: int = 5555,
    timeout_ms: int = 5000,
    transport_factory: TransportFactory | None = None,
    resource_lister: ResourceLister | None = None,
) -> dict:
    """Read LAN settings without changing them and optionally verify LAN identity."""

    if not isinstance(verify_lan, bool):
        raise ValueError("verify_lan must be a boolean.")
    target = _target_dict(
        transport=transport,
        resource=resource,
        serial=serial,
        host=host,
        port=port,
        timeout_ms=timeout_ms,
    )
    with open_transport(target, transport_factory, resource_lister) as scope:
        instrument = parse_idn(identify(scope))
        _validate_serial(serial, instrument)
        lan_status = _normalize_lan_status(read_lan_status(scope))
        resolved_resource = getattr(scope, "resource", resource) or ""

    verification = _verify_lan_status(
        lan_status,
        instrument=instrument,
        port=port,
        timeout_ms=timeout_ms,
        verify_lan=verify_lan,
        transport_factory=transport_factory,
    )
    return {
        "transport": transport,
        "resource": resolved_resource,
        "instrument": instrument,
        "lan_status": lan_status,
        "lan_verification": verification,
        "read_only": True,
        "note": (
            "LAN settings were queried without writing configuration or sending "
            ":LAN:APPLy. LAN identity is authoritative only when reachable and "
            "identity_match are both true."
        ),
    }


def _normalize_lan_status(raw: dict[str, str]) -> dict:
    values = {key: value.strip().strip('"') for key, value in raw.items()}
    dhcp = _parse_scpi_switch(values.get("dhcp", ""))
    auto_ip = _parse_scpi_switch(values.get("auto_ip", ""))
    manual = _parse_scpi_switch(values.get("manual", ""))
    if manual is True:
        mode = "manual"
    elif dhcp is True:
        mode = "dhcp"
    elif auto_ip is True:
        mode = "auto_ip"
    else:
        mode = "unknown"
    status = values.get("status", "")
    return {
        "status": status,
        "connected": status.upper() == "CONNECTED",
        "mode": mode,
        "dhcp": dhcp,
        "auto_ip": auto_ip,
        "manual": manual,
        "ip_address": values.get("ip_address", ""),
        "subnet_mask": values.get("subnet_mask", ""),
        "gateway": values.get("gateway", ""),
        "dns": values.get("dns", ""),
        "mac": values.get("mac", ""),
        "raw": dict(raw),
    }


def _parse_scpi_switch(value: str) -> bool | None:
    normalized = value.strip().upper()
    if normalized in {"1", "ON", "TRUE"}:
        return True
    if normalized in {"0", "OFF", "FALSE"}:
        return False
    return None


def _verify_lan_status(
    lan_status: dict,
    *,
    instrument: dict[str, str],
    port: int,
    timeout_ms: int,
    verify_lan: bool,
    transport_factory: TransportFactory | None,
) -> dict:
    host = lan_status.get("ip_address", "")
    result = {
        "attempted": False,
        "host": host,
        "port": port,
        "reachable": False,
        "identity_match": None,
    }
    if not verify_lan:
        result["reason"] = "LAN identity verification was disabled by the caller."
        return result
    if not lan_status.get("connected") or not _is_usable_lan_address(host):
        result["reason"] = (
            "The instrument did not report a connected, usable LAN IPv4 address."
        )
        return result

    result["attempted"] = True
    lan_target = _target_dict(
        transport="lan",
        resource=None,
        serial=None,
        host=host,
        port=port,
        timeout_ms=timeout_ms,
    )
    try:
        with open_transport(lan_target, transport_factory) as scope:
            lan_instrument = parse_idn(identify(scope))
    except Exception as exc:
        result["error_type"] = type(exc).__name__
        result["error"] = str(exc)
        return result

    result["reachable"] = True
    result["instrument"] = lan_instrument
    result["identity_match"] = bool(
        instrument.get("serial")
        and lan_instrument.get("serial") == instrument.get("serial")
    )
    return result


def _is_usable_lan_address(value: str) -> bool:
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return False
    return bool(
        address.version == 4
        and not address.is_unspecified
        and not address.is_multicast
        and not address.is_loopback
    )


def scope_autoscale(
    *,
    channel: int = 1,
    confirm_physical_setup: bool = False,
    wait_s: float = 3.0,
    transport: str = "usb",
    resource: str | None = None,
    serial: str | None = None,
    host: str | None = None,
    port: int = 5555,
    timeout_ms: int = 10000,
    transport_factory: TransportFactory | None = None,
    resource_lister: ResourceLister | None = None,
) -> dict:
    if not confirm_physical_setup:
        raise ValueError(
            "scope_autoscale changes oscilloscope settings. Pass "
            "confirm_physical_setup=True only after the human operator confirms "
            "the physical probing and signal are safe for autoscale."
        )
    target = _target_dict(
        transport=transport,
        resource=resource,
        serial=serial,
        host=host,
        port=port,
        timeout_ms=timeout_ms,
    )
    with open_transport(target, transport_factory, resource_lister) as scope:
        instrument = _identify_if_requested(scope, serial)
        autoscale(scope, wait_s=wait_s)
        status = read_status(scope, channel)
        resolved_resource = getattr(scope, "resource", resource) or ""
    result = {
        "transport": transport,
        "resource": resolved_resource,
        "channel": channel,
        "status": status,
        "note": "Autoscale is a starting point only; use the returned readback status before deciding final settings.",
    }
    if instrument is not None:
        result["instrument"] = instrument
    return result


def scope_control(
    *,
    action: str,
    channel: int = 1,
    wait_s: float = 0.5,
    transport: str = "usb",
    resource: str | None = None,
    serial: str | None = None,
    host: str | None = None,
    port: int = 5555,
    timeout_ms: int = 5000,
    transport_factory: TransportFactory | None = None,
    resource_lister: ResourceLister | None = None,
) -> dict:
    if wait_s < 0:
        raise ValueError("wait_s must be non-negative.")
    target = _target_dict(
        transport=transport,
        resource=resource,
        serial=serial,
        host=host,
        port=port,
        timeout_ms=timeout_ms,
    )
    with open_transport(target, transport_factory, resource_lister) as scope:
        instrument = _identify_if_requested(scope, serial)
        control_acquisition(scope, action)
        if wait_s:
            time.sleep(wait_s)
        status = read_status(scope, channel)
        resolved_resource = getattr(scope, "resource", resource) or ""
    result = {
        "transport": transport,
        "resource": resolved_resource,
        "channel": channel,
        "action": action,
        "wait_s": wait_s,
        "status": status,
    }
    if instrument is not None:
        result["instrument"] = instrument
    return result


def scope_capture_single(
    *,
    channel: int = 1,
    channels: list[int] | None = None,
    points: int = 1000,
    trigger_timeout_s: float = 10.0,
    poll_interval_s: float = 0.1,
    run_after_capture: bool = False,
    captures_dir: str = "captures",
    capture_name: str | None = None,
    transport: str = "usb",
    resource: str | None = None,
    serial: str | None = None,
    host: str | None = None,
    port: int = 5555,
    timeout_ms: int = 5000,
    include_screenshot: bool = True,
    screenshot_method: str = "auto",
    transport_factory: TransportFactory | None = None,
    resource_lister: ResourceLister | None = None,
    monotonic: Callable[[], float] | None = None,
    sleep: Callable[[float], None] | None = None,
    _before_arm: Callable[[BaseTransport], dict[str, object]] | None = None,
    _stopped_evidence: Callable[
        [BaseTransport, dict[str, str], dict[str, str], str], dict[str, object]
    ]
    | None = None,
) -> dict:
    requested_channels = validate_measurement_channels(channel, channels)
    multichannel = channels is not None
    if multichannel and len(requested_channels) < 2:
        raise ValueError("channels must contain at least two channels.")
    primary_channel = requested_channels[0]
    if points <= 0:
        raise ValueError("points must be positive.")
    if points > 100_000:
        raise ValueError("single capture is limited to 100000 screen points.")
    if (
        isinstance(trigger_timeout_s, bool)
        or not isinstance(trigger_timeout_s, (int, float))
        or not 0.1 <= trigger_timeout_s <= 300
    ):
        raise ValueError(
            "trigger_timeout_s must be between 0.1 and 300 seconds."
        )
    validate_single_wait_options(trigger_timeout_s, poll_interval_s)
    if not isinstance(run_after_capture, bool):
        raise ValueError("run_after_capture must be a boolean.")

    monotonic_fn = monotonic or time.monotonic
    sleep_fn = sleep or time.sleep
    target = _target_dict(
        transport=transport,
        resource=resource,
        serial=serial,
        host=host,
        port=port,
        timeout_ms=timeout_ms,
    )
    with open_transport(target, transport_factory, resource_lister) as scope:
        idn_raw = identify(scope)
        instrument = parse_idn(idn_raw)
        _validate_serial(serial, instrument)
        if multichannel:
            status_before = {
                str(item): read_status(scope, item) for item in requested_channels
            }
            disabled_channels = [
                item
                for item in requested_channels
                if status_before[str(item)]["channel_display"].strip().upper()
                not in {"1", "ON"}
            ]
            if disabled_channels:
                disabled = ", ".join(f"CH{item}" for item in disabled_channels)
                raise ValueError(
                    "Synchronized screen capture requires selected channels to be "
                    f"displayed; enable {disabled} first."
                )
        else:
            status_before = read_status(scope, primary_channel)
        trigger_configuration = _before_arm(scope) if _before_arm else None
        wait_result = arm_single_and_wait(
            scope,
            timeout_s=trigger_timeout_s,
            poll_interval_s=poll_interval_s,
            monotonic=monotonic_fn,
            sleep=sleep_fn,
        )
        if wait_result.timed_out:
            sleep_fn(0.2)
        status = read_status(scope, primary_channel)
        resolved_resource = getattr(scope, "resource", resource) or ""

        if not wait_result.triggered:
            timeout_result = {
                "transport": transport,
                "resource": resolved_resource,
                "instrument": instrument,
                **asdict(wait_result),
                "trigger_timeout_s": trigger_timeout_s,
                "poll_interval_s": poll_interval_s,
                "requested_points": points,
                "status_before": status_before,
                "status": status,
                "run_after_capture_requested": run_after_capture,
                "run_after_capture": False,
                "note": (
                    "Single acquisition timed out. The tool sent STOP and "
                    "did not capture waveform data or restore RUN."
                ),
            }
            if multichannel:
                timeout_result["channels"] = requested_channels
            else:
                timeout_result["channel"] = primary_channel
            if trigger_configuration is not None:
                timeout_result["trigger_configuration"] = trigger_configuration
            return timeout_result

        waveform = None
        waveforms = []
        capture_trigger_statuses = []
        screen_image = None
        resolved_screenshot_method = None
        screenshot_error = None
        capture_error = None
        stopped_evidence = None
        try:
            if multichannel:
                for item in requested_channels:
                    waveforms.append(read_screen_waveform(scope, item, points))
                    trigger_status = read_trigger_status(scope)
                    capture_trigger_statuses.append(
                        {"channel": item, "trigger_status": trigger_status}
                    )
                    if trigger_status != "STOP":
                        raise RuntimeError(
                            "Oscilloscope left STOP while reading synchronized "
                            f"channels; CH{item} readback was {trigger_status!r}."
                        )
            else:
                waveform = read_screen_waveform(scope, primary_channel, points)
            if _stopped_evidence is not None:
                stopped_evidence = _stopped_evidence(
                    scope,
                    instrument,
                    status,
                    resolved_resource,
                )
            if include_screenshot:
                try:
                    screen_image, resolved_screenshot_method = capture_screen_image(
                        scope,
                        method=screenshot_method,
                    )
                except Exception as exc:
                    screenshot_error = str(exc)
        except Exception as exc:
            capture_error = exc

        status_after_restore = None
        restore_error = None
        if run_after_capture:
            try:
                status_after_restore = _restore_run_and_read_status(
                    scope,
                    channel=primary_channel,
                    monotonic=monotonic_fn,
                    sleep=sleep_fn,
                )
            except Exception as exc:
                restore_error = str(exc)

        if capture_error is not None:
            if restore_error:
                raise RuntimeError(
                    "Single capture failed and RUN restoration also failed: "
                    f"{restore_error}"
                ) from capture_error
            raise capture_error

    if not multichannel and waveform is None:
        raise RuntimeError("Single capture completed without waveform data.")
    if multichannel and len(waveforms) != len(requested_channels):
        raise RuntimeError("Single capture completed without all channel waveforms.")

    wait_metadata = asdict(wait_result)
    operation = {
        "type": (
            "pulse_width_single_multichannel_capture"
            if multichannel and trigger_configuration is not None
            else "single_trigger_multichannel_capture"
            if multichannel
            else "pulse_width_single_capture"
            if trigger_configuration is not None
            else "single_trigger_capture"
        ),
        **wait_metadata,
        "trigger_timeout_s": trigger_timeout_s,
        "poll_interval_s": poll_interval_s,
        "requested_points": points,
        "status_before": status_before,
        "run_after_capture_requested": run_after_capture,
        "status_after_restore": status_after_restore,
        "restore_error": restore_error,
    }
    if trigger_configuration is not None:
        operation["trigger_configuration"] = trigger_configuration
    if stopped_evidence is not None:
        operation["memory_evidence"] = stopped_evidence
    if multichannel:
        operation["channels"] = requested_channels
        operation["capture_trigger_statuses"] = capture_trigger_statuses
        operation["event_coherence"] = {
            "single_arm_count": 1,
            "stopped_during_all_reads": all(
                item["trigger_status"] == "STOP"
                for item in capture_trigger_statuses
            ),
            "read_order": requested_channels,
        }
        report = write_multichannel_capture_report(
            Path(captures_dir),
            waveforms,
            capture_name=capture_name,
            instrument=instrument,
            status=status,
            screen_image=screen_image,
            screen_image_format="png",
            screenshot_method=resolved_screenshot_method,
            operation=operation,
        )
        result = {
            "transport": transport,
            "resource": resolved_resource,
            "instrument": instrument,
            "channels": requested_channels,
            **wait_metadata,
            "trigger_timeout_s": trigger_timeout_s,
            "poll_interval_s": poll_interval_s,
            "requested_points": points,
            "alignment": report["alignment"],
            "channel_results": report["channel_results"],
            "event_coherence": operation["event_coherence"],
            "capture_trigger_statuses": capture_trigger_statuses,
            "status_before": status_before,
            "status": status,
            "run_after_capture_requested": run_after_capture,
            "run_after_capture": (
                run_after_capture
                and restore_error is None
                and status_after_restore is not None
                and status_after_restore.get("trigger_status") != "STOP"
            ),
            "files": report["files"],
            "note": (
                "One SINGLE acquisition reached STOP, and each selected channel "
                "was read sequentially from that frozen event. The scope remains "
                "stopped unless run_after_capture was explicitly requested."
            ),
        }
        if resolved_screenshot_method:
            result["screenshot_method"] = resolved_screenshot_method
        if screenshot_error:
            result["screenshot_error"] = screenshot_error
        if status_after_restore is not None:
            result["status_after_restore"] = status_after_restore
        if restore_error:
            result["restore_error"] = restore_error
        if trigger_configuration is not None:
            result["trigger_configuration"] = trigger_configuration
        if stopped_evidence is not None:
            result["memory_evidence"] = stopped_evidence
        return result

    report = write_capture_report(
        Path(captures_dir),
        waveform,
        capture_name=capture_name,
        instrument=instrument,
        status=status,
        screen_image=screen_image,
        screen_image_format="png",
        screenshot_method=resolved_screenshot_method,
        operation=operation,
    )
    result = {
        "transport": transport,
        "resource": resolved_resource,
        "instrument": instrument,
        "channel": primary_channel,
        **wait_metadata,
        "trigger_timeout_s": trigger_timeout_s,
        "poll_interval_s": poll_interval_s,
        "requested_points": points,
        "points": report.points,
        "time_span_s": report.time_span_s,
        "x_increment_s": report.x_increment_s,
        "summary": report.summary,
        "status_before": status_before,
        "status": status,
        "run_after_capture_requested": run_after_capture,
        "run_after_capture": (
            run_after_capture
            and restore_error is None
            and status_after_restore is not None
            and status_after_restore.get("trigger_status") != "STOP"
        ),
        "files": asdict(report.files),
        "note": (
            "Single acquisition reached STOP and screen waveform evidence "
            "was saved. The scope remains stopped unless run_after_capture "
            "was explicitly requested."
        ),
    }
    if resolved_screenshot_method:
        result["screenshot_method"] = resolved_screenshot_method
    if screenshot_error:
        result["screenshot_error"] = screenshot_error
    if status_after_restore is not None:
        result["status_after_restore"] = status_after_restore
    if restore_error:
        result["restore_error"] = restore_error
    if trigger_configuration is not None:
        result["trigger_configuration"] = trigger_configuration
    if stopped_evidence is not None:
        result["memory_evidence"] = stopped_evidence
    return result


def scope_capture_pulse(
    *,
    condition: str,
    source_channel: int = 1,
    polarity: str = "positive",
    width_s: float | None = None,
    lower_width_s: float | None = None,
    upper_width_s: float | None = None,
    level_v: float | None = None,
    channels: list[int] | None = None,
    points: int = 1000,
    memory_points: int | None = None,
    memory_start: int = 1,
    memory_max_points: int = 100_000,
    memory_chunk_points: int = 100_000,
    memory_max_duration_s: float = 60.0,
    memory_max_capture_bytes: int = 134_217_728,
    trigger_timeout_s: float = 10.0,
    poll_interval_s: float = 0.1,
    run_after_capture: bool = False,
    captures_dir: str = "captures",
    capture_name: str | None = None,
    transport: str = "usb",
    resource: str | None = None,
    serial: str | None = None,
    host: str | None = None,
    port: int = 5555,
    timeout_ms: int = 5000,
    include_screenshot: bool = True,
    screenshot_method: str = "auto",
    transport_factory: TransportFactory | None = None,
    resource_lister: ResourceLister | None = None,
    monotonic: Callable[[], float] | None = None,
    sleep: Callable[[float], None] | None = None,
) -> dict:
    validate_pulse_trigger_options(
        source_channel=source_channel,
        polarity=polarity,
        condition=condition,
        width_s=width_s,
        lower_width_s=lower_width_s,
        upper_width_s=upper_width_s,
        level_v=level_v,
    )
    requested_channels = validate_measurement_channels(source_channel, channels)
    if channels is not None and source_channel not in requested_channels:
        raise ValueError("channels must include source_channel for pulse evidence.")
    if memory_points is not None:
        _validate_memory_capture_options(
            start=memory_start,
            points=memory_points,
            max_points=memory_max_points,
            chunk_points=memory_chunk_points,
            max_duration_s=memory_max_duration_s,
            max_capture_bytes=memory_max_capture_bytes,
            max_points_label="memory_max_points",
        )

    event_id = uuid.uuid4().hex if memory_points is not None else None
    effective_capture_name = capture_name
    if event_id is not None and effective_capture_name is None:
        effective_capture_name = f"pulse_event_{event_id[:12]}"

    def configure_before_arm(scope: BaseTransport) -> dict[str, object]:
        configure_pulse_trigger(
            scope,
            source_channel=source_channel,
            polarity=polarity,
            condition=condition,
            width_s=width_s,
            lower_width_s=lower_width_s,
            upper_width_s=upper_width_s,
            level_v=level_v,
        )
        return read_pulse_trigger(scope)

    def capture_stopped_memory(
        scope: BaseTransport,
        instrument: dict[str, str],
        status: dict[str, str],
        resolved_resource: str,
    ) -> dict[str, object]:
        if memory_points is None or event_id is None or effective_capture_name is None:
            raise RuntimeError("Stopped memory callback was used without memory options.")
        trigger_readback = read_pulse_trigger(scope)
        operation = {
            "type": "pulse_width_single_memory_evidence",
            "event_id": event_id,
            "same_single_event": True,
            "single_arm_count": 1,
            "trigger_configuration": trigger_readback,
            "status_before_memory": status,
        }
        memory = _capture_memory_from_open_scope(
            scope,
            channel=source_channel,
            start=memory_start,
            points=memory_points,
            max_points=memory_max_points,
            chunk_points=memory_chunk_points,
            max_duration_s=memory_max_duration_s,
            max_capture_bytes=memory_max_capture_bytes,
            stop_before_capture=False,
            captures_root=Path(captures_dir) / effective_capture_name,
            capture_name="memory",
            instrument=instrument,
            resource=resolved_resource,
            monotonic=monotonic or time.monotonic,
            operation=operation,
        )
        memory["event_id"] = event_id
        memory["same_single_event"] = True
        return memory

    result = scope_capture_single(
        channel=source_channel,
        channels=channels,
        points=points,
        trigger_timeout_s=trigger_timeout_s,
        poll_interval_s=poll_interval_s,
        run_after_capture=run_after_capture,
        captures_dir=captures_dir,
        capture_name=effective_capture_name,
        transport=transport,
        resource=resource,
        serial=serial,
        host=host,
        port=port,
        timeout_ms=timeout_ms,
        include_screenshot=include_screenshot,
        screenshot_method=screenshot_method,
        transport_factory=transport_factory,
        resource_lister=resource_lister,
        monotonic=monotonic,
        sleep=sleep,
        _before_arm=configure_before_arm,
        _stopped_evidence=(capture_stopped_memory if memory_points is not None else None),
    )
    result["note"] = (
        result.get("note", "")
        + " The pulse-width trigger remains configured after this operation; "
        "restore or reconfigure it explicitly when finished."
    ).strip()
    return result


def scope_acquire_screen(
    *,
    channel: int = 1,
    points: int = 1000,
    captures_dir: str = "captures",
    capture_name: str | None = None,
    transport: str = "usb",
    resource: str | None = None,
    serial: str | None = None,
    host: str | None = None,
    port: int = 5555,
    timeout_ms: int = 5000,
    include_screenshot: bool = True,
    screenshot_method: str = "auto",
    transport_factory: TransportFactory | None = None,
    resource_lister: ResourceLister | None = None,
) -> dict:
    if points <= 0:
        raise ValueError("points must be positive.")
    if points > 100_000:
        raise ValueError("screen acquisition is limited to 100000 points in the MVP.")

    target = _target_dict(
        transport=transport,
        resource=resource,
        serial=serial,
        host=host,
        port=port,
        timeout_ms=timeout_ms,
    )
    with open_transport(target, transport_factory, resource_lister) as scope:
        idn_raw = identify(scope)
        instrument = parse_idn(idn_raw)
        _validate_serial(serial, instrument)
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
        operation={
            "type": "screen_waveform_capture",
            "requested_points": points,
        },
    )
    result = {
        "transport": transport,
        "resource": resolved_resource,
        "instrument": instrument,
        "channel": channel,
        "requested_points": points,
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


def scope_acquire_memory(
    *,
    channel: int = 1,
    start: int = 1,
    points: int = 10_000,
    max_points: int = 100_000,
    chunk_points: int = 100_000,
    max_duration_s: float = 60.0,
    max_capture_bytes: int = 134_217_728,
    stop_before_capture: bool = False,
    captures_dir: str = "captures",
    capture_name: str | None = None,
    transport: str = "usb",
    resource: str | None = None,
    serial: str | None = None,
    host: str | None = None,
    port: int = 5555,
    timeout_ms: int = 15000,
    transport_factory: TransportFactory | None = None,
    resource_lister: ResourceLister | None = None,
    monotonic: Callable[[], float] | None = None,
) -> dict:
    _validate_memory_capture_options(
        start=start,
        points=points,
        max_points=max_points,
        chunk_points=chunk_points,
        max_duration_s=max_duration_s,
        max_capture_bytes=max_capture_bytes,
    )

    monotonic_fn = monotonic or time.monotonic
    started_at = monotonic_fn()

    target = _target_dict(
        transport=transport,
        resource=resource,
        serial=serial,
        host=host,
        port=port,
        timeout_ms=timeout_ms,
    )
    with open_transport(target, transport_factory, resource_lister) as scope:
        idn_raw = identify(scope)
        instrument = parse_idn(idn_raw)
        _validate_serial(serial, instrument)
        resolved_resource = getattr(scope, "resource", resource) or ""
        memory = _capture_memory_from_open_scope(
            scope,
            channel=channel,
            start=start,
            points=points,
            max_points=max_points,
            chunk_points=chunk_points,
            max_duration_s=max_duration_s,
            max_capture_bytes=max_capture_bytes,
            stop_before_capture=stop_before_capture,
            captures_root=Path(captures_dir),
            capture_name=capture_name,
            instrument=instrument,
            resource=resolved_resource,
            monotonic=monotonic_fn,
            started_at=started_at,
        )

    return {
        "transport": transport,
        "resource": resolved_resource,
        "instrument": instrument,
        **memory,
    }


def _validate_memory_capture_options(
    *,
    start: int,
    points: int,
    max_points: int,
    chunk_points: int,
    max_duration_s: float,
    max_capture_bytes: int,
    max_points_label: str = "max_points",
) -> None:
    if points <= 0:
        raise ValueError("points must be positive.")
    if start <= 0:
        raise ValueError("start must be positive.")
    if max_points <= 0:
        raise ValueError(f"{max_points_label} must be positive.")
    if max_points > 1_000_000:
        raise ValueError(f"{max_points_label} is capped at 1000000 in the MVP.")
    if points > max_points:
        raise ValueError(
            f"memory acquisition requested {points} points, above "
            f"{max_points_label}={max_points}."
        )
    if chunk_points <= 0:
        raise ValueError("chunk_points must be positive.")
    if max_duration_s <= 0:
        raise ValueError("max_duration_s must be positive.")
    if max_capture_bytes <= 0:
        raise ValueError("max_capture_bytes must be positive.")
    estimated_capture_bytes = estimate_chunked_memory_capture_bytes(points)
    if estimated_capture_bytes > max_capture_bytes:
        raise ValueError(
            "Estimated chunked capture size "
            f"{estimated_capture_bytes} exceeds max_capture_bytes={max_capture_bytes}."
        )


def _capture_memory_from_open_scope(
    scope: BaseTransport,
    *,
    channel: int,
    start: int,
    points: int,
    max_points: int,
    chunk_points: int,
    max_duration_s: float,
    max_capture_bytes: int,
    stop_before_capture: bool,
    captures_root: Path,
    capture_name: str | None,
    instrument: dict[str, str],
    resource: str,
    monotonic: Callable[[], float],
    started_at: float | None = None,
    operation: dict | None = None,
) -> dict:
    started_at = monotonic() if started_at is None else started_at
    available_points = prepare_memory_waveform_capture(
        scope,
        channel=channel,
        stop_before_capture=stop_before_capture,
    )
    requested_stop = start + points - 1
    if requested_stop > available_points:
        raise ValueError(
            f"Requested memory range {start}..{requested_stop} exceeds "
            f"available memory depth {available_points}."
        )
    status = read_status(scope, channel)

    def memory_chunks() -> Iterator[tuple[int, Waveform]]:
        current_start = start
        remaining = points
        while remaining:
            if monotonic() - started_at >= max_duration_s:
                raise TimeoutError(
                    f"Chunked memory capture exceeded max_duration_s={max_duration_s:g}."
                )
            current_points = min(chunk_points, remaining)
            waveform = read_memory_waveform_chunk(
                scope,
                channel=channel,
                start=current_start,
                points=current_points,
            )
            if monotonic() - started_at > max_duration_s:
                raise TimeoutError(
                    f"Chunked memory capture exceeded max_duration_s={max_duration_s:g}."
                )
            yield current_start, waveform
            if monotonic() - started_at > max_duration_s:
                raise TimeoutError(
                    f"Chunked memory capture exceeded max_duration_s={max_duration_s:g}."
                )
            current_start += current_points
            remaining -= current_points

    report = write_chunked_memory_capture_report(
        captures_root,
        memory_chunks(),
        expected_start=start,
        expected_points=points,
        available_points=available_points,
        chunk_points=chunk_points,
        max_capture_bytes=max_capture_bytes,
        capture_name=capture_name,
        instrument=instrument,
        status=status,
        resource=resource,
        channel=channel,
        operation=operation,
    )
    elapsed_s = max(0.0, monotonic() - started_at)
    return {
        "channel": channel,
        "capture_mode": "memory_raw",
        "start": start,
        "stop": start + report["points"] - 1,
        "requested_points": points,
        "available_points": available_points,
        "points": report["points"],
        "chunks_completed": report["chunks_completed"],
        "complete": report["complete"],
        "elapsed_s": elapsed_s,
        "time_span_s": report["time_span_s"],
        "x_increment_s": report["x_increment_s"],
        "summary": report["summary"],
        "limits": {
            **report["limits"],
            "max_points": max_points,
            "max_duration_s": max_duration_s,
        },
        "status": status,
        "files": report["files"],
        "note": (
            "Memory capture reads stopped RAW memory in bounded chunks and "
            "writes waveform data incrementally; it does not return sample "
            "arrays in the tool response."
        ),
    }


def scope_screenshot(
    *,
    captures_dir: str = "captures",
    capture_name: str | None = None,
    transport: str = "usb",
    resource: str | None = None,
    serial: str | None = None,
    host: str | None = None,
    port: int = 5555,
    timeout_ms: int = 5000,
    screenshot_method: str = "auto",
    transport_factory: TransportFactory | None = None,
    resource_lister: ResourceLister | None = None,
) -> dict:
    target = _target_dict(
        transport=transport,
        resource=resource,
        serial=serial,
        host=host,
        port=port,
        timeout_ms=timeout_ms,
    )
    with open_transport(target, transport_factory, resource_lister) as scope:
        idn_raw = identify(scope)
        instrument = parse_idn(idn_raw)
        _validate_serial(serial, instrument)
        image, resolved_screenshot_method = capture_screen_image(
            scope,
            method=screenshot_method,
        )
        resolved_resource = getattr(scope, "resource", resource) or ""

    files = write_screenshot_report(
        Path(captures_dir),
        image,
        capture_name=capture_name,
        instrument=instrument,
        resource=resolved_resource,
        image_format="png",
        screenshot_method=resolved_screenshot_method,
    )
    return {
        "transport": transport,
        "resource": resolved_resource,
        "instrument": instrument,
        "image_format": "png",
        "screenshot_method": resolved_screenshot_method,
        "files": files,
    }


def _restore_run_and_read_status(
    scope: BaseTransport,
    *,
    channel: int,
    monotonic: Callable[[], float],
    sleep: Callable[[float], None],
    timeout_s: float = 5.0,
    poll_interval_s: float = 0.2,
) -> dict[str, str]:
    control_acquisition(scope, "run")
    started_at = monotonic()
    last_status = ""
    active_statuses = {"TD", "WAIT", "RUN", "AUTO"}
    while True:
        with scope.locked():
            last_status = scope.query(":TRIGger:STATus?").strip().upper()
        if last_status in active_statuses:
            status = read_status(scope, channel)
            if status.get("trigger_status", "").strip().upper() in active_statuses:
                return status
        elapsed_s = max(0.0, monotonic() - started_at)
        if elapsed_s >= timeout_s:
            raise RuntimeError(
                "RUN restoration did not leave STOP within "
                f"{timeout_s:g} seconds; last status was {last_status!r}."
            )
        sleep(min(poll_interval_s, timeout_s - elapsed_s))


@contextmanager
def open_transport(
    target: dict,
    transport_factory: TransportFactory | None = None,
    resource_lister: ResourceLister | None = None,
) -> Iterator[BaseTransport]:
    target = resolve_target(target, transport_factory, resource_lister)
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
    serial: str | None,
    host: str | None,
    port: int,
    timeout_ms: int,
) -> dict:
    return {
        "transport": transport,
        "resource": resource,
        "serial": serial,
        "host": host,
        "port": port,
        "timeout_ms": timeout_ms,
    }


def resolve_target(
    target: dict,
    transport_factory: TransportFactory | None = None,
    resource_lister: ResourceLister | None = None,
) -> dict:
    if target["transport"] != "usb":
        return dict(target)
    resolved = dict(target)
    if resolved.get("resource") is not None:
        try:
            resolved["resource"] = select_usb_resource(
                [],
                resource=resolved.get("resource"),
                serial=resolved.get("serial"),
            )
        except VisaError as exc:
            raise ValueError(str(exc)) from exc
        return resolved
    if resource_lister is None and transport_factory is not None:
        return resolved

    resources = _list_usb_resources(
        resource=resolved.get("resource"),
        timeout_ms=resolved.get("timeout_ms", 5000),
        resource_lister=resource_lister,
    )
    try:
        resolved["resource"] = select_usb_resource(
            resources,
            resource=resolved.get("resource"),
            serial=resolved.get("serial"),
        )
    except VisaError as exc:
        raise ValueError(str(exc)) from exc
    return resolved


def _list_usb_resources(
    *,
    resource: str | None,
    timeout_ms: int,
    resource_lister: ResourceLister | None,
) -> list[str]:
    if resource_lister is not None:
        return resource_lister()
    with VisaTransport(
        resource=resource,
        timeout_ms=timeout_ms,
        open_instrument=False,
    ) as scope:
        return scope.list_resources()


def _validate_serial(serial: str | None, instrument: dict[str, str]) -> None:
    if serial is None:
        return
    actual = instrument.get("serial", "")
    if actual.strip().upper() != serial.strip().upper():
        raise ValueError(
            f"Connected instrument serial {actual!r} does not match requested "
            f"serial {serial!r}."
        )


def _identify_if_requested(
    scope: BaseTransport,
    serial: str | None,
) -> dict[str, str] | None:
    if serial is None:
        return None
    instrument = parse_idn(identify(scope))
    _validate_serial(serial, instrument)
    return instrument


def _configuration_result(
    *,
    transport: str,
    resource: str,
    channel: int,
    status: dict[str, str],
    instrument: dict[str, str] | None,
) -> dict:
    result = {
        "transport": transport,
        "resource": resource,
        "channel": channel,
        "status": status,
    }
    if instrument is not None:
        result["instrument"] = instrument
    return result


def _position_result(
    *,
    axis: str,
    requested: float,
    unit: str,
    raw: str,
) -> dict[str, object]:
    try:
        value = float(raw)
        valid = math.isfinite(value)
    except (TypeError, ValueError):
        value = None
        valid = False
    return {
        "axis": axis,
        "requested": {"value": float(requested), "unit": unit},
        "readback": {
            "value": value if valid else None,
            "unit": unit,
            "raw": raw,
            "valid": valid,
        },
    }
