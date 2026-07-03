# scopebench-mcp v0.3.0

`scopebench-mcp` v0.3.0 adds bounded deep-memory acquisition, statistical
measurement sessions, and pulse-width-triggered evidence capture to the
verified RIGOL DHO804D USB/LAN foundation.

## Highlights

- Read stopped RAW memory in bounded chunks and write waveform evidence
  incrementally instead of returning large arrays through MCP.
- Enforce explicit point, chunk, duration, and disk-use limits while retaining
  partial progress metadata if a later chunk fails.
- Start, read, reset, and stop instrument-side measurement statistics with
  current, minimum, maximum, average, standard deviation, and count results.
- Configure pulse-width triggers with strict `greater_than`, `less_than`, and
  `between` semantics plus source, polarity, limits, and optional level
  readback.
- Configure a pulse trigger and arm one bounded SINGLE acquisition in the same
  transport session.
- Optionally attach chunked RAW memory to the same triggered event. Screen and
  memory evidence share an event ID, and the instrument remains stopped until
  all requested evidence has been transferred.

## Deep-Memory Evidence

`scope_acquire_memory` now supports intentional chunked capture from a stopped
record. It queries the available record depth, checks limits before transfer,
writes CSV rows incrementally, records per-chunk progress, and generates a
small preview plus complete metadata.

The public point cap remains 1 million points. Hardware parity was verified at
250,000 points over both USB/VISA and router LAN as three contiguous chunks of
100,000, 100,000, and 50,000 points.

## Statistical Measurements

`scope_measure_statistics` provides bounded actions rather than one long
blocking call:

- `start` enables accumulation for selected measurement items
- `read` returns the current aggregate results
- `reset` clears accumulated history and starts a new interval
- `stop` disables statistics

The response distinguishes the configured statistics window from the current
accumulated count. Starting or resetting statistics affects the instrument's
shared statistics state, so callers should treat it as a deliberate scope-wide
operation.

## Pulse-Width Triggered Capture

`scope_configure_pulse_trigger` validates and reads back pulse-width trigger
settings. `scope_capture_pulse` composes those settings with the existing
bounded SINGLE state machine without opening a second transport session or
rearming between configuration and capture.

Optional `memory_points` adds same-event RAW memory beneath the screen capture
directory. Metadata records one event ID, one arm, trigger configuration,
screen evidence, memory progress, and optional RUN restoration. A timeout sends
STOP and transfers no waveform data.

## Transport And Evidence Reliability

- USB/VISA and raw LAN TCP use the same transport-independent DHO driver and
  handler behavior.
- Binary block readers consume exactly the declared payload. USB/VISA does not
  perform a speculative post-payload terminator read, which can hang the
  tested DHO804D firmware.
- Chunk boundaries, STOP checks, SCPI errors, sample spacing, and completion
  state are recorded in metadata.
- Large captures remain local files with concise structured MCP summaries.

## Hardware Validation

Validated instrument:

```text
RIGOL TECHNOLOGIES,DHO804D,YOUR_SCOPE_SERIAL,00.01.05
USB0::0x1AB1::0x044D::YOUR_SCOPE_SERIAL::INSTR
```

Verified paths:

- Windows USB VISA / USBTMC
- raw LAN TCP SCPI at manual host/port `192.168.42.3:5555`
- Beirui Pgyer X1 Pro topology with the PC on Wi-Fi and the scope on wired LAN
- chunked stopped memory at 250,000 points over USB and LAN
- statistical measurement start/read/reset/stop over USB and LAN
- pulse-width trigger configuration over USB and LAN
- pulse-triggered SINGLE screen evidence over USB and LAN
- same-event screen, screenshot, and 250,000-point RAW memory evidence over
  USB and LAN

The final hardware cleanup restored EDGE triggering, 10k memory depth, and
active TD acquisition.

## Client And Platform Compatibility

The stdio MCP server and canonical `SKILL.md` can be used from Codex, Cursor,
Claude Code, Qoder, and CodeBuddy, but each client has its own MCP configuration
and skill discovery directory. Plain VS Code requires an MCP-capable AI
extension.

Windows USB and Windows LAN are hardware-verified. macOS/Linux LAN and
WebControl are expected to work from the transport design but have not yet
received hardware smoke tests. Direct scope USB on macOS/Linux is not
implemented because the current USB transport uses Windows `visa64.dll`.
See `docs/client_platform_compatibility.md` for the detailed matrix and setup
boundaries.

## Compatibility Notes

- DHO800 is the initial target, but hardware claims are currently based on one
  DHO804D with firmware `00.01.05`.
- LAN discovery remains manual; supply an explicit host and port.
- The public deep-memory limit remains 1 million points even though the tested
  instrument reported a larger available record.
- Pulse-width capture leaves the configured pulse trigger in place; optional
  RUN restoration changes acquisition state only.
- Same-event RAW memory is captured from the pulse trigger source channel.
- Hardware smoke tests are manual and are not part of CI.

## Safety

The user remains responsible for probe grounding, voltage limits, isolation,
and physical wiring. `scopebench-mcp` controls and observes the instrument; it does
not verify that a physical measurement setup is electrically safe.

## Next

v0.4.0 is planned around structured digital bus decode for UART/RS232, I2C,
and SPI. Protocol triggering remains a later milestone so decode and evidence
formats can stabilize first.
