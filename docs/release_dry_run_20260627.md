# Release Dry Run - 2026-06-27

This note records the local pre-release dry run for the verified DHO804D
USB/VISA and LAN TCP SCPI MVP checkpoint.

## Checkpoint

Planned local tag:

```text
dho804d-usb-lan-mvp-20260627
```

Meaning:

- USB/VISA and LAN TCP SCPI are both hardware-validated on one DHO804D.
- The same MCP tool surface works over both transports where applicable.
- LAN raw SCPI is verified at manual host/port `192.168.42.3:5555` for the
  direct-Ethernet bench setup.
- Generated capture evidence and downloaded vendor files remain local-only.

## Hardware Validation In Scope

Verified device:

```text
RIGOL TECHNOLOGIES,DHO804D,YOUR_SCOPE_SERIAL,00.01.05
USB0::0x1AB1::0x044D::YOUR_SCOPE_SERIAL::INSTR
```

USB/VISA smoke coverage includes:

- discovery and serial/resource targeting
- identity and status
- channel, timebase, trigger, and acquisition configuration with readback
- instrument-side measurements
- confirmed autoscale
- run/stop acquisition control
- direct screenshot and screen waveform capture
- bounded stopped-memory capture

LAN parity smoke coverage includes:

- identity and status
- channel, timebase, trigger, and acquisition configuration with readback
- instrument-side measurements
- run/stop acquisition control
- direct screenshot and screen waveform capture
- bounded stopped-memory capture
- binary-block reads followed by successful text queries

Detailed observations and commands are recorded in
`docs/hardware_smoke_tests.md` and `docs/compatibility_matrix.md`.

## No-Hardware Verification

Commands:

```text
python -m unittest discover -s tests
python -m compileall -q src tests
core package import checks
strict pyproject.toml parse and entry-point check
```

Results:

```text
Ran 66 tests
OK
compileall: OK
core imports: OK
pyproject metadata and entry point: OK
```

The strict TOML check found and removed a UTF-8 BOM from `pyproject.toml`.
The local bundled Python did not include the `hatchling` build backend, so this
dry run did not duplicate CI's editable-install step. GitHub Actions remains
responsible for validating `python -m pip install -e .` in a clean environment.

## Public Tree Hygiene

Tracked-file checks found no tracked:

- `.private/` files
- `docs/vendor/` files
- generated capture images, CSV, NPY, BIN, or video files
- vendor PDF/CHM/installers/archives
- files larger than 1 MiB
- public documentation references to this workstation's absolute local paths

The scan found and corrected an early compatibility-script example in
`docs/rigol_dho804d_scope_notes.md` that used an obsolete script path and a
workstation-specific Python executable.

Ignore-rule probes passed for `.private/`, generated `captures/` content, and
`docs/vendor/`. `git diff --check` also passed.

## CI

GitHub Actions runs the no-hardware suite on Windows with Python 3.11:

```text
python -m unittest discover -s tests
```

Hardware smoke tests remain manual and are not required by CI.
