# Current Handoff

This file records the current state of the `scope-mcp` implementation so future work can resume without relying on private chat history.

## Current Branch

- Working branch: `feature/driver-transport-split`
- Public release strategy: private development first, then publish clean version snapshots under Apache-2.0.

## Implemented

- Windows USB/VISA transport through `visa64.dll`.
- Raw TCP SCPI transport skeleton with manual host/port.
- Transport-independent RIGOL DHO driver helpers.
- Compatibility wrapper at `src/scope_mcp/drivers/rigol_dho804d_visa.py`.
- Capture reports with:
  - `metadata.json`
  - `waveform.csv`
  - `preview.png`
  - optional real `screen.png`
- MCP server wrapper using the official Python MCP SDK as an optional dependency.
- Pure Python MCP tool handlers for:
  - `scope_list`
  - `scope_identify`
  - `scope_status`
  - `scope_configure_channel`
  - `scope_configure_timebase`
  - `scope_configure_trigger`
  - `scope_configure_acquisition`
  - `scope_measure`
  - `scope_configure_lan_static`
  - `scope_autoscale`
  - `scope_control`
  - `scope_acquire_screen`
  - `scope_acquire_memory`
  - `scope_screenshot`
- Task 1 connection targeting local implementation:
  - USB resource parsing for vendor ID, product ID, serial, interface, and RIGOL DHO candidate flag.
  - MCP tools accept optional `serial` for USB targeting and verify requested serial against `*IDN?` after opening.
  - MCP USB auto-selection refuses ambiguous multi-scope candidates unless `resource` or `serial` is provided.
  - Compatibility CLI keeps existing defaults and adds optional `--serial`.
- Task 2 configuration local implementation:
  - Channel, timebase, trigger, and acquisition handlers.
  - Configuration batches clear status, check the SCPI error queue, and return readback status.
- Task 3 screenshot local implementation:
  - Standalone `scope_screenshot` writes `metadata.json` and `screen.png` without waveform CSV.
  - `scope_acquire_screen` still treats screenshot failure as non-fatal for waveform capture.
- Task 4 LAN/TCP implementation:
  - TCP client close performs best-effort shutdown before close.
  - Fake TCP tests cover rapid repeated open/query/close cycles.
  - `scope_configure_lan_static` configures static LAN settings, sends
    `:LAN:APPLy`, and returns LAN readback status.
  - DHO804D direct static Ethernet is verified after USB-assisted LAN apply.
    Raw TCP SCPI responds on port `5555`; port `5025` refused connections on
    the tested instrument. Earlier apparent TCP connects were invalidated by a
    host tunnel route, so source-bound probes are required on Windows.
- Task 5 release-preparation local implementation:
  - `skill/scope-mcp/SKILL.md` matches the implemented MCP tools.
  - README includes USB/VISA smoke test, MCP client config, common tool flow,
    capture report outputs, and LAN validation caveat.
  - Examples include MCP client config, DHO804D USB workflow, and capture report
    response shapes.
  - Apache-2.0 `LICENSE` file is present and `pyproject.toml` license metadata
    is aligned.
- USB/VISA MVP checkpoint preparation:
  - Final USB smoke test passed on DHO804D serial `DHO8N282100201`.
  - Public-tree dry run found no tracked private notes, generated captures,
    vendor binaries, or large files.
  - No-hardware GitHub Actions CI was added.
- `scope_measure` local implementation:
  - Reads instrument-side measurements without changing scope settings.
  - Supports frequency, period, Vpp, min/max, mean, RMS, duty, rise time, and
    fall time aliases.
  - Returns raw values, parsed numeric values, units, SCPI item names, and
    validity flags for sentinel/invalid values.
  - USB/VISA hardware smoke test passed on DHO804D serial `DHO8N282100201`.
    Current bench signal state returned `9.9000E+37` sentinel values, correctly
    reported as `valid: false`, with no SCPI errors.
- `scope_autoscale` local implementation:
  - Requires explicit `confirm_physical_setup=True` before changing settings.
  - Runs DHO800 waveform auto setup with `:AUToset`, waits briefly, checks the
    SCPI error queue, and returns readback status.
  - DHO800 Programming Guide uses `:AUToset` for the AUTO operation.
    `:SYSTem:AUToscale` only enables/disables the AUTO feature.
  - Documents that autoscale is only an initial display state, not final
    measurement settings.
- `scope_acquire_memory` local implementation:
  - Reads bounded DHO800 RAW stopped memory using `:WAVeform:MODE RAW`.
  - Defaults to `points=10000`, `max_points=100000`, and hard-caps
    `max_points` at 1000000 for the MVP.
  - Refuses non-STOP state by default. The caller must pass
    `stop_before_capture=True` to explicitly send `:STOP` first.
  - Writes `metadata.json`, `waveform.csv`, and `preview.png`; the tool
    response returns only summary metadata and file paths.
  - RAW memory capture consumes the binary block terminator before checking
    `:SYSTem:ERRor?`, which is required for the verified DHO804D LAN TCP path.
- `scope_control` local implementation:
  - Supports `run`, `stop`, and `single` acquisition actions.
  - Checks the SCPI error queue after the root command, waits briefly, and
    returns readback status.
  - Uses `wait_s=0.5` by default because immediate DHO804D status readback
    after `:RUN` can briefly return the previous `STOP` state.
  - USB/VISA hardware smoke test passed for `run` and `stop` on DHO804D serial
    `DHO8N282100201`; `single` is covered by fake/no-hardware tests.
- `scope_configure_lan_static` local implementation:
  - Requires explicit `confirm_network_change=True` before changing network
    settings.
  - Writes DHCP off, Auto-IP off, manual mode on, static IP, subnet mask,
    optional gateway/DNS, and `:LAN:APPLy`.
  - Returns `:LAN:*?` readback fields as structured `lan_status`.
  - USB-assisted hardware smoke test passed on DHO804D serial
    `DHO8N282100201` with `192.168.42.3/24`, gateway `192.168.42.2`, and
    DNS `0.0.0.0`.
- LAN TCP SCPI hardware validation:
  - Direct PC-to-scope Ethernet passed after `:LAN:APPLy`.
  - Source-bound ping from `192.168.42.2` to `192.168.42.3` succeeded.
  - Raw TCP SCPI on `192.168.42.3:5555` returned the expected `*IDN?`.
  - MCP handler `scope_identify` and `scope_status` passed with
    `transport="lan"`, `host="192.168.42.3"`, `port=5555`, and serial
    `DHO8N282100201`.
  - LAN parity smoke passed for status, measurement, channel/timebase/trigger/
    acquisition configuration, run/stop/run control, screenshot, screen
    waveform capture, and 5000-point stopped memory capture.
  - LAN binary block screenshot and waveform capture passed, and the instrument
    responded to `*IDN?` afterward.
  - The scope was restored to RUN after the stopped-memory smoke test.
- No-hardware tests with fake transport.

## Verified Hardware

Validated device:

```text
RIGOL TECHNOLOGIES,DHO804D,DHO8N282100201,00.01.05
USB0::0x1AB1::0x044D::DHO8N282100201::INSTR
```

Verified over USB/VISA:

- resource discovery
- `*IDN?`
- status query
- screen waveform read
- MCP handler capture report
- real screen image capture using exact IEEE 488.2 payload reads

## Screenshot Decision

Default direct screenshot method:

```text
:DISPlay:DATA? PNG
```

Fallback order:

```text
:DISPlay:DATA?
:SAVE:IMAGe:FORMat PNG
:SAVE:IMAGe:DATA?
```

Rationale:

- `:DISPlay:DATA? PNG` is a stateless display read and does not change the user's save-image format setting.
- `SAVE:IMAGe` works on the tested DHO804D but may affect later front-panel save behavior, so it is a compatibility fallback.
- Binary block readers must consume exactly the advertised payload length by default. Do not read an extra trailing byte unless explicitly requested.

## Known Issue

Earlier host-side code attempted to read one extra byte after screenshot PNG payloads. On DHO804D firmware `00.01.05`, that extra USB/VISA read could cause the instrument-side `RIGOL_SCOPE` application to crash/restart.

Current code fixes the host-side issue by reading exactly the advertised IEEE 488.2 payload length by default.

## Next Work

Resume from the "Next Five-Task Execution Plan" in `docs/roadmap.md`.

Current local status:

- Task 1 fake/no-hardware tests, implementation, docs, `compileall`, and `unittest`: complete.
- Task 2 fake/no-hardware tests, implementation, docs, `compileall`, and `unittest`: complete.
- Task 3 fake/no-hardware tests, implementation, docs, `compileall`, and `unittest`: complete.
- Task 4 fake/no-hardware tests, implementation, docs, `compileall`, and `unittest`: complete.
- Task 5 skill, examples, release docs, Apache-2.0 license file, import checks, `compileall`, and `unittest`: complete.
- Task 1-3 USB/VISA hardware smoke tests: complete on DHO804D serial `DHO8N282100201`.
- Final USB/VISA MVP smoke test: complete on DHO804D serial `DHO8N282100201`; see `docs/release_dry_run_20260626.md`.
- `scope_measure` fake/no-hardware tests, docs, and USB/VISA hardware smoke test: complete.
- `scope_autoscale` fake/no-hardware tests, docs, and USB/VISA hardware smoke test: complete.
- `scope_acquire_memory` fake/no-hardware tests, docs, and USB/VISA hardware smoke test: complete. The smoke test explicitly used `stop_before_capture=True` after human confirmation and captured 10000 CH1 RAW memory points.
- `scope_control` fake/no-hardware tests, docs, and USB/VISA RUN/STOP hardware smoke test: complete.
- Task 4 LAN hardware smoke test: complete for DHO804D direct static Ethernet after USB-assisted `:LAN:APPLy`; raw TCP SCPI is verified on port `5555`, including MCP parity smoke across configuration, measurement, control, screenshot, screen waveform, and stopped memory capture tools.
- Commits: Task 1-4 committed as `ad70752`; Task 5 committed as `21b0190`; USB MVP checkpoint committed as `9b2ef5d`; `scope_measure` committed as `3df5453`; measurement smoke-test docs committed as `ce89bc4`; `scope_autoscale` committed as `c6f1786`; `scope_acquire_memory` committed as `2c5899e`; `scope_control` commit pending.

Current hardware validation queue:

```text
Task 1/5 - Connection Targeting And Discovery
Task 2/5 - Configuration Tools
Task 3/5 - Screenshot And Capture Tool Polishing
Task 4/5 - LAN TCP SCPI Validation
```

Working loop for each task:

```text
design -> fake/no-hardware tests -> implementation -> unittest/py_compile -> hardware smoke test -> documentation -> commit
```

Task 1/5 should make connection selection safer before adding more tool actions:

- Add explicit serial filtering for USB targets where practical.
- Make `scope_list` return richer USB resource information when available.
- Avoid silently selecting the wrong instrument in multi-scope setups.
- Keep the existing compatibility wrapper behavior intact.

Task 1/5 test expectations:

- Fake VISA/resource-list tests for multiple resources.
- Handler tests for resource and serial targeting behavior.
- `py_compile` and `unittest`.

Task 1/5 hardware validation:

- USB/VISA `scope_list`.
- `scope_identify` with default resource.
- `scope_identify` with explicit resource and/or serial.
- Confirm `*IDN?` returns the expected DHO804D serial.

After Task 1/5, continue with:

1. Configuration tools.
2. Screenshot and capture tool polishing.
3. LAN TCP SCPI validation.
4. Skill, examples, and release preparation.

Before public release, ensure vendor manuals, generated captures, private planning, and commercial notes remain outside the public repository.
