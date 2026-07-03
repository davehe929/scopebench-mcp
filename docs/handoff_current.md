# Current Handoff

This file records the current state of the `scope-mcp` implementation so future work can resume without relying on private chat history.

## Current Branch

- Working branch: `codex/chunked-deep-capture`
- Public release strategy: private development first, then publish clean version snapshots under Apache-2.0.
- Package version: `0.3.1` (local candidate; formal hardware gate passed).
- Stable release commit: `eeb884f release: prepare v0.3.0`.
- Local annotated release tag: `scope-mcp-v0.3.0`.

## Resume Entry

v0.3.0 is complete. The active milestone is v0.3.1 compatibility validation
and end-to-end dogfooding, not a new instrument feature. The DHO804D formal MCP
gate passed on 2026-07-02; final review, commit, release dry run, and tag remain.

The first Windows Codex app workflow completed on 2026-06-30 using only the
installed stdio MCP server and canonical skill. It exercised DHO804D USB
discovery, identity/status, temporary CH1/CH2 configuration, multi-channel
measurements, synchronized SINGLE evidence, RUN restoration, and final state
verification without an internal hardware script. Do not assume the current
scope power/connection state; ask for fresh operator confirmation before any
follow-up hardware test.

The first Windows workflow follow-ups are implemented: accepted timing names
are enumerated in the callable MCP schema, screen responses distinguish
requested from actual points, and the skill accounts for DC level before
amplitude/timing measurements. A numbered follow-up correlated the front-panel
"remote command execution error" with a 2000-point NORMAL capture. The DHO800
manual limits NORMAL `:WAVeform:STOP` to 1000, and the saved preamble confirmed
that only 1000 points were available. The same retest showed that disabling CH2
before restoring its hidden parameters left scale and offset unchanged.

The fixes bound the NORMAL SCPI window to 1000 while preserving
`requested_points`, and order display-off after channel parameter writes. A
fresh MCP process repeated both fixes twice on the DHO804D: 2000-point requests
returned 1000 valid points without a front-panel error, and one-call parameter
restore plus `enabled=false` preserved the requested hidden settings. The
instrument was restored and is powered off.

The first attempted retest used a long-lived MCP process started before the
source edit and reproduced the old 2000-point front-panel error. Stdio MCP
servers do not hot-reload imported Python; restart the client MCP connection or
open a fresh conversation before treating post-edit hardware results as valid.

After the Windows Codex path, standalone v0.3.0 wheel + Skill bundles were
consumer-tested without repository context in Qoder, Antigravity, and
CodeBuddy. All three registered the 23 release tools and completed DHO804D
workflows. CodeBuddy exposed a synchronous Playwright/asyncio scheduling
failure. Direct scope USB on macOS/Linux is not implemented, and macOS LAN plus
WebControl remains unverified. The current boundary and client-specific skill
locations are in `docs/client_platform_compatibility.md`.

The v0.3.1 local implementation registers 24 tools. Read-only
`scope_network_status` returns normalized LAN state, DHCP/manual mode, IP,
subnet, gateway, DNS, and MAC, then optionally checks that the returned raw-SCPI
address has the same serial as the source instrument. Structured results
preserve the USB evidence when LAN is disconnected, invalid, unreachable, or a
serial mismatch. Active subnet scanning remains outside this task.

The WebControl MCP wrappers now run synchronous Playwright capture/input
handlers on a worker thread, avoiding the Sync API/asyncio-loop failure reported
by CodeBuddy. The canonical Skill uses one session-scoped safety authorization
and recommends AUTO as the initial display setup for approved ordinary
low-voltage bench signals. The candidate passes 160 no-hardware tests and the
formal DHO804D gate: USB-to-LAN bootstrap matched identity at `192.168.42.3`,
AUTO produced valid 1 kHz evidence and restored the baseline, and read-only
WebControl capture succeeded through installed Edge without the event-loop
error. No WebControl input was sent.

The final rebuilt wheel is
`.private/builds/v0.3.1-final-20260702/scope_mcp-0.3.1-py3-none-any.whl`
with SHA256
`E3DB45EADDA126DE9193CFEDD2CF097FFC80E97EF687CB39BCA7DB2653B88C3E`.
Its runtime Python digest matches the hardware-tested candidate exactly. See
`docs/release_dry_run_20260702_v0.3.1.md` for the release gate.

Fresh standalone v0.3.1 consumer retests passed in Qoder and CodeBuddy on
2026-07-03. Both registered 24 tools and completed USB-to-LAN discovery, AUTO,
measurement/evidence, restoration, and read-only Edge WebControl through formal
MCP without repository context. Qoder explicitly recorded no front-panel
error; CodeBuddy marked the overall test PASS but left that one report field
pending. The operator confirmed both tests were OK. Antigravity v0.3.1 was not
available for retest; do not upgrade its verified claim beyond the earlier
v0.3.0 pass. The remaining release action is the documentation closure commit
and annotated `scope-mcp-v0.3.1` tag.

Do not touch real hardware until the user explicitly confirms that the scope
is powered and connected. Preserve the existing task loop and show change/test
summaries before every commit.

## Implemented

- Windows USB/VISA transport through `visa64.dll`.
- Verified raw TCP SCPI transport with manual host/port.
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
  - `scope_webcontrol_status`
  - `scope_webcontrol_capture`
  - `scope_webcontrol_input`
  - `scope_identify`
  - `scope_status`
  - `scope_network_status`
  - `scope_configure_channel`
  - `scope_configure_timebase`
  - `scope_configure_trigger`
  - `scope_configure_pulse_trigger`
  - `scope_configure_acquisition`
  - `scope_measure`
  - `scope_measure_timing`
  - `scope_cursor_measure`
  - `scope_configure_lan_static`
  - `scope_autoscale`
  - `scope_control`
  - `scope_capture_single`
  - `scope_capture_pulse`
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
  - Absolute `offset_v` and `offset_s` inputs reject non-finite values before
    opening a transport and return structured requested/actual position data.
  - Position fake/no-hardware tests, docs, and DHO804D USB/VISA smoke are
    complete. Negative, positive, and zero offsets matched readback; original
    channel/timebase state was restored. X1 Pro router LAN parity later passed
    with temporary values and full restoration.
  - D3a pulse-width trigger local implementation is complete:
    - strict greater-than, less-than, and between schemas
    - documented `LWIDth`/`UWIDth` command mapping
    - checked writes and semantic device readback
    - fake/no-hardware driver and handler coverage
    - USB/VISA smoke passed greater-than, less-than, and between readback on
      DHO804D firmware `00.01.05`
    - router LAN repeated representative greater-than parity; identity stayed
      responsive and the original edge trigger plus active acquisition were
      restored
  - D3b pulse-trigger SINGLE composition is complete:
    - pulse configuration/readback and `:SINGle` share one transport session
    - success metadata and timeout responses include trigger configuration
    - synchronized channel evidence must include the trigger source
    - fake/no-hardware tests pass
    - USB/VISA and router LAN each captured a 1000-point `greater_than 250 us`
      square-wave event with valid CSV/preview/screen evidence and RUN restore
    - USB `greater_than 10 s` timeout sent STOP and transferred no binary data
    - original edge trigger and active acquisition were restored
  - D3c local same-event memory composition is complete:
    - optional `memory_points` plus independent point/chunk/duration/disk limits
    - same SINGLE and STOP session reused for source-channel RAW chunks
    - screen and memory metadata share an event ID; memory files use `memory/`
    - partial chunk failure keeps D1 progress and still exercises RUN restore
    - USB/VISA and router LAN passed 10k screen/RAW/screenshot evidence with
      shared event IDs and one memory chunk
    - both repeated 250k RAW evidence from 1M depth as three contiguous chunks
      with 250001 CSV lines and valid previews
    - all requested evidence completed before RUN restore; final cleanup
      restored EDGE, 10k depth, and active TD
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
- Multi-channel measurement local implementation:
  - `scope_measure(channels=[...])` returns ordered independent measurement
    results and preserves the original single-channel response when omitted.
  - `scope_measure_timing` supports documented RR/RF/FR/FF delay and phase
    variants between two different analog channels.
  - Inputs validate before transport I/O. Fake/no-hardware tests, docs, and
    DHO804D USB/VISA smoke are complete. RF/FR returned valid half-period and
    180-degree values on same-source traces; coincident RR/FF returned explicit
    invalid sentinels. X1 Pro router LAN parity later passed with matching
    results.
  - DHO800 duty-cycle values are ratios (`0.5` means 50%), not values already
    scaled in percent.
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
- `scope_capture_single` local implementation:
  - Arms `:SINGle`, verifies `SING` sweep mode, and polls documented trigger
    states with bounded timeout and a structured transition timeline.
  - Saves bounded screen waveform and optional PNG evidence only after STOP.
  - Timeout sends `:STOP`, saves no waveform, and leaves the instrument stopped.
  - Successful capture leaves STOP by default; `run_after_capture=True`
    explicitly restores RUN and verifies non-STOP readback.
  - USB/VISA and LAN TCP SCPI hardware smoke passed on DHO804D serial
    `DHO8N282100201`, both observing `WAIT -> STOP`, saving 1000 CH1 points plus
    a valid screen PNG, and restoring RUN with `TD` readback.
  - LAN smoke exposed and fixed a consecutive binary-block boundary issue:
    screen waveform and screenshot reads now consume optional terminators, and
    TCP binary-block parsing tolerates leading CR/LF.
- `scope_cursor_measure` local implementation on `codex/cursor-measurements`:
  - Versioned v0.2.0 through v0.5.0+ priorities and Router LAN Smoke are now
    recorded in `docs/roadmap.md`.
  - Fake driver/handler tests cover manual time, manual amplitude, track
    dual-source readback, and validation-before-I/O.
  - Driver, pure-Python handler, MCP registration, README, tool design, and
    skill guidance are implemented locally.
  - Track calculations update asynchronously; bounded `settle_s` defaults to
    0.5 seconds before value/delta readback.
  - Two Python environments pass all 106 no-hardware tests; compile, dependency,
    MCP registration, and diff checks pass with 19 registered tools.
  - USB/VISA hardware smoke passed manual time, manual amplitude, and CH1/CH2
    track modes. Cleanup restored cursor OFF and CH2 disabled.
  - A screenshot attempted during smoke exposed a USB extra-read regression.
    The transport fix is locally tested and hardware revalidated; see
    `docs/compatibility_matrix.md`. Manual time cursor parity later passed over
    the X1 Pro router LAN path.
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
- LAN WebControl W1 implementation:
  - `scope_webcontrol_status` performs only a bounded `HTTP GET /`.
  - Reports HTTP reachability separately from RIGOL/WebControl detection.
  - Discovers a `control.html` link when present.
  - Does not open WebSocket control channels or send remote-panel input.
  - Fake HTTP and handler tests are complete.
  - DHO804D read-only hardware smoke passed on `192.168.42.3:80`: `200 OK`,
    title `RIGOL Web Control`, and a discovered `control.html` link.
- LAN WebControl W2 implementation:
  - `scope_webcontrol_capture` uses optional Playwright in a headless browser.
  - Waits for `canvas#pic`, observes decoded H.264 NAL units, and requires an
    IDR type before saving.
  - Saves `remote_panel.png` and `metadata.json` with dimensions and video
    readiness evidence.
  - DHO804D hardware smoke passed at `1024 x 600`, including two consecutive
    independent browser sessions.
  - Sends no pointer/touch input and does not change scope settings.
- LAN WebControl W3 implementation:
  - `scope_webcontrol_input` sends exactly one `click`, touchscreen `tap`, or
    bounded `drag` after `confirm_input=True` and a non-empty
    `expected_effect`.
  - Coordinates are panel pixels and are rejected outside the detected canvas.
  - Arbitrary JavaScript, keyboard input, navigation, and action sequences are
    not exposed.
  - Saves `before_panel.png`, `after_panel.png`, and `metadata.json`, including
    action intent, coordinates, hashes, and video readiness counters.
  - DHO804D hardware smoke passed for click, tap, and drag. The test changed
    waveform brightness from 50% to 66%, restored it to 50%, and closed the
    Display menu.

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
- Binary block readers must return exactly the advertised payload. USB/VISA
  must never read an extra terminator byte; raw TCP drains optional socket
  framing inside `TCPTransport`.

## Known Issue

Earlier host-side code attempted to read one extra byte after screenshot PNG
payloads. On DHO804D firmware `00.01.05`, that extra USB/VISA read could cause
the instrument-side `RIGOL_SCOPE` application to hang or restart. The issue
recurred on 2026-06-28 when a LAN terminator fix incorrectly made driver calls
request terminator consumption over every transport.

Current local code restores the transport boundary: driver operations request
exact payloads, VisaTransport never reads an extra terminator byte, and
TCPTransport drains optional socket `LF`/`CRLF` framing internally. Local
regression tests cover both sides. Subsequent USB/VISA and LAN screenshot,
screen-waveform, and same-event memory smoke tests completed without another
extra-byte read or instrument hang. This exact-length rule remains mandatory.

## Next Work

The original five-task execution plan and the follow-on measurement, autoscale,
memory-capture, acquisition-control, LAN-parity, WebControl, and v0.3.0 advanced
acquisition work are complete on the verified DHO804D.

The next work is v0.3.1 compatibility validation and end-to-end use:

1. Validate macOS LAN and WebControl before changing those paths from
   "expected" to "hardware-verified" in public documentation.
2. Validate one second stdio MCP client, then decide whether client-specific
   config examples or installers belong in v0.3.1.
3. Put possibilities in the local Idea Bank, known costs in Technical Debt,
   and reusable changed practice in Lessons Learned. Promote only confirmed
   public behavior into the roadmap or compatibility documentation.

Current local status:

- Task 1 fake/no-hardware tests, implementation, docs, `compileall`, and `unittest`: complete.
- Task 2 fake/no-hardware tests, implementation, docs, `compileall`, and `unittest`: complete.
- Task 3 fake/no-hardware tests, implementation, docs, `compileall`, and `unittest`: complete.
- Task 4 fake/no-hardware tests, implementation, docs, `compileall`, and `unittest`: complete.
- Task 5 skill, examples, release docs, Apache-2.0 license file, import checks, `compileall`, and `unittest`: complete.
- Task 1-3 USB/VISA hardware smoke tests: complete on DHO804D serial `DHO8N282100201`.
- Final USB/VISA MVP smoke test: complete on DHO804D serial `DHO8N282100201`; see `docs/release_dry_run_20260626.md`.
- `scope_measure` fake/no-hardware tests, docs, and USB/VISA hardware smoke test: complete.
- v0.3.0 D2 `scope_measure_statistics`: fake/no-hardware tests, immediate
  start/read/reset/stop implementation, MCP schema, documentation, and
  USB/VISA plus router LAN hardware parity are complete. CH1 Vpp returned all
  six valid statistic fields on both transports, global reset restarted
  accumulation, and the baseline statistics OFF/count 1000 plus active
  acquisition state were restored.
- `scope_autoscale` fake/no-hardware tests, docs, and USB/VISA hardware smoke test: complete.
- `scope_acquire_memory` fake/no-hardware tests, docs, and USB/VISA hardware smoke test: complete. The smoke test explicitly used `stop_before_capture=True` after human confirmation and captured 10000 CH1 RAW memory points.
- v0.3.0 D1 chunked `scope_acquire_memory`: fake/no-hardware implementation,
  incremental CSV/progress metadata, bounded time/disk behavior, MCP schema,
  and USB/LAN hardware parity are complete. DHO804D firmware `00.01.05`
  returned 250000 points as three contiguous 100k/100k/50k chunks over each
  transport with common `3.2 ns` X increment, valid previews, clean STOP/error
  checks, and restoration to the original 10k plus `TD` state. The 1M public
  hard cap remains unchanged.
- v0.3.0 D3 `scope_capture_pulse`: strict pulse configuration, same-session
  bounded SINGLE capture, optional same-event chunked RAW memory, partial
  progress handling, and USB/LAN hardware parity are complete. The release
  candidate passed 147 tests in both project and bundled Python environments;
  package/schema/public-tree checks are recorded in
  `docs/release_dry_run_20260629_v0.3.0.md`.
- `scope_control` fake/no-hardware tests, docs, and USB/VISA RUN/STOP hardware smoke test: complete.
- `scope_capture_single` fake/no-hardware tests, implementation, documentation, and USB/LAN hardware smoke tests: complete.
- Synchronized multi-channel `scope_capture_single(channels=[...])` fake tests,
  implementation, MCP schema, and documentation: complete. It preserves the
  old single-channel shape, requires displayed channels, arms once, verifies
  STOP after each channel read, and writes one event index with per-channel
  evidence. DHO804D USB/VISA smoke passed with 1000 aligned CH1/CH2 points,
  identical edge indices, STOP after both reads, a valid shared screenshot, and
  restored `TD`. X1 Pro router LAN parity also passed with `WAIT -> STOP`,
  identical CH1/CH2 edge indices, clean consecutive binary blocks, and restored
  `TD`.
- `scope_cursor_measure` fake/no-hardware tests, implementation, documentation,
  and USB/VISA manual/track hardware smoke: complete. Manual time cursor LAN
  parity passed through the X1 Pro router path and was restored to OFF.
- Task 4 LAN hardware smoke test: complete for DHO804D direct static Ethernet after USB-assisted `:LAN:APPLy`; raw TCP SCPI is verified on port `5555`, including MCP parity smoke across configuration, measurement, control, screenshot, screen waveform, and stopped memory capture tools.
- Router LAN Smoke: complete with the PC on X1 Pro Wi-Fi
  (`192.168.42.199/24`) and DHO804D wired to the router
  (`192.168.42.3/24`). ARP matched `00:19:AF:9E:BE:98`; ports 80 and 5555,
  SCPI identity/status, measurements, timing, position, cursor, RUN/STOP,
  screenshots, screen waveform, synchronized multi-channel SINGLE, and
  read-only WebControl capture passed. Static LAN settings survived
  power-off/power-on. No WAN exposure was configured.

Recent release checkpoints:

- `1596f7e release: prepare v0.2.0` (`scope-mcp-v0.2.0`)
- `9f6ac79 feat: add chunked deep-memory capture`
- `7965104 feat: add bounded measurement statistics`
- `79fa1e4 feat: add pulse-width triggered evidence capture`
- `eeb884f release: prepare v0.3.0` (`scope-mcp-v0.3.0`)

Current WebControl checkpoint:

```text
W1 discovery: complete and committed
W2 read-only browser capture: complete and committed
W3 gated click/tap/drag: implementation and hardware smoke complete
W3 documentation and final commit: complete
```

Working loop for each task:

```text
design -> fake/no-hardware tests -> implementation -> unittest/py_compile -> hardware smoke test -> documentation -> commit
```

LAN WebControl W1 discovery, W2 browser-based read-only capture, and W3 gated
input automation are complete. SCPI remains the preferred machine-control
interface; WebControl input is for UI-only paths and remote front-panel work.

Before public release, ensure vendor manuals, generated captures, private planning, and commercial notes remain outside the public repository.
