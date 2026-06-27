# Roadmap

## P0 - Project Seed

- Import the tested DHO804D VISA helper.
- Preserve field notes from the initial DHO804D validation.
- Define MCP + skill architecture.
- Define first tool schema and capture report shape.

## P1 - RIGOL Driver Core

- Extract transport-independent SCPI driver from the existing helper.
- Add a common transport interface: `write`, `query`, `read_binary_block`.
- Keep USB VISA support working on Windows through the existing `visa64.dll` path.
- Add LAN TCP SCPI support with manual host/port configuration; keep the default port configurable until DHO800 behavior is verified.
- Return structured Python objects instead of only printing CLI output.
- Keep `rigol_dho804d_visa.py` as a compatibility wrapper for the existing verified commands.

## P2 - MCP Server MVP

Use the official MCP Python SDK for the server layer. Keep the driver and transport layers usable without MCP-specific imports.

Expose tools such as:

- `scope_list`
- `scope_identify`
- `scope_status`
- `scope_configure_channel`
- `scope_configure_timebase`
- `scope_configure_trigger`
- `scope_autoscale`
- `scope_control`
- `scope_acquire_screen`
- `scope_acquire_memory`
- `scope_save_waveform`

Each tool should return concise JSON plus file paths for large data.

## P3 - Skill MVP

Create a Codex skill that teaches AI agents:

- How to discover/connect to the scope.
- When to use screen waveform, stopped memory, or instrument measurements.
- How to avoid reading huge memory captures into chat.
- How to choose conservative defaults.
- What physical safety assumptions must remain with the user.

## P4 - Evidence Reports

- Save capture metadata as JSON.
- Save waveform as CSV and optionally NPY.
- Save oscilloscope screen images when supported, or render waveform preview PNGs from captured data.
- Include model, serial, firmware, transport, timebase, trigger, channel config, and measurement summary.
- Add examples for PWM, power rail startup, reset pulse, UART-like signal, and audio-level signal.

Deep memory capture should be intentional and chunked. The first MCP MVP should limit point counts and avoid unrestricted 25 Mpts style reads.

## P5 - RIGOL Series Expansion

After DHO800 works reliably:

- Test DHO900.
- Test other RIGOL DS/MSO series if hardware is available.
- Keep compatibility data in `docs/compatibility_matrix.md`.

## Next Five-Task Execution Plan

Status: completed on the verified DHO804D. USB/VISA and LAN TCP SCPI hardware
smoke tests passed, including configuration, measurements, acquisition control,
screenshots, screen waveform capture, and bounded stopped-memory capture.

Each task should follow the same working loop:

```text
design -> fake/no-hardware tests -> implementation -> unittest/py_compile -> hardware smoke test -> documentation -> commit
```

Hardware smoke tests are manual/opt-in and should be run only when a DHO804D is connected and the user confirms it is ready.

### Task 1/5 - Connection Targeting And Discovery

Goal: make connection selection safer before adding more tool actions.

- Add explicit serial filtering for USB targets where practical.
- Make `scope_list` return richer USB resource information when available.
- Avoid silently selecting the wrong instrument in multi-scope setups.
- Keep the existing compatibility wrapper behavior intact.

Tests:

- Fake VISA/resource-list tests for multiple resources.
- Handler tests for resource and serial targeting behavior.
- `py_compile` and `unittest`.

Hardware validation:

- USB/VISA `scope_list`.
- `scope_identify` with default resource.
- `scope_identify` with explicit resource and/or serial.
- Confirm `*IDN?` returns the expected DHO804D serial.

### Task 2/5 - Configuration Tools

Goal: expose safe MCP tools for common oscilloscope setup.

- Add `scope_configure_channel`.
- Add `scope_configure_timebase`.
- Add `scope_configure_trigger`.
- Add `scope_configure_acquisition`.
- Read back settings after configuration where practical.
- Check the instrument error queue after configuration batches.

Tests:

- Fake transport command-sequence tests.
- Error-queue tests for successful and failing configurations.
- Handler response-shape tests.
- `py_compile` and `unittest`.

Hardware validation:

- Configure CH1 scale/coupling/offset and read back.
- Configure timebase and read back.
- Configure edge trigger source/level/slope and read back.
- Configure acquisition type/depth conservatively and read back.

### Task 3/5 - Screenshot And Capture Tool Polishing

Goal: make visual evidence capture predictable and useful.

- Add or defer a standalone `scope_screenshot` tool with a clear decision recorded.
- Keep `scope_acquire_screen` returning both `preview_image` and `screen_image` when available.
- Document screenshot methods: `auto`, `display_png`, `display`, `save_image_png`.
- Ensure screenshot failure does not break waveform capture unless explicitly requested.
- Keep exact-length IEEE 488.2 binary block reads as the default.

Tests:

- Fake transport screenshot success/fallback/failure tests.
- Capture report metadata tests for screenshot method and failure behavior.
- `py_compile` and `unittest`.

Hardware validation:

- `scope_acquire_screen` with default screenshot method.
- `scope_acquire_screen` with `display_png`.
- Confirm `screen.png` is valid PNG and the instrument responds to `*IDN?` after capture.

### Task 4/5 - LAN TCP SCPI Validation

Goal: make LAN a real first-class transport rather than only a planned path.

- Confirm DHO804D raw socket SCPI port and required instrument settings.
- Validate `TCPTransport` query behavior against real hardware.
- Validate binary block reads over LAN.
- Keep LAN host/port explicit; do not add complex discovery yet.

Tests:

- Fake TCP server tests for query and binary block reads.
- Timeout/terminator behavior tests.
- Handler tests using LAN target dictionaries.
- `py_compile` and `unittest`.

Hardware validation:

- LAN `*IDN?`.
- LAN `scope_status`.
- LAN `scope_acquire_screen`.
- LAN screenshot capture if supported over raw socket.

### Task 5/5 - Skill, Examples, And Release Preparation

Goal: make the project understandable and close to a clean public snapshot.

- Update `skill/scope-mcp/SKILL.md` to match implemented tools exactly.
- Add README quickstart for USB and LAN.
- Add MCP client config examples.
- Add example capture report structure without committing generated large captures.
- Add or verify Apache-2.0 license files.
- Review `.private/`, vendor docs, generated captures, and commercial notes so they remain outside the public repository.

Tests:

- Full no-hardware unittest run.
- Basic package import/entrypoint checks.
- Optional MCP server startup check if the MCP extra is installed.

Hardware validation:

- One final USB/VISA smoke test on DHO804D.
- LAN smoke test if LAN has been validated in Task 4.

## Next Milestones

### USB And LAN MVP Checkpoint

- Refresh release documentation and compatibility claims.
- Run the complete no-hardware test suite and package/import checks.
- Repeat the public-tree hygiene dry run.
- Create a local USB+LAN MVP tag after the checkpoint commit.

### LAN WebControl Exploration

Treat the oscilloscope-provided WebControl front panel as a complementary LAN
interface, not as a replacement for SCPI:

- Keep SCPI as the preferred structured control and measurement path.
- Probe WebControl availability and capabilities without changing scope state.
- Add read-only remote-panel capture before input automation.
- Prefer browser automation over depending directly on undocumented WebSocket
  messages.
- Require before/after visual evidence and SCPI readback where practical for
  automated input.
- Keep raw coordinate input explicitly gated because it is model-, firmware-,
  and layout-dependent.

This work uses the instrument's existing remote front panel; it does not add a
new GUI application to `scope-mcp`.

Execution split:

1. W1 discovery and read-only HTTP capability probe.
2. W2 browser-based remote-panel viewing and capture.
3. W3 carefully gated click, touch, and gesture automation with evidence.

Current status: W1, W2, and W3 fake/no-hardware tests, implementation, and
DHO804D LAN smoke validation are complete. W2 captures the browser-rendered
`1024 x 600` panel only after observing a decoded H.264 keyframe. W3 adds one
explicitly confirmed `click`, touchscreen `tap`, or bounded `drag` with
before/after evidence. DHO804D smoke testing opened and closed the Display menu,
changed waveform brightness from 50% to 66%, and restored it to 50%.

### Bounded Single-Trigger Capture

Add one semantic operation for event capture rather than requiring an agent to
compose `scope_control(single)`, status polling, waveform capture, screenshot,
and RUN restoration itself.

- Arm `:SINGle` and verify single sweep mode.
- Poll documented trigger states with bounded timeout.
- Save waveform and optional screen evidence only after the acquisition stops.
- Leave STOP on timeout and do not return stale waveform evidence.
- Restore RUN only when explicitly requested and verify non-STOP readback.
- Preserve USB/LAN parity, including consecutive binary-block boundaries.

Current status: fake/no-hardware tests, implementation, USB/VISA smoke, and LAN
TCP SCPI smoke are complete on DHO804D. Documentation is complete in the task
commit.
