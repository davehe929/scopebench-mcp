# Development Plan

This document records the current implementation plan for `scopebench-mcp`: goals, technical approach, milestones, and design decisions that should guide early development.

## Project Goal

`scopebench-mcp` is an open-source MCP server plus AI skill for oscilloscope control and measurement evidence capture.

The first target is the RIGOL DHO800 series, verified with a RIGOL DHO804D. The first public version should let an AI agent:

- discover or connect to a supported oscilloscope
- identify the instrument
- read current status
- configure basic channel, timebase, trigger, and acquisition settings
- acquire a small screen waveform
- save waveform data, metadata, and a visual image
- return concise structured evidence through MCP tools

The project is not a GUI application and not a general lab-instrument automation platform.

## Core Architecture

Keep the layers separate:

```text
AI agent
  -> scopebench-mcp skill
  -> scopebench-mcp MCP server
  -> RIGOL driver
  -> transport
      -> USB VISA / USBTMC
      -> LAN TCP SCPI
  -> oscilloscope
```

The driver should not care whether the transport is USB or LAN. A transport exposes a small interface:

- `open()`
- `close()`
- `write(command)`
- `read(size)`
- `query(command)`
- `read_binary_block()`

The MCP layer should wrap stable driver operations. The skill should teach the AI agent how to use the tools safely and effectively.

Transport and driver operations must be serialized per physical instrument. A single VISA session or TCP connection must not process concurrent SCPI transactions, because interleaved commands and responses can corrupt the stream. Use a per-connection lock around query and binary-block read transactions.

SCPI transport success is not the same as instrument command success. Configuration sequences should check the instrument error queue with `:SYSTem:ERRor?` after command batches where practical. New sessions should clear stale status with `*CLS` only when doing so is safe for the operation and documented by the caller.

IEEE 488.2 binary block reads should return exactly the advertised payload.
Never perform an extra USB/VISA read for a trailing terminator: DHO804D firmware
`00.01.05` can stall or restart when the host reads past the declared payload.
Raw TCP is stream-oriented, so `TCPTransport` may drain optional `LF`/`CRLF`
framing with a bounded socket timeout before the next SCPI transaction. Keep
this distinction inside the transport layer rather than passing terminator
policy down from driver operations.

## Package Shape

Target module layout:

```text
src/scopebench_mcp/
  __main__.py
  cli.py
  mcp_server.py
  capture.py
  models.py
  transports/
    __init__.py
    visa.py
    tcp.py
  drivers/
    __init__.py
    rigol_dho.py
    rigol_dho804d_visa.py
```

Compatibility rule:

- Keep `src/scopebench_mcp/drivers/rigol_dho804d_visa.py` as a working compatibility wrapper.
- Preserve existing commands: `list`, `idn`, `status`, `setup-basic`, and `read-screen`.
- Move reusable logic into transport, driver, and capture modules behind that wrapper.

Discovery rule:

- `scope_list` should return all candidate resources, not just the first detected RIGOL device.
- Connection inputs should support an explicit VISA resource or LAN host/port.
- Add serial filtering in MCP/CLI connection helpers so multi-scope labs do not accidentally control the wrong instrument.

## Capture Evidence

A capture is not only waveform numbers. It is a measurement evidence package.

Recommended layout:

```text
captures/
  20260625_153012_dho804d_ch1/
    metadata.json
    waveform.csv
    screen.png
```

The MCP response should return concise JSON with:

- instrument identity
- transport information
- channel number
- point count
- time span and sample interval
- min, max, Vpp, mean, and optional frequency estimate
- channel/timebase/trigger context
- paths to `metadata.json`, `waveform.csv`, and `screen.png`
- a small preview/downsampled point list only when useful

Large waveform arrays should not be returned directly in MCP responses or chat.

## Screen Image Strategy

The image is useful for both humans and AI agents. It gives a compact visual summary of waveform shape, trigger stability, clipping, noise, ringing, overshoot, and unusual features.

Use a two-path strategy:

1. Direct scope screenshot when supported.
   - Prefer the stateless display query `:DISPlay:DATA? PNG` on DHO800 because it reads the current screen without changing the instrument's global save-image format.
   - Fallback order: `:DISPlay:DATA?`, then `:SAVE:IMAGe:FORMat PNG` followed by `:SAVE:IMAGe:DATA?`.
   - Treat the `SAVE:IMAGe` path as a compatibility fallback because setting `:SAVE:IMAGe:FORMat PNG` may affect the user's later front-panel save behavior.
   - On DHO804D firmware `00.01.05`, both tested paths returned valid 1024 x 600 PNG data over USB/VISA when the host read exactly the advertised binary block payload length.
   - This best preserves the physical screen, graticule, cursors, annotations, and current UI state.

2. Local rendered preview as fallback.
   - Render a PNG from acquired waveform samples when direct screenshot is unavailable, slow, or unsupported.
   - This is fast, portable, and good enough for many AI/human review workflows.
   - Keep rendering dependencies modest. A first implementation can use a small pure-Python or lightweight plotting path; avoid making matplotlib mandatory for the driver layer.

MVP decision: capture reports always include a local rendered `preview.png`. When direct screenshot capture succeeds, they also include `screen.png`. The default direct screenshot method is `:DISPlay:DATA? PNG`; callers may disable it with `include_screenshot=false` or choose a specific method with `screenshot_method`.

### Absolute Position Control

`scope_configure_channel(offset_v=...)` and
`scope_configure_timebase(offset_s=...)` expose absolute vertical and horizontal
positioning through the documented DHO800 SCPI commands. Both inputs are
validated as finite numbers before transport I/O. When supplied, the response
includes the requested value and structured device readback.

Do not hard-code one global host-side offset range: vertical limits depend on
the active volts/div setting, while horizontal limits depend on the main
timebase and RUN/STOP state. The instrument error queue and query readback are
the source of truth. Relative nudge operations remain out of scope.

### Multi-Channel Measurements

Keep independent channel measurements and cross-channel timing explicit.
`scope_measure(channels=[...])` repeats the existing concise measurement query
for an ordered set of unique analog channels while preserving the original
single-channel response when `channels` is omitted. It does not claim a frozen
shared event.

`scope_measure_timing` maps documented DHO800 RR/RF/FR/FF delay and phase items
to two explicit, different analog sources. Both paths validate all channels and
measurement names before transport I/O, return raw plus parsed values, and keep
instrument sentinel values visible. Same-event waveform evidence belongs to a
separate synchronized multi-channel SINGLE workflow.

### Bounded Statistical Measurements

Keep statistics as explicit instrument state rather than a blocking MCP
operation. `scope_measure_statistics` exposes `start`, `read`, `reset`, and
`stop`. Start configures one single-channel item and a bounded 2..100000 count
window, enables display, and resets history without waiting. Read returns one
immediate snapshot containing current, minimum, maximum, average, standard
deviation, and accumulated count. Reset is documented as global to all active
statistics; start performs the same global reset to establish a fresh window.
Stop disables the display.

Validate action, channel, item, and count before transport I/O. Preserve raw
responses and sentinel validity independently for every statistic. Do not add
an implicit sleep, polling loop, background worker, or process-local session
identifier; callers choose when to request another snapshot.

### Pulse-Width Trigger Configuration

Keep pulse-width trigger configuration separate from the edge-trigger
compatibility tool. `scope_configure_pulse_trigger` accepts only the documented
DHO800 conditions: greater than, less than, and between. The first two require
one `width_s`; between requires ordered lower and upper limits. Widths are
validated in the documented `1 ns` to `10 s` range before transport I/O.

Map greater-than to `LWIDth`, less-than to `UWIDth`, and between to `GLESs`
with both limits. Query mode, source, polarity, condition, applicable limits,
and level after configuration. Keep capture composition as the next internal
D3 step so configuration can be hardware-validated independently before it is
allowed to arm a bounded SINGLE acquisition.

`scope_capture_pulse` is the D3b composition layer. It validates pulse and
capture inputs before transport access, then configures and reads back the
trigger through a callback inside the existing `scope_capture_single` session.
Only after that callback succeeds may the common state machine send
`:SINGle`. Reuse the existing timeout, STOP checks, evidence writers,
multi-channel alignment, and optional RUN restoration rather than creating a
second capture implementation.

Keep trigger restoration explicit: `run_after_capture` restores acquisition
only, while pulse trigger remains configured and is returned in both success
and timeout results. Same-event deep-memory evidence remains a separate D3c
choice because it has different point, duration, and disk limits.

D3c keeps that choice explicit through optional `memory_points` and separate
memory point, chunk, duration, and disk limits on `scope_capture_pulse`. When
enabled, use the same transport after SINGLE STOP and reuse the D1 chunk writer
with `stop_before_capture=False`; never rearm between screen and RAW evidence.
Read memory only from the pulse trigger source channel. Put memory files in a
`memory/` child of the event directory and record one shared event ID in both
metadata files.

Do not turn a later memory-chunk failure into a successful combined capture.
Preserve D1 partial progress, then let the common capture failure path restore
RUN when requested. Keeping `memory_points` omitted must preserve the D3b
screen-only command sequence and response shape.

That workflow extends `scope_capture_single` with optional `channels`. The
single-channel call remains compatible. Multi-channel calls require at least
two unique displayed channels, arm once, verify STOP after every sequential
screen-waveform read, and write one event index with per-channel CSV/preview
files. Common point count, X increment, and time span are required before the
evidence package is accepted.

## USB Transport Decision

The existing verified USB path uses Windows `visa64.dll` via `ctypes`. Keep this path working because it has already been tested with the DHO804D.

Short-term decision:

- v0 USB support is Windows VISA first.
- The VISA transport may call `visa64.dll` directly without requiring `pyvisa`.
- The rest of the project must not import VISA-specific code unless USB transport is selected.

Future cross-platform options:

- Linux USBTMC through `/dev/usbtmcN` using file-handle read/write.
- `pyvisa-py` plus libusb for cross-platform USBTMC.
- Native VISA libraries on macOS/Linux where users already have a VISA runtime.

Do not block LAN support or MCP support on cross-platform USB.

## LAN Transport Decision

LAN should be a first-class transport because it avoids most USB/VISA driver friction and works well for open-source users.

Short-term decision:

- Implement `TCPTransport` with Python's standard `socket` library.
- Use manual host/port configuration.
- Send SCPI commands as ASCII text terminated with `\n`.
- Use a configurable default port, initially `5555`, but do not treat that as verified for every DHO800 firmware until tested against the programming guide and real hardware.

MVP connection input:

```json
{
  "transport": "lan",
  "host": "192.168.1.80",
  "port": 5555
}
```

If DHO800 raw-socket SCPI uses a different official port, update the default and keep `port` configurable for users.

## MCP Server Decision

Use the official Model Context Protocol Python SDK for the MCP server layer.

Decision:

- Add the MCP SDK only to the MCP server dependency surface.
- Keep driver, transport, capture, and model logic usable without MCP installed where practical.
- Do not hand-write JSON-RPC unless the SDK becomes a blocker.

Recommended dependency constraint for the stable line:

```toml
[project.optional-dependencies]
mcp = [
  "mcp[cli]>=1.27,<2",
]
```

Initial tools:

- `scope_list`
- `scope_identify`
- `scope_status`
- `scope_acquire_screen`

Near-follow tools:

- `scope_configure_channel`
- `scope_configure_timebase`
- `scope_configure_trigger`
- `scope_configure_acquisition`
- `scope_measure`

Defer tools:

- `scope_acquire_memory`
- `scope_screenshot` as a standalone tool if direct scope screenshots become reliable and useful outside waveform acquisition

## Memory-Depth Capture And Timeout Policy

Deep memory captures can be large and slow. They can block USB/LAN transport for seconds or tens of seconds, especially at high memory depths such as 25 Mpts.

MVP decision:

- Limit `scope_acquire_screen` to small point counts.
- Do not implement unrestricted full-memory reads in the first MCP MVP.
- Return an explicit error or warning if a requested point count is too large.
- Save data to files, never to chat/MCP response arrays.

Chunked memory-capture design for v0.3.0:

- Require the user or agent to intentionally request memory capture.
- Require STOP state before deep capture unless a model-specific safe live-read mode is documented.
- Check trigger/acquisition state before memory capture; if the instrument is RUN or WAIT, stop acquisition first or return a clear error asking the caller to stop.
- Read in chunks where the instrument supports start/stop windowing.
- Add progress reporting for MCP clients that support it.
- Use transport timeouts appropriate to expected payload size.
- Write incrementally to disk so partial progress is not lost.
- Query `:ACQuire:MDEPth?` after entering stopped RAW mode and reject a
  requested `start..stop` range beyond the reported record depth.
- Verify STOP before and after every binary chunk, require the binary payload
  length to match the preamble point count exactly, and check the SCPI error
  queue after each chunk.
- Keep the transport read bounded by `timeout_ms` and bound the complete
  operation separately with `max_duration_s`.
- Reserve a conservative per-point disk budget before opening the instrument,
  stream CSV rows as chunks arrive, and keep only a small min/max envelope for
  the preview image.
- Rewrite progress metadata after every completed chunk. A failed operation
  must leave `complete: false`, the completed point/chunk counts, and the error
  rather than discarding useful partial evidence.
- Keep the existing 1M-point hard cap until the same multi-chunk capture passes
  over USB/VISA and LAN TCP SCPI.

## Safety Policy

The tool may control instrument settings and acquire data. It must not claim to verify physical safety.

The user remains responsible for:

- probe placement
- probe ground
- voltage limits
- isolation
- current and power hazards
- powering hardware on/off

If a measurement involves mains voltage, motor drives, high current, battery packs, or non-isolated supplies, the skill should tell the AI agent to ask for explicit human confirmation before suggesting settings or acquisition steps.

## Testing Strategy

Testing should start before the MCP server grows. The project needs a safety net at three levels.

### No-Hardware Unit Tests

These tests run without a connected oscilloscope and should be suitable for CI:

- waveform preamble parsing
- byte-to-voltage conversion
- summary statistics
- CSV and metadata writing
- binary block header handling
- driver command sequencing against a fake transport
- MCP tool response shaping once MCP tools exist

Use the Python standard library `unittest` at first so contributors can run tests without extra tooling.

### Fake Transport Integration Tests

Add a fake SCPI transport that returns deterministic responses for commands such as:

- `*IDN?`
- `:TRIGger:STATus?`
- `:WAVeform:PREamble?`
- `:WAVeform:DATA?`

This lets the driver and future MCP tools be tested without hardware. The fake transport should record commands so tests can verify that configuration and acquisition sequences are correct.

### Hardware Smoke Tests

Real hardware tests are manual or opt-in because they require a connected scope. They should cover:

- USB/VISA `list`
- `idn`
- `status --channel 1`
- `read-screen --channel 1 --points 1000`
- LAN `*IDN?` and screen acquisition when LAN is configured

Hardware tests should never be required for normal CI.

## Five-Part Execution Plan

### Part 1/5 - Test Foundation And Safe Refactor

- Add the test strategy to documentation.
- Add no-hardware tests and fake transport helpers.
- Keep the old DHO804D VISA CLI behavior intact.
- Split reusable transport and driver code only where covered by tests.
- Verify with `py_compile` and `unittest`.

### Part 2/5 - Capture Reports

- Add structured metadata models.
- Save waveform CSV and metadata JSON.
- Generate a local waveform preview image.
- Add tests for file outputs and response shapes.

### Part 3/5 - LAN Transport

- Implement and test raw TCP SCPI transport with fake socket/server tests.
- Keep optional binary-block terminator reads on a short timeout so devices that omit trailing `\n` do not stall the capture path.
- Verify DHO800 LAN port and behavior on hardware.
- Document confirmed LAN setup.

### Part 4/5 - MCP MVP

- Add official MCP Python SDK dependency as an optional `mcp` extra.
- Expose `scope_list`, `scope_identify`, `scope_status`, and `scope_acquire_screen`.
- Test MCP tool handlers through fake transport without hardware.
- Keep pure Python tool handlers separate from the MCP SDK wrapper so core behavior can be tested without the SDK installed.

### Part 5/5 - Skill, Examples, And Release Prep

- Update the skill after tool names and response shapes stabilize.
- Add quickstart and example capture reports.
- Run hardware smoke tests.
- Prepare public release notes and tags.

Part 5 documentation should include what is implemented now and what still requires hardware validation. Do not mark RIGOL LAN or screenshot commands as verified until they have been tested on real hardware.

## Milestones And Tasks

### M0 - Repository Hygiene

- Keep public docs separate from `.private/` local notes.
- Keep downloaded vendor manuals out of the public repository.
- Record vendor references as official links, versions, and checksums.
- Ensure `captures/` only tracks `.gitkeep`; generated captures stay local.
- Fix or reinitialize the Git repository before public release.

### M1 - Refactor Without Regression

- Create transport modules.
- Move Windows VISA implementation into `transports/visa.py`.
- Create a transport-independent RIGOL DHO driver in `drivers/rigol_dho.py`.
- Define a shared transport interface with `open`, `close`, `write`, `read`, `query`, and `read_binary_block`.
- Add per-connection locking for SCPI transactions.
- Add binary-block header validation, exact-length payload reads, and clear truncation errors.
- Keep `rigol_dho804d_visa.py` as compatibility wrapper.
- Preserve existing helper CLI behavior.
- Add basic instrument error-queue checks after configuration command batches.
- Add basic Python compile checks.

### M2 - Structured Data And Capture Reports

- Add dataclasses or typed dictionaries for identity, status, waveform, and capture report.
- Save waveform CSV.
- Save metadata JSON.
- Generate local waveform preview PNG.
- Return capture paths and summary statistics.

### M3 - LAN TCP SCPI

- Implement `transports/tcp.py`.
- Support manual `host` and `port`.
- Test query and binary-block behavior with a local fake TCP server.
- Use a short timeout for optional binary-block terminators and restore the normal socket timeout afterward.
- Verify `*IDN?`, status, and screen waveform acquisition over LAN.
- Document confirmed DHO800 port and firmware behavior.

### M4 - MCP MVP

- Add official MCP Python SDK dependency as an optional extra so driver/transport users can install the core package without MCP SDK.
- Implement `mcp_server.py`.
- Expose `scope_list`, `scope_identify`, `scope_status`, and `scope_acquire_screen`.
- Add explicit connection targeting by resource, host/port, and serial where applicable.
- Add pure Python handler tests for identify, status, and screen capture.
- Ensure all tool outputs are JSON-friendly.
- Ensure large data is written to files.
- Add example MCP client configuration.
- Keep session pooling or persistent connection reuse as a post-MVP optimization; MVP tools may open and close a connection per call.

### M5 - Skill MVP

- Update `skill/scopebench-mcp/SKILL.md` after tool names and response shapes stabilize.
- Document safe default workflow.
- Document capture strategy and when to use screen versus memory acquisition.
- Include explicit physical safety boundary.

### M6 - Validation And Public Release

- Test USB on the verified DHO804D.
- Test LAN on the verified DHO804D if available.
- Add example capture report.
- Add README quickstart.
- Add MCP client configuration example.
- Add compatibility matrix entries.
- Remove or ignore all local-only/private files before publishing.

## Open Questions To Verify

- Exact DHO800 LAN SCPI raw socket port and any required setting on the instrument.
- Whether the DHO800 programming guide documents a stronger recommendation for `:DISPlay:DATA? PNG` versus `:SAVE:IMAGe:DATA?`. Current implementation uses `:DISPlay:DATA? PNG` as the default because it is read-only with respect to save-image settings.
- Whether Linux USBTMC should be implemented before or after first public release.
- Whether local preview rendering should use a tiny custom renderer or optional plotting dependency.
- Whether MCP stdio, Streamable HTTP, or both should be documented first for target users.
