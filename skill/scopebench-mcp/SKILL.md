---
name: scopebench-mcp
description: Use when an AI agent needs to control a supported oscilloscope through the scopebench-mcp MCP server, configure channels/timebase/trigger/acquisition, capture screenshots or waveform evidence, and summarize oscilloscope data safely.
---

# scopebench-mcp

Use this skill when the user asks you to use an oscilloscope through the
`scopebench-mcp` MCP server.

## Core Rule

The MCP server performs hardware access. This skill tells you how to use the
tools safely, choose conservative oscilloscope settings, and return concise
evidence instead of dumping large waveform arrays into chat.

The user remains responsible for physical probing, probe ground, isolation,
voltage limits, and power state.

Before the first hardware access in a new agent conversation or MCP session,
give one concise safety reminder and confirm the connected channels, probe
ratios, expected signal range, isolation context, and authorized test scope.
That confirmation applies to the approved workflow for the rest of the session;
do not interrupt the user before every MCP call. Reconfirm only after an app,
conversation, or MCP-session restart, or when the wiring, probe setup, voltage
or isolation risk, test scope, LAN configuration, or intended remote-panel
input changes materially. Mains voltage, motor drives, battery packs, high
current, and non-isolated supplies always require explicit scope-specific human
confirmation before the first related settings change.

Confirmation booleans on MCP tools remain mandatory. An agent may set them when
the requested call is inside the user's current session authorization; the
boolean does not imply that the user must be prompted again for every call.

## Current Tools

- `scope_list`: list USB VISA resources or echo a configured LAN target.
- `scope_webcontrol_status`: probe a configured LAN target's WebControl HTTP page without sending remote-panel input.
- `scope_webcontrol_capture`: capture the decoded WebControl panel canvas to PNG without sending input or changing scope settings.
- `scope_webcontrol_input`: send one explicitly confirmed click, touch tap, or bounded drag and save before/after panel evidence.
- `scope_identify`: query and parse `*IDN?`.
- `scope_status`: read common channel, timebase, trigger, acquisition, and waveform status.
- `scope_network_status`: read the scope's LAN settings without changing them and optionally verify that the returned LAN address has the same `*IDN?` serial as the USB target.
- `scope_configure_channel`: configure display, coupling, probe ratio, scale, and offset.
- `scope_configure_timebase`: configure main timebase scale and offset.
- `scope_configure_trigger`: configure edge trigger source, level, slope, and mode.
- `scope_configure_pulse_trigger`: configure positive/negative pulse-width triggering with strict greater-than, less-than, or between limits and device readback.
- `scope_configure_acquisition`: configure acquisition type, memory depth, and averages where supported.
- `scope_measure`: read concise instrument-side measurements from one or more channels without changing settings.
- `scope_measure_statistics`: explicitly start, read, reset, or stop one instrument-side statistical measurement without a long blocking call.
- `scope_measure_timing`: read two-channel edge delay and phase without changing settings.
- `scope_cursor_measure`: set or inspect manual/track cursors and return structured time/voltage deltas.
- `scope_configure_lan_static`: configure static LAN settings, send `:LAN:APPLy`, and return LAN readback status.
- `scope_autoscale`: run autoscale only after explicit physical-setup confirmation, then read back settings.
- `scope_control`: run, stop, or single-shot acquisition, then wait briefly and read back status.
- `scope_capture_single`: arm one bounded single-trigger acquisition, save one or more displayed channels from the same STOP event, and optionally restore RUN with readback.
- `scope_capture_pulse`: configure pulse-width trigger and run the bounded SINGLE evidence workflow in one connection, optionally adding bounded same-event RAW memory; the pulse trigger remains configured afterward.
- `scope_acquire_screen`: acquire a limited screen waveform, save `metadata.json`, `waveform.csv`, `preview.png`, and optionally `screen.png`.
- `scope_acquire_memory`: acquire bounded RAW stopped-memory waveform evidence and save files without returning raw arrays.
- `scope_screenshot`: capture only the current oscilloscope screen image and metadata.

For memory waveform capture, use small point counts first. The tool requires
STOP state unless `stop_before_capture=True` is explicitly passed, because that
changes the oscilloscope acquisition state.

## Target Selection

For USB targets, prefer explicit identity when the user has provided it:

```json
{
  "transport": "usb",
  "serial": "YOUR_SCOPE_SERIAL"
}
```

If both `resource` and `serial` are available, pass both. Treat `resource` as
the transport address and `serial` as an identity constraint. When `serial` is
provided, `scopebench-mcp` uses `*IDN?` as the final authority and fails if the
opened instrument serial does not match.

If multiple USB scopes are present and no explicit target was provided, ask the
user to choose a `resource` or `serial` instead of guessing.

For LAN targets, pass `host` and `port` explicitly. On the verified DHO804D,
direct static Ethernet uses raw SCPI on port `5555` after LAN settings have
been applied. Port `5025` refused connections on the tested unit.

When USB and Ethernet are both connected but the LAN address is unknown, call
`scope_network_status(transport="usb", serial="...", verify_lan=True)`. Trust
the address as a usable target only when `lan_status.connected`,
`lan_verification.reachable`, and `lan_verification.identity_match` are all
true. A failed verification is structured evidence, not permission to guess or
scan the subnet. LAN-only deployments should use a configured stable address or
DHCP reservation.

Use `scope_webcontrol_status(host="<scope_ip>")` when the user needs to know
whether the scope-provided WebControl HTTP page is reachable. Treat
`reachable` and `webcontrol_detected` as different claims. This W1 tool does
not display the live browser panel and cannot click, touch, drag, or change
scope state.

Use `scope_webcontrol_capture` when browser-rendered remote-panel evidence is
needed. The tool waits for WebControl video and a decoded H.264 keyframe, then
saves `remote_panel.png` and `metadata.json`. A blank waveform area can be a
valid reflection of the current trigger/acquisition state; configure the scope
separately when a stable waveform is required rather than hiding autoset inside
the capture operation.

Use `scope_webcontrol_input` only when the user has explicitly approved remote
front-panel input and SCPI is not the better interface. Provide panel pixel
coordinates, a concise `expected_effect`, and `confirm_input=True`. Inspect the
latest panel capture before choosing coordinates. The tool sends one action and
saves `before_panel.png`, `after_panel.png`, and `metadata.json`; image changes
are evidence, not proof that the intended setting changed. Query the affected
state through SCPI afterward whenever possible.

For first-time DHO804D LAN bring-up, prefer the known-good USB/VISA path:

1. Use USB/VISA to identify the instrument and confirm the serial.
2. Call the read-only `scope_network_status(..., verify_lan=True)` over USB.
3. If the returned LAN address is reachable and its serial matches USB, use `transport="lan"`, the returned host, and port `5555`.
4. Only when a network change is required, call `scope_configure_lan_static(..., confirm_network_change=True)` with the intended IP, subnet mask, gateway, and optional DNS, then repeat the read-only identity check.
5. For troubleshooting, confirm host reachability with ARP/MAC evidence or source-bound ping/TCP probes; an open port alone is not instrument identity.

On Windows, unbound socket probes can be false positives when VPN, proxy, or
tunnel adapters are active. Bind probes to the intended Ethernet source address
or verify the neighbor table before trusting a LAN result.

## Default Workflow

1. At the first hardware access in the session, give the safety reminder and confirm what is physically connected: channel, signal name, probe ratio, expected voltage range, expected frequency or event, isolation context, and authorized workflow. Reuse that authorization until the session or risk boundary changes.
2. Call `scope_list` or `scope_identify` to confirm the target.
3. If LAN use is desired but its address is unknown, call the read-only `scope_network_status` over USB and require matching USB/LAN identity before switching transports.
4. Call `scope_status` before changing settings.
5. For an ordinary safe low-voltage bench signal, prefer `scope_autoscale` as a convenient starting point when it is inside the session authorization, then inspect its returned status. Skip AUTO for high-risk, transient-sensitive, or deliberately preserved setups.
6. Configure conservatively when AUTO is unsuitable or its readback needs refinement:
   - set probe ratio before channel scale
   - use a safe volts/div estimate
   - choose a timebase that shows a few cycles or the event window
   - set edge trigger source, slope, and level deliberately
7. Read back status after configuration.
   - `offset_v` and `offset_s` are absolute positions, not relative moves
   - inspect `position.requested` and `position.readback`; device readback is
     authoritative because the allowed range and quantization depend on the
     current scale and acquisition state
   - do not emulate repeated front-panel knob nudges when an absolute setting
     is available
   - for pulse-width trigger, use `width_s` only with `greater_than` or
     `less_than`; use both `lower_width_s` and `upper_width_s` with `between`
   - treat returned pulse mode, condition, limits, polarity, source, and level
     as authoritative; do not infer successful configuration from command
     writes alone
8. Use `scope_measure` when the user needs concise values such as frequency, Vpp, mean, RMS, or duty cycle from one or more channels.
9. Use `scope_measure_statistics` when drift, extrema, or jitter over multiple acquisitions matter. Start, return, and read later; do not simulate a long synchronous session.
10. Use `scope_measure_timing` for edge-to-edge delay or phase between two different channels.
11. Use `scope_cursor_measure` when irregular waveform features need explicit A/B markers or when a cursor result should remain visible on the instrument display.
12. Use `scope_autoscale` when the current session authorization covers the physical setup and AUTO is appropriate, and treat the returned readback as a starting point.
13. Use `scope_control` when acquisition state needs to be explicit before another operation.
14. Use `scope_capture_single` when one triggered event and its evidence are needed. Pass `channels=[1, 2, ...]` when multiple displayed channels must come from the same event; choose a bounded timeout and decide explicitly whether acquisition should resume.
15. Use `scope_capture_pulse` when pulse-width configuration and one bounded triggered event must be one operation. Ensure selected multi-channel evidence includes the trigger source, inspect `trigger_configuration`, and explicitly restore or replace the pulse trigger afterward. Add `memory_points` only when screen evidence is too coarse; set explicit point, chunk, duration, and disk limits, and treat partial `complete: false` memory metadata as incomplete evidence.
16. Use `scope_screenshot` when the user only needs to inspect the current screen.
17. Use `scope_acquire_screen` when waveform data and summary statistics are needed.
18. Use `scope_acquire_memory` only when stopped-memory detail is needed; confirm that stopping acquisition is acceptable before passing `stop_before_capture=True`.
19. Return file paths and concise summaries. Do not paste large waveform arrays into chat.

## Capture Strategy

Use `scope_cursor_measure` for visible, explicit markers on irregular features:

- `axis="time"` positions are absolute seconds and return `delta_x` plus
  `inverse_delta_x`
- `axis="amplitude"` positions are absolute volts and return `delta_y`
- track mode can compare two channel sources and returns both X and Y values
- omitted positions keep the existing A/B location, but mode/source changes
  still affect the display
- keep the default `settle_s=0.5` unless hardware evidence supports a shorter
  delay; track deltas can otherwise be stale even when position queries are new
- selecting a track source can automatically enable a channel on DHO800

Use `scope_capture_single` for a one-event workflow:

- it verifies single sweep mode and waits for STOP with a bounded timeout
- success saves bounded waveform and optional screen evidence
- `channels=[1, 2, ...]` arms once, reads each displayed channel while STOP is
  maintained, and returns common alignment plus per-channel files
- multi-channel transfer is sequential readout of one frozen acquisition, not
  simultaneous transport reads
- timeout sends STOP and deliberately saves no waveform
- success leaves STOP unless `run_after_capture=True` was explicitly requested
- inspect `state_transitions`, `timed_out`, and `status_after_restore` instead of
  assuming a command write proves the acquisition state

Use `scope_capture_pulse` when the trigger and event evidence belong together:

- pulse configuration/readback occurs before the one SINGLE arm in the same
  connection
- omitted `memory_points` keeps the bounded screen-only workflow
- explicit `memory_points` adds source-channel RAW chunks from the same STOP
  event under the capture directory's `memory/` child
- compare the shared `event_id` in screen and memory metadata before claiming
  same-event evidence
- `run_after_capture` restores acquisition only; pulse trigger remains active

Use `scope_screenshot` for a quick visual check:

- front-panel state
- graticule, markers, measurements, menus
- trigger and channel indicators
- whether the displayed waveform is plausible before reading data

Use `scope_acquire_screen` for small evidence captures:

- waveform shape
- approximate voltage range
- rough frequency or timing estimate
- trigger sanity
- saved CSV/JSON evidence for later inspection

Treat `points` as a requested upper bound for NORMAL screen waveforms. Compare
`requested_points` with returned `points` or `alignment.points`; the instrument
may return fewer display samples, and the tool deliberately does not pad them.
On DHO800, NORMAL reads are bounded to the documented 1000-point SCPI range;
request deep-memory evidence when more samples are actually required.

Use `scope_measure` for quick numerical checks:

- frequency or period
- Vpp, min/max, mean, or RMS voltage
- duty cycle
- rise/fall time when the signal and instrument can measure it reliably

Use only the canonical names exposed by the tool schema: `frequency`, `freq`,
`period`, `vpp`, `vmax`, `max`, `vmin`, `min`, `mean`, `average`, `rms`,
`duty`, `positive_duty`, `negative_duty`, `rise_time`, or `fall_time`.
Do not substitute guessed spellings such as `minimum` or `maximum`.

DHO800 duty-cycle values are ratios: `0.5` means 50%. Do not interpret the raw
value as an already scaled percentage.

Pass `channels=[1, 2, ...]` for independent per-channel values. This does not
freeze one shared event. Use `scope_measure_timing` for the DHO800's built-in
RR/RF/FR/FF delay or phase calculation between two enabled signal channels.
Use only `rr_delay`, `rf_delay`, `fr_delay`, `ff_delay`, `rr_phase`,
`rf_phase`, `fr_phase`, or `ff_phase` in the `measurements` list.
For delay, a negative result means source A's selected edge occurs after source
B's selected edge. Use synchronized multi-channel SINGLE capture when waveform
evidence from one physical event is required.

Treat invalid or sentinel measurement values as inconclusive. Do not turn a
failed instrument measurement into a confident claim.

Before amplitude or edge-timing measurements, confirm that the full waveform
fits the displayed vertical window. Account for both Vpp and DC level; a
unipolar 0-to-3 V signal can clip at settings that would fit a centered 3 Vpp
signal. If the screen capture clips, adjust scale or absolute offset and repeat
the measurement instead of interpreting sentinel values.

For statistical measurements, distinguish configured `sample_count` from the
returned accumulated `count`. `start` and `reset` return immediately; call
`read` later for a snapshot. Remember that both start and reset clear all active
instrument statistics, and stop disables the shared statistics display, so
coordinate with other users of the front panel or remote interfaces.

Use `1000` points for DHO800 screen waveform reads. Larger requests still
produce at most the documented 1000 NORMAL points; use an intentional bounded
deep-memory capture when more sample detail is required. Save large captures
to files with summary statistics only.

Use `scope_acquire_memory` when screen waveform data is too coarse and the
oscilloscope can be stopped. Start with bounded captures such as 10000 points.
If the instrument is not already stopped, ask or confirm before using
`stop_before_capture=True`. For larger intentional captures, set `max_points`
explicitly and keep `chunk_points`, `max_duration_s`, and `max_capture_bytes`
bounded. The tool queries available record depth, writes each completed chunk
to disk, and returns no full sample array. Treat `complete: false` metadata as
partial evidence, not as a successful full capture.

Prefer capture reports with both `preview_image` and `screen_image` when
available. The real scope screenshot is best for UI context; the local preview
is portable and remains useful when direct screenshot capture fails.

## Useful Summary Fields

When reporting results, include the fields that matter for the user's question:

- instrument model, serial, and firmware
- transport and target
- channel
- point count and time span
- sample interval
- min, max, Vpp, and mean voltage
- instrument-side measurements and their validity flags
- trigger status, source, level, and slope
- channel scale, offset, coupling, and probe ratio
- timebase scale and offset
- metadata path
- waveform CSV path, when acquired
- preview image path, when available
- screen image path, when available

## Do Not

- Do not claim physical electrical safety has been verified.
- Do not silently change settings outside the session's authorized setup and risk boundary.
- Do not use autoscale as a final answer; if an autoscale tool exists later, treat it as a starting point and read back the resulting settings.
- Do not read millions of samples directly into the response.
- Do not mark LAN support as verified from socket-connect results alone; confirm ARP/MAC reachability and real SCPI responses.
- Do not change oscilloscope LAN settings without explicit human confirmation.
- Do not claim WebControl input is available from a successful read-only HTTP probe.
- Do not treat WebControl capture as permission to click, touch, drag, or change settings.
- Do not send WebControl input unless the current session authorization covers the intended action and a stated expected effect.
- Do not use remembered coordinates without checking the current panel image and dimensions.
