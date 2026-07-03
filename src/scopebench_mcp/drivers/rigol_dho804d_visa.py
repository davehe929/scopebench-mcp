#!/usr/bin/env python
"""Compatibility CLI for the verified RIGOL DHO804D VISA helper.

The implementation now delegates to reusable transport and driver modules,
while preserving the original command-line behavior.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scopebench_mcp.capture import write_waveform_csv
from scopebench_mcp.drivers.rigol_dho import (
    RigolDhoError,
    identify,
    read_screen_waveform,
    read_status,
    setup_basic,
)
from scopebench_mcp.models import Waveform
from scopebench_mcp.transports.visa import VisaError, VisaTransport, select_usb_resource


VisaInstrument = VisaTransport
write_csv = write_waveform_csv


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
    parser.add_argument("--serial", help="Optional USB serial filter and identity check.")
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
        with VisaTransport(args.resource, args.timeout_ms, open_instrument=False) as scope:
            resources = scope.list_resources()
            if args.serial:
                try:
                    resources = [
                        select_usb_resource(resources, serial=args.serial),
                    ]
                except VisaError:
                    resources = []
            if not resources:
                print("No VISA instruments found.")
                return 1
            for resource in resources:
                print(resource)
            return 0

    try:
        resource = _resolve_optional_serial_resource(
            args.resource,
            args.serial,
            args.timeout_ms,
        )
        with VisaTransport(resource, args.timeout_ms) as scope:
            idn_raw = None
            if args.serial:
                idn_raw = identify(scope)
                _validate_serial(args.serial, idn_raw)
            if args.command == "idn":
                print(idn_raw or identify(scope))
            elif args.command == "status":
                for label, value in read_status(scope, args.channel).items():
                    print(f"{label}: {value}")
            elif args.command == "setup-basic":
                setup_basic(scope, args.channel)
                print(f"Applied basic viewing setup on CH{args.channel}.")
            elif args.command == "read-screen":
                waveform = read_screen_waveform(scope, args.channel, args.points)
                print_waveform_summary(waveform)
                if args.csv:
                    write_waveform_csv(args.csv, waveform)
                    print(f"csv: {args.csv}")
    except (VisaError, RigolDhoError) as exc:
        print(f"VISA error: {exc}")
        return 1
    return 0


def _resolve_optional_serial_resource(
    resource: str | None,
    serial: str | None,
    timeout_ms: int,
) -> str | None:
    if serial is None:
        return resource
    if resource is not None:
        return select_usb_resource([], resource=resource, serial=serial)
    with VisaTransport(resource=None, timeout_ms=timeout_ms, open_instrument=False) as scope:
        return select_usb_resource(scope.list_resources(), serial=serial)


def _validate_serial(expected: str, idn_raw: str) -> None:
    parts = [part.strip() for part in idn_raw.split(",")]
    actual = parts[2] if len(parts) > 2 else ""
    if actual.upper() != expected.strip().upper():
        raise VisaError(
            f"Connected instrument serial {actual!r} does not match requested "
            f"serial {expected!r}."
        )


if __name__ == "__main__":
    raise SystemExit(main())
