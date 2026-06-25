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
  - `scope_acquire_screen`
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

Start with:

```text
Task 1/5 - Connection Targeting And Discovery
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
