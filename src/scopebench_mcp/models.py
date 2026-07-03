"""Shared data models for scopebench-mcp."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Waveform:
    resource: str
    channel: int
    preamble: str
    x_increment_s: float
    time_span_s: float
    min_v: float
    max_v: float
    vpp_v: float
    mean_v: float
    raw: list[int]
    volts: list[float]


@dataclass
class CaptureFiles:
    directory: str
    metadata: str
    waveform_csv: str
    preview_image: str
    screen_image: str | None = None


@dataclass
class CaptureReport:
    channel: int
    points: int
    time_span_s: float
    x_increment_s: float
    summary: dict[str, float]
    files: CaptureFiles


@dataclass
class SingleTriggerWaitResult:
    triggered: bool
    timed_out: bool
    elapsed_s: float
    last_status: str
    state_transitions: list[dict[str, object]]
    timeout_stop_sent: bool
    sweep_mode: str
    observed_active_state: bool
