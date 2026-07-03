# MCP Tool Design Draft

## Connection Model

A connection target can be USB or LAN.

```json
{
  "transport": "usb",
  "resource": "USB0::0x1AB1::0x044D::YOUR_SCOPE_SERIAL::INSTR",
  "serial": "YOUR_SCOPE_SERIAL"
}
```

```json
{
  "transport": "lan",
  "host": "192.168.1.80",
  "port": 5555
}
```

Manual LAN host configuration is enough for v0. Auto-discovery can wait.

For USB targets, `resource` is the transport address and `serial` is an identity
constraint. If a USB VISA resource string contains a serial number, tools may
use it as a fast pre-open filter. After opening a target with a requested
`serial`, tools must query `*IDN?` and treat the IDN serial as authoritative. If
the opened instrument does not match the requested serial, the tool should fail
without continuing the operation.

When neither `resource` nor `serial` is provided, USB tools may auto-select a
single clear RIGOL DHO candidate. If multiple matching USB scope resources are
present, tools should return a clear error asking the caller to specify
`resource` or `serial`.

## Tool Candidates

Implementation note: keep pure Python tool handlers separate from the MCP SDK wrapper. This allows tests to exercise tool behavior with a fake transport and no hardware.

### `scope_list`

List discoverable scopes. For LAN v0, this may only validate configured hosts. For USB, use VISA resource discovery.

Return all candidate resources rather than picking the first RIGOL instrument. Include raw resource strings, vendor ID, product ID, parsed serial numbers, and candidate flags when available so users can target a specific scope.

For LAN v0, return configured host/port targets with `verified: false` unless the tool actually opens a connection. This prevents callers from mistaking a configured LAN target for a tested connection.

### `scope_webcontrol_status`

Probe the oscilloscope-provided WebControl HTTP root without sending remote
front-panel input.

Inputs:

- host: required LAN hostname or IP address
- web_port: HTTP port, default 80
- timeout_ms: bounded request timeout, default 3000

The probe performs only `HTTP GET /`, reads at most 64 KiB, and closes the
connection. Return HTTP reachability, status, content type, page title,
RIGOL/WebControl evidence, and a discovered `control.html` URL when present.
Keep these claims separate:

- `reachable`: an HTTP response was received
- `vendor_detected`: the bounded page content contained a RIGOL marker
- `webcontrol_detected`: the page contained a WebControl marker or control-page reference

Connection failures should return structured `reachable: false` results so an
agent can distinguish an unavailable HTTP service from invalid tool input.
This tool must not open WebSocket control channels or send click/touch events.

### `scope_webcontrol_capture`

Open the discovered WebControl `control.html` page in a headless Playwright
browser and save the remote-panel canvas as evidence.

Inputs:

- host: required LAN hostname or IP address
- web_port: HTTP port, default 80
- timeout_ms: page/video readiness timeout
- settle_ms: short delay after a decoded keyframe, default 1500
- browser_channel: `chromium`, `chrome`, or `msedge`
- captures_dir and optional capture_name

The tool must:

- reuse W1 discovery and reject cross-origin control-page links
- import Playwright only when this optional tool is called
- wait for `canvas#pic`
- observe the page's H.264 decoder and require an IDR NAL type (`nal & 0x1f == 5`)
- save `remote_panel.png` and `metadata.json`
- report canvas dimensions, decoded packet count, and observed keyframe count
- close browser context and browser on success or failure
- never send pointer, touch, keyboard, or gesture input

The current DHO804D page opens its own video/control WebSocket connections as
part of WebControl initialization. W2 does not send messages on the control
socket. It only observes the video decoder and captures the rendered canvas.

The capture reflects the current scope state. If a stable waveform is required,
configure or autoset the scope as a separate, explicitly authorized operation
before calling this read-only tool.

### `scope_webcontrol_input`

Send exactly one gated pointer action to the discovered WebControl panel and
save before/after visual evidence.

Inputs:

- host and optional web_port
- action: `click`, `tap`, or `drag`
- x and y: start coordinates in panel pixels
- end_x and end_y: required only for `drag`
- duration_ms: bounded drag duration from 100 to 3000 ms
- expected_effect: required description of the intended UI result
- confirm_input: must be true
- timeout_ms, settle_ms, browser_channel, captures_dir, and capture_name

Safety and evidence contract:

- validate confirmation, intent, action, and basic coordinates before probing
  the instrument
- reuse W1 same-origin discovery and the W2 H.264 readiness check
- resolve coordinates against the detected canvas and reject points outside it
- expose no arbitrary JavaScript, keyboard input, navigation, or action list
- send one browser mouse click, touchscreen tap, or bounded mouse drag
- observe a new video keyframe after input
- save `before_panel.png`, `after_panel.png`, and `metadata.json`
- record action coordinates, expected effect, video counters, and image hashes
- close the browser context and browser on success or failure

Before/after images prove that evidence was captured around the action; a frame
difference does not prove that the expected semantic effect occurred. Prefer
SCPI instead of raw coordinates for ordinary control, and use SCPI readback
after WebControl input whenever the affected state has a query interface.

### `scope_identify`

Return `*IDN?` parsed into vendor, model, serial, firmware, and raw string.

### `scope_status`

Return channel, timebase, trigger, acquisition, and waveform read settings.

### `scope_configure_channel`

Inputs:

- channel: compatibility input for the original single-channel response
- channels: optional ordered list of two to four unique displayed analog
  channels; when supplied, enables synchronized multi-channel evidence
- enabled
- coupling
- scale_v_per_div
- offset_v
- probe_ratio

Configuration tools should clear the instrument status before writing, check
`:SYSTem:ERRor?` after the command batch, and return readback status. A reported
SCPI error should fail the tool instead of being hidden.

When `offset_v` is supplied, the response also includes a structured
`position` object with axis `vertical`, the requested value in volts, and the
parsed plus raw `:CHANnel<n>:OFFSet?` readback. The allowed offset range depends
on the active vertical scale, so the device readback is authoritative.

### `scope_configure_timebase`

Inputs:

- scale_s_per_div
- offset_s

When `offset_s` is supplied, the response includes the same structured
`position` shape with axis `horizontal`, seconds as the unit, and
`:TIMebase:MAIN:OFFSet?` readback. The valid range depends on the main timebase
and acquisition state. Both offset inputs must be finite numbers. These tools
set absolute positions; relative nudge commands are intentionally not exposed.

### `scope_configure_trigger`

Inputs:

- source channel
- edge slope
- level_v
- mode if supported

This tool remains the compatibility surface for edge trigger configuration.
Advanced trigger types use separate strict schemas rather than overloading one
generic trigger tool.

### `scope_configure_pulse_trigger`

Configure DHO800 pulse-width triggering and return authoritative device
readback.

Inputs:

- `condition`: required `greater_than`, `less_than`, or `between`
- `source_channel`: analog channel 1 through 4
- `polarity`: `positive` or `negative`
- `width_s`: required only for `greater_than` and `less_than`
- `lower_width_s` and `upper_width_s`: both required only for `between`
- `level_v`: optional pulse trigger level

All widths must be finite and between `1 ns` and `10 s`. For `between`, the
lower width must be strictly less than the upper width. Reject unsupported or
ambiguous combinations before opening the transport.

The DHO800 mapping is intentionally explicit:

- `greater_than` -> `:TRIGger:PULSe:WHEN GREater` plus `LWIDth`
- `less_than` -> `:TRIGger:PULSe:WHEN LESS` plus `UWIDth`
- `between` -> `:TRIGger:PULSe:WHEN GLESs` plus both limits

After the checked configuration batch, query mode, source, polarity,
condition, applicable width limits, and level. Return semantic values together
with raw readbacks. D3a configures the trigger only; D3b composes this state
with bounded SINGLE evidence capture.

### `scope_configure_acquisition`

Inputs:

- acquisition_type: `NORMAL`, `AVERAGE`, `PEAK`, or `HIGH_RESOLUTION`
- memory_depth: `AUTO`, `1K`, `10K`, `100K`, `1M`, `10M`, `25M`, or model-supported values
- averages, if `AVERAGE` is selected and supported

Acquisition settings affect waveform semantics and capture duration. Tools should avoid silently setting large memory depths before a memory capture.

### `scope_acquire_screen`

Read the current screen waveform with a limited point count.

The `points` input is a request, not a guarantee in NORMAL screen mode. The
DHO800 driver must bound `:WAVeform:STOP` to the documented NORMAL range of
1 through 1000, while preserving the original request in `requested_points`.
Return actual `points` from the waveform preamble and payload. Never synthesize
or pad points when the device returns fewer samples.

Return:

- metadata
- summary statistics
- file path for waveform data
- file path for a rendered waveform preview image
- file path for a real scope screen image when direct screenshot capture succeeds
- optional downsampled points for quick display

The image is useful for both humans and AI agents. It gives a compact visual summary of waveform shape, trigger stability, clipping, noise, and unusual features without requiring the caller to inspect every sample.

For DHO800, default to direct screen capture through `:DISPlay:DATA? PNG` because it is a stateless read of the current display and preserves the full scope UI, including graticule, channel markers, trigger level, measurements, and menus. Fall back to `:DISPlay:DATA?`, then `:SAVE:IMAGe:FORMat PNG` plus `:SAVE:IMAGe:DATA?` when needed. The `SAVE:IMAGe` path is not the default because changing the save-image format can affect later front-panel save behavior.

Transport implementations must return exactly the advertised IEEE 488.2 binary
block payload length for screenshot data. USB/VISA must not perform an extra
terminator read: DHO804D firmware `00.01.05` can hang or restart when the host
issues a `viRead(1)` after the declared payload. Raw TCP may consume optional
`LF`/`CRLF` framing inside `TCPTransport` so the next SCPI transaction remains
aligned; that socket behavior must not leak into the transport-independent
driver.

### `scope_acquire_memory`

Read bounded stopped memory waveform data. This saves to file and returns
summary only. Do not emit large sample arrays in the tool response.

Inputs:

- channel
- start: 1-based waveform start point, default 1
- points: requested point count, default 10000
- max_points: caller-visible soft cap, default 100000, hard capped at 1000000
- chunk_points: maximum points in each binary transfer, default 100000
- max_duration_s: wall-clock limit for the complete multi-chunk operation,
  default 60 seconds
- max_capture_bytes: conservative disk-use budget for CSV, preview, and
  metadata, default 128 MiB
- stop_before_capture: default false. If false, the tool fails unless the
  instrument is already in STOP state. If true, it explicitly sends `:STOP`
  before RAW memory capture.
- standard target fields: `transport`, `resource`, `serial`, `host`, `port`, `timeout_ms`

For DHO800, memory capture uses `:WAVeform:MODE RAW`, `:WAVeform:FORMat BYTE`,
`:WAVeform:STARt`, `:WAVeform:STOP`, `:WAVeform:PREamble?`, and
`:WAVeform:DATA?`. The DHO800 programming guide requires RAW memory reads to
be performed while the oscilloscope is stopped.

When a tool checks `:SYSTem:ERRor?` immediately after a RAW binary block read,
the transport must already be aligned for the next transaction. The verified
DHO804D LAN TCP path can leave a newline after `:WAVeform:DATA?`, so
`TCPTransport` consumes optional socket framing after every definite block.
`VisaTransport` deliberately does not read past the payload.

The handler queries `:ACQuire:MDEPth?`, rejects ranges outside the available
record, and divides the requested range into contiguous `STARt`/`STOP` windows.
Every chunk must return the exact requested point count, retain a common X
increment, and leave the instrument in STOP. CSV rows are written as chunks
arrive; summary values and the preview envelope are computed without retaining
the complete waveform in memory. `metadata.json` is updated after every chunk
and records `complete: false` plus the preserved progress if a later chunk
fails or the operation deadline expires.

The public hard cap remains 1M points until USB/VISA and LAN parity are
validated. Larger DHO800 record depths are not yet a public support claim.

### `scope_screenshot`

Capture the current scope screen image without necessarily reading waveform samples.

Return:

- metadata
- file path for image data
- image format
- instrument identity

This can be useful when the user or AI agent needs a quick visual state check.
It should use the same screenshot methods as `scope_acquire_screen`: `auto`,
`display_png`, `display`, and `save_image_png`. Unlike `scope_acquire_screen`,
this standalone tool does not read waveform samples or write waveform CSV data.

### `scope_measure`

Use instrument-side measurement when possible, such as frequency, period, Vpp, mean, RMS, duty, rise time, and fall time.

Inputs:

- channel: compatibility input for the original single-channel response
- channels: optional ordered list of unique analog channels; when supplied,
  the response contains `channels` and ordered `channel_results`
- measurements: optional list. Defaults to `frequency`, `period`, `vpp`, `mean`, `rms`, and `duty`.
- standard target fields: `transport`, `resource`, `serial`, `host`, `port`, `timeout_ms`

The MCP array-item schema enumerates the canonical accepted names:
`frequency`, `freq`, `period`, `vpp`, `vmax`, `max`, `vmin`, `min`, `mean`,
`average`, `rms`, `duty`, `positive_duty`, `negative_duty`, `rise_time`, and
`fall_time`. Handler normalization remains defensive, but clients should use
the enumerated spellings instead of discovering aliases through failed calls.

`channels` takes precedence over `channel`. This remains a sequence of concise
instrument-side queries and does not claim that values were computed from one
frozen acquisition. Use synchronized multi-channel SINGLE capture when the
same physical event must be preserved as waveform evidence.

Implemented aliases:

- `frequency` / `freq`
- `period`
- `vpp`
- `vmax` / `max`
- `vmin` / `min`
- `mean` / `average`
- `rms`
- `duty` / `positive_duty`
- `negative_duty`
- `rise_time`
- `fall_time`

The DHO800 returns `PDUTy` and `NDUTy` as pulse-width/period ratios. Their unit
is therefore `ratio`; for example, `0.5` means 50%, not 0.5%.

### `scope_measure_statistics`

Manage one explicit instrument-side statistical measurement without a long
blocking MCP call.

Inputs:

- action: `start`, `read`, `reset`, or `stop`
- channel: CH1 through CH4
- measurement: one implemented single-channel `scope_measure` item
- sample_count: configured statistics window from 2 through 100000; used by
  `start`, default 1000
- standard target fields

`start` sets `:MEASure:STATistic:COUNt`, opens the selected
`:MEASure:STATistic:ITEM`, enables statistics display, and resets history.
The reset is instrument-global, so start clears history for any other active
statistical items too. It returns immediately. `read` queries display/count
configuration and returns
six independent fields using `CURRent`, `MINimum`, `MAXimum`, `AVERages`,
`DEViation`, and `CNT`. `CNT` is the accumulated sample count; it is distinct
from the configured `COUNt` window. Invalid sentinel values remain explicit.

`reset` likewise sends the DHO800 global statistics reset and affects all
active statistical items, not only the measurement named in the request.
`stop` disables the statistics display. The instrument owns this state; the
MCP server does not create a hidden in-process session or wait in the
background.

### `scope_measure_timing`

Read DHO800 two-source edge timing measurements without changing settings.

Inputs:

- source_channel_a and source_channel_b: different analog channels from 1 to 4
- measurements: optional list, defaulting to `rr_delay` and `rr_phase`
- standard target fields

Supported measurements are `rr_delay`, `rf_delay`, `fr_delay`, `ff_delay`,
`rr_phase`, `rf_phase`, `fr_phase`, and `ff_phase`. Delay values use seconds;
phase values use degrees. The command shape is
`:MEASure:ITEM? <item>,CHANnel<a>,CHANnel<b>`. Under the DHO800 definition, a
negative delay means source A's selected edge occurs after source B's selected
edge. Invalid/sentinel values remain explicit and inconclusive.

Expose the supported measurement names as the array-item enum in the MCP input
schema. Invalid names must be rejected before target resolution or transport
open so a client-side naming mistake cannot reach the instrument.

The tool is read-only. It should not configure the scope or add measurements to
the front-panel measurement table. It queries instrument-side measurement values
directly and returns raw values, parsed numeric values, units, SCPI item names,
and a `valid` flag. Sentinel values such as `9.9E37` indicate invalid or
unavailable measurements and should be returned as `valid: false`, not hidden.

### `scope_cursor_measure`

Configure manual or track cursors and return structured cursor values and
deltas.

Inputs:

- mode: `manual` or `track`
- axis: `time`/`x` or `amplitude`/`y`
- source_channel: CH1 through CH4; manual source or track cursor A source
- source_channel_b: optional track cursor B source, defaulting to cursor A's
  source; rejected in manual mode
- cursor_a and cursor_b: optional absolute positions; seconds for time-axis
  cursors and volts for amplitude-axis cursors
- settle_s: delay before readback, default `0.5` seconds and bounded to `0..5`;
  track cursor values can otherwise reflect the previous display update
- standard target fields: `transport`, `resource`, `serial`, `host`, `port`,
  `timeout_ms`

The tool sets and reads back documented `:CURSor:MANual:*` or
`:CURSor:TRACk:*` fields. Omitting one or both positions preserves those cursor
positions while still applying the requested mode, axis, and sources. Manual
time mode returns A/B X values, `delta_x`, and `inverse_delta_x`; manual
amplitude mode returns A/B Y values and `delta_y`. Track mode returns X and Y
values for both cursor sources plus all three deltas. Every numeric item uses
the common `{value, unit, raw, valid}` shape.

Track calculations update asynchronously on the tested DHO804D. Position
settings may read back immediately while `AXValue`, `BXValue`, and deltas still
refer to the previous cursor placement. The default settle delay is therefore
part of the tool contract, not cosmetic UI waiting.

This operation changes display cursor state. DHO800 track-source selection can
automatically enable a source channel that was off, so the response and skill
must disclose that side effect. Configuration writes clear stale status, check
the SCPI error queue, and use readback rather than assuming requested positions
were accepted.

### `scope_network_status`

Read the instrument's current LAN configuration without changing it, then
optionally verify that the returned address identifies the same instrument over
raw LAN SCPI.

Inputs:

- verify_lan: whether to attempt bounded LAN identity verification, default true
- standard target fields: `transport`, `resource`, `serial`, `host`, `port`, `timeout_ms`

The first transport should normally be USB. Query `*IDN?`, then read
`:LAN:STATus?`, DHCP/Auto-IP/manual mode, IP address, subnet mask, gateway, DNS,
and MAC. Do not send a LAN write or `:LAN:APPLy`.

When the scope reports a connected, usable IPv4 address and `verify_lan` is
true, open `<ip>:<port>`, query `*IDN?`, and compare its serial with the first
transport. Return structured `lan_status` and `lan_verification` objects. A
disconnected or invalid address, connection failure, or serial mismatch is
evidence in the response rather than a reason to discard the successful USB
readback. Do not infer identity from ARP or an open port alone.

### `scope_configure_lan_static`

Configure static LAN settings on the oscilloscope and explicitly apply them.

Inputs:

- ip_address
- subnet_mask
- gateway: optional
- dns: optional
- confirm_network_change: required boolean confirmation. The tool should fail
  unless this is true.
- standard target fields: `transport`, `resource`, `serial`, `host`, `port`, `timeout_ms`

For DHO800, static LAN bring-up should send:

```text
:LAN:DHCP OFF
:LAN:AUToip OFF
:LAN:MANual ON
:LAN:IPADdress <ip_address>
:LAN:SMASk <subnet_mask>
:LAN:GATeway <gateway>
:LAN:DNS <dns>
:LAN:APPLy
```

After applying, the tool should query `:LAN:STATus?`, `:LAN:IPADdress?`,
`:LAN:SMASk?`, `:LAN:GATeway?`, `:LAN:DNS?`, and `:LAN:MAC?` and return those
fields as readback evidence. This tool changes the instrument's network
configuration, so callers should normally use the already-working USB/VISA path
when bringing up LAN for the first time.

### `scope_autoscale`

Run the oscilloscope autoscale function, wait briefly, check the SCPI error
queue, and return readback status.

Inputs:

- channel
- confirm_physical_setup: required boolean assertion that the call is covered
  by the current session's approved physical setup. The tool should fail unless
  this is true; the user need not be interrupted again before every authorized
  call.
- wait_s: settle time after autoscale, defaulting to a short delay.
- standard target fields: `transport`, `resource`, `serial`, `host`, `port`, `timeout_ms`

This tool changes oscilloscope settings. It must not be treated as a final
answer. It is only a way to get an initial display state when the user has
confirmed the current session's physical probing and signal are safe for
autoscale. For ordinary low-voltage bench signals, AUTO is the preferred
starting point before measurement and evidence capture. The
response must include readback status so the caller can decide whether to keep,
adjust, or replace the resulting settings.

### `scope_control`

Explicitly control acquisition state and then return readback status.

Inputs:

- action: `run`, `stop`, or `single`
- channel
- wait_s: short delay before status readback, defaulting to 0.5 seconds
- standard target fields: `transport`, `resource`, `serial`, `host`, `port`, `timeout_ms`

This tool maps to DHO root commands `:RUN`, `:STOP`, and `:SINGle`. It checks
the SCPI error queue after the command, waits briefly, and reads status back
afterward. The delay helps avoid stale readback immediately after `:RUN` on
the tested DHO804D. It is useful before memory capture, after a stopped
capture, or when the user wants a known acquisition state.

### `scope_capture_single`

Arm one acquisition, wait for a real trigger transition, and save bounded
screen evidence.

Inputs:

- channel
- points: requested screen waveform point count, default `1000`, public safety
  cap `100000`; the DHO800 NORMAL SCPI read window is bounded to `1000`
- trigger_timeout_s: bounded wait, `0.1` to `300` seconds
- poll_interval_s: trigger-status polling interval, `0.01` to `5` seconds
- run_after_capture: explicitly restore continuous acquisition after success
- captures_dir and optional capture_name
- include_screenshot and screenshot_method
- standard target fields: `transport`, `resource`, `serial`, `host`, `port`, `timeout_ms`

The state machine sends `:SINGle`, verifies `:TRIGger:SWEep?` reports `SING`,
and polls documented `:TRIGger:STATus?` values. It must observe an active state
such as `WAIT` before accepting `STOP`, except that a stable immediate STOP is
accepted after a short confirmation window for very fast events. On success it
saves waveform evidence while stopped. On timeout it sends `:STOP`, saves no
waveform, and leaves the scope stopped. `run_after_capture=True` is honored only
after successful evidence capture and must produce a verified non-STOP readback.

When `channels` is supplied, the tool still sends exactly one `:SINGle`. After
the acquisition reaches STOP, it reads each selected channel sequentially from
that frozen acquisition and verifies `:TRIGger:STATus?` remains `STOP` after
every waveform transfer. The waveforms must have the same point count, X
increment, and time span. This is synchronized acquisition with sequential
transport readout, not simultaneous USB/TCP transfer. Selected channels must
already be displayed; the capture path does not silently enable them.

The multi-channel evidence package uses one event-level `metadata.json` and
optional `screen.png`, plus `chN/waveform.csv` and `chN/preview.png` for each
channel. `event_coherence` records the single arm, read order, and STOP checks.
Omitting `channels` preserves the original single-channel response and file
layout.

The response includes the status timeline, elapsed time, sweep-mode readback,
timeout outcome, capture status, optional restore status, concise waveform
summary, and evidence paths. A multi-channel response instead contains
`channels`, ordered `channel_results`, common `alignment`, and
`event_coherence`. Large arrays remain in files.

### `scope_capture_pulse`

Compose strict pulse-width trigger configuration with the existing bounded
SINGLE state machine in one MCP call and one transport session.

Inputs combine `scope_configure_pulse_trigger` with the bounded screen-evidence
options from `scope_capture_single`. Single-channel evidence uses the trigger
source channel. When `channels` is supplied for synchronized multi-channel
evidence, it must include the trigger source channel.

The operation must:

1. Validate all trigger and capture inputs before opening the transport.
2. Record pre-configuration scope status.
3. Configure pulse-width trigger and query authoritative readback.
4. Send `:SINGle` only after successful readback.
5. Reuse the established timeout, STOP verification, waveform, screenshot,
   multi-channel alignment, and optional RUN restoration paths.
6. Include `trigger_configuration` in success, timeout, and capture metadata.

The pulse-width trigger remains configured after success or timeout.
`run_after_capture` controls acquisition state only; callers must explicitly
restore edge trigger or apply another trigger configuration when finished.

D3c adds optional same-event stopped-memory evidence through:

- `memory_points`: omitted by default; enables RAW memory evidence when set
- `memory_start`, default 1
- `memory_max_points`, capped at 1M
- `memory_chunk_points`
- `memory_max_duration_s`
- `memory_max_capture_bytes`

The tool still arms exactly once. After STOP it saves bounded screen evidence,
then queries pulse trigger again and reads source-channel RAW memory through the
existing chunked D1 implementation without running or rearming. Screen and
memory metadata share an `event_id`; memory files live under the event
directory's `memory/` child. Each chunk verifies STOP and the error queue.

Memory limits must validate before transport access. A later chunk failure is
fatal to the requested combined operation, but the memory writer keeps partial
`complete: false` metadata and completed CSV rows. If `run_after_capture=True`,
the common capture error path still attempts verified RUN restoration. Omitted
`memory_points` preserves the D3b screen-only behavior.

## Response Shape

Prefer structured JSON like:

```json
{
  "instrument": {
    "vendor": "RIGOL TECHNOLOGIES",
    "model": "DHO804D",
    "serial": "YOUR_SCOPE_SERIAL",
    "firmware": "00.01.05"
  },
  "channel": 1,
  "points": 1000,
  "time_span_s": 0.00999,
  "summary": {
    "min_v": -0.0034,
    "max_v": 0.2168,
    "vpp_v": 0.2202,
    "mean_v": 0.1087,
    "frequency_hz_estimate": 1000.0
  },
  "files": {
    "directory": "captures/20260625_ch1",
    "metadata": "captures/20260625_ch1/metadata.json",
    "waveform_csv": "captures/20260625_ch1/waveform.csv",
    "preview_image": "captures/20260625_ch1/preview.png",
    "screen_image": "captures/20260625_ch1/screen.png"
  },
  "screenshot_method": "display_png"
}
```
