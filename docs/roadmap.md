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

- Update `skill/scopebench-mcp/SKILL.md` to match implemented tools exactly.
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

## Versioned Feature Roadmap

Prioritize features by embedded-debugging frequency, semantic value to an AI
agent, documented DHO800 SCPI support, deterministic readback, and USB/LAN
parity. Do not expose every front-panel feature merely because a SCPI command
exists.

### v0.2.0 - Multi-Channel Timing And Observation

Goal: reliably observe and compare signals from the same physical event.

- Validate the router topology where the PC uses Wi-Fi and the oscilloscope
  uses wired Ethernet on the same trusted LAN.
  - Keep SCPI and WebControl private to the LAN; do not expose ports `5555` or
    `80` to WAN.
  - Verify explicit-host SCPI, WebControl, screenshot, and single-capture paths
    across Wi-Fi, including reboot/address persistence and binary blocks.
  - Prefer a DHCP reservation or a deliberate static address outside the DHCP
    pool. Do not add complex network auto-discovery.
- Keep the completed bounded `scope_capture_single` workflow as the event
  capture foundation.
- Add synchronized multi-channel SINGLE capture: freeze one acquisition, then
  read selected channels from that same stopped event.
- Add multi-channel independent measurements and cross-channel edge delay and
  phase measurements (`RR/RF/FR/FF Delay` and phase variants).
- Add cursor measurement with explicit manual/track mode, source selection,
  cursor positions, and structured `delta_x`, `inverse_delta_x`, and `delta_y`
  readback.
- Re-verify existing absolute positioning controls over USB and LAN:
  `scope_configure_channel(offset_v=...)` for per-channel vertical position and
  `scope_configure_timebase(offset_s=...)` for global horizontal position.
  Do not add relative nudge commands.

Current cursor status: fake/no-hardware tests, implementation, documentation,
and DHO804D USB/VISA manual/track smoke are complete. Track readback includes a
verified 0.5-second settle delay. Manual time cursor parity passed through the
X1 Pro router LAN path; the task is committed as `8d0427c`.

Current position-control status: the existing absolute `offset_v` and
`offset_s` paths now validate finite inputs before transport I/O and return
structured requested/actual readback. Fake/no-hardware tests and documentation
are complete. DHO804D USB/VISA smoke passed for negative, positive, and zero
vertical and horizontal offsets with the original state restored afterward.
Temporary vertical and horizontal offset changes also passed over the X1 Pro
router LAN path and were restored. Dynamic range enforcement remains
instrument-side because it depends on scale and acquisition state.

Current multi-channel measurement status: `scope_measure` accepts an ordered
`channels` list while preserving the original single-channel response, and
`scope_measure_timing` supports all documented RR/RF/FR/FF delay and phase
variants for two different analog channels. Fake/no-hardware tests,
implementation, documentation, and DHO804D USB/VISA smoke are complete. The
same-source smoke produced valid RF/FR half-period results while coincident
RR/FF items returned explicit invalid sentinels. LAN parity passed through the
X1 Pro router path with matching behavior.

Current synchronized capture status: fake/no-hardware tests, implementation,
MCP schema, and documentation are complete. `scope_capture_single` now accepts
an optional ordered `channels` list while preserving the original
single-channel behavior. It arms once, reads each selected displayed channel
while STOP remains verified, and writes an event-level evidence index with
per-channel waveform files. DHO804D USB/VISA smoke passed with aligned CH1/CH2
square-wave evidence, identical threshold-transition indices, STOP confirmed
after each transfer, and verified RUN restoration. X1 Pro router LAN parity
also passed with the same aligned edge indices and verified RUN restoration.

Current router LAN status: complete with a Beirui Pgyer X1 Pro. The PC used
Wi-Fi at `192.168.42.199`, the DHO804D used wired Ethernet at static
`192.168.42.3`, and the router gateway was `192.168.42.1`. Source-bound ping,
ARP/MAC identity, raw SCPI port `5555`, HTTP WebControl, configuration,
measurement, cursor, screenshot, waveform, and synchronized multi-channel
SINGLE paths passed. Static scope settings survived power-off/power-on, and a
read-only WebControl browser session decoded a valid `1024 x 600` panel. Ports
`80` and `5555` remain LAN-only; no WAN mapping was configured.

### v0.3.0 - Advanced Acquisition And Analog Triggering

Goal: collect stronger analog evidence over time and from deep records.

- Extend the existing stopped RAW memory capture into intentional deep-memory
  capture:
  - query actual available record depth
  - read in bounded chunks using waveform start/stop windows
  - write incrementally to disk and never return large arrays through MCP
  - enforce explicit point, timeout, and disk-use limits
  - generate small downsampled previews and complete metadata
  - verify USB/LAN parity before increasing public limits
  - implementation and hardware status: complete on
    `codex/chunked-deep-capture`; a 250k-point stopped capture passed over both
    USB/VISA and router LAN as three contiguous 100k/100k/50k chunks
  - both paths returned a 1M available record, common `3.2 ns` X increment,
    complete 250001-line CSV evidence, valid previews, clean per-chunk STOP and
    SCPI error checks, and restored the original 10k depth plus RUN/TD state
  - keep the existing 1M-point hard cap; the verified 250k parity result is not
    evidence for raising the public limit yet
- Add bounded statistical measurement sessions with explicit start/read/reset
  semantics for current, minimum, maximum, average, standard deviation, and
  count. Avoid long blocking MCP calls by default.
  - implementation and hardware status: complete; fake/no-hardware tests,
    immediate start/read/reset/stop actions, MCP schema, documentation, and
    DHO804D USB/VISA plus router LAN smoke passed
  - CH1 Vpp returned valid current/minimum/maximum/average/deviation/count on
    both transports; reset restarted accumulation, and the original statistics
    OFF/count 1000 state plus active acquisition were restored
  - `COUNt` is the configured statistics window while `CNT` is the accumulated
    result; start/reset clear history instrument-wide and the tool does not
    wait for the configured window inside one call
- Add pulse-width trigger configuration and compose it with bounded SINGLE
  capture. Use deep-memory evidence when screen points are insufficient.
  - D3a status: complete; the strict `scope_configure_pulse_trigger` driver,
    handler, MCP schema, semantic readback, and fake/no-hardware tests are
    implemented
  - supported conditions map directly to documented DHO800 SCPI:
    `greater_than` uses `LWIDth`, `less_than` uses `UWIDth`, and `between`
    uses `GLESs` plus both ordered limits
  - D3a USB/VISA smoke passed all three conditions on DHO804D firmware
    `00.01.05`; router LAN repeated representative `greater_than` parity with
    matching readback, clean identity queries, and full edge-trigger restore
  - D3b status: complete; `scope_capture_pulse` configures and reads back pulse
    trigger, then reuses the bounded SINGLE state machine in the same transport
    session, including timeout and multi-channel evidence paths
  - D3b USB/VISA and router LAN both captured the same 1 kHz square-wave class
    event with `greater_than 250 us`, 1000 points, valid CSV/preview/screen
    evidence, and verified RUN restoration; a USB `greater_than 10 s` case
    timed out, sent STOP, and transferred no waveform
  - D3c status: complete; optional explicit memory limits reuse the D1 chunk
    writer after the same SINGLE reaches STOP, write under `memory/`, and link
    screen plus memory metadata with one event ID
  - D3c fake tests cover complete multi-chunk evidence and later-chunk failure
    with partial progress plus RUN restoration
  - USB/VISA and router LAN passed 10k same-event screen/RAW/screenshot smoke,
    then 250k parity from a 1M record as `100k + 100k + 50k`; all captures
    shared event IDs, retained STOP through memory chunks, restored TD, and
    final cleanup restored 10k depth plus EDGE

Deep memory belongs here rather than in the protocol milestone because it is a
transport and evidence foundation that later bus analysis can reuse.

Task/commit boundaries for this milestone:

1. D1 chunked deep-memory evidence and USB/LAN parity.
2. D2 bounded statistical measurement start/read/reset sessions.
3. D3 pulse-width trigger configuration composed with bounded SINGLE capture.
4. Release dry-run, version update, release notes, and local v0.3.0 tag.

Implementation status: D1, D2, and D3 are complete. Package version, release
notes, final no-hardware verification, and public-tree dry run are complete;
the release commit and local tag close the milestone.

### v0.3.1 - Client Compatibility And End-To-End Dogfooding

Goal: validate the released MCP server and canonical skill through real client
workflows before adding another instrument feature.

- Validate a fresh Windows Codex app workflow using only the stdio MCP server
  and canonical skill, with no internal hardware scripts.
  - status: complete on 2026-06-30 with DHO804D USB/VISA
  - discovery, identity/status, temporary CH1/CH2 configuration,
    multi-channel measurements, synchronized SINGLE evidence, RUN restore, and
    final state verification all completed through formal MCP calls
  - dogfooding exposed timing-name discoverability, requested-versus-returned
    screen point clarity, and the need to account for DC level before
    instrument-side amplitude/timing measurements
  - schema enums and requested-versus-actual response fields are implemented;
    a numbered follow-up isolated the front-panel error to a 2000-point NORMAL
    capture and exposed disabled-channel restore ordering
  - local fixes now bound DHO800 NORMAL `STOP` to 1000 and apply channel
    parameters before display-off; a fresh MCP process passed both fixes twice
    on the DHO804D without a front-panel error
  - a stale-process control reproduced the old 2000-point error, confirming
    that MCP must be restarted after server source changes before dogfooding
  - accepted ordinary measurement names are now enumerated in the callable
    schema; `minimum` remains unsupported while canonical `min` and `vmin` are
    discoverable before a call
- Validate macOS over LAN and WebControl before changing those paths from
  expected to hardware-verified.
- Validate additional stdio MCP clients without repository context.
  - status: complete on 2026-06-30 for Qoder, Antigravity, and CodeBuddy using
    standalone wheel + Skill consumer bundles
  - all three registered the 23 v0.3.0 tools and completed DHO804D workflows;
    CodeBuddy exposed the synchronous Playwright/asyncio scheduling defect
  - observed setup friction justifies client-specific consumer instructions;
    generate refreshed standalone bundles from the v0.3.1 wheel after hardware
    validation rather than modifying the already-tested v0.3.0 artifacts
  - v0.3.1 status: Qoder and CodeBuddy standalone retests passed on 2026-07-03
    with 24 tools, USB-to-LAN identity, AUTO, evidence/restoration, and Edge
    WebControl; Antigravity v0.3.1 retest was unavailable and remains explicitly
    unverified rather than inferred from its successful v0.3.0 run
- Add a read-only `scope_network_status` MCP tool for unattended USB-to-LAN
  bootstrap:
  - open an explicitly targeted USB instrument and verify its identity
  - return LAN connection mode/status, IP address, subnet mask, gateway, DNS,
    and MAC without writing settings or sending `:LAN:APPLy`
  - use the returned address to attempt bounded LAN SCPI identity and verify
    that the LAN serial matches the USB instrument
  - report disconnected, invalid, or unreachable addresses as structured
    evidence rather than asking the operator to read the front panel
  - cover fake/no-hardware behavior and validate the complete formal-MCP
    bootstrap on the DHO804D
  - keep active subnet scanning out of this task; LAN-only deployments should
    use a configured stable host or DHCP reservation until a separately scoped
    discovery design is approved
  - status: complete on 2026-07-02; formal MCP returned connected manual LAN at
    `192.168.42.3`, verified raw SCPI port `5555`, and matched the USB/LAN serial
    without a network write
- Fix WebControl browser scheduling exposed by CodeBuddy:
  - run synchronous Playwright capture/input handlers outside the MCP asyncio
    loop while preserving the tested synchronous backend
  - add server-boundary regression tests for capture and input
  - status: read-only formal-MCP capture complete on 2026-07-02 through the
    installed Edge channel; 50 decoded packets and 10 keyframes produced a
    `1024 x 600` image without the asyncio-loop error
  - WebControl input was not sent; its scheduling boundary remains covered by
    no-hardware MCP tests
- Adopt session-scoped safety authorization and the low-voltage AUTO-first
  starting workflow in the canonical Skill.
  - status: formal MCP workflow complete on 2026-07-02 under one session
    authorization; CH1/CH2 measured 1 kHz and about 2.964 Vpp, evidence saved,
    and the baseline state restored without errors

### v0.4.0 - Digital Bus Decode

Goal: return concise structured protocol evidence instead of relying only on a
screen image.

- Configure RS232/UART, I2C, and SPI decode using documented `:BUS<n>:*`
  commands.
- Read `:BUS<n>:DATA?` event-table binary blocks.
- Save decoded event tables as CSV/JSON evidence and return concise frame
  summaries.
- Include relevant scope screen evidence without making visual parsing the
  source of truth.
- Keep protocol triggering out of this release so decode and evidence formats
  stabilize first.

### v0.4.1 - Complex Event Capture

Goal: wait for and collect specific protocol or timing faults.

- Add CAN decode and evidence.
- Add protocol-specific RS232/UART, I2C, SPI, and CAN trigger configuration.
- Compose protocol triggers with `scope_capture_single`.
- Add setup/hold, delay, and Nth-edge advanced triggers as separate validated
  schemas rather than one generic advanced-trigger tool.
- Add bounded multi-event capture with an evidence index and batch summary.

### v0.5.0 And Later

- Add host-side structured configuration profiles with diff, confirmation, and
  safe restore. Do not expose raw `*SAV`/`*RCL` register slots as the public
  abstraction.
- Prefer host-side FFT and waveform math for reproducibility; consider native
  DHO math/FFT only as optional display evidence.
- Defer Zoom/delayed-sweep control unless a concrete workflow cannot be served
  by deep-memory data and host-side previews. DHO800 uses
  `:TIMebase:DELay:*`, not `:TIMebase:MODE WINDow`.
- Do not add a general raw-SCPI MCP tool or relative movement commands.

## Completed Milestones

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
new GUI application to `scopebench-mcp`.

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
