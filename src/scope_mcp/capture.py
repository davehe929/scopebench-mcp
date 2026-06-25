"""Capture file helpers."""

from __future__ import annotations

import csv
from pathlib import Path

from scope_mcp.models import Waveform


def write_waveform_csv(path: Path, waveform: Waveform) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["index", "time_s", "raw", "voltage_v"])
        for index, (raw, volts) in enumerate(zip(waveform.raw, waveform.volts)):
            writer.writerow([index, index * waveform.x_increment_s, raw, volts])
