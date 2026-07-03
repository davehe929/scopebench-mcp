# Hardware Smoke Tests

These tests require a real oscilloscope and should be run manually. They are not part of normal CI.

## v0.3.1 Formal MCP Gate

Run this gate from a fresh MCP process with the canonical Skill. Do not use
direct Python handlers or internal hardware scripts.

1. Before the first hardware call, give the session safety reminder and obtain
   one authorization covering the connected low-voltage signal, AUTO, read-only
   USB/LAN status, and read-only WebControl capture. Reconfirm only if that
   scope changes.
2. Use USB `scope_list` and `scope_identify` with the expected serial.
3. Call `scope_network_status(transport="usb", serial="...",
   verify_lan=True)`. Require `read_only: true`, a connected usable IP,
   `lan_verification.reachable: true`, and
   `lan_verification.identity_match: true`. Confirm no LAN write or apply was
   requested and that the reported LAN serial matches USB.
4. Save status for all relevant channels plus timebase, trigger, and acquisition
   state. Call `scope_autoscale(confirm_physical_setup=True, serial="...")` on
   the authorized low-voltage signal. Confirm the returned settings are
   plausible, then measure and capture screen evidence. Restore the saved state
   when the test is complete.
5. From the fresh v0.3.1 MCP process, call read-only
   `scope_webcontrol_capture` at the verified IP. It must save a decoded panel
   PNG without the Playwright Sync API/asyncio-loop error.
6. Do not test `scope_webcontrol_input` unless the operator separately includes
   a specific expected UI action in the authorization. The no-hardware
   server-boundary regression is sufficient for the default v0.3.1 gate.

Stop before step 2 until the operator confirms that the DHO804D is powered,
connected, and ready.

Result on 2026-07-02: passed through an official MCP SDK client and fresh
candidate-wheel stdio server. USB-to-LAN status returned `192.168.42.3`, port
`5555`, and matching USB/LAN serials without writes. AUTO produced valid 1 kHz,
about 2.964 Vpp CH1/CH2 measurements, saved 1000-point evidence, and restored
the baseline. Read-only WebControl capture passed with installed Edge at
`1024 x 600`, 50 decoded packets, and 10 keyframes. No WebControl input was
sent.

## USB/VISA DHO804D

Use the rear USB DEVICE port on the oscilloscope. The PC should have a working VISA runtime and USBTMC driver.

```powershell
python src\scopebench_mcp\drivers\rigol_dho804d_visa.py list
python src\scopebench_mcp\drivers\rigol_dho804d_visa.py idn
python src\scopebench_mcp\drivers\rigol_dho804d_visa.py status --channel 1
python src\scopebench_mcp\drivers\rigol_dho804d_visa.py read-screen --channel 1 --points 1000
```

Expected verified device identity:

```text
RIGOL TECHNOLOGIES,DHO804D,YOUR_SCOPE_SERIAL,00.01.05
```

Connection targeting smoke tests:

```powershell
python src\scopebench_mcp\drivers\rigol_dho804d_visa.py --resource USB0::0x1AB1::0x044D::YOUR_SCOPE_SERIAL::INSTR idn
python src\scopebench_mcp\drivers\rigol_dho804d_visa.py --serial YOUR_SCOPE_SERIAL idn
python src\scopebench_mcp\drivers\rigol_dho804d_visa.py --resource USB0::0x1AB1::0x044D::YOUR_SCOPE_SERIAL::INSTR --serial YOUR_SCOPE_SERIAL idn
```

MCP handler identify smoke tests:

```powershell
$env:PYTHONPATH='src'
python -c "from scopebench_mcp.tool_handlers import scope_list; print(scope_list())"
python -c "from scopebench_mcp.tool_handlers import scope_identify; print(scope_identify())"
python -c "from scopebench_mcp.tool_handlers import scope_identify; print(scope_identify(resource='USB0::0x1AB1::0x044D::YOUR_SCOPE_SERIAL::INSTR'))"
python -c "from scopebench_mcp.tool_handlers import scope_identify; print(scope_identify(serial='YOUR_SCOPE_SERIAL'))"
```

Optional CSV output:

```powershell
python src\scopebench_mcp\drivers\rigol_dho804d_visa.py read-screen --channel 1 --points 1000 --csv captures\manual_usb_ch1.csv
```

MCP handler capture smoke test:

```powershell
$env:PYTHONPATH='src'
python -c "from scopebench_mcp.tool_handlers import scope_acquire_screen; print(scope_acquire_screen(channel=1, points=1000, captures_dir='captures', capture_name='hardware_smoke_usb_ch1'))"
```

Expected capture files:

- `captures\hardware_smoke_usb_ch1\metadata.json`
- `captures\hardware_smoke_usb_ch1\waveform.csv`
- `captures\hardware_smoke_usb_ch1\preview.png`
- `captures\hardware_smoke_usb_ch1\screen.png` when direct screenshot succeeds

To explicitly test the default DHO800 screen-image path:

```powershell
$env:PYTHONPATH='src'
python -c "from scopebench_mcp.tool_handlers import scope_acquire_screen; print(scope_acquire_screen(channel=1, points=1000, captures_dir='captures', capture_name='hardware_smoke_usb_ch1_display_png', include_screenshot=True, screenshot_method='display_png'))"
```

After this test, run `scope_identify` or `*IDN?` again to confirm the instrument remains responsive.

MCP handler configuration smoke tests:

```powershell
$env:PYTHONPATH='src'
python -c "from scopebench_mcp.tool_handlers import scope_configure_channel; print(scope_configure_channel(channel=1, enabled=True, coupling='DC', scale_v_per_div=0.1, offset_v=0, probe_ratio=10, serial='YOUR_SCOPE_SERIAL'))"
python -c "from scopebench_mcp.tool_handlers import scope_configure_timebase; print(scope_configure_timebase(scale_s_per_div=0.001, offset_s=0, serial='YOUR_SCOPE_SERIAL'))"
python -c "from scopebench_mcp.tool_handlers import scope_configure_trigger; print(scope_configure_trigger(source_channel=1, level_v=0.14, slope='positive', serial='YOUR_SCOPE_SERIAL'))"
python -c "from scopebench_mcp.tool_handlers import scope_configure_acquisition; print(scope_configure_acquisition(acquisition_type='normal', memory_depth='AUTO', serial='YOUR_SCOPE_SERIAL'))"
```

Each configuration smoke test should return a `status` object with readback
fields and should fail if the instrument SCPI error queue reports an error.

### Pulse-Width Trigger D3a

Before changing trigger state, record the current trigger mode, source, slope,
level, sweep mode, and acquisition status. Use a known low-voltage repetitive
signal on CH1 and choose a trigger level that crosses that signal.

Validate USB/VISA readback for all three documented conditions:

```powershell
$env:PYTHONPATH='src'
python -c "from scopebench_mcp.tool_handlers import scope_configure_pulse_trigger; print(scope_configure_pulse_trigger(condition='greater_than', source_channel=1, polarity='positive', width_s=3e-6, level_v=0.14, serial='YOUR_SCOPE_SERIAL'))"
python -c "from scopebench_mcp.tool_handlers import scope_configure_pulse_trigger; print(scope_configure_pulse_trigger(condition='less_than', source_channel=1, polarity='negative', width_s=5e-6, level_v=0.14, serial='YOUR_SCOPE_SERIAL'))"
python -c "from scopebench_mcp.tool_handlers import scope_configure_pulse_trigger; print(scope_configure_pulse_trigger(condition='between', source_channel=1, polarity='positive', lower_width_s=2e-6, upper_width_s=5e-6, level_v=0.14, serial='YOUR_SCOPE_SERIAL'))"
```

For every response, confirm:

- mode readback is pulse width
- source, polarity, condition, applicable limits, and level match device readback
- greater-than returns only a lower limit
- less-than returns only an upper limit
- between returns both ordered limits
- `:SYSTem:ERRor?` remains clean and `*IDN?` still responds

Repeat one representative condition over router LAN using
`transport='lan', host='192.168.42.3', port=5555`. Restore the original trigger
configuration and acquisition state afterward. This D3a test validates
configuration/readback only; bounded SINGLE composition belongs to D3b.

Verified on 2026-06-29 against DHO804D serial `YOUR_SCOPE_SERIAL`, firmware
`00.01.05`:

- USB/VISA returned exact semantic and raw readback for positive
  `greater_than 3 us`, negative `less_than 5 us`, and positive `between 2 us
  and 5 us`.
- Device condition readbacks were `GRE`, `LESS`, and `GLES`; mode was `PULS`
  and source was `CHAN1`.
- Applicable limits were shaped correctly: lower only, upper only, and both
  ordered limits respectively.
- Router LAN port `5555` repeated positive `greater_than 3 us` with matching
  mode, source, polarity, condition, limit, and `0.148547 V` level readback.
- `*IDN?` remained responsive after both transport tests.
- The original `EDGE`, CH1, positive slope, `0.148547 V` trigger and active
  `TD` acquisition were restored. Final USB and LAN status matched.
- No waveform or screenshot binary block was requested during D3a.

### Pulse-Width SINGLE Capture D3b

Use a known low-voltage repetitive pulse on CH1. Measure its approximate pulse
width first, then choose a condition that should occur reliably. Record the
original trigger and acquisition state before the test.

Run one bounded USB/VISA capture with a small screen point count. Confirm that
pulse configuration/readback commands precede `:SINGle`, the acquisition
reaches STOP, waveform and optional screenshot evidence are valid, and
`metadata.json` records operation type `pulse_width_single_capture` plus the
same `trigger_configuration` returned by the handler.

Repeat one representative capture over router LAN port `5555`. Compare trigger
readback, point count, sample interval, summary, and evidence files. Test one
short timeout condition separately and confirm it sends STOP without reading a
waveform. Restore the original edge trigger and acquisition state in a
`finally` path.

Verified on 2026-06-29 against DHO804D serial `YOUR_SCOPE_SERIAL`, firmware
`00.01.05`:

- CH1 measured `1 kHz`, `1 ms` period, `50%` positive duty, and about
  `0.307 Vpp`; positive pulse width was therefore about `500 us`.
- USB/VISA and router LAN both used positive `greater_than 250 us` at
  `0.148835 V` and observed `WAIT -> STOP`.
- Each path saved 1000 points with `2 us` X increment and `1.998 ms` span,
  plus valid CSV, local preview PNG, and `1024 x 600` scope screenshot.
- Metadata operation type was `pulse_width_single_capture` and contained the
  same `PULS`, `CHAN1`, `POS`, `GRE`, lower `250 us`, and level readback
  returned by the handler.
- Both screenshots visibly showed the same stable square-wave event and STOP
  state. USB reported about `0.3072 Vpp`; LAN reported about `0.3021 Vpp` in
  separate acquisitions.
- `run_after_capture=True` restored active `TD` after each success while pulse
  trigger remained configured as documented.
- A USB positive `greater_than 10 s` request timed out after `0.5 s`, observed
  WAIT, sent STOP, returned no files, and performed no waveform or screenshot
  binary transfer.
- `*IDN?` remained responsive after USB and LAN captures. The final cleanup
  restored the original edge trigger and active `TD` state; USB and LAN status
  matched.

### Pulse-Width Same-Event Memory D3c

Start from the same known low-voltage repetitive pulse used for D3b. Request a
small screen waveform and an intentional bounded RAW memory range in one
`scope_capture_pulse` call. Begin conservatively, for example 10k memory
points, before repeating the verified 250k/100k-chunk D1 scale.

Confirm:

- exactly one SINGLE arm reaches STOP
- screen waveform, optional screenshot, and every memory chunk are read before
  any RUN restoration
- memory available depth and requested range are valid
- all chunks remain STOP and pass the SCPI error queue
- screen metadata and `memory/metadata.json` contain the same event ID
- memory metadata is complete, CSV rows equal points plus header, and preview
  is valid
- `run_after_capture=True` restores active acquisition after all evidence
- original edge trigger and acquisition state are restored in final cleanup

Repeat representative bounded evidence over router LAN port `5555`. Do not
raise the public 1M cap from this test.

Verified on 2026-06-29 against DHO804D serial `YOUR_SCOPE_SERIAL`, firmware
`00.01.05`:

- At the original 10k record depth, USB/VISA and router LAN each saved 1000
  screen points, one 10k RAW chunk, local screen and memory previews, and a
  valid `1024 x 600` scope screenshot.
- Each 10k memory CSV contained 10001 lines. Screen and memory metadata used
  the same event ID and recorded one SINGLE arm plus same-event STOP evidence.
- The 10k RAW result used `400 ns` X increment and `3.9996 ms` span. USB
  returned about `0.3038 Vpp`; LAN returned about `0.3021 Vpp` in separate
  events.
- Both 10k screenshots visibly showed the stable CH1/CH2 square waves, pulse
  trigger marker, and STOP state. RAW memory intentionally captured only the
  CH1 pulse trigger source.
- The record depth was then changed from 10k to 1M and allowed to acquire.
  USB and LAN each saved 250k RAW points as contiguous `1..100000`,
  `100001..200000`, and `200001..250000` chunks.
- Both 250k results reported 1M available points, `3.2 ns` X increment,
  `799.9968 us` span, 250001 CSV lines, valid memory previews, and matching
  event IDs across metadata. USB memory writing took about `1.50 s`; LAN took
  about `1.77 s`.
- USB and LAN 250k summaries both returned about `0.3072 Vpp`. No screenshot
  was requested for the larger parity captures.
- Some fast events reached a stable immediate STOP before polling observed
  WAIT; the existing bounded confirmation path accepted them. Other captures
  explicitly observed `WAIT -> STOP`. All were one-arm SINGLE events.
- `run_after_capture=True` restored active `TD` only after all requested
  evidence. `*IDN?` remained responsive after USB and LAN binary transfers.
- Final cleanup restored EDGE, CH1 positive trigger at `0.148835 V`, 10k
  memory depth, and active `TD`; final USB and LAN status matched.

Absolute position and readback regression:

1. Record the original CH1 scale/offset, main timebase scale/offset, and
   acquisition state before changing anything.
2. At `0.1 V/div`, request CH1 offsets `-0.2 V`, `+0.2 V`, and `0 V`. Confirm
   each response contains `position.axis == "vertical"`, the requested value,
   and a valid `:CHANnel1:OFFSet?` readback.
3. At `1 ms/div`, request main timebase offsets `-2 ms`, `+2 ms`, and `0 s`.
   Confirm each response contains `position.axis == "horizontal"`, the
   requested value, and a valid `:TIMebase:MAIN:OFFSet?` readback.
4. Observe that the trace/grid moves in both directions, then restore all
   original values and the original acquisition state.

The DHO800 vertical-offset range depends on volts/div. The horizontal-offset
range depends on timebase and whether acquisition is running or stopped. Use
the SCPI error queue and returned readback instead of assuming every requested
value is accepted exactly.

Verified on 2026-06-28 against DHO804D firmware `00.01.05` over USB/VISA. All
six negative/positive/zero requests matched readback, and the original
channel/timebase settings plus active acquisition state were restored. LAN
position parity later passed through the X1 Pro router path with temporary
vertical/horizontal offsets and full state restoration.

Router LAN Smoke was completed on 2026-06-28 with a Beirui Pgyer X1 Pro. The
PC joined the router over Wi-Fi at `192.168.42.199/24`; the DHO804D used wired
Ethernet at static `192.168.42.3/24`, with gateway `192.168.42.1`. The address
was outside the router DHCP pool and survived a later instrument
power-off/power-on.

Verified paths through the router:

- source-bound ping and ARP/MAC identity
- raw SCPI on port 5555 and WebControl on port 80
- identity/status, measurements, timing, temporary positions, cursor, and
  RUN/STOP with state restoration
- standalone screenshot and screen waveform plus screenshot
- synchronized CH1/CH2 SINGLE with `WAIT -> STOP`, STOP after both reads,
  identical edge indices, and restored `TD`
- read-only WebControl `1024 x 600` panel capture with decoded keyframes

Port 5025 did not accept a connection. No DMZ, UPnP exposure, WAN port mapping,
or remote WebControl input was used for this smoke test.

MCP handler measurement smoke test:

```powershell
$env:PYTHONPATH='src'
python -c "from scopebench_mcp.tool_handlers import scope_measure; print(scope_measure(channel=1, measurements=['frequency', 'period', 'vpp', 'mean', 'rms', 'duty', 'rise_time', 'fall_time'], serial='YOUR_SCOPE_SERIAL'))"
```

The tool should return one entry per requested measurement. Invalid or
unavailable instrument-side measurements should be reported with `valid: False`
instead of being treated as confident values.

Multi-channel and two-source timing smoke tests require CH1 and CH2 to carry
known, related signals. For the simplest validation, connect both probes to the
same low-voltage probe-compensation square-wave output and confirm both channels
are enabled and visibly stable before running:

```powershell
$env:PYTHONPATH='src'
python -c "from scopebench_mcp.tool_handlers import scope_measure; print(scope_measure(channels=[1,2], measurements=['frequency','vpp','rms'], serial='YOUR_SCOPE_SERIAL'))"
python -c "from scopebench_mcp.tool_handlers import scope_measure_timing; print(scope_measure_timing(source_channel_a=1, source_channel_b=2, measurements=['rr_delay','rf_delay','fr_delay','ff_delay','rr_phase','rf_phase','fr_phase','ff_phase'], serial='YOUR_SCOPE_SERIAL'))"
```

Each channel result should be present and structurally valid. With both probes
on the same source, RR/FF delay and phase should be near zero within probe and
channel skew; RF/FR should be near half a period or 180 degrees. Record raw
values and validity rather than imposing a universal tolerance. A negative
delay means source A's selected edge occurs after source B's selected edge.
These queries do not modify settings and do not replace synchronized SINGLE
waveform evidence.

Verified on 2026-06-28 against DHO804D firmware `00.01.05` over USB/VISA. Both
channels returned valid `1 kHz`, `1 ms`, Vpp, RMS, duty-ratio, and edge-time
values. RF/FR returned approximately half-period and 180-degree results. The
nearly coincident RR/FF items returned `9.9E37` and were correctly marked
invalid. Final identity/status queries succeeded and acquisition remained
active.

Bounded measurement statistics smoke test:

1. Record the current statistics display state and configured count.
2. Start CH1 Vpp statistics with `sample_count=1000`; verify display/count
   readback and no SCPI error.
3. Let the scope acquire normally, then call `read` and inspect current,
   minimum, maximum, average, standard deviation, and accumulated count.
4. Call `reset`, then read again to confirm a fresh bounded snapshot.
5. Call `stop` in a `finally` path and restore the original configured count or
   display state if it differed.
6. Repeat the same sequence over LAN; do not compare the numerical extrema
   across separate time windows as if they were one event.

Example calls:

```powershell
$env:PYTHONPATH='src'
python -c "from scopebench_mcp.tool_handlers import scope_measure_statistics; print(scope_measure_statistics(action='start', channel=1, measurement='vpp', sample_count=1000, serial='YOUR_SCOPE_SERIAL'))"
python -c "from scopebench_mcp.tool_handlers import scope_measure_statistics; print(scope_measure_statistics(action='read', channel=1, measurement='vpp', serial='YOUR_SCOPE_SERIAL'))"
python -c "from scopebench_mcp.tool_handlers import scope_measure_statistics; print(scope_measure_statistics(action='reset', channel=1, measurement='vpp', serial='YOUR_SCOPE_SERIAL'))"
python -c "from scopebench_mcp.tool_handlers import scope_measure_statistics; print(scope_measure_statistics(action='stop', channel=1, measurement='vpp', serial='YOUR_SCOPE_SERIAL'))"
```

Verified on 2026-06-29 against DHO804D firmware `00.01.05` over USB/VISA and
router LAN TCP SCPI port 5555. Baseline statistics state was display OFF with
configured count 1000. CH1 Vpp `start` enabled display and returned count
readback 1000. After one second, USB returned 47 accumulated samples and LAN
returned 35; current, minimum, maximum, average, deviation, and count were all
valid with correct V/count units. Reset passed on both transports and the next
separate read showed fresh accumulation (21 over USB and 9 over LAN). A reset
does not promise a zero count at the next call because acquisition continues
between connections. Mutating actions passed SCPI error-queue checks. Finally,
statistics display was restored OFF, configured count remained 1000, and
acquisition remained active with `TD` readback.

MCP handler autoscale smoke test:

Only run this after the human operator confirms the physical probing and signal
are safe for autoscale. This command changes oscilloscope settings.

```powershell
$env:PYTHONPATH='src'
python -c "from scopebench_mcp.tool_handlers import scope_autoscale; print(scope_autoscale(channel=1, confirm_physical_setup=True, wait_s=5, serial='YOUR_SCOPE_SERIAL'))"
```

The result should include a `status` object with readback channel, timebase,
trigger, and acquisition fields. Treat these settings as an initial display
state, not as final measurement settings.

MCP handler acquisition-control smoke test:

```powershell
$env:PYTHONPATH='src'
python -c "from scopebench_mcp.tool_handlers import scope_control; print(scope_control(action='run', channel=1, wait_s=1, serial='YOUR_SCOPE_SERIAL')); print(scope_control(action='stop', channel=1, wait_s=1, serial='YOUR_SCOPE_SERIAL'))"
```

The `run` result should read back a non-STOP trigger state such as `TD`, `RUN`,
or `AUTO`; the `stop` result should read back `trigger_status: STOP`.

MCP handler cursor smoke tests:

```powershell
$env:PYTHONPATH='src'
python -c "from scopebench_mcp.tool_handlers import scope_cursor_measure; print(scope_cursor_measure(mode='manual', axis='time', source_channel=1, cursor_a=-0.001, cursor_b=0.001, settle_s=0.5, serial='YOUR_SCOPE_SERIAL'))"
python -c "from scopebench_mcp.tool_handlers import scope_cursor_measure; print(scope_cursor_measure(mode='manual', axis='amplitude', source_channel=1, cursor_a=0.05, cursor_b=0.25, settle_s=0.5, serial='YOUR_SCOPE_SERIAL'))"
python -c "from scopebench_mcp.tool_handlers import scope_cursor_measure; print(scope_cursor_measure(mode='track', axis='time', source_channel=1, source_channel_b=2, cursor_a=-0.0004, cursor_b=0.0004, settle_s=0.5, serial='YOUR_SCOPE_SERIAL'))"
```

Choose positions inside the current visible time and voltage ranges. Record the
original cursor mode and source-channel display state first, because track mode
can automatically enable a disabled source. Restore those states after the
test. Keep `settle_s=0.5` on DHO804D unless hardware evidence supports less;
immediate track value/delta queries can return the previous placement even when
the position settings already read back correctly.

MCP handler single-trigger capture smoke test:

```powershell
$env:PYTHONPATH='src'
python -c "from scopebench_mcp.tool_handlers import scope_capture_single; print(scope_capture_single(channel=1, points=1000, trigger_timeout_s=10, poll_interval_s=0.1, run_after_capture=True, captures_dir='captures', capture_name='hardware_smoke_usb_single_ch1', serial='YOUR_SCOPE_SERIAL', screenshot_method='display_png'))"
```

Expected behavior is an active trigger state followed by `STOP`, saved waveform
and screen evidence, then a non-STOP `status_after_restore`. Do not deliberately
force a timeout on hardware unless the operator has approved leaving the scope
stopped. Timeout behavior is covered by fake/no-hardware tests.

Synchronized multi-channel SINGLE smoke requires at least two displayed
channels carrying known related signals. Confirm CH1 and CH2 are both enabled
and visibly stable before running:

```powershell
$env:PYTHONPATH='src'
python -c "from scopebench_mcp.tool_handlers import scope_capture_single; print(scope_capture_single(channels=[1,2], points=1000, trigger_timeout_s=10, poll_interval_s=0.1, run_after_capture=True, captures_dir='captures', capture_name='hardware_smoke_usb_single_ch1_ch2', serial='YOUR_SCOPE_SERIAL', screenshot_method='display_png'))"
```

Expected evidence and readback:

- exactly one SINGLE arm and `triggered: True`
- `event_coherence.stopped_during_all_reads: True`
- ordered CH1 and CH2 entries in `channel_results`
- common `alignment` point count, X increment, and time span
- `metadata.json`, one shared `screen.png`, and `ch1`/`ch2` waveform CSV and
  preview files
- verified non-STOP `status_after_restore`

The waveform transfers occur sequentially after one acquisition is frozen;
they are not separate triggers. Do not run the smoke with a selected channel
hidden, and do not deliberately test failure or timeout paths on hardware.

Verified on 2026-06-28 against DHO804D firmware `00.01.05` over USB/VISA. One
SINGLE arm captured 1000 points from each channel with common `2 us` X
increment and `1.998 ms` span. Trigger status remained STOP after both channel
reads, the shared screenshot and previews were valid, and local threshold
analysis found matching rising indices `[1, 501]` and falling indices
`[251, 751]` for CH1 and CH2. RUN restoration returned `TD`.

MCP handler stopped memory smoke test:

Only run this after the human operator confirms that stopping acquisition is
acceptable. RAW memory waveform reads require STOP state on DHO800.

```powershell
$env:PYTHONPATH='src'
python -c "from scopebench_mcp.tool_handlers import scope_acquire_memory; print(scope_acquire_memory(channel=1, points=10000, captures_dir='captures', capture_name='hardware_smoke_usb_memory_ch1', stop_before_capture=True, serial='YOUR_SCOPE_SERIAL'))"
```

v0.3.0 chunked deep-memory USB smoke, run only after the 10k-point smoke and
operator confirmation:

```powershell
$env:PYTHONPATH='src'
python -c "from scopebench_mcp.tool_handlers import scope_acquire_memory; print(scope_acquire_memory(channel=1, points=250000, max_points=250000, chunk_points=100000, max_duration_s=60, max_capture_bytes=134217728, captures_dir='captures', capture_name='hardware_smoke_usb_chunked_memory_ch1', stop_before_capture=True, serial='YOUR_SCOPE_SERIAL'))"
```

Expected evidence includes `complete: true`, `points: 250000`,
`chunks_completed: 3`, a contiguous chunk index covering `1..250000`, a valid
preview, and trigger status STOP throughout all binary reads. Restore RUN only
after inspecting the capture result. Do not add any USB/VISA read after an
IEEE 488.2 block's declared payload.

Expected memory capture files:

- `captures\hardware_smoke_usb_memory_ch1\metadata.json`
- `captures\hardware_smoke_usb_memory_ch1\waveform.csv`
- `captures\hardware_smoke_usb_memory_ch1\preview.png`

Standalone screenshot smoke test:

On DHO804D firmware `00.01.05`, the USB/VISA binary reader must stop at the
declared PNG payload length. Do not add a terminator read after the block. A
2026-06-28 regression that issued one extra `viRead(1)` caused the scope
application to hang during this smoke test. After the transport fix and scope
reboot, the same `display_png` smoke completed in 3.7 seconds, produced a valid
`1024 x 600` PNG, and was followed by successful `*IDN?` and status queries.

```powershell
$env:PYTHONPATH='src'
python -c "from scopebench_mcp.tool_handlers import scope_screenshot; print(scope_screenshot(captures_dir='captures', capture_name='hardware_smoke_usb_screen_only', serial='YOUR_SCOPE_SERIAL', screenshot_method='display_png'))"
```

Expected screenshot files:

- `captures\hardware_smoke_usb_screen_only\metadata.json`
- `captures\hardware_smoke_usb_screen_only\screen.png`

## LAN TCP SCPI

LAN behavior and the default raw-socket port must be verified against the DHO800 programming guide and real hardware.

Verified DHO804D static direct-Ethernet target:

```json
{
  "transport": "lan",
  "host": "192.168.42.3",
  "port": 5555
}
```

Read-only WebControl discovery smoke test:

```powershell
$env:PYTHONPATH='src'
python -c "from scopebench_mcp.tool_handlers import scope_webcontrol_status; print(scope_webcontrol_status(host='192.168.42.3', web_port=80))"
```

Expected behavior:

- `reachable` is true when the HTTP service answers.
- `vendor_detected` and `webcontrol_detected` reflect bounded HTML evidence.
- `read_only` is true.
- The probe does not open WebSocket ports or send remote-panel input.

Verified on 2026-06-27 against DHO804D firmware `00.01.05`:

```text
http_status: 200
page_title: RIGOL Web Control
body_bytes_read: 3594
body_truncated: false
vendor_detected: true
webcontrol_detected: true
control_page_url: http://192.168.42.3/control.html
```

Read-only WebControl browser capture smoke test:

```powershell
python -m pip install -e ".[webcontrol]"
python -c "from scopebench_mcp.tool_handlers import scope_webcontrol_capture; print(scope_webcontrol_capture(host='192.168.42.3', web_port=80, timeout_ms=30000, settle_ms=1500, browser_channel='msedge', captures_dir='captures', capture_name='hardware_smoke_lan_webcontrol_w2'))"
```

Use `browser_channel="chromium"` after running `playwright install chromium`,
or `msedge` when Microsoft Edge is installed.

Expected files:

- `captures\hardware_smoke_lan_webcontrol_w2\metadata.json`
- `captures\hardware_smoke_lan_webcontrol_w2\remote_panel.png`

Verified on 2026-06-27 after a separately authorized autoset prepared a stable
test waveform:

```text
page_url: http://192.168.42.3/control.html
selector: #pic
width: 1024
height: 600
decoded_packets: 94
keyframes_observed: 12
PNG size: 1024 x 600
```

Two consecutive independent capture sessions also passed, each observing at
least one keyframe before saving. Autoset is test preparation, not part of
`scope_webcontrol_capture`; W2 itself sends no remote-panel input and does not
change trigger or acquisition settings.

Gated WebControl input smoke test:

```powershell
python -c "from scopebench_mcp.tool_handlers import scope_webcontrol_input; print(scope_webcontrol_input(host='192.168.42.3', action='click', x=990, y=80, expected_effect='Open the top-right Display menu', confirm_input=True, timeout_ms=20000, browser_channel='msedge', captures_dir='captures', capture_name='hardware_smoke_lan_webcontrol_w3_click_menu'))"
```

Only run this test after a human confirms remote front-panel input is allowed.
Inspect a current `scope_webcontrol_capture` before choosing coordinates.

Expected evidence files:

- `before_panel.png`
- `after_panel.png`
- `metadata.json`

Verified on 2026-06-27 with DHO804D firmware `00.01.05`:

```text
click (990, 80): opened the Display menu
drag (573, 188) -> (620, 188): waveform brightness 50% -> 66%
drag (622, 188) -> (573, 188): waveform brightness restored to 50%
tap (772, 105): closed the Display menu
canvas: 1024 x 600
post-action keyframe observed: yes, for every action
```

The smoke test restored the temporary brightness change. A final LAN SCPI
status query returned the expected CH1, trigger, timebase, and acquisition
state. Coordinates are specific to the current model, firmware, and visible
menu layout; do not reuse them without inspecting the current panel.

Recommended DHO804D bring-up uses USB/VISA first, because the LAN path may not
be reachable until static settings are applied:

```powershell
$env:PYTHONPATH='src'
python -c "from scopebench_mcp.tool_handlers import scope_configure_lan_static; print(scope_configure_lan_static(ip_address='192.168.42.3', subnet_mask='255.255.255.0', gateway='192.168.42.2', dns='0.0.0.0', confirm_network_change=True, serial='YOUR_SCOPE_SERIAL'))"
```

Expected readback highlights:

```text
lan_status.status: CONNECTED
lan_status.ip_address: 192.168.42.3
lan_status.subnet_mask: 255.255.255.0
lan_status.gateway: 192.168.42.2
```

Before claiming LAN support for a model, verify at least:

- host network path: ARP/neighbor table shows the scope MAC on the intended interface
- `*IDN?`
- `scope_status` equivalent queries
- `scope_acquire_screen` equivalent waveform read
- binary block reads with and without trailing newline terminators
- rapid reconnect behavior with repeated open/query/close cycles

On Windows direct-Ethernet tests, bind probes to the intended Ethernet source
address, for example `ping -S <pc_ethernet_ip> <scope_ip>`. Unbound TCP probes
can be misleading when VPN/proxy/tunnel adapters are active.

Example handler probes after the scope LAN host and port are confirmed:

```powershell
$env:PYTHONPATH='src'
python -c "from scopebench_mcp.tool_handlers import scope_identify; print(scope_identify(transport='lan', host='192.168.42.3', port=5555, serial='YOUR_SCOPE_SERIAL'))"
python -c "from scopebench_mcp.tool_handlers import scope_status; print(scope_status(transport='lan', host='192.168.42.3', port=5555, channel=1, serial='YOUR_SCOPE_SERIAL'))"
python -c "from scopebench_mcp.tool_handlers import scope_acquire_screen; print(scope_acquire_screen(transport='lan', host='192.168.42.3', port=5555, channel=1, points=1000, captures_dir='captures', capture_name='hardware_smoke_lan_ch1', serial='YOUR_SCOPE_SERIAL'))"
python -c "from scopebench_mcp.tool_handlers import scope_screenshot; print(scope_screenshot(transport='lan', host='192.168.42.3', port=5555, capture_name='hardware_smoke_lan_screen_only', serial='YOUR_SCOPE_SERIAL'))"
```

On the verified DHO804D, raw TCP SCPI answered on port `5555`; port `5025`
refused connections.

LAN parity smoke can then exercise the same tool surface already validated over
USB/VISA:

```powershell
$env:PYTHONPATH='src'
python -c "from scopebench_mcp.tool_handlers import scope_measure; print(scope_measure(channel=1, measurements=['frequency', 'period', 'vpp', 'mean', 'rms', 'duty'], transport='lan', host='192.168.42.3', port=5555, serial='YOUR_SCOPE_SERIAL'))"
python -c "from scopebench_mcp.tool_handlers import scope_configure_channel; print(scope_configure_channel(channel=1, enabled=True, coupling='DC', scale_v_per_div=0.05, offset_v=0, probe_ratio=1, transport='lan', host='192.168.42.3', port=5555, serial='YOUR_SCOPE_SERIAL'))"
python -c "from scopebench_mcp.tool_handlers import scope_configure_timebase; print(scope_configure_timebase(channel=1, scale_s_per_div=0.000002, offset_s=0, transport='lan', host='192.168.42.3', port=5555, serial='YOUR_SCOPE_SERIAL'))"
python -c "from scopebench_mcp.tool_handlers import scope_configure_trigger; print(scope_configure_trigger(channel=1, source_channel=1, level_v=0, slope='positive', transport='lan', host='192.168.42.3', port=5555, serial='YOUR_SCOPE_SERIAL'))"
python -c "from scopebench_mcp.tool_handlers import scope_configure_acquisition; print(scope_configure_acquisition(channel=1, acquisition_type='normal', memory_depth='AUTO', transport='lan', host='192.168.42.3', port=5555, serial='YOUR_SCOPE_SERIAL'))"
python -c "from scopebench_mcp.tool_handlers import scope_control; print(scope_control(action='run', channel=1, wait_s=1, transport='lan', host='192.168.42.3', port=5555, serial='YOUR_SCOPE_SERIAL')); print(scope_control(action='stop', channel=1, wait_s=1, transport='lan', host='192.168.42.3', port=5555, serial='YOUR_SCOPE_SERIAL')); print(scope_control(action='run', channel=1, wait_s=1, transport='lan', host='192.168.42.3', port=5555, serial='YOUR_SCOPE_SERIAL'))"
python -c "from scopebench_mcp.tool_handlers import scope_capture_single; print(scope_capture_single(channel=1, points=1000, trigger_timeout_s=10, poll_interval_s=0.1, run_after_capture=True, captures_dir='captures', capture_name='hardware_smoke_lan_single_ch1', transport='lan', host='192.168.42.3', port=5555, serial='YOUR_SCOPE_SERIAL', screenshot_method='display_png'))"
```

Optional LAN stopped-memory smoke test:

```powershell
$env:PYTHONPATH='src'
python -c "from scopebench_mcp.tool_handlers import scope_acquire_memory, scope_control; print(scope_acquire_memory(channel=1, points=5000, captures_dir='captures', capture_name='hardware_smoke_lan_memory_ch1', stop_before_capture=True, transport='lan', host='192.168.42.3', port=5555, serial='YOUR_SCOPE_SERIAL')); print(scope_control(action='run', channel=1, wait_s=1, transport='lan', host='192.168.42.3', port=5555, serial='YOUR_SCOPE_SERIAL'))"
```

After the USB multi-chunk smoke passes, repeat the same 250k-point range over
LAN with `max_points=250000`, `chunk_points=100000`, and
`max_capture_bytes=134217728`. Compare point count, chunk boundaries, X
increment, summary, CSV row count, and preview validity before claiming parity.

Verified on 2026-06-28 against DHO804D firmware `00.01.05`:

- USB/VISA first passed the 10k compatibility capture, then a 250k capture from
  a temporarily configured 1M record.
- Router LAN repeated the same 250k capture through raw TCP SCPI port 5555.
- Both paths produced three contiguous ranges: `1..100000`,
  `100001..200000`, and `200001..250000`.
- Both returned 250000 points, `3.2 ns` X increment, `799.9968 us` span,
  250001 CSV lines, `complete: true`, and a valid local PNG preview.
- USB completed the bounded operation in about 2.30 seconds; LAN completed in
  about 2.28 seconds on the local X1 Pro network.
- Each chunk retained STOP and passed the SCPI error-queue check. No screenshot
  or extra post-payload USB/VISA byte read was performed.
- The original 10k memory depth and RUN acquisition were restored; final
  trigger readback was `TD` on both paths.

The memory smoke test intentionally stops acquisition and should restore RUN
afterward.

The 2026-06-27 DHO804D SINGLE smoke passed over USB/VISA and LAN TCP SCPI.
Both paths observed `WAIT -> STOP`, saved 1000 CH1 points plus valid PNG
evidence, and restored RUN with `TD` readback. The first LAN attempt exposed a
trailing-newline boundary between consecutive waveform and screenshot binary
blocks. Screen waveform and screenshot readers now consume their optional
terminators, and the repeated LAN capture passed without contaminating the
following SCPI query.
