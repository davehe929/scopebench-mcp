"""MCP server entrypoint for scopebench-mcp."""

from __future__ import annotations

import asyncio
from typing import Literal, TypeAlias

from scopebench_mcp import tool_handlers


MeasurementName: TypeAlias = Literal[
    "frequency",
    "freq",
    "period",
    "vpp",
    "vmax",
    "max",
    "vmin",
    "min",
    "mean",
    "average",
    "rms",
    "duty",
    "positive_duty",
    "negative_duty",
    "rise_time",
    "fall_time",
]


TimingMeasurementName: TypeAlias = Literal[
    "rr_delay",
    "rf_delay",
    "fr_delay",
    "ff_delay",
    "rr_phase",
    "rf_phase",
    "fr_phase",
    "ff_phase",
]


def create_server():
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError as exc:
        raise RuntimeError(
            "The MCP Python SDK is required to run the server. "
            "Install this package with the MCP extra, for example: pip install 'mcp[cli]>=1.27,<2'."
        ) from exc

    mcp = FastMCP("scopebench-mcp")

    @mcp.tool()
    def scope_list(
        transport: str = "usb",
        resource: str | None = None,
        serial: str | None = None,
        host: str | None = None,
        port: int = 5555,
        timeout_ms: int = 5000,
    ) -> dict:
        """List discoverable or configured scope targets."""

        return tool_handlers.scope_list(
            transport=transport,
            resource=resource,
            serial=serial,
            host=host,
            port=port,
            timeout_ms=timeout_ms,
        )

    @mcp.tool()
    def scope_webcontrol_status(
        host: str,
        web_port: int = 80,
        timeout_ms: int = 3000,
    ) -> dict:
        """Probe the scope WebControl HTTP page without sending input."""

        return tool_handlers.scope_webcontrol_status(
            host=host,
            web_port=web_port,
            timeout_ms=timeout_ms,
        )

    @mcp.tool()
    async def scope_webcontrol_capture(
        host: str,
        web_port: int = 80,
        timeout_ms: int = 15_000,
        settle_ms: int = 1500,
        browser_channel: str = "chromium",
        captures_dir: str = "captures",
        capture_name: str | None = None,
    ) -> dict:
        """Capture the scope WebControl canvas without sending input."""

        return await asyncio.to_thread(
            tool_handlers.scope_webcontrol_capture,
            host=host,
            web_port=web_port,
            timeout_ms=timeout_ms,
            settle_ms=settle_ms,
            browser_channel=browser_channel,
            captures_dir=captures_dir,
            capture_name=capture_name,
        )

    @mcp.tool()
    async def scope_webcontrol_input(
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
    ) -> dict:
        """Send one confirmed WebControl pointer action with visual evidence."""

        return await asyncio.to_thread(
            tool_handlers.scope_webcontrol_input,
            host=host,
            action=action,
            x=x,
            y=y,
            expected_effect=expected_effect,
            confirm_input=confirm_input,
            end_x=end_x,
            end_y=end_y,
            duration_ms=duration_ms,
            web_port=web_port,
            timeout_ms=timeout_ms,
            settle_ms=settle_ms,
            browser_channel=browser_channel,
            captures_dir=captures_dir,
            capture_name=capture_name,
        )

    @mcp.tool()
    def scope_identify(
        transport: str = "usb",
        resource: str | None = None,
        serial: str | None = None,
        host: str | None = None,
        port: int = 5555,
        timeout_ms: int = 5000,
    ) -> dict:
        """Identify a connected oscilloscope."""

        return tool_handlers.scope_identify(
            transport=transport,
            resource=resource,
            serial=serial,
            host=host,
            port=port,
            timeout_ms=timeout_ms,
        )

    @mcp.tool()
    def scope_status(
        channel: int = 1,
        transport: str = "usb",
        resource: str | None = None,
        serial: str | None = None,
        host: str | None = None,
        port: int = 5555,
        timeout_ms: int = 5000,
    ) -> dict:
        """Read common oscilloscope status fields."""

        return tool_handlers.scope_status(
            channel=channel,
            transport=transport,
            resource=resource,
            serial=serial,
            host=host,
            port=port,
            timeout_ms=timeout_ms,
        )

    @mcp.tool()
    def scope_network_status(
        verify_lan: bool = True,
        transport: str = "usb",
        resource: str | None = None,
        serial: str | None = None,
        host: str | None = None,
        port: int = 5555,
        timeout_ms: int = 5000,
    ) -> dict:
        """Read LAN settings and optionally verify the same instrument over LAN."""

        return tool_handlers.scope_network_status(
            verify_lan=verify_lan,
            transport=transport,
            resource=resource,
            serial=serial,
            host=host,
            port=port,
            timeout_ms=timeout_ms,
        )

    @mcp.tool()
    def scope_configure_channel(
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
    ) -> dict:
        """Configure channel settings with absolute vertical-position readback."""

        return tool_handlers.scope_configure_channel(
            channel=channel,
            enabled=enabled,
            coupling=coupling,
            scale_v_per_div=scale_v_per_div,
            offset_v=offset_v,
            probe_ratio=probe_ratio,
            transport=transport,
            resource=resource,
            serial=serial,
            host=host,
            port=port,
            timeout_ms=timeout_ms,
        )

    @mcp.tool()
    def scope_configure_timebase(
        scale_s_per_div: float | None = None,
        offset_s: float | None = None,
        channel: int = 1,
        transport: str = "usb",
        resource: str | None = None,
        serial: str | None = None,
        host: str | None = None,
        port: int = 5555,
        timeout_ms: int = 5000,
    ) -> dict:
        """Configure main timebase with absolute horizontal-position readback."""

        return tool_handlers.scope_configure_timebase(
            scale_s_per_div=scale_s_per_div,
            offset_s=offset_s,
            channel=channel,
            transport=transport,
            resource=resource,
            serial=serial,
            host=host,
            port=port,
            timeout_ms=timeout_ms,
        )

    @mcp.tool()
    def scope_configure_trigger(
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
    ) -> dict:
        """Configure edge trigger settings and read back status."""

        return tool_handlers.scope_configure_trigger(
            source_channel=source_channel,
            source=source,
            level_v=level_v,
            slope=slope,
            mode=mode,
            channel=channel,
            transport=transport,
            resource=resource,
            serial=serial,
            host=host,
            port=port,
            timeout_ms=timeout_ms,
        )

    @mcp.tool()
    def scope_configure_pulse_trigger(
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
    ) -> dict:
        """Configure a strict DHO pulse-width trigger and return readback."""

        return tool_handlers.scope_configure_pulse_trigger(
            condition=condition,
            source_channel=source_channel,
            polarity=polarity,
            width_s=width_s,
            lower_width_s=lower_width_s,
            upper_width_s=upper_width_s,
            level_v=level_v,
            transport=transport,
            resource=resource,
            serial=serial,
            host=host,
            port=port,
            timeout_ms=timeout_ms,
        )

    @mcp.tool()
    def scope_configure_acquisition(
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
    ) -> dict:
        """Configure acquisition mode/depth and read back status."""

        return tool_handlers.scope_configure_acquisition(
            acquisition_type=acquisition_type,
            memory_depth=memory_depth,
            averages=averages,
            channel=channel,
            transport=transport,
            resource=resource,
            serial=serial,
            host=host,
            port=port,
            timeout_ms=timeout_ms,
        )

    @mcp.tool()
    def scope_measure(
        channel: int = 1,
        channels: list[int] | None = None,
        measurements: list[MeasurementName] | None = None,
        transport: str = "usb",
        resource: str | None = None,
        serial: str | None = None,
        host: str | None = None,
        port: int = 5555,
        timeout_ms: int = 5000,
    ) -> dict:
        """Read one or more channels without changing instrument settings."""

        return tool_handlers.scope_measure(
            channel=channel,
            channels=channels,
            measurements=measurements,
            transport=transport,
            resource=resource,
            serial=serial,
            host=host,
            port=port,
            timeout_ms=timeout_ms,
        )

    @mcp.tool()
    def scope_measure_statistics(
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
    ) -> dict:
        """Start, read, reset, or stop bounded measurement statistics."""

        return tool_handlers.scope_measure_statistics(
            action=action,
            channel=channel,
            measurement=measurement,
            sample_count=sample_count,
            transport=transport,
            resource=resource,
            serial=serial,
            host=host,
            port=port,
            timeout_ms=timeout_ms,
        )

    @mcp.tool()
    def scope_measure_timing(
        source_channel_a: int,
        source_channel_b: int,
        measurements: list[TimingMeasurementName] | None = None,
        transport: str = "usb",
        resource: str | None = None,
        serial: str | None = None,
        host: str | None = None,
        port: int = 5555,
        timeout_ms: int = 5000,
    ) -> dict:
        """Read RR/RF/FR/FF delay or phase between two analog channels."""

        return tool_handlers.scope_measure_timing(
            source_channel_a=source_channel_a,
            source_channel_b=source_channel_b,
            measurements=measurements,
            transport=transport,
            resource=resource,
            serial=serial,
            host=host,
            port=port,
            timeout_ms=timeout_ms,
        )

    @mcp.tool()
    def scope_cursor_measure(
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
    ) -> dict:
        """Configure manual or track cursors and return structured deltas."""

        return tool_handlers.scope_cursor_measure(
            mode=mode,
            axis=axis,
            source_channel=source_channel,
            source_channel_b=source_channel_b,
            cursor_a=cursor_a,
            cursor_b=cursor_b,
            settle_s=settle_s,
            transport=transport,
            resource=resource,
            serial=serial,
            host=host,
            port=port,
            timeout_ms=timeout_ms,
        )

    @mcp.tool()
    def scope_configure_lan_static(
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
    ) -> dict:
        """Configure static LAN settings, apply them, and read back LAN status."""

        return tool_handlers.scope_configure_lan_static(
            ip_address=ip_address,
            subnet_mask=subnet_mask,
            gateway=gateway,
            dns=dns,
            confirm_network_change=confirm_network_change,
            transport=transport,
            resource=resource,
            serial=serial,
            host=host,
            port=port,
            timeout_ms=timeout_ms,
        )

    @mcp.tool()
    def scope_autoscale(
        channel: int = 1,
        confirm_physical_setup: bool = False,
        wait_s: float = 3.0,
        transport: str = "usb",
        resource: str | None = None,
        serial: str | None = None,
        host: str | None = None,
        port: int = 5555,
        timeout_ms: int = 10000,
    ) -> dict:
        """Run oscilloscope autoscale, then return readback status."""

        return tool_handlers.scope_autoscale(
            channel=channel,
            confirm_physical_setup=confirm_physical_setup,
            wait_s=wait_s,
            transport=transport,
            resource=resource,
            serial=serial,
            host=host,
            port=port,
            timeout_ms=timeout_ms,
        )

    @mcp.tool()
    def scope_control(
        action: str,
        channel: int = 1,
        wait_s: float = 0.5,
        transport: str = "usb",
        resource: str | None = None,
        serial: str | None = None,
        host: str | None = None,
        port: int = 5555,
        timeout_ms: int = 5000,
    ) -> dict:
        """Run, stop, or single-shot the oscilloscope, then return readback status."""

        return tool_handlers.scope_control(
            action=action,
            channel=channel,
            wait_s=wait_s,
            transport=transport,
            resource=resource,
            serial=serial,
            host=host,
            port=port,
            timeout_ms=timeout_ms,
        )

    @mcp.tool()
    def scope_capture_single(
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
    ) -> dict:
        """Arm SINGLE and save one or more channels from the frozen event."""

        return tool_handlers.scope_capture_single(
            channel=channel,
            channels=channels,
            points=points,
            trigger_timeout_s=trigger_timeout_s,
            poll_interval_s=poll_interval_s,
            run_after_capture=run_after_capture,
            captures_dir=captures_dir,
            capture_name=capture_name,
            transport=transport,
            resource=resource,
            serial=serial,
            host=host,
            port=port,
            timeout_ms=timeout_ms,
            include_screenshot=include_screenshot,
            screenshot_method=screenshot_method,
        )

    @mcp.tool()
    def scope_capture_pulse(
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
    ) -> dict:
        """Configure pulse-width trigger, arm SINGLE, and save one event."""

        return tool_handlers.scope_capture_pulse(
            condition=condition,
            source_channel=source_channel,
            polarity=polarity,
            width_s=width_s,
            lower_width_s=lower_width_s,
            upper_width_s=upper_width_s,
            level_v=level_v,
            channels=channels,
            points=points,
            memory_points=memory_points,
            memory_start=memory_start,
            memory_max_points=memory_max_points,
            memory_chunk_points=memory_chunk_points,
            memory_max_duration_s=memory_max_duration_s,
            memory_max_capture_bytes=memory_max_capture_bytes,
            trigger_timeout_s=trigger_timeout_s,
            poll_interval_s=poll_interval_s,
            run_after_capture=run_after_capture,
            captures_dir=captures_dir,
            capture_name=capture_name,
            transport=transport,
            resource=resource,
            serial=serial,
            host=host,
            port=port,
            timeout_ms=timeout_ms,
            include_screenshot=include_screenshot,
            screenshot_method=screenshot_method,
        )

    @mcp.tool()
    def scope_acquire_screen(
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
    ) -> dict:
        """Acquire a screen waveform and save capture evidence files."""

        return tool_handlers.scope_acquire_screen(
            channel=channel,
            points=points,
            captures_dir=captures_dir,
            capture_name=capture_name,
            transport=transport,
            resource=resource,
            serial=serial,
            host=host,
            port=port,
            timeout_ms=timeout_ms,
            include_screenshot=include_screenshot,
            screenshot_method=screenshot_method,
        )

    @mcp.tool()
    def scope_acquire_memory(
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
    ) -> dict:
        """Acquire stopped RAW memory in bounded chunks and save evidence files."""

        return tool_handlers.scope_acquire_memory(
            channel=channel,
            start=start,
            points=points,
            max_points=max_points,
            chunk_points=chunk_points,
            max_duration_s=max_duration_s,
            max_capture_bytes=max_capture_bytes,
            stop_before_capture=stop_before_capture,
            captures_dir=captures_dir,
            capture_name=capture_name,
            transport=transport,
            resource=resource,
            serial=serial,
            host=host,
            port=port,
            timeout_ms=timeout_ms,
        )

    @mcp.tool()
    def scope_screenshot(
        captures_dir: str = "captures",
        capture_name: str | None = None,
        transport: str = "usb",
        resource: str | None = None,
        serial: str | None = None,
        host: str | None = None,
        port: int = 5555,
        timeout_ms: int = 5000,
        screenshot_method: str = "auto",
    ) -> dict:
        """Capture the current oscilloscope screen image only."""

        return tool_handlers.scope_screenshot(
            captures_dir=captures_dir,
            capture_name=capture_name,
            transport=transport,
            resource=resource,
            serial=serial,
            host=host,
            port=port,
            timeout_ms=timeout_ms,
            screenshot_method=screenshot_method,
        )

    return mcp


def main() -> None:
    create_server().run()


if __name__ == "__main__":
    main()
