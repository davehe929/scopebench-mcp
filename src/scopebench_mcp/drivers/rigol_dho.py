"""Transport-independent RIGOL DHO SCPI helpers."""

from __future__ import annotations

import ipaddress
import math
import statistics
import time
from typing import Callable

from scopebench_mcp.models import SingleTriggerWaitResult, Waveform
from scopebench_mcp.transports.base import BaseTransport


class RigolDhoError(RuntimeError):
    """Error raised for RIGOL DHO driver failures."""


STATUS_QUERIES = [
    ("trigger_status", ":TRIGger:STATus?"),
    ("trigger_mode", ":TRIGger:MODE?"),
    ("trigger_source", ":TRIGger:EDGE:SOURce?"),
    ("trigger_slope", ":TRIGger:EDGE:SLOPe?"),
    ("trigger_level", ":TRIGger:EDGE:LEVel?"),
    ("time_scale", ":TIMebase:MAIN:SCALe?"),
    ("time_offset", ":TIMebase:MAIN:OFFSet?"),
    ("acq_type", ":ACQuire:TYPE?"),
    ("acq_depth", ":ACQuire:MDEPth?"),
]


# DHO800/DHO900 Programming Guide: NORMAL START/STOP range is 1 through 1000.
_NORMAL_WAVEFORM_MAX_POINTS = 1000


def identify(scope: BaseTransport) -> str:
    return scope.query("*IDN?")


def read_status(scope: BaseTransport, channel: int) -> dict[str, str]:
    checks = [
        *STATUS_QUERIES,
        ("channel_display", f":CHANnel{channel}:DISPlay?"),
        ("channel_scale", f":CHANnel{channel}:SCALe?"),
        ("channel_offset", f":CHANnel{channel}:OFFSet?"),
        ("channel_coupling", f":CHANnel{channel}:COUPling?"),
        ("channel_probe", f":CHANnel{channel}:PROBe?"),
    ]
    with scope.locked():
        return {label: scope.query(command) for label, command in checks}


def read_trigger_status(scope: BaseTransport) -> str:
    with scope.locked():
        return scope.query(":TRIGger:STATus?").strip().upper()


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


def configure_channel(
    scope: BaseTransport,
    *,
    channel: int,
    enabled: bool | None = None,
    coupling: str | None = None,
    scale_v_per_div: float | None = None,
    offset_v: float | None = None,
    probe_ratio: float | None = None,
) -> None:
    commands: list[str] = []
    if enabled is True:
        commands.append(f":CHANnel{channel}:DISPlay ON")
    if coupling is not None:
        commands.append(f":CHANnel{channel}:COUPling {_normalize_choice(coupling, _COUPLINGS)}")
    if probe_ratio is not None:
        _require_positive(probe_ratio, "probe_ratio")
        commands.append(f":CHANnel{channel}:PROBe {probe_ratio:g}")
    if scale_v_per_div is not None:
        _require_positive(scale_v_per_div, "scale_v_per_div")
        commands.append(f":CHANnel{channel}:SCALe {scale_v_per_div:g}")
    if offset_v is not None:
        validate_position_offset(offset_v, "offset_v")
        commands.append(f":CHANnel{channel}:OFFSet {offset_v:g}")
    if enabled is False:
        commands.append(f":CHANnel{channel}:DISPlay OFF")
    _write_checked(scope, commands)


def configure_timebase(
    scope: BaseTransport,
    *,
    scale_s_per_div: float | None = None,
    offset_s: float | None = None,
) -> None:
    commands: list[str] = []
    if scale_s_per_div is not None:
        _require_positive(scale_s_per_div, "scale_s_per_div")
        commands.append(":TIMebase:MODE MAIN")
        commands.append(f":TIMebase:MAIN:SCALe {scale_s_per_div:g}")
    if offset_s is not None:
        validate_position_offset(offset_s, "offset_s")
        commands.append(f":TIMebase:MAIN:OFFSet {offset_s:g}")
    _write_checked(scope, commands)


def validate_position_offset(value: float | None, label: str) -> None:
    if value is None:
        return
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
    ):
        raise ValueError(f"{label} must be a finite number.")


def configure_trigger(
    scope: BaseTransport,
    *,
    source_channel: int | None = None,
    source: str | None = None,
    level_v: float | None = None,
    slope: str | None = None,
    mode: str | None = "EDGE",
) -> None:
    commands: list[str] = []
    if mode is not None:
        commands.append(f":TRIGger:MODE {_normalize_choice(mode, _TRIGGER_MODES)}")
    if source_channel is not None and source is not None:
        raise ValueError("Specify source_channel or source, not both.")
    if source_channel is not None:
        commands.append(f":TRIGger:EDGE:SOURce CHANnel{source_channel}")
    if source is not None:
        commands.append(f":TRIGger:EDGE:SOURce {_normalize_trigger_source(source)}")
    if slope is not None:
        commands.append(f":TRIGger:EDGE:SLOPe {_normalize_choice(slope, _SLOPES)}")
    if level_v is not None:
        commands.append(f":TRIGger:EDGE:LEVel {level_v:g}")
    _write_checked(scope, commands)


def validate_pulse_trigger_options(
    *,
    source_channel: int = 1,
    polarity: str = "positive",
    condition: str,
    width_s: float | None = None,
    lower_width_s: float | None = None,
    upper_width_s: float | None = None,
    level_v: float | None = None,
) -> dict[str, object]:
    source_channel = _validate_analog_channel(source_channel, "source_channel")
    try:
        normalized_polarity = _normalize_choice(polarity, _PULSE_POLARITIES)
    except (AttributeError, ValueError) as exc:
        raise ValueError("polarity must be one of: positive, negative.") from exc
    try:
        normalized_condition = _normalize_choice(condition, _PULSE_CONDITIONS)
    except (AttributeError, ValueError) as exc:
        raise ValueError(
            "condition must be one of: greater_than, less_than, between."
        ) from exc

    for label, value in (
        ("width_s", width_s),
        ("lower_width_s", lower_width_s),
        ("upper_width_s", upper_width_s),
    ):
        if value is not None:
            _validate_pulse_width(value, label)
    if level_v is not None:
        validate_position_offset(level_v, "level_v")

    if normalized_condition in {"GREater", "LESS"}:
        if width_s is None:
            raise ValueError(
                "width_s is required for greater_than and less_than conditions."
            )
        if lower_width_s is not None or upper_width_s is not None:
            raise ValueError(
                "lower_width_s and upper_width_s are only valid for between."
            )
    else:
        if width_s is not None:
            raise ValueError("width_s is not valid for the between condition.")
        if lower_width_s is None or upper_width_s is None:
            raise ValueError(
                "lower_width_s and upper_width_s are required for between."
            )
        if lower_width_s >= upper_width_s:
            raise ValueError("lower_width_s must be less than upper_width_s.")

    return {
        "source_channel": source_channel,
        "polarity": normalized_polarity,
        "condition": normalized_condition,
        "width_s": width_s,
        "lower_width_s": lower_width_s,
        "upper_width_s": upper_width_s,
        "level_v": level_v,
    }


def configure_pulse_trigger(
    scope: BaseTransport,
    *,
    source_channel: int = 1,
    polarity: str = "positive",
    condition: str,
    width_s: float | None = None,
    lower_width_s: float | None = None,
    upper_width_s: float | None = None,
    level_v: float | None = None,
) -> None:
    options = validate_pulse_trigger_options(
        source_channel=source_channel,
        polarity=polarity,
        condition=condition,
        width_s=width_s,
        lower_width_s=lower_width_s,
        upper_width_s=upper_width_s,
        level_v=level_v,
    )
    normalized_condition = str(options["condition"])
    commands = [
        ":TRIGger:MODE PULSe",
        f":TRIGger:PULSe:SOURce CHANnel{options['source_channel']}",
        f":TRIGger:PULSe:POLarity {options['polarity']}",
        f":TRIGger:PULSe:WHEN {normalized_condition}",
    ]
    if normalized_condition == "GREater":
        commands.append(f":TRIGger:PULSe:LWIDth {options['width_s']:g}")
    elif normalized_condition == "LESS":
        commands.append(f":TRIGger:PULSe:UWIDth {options['width_s']:g}")
    else:
        commands.extend(
            [
                f":TRIGger:PULSe:LWIDth {options['lower_width_s']:g}",
                f":TRIGger:PULSe:UWIDth {options['upper_width_s']:g}",
            ]
        )
    if level_v is not None:
        commands.append(f":TRIGger:PULSe:LEVel {level_v:g}")
    _write_checked(scope, commands)


def read_pulse_trigger(scope: BaseTransport) -> dict[str, object]:
    with scope.locked():
        mode_raw = scope.query(":TRIGger:MODE?")
        if not mode_raw.strip().upper().startswith("PULS"):
            raise RigolDhoError(
                f"Expected pulse trigger mode, got {mode_raw!r}."
            )
        source_raw = scope.query(":TRIGger:PULSe:SOURce?")
        source = source_raw.strip().upper()
        if not source.startswith("CHAN") or not source[4:].isdigit():
            raise RigolDhoError(
                f"Unexpected pulse trigger source readback: {source_raw!r}."
            )
        source_channel = _validate_analog_channel(
            int(source[4:]), "pulse trigger source readback"
        )

        polarity_raw = scope.query(":TRIGger:PULSe:POLarity?")
        polarity_key = polarity_raw.strip().upper()
        polarity = {
            "POS": "positive",
            "POSITIVE": "positive",
            "NEG": "negative",
            "NEGATIVE": "negative",
        }.get(polarity_key)
        if polarity is None:
            raise RigolDhoError(
                f"Unexpected pulse trigger polarity readback: {polarity_raw!r}."
            )

        condition_raw = scope.query(":TRIGger:PULSe:WHEN?")
        condition_key = condition_raw.strip().upper()
        condition = {
            "GRE": "greater_than",
            "GREATER": "greater_than",
            "LESS": "less_than",
            "GLES": "between",
            "GLESS": "between",
        }.get(condition_key)
        if condition is None:
            raise RigolDhoError(
                f"Unexpected pulse trigger condition readback: {condition_raw!r}."
            )

        lower = None
        upper = None
        if condition in {"greater_than", "between"}:
            lower = _pulse_readback_value(
                scope.query(":TRIGger:PULSe:LWIDth?"), "s"
            )
        if condition in {"less_than", "between"}:
            upper = _pulse_readback_value(
                scope.query(":TRIGger:PULSe:UWIDth?"), "s"
            )
        level = _pulse_readback_value(
            scope.query(":TRIGger:PULSe:LEVel?"), "V"
        )

    return {
        "mode": "pulse_width",
        "mode_raw": mode_raw,
        "source": source,
        "source_raw": source_raw,
        "source_channel": source_channel,
        "polarity": polarity,
        "polarity_raw": polarity_raw,
        "condition": condition,
        "condition_raw": condition_raw,
        "limits": {"lower": lower, "upper": upper},
        "level": level,
    }


def _validate_pulse_width(value: float, label: str) -> None:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or not 1e-9 <= value <= 10
    ):
        raise ValueError(f"{label} must be between 1e-9 and 10 seconds.")


def _pulse_readback_value(raw: str, unit: str) -> dict[str, object]:
    try:
        value = float(raw.strip())
    except ValueError as exc:
        raise RigolDhoError(f"Invalid pulse trigger readback: {raw!r}.") from exc
    if not math.isfinite(value):
        raise RigolDhoError(f"Non-finite pulse trigger readback: {raw!r}.")
    return {"value": value, "unit": unit, "raw": raw}


def configure_acquisition(
    scope: BaseTransport,
    *,
    acquisition_type: str | None = None,
    memory_depth: str | int | None = None,
    averages: int | None = None,
) -> None:
    commands: list[str] = []
    if acquisition_type is not None:
        commands.append(f":ACQuire:TYPE {_normalize_choice(acquisition_type, _ACQ_TYPES)}")
    if memory_depth is not None:
        commands.append(f":ACQuire:MDEPth {_normalize_memory_depth(memory_depth)}")
    if averages is not None:
        if averages <= 0:
            raise ValueError("averages must be positive.")
        commands.append(f":ACQuire:AVERages {averages}")
    _write_checked(scope, commands)


def control_acquisition(scope: BaseTransport, action: str) -> None:
    command = _normalize_control_action(action)
    _write_checked(scope, [command])


def validate_single_wait_options(
    timeout_s: float,
    poll_interval_s: float,
) -> None:
    if (
        isinstance(timeout_s, bool)
        or not isinstance(timeout_s, (int, float))
        or not 0.1 <= timeout_s <= 300
    ):
        raise ValueError("timeout_s must be between 0.1 and 300 seconds.")
    if (
        isinstance(poll_interval_s, bool)
        or not isinstance(poll_interval_s, (int, float))
        or not 0.01 <= poll_interval_s <= 5
    ):
        raise ValueError("poll_interval_s must be between 0.01 and 5 seconds.")


def arm_single_and_wait(
    scope: BaseTransport,
    *,
    timeout_s: float = 10.0,
    poll_interval_s: float = 0.1,
    monotonic: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> SingleTriggerWaitResult:
    """Arm SINGLE and wait for STOP, stopping acquisition on timeout."""

    validate_single_wait_options(timeout_s, poll_interval_s)
    control_acquisition(scope, "single")
    with scope.locked():
        sweep_mode = scope.query(":TRIGger:SWEep?").strip().upper()
    if not sweep_mode.startswith("SING"):
        raise RigolDhoError(
            "SINGLE command did not produce SING trigger sweep readback; "
            f"received {sweep_mode!r}."
        )
    started_at = monotonic()
    transitions: list[dict[str, object]] = []
    last_status = ""
    observed_active_state = False
    first_stop_at: float | None = None
    valid_statuses = {"TD", "WAIT", "RUN", "AUTO", "STOP"}

    while True:
        with scope.locked():
            status = scope.query(":TRIGger:STATus?").strip().upper()
        elapsed_s = max(0.0, monotonic() - started_at)
        if status not in valid_statuses:
            raise RigolDhoError(
                f"Unexpected trigger status while waiting for SINGLE: {status!r}."
            )
        if status != last_status:
            transitions.append({"status": status, "elapsed_s": elapsed_s})
            last_status = status
        if status == "STOP":
            if first_stop_at is None:
                first_stop_at = elapsed_s
            stop_confirmation_s = min(0.2, timeout_s)
            if (
                observed_active_state
                or elapsed_s - first_stop_at >= stop_confirmation_s
            ):
                return SingleTriggerWaitResult(
                    triggered=True,
                    timed_out=False,
                    elapsed_s=elapsed_s,
                    last_status=status,
                    state_transitions=transitions,
                    timeout_stop_sent=False,
                    sweep_mode=sweep_mode,
                    observed_active_state=observed_active_state,
                )
        else:
            observed_active_state = True
            first_stop_at = None
        if elapsed_s >= timeout_s:
            control_acquisition(scope, "stop")
            return SingleTriggerWaitResult(
                triggered=False,
                timed_out=True,
                elapsed_s=elapsed_s,
                last_status=status,
                state_transitions=transitions,
                timeout_stop_sent=True,
                sweep_mode=sweep_mode,
                observed_active_state=observed_active_state,
            )
        sleep(min(poll_interval_s, timeout_s - elapsed_s))


def autoscale(scope: BaseTransport, *, wait_s: float = 3.0) -> None:
    if wait_s < 0:
        raise ValueError("wait_s must be non-negative.")
    with scope.locked():
        clear_status(scope)
        scope.write(":AUToset\n")
        if wait_s:
            time.sleep(wait_s)
        errors = read_system_errors(scope)
        if errors:
            raise RigolDhoError(
                "Instrument reported SCPI errors after autoscale: "
                + "; ".join(errors)
            )


MEASUREMENT_ITEMS = {
    "frequency": ("FREQuency", "Hz"),
    "freq": ("FREQuency", "Hz"),
    "period": ("PERiod", "s"),
    "vpp": ("VPP", "V"),
    "vmax": ("VMAX", "V"),
    "max": ("VMAX", "V"),
    "vmin": ("VMIN", "V"),
    "min": ("VMIN", "V"),
    "mean": ("VAVG", "V"),
    "average": ("VAVG", "V"),
    "rms": ("VRMS", "V"),
    "duty": ("PDUTy", "ratio"),
    "positive_duty": ("PDUTy", "ratio"),
    "negative_duty": ("NDUTy", "ratio"),
    "rise_time": ("RTIMe", "s"),
    "fall_time": ("FTIMe", "s"),
}

TIMING_MEASUREMENT_ITEMS = {
    "rr_delay": ("RRDelay", "s"),
    "rf_delay": ("RFDelay", "s"),
    "fr_delay": ("FRDelay", "s"),
    "ff_delay": ("FFDelay", "s"),
    "rr_phase": ("RRPHase", "deg"),
    "rf_phase": ("RFPHase", "deg"),
    "fr_phase": ("FRPHase", "deg"),
    "ff_phase": ("FFPHase", "deg"),
}

DEFAULT_MEASUREMENTS = [
    "frequency",
    "period",
    "vpp",
    "mean",
    "rms",
    "duty",
]

DEFAULT_TIMING_MEASUREMENTS = ["rr_delay", "rr_phase"]

MEASUREMENT_STATISTIC_TYPES = [
    ("current", "CURRent"),
    ("minimum", "MINimum"),
    ("maximum", "MAXimum"),
    ("average", "AVERages"),
    ("stddev", "DEViation"),
    ("count", "CNT"),
]

_MEASUREMENT_STATISTIC_ACTIONS = {"start", "read", "reset", "stop"}

LAN_STATUS_QUERIES = [
    ("status", ":LAN:STATus?"),
    ("dhcp", ":LAN:DHCP?"),
    ("auto_ip", ":LAN:AUToip?"),
    ("manual", ":LAN:MANual?"),
    ("ip_address", ":LAN:IPADdress?"),
    ("subnet_mask", ":LAN:SMASk?"),
    ("gateway", ":LAN:GATeway?"),
    ("dns", ":LAN:DNS?"),
    ("mac", ":LAN:MAC?"),
]


def read_measurements(
    scope: BaseTransport,
    *,
    channel: int,
    measurements: list[str] | None = None,
) -> dict[str, dict[str, object]]:
    channel = _validate_analog_channel(channel, "channel")
    requested = validate_measurement_names(measurements)
    results: dict[str, dict[str, object]] = {}
    with scope.locked():
        for key in requested:
            item, unit = MEASUREMENT_ITEMS[key]
            raw = scope.query(f":MEASure:ITEM? {item},CHANnel{channel}")
            value, valid = _parse_measurement_value(raw)
            results[key] = {
                "value": value,
                "unit": unit,
                "raw": raw,
                "valid": valid,
                "scpi_item": item,
            }
    return results


def validate_measurement_statistics_request(
    *,
    action: str,
    channel: int,
    measurement: str,
    sample_count: int,
) -> tuple[str, int, str, int]:
    normalized_action = action.replace("-", "_").strip().lower()
    if normalized_action not in _MEASUREMENT_STATISTIC_ACTIONS:
        raise ValueError("action must be one of: start, read, reset, stop.")
    normalized_channel = _validate_analog_channel(channel, "channel")
    normalized_measurement = _normalize_measurement_name(measurement)
    if normalized_action == "start" and (
        isinstance(sample_count, bool)
        or not isinstance(sample_count, int)
        or not 2 <= sample_count <= 100_000
    ):
        raise ValueError("sample_count must be an integer from 2 to 100000.")
    return (
        normalized_action,
        normalized_channel,
        normalized_measurement,
        sample_count,
    )


def configure_measurement_statistics(
    scope: BaseTransport,
    *,
    action: str,
    channel: int,
    measurement: str,
    sample_count: int = 1000,
) -> dict[str, object]:
    action, channel, measurement, sample_count = (
        validate_measurement_statistics_request(
            action=action,
            channel=channel,
            measurement=measurement,
            sample_count=sample_count,
        )
    )
    if action == "read":
        raise ValueError("Use read_measurement_statistics for action='read'.")

    item, unit = MEASUREMENT_ITEMS[measurement]
    with scope.locked():
        clear_status(scope)
        if action == "start":
            scope.write(f":MEASure:STATistic:COUNt {sample_count}\n")
            scope.write(
                f":MEASure:STATistic:ITEM {item},CHANnel{channel}\n"
            )
            scope.write(":MEASure:STATistic:DISPlay ON\n")
            scope.write(":MEASure:STATistic:RESet\n")
        elif action == "reset":
            scope.write(":MEASure:STATistic:RESet\n")
        else:
            scope.write(":MEASure:STATistic:DISPlay OFF\n")

        display_enabled, configured_count = _read_measurement_statistics_config(
            scope
        )
        errors = read_system_errors(scope)
        if errors:
            raise RigolDhoError(
                "Instrument reported SCPI errors after measurement statistics "
                f"{action}: " + "; ".join(errors)
            )

    result: dict[str, object] = {
        "action": action,
        "channel": channel,
        "measurement": measurement,
        "scpi_item": item,
        "unit": unit,
        "display_enabled": display_enabled,
        "configured_count": configured_count,
    }
    if action in {"start", "reset"}:
        result["reset_scope"] = "all_active_statistics"
    return result


def read_measurement_statistics(
    scope: BaseTransport,
    *,
    channel: int,
    measurement: str,
) -> dict[str, object]:
    _, channel, measurement, _ = validate_measurement_statistics_request(
        action="read",
        channel=channel,
        measurement=measurement,
        sample_count=1000,
    )
    item, unit = MEASUREMENT_ITEMS[measurement]
    statistics_results: dict[str, dict[str, object]] = {}
    with scope.locked():
        display_enabled, configured_count = _read_measurement_statistics_config(
            scope
        )
        for key, result_type in MEASUREMENT_STATISTIC_TYPES:
            raw = scope.query(
                f":MEASure:STATistic:ITEM? {result_type},{item},"
                f"CHANnel{channel}"
            )
            value, valid = _parse_measurement_value(raw)
            result_unit = unit
            if key == "count":
                result_unit = "count"
                if valid and value is not None:
                    integer_value = int(round(value))
                    valid = math.isclose(value, integer_value, abs_tol=1e-9)
                    value = integer_value if valid else value
            statistics_results[key] = {
                "value": value,
                "unit": result_unit,
                "raw": raw,
                "valid": valid,
                "scpi_type": result_type,
            }

    return {
        "channel": channel,
        "measurement": measurement,
        "scpi_item": item,
        "unit": unit,
        "display_enabled": display_enabled,
        "configured_count": configured_count,
        "statistics": statistics_results,
    }


def _read_measurement_statistics_config(
    scope: BaseTransport,
) -> tuple[bool, int]:
    display_raw = scope.query(":MEASure:STATistic:DISPlay?").strip().upper()
    if display_raw not in {"0", "OFF", "1", "ON"}:
        raise RigolDhoError(
            f"Instrument returned an invalid statistics display state {display_raw!r}."
        )
    display_enabled = display_raw in {"1", "ON"}
    count_raw = scope.query(":MEASure:STATistic:COUNt?").strip()
    try:
        count_value = float(count_raw)
        configured_count = int(round(count_value))
    except (ValueError, OverflowError) as exc:
        raise RigolDhoError(
            f"Instrument returned an invalid statistic count {count_raw!r}."
        ) from exc
    if (
        not math.isclose(count_value, configured_count, abs_tol=1e-9)
        or not 2 <= configured_count <= 100_000
    ):
        raise RigolDhoError(
            "Instrument returned statistic count outside 2..100000: "
            f"{configured_count}."
        )
    return display_enabled, configured_count


def validate_measurement_names(measurements: list[str] | None) -> list[str]:
    requested = measurements or DEFAULT_MEASUREMENTS
    return [_normalize_measurement_name(name) for name in requested]


def validate_measurement_channels(
    channel: int,
    channels: list[int] | None,
) -> list[int]:
    if channels is None:
        return [_validate_analog_channel(channel, "channel")]
    if not channels:
        raise ValueError("channels must not be empty.")
    normalized: list[int] = []
    for item in channels:
        item = _validate_analog_channel(item, "channels item")
        if item in normalized:
            raise ValueError(f"Duplicate channel {item} in channels.")
        normalized.append(item)
    return normalized


def validate_timing_measurement_request(
    *,
    source_channel_a: int,
    source_channel_b: int,
    measurements: list[str] | None,
) -> tuple[int, int, list[str]]:
    source_channel_a = _validate_analog_channel(
        source_channel_a,
        "source_channel_a",
    )
    source_channel_b = _validate_analog_channel(
        source_channel_b,
        "source_channel_b",
    )
    if source_channel_a == source_channel_b:
        raise ValueError("Timing measurements require two different channels.")
    requested = measurements or DEFAULT_TIMING_MEASUREMENTS
    normalized: list[str] = []
    for name in requested:
        key = name.replace("-", "_").strip().lower()
        if key not in TIMING_MEASUREMENT_ITEMS:
            raise ValueError(f"Unsupported timing measurement {name!r}.")
        normalized.append(key)
    return source_channel_a, source_channel_b, normalized


def read_timing_measurements(
    scope: BaseTransport,
    *,
    source_channel_a: int,
    source_channel_b: int,
    measurements: list[str] | None = None,
) -> dict[str, dict[str, object]]:
    source_channel_a, source_channel_b, requested = (
        validate_timing_measurement_request(
            source_channel_a=source_channel_a,
            source_channel_b=source_channel_b,
            measurements=measurements,
        )
    )
    results: dict[str, dict[str, object]] = {}
    with scope.locked():
        for key in requested:
            item, unit = TIMING_MEASUREMENT_ITEMS[key]
            raw = scope.query(
                f":MEASure:ITEM? {item},"
                f"CHANnel{source_channel_a},CHANnel{source_channel_b}"
            )
            value, valid = _parse_measurement_value(raw)
            results[key] = {
                "value": value,
                "unit": unit,
                "raw": raw,
                "valid": valid,
                "scpi_item": item,
            }
    return results


def validate_cursor_options(
    *,
    mode: str,
    axis: str,
    source_channel: int,
    source_channel_b: int | None,
    cursor_a: float | None,
    cursor_b: float | None,
    settle_s: float,
) -> tuple[str, str, int, int | None]:
    try:
        normalized_mode = _normalize_choice(mode, _CURSOR_MODES)
    except ValueError as exc:
        raise ValueError("mode must be one of: manual, track.") from exc
    try:
        normalized_axis = _normalize_choice(axis, _CURSOR_AXES)
    except ValueError as exc:
        raise ValueError("axis must be one of: time, x, amplitude, y.") from exc
    source_channel = _validate_analog_channel(source_channel, "source_channel")
    if source_channel_b is not None:
        source_channel_b = _validate_analog_channel(
            source_channel_b,
            "source_channel_b",
        )
    if normalized_mode == "manual" and source_channel_b is not None:
        raise ValueError("source_channel_b is only valid in track mode.")
    if normalized_mode == "track" and source_channel_b is None:
        source_channel_b = source_channel
    for label, value in (("cursor_a", cursor_a), ("cursor_b", cursor_b)):
        if value is None:
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{label} must be a finite number.")
        if not math.isfinite(value):
            raise ValueError(f"{label} must be a finite number.")
    if (
        isinstance(settle_s, bool)
        or not isinstance(settle_s, (int, float))
        or not math.isfinite(settle_s)
        or not 0 <= settle_s <= 5
    ):
        raise ValueError("settle_s must be between 0 and 5 seconds.")
    return normalized_mode, normalized_axis, source_channel, source_channel_b


def configure_cursor_measurement(
    scope: BaseTransport,
    *,
    mode: str = "manual",
    axis: str = "time",
    source_channel: int = 1,
    source_channel_b: int | None = None,
    cursor_a: float | None = None,
    cursor_b: float | None = None,
    settle_s: float = 0.5,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, object]:
    normalized_mode, normalized_axis, source_channel, source_channel_b = (
        validate_cursor_options(
            mode=mode,
            axis=axis,
            source_channel=source_channel,
            source_channel_b=source_channel_b,
            cursor_a=cursor_a,
            cursor_b=cursor_b,
            settle_s=settle_s,
        )
    )

    commands = [
        f":CURSor:MODE {'MANual' if normalized_mode == 'manual' else 'TRACk'}"
    ]
    if normalized_mode == "manual":
        commands.extend(
            [
                ":CURSor:MANual:TYPE "
                + ("TIME" if normalized_axis == "time" else "AMPLitude"),
                f":CURSor:MANual:SOURce CHANnel{source_channel}",
            ]
        )
        prefix = ":CURSor:MANual"
    else:
        commands.extend(
            [
                f":CURSor:TRACk:MODE {'X' if normalized_axis == 'time' else 'Y'}",
                f":CURSor:TRACk:SOURce1 CHANnel{source_channel}",
                f":CURSor:TRACk:SOURce2 CHANnel{source_channel_b}",
            ]
        )
        prefix = ":CURSor:TRACk"

    position_suffix_a = "CAX" if normalized_axis == "time" else "CAY"
    position_suffix_b = "CBX" if normalized_axis == "time" else "CBY"
    if cursor_a is not None:
        commands.append(f"{prefix}:{position_suffix_a} {cursor_a:g}")
    if cursor_b is not None:
        commands.append(f"{prefix}:{position_suffix_b} {cursor_b:g}")
    _write_checked(scope, commands)
    if settle_s:
        sleep(settle_s)

    if normalized_mode == "manual":
        return _read_manual_cursor_measurement(scope, normalized_axis)
    return _read_track_cursor_measurement(scope, normalized_axis)


def _read_manual_cursor_measurement(
    scope: BaseTransport,
    axis: str,
) -> dict[str, object]:
    position_unit = "s" if axis == "time" else "V"
    position_a = "CAX" if axis == "time" else "CAY"
    position_b = "CBX" if axis == "time" else "CBY"
    value_a = "AXValue" if axis == "time" else "AYValue"
    value_b = "BXValue" if axis == "time" else "BYValue"
    result: dict[str, object] = {}
    with scope.locked():
        mode_raw = scope.query(":CURSor:MODE?")
        axis_raw = scope.query(":CURSor:MANual:TYPE?")
        source_a = scope.query(":CURSor:MANual:SOURce?").strip().upper()
        result.update(
            {
                "mode": _normalize_cursor_mode_readback(mode_raw),
                "axis": _normalize_cursor_axis_readback(axis_raw),
                "source_a": source_a,
                "source_b": None,
                "position_a": _cursor_value(
                    scope.query(f":CURSor:MANual:{position_a}?"), position_unit
                ),
                "position_b": _cursor_value(
                    scope.query(f":CURSor:MANual:{position_b}?"), position_unit
                ),
                "cursor_a": {
                    "x" if axis == "time" else "y": _cursor_value(
                        scope.query(f":CURSor:MANual:{value_a}?"), position_unit
                    )
                },
                "cursor_b": {
                    "x" if axis == "time" else "y": _cursor_value(
                        scope.query(f":CURSor:MANual:{value_b}?"), position_unit
                    )
                },
            }
        )
        if axis == "time":
            result["delta_x"] = _cursor_value(
                scope.query(":CURSor:MANual:XDELta?"), "s"
            )
            result["inverse_delta_x"] = _cursor_value(
                scope.query(":CURSor:MANual:IXDelta?"), "Hz"
            )
        else:
            result["delta_y"] = _cursor_value(
                scope.query(":CURSor:MANual:YDELta?"), "V"
            )
    return result


def _read_track_cursor_measurement(
    scope: BaseTransport,
    axis: str,
) -> dict[str, object]:
    position_unit = "s" if axis == "time" else "V"
    position_a = "CAX" if axis == "time" else "CAY"
    position_b = "CBX" if axis == "time" else "CBY"
    with scope.locked():
        mode_raw = scope.query(":CURSor:MODE?")
        axis_raw = scope.query(":CURSor:TRACk:MODE?")
        return {
            "mode": _normalize_cursor_mode_readback(mode_raw),
            "axis": _normalize_cursor_axis_readback(axis_raw),
            "source_a": scope.query(":CURSor:TRACk:SOURce1?").strip().upper(),
            "source_b": scope.query(":CURSor:TRACk:SOURce2?").strip().upper(),
            "position_a": _cursor_value(
                scope.query(f":CURSor:TRACk:{position_a}?"), position_unit
            ),
            "position_b": _cursor_value(
                scope.query(f":CURSor:TRACk:{position_b}?"), position_unit
            ),
            "cursor_a": {
                "x": _cursor_value(scope.query(":CURSor:TRACk:AXValue?"), "s"),
                "y": _cursor_value(scope.query(":CURSor:TRACk:AYValue?"), "V"),
            },
            "cursor_b": {
                "x": _cursor_value(scope.query(":CURSor:TRACk:BXValue?"), "s"),
                "y": _cursor_value(scope.query(":CURSor:TRACk:BYValue?"), "V"),
            },
            "delta_x": _cursor_value(
                scope.query(":CURSor:TRACk:XDELta?"), "s"
            ),
            "inverse_delta_x": _cursor_value(
                scope.query(":CURSor:TRACk:IXDelta?"), "Hz"
            ),
            "delta_y": _cursor_value(
                scope.query(":CURSor:TRACk:YDELta?"), "V"
            ),
        }


def _cursor_value(raw: str, unit: str) -> dict[str, object]:
    value, valid = _parse_measurement_value(raw)
    return {"value": value, "unit": unit, "raw": raw, "valid": valid}


def _normalize_cursor_mode_readback(raw: str) -> str:
    normalized = raw.strip().upper()
    if normalized.startswith("MAN"):
        return "manual"
    if normalized.startswith("TRAC"):
        return "track"
    raise RigolDhoError(f"Unexpected cursor mode readback: {raw!r}.")


def _normalize_cursor_axis_readback(raw: str) -> str:
    normalized = raw.strip().upper()
    if normalized in {"TIME", "X"}:
        return "time"
    if normalized in {"AMPL", "AMPLITUDE", "Y"}:
        return "amplitude"
    raise RigolDhoError(f"Unexpected cursor axis readback: {raw!r}.")


def read_lan_status(scope: BaseTransport) -> dict[str, str]:
    with scope.locked():
        return {label: scope.query(command) for label, command in LAN_STATUS_QUERIES}


def configure_lan_static(
    scope: BaseTransport,
    *,
    ip_address: str,
    subnet_mask: str,
    gateway: str | None = None,
    dns: str | None = None,
    apply: bool = True,
) -> None:
    ip_address = _normalize_ipv4_address(ip_address, "ip_address")
    subnet_mask = _normalize_ipv4_address(subnet_mask, "subnet_mask")
    gateway = _normalize_ipv4_address(gateway, "gateway") if gateway is not None else None
    dns = _normalize_ipv4_address(dns, "dns") if dns is not None else None

    commands = [
        ":LAN:DHCP OFF",
        ":LAN:AUToip OFF",
        ":LAN:MANual ON",
        f":LAN:IPADdress {ip_address}",
        f":LAN:SMASk {subnet_mask}",
    ]
    if gateway is not None:
        commands.append(f":LAN:GATeway {gateway}")
    if dns is not None:
        commands.append(f":LAN:DNS {dns}")
    if apply:
        commands.append(":LAN:APPLy")
    _write_checked(scope, commands)


def _normalize_measurement_name(name: str) -> str:
    key = name.replace("-", "_").strip().lower()
    if key not in MEASUREMENT_ITEMS:
        raise ValueError(f"Unsupported measurement {name!r}.")
    return key


def _parse_measurement_value(raw: str) -> tuple[float | None, bool]:
    stripped = raw.strip()
    try:
        value = float(stripped)
    except ValueError:
        return None, False
    if abs(value) >= 9e37:
        return value, False
    return value, True


def _normalize_ipv4_address(value: str, label: str) -> str:
    try:
        parsed = ipaddress.ip_address(value.strip())
    except ValueError as exc:
        raise ValueError(f"{label} must be a valid IPv4 address.") from exc
    if parsed.version != 4:
        raise ValueError(f"{label} must be a valid IPv4 address.")
    return str(parsed)


def _write_checked(scope: BaseTransport, commands: list[str]) -> None:
    with scope.locked():
        clear_status(scope)
        for command in commands:
            scope.write(command + "\n")
        errors = read_system_errors(scope)
        if errors:
            raise RigolDhoError(
                "Instrument reported SCPI errors after configuration: "
                + "; ".join(errors)
            )


_COUPLINGS = {
    "AC": "AC",
    "DC": "DC",
    "GND": "GND",
    "GROUND": "GND",
}
_TRIGGER_MODES = {
    "EDGE": "EDGE",
}
_PULSE_POLARITIES = {
    "POSITIVE": "POSitive",
    "POS": "POSitive",
    "NEGATIVE": "NEGative",
    "NEG": "NEGative",
}
_PULSE_CONDITIONS = {
    "GREATER_THAN": "GREater",
    "GREATER": "GREater",
    "GRE": "GREater",
    "LESS_THAN": "LESS",
    "LESS": "LESS",
    "BETWEEN": "GLESs",
    "GLESS": "GLESs",
    "GLES": "GLESs",
}
_SLOPES = {
    "POSITIVE": "POSitive",
    "POS": "POSitive",
    "RISING": "POSitive",
    "NEGATIVE": "NEGative",
    "NEG": "NEGative",
    "FALLING": "NEGative",
}
_ACQ_TYPES = {
    "NORMAL": "NORMal",
    "NORM": "NORMal",
    "AVERAGE": "AVERage",
    "AVER": "AVERage",
    "PEAK": "PEAK",
    "HIGH_RESOLUTION": "HRESolution",
    "HIGHRESOLUTION": "HRESolution",
    "HRESOLUTION": "HRESolution",
    "HRES": "HRESolution",
}
_CONTROL_ACTIONS = {
    "RUN": ":RUN",
    "START": ":RUN",
    "STOP": ":STOP",
    "SINGLE": ":SINGle",
    "SING": ":SINGle",
}
_CURSOR_MODES = {
    "MANUAL": "manual",
    "MAN": "manual",
    "TRACK": "track",
    "TRAC": "track",
}
_CURSOR_AXES = {
    "TIME": "time",
    "X": "time",
    "AMPLITUDE": "amplitude",
    "AMPL": "amplitude",
    "VOLTAGE": "amplitude",
    "Y": "amplitude",
}


def _normalize_choice(value: str, choices: dict[str, str]) -> str:
    key = value.replace("-", "_").strip().upper()
    if key not in choices:
        raise ValueError(f"Unsupported value {value!r}.")
    return choices[key]


def _normalize_control_action(action: str) -> str:
    key = action.replace("-", "_").strip().upper()
    if key not in _CONTROL_ACTIONS:
        raise ValueError("action must be one of: run, stop, single.")
    return _CONTROL_ACTIONS[key]


def _normalize_trigger_source(source: str) -> str:
    normalized = source.replace(" ", "").strip().upper()
    if normalized.startswith("CH"):
        suffix = normalized.removeprefix("CHANNEL").removeprefix("CHAN").removeprefix("CH")
        if suffix.isdigit():
            return f"CHANnel{suffix}"
    raise ValueError(f"Unsupported trigger source {source!r}.")


def _validate_analog_channel(channel: int, label: str) -> int:
    if isinstance(channel, bool) or not isinstance(channel, int) or not 1 <= channel <= 4:
        raise ValueError(f"{label} must be an integer from 1 to 4.")
    return channel


def _normalize_memory_depth(memory_depth: str | int) -> str:
    if isinstance(memory_depth, int):
        if memory_depth <= 0:
            raise ValueError("memory_depth must be positive.")
        return str(memory_depth)
    normalized = memory_depth.strip().upper()
    if normalized == "AUTO":
        return "AUTO"
    return normalized


def _require_positive(value: float, label: str) -> None:
    if value <= 0:
        raise ValueError(f"{label} must be positive.")


def read_screen_waveform(scope: BaseTransport, channel: int, points: int) -> Waveform:
    if points <= 0:
        raise ValueError("points must be positive.")
    selected_points = min(points, _NORMAL_WAVEFORM_MAX_POINTS)
    with scope.locked():
        for command in [
            f":WAVeform:SOURce CHANnel{channel}",
            ":WAVeform:MODE NORMal",
            ":WAVeform:FORMat BYTE",
            ":WAVeform:STARt 1",
            f":WAVeform:STOP {selected_points}",
        ]:
            scope.write(command + "\n")

        preamble = scope.query(":WAVeform:PREamble?")

        scope.write(":WAVeform:DATA?\n")
        payload = scope.read_binary_block()

    return _waveform_from_byte_payload(scope, channel, preamble, payload)


def read_memory_waveform(
    scope: BaseTransport,
    *,
    channel: int,
    start: int = 1,
    points: int = 10_000,
    stop_before_capture: bool = False,
) -> Waveform:
    if start <= 0:
        raise ValueError("start must be positive.")
    if points <= 0:
        raise ValueError("points must be positive.")

    stop = start + points - 1
    with scope.locked():
        clear_status(scope)
        status = scope.query(":TRIGger:STATus?").strip().upper()
        if status != "STOP":
            if not stop_before_capture:
                raise RigolDhoError(
                    "Memory waveform capture requires STOP state. "
                    "Pass stop_before_capture=True to explicitly stop acquisition first."
                )
            scope.write(":STOP\n")
            time.sleep(0.2)

        for command in [
            f":WAVeform:SOURce CHANnel{channel}",
            ":WAVeform:MODE RAW",
            ":WAVeform:FORMat BYTE",
            f":WAVeform:STARt {start}",
            f":WAVeform:STOP {stop}",
        ]:
            scope.write(command + "\n")

        preamble = scope.query(":WAVeform:PREamble?")
        scope.write(":WAVeform:DATA?\n")
        payload = scope.read_binary_block()
        errors = read_system_errors(scope)
        if errors:
            raise RigolDhoError(
                "Instrument reported SCPI errors after memory capture: "
                + "; ".join(errors)
            )

    return _waveform_from_byte_payload(scope, channel, preamble, payload)


def prepare_memory_waveform_capture(
    scope: BaseTransport,
    *,
    channel: int,
    stop_before_capture: bool = False,
) -> int:
    """Prepare stopped RAW capture and return the instrument's record depth."""

    _validate_analog_channel(channel, "channel")
    with scope.locked():
        clear_status(scope)
        status = scope.query(":TRIGger:STATus?").strip().upper()
        if status != "STOP":
            if not stop_before_capture:
                raise RigolDhoError(
                    "Memory waveform capture requires STOP state. "
                    "Pass stop_before_capture=True to explicitly stop acquisition first."
                )
            scope.write(":STOP\n")
            time.sleep(0.2)
            status = scope.query(":TRIGger:STATus?").strip().upper()
            if status != "STOP":
                raise RigolDhoError(
                    "Instrument did not enter STOP state before memory capture; "
                    f"last status was {status!r}."
                )

        for command in [
            f":WAVeform:SOURce CHANnel{channel}",
            ":WAVeform:MODE RAW",
            ":WAVeform:FORMat BYTE",
        ]:
            scope.write(command + "\n")

        available_points = _parse_memory_depth(scope.query(":ACQuire:MDEPth?"))
        errors = read_system_errors(scope)
        if errors:
            raise RigolDhoError(
                "Instrument reported SCPI errors while preparing memory capture: "
                + "; ".join(errors)
            )
    return available_points


def read_memory_waveform_chunk(
    scope: BaseTransport,
    *,
    channel: int,
    start: int,
    points: int,
) -> Waveform:
    """Read one bounded RAW memory window from an already stopped acquisition."""

    _validate_analog_channel(channel, "channel")
    if start <= 0:
        raise ValueError("start must be positive.")
    if points <= 0:
        raise ValueError("points must be positive.")

    stop = start + points - 1
    with scope.locked():
        status_before = scope.query(":TRIGger:STATus?").strip().upper()
        if status_before != "STOP":
            raise RigolDhoError(
                "Memory waveform chunk requires STOP state; "
                f"status before read was {status_before!r}."
            )

        for command in [
            f":WAVeform:SOURce CHANnel{channel}",
            ":WAVeform:MODE RAW",
            ":WAVeform:FORMat BYTE",
            f":WAVeform:STARt {start}",
            f":WAVeform:STOP {stop}",
        ]:
            scope.write(command + "\n")

        preamble = scope.query(":WAVeform:PREamble?")
        scope.write(":WAVeform:DATA?\n")
        payload = scope.read_binary_block()

        status_after = scope.query(":TRIGger:STATus?").strip().upper()
        if status_after != "STOP":
            raise RigolDhoError(
                "Instrument left STOP state during memory waveform chunk; "
                f"status after read was {status_after!r}."
            )
        errors = read_system_errors(scope)
        if errors:
            raise RigolDhoError(
                "Instrument reported SCPI errors after memory chunk: "
                + "; ".join(errors)
            )

    waveform = _waveform_from_byte_payload(scope, channel, preamble, payload)
    if len(waveform.raw) != points:
        raise RigolDhoError(
            "Memory waveform chunk returned an unexpected point count: "
            f"requested {points}, received {len(waveform.raw)}."
        )
    return waveform


def _parse_memory_depth(response: str) -> int:
    normalized = response.strip().upper()
    multipliers = {"K": 1_000, "M": 1_000_000}
    multiplier = 1
    if normalized[-1:] in multipliers:
        multiplier = multipliers[normalized[-1]]
        normalized = normalized[:-1]
    try:
        points = int(float(normalized) * multiplier)
    except ValueError as exc:
        raise RigolDhoError(
            f"Instrument returned an invalid memory depth {response!r}."
        ) from exc
    if points <= 0:
        raise RigolDhoError(
            f"Instrument returned a non-positive memory depth {response!r}."
        )
    return points


def _waveform_from_byte_payload(
    scope: BaseTransport,
    channel: int,
    preamble: str,
    payload: bytes,
) -> Waveform:
    parts = preamble.split(",")
    fmt = int(parts[0])
    returned_points = int(parts[2])
    x_increment = float(parts[4])
    y_increment = float(parts[7])
    y_origin = float(parts[8])
    y_reference = float(parts[9])

    if fmt != 0:
        raise RigolDhoError(f"Expected BYTE waveform format, got preamble format {fmt}")

    if not payload:
        raise RigolDhoError("Waveform payload did not contain any points.")
    if len(payload) != returned_points:
        raise RigolDhoError(
            "Waveform payload length did not match the preamble point count: "
            f"payload length {len(payload)}, preamble points {returned_points}."
        )
    raw = list(payload)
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
