"""Transport-independent RIGOL DHO SCPI helpers."""

from __future__ import annotations

import statistics

from scope_mcp.models import Waveform
from scope_mcp.transports.base import BaseTransport


class RigolDhoError(RuntimeError):
    """Error raised for RIGOL DHO driver failures."""


STATUS_QUERIES = [
    ("trigger_status", ":TRIGger:STATus?"),
    ("trigger_mode", ":TRIGger:MODE?"),
    ("trigger_source", ":TRIGger:EDGE:SOURce?"),
    ("trigger_level", ":TRIGger:EDGE:LEVel?"),
    ("time_scale", ":TIMebase:MAIN:SCALe?"),
    ("acq_depth", ":ACQuire:MDEPth?"),
]


def identify(scope: BaseTransport) -> str:
    return scope.query("*IDN?")


def read_status(scope: BaseTransport, channel: int) -> dict[str, str]:
    checks = [
        *STATUS_QUERIES,
        ("channel_display", f":CHANnel{channel}:DISPlay?"),
        ("channel_scale", f":CHANnel{channel}:SCALe?"),
        ("channel_offset", f":CHANnel{channel}:OFFSet?"),
        ("channel_coupling", f":CHANnel{channel}:COUPling?"),
    ]
    with scope.locked():
        return {label: scope.query(command) for label, command in checks}


def clear_status(scope: BaseTransport) -> None:
    scope.write("*CLS\n")


def read_system_errors(scope: BaseTransport, max_errors: int = 8) -> list[str]:
    errors: list[str] = []
    with scope.locked():
        for _ in range(max_errors):
            response = scope.query(":SYSTem:ERRor?")
            normalized = response.strip()
            if (
                normalized.startswith("0")
                or normalized.startswith("+0")
                or "No error" in normalized
            ):
                break
            errors.append(normalized)
    return errors


def setup_basic(scope: BaseTransport, channel: int, check_errors: bool = False) -> None:
    commands = [
        f":CHANnel{channel}:DISPlay ON",
        f":CHANnel{channel}:COUPling DC",
        f":CHANnel{channel}:SCALe 0.05",
        f":CHANnel{channel}:OFFSet 0",
        ":TIMebase:MODE MAIN",
        ":TIMebase:MAIN:SCALe 0.001",
        ":TIMebase:MAIN:OFFSet 0",
        ":ACQuire:TYPE NORMal",
        ":TRIGger:MODE EDGE",
        f":TRIGger:EDGE:SOURce CHANnel{channel}",
        ":TRIGger:EDGE:SLOPe POSitive",
        ":TRIGger:EDGE:LEVel 0.14",
        ":RUN",
    ]
    with scope.locked():
        if check_errors:
            clear_status(scope)
        for command in commands:
            scope.write(command + "\n")
        if check_errors:
            errors = read_system_errors(scope)
            if errors:
                raise RigolDhoError(
                    "Instrument reported SCPI errors after setup: "
                    + "; ".join(errors)
                )


def read_screen_waveform(scope: BaseTransport, channel: int, points: int) -> Waveform:
    with scope.locked():
        for command in [
            f":WAVeform:SOURce CHANnel{channel}",
            ":WAVeform:MODE NORMal",
            ":WAVeform:FORMat BYTE",
            ":WAVeform:STARt 1",
            f":WAVeform:STOP {points}",
        ]:
            scope.write(command + "\n")

        preamble = scope.query(":WAVeform:PREamble?")
        parts = preamble.split(",")
        fmt = int(parts[0])
        returned_points = int(parts[2])
        x_increment = float(parts[4])
        y_increment = float(parts[7])
        y_origin = float(parts[8])
        y_reference = float(parts[9])

        if fmt != 0:
            raise RigolDhoError(f"Expected BYTE waveform format, got preamble format {fmt}")

        scope.write(":WAVeform:DATA?\n")
        payload = scope.read_binary_block()

    raw = list(payload[:returned_points])
    volts = [(value - y_origin - y_reference) * y_increment for value in raw]
    return Waveform(
        resource=getattr(scope, "resource", None) or "",
        channel=channel,
        preamble=preamble,
        x_increment_s=x_increment,
        time_span_s=x_increment * max(0, len(volts) - 1),
        min_v=min(volts),
        max_v=max(volts),
        vpp_v=max(volts) - min(volts),
        mean_v=statistics.fmean(volts),
        raw=raw,
        volts=volts,
    )


def capture_screen_image(scope: BaseTransport, method: str = "auto") -> tuple[bytes, str]:
    """Capture a full scope screen image.

    Default order is stateless display-data first, then storage-image fallback.
    Binary block reads must use exact payload lengths; transports default to that.
    """

    allowed_methods = {"auto", "display_png", "display", "save_image_png"}
    if method not in allowed_methods:
        raise ValueError(
            "screenshot method must be one of: auto, display_png, display, save_image_png"
        )

    methods = [method] if method != "auto" else ["display_png", "display", "save_image_png"]
    errors: list[str] = []
    for candidate in methods:
        try:
            with scope.locked():
                if candidate == "display_png":
                    scope.write(":DISPlay:DATA? PNG\n")
                    return scope.read_binary_block(), candidate
                if candidate == "display":
                    scope.write(":DISPlay:DATA?\n")
                    return scope.read_binary_block(), candidate
                if candidate == "save_image_png":
                    scope.write(":SAVE:IMAGe:FORMat PNG\n")
                    scope.write(":SAVE:IMAGe:DATA?\n")
                    return scope.read_binary_block(), candidate
        except Exception as exc:
            errors.append(f"{candidate}: {exc}")
    raise RigolDhoError("Screen image capture failed: " + "; ".join(errors))
