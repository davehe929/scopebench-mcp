"""Capture file helpers."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import struct
import zlib
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Iterable

from scopebench_mcp.models import CaptureFiles, CaptureReport, Waveform


_CHUNKED_CAPTURE_OVERHEAD_BYTES = 1_048_576
_CHUNKED_CSV_BYTES_PER_POINT = 96


class ChunkedMemoryCaptureError(RuntimeError):
    """Error raised after preserving partial chunked-capture evidence."""


def estimate_chunked_memory_capture_bytes(points: int) -> int:
    if points <= 0:
        raise ValueError("points must be positive.")
    return _CHUNKED_CAPTURE_OVERHEAD_BYTES + (
        points * _CHUNKED_CSV_BYTES_PER_POINT
    )


def write_waveform_csv(path: Path, waveform: Waveform) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["index", "time_s", "raw", "voltage_v"])
        for index, (raw, volts) in enumerate(zip(waveform.raw, waveform.volts)):
            writer.writerow([index, index * waveform.x_increment_s, raw, volts])


def waveform_summary(waveform: Waveform) -> dict[str, float]:
    return {
        "min_v": waveform.min_v,
        "max_v": waveform.max_v,
        "vpp_v": waveform.vpp_v,
        "mean_v": waveform.mean_v,
    }


def write_capture_report(
    root: Path,
    waveform: Waveform,
    *,
    capture_name: str | None = None,
    instrument: dict[str, str] | None = None,
    status: dict[str, str] | None = None,
    screen_image: bytes | None = None,
    screen_image_format: str = "png",
    screenshot_method: str | None = None,
    operation: dict | None = None,
) -> CaptureReport:
    directory = root / (capture_name or default_capture_name(waveform))
    directory.mkdir(parents=True, exist_ok=True)

    csv_path = directory / "waveform.csv"
    metadata_path = directory / "metadata.json"
    preview_path = directory / "preview.png"
    screen_path = directory / f"screen.{screen_image_format.lower()}"

    write_waveform_csv(csv_path, waveform)
    render_waveform_preview_png(preview_path, waveform)
    screen_image_path = None
    if screen_image is not None:
        screen_path.write_bytes(screen_image)
        screen_image_path = str(screen_path)

    files = CaptureFiles(
        directory=str(directory),
        metadata=str(metadata_path),
        waveform_csv=str(csv_path),
        preview_image=str(preview_path),
        screen_image=screen_image_path,
    )
    report = CaptureReport(
        channel=waveform.channel,
        points=len(waveform.volts),
        time_span_s=waveform.time_span_s,
        x_increment_s=waveform.x_increment_s,
        summary=waveform_summary(waveform),
        files=files,
    )
    metadata = {
        "schema_version": 1,
        "instrument": instrument or {},
        "status": status or {},
        "source": {
            "resource": waveform.resource,
            "channel": waveform.channel,
            "preamble": waveform.preamble,
        },
        "waveform": {
            "points": len(waveform.volts),
            "x_increment_s": waveform.x_increment_s,
            "time_span_s": waveform.time_span_s,
        },
        "summary": report.summary,
        "files": asdict(files),
    }
    if screen_image_path is not None:
        metadata["screen_image"] = {
            "format": screen_image_format.lower(),
            "method": screenshot_method or "",
            "path": screen_image_path,
        }
    if operation is not None:
        metadata["operation"] = operation
    metadata_path.write_text(
        json.dumps(metadata, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def write_chunked_memory_capture_report(
    root: Path,
    chunks: Iterable[tuple[int, Waveform]],
    *,
    expected_start: int,
    expected_points: int,
    available_points: int,
    chunk_points: int,
    max_capture_bytes: int,
    capture_name: str | None = None,
    instrument: dict[str, str] | None = None,
    status: dict[str, str] | None = None,
    resource: str = "",
    channel: int = 1,
    operation: dict | None = None,
) -> dict:
    """Stream bounded waveform chunks to one evidence package."""

    estimated_bytes = estimate_chunked_memory_capture_bytes(expected_points)
    if estimated_bytes > max_capture_bytes:
        raise ValueError(
            "Estimated chunked capture size "
            f"{estimated_bytes} exceeds max_capture_bytes={max_capture_bytes}."
        )

    directory = root / (
        capture_name or default_chunked_memory_capture_name(resource, channel)
    )
    directory.mkdir(parents=True, exist_ok=True)
    metadata_path = directory / "metadata.json"
    csv_path = directory / "waveform.csv"
    preview_path = directory / "preview.png"
    preview_path.unlink(missing_ok=True)
    files = {
        "directory": str(directory),
        "metadata": str(metadata_path),
        "waveform_csv": str(csv_path),
        "preview_image": str(preview_path),
        "screen_image": None,
    }

    points_written = 0
    chunks_completed = 0
    csv_bytes = 0
    total_voltage = 0.0
    minimum_v: float | None = None
    maximum_v: float | None = None
    x_increment_s: float | None = None
    first_preamble = ""
    preamble_signature: tuple[str, ...] | None = None
    chunk_index: list[dict] = []
    preview_bucket_span = max(1, math.ceil(expected_points / 1000))
    preview_buckets: dict[int, dict[str, tuple[int, int, float]]] = {}

    def summary() -> dict[str, float]:
        if points_written == 0 or minimum_v is None or maximum_v is None:
            return {}
        return {
            "min_v": minimum_v,
            "max_v": maximum_v,
            "vpp_v": maximum_v - minimum_v,
            "mean_v": total_voltage / points_written,
        }

    def write_metadata(*, complete: bool, error: str | None = None) -> None:
        current_x_increment = x_increment_s or 0.0
        current_files = {
            **files,
            "preview_image": str(preview_path) if preview_path.exists() else None,
        }
        metadata = {
            "schema_version": 1,
            "capture_type": "chunked_memory_waveform",
            "instrument": instrument or {},
            "status": status or {},
            "source": {
                "resource": resource,
                "channel": channel,
                "preamble": first_preamble,
                "start": expected_start,
                "stop": expected_start + expected_points - 1,
                "available_points": available_points,
            },
            "waveform": {
                "points": points_written,
                "expected_points": expected_points,
                "x_increment_s": current_x_increment,
                "time_span_s": current_x_increment * max(0, points_written - 1),
            },
            "summary": summary(),
            "limits": {
                "chunk_points": chunk_points,
                "max_capture_bytes": max_capture_bytes,
                "estimated_capture_bytes": estimated_bytes,
            },
            "progress": {
                "complete": complete,
                "points_written": points_written,
                "chunks_completed": chunks_completed,
                "csv_bytes": csv_bytes,
                "error": error,
            },
            "chunks": chunk_index,
            "files": current_files,
        }
        if operation is not None:
            metadata["operation"] = operation
        metadata_path.write_text(
            json.dumps(metadata, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    try:
        with csv_path.open("w", newline="", encoding="utf-8") as handle:
            header = "index,time_s,raw,voltage_v\n"
            handle.write(header)
            csv_bytes = len(header.encode("utf-8"))

            for chunk_start, waveform in chunks:
                chunk_count = len(waveform.raw)
                if chunk_count == 0 or chunk_count != len(waveform.volts):
                    raise ValueError(
                        "Each memory chunk must contain paired waveform points."
                    )
                expected_chunk_start = expected_start + points_written
                if chunk_start != expected_chunk_start:
                    raise ValueError(
                        "Memory chunks must be contiguous: expected start "
                        f"{expected_chunk_start}, received {chunk_start}."
                    )
                if chunk_count > chunk_points:
                    raise ValueError(
                        f"Memory chunk contained {chunk_count} points, above "
                        f"chunk_points={chunk_points}."
                    )
                if points_written + chunk_count > expected_points:
                    raise ValueError("Memory chunks exceeded the requested point count.")
                if waveform.channel != channel:
                    raise ValueError(
                        f"Memory chunk channel {waveform.channel} did not match "
                        f"channel {channel}."
                    )
                parts = tuple(part.strip() for part in waveform.preamble.split(","))
                if len(parts) < 10:
                    raise ValueError("Memory chunk preamble did not contain 10 fields.")
                current_signature = tuple(parts[index] for index in (0, 1, 4, 5, 6, 7, 8, 9))
                if x_increment_s is None:
                    x_increment_s = waveform.x_increment_s
                    first_preamble = waveform.preamble
                    preamble_signature = current_signature
                elif not math.isclose(
                    waveform.x_increment_s,
                    x_increment_s,
                    rel_tol=1e-12,
                    abs_tol=0.0,
                ):
                    raise ValueError("Memory chunk X increments were not consistent.")
                elif current_signature != preamble_signature:
                    raise ValueError(
                        "Memory chunk scaling preambles were not consistent."
                    )

                for offset, (raw, volts) in enumerate(
                    zip(waveform.raw, waveform.volts)
                ):
                    capture_index = points_written + offset
                    line = (
                        f"{capture_index},{capture_index * x_increment_s:.12g},"
                        f"{raw},{volts:.12g}\n"
                    )
                    line_bytes = len(line.encode("utf-8"))
                    if (
                        csv_bytes + line_bytes + _CHUNKED_CAPTURE_OVERHEAD_BYTES
                        > max_capture_bytes
                    ):
                        raise ValueError(
                            "Chunked capture reached max_capture_bytes while writing CSV."
                        )
                    handle.write(line)
                    csv_bytes += line_bytes

                    total_voltage = math.fsum((total_voltage, volts))
                    minimum_v = volts if minimum_v is None else min(minimum_v, volts)
                    maximum_v = volts if maximum_v is None else max(maximum_v, volts)
                    bucket = capture_index // preview_bucket_span
                    entry = preview_buckets.setdefault(
                        bucket,
                        {
                            "min": (capture_index, raw, volts),
                            "max": (capture_index, raw, volts),
                        },
                    )
                    if volts < entry["min"][2]:
                        entry["min"] = (capture_index, raw, volts)
                    if volts > entry["max"][2]:
                        entry["max"] = (capture_index, raw, volts)

                points_written += chunk_count
                chunks_completed += 1
                chunk_index.append(
                    {
                        "index": chunks_completed - 1,
                        "start": chunk_start,
                        "stop": chunk_start + chunk_count - 1,
                        "points": chunk_count,
                        "x_increment_s": waveform.x_increment_s,
                        "preamble": waveform.preamble,
                    }
                )
                handle.flush()
                write_metadata(complete=False)

        if points_written != expected_points:
            raise ValueError(
                "Chunked capture ended before the requested point count: "
                f"expected {expected_points}, wrote {points_written}."
            )

        preview_samples: list[tuple[int, int, float]] = []
        for bucket in sorted(preview_buckets):
            values = preview_buckets[bucket]
            unique_values = {
                values["min"][0]: values["min"],
                values["max"][0]: values["max"],
            }
            preview_samples.extend(unique_values.values())
        preview_samples.sort(key=lambda item: item[0])
        capture_summary = summary()
        preview_waveform = Waveform(
            resource=resource,
            channel=channel,
            preamble=first_preamble,
            x_increment_s=x_increment_s or 0.0,
            time_span_s=(x_increment_s or 0.0) * max(0, expected_points - 1),
            min_v=capture_summary["min_v"],
            max_v=capture_summary["max_v"],
            vpp_v=capture_summary["vpp_v"],
            mean_v=capture_summary["mean_v"],
            raw=[item[1] for item in preview_samples],
            volts=[item[2] for item in preview_samples],
        )
        render_waveform_preview_png(preview_path, preview_waveform)
        write_metadata(complete=True)
    except Exception as exc:
        write_metadata(complete=False, error=str(exc))
        raise ChunkedMemoryCaptureError(
            f"Chunked memory capture failed; partial evidence is recorded at {metadata_path}: {exc}"
        ) from exc

    return {
        "complete": True,
        "points": points_written,
        "chunks_completed": chunks_completed,
        "time_span_s": (x_increment_s or 0.0) * max(0, points_written - 1),
        "x_increment_s": x_increment_s or 0.0,
        "summary": summary(),
        "limits": {
            "chunk_points": chunk_points,
            "max_capture_bytes": max_capture_bytes,
            "estimated_capture_bytes": estimated_bytes,
        },
        "files": files,
    }


def write_multichannel_capture_report(
    root: Path,
    waveforms: list[Waveform],
    *,
    capture_name: str | None = None,
    instrument: dict[str, str] | None = None,
    status: dict[str, str] | None = None,
    screen_image: bytes | None = None,
    screen_image_format: str = "png",
    screenshot_method: str | None = None,
    operation: dict | None = None,
) -> dict:
    if len(waveforms) < 2:
        raise ValueError("A multichannel capture requires at least two waveforms.")

    channels = [waveform.channel for waveform in waveforms]
    if len(set(channels)) != len(channels):
        raise ValueError("Multichannel capture waveforms must use unique channels.")

    first = waveforms[0]
    points = len(first.volts)
    x_increment_s = first.x_increment_s
    time_span_s = first.time_span_s
    for waveform in waveforms[1:]:
        if len(waveform.volts) != points:
            raise ValueError("Multichannel waveforms must contain the same point count.")
        if not math.isclose(waveform.x_increment_s, x_increment_s, rel_tol=1e-12):
            raise ValueError("Multichannel waveforms must use the same X increment.")
        if not math.isclose(waveform.time_span_s, time_span_s, rel_tol=1e-12):
            raise ValueError("Multichannel waveforms must cover the same time span.")

    directory = root / (
        capture_name or default_multichannel_capture_name(first.resource, channels)
    )
    directory.mkdir(parents=True, exist_ok=True)
    metadata_path = directory / "metadata.json"
    screen_path = directory / f"screen.{screen_image_format.lower()}"

    channel_results: list[dict] = []
    for waveform in waveforms:
        channel_directory = directory / f"ch{waveform.channel}"
        csv_path = channel_directory / "waveform.csv"
        preview_path = channel_directory / "preview.png"
        write_waveform_csv(csv_path, waveform)
        render_waveform_preview_png(preview_path, waveform)
        channel_results.append(
            {
                "channel": waveform.channel,
                "points": len(waveform.volts),
                "time_span_s": waveform.time_span_s,
                "x_increment_s": waveform.x_increment_s,
                "summary": waveform_summary(waveform),
                "source": {
                    "resource": waveform.resource,
                    "preamble": waveform.preamble,
                },
                "files": {
                    "waveform_csv": str(csv_path),
                    "preview_image": str(preview_path),
                },
            }
        )

    screen_image_path = None
    if screen_image is not None:
        screen_path.write_bytes(screen_image)
        screen_image_path = str(screen_path)

    files = {
        "directory": str(directory),
        "metadata": str(metadata_path),
        "screen_image": screen_image_path,
    }
    alignment = {
        "points": points,
        "x_increment_s": x_increment_s,
        "time_span_s": time_span_s,
    }
    metadata = {
        "schema_version": 1,
        "capture_type": "multichannel_waveform",
        "instrument": instrument or {},
        "status": status or {},
        "channels": channels,
        "alignment": alignment,
        "channel_results": channel_results,
        "files": files,
    }
    if screen_image_path is not None:
        metadata["screen_image"] = {
            "format": screen_image_format.lower(),
            "method": screenshot_method or "",
            "path": screen_image_path,
        }
    if operation is not None:
        metadata["operation"] = operation
    metadata_path.write_text(
        json.dumps(metadata, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return {
        "channels": channels,
        "alignment": alignment,
        "channel_results": channel_results,
        "files": files,
    }


def write_screenshot_report(
    root: Path,
    image: bytes,
    *,
    capture_name: str | None = None,
    instrument: dict[str, str] | None = None,
    resource: str = "",
    image_format: str = "png",
    screenshot_method: str | None = None,
) -> dict:
    directory = root / (capture_name or default_screenshot_name(resource))
    directory.mkdir(parents=True, exist_ok=True)

    metadata_path = directory / "metadata.json"
    screen_path = directory / f"screen.{image_format.lower()}"
    screen_path.write_bytes(image)

    files = {
        "directory": str(directory),
        "metadata": str(metadata_path),
        "screen_image": str(screen_path),
    }
    metadata = {
        "schema_version": 1,
        "instrument": instrument or {},
        "source": {
            "resource": resource,
        },
        "screen_image": {
            "format": image_format.lower(),
            "method": screenshot_method or "",
            "path": str(screen_path),
        },
        "files": files,
    }
    metadata_path.write_text(
        json.dumps(metadata, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return files


def write_webcontrol_capture_report(
    root: Path,
    image: bytes,
    *,
    host: str,
    web_port: int,
    control_page_url: str,
    selector: str,
    width: int,
    height: int,
    browser_channel: str,
    decoded_packets: int,
    keyframes_observed: int,
    capture_name: str | None = None,
) -> dict:
    directory = root / (capture_name or default_webcontrol_capture_name(host))
    directory.mkdir(parents=True, exist_ok=True)

    metadata_path = directory / "metadata.json"
    panel_path = directory / "remote_panel.png"
    panel_path.write_bytes(image)

    files = {
        "directory": str(directory),
        "metadata": str(metadata_path),
        "remote_panel_image": str(panel_path),
    }
    metadata = {
        "schema_version": 1,
        "source": {
            "host": host,
            "web_port": web_port,
            "control_page_url": control_page_url,
        },
        "remote_panel": {
            "format": "png",
            "method": "playwright_canvas",
            "selector": selector,
            "width": width,
            "height": height,
            "browser_channel": browser_channel,
            "decoded_packets": decoded_packets,
            "keyframes_observed": keyframes_observed,
            "path": str(panel_path),
        },
        "read_only": True,
        "files": files,
    }
    metadata_path.write_text(
        json.dumps(metadata, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return files


def write_webcontrol_input_report(
    root: Path,
    before_image: bytes,
    after_image: bytes,
    *,
    host: str,
    web_port: int,
    control_page_url: str,
    selector: str,
    width: int,
    height: int,
    browser_channel: str,
    action: str,
    x: float,
    y: float,
    end_x: float | None,
    end_y: float | None,
    duration_ms: int,
    expected_effect: str,
    decoded_packets_before: int,
    decoded_packets_after: int,
    keyframes_before: int,
    keyframes_after: int,
    capture_name: str | None = None,
) -> dict:
    directory = root / (capture_name or default_webcontrol_input_name(host))
    directory.mkdir(parents=True, exist_ok=True)

    metadata_path = directory / "metadata.json"
    before_path = directory / "before_panel.png"
    after_path = directory / "after_panel.png"
    before_path.write_bytes(before_image)
    after_path.write_bytes(after_image)
    before_sha256 = hashlib.sha256(before_image).hexdigest()
    after_sha256 = hashlib.sha256(after_image).hexdigest()

    files = {
        "directory": str(directory),
        "metadata": str(metadata_path),
        "before_panel_image": str(before_path),
        "after_panel_image": str(after_path),
    }
    metadata = {
        "schema_version": 1,
        "source": {
            "host": host,
            "web_port": web_port,
            "control_page_url": control_page_url,
        },
        "remote_panel": {
            "format": "png",
            "method": "playwright_canvas_input",
            "selector": selector,
            "width": width,
            "height": height,
            "browser_channel": browser_channel,
            "decoded_packets_before": decoded_packets_before,
            "decoded_packets_after": decoded_packets_after,
            "keyframes_before": keyframes_before,
            "keyframes_after": keyframes_after,
        },
        "action": {
            "type": action,
            "coordinate_space": "panel_pixels",
            "x": x,
            "y": y,
            "end_x": end_x,
            "end_y": end_y,
            "duration_ms": duration_ms,
            "expected_effect": expected_effect,
            "confirmed": True,
        },
        "evidence": {
            "before_sha256": before_sha256,
            "after_sha256": after_sha256,
            "visual_change_detected": before_sha256 != after_sha256,
        },
        "read_only": False,
        "files": files,
    }
    metadata_path.write_text(
        json.dumps(metadata, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return files


def default_capture_name(waveform: Waveform) -> str:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    resource = re.sub(r"[^A-Za-z0-9]+", "_", waveform.resource).strip("_").lower()
    resource_part = resource[:32] if resource else "scope"
    return f"{timestamp}_{resource_part}_ch{waveform.channel}"


def default_chunked_memory_capture_name(resource: str, channel: int) -> str:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    resource_part = re.sub(r"[^A-Za-z0-9]+", "_", resource).strip("_").lower()
    resource_part = resource_part[:32] if resource_part else "scope"
    return f"{timestamp}_{resource_part}_ch{channel}_memory"


def default_multichannel_capture_name(resource: str, channels: list[int]) -> str:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    resource_part = re.sub(r"[^A-Za-z0-9]+", "_", resource).strip("_").lower()
    resource_part = resource_part or "scope"
    channel_part = "_".join(f"ch{channel}" for channel in channels)
    return f"{timestamp}_{resource_part}_{channel_part}"


def default_screenshot_name(resource: str = "") -> str:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    resource = re.sub(r"[^A-Za-z0-9]+", "_", resource).strip("_").lower()
    resource_part = resource[:32] if resource else "scope"
    return f"{timestamp}_{resource_part}_screen"


def default_webcontrol_capture_name(host: str) -> str:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    host_part = re.sub(r"[^A-Za-z0-9]+", "_", host).strip("_").lower()
    return f"{timestamp}_{host_part or 'scope'}_webcontrol"


def default_webcontrol_input_name(host: str) -> str:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    host_part = re.sub(r"[^A-Za-z0-9]+", "_", host).strip("_").lower()
    return f"{timestamp}_{host_part or 'scope'}_webcontrol_input"


def render_waveform_preview_png(
    path: Path,
    waveform: Waveform,
    *,
    width: int = 800,
    height: int = 420,
) -> None:
    if not waveform.volts:
        raise ValueError("Cannot render a waveform preview with no voltage samples.")

    path.parent.mkdir(parents=True, exist_ok=True)
    pixels = bytearray([255, 255, 255] * width * height)

    def set_pixel(x: int, y: int, color: tuple[int, int, int]) -> None:
        if 0 <= x < width and 0 <= y < height:
            offset = (y * width + x) * 3
            pixels[offset : offset + 3] = bytes(color)

    def draw_line(
        x0: int,
        y0: int,
        x1: int,
        y1: int,
        color: tuple[int, int, int],
    ) -> None:
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            set_pixel(x0, y0, color)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    margin_left = 42
    margin_right = 18
    margin_top = 18
    margin_bottom = 34
    plot_left = margin_left
    plot_right = width - margin_right - 1
    plot_top = margin_top
    plot_bottom = height - margin_bottom - 1
    plot_width = max(1, plot_right - plot_left)
    plot_height = max(1, plot_bottom - plot_top)

    grid_color = (226, 230, 235)
    axis_color = (154, 162, 174)
    line_color = (28, 92, 184)

    for i in range(11):
        x = plot_left + round(plot_width * i / 10)
        draw_line(x, plot_top, x, plot_bottom, grid_color)
    for i in range(9):
        y = plot_top + round(plot_height * i / 8)
        draw_line(plot_left, y, plot_right, y, grid_color)
    draw_line(plot_left, plot_top, plot_left, plot_bottom, axis_color)
    draw_line(plot_left, plot_bottom, plot_right, plot_bottom, axis_color)

    min_v = min(waveform.volts)
    max_v = max(waveform.volts)
    if min_v == max_v:
        min_v -= 0.5
        max_v += 0.5
    padding = (max_v - min_v) * 0.08
    min_v -= padding
    max_v += padding

    points: list[tuple[int, int]] = []
    count = len(waveform.volts)
    for index, volts in enumerate(waveform.volts):
        x = plot_left + round(plot_width * index / max(1, count - 1))
        y_ratio = (volts - min_v) / (max_v - min_v)
        y = plot_bottom - round(plot_height * y_ratio)
        points.append((x, y))

    previous = points[0]
    for point in points[1:]:
        draw_line(previous[0], previous[1], point[0], point[1], line_color)
        previous = point
    if len(points) == 1:
        set_pixel(points[0][0], points[0][1], line_color)

    _write_rgb_png(path, width, height, bytes(pixels))


def _write_rgb_png(path: Path, width: int, height: int, rgb: bytes) -> None:
    row_len = width * 3
    raw_rows = []
    for y in range(height):
        start = y * row_len
        raw_rows.append(b"\x00" + rgb[start : start + row_len])
    compressed = zlib.compress(b"".join(raw_rows), level=9)

    def chunk(kind: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(kind + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", crc)

    png = b"".join(
        [
            b"\x89PNG\r\n\x1a\n",
            chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)),
            chunk(b"IDAT", compressed),
            chunk(b"IEND", b""),
        ]
    )
    path.write_bytes(png)
