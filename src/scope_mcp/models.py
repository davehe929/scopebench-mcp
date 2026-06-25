"""Shared data models for scope-mcp."""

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
