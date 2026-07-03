# Release Dry Run - scopebench-mcp v0.3.0 - 2026-06-29

This note records the local release dry run for `scopebench-mcp` v0.3.0.

## Release Target

```text
Package version: 0.3.0
Planned local private milestone tag: v0.3.0
License: Apache-2.0
Python: >=3.11
```

v0.3.0 adds bounded chunked deep-memory evidence, statistical measurement
sessions, and pulse-width-triggered SINGLE capture with optional same-event
RAW memory.

## Package Verification

The project installed successfully through the same editable-build path used
by CI:

```text
python -m pip install -e .
Successfully built scopebench-mcp
Successfully installed scopebench-mcp-0.3.0
```

Verified metadata:

```text
project.name: scopebench-mcp
project.version: 0.3.0
entry point: scopebench-mcp = scopebench_mcp.__main__:main
installed distribution version: 0.3.0
license: Apache-2.0
```

All 23 MCP tools registered successfully. The pulse-capture schema requires
`condition`; optional same-event memory is exposed through `memory_points` and
its bounded memory controls. Internal composition callbacks are not exposed as
MCP inputs.

## No-Hardware Verification

The complete suite passed in both the project virtual environment and the
Codex bundled Python 3.12.13 environment:

```text
Ran 147 tests
OK
```

Additional checks:

```text
compileall: OK in both environments
pip check: no broken requirements
git diff --check: OK
MCP tool count: 23
```

## Hardware Claims In Scope

Validated device:

```text
RIGOL TECHNOLOGIES,DHO804D,YOUR_SCOPE_SERIAL,00.01.05
USB0::0x1AB1::0x044D::YOUR_SCOPE_SERIAL::INSTR
```

New v0.3.0 hardware evidence includes:

- bounded 250,000-point stopped RAW memory over USB/VISA and router LAN as
  contiguous 100k, 100k, and 50k chunks
- statistical measurement start/read/reset/stop over USB and LAN
- greater-than, less-than, and between pulse-width trigger readback over USB,
  plus representative LAN parity
- pulse-triggered bounded SINGLE screen evidence over USB and LAN
- same-event screen, screenshot, and 250,000-point source-channel RAW memory
  over USB and LAN with one event ID and one arm
- timeout behavior that sends STOP and transfers no waveform
- final restoration to EDGE triggering, 10k record depth, and active TD
  acquisition

Detailed observations are recorded in `docs/compatibility_matrix.md` and
`docs/hardware_smoke_tests.md`.

## Client And Platform Claims

The stdio MCP server and canonical skill are documented for Codex, Cursor,
Claude Code, Qoder, and CodeBuddy. Each client still requires its own MCP
configuration and skill discovery path. Plain VS Code requires an MCP-capable
AI extension.

Windows USB and LAN are hardware-verified. macOS/Linux LAN and WebControl are
expected from the platform-independent TCP and Playwright design but are not
hardware-smoke-tested. Direct scope USB on macOS/Linux is not implemented by
the current Windows `visa64.dll` transport. See
`docs/client_platform_compatibility.md` for the full boundary.

## Public Tree Hygiene

The release candidate contains no tracked:

- `.private/` files
- generated capture evidence other than `captures/.gitkeep`
- downloaded files under `docs/vendor/`
- PDF, CHM, installer, archive, image, waveform CSV, NPY, BIN, or video assets
- files larger than 1 MiB
- references to this workstation's absolute local paths

Ignore-rule probes passed for `.private/`, generated `captures/` content,
`docs/vendor/`, the local root `diff.patch`, and Playwright output. README,
LICENSE, examples, CI, skill guidance, vendor reference links, compatibility
notes, and both v0.3.0 release documents are present in the public tree.

## Release Boundary

The release does not claim:

- automatic LAN discovery
- support for every DHO800 model or firmware
- full multi-vendor abstraction
- captures beyond the public 1-million-point limit
- protocol decode or protocol triggering
- direct scope USB support on macOS/Linux
- electrical safety verification of probes or the device under test
- permission to expose SCPI, WebControl, or MCP endpoints to WAN

Hardware smoke remains manual and is not part of CI.
