# Release Dry Run - 2026-06-26

This note records the local pre-release dry run for the USB/VISA MVP checkpoint.

## Checkpoint

Planned local tag:

```text
usb-mvp-20260626
```

Meaning:

- USB/VISA DHO804D discovery, identity, status, configuration, screenshot, and screen waveform capture have been validated locally.
- LAN TCP SCPI remains implemented but not hardware-validated.
- Generated capture evidence is local-only and ignored by git.

## Hardware Smoke Test

Validated device:

```text
RIGOL TECHNOLOGIES,DHO804D,YOUR_SCOPE_SERIAL,00.01.05
USB0::0x1AB1::0x044D::YOUR_SCOPE_SERIAL::INSTR
```

Final USB smoke test passed:

- compatibility CLI `list`
- compatibility CLI `idn`
- compatibility CLI `status --channel 1`
- MCP handler `scope_list`
- MCP handler `scope_identify(serial="YOUR_SCOPE_SERIAL")`
- MCP handler `scope_status(channel=1, serial="YOUR_SCOPE_SERIAL")`
- MCP handler `scope_screenshot(..., screenshot_method="display_png")`
- MCP handler `scope_acquire_screen(channel=1, points=1000, ..., screenshot_method="display_png")`
- post-capture `*IDN?`

Generated local-only evidence:

```text
captures/final_usb_smoke_screen_only/
captures/final_usb_smoke_acquire_ch1/
```

These directories are ignored by git.

## No-Hardware Tests

```text
python -m unittest discover -s tests
Ran 41 tests
OK
```

## Public Tree Hygiene

Tracked-file checks found no tracked:

- `.private/` files
- `docs/vendor/` files
- generated capture images, CSV, NPY, BIN, or video files
- vendor PDF/CHM/installers/archives
- files larger than 1 MiB

Expected tracked placeholder:

```text
captures/.gitkeep
```

## CI

Added GitHub Actions CI at:

```text
.github/workflows/ci.yml
```

The workflow installs the package and runs:

```text
python -m unittest discover -s tests
```

The CI is intentionally no-hardware only.
