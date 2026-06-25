#!/usr/bin/env python
"""Minimal RIGOL DHO804D VISA helper.

This intentionally avoids pyvisa so it can run on a Windows machine with
NI-VISA / IVI installed even when the project Python environment is bare.
"""

from __future__ import annotations

import argparse
import csv
import ctypes
import statistics
from dataclasses import dataclass
from pathlib import Path


VI_SUCCESS_MAX_CNT = 0x3FFF0006
VI_ATTR_TMO_VALUE = 0x3FFF001A
DEFAULT_VENDOR = "0x1AB1"
DEFAULT_PRODUCT = "0x044D"


ViSession = ctypes.c_uint32
ViFindList = ctypes.c_uint32
ViUInt32 = ctypes.c_uint32


class VisaError(RuntimeError):
    pass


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


class VisaInstrument:
    def __init__(
        self,
        resource: str | None = None,
        timeout_ms: int = 5000,
        open_instrument: bool = True,
    ):
        self.visa = ctypes.WinDLL("visa64.dll")
        self.rm = ViSession(0)
        self.instr = ViSession(0)
        self.resource = resource
        self.timeout_ms = timeout_ms
        self.open_instrument = open_instrument

    def __enter__(self) -> "VisaInstrument":
        self._check(self.visa.viOpenDefaultRM(ctypes.byref(self.rm)), "viOpenDefaultRM")
        if not self.open_instrument:
            return self
        if self.resource is None:
            self.resource = self.find_rigol_resource()
        self._check(
            self.visa.viOpen(
                self.rm,
                ctypes.c_char_p(self.resource.encode("ascii")),
                0,
                self.timeout_ms,
                ctypes.byref(self.instr),
            ),
            f"viOpen {self.resource}",
        )
        self.visa.viSetAttribute(self.instr, VI_ATTR_TMO_VALUE, self.timeout_ms)
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self.instr.value:
            self.visa.viClose(self.instr)
        if self.rm.value:
            self.visa.viClose(self.rm)

    def _check(self, status: int, what: str) -> None:
        if status < 0:
            raise VisaError(f"{what} failed with VISA status {status}")

    def list_resources(self) -> list[str]:
        find_list = ViFindList(0)
        count = ViUInt32(0)
        desc = ctypes.create_string_buffer(512)
        status = self.visa.viFindRsrc(
            self.rm,
            ctypes.c_char_p(b"?*INSTR"),
            ctypes.byref(find_list),
            ctypes.byref(count),
            desc,
        )
        if status < 0:
            return []
        resources = [desc.value.decode("ascii", errors="replace")]
        for _ in range(count.value - 1):
            buf = ctypes.create_string_buffer(512)
            self._check(self.visa.viFindNext(find_list, buf), "viFindNext")
            resources.append(buf.value.decode("ascii", errors="replace"))
        self.visa.viClose(find_list)
        return resources

    def find_rigol_resource(self) -> str:
        resources = self.list_resources()
        for resource in resources:
            upper = resource.upper()
            if DEFAULT_VENDOR.upper() in upper and DEFAULT_PRODUCT.upper() in upper:
                return resource
        if not resources:
            raise VisaError(
                "No VISA instruments found. Check that the DHO804D is powered on, "
                "connected to the rear USB DEVICE port, and shown as a USB Test and "
                "Measurement Device (IVI)."
            )
        return resources[0]

    def write(self, command: str | bytes) -> None:
        if isinstance(command, str):
            command = command.encode("ascii")
        written = ViUInt32(0)
        self._check(
            self.visa.viWrite(
                self.instr,
                ctypes.c_char_p(command),
                len(command),
                ctypes.byref(written),
            ),
            f"viWrite {command!r}",
        )

    def read(self, size: int = 65536) -> tuple[bytes, int]:
        buf = ctypes.create_string_buffer(size)
        received = ViUInt32(0)
        status = self.visa.viRead(self.instr, buf, size, ctypes.byref(received))
        self._check(status, "viRead")
        return buf.raw[: received.value], status

    def query(self, command: str, size: int = 4096) -> str:
        if not command.endswith("\n"):
            command += "\n"
        self.write(command)
        data, _ = self.read(size)
        return data.decode("ascii", errors="replace").strip()

    def read_binary_block(self) -> bytes:
        first, status = self.read(2)
        if len(first) < 2:
            raise VisaError(
                "Truncated binary block header while reading from instrument. "
                f"Expected 2 bytes, received {len(first)} bytes."
            )
        if not first.startswith(b"#"):
            chunks = [first]
            while status == VI_SUCCESS_MAX_CNT:
                chunk, status = self.read(65536)
                chunks.append(chunk)
            return b"".join(chunks)

        try:
            digit_count = int(chr(first[1]))
        except ValueError as exc:
            raise VisaError(f"Invalid binary block header: {first!r}") from exc
        length_bytes = b""
        while len(length_bytes) < digit_count:
            chunk, _ = self.read(digit_count - len(length_bytes))
            length_bytes += chunk
        payload_len = int(length_bytes.decode("ascii"))

        chunks: list[bytes] = []
        received = 0
        while received < payload_len:
            chunk, _ = self.read(min(65536, payload_len - received))
            chunks.append(chunk)
            received += len(chunk)

        try:
            self.read(1)
        except VisaError:
            pass
        return b"".join(chunks)


def read_screen_waveform(scope: VisaInstrument, channel: int, points: int) -> Waveform:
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
        raise VisaError(f"Expected BYTE waveform format, got preamble format {fmt}")

    scope.write(":WAVeform:DATA?\n")
    payload = scope.read_binary_block()
    raw = list(payload[:returned_points])
    volts = [(value - y_origin - y_reference) * y_increment for value in raw]
    return Waveform(
        resource=scope.resource or "",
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


def setup_basic(scope: VisaInstrument, channel: int) -> None:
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
    for command in commands:
        scope.write(command + "\n")


def write_csv(path: Path, waveform: Waveform) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["index", "time_s", "raw", "voltage_v"])
        for index, (raw, volts) in enumerate(zip(waveform.raw, waveform.volts)):
            writer.writerow([index, index * waveform.x_increment_s, raw, volts])


def print_waveform_summary(waveform: Waveform) -> None:
    print(f"resource: {waveform.resource}")
    print(f"channel: CH{waveform.channel}")
    print(f"preamble: {waveform.preamble}")
    print(f"samples: {len(waveform.volts)}")
    print(f"x_increment_s: {waveform.x_increment_s}")
    print(f"time_span_s: {waveform.time_span_s}")
    print(f"min_v: {waveform.min_v}")
    print(f"max_v: {waveform.max_v}")
    print(f"vpp_v: {waveform.vpp_v}")
    print(f"mean_v: {waveform.mean_v}")


def main() -> int:
    parser = argparse.ArgumentParser(description="RIGOL DHO804D VISA helper")
    parser.add_argument("--resource", help="VISA resource. Auto-detected when omitted.")
    parser.add_argument("--timeout-ms", type=int, default=5000)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="List VISA instrument resources")
    sub.add_parser("idn", help="Query *IDN?")

    status = sub.add_parser("status", help="Read common scope status")
    status.add_argument("--channel", type=int, default=1)

    setup = sub.add_parser("setup-basic", help="Apply a known-good CHx 1 kHz viewing setup")
    setup.add_argument("--channel", type=int, default=1)

    read_screen = sub.add_parser("read-screen", help="Read screen waveform in NORMal/BYTE mode")
    read_screen.add_argument("--channel", type=int, default=1)
    read_screen.add_argument("--points", type=int, default=1000)
    read_screen.add_argument("--csv", type=Path)

    args = parser.parse_args()
    if args.command == "list":
        with VisaInstrument(args.resource, args.timeout_ms, open_instrument=False) as scope:
            resources = scope.list_resources()
            if not resources:
                print("No VISA instruments found.")
                return 1
            for resource in resources:
                print(resource)
            return 0

    try:
        scope_context = VisaInstrument(args.resource, args.timeout_ms)
        with scope_context as scope:
            if args.command == "idn":
                print(scope.query("*IDN?"))
            elif args.command == "status":
                checks = [
                    ("trigger_status", ":TRIGger:STATus?"),
                    ("trigger_mode", ":TRIGger:MODE?"),
                    ("trigger_source", ":TRIGger:EDGE:SOURce?"),
                    ("trigger_level", ":TRIGger:EDGE:LEVel?"),
                    ("time_scale", ":TIMebase:MAIN:SCALe?"),
                    ("acq_depth", ":ACQuire:MDEPth?"),
                    ("channel_display", f":CHANnel{args.channel}:DISPlay?"),
                    ("channel_scale", f":CHANnel{args.channel}:SCALe?"),
                    ("channel_offset", f":CHANnel{args.channel}:OFFSet?"),
                    ("channel_coupling", f":CHANnel{args.channel}:COUPling?"),
                ]
                for label, command in checks:
                    print(f"{label}: {scope.query(command)}")
            elif args.command == "setup-basic":
                setup_basic(scope, args.channel)
                print(f"Applied basic viewing setup on CH{args.channel}.")
            elif args.command == "read-screen":
                waveform = read_screen_waveform(scope, args.channel, args.points)
                print_waveform_summary(waveform)
                if args.csv:
                    write_csv(args.csv, waveform)
                    print(f"csv: {args.csv}")
    except VisaError as exc:
        print(f"VISA error: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

