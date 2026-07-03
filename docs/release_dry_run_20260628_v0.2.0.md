# Release Dry Run - scopebench-mcp v0.2.0 - 2026-06-28

This note records the local release dry run for `scopebench-mcp` v0.2.0.

## Release Target

```text
Package version: 0.2.0
Planned local private milestone tag: v0.2.0
License: Apache-2.0
Python: >=3.11
```

v0.2.0 adds multi-channel observation, synchronized event evidence, and
optional LAN WebControl to the verified DHO804D USB/LAN MVP.

## Package Verification

The project installed successfully through the same editable-build path used
by CI:

```text
python -m pip install -e .
Successfully built scopebench-mcp
Successfully installed scopebench-mcp-0.2.0
```

Verified metadata:

```text
project.name: scopebench-mcp
project.version: 0.2.0
entry point: scopebench-mcp = scopebench_mcp.__main__:main
installed distribution version: 0.2.0
license: Apache-2.0
```

Core package imports and all 20 MCP tool registrations succeeded.

## No-Hardware Verification

The complete suite passed in both the project virtual environment and the
bundled core Python environment:

```text
Ran 118 tests
OK
```

Additional checks:

```text
compileall: OK
pip check: no broken requirements
git diff --check: OK
MCP tool count: 20
```

## Hardware Claims In Scope

Validated device:

```text
RIGOL TECHNOLOGIES,DHO804D,YOUR_SCOPE_SERIAL,00.01.05
USB0::0x1AB1::0x044D::YOUR_SCOPE_SERIAL::INSTR
```

Verified support includes:

- USB VISA / USBTMC discovery, targeting, configuration, status, measurement,
  cursor, acquisition control, screenshot, screen waveform, bounded stopped
  memory, and synchronized multi-channel SINGLE evidence
- raw LAN TCP SCPI on manual host/port `192.168.42.3:5555`
- direct static Ethernet and X1 Pro Wi-Fi-to-wired router topology
- LAN configuration, measurement, timing, cursor, acquisition control, and
  consecutive binary-block parity
- LAN HTTP WebControl discovery, read-only panel capture, and confirmation-gated
  click/tap/drag evidence
- static scope LAN settings surviving power-off/power-on

Detailed observations are recorded in `docs/compatibility_matrix.md` and
`docs/hardware_smoke_tests.md`.

## Public Tree Hygiene

Tracked-file scans found no tracked:

- `.private/` files
- generated capture evidence other than `captures/.gitkeep`
- downloaded files under `docs/vendor/`
- PDF, CHM, installer, archive, image, waveform CSV, NPY, BIN, or video assets
- files larger than 1 MiB
- documentation references to this workstation's absolute local paths

Ignore-rule probes passed for:

- `.private/`
- generated `captures/` content
- `docs/vendor/`
- the local root `diff.patch` scratch file

`diff.patch` remains on the workstation but is intentionally untracked and is
now explicitly ignored. README, LICENSE, examples, CI, skill guidance, vendor
reference links, compatibility notes, and release notes are present in the
public tree.

## Release Boundary

The release does not claim:

- automatic LAN discovery
- support for every DHO800 model or firmware
- full multi-vendor abstraction
- unbounded deep-memory transfer
- electrical safety verification of probes or the device under test
- permission to expose SCPI or WebControl ports to WAN

Hardware smoke remains manual and is not part of CI.
