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

- Confirm LAN raw socket port and behavior on real hardware.
- Add channel/timebase/trigger/acquisition configuration tools.
- Decide when to add a standalone `scope_screenshot` tool.
- Keep improving the skill after MCP tool names and response shapes stabilize.
- Before public release, ensure vendor manuals and private/commercial notes remain outside the public repository.
