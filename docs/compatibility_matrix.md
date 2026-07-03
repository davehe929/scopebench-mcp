# Compatibility Matrix

| Vendor | Series | Model | Transport | Status | Notes |
| --- | --- | --- | --- | --- | --- |
| RIGOL | DHO800 | DHO804D | USB VISA | Verified manually | `*IDN?`, targeting, status, configuration, acquisition control, bounded single-trigger capture including synchronized multi-channel evidence, manual/track cursor measurement, autoscale, instrument-side measurements, screen waveform capture, stopped memory capture, screenshot, and MCP handler capture report tested. |
| RIGOL | DHO800 | DHO804D | LAN TCP SCPI | Verified manually | Direct static Ethernet and X1 Pro Wi-Fi-to-wired routing work after USB-assisted LAN configuration and `:LAN:APPLy`; raw SCPI is reachable on port `5555`. Configuration, measurement, cursor, screenshot, waveform, and synchronized multi-channel SINGLE evidence are verified. Port `5025` did not accept connections on the tested unit. |
| RIGOL | DHO800 | DHO804D | LAN HTTP WebControl | Input and capture verified | Port `80` discovery, Playwright capture of the `1024 x 600` canvas, click, touch tap, and drag passed with before/after evidence. Read-only capture also passed through the X1 Pro router topology. |
| RIGOL | DHO900 | TBD | USB/LAN | Planned | Likely similar command set; needs hardware verification. |

## Verified DHO804D

```text
Model: RIGOL DHO804D
Serial: YOUR_SCOPE_SERIAL
Firmware: 00.01.05
USB resource: USB0::0x1AB1::0x044D::YOUR_SCOPE_SERIAL::INSTR
```

## Validation Log

### 2026-07-03 - v0.3.1 Qoder And CodeBuddy Consumer Retest

Standalone wheel + Skill bundles were installed into fresh client-specific
environments without repository context. Qoder and CodeBuddy each registered
24 tools and completed formal stdio MCP hardware workflows covering USB
identity, read-only USB-to-LAN bootstrap, one-session-authorized AUTO,
CH1/CH2 measurements near `1.000 kHz` and `2.96 Vpp`, 1000-point evidence,
baseline restoration, and read-only Edge WebControl capture.

Archived evidence contains 10 Qoder files and 6 CodeBuddy files. Every waveform
CSV has 1000 samples plus its header; metadata identifies the expected DHO804D
serial, and both WebControl reports are read-only. Qoder explicitly recorded no
front-panel error; CodeBuddy's report marked the overall run PASS but left its
final operator-observation field pending. The operator confirmed both tests
were OK. Antigravity could not be repeated on v0.3.1, so only its earlier
v0.3.0 pass is claimed.

### 2026-07-02 - v0.3.1 Formal MCP Gate

Validated the `0.3.1` candidate through an official MCP SDK client and a fresh
candidate-wheel stdio server; no handler, driver, or direct SCPI test path was
used. The server registered 24 tools.

Read-only `scope_network_status` opened the known USB target, returned connected
manual LAN configuration at `192.168.42.3/24` with MAC
`YOUR_SCOPE_MAC`, then identified the same DHO804D serial over raw LAN SCPI
port `5555`. It sent no LAN configuration write or apply command.

One session authorization covered the safe low-voltage AUTO workflow. AUTO
produced a plausible 500 mV/div, 200 us/div starting state. CH1 and CH2 each
measured `1.000 kHz` and about `2.964 Vpp`; a 1000-point CH1 waveform plus
preview and screen evidence completed. Baseline channel, timebase, trigger,
acquisition, and active state were restored without errors; CH2 offset differed
by only 4 uV of device quantization.

The formal MCP WebControl capture no longer raised Playwright's Sync
API/asyncio-loop error. The project Chromium channel lacked its matching local
browser revision, so the supported installed Edge channel was used and saved a
read-only `1024 x 600` panel after 50 decoded packets and 10 keyframes. No
WebControl input was sent.

The operator reported no front-panel remote-command execution error or other
instrument error during the consolidated v0.3.1 workflow.

### 2026-06-30 - Windows Codex Fresh-Process Fix Retest

Validated two dogfood fixes through the installed stdio MCP server and
canonical skill, without an internal hardware script. The first control run
used a long-lived MCP process that predated the source edit: a 1000-point
two-channel SINGLE capture passed, while the following 2000-point request
reproduced the front-panel remote-command error. This established that the
client process had to be restarted before testing the edited driver.

A fresh Codex conversation then repeated the corrected behavior twice. In both
runs, a requested 2000-point DHO800 NORMAL capture returned exactly 1000 points
and produced no front-panel error. Each saved CSV contained 1000 samples plus
its header. The second run captured the full 0-to-3 V square wave at
approximately `2.970 Vpp`; the first intentionally retained the original
clipped display settings because its purpose was SCPI-range validation.

Both fresh-process runs also restored channel coupling, probe ratio, scale, and
offset in the same `scope_configure_channel` call as `enabled=false`. The
parameter readback persisted after display-off, no front-panel error appeared,
and the original instrument state was restored. Local evidence directories are
`captures/retest_ch1_requested_2000/` and
`captures/retest2_ch1_requested_2000/`.

### 2026-06-28 - DHO804D X1 Pro Router LAN Smoke Test

Validated the intended wireless bench topology with a Beirui Pgyer X1 Pro:

```text
PC Wi-Fi:        192.168.42.199/24
Router gateway:  192.168.42.1
DHO804D wired:   192.168.42.3/24
DHO804D MAC:     YOUR_SCOPE_MAC
```

The DHO804D static address, mask, gateway, and manual mode were applied through
USB with `:LAN:APPLy`. After a later power-off/power-on, USB readback still
reported the same settings and `CONNECTED`. Source-bound ping returned without
loss, ARP matched the expected instrument MAC, and ports 80 and 5555 accepted
connections from the PC WLAN address. Port 5025 did not accept a connection.

LAN SCPI parity passed for identity/status, independent multi-channel
measurements, two-source timing, temporary vertical/horizontal offsets, manual
cursor readback, and RUN/STOP. All temporary settings were restored, the error
queue was clear, and final trigger status was `TD`.

Binary evidence passed for standalone screenshot, screen waveform plus
screenshot, and synchronized CH1/CH2 SINGLE capture. The multi-channel capture
observed `WAIT -> STOP`, kept STOP through both waveform reads, restored RUN,
and produced identical rising indices `[1, 501]` and falling indices
`[251, 751]` for both channels.

WebControl returned HTTP 200 and the expected RIGOL page. A read-only Microsoft
Edge session decoded 83 video packets and 12 keyframes, then saved a valid
`1024 x 600` remote-panel image. No pointer or touch input was sent. The router
has no WAN mapping for instrument ports 80 or 5555.

### 2026-06-28 - DHO804D USB Synchronized Multi-Channel SINGLE Smoke Test

Validated `scope_capture_single(channels=[1, 2])` over USB/VISA with both
channels displaying the same stable probe-compensation square wave. A protected
exact-length screenshot precheck confirmed both channels were enabled and the
scope was actively triggering before the mutating test.

The capture sent one SINGLE arm, accepted a stable immediate STOP after the
bounded confirmation window, and read CH1 then CH2 while trigger status
remained STOP after each binary waveform transfer. Both channels returned 1000
points with a common `2 us` X increment and `1.998 ms` time span. The evidence
package contained one metadata index and screen image plus separate CH1/CH2 CSV
and preview files.

Local evidence checks found identical threshold-transition indices:

```text
CH1 rising:  [1, 501]    falling: [251, 751]
CH2 rising:  [1, 501]    falling: [251, 751]
```

The shared screenshot and both previews showed the expected aligned square
waves. `run_after_capture=True` restored acquisition, with final trigger status
`TD`. Router LAN parity later passed as recorded above.

### 2026-06-28 - DHO804D USB Multi-Channel Measurement Smoke Test

Validated the multi-channel measurement tools over USB/VISA with CH1 and CH2
connected to the same probe-compensation square wave. A protected exact-length
`display_png` screenshot confirmed two enabled, stable, nearly coincident
traces before the text queries.

Independent channel results were valid on both channels:

- frequency `1 kHz`, period `1 ms`, and duty ratio `0.5`
- CH1 Vpp/RMS approximately `0.30924 V` / `0.21011 V`
- CH2 Vpp/RMS approximately `0.31583 V` / `0.21109 V`
- reported rise/fall time `4.2857 us` on both channels

Two-source timing results for CH1 as A and CH2 as B:

- RF delay `-499.29 us`, FR delay `+499.29 us`
- RF phase `-179.74 deg`, FR phase `+179.74 deg`
- RR/FF delay and phase returned the DHO sentinel `9.9E37` for the nearly
  coincident same-edge signals and were correctly reported as `valid: false`

All eight documented timing commands were accepted. Final `*IDN?` and status
queries succeeded, with trigger status still `TD`. The read-only measurement
tools did not change instrument settings. Router LAN parity later passed as
recorded above.

### 2026-06-28 - DHO804D USB Absolute Position Control Smoke Test

Validated the existing absolute position controls over USB/VISA with
structured requested/actual readback:

- CH1 vertical at `0.1 V/div`: requested `-0.2 V`, `+0.2 V`, and `0 V`; all
  three `:CHANnel1:OFFSet?` values were valid and matched
- main timebase at `1 ms/div`: requested `-2 ms`, `+2 ms`, and `0 s`; all three
  `:TIMebase:MAIN:OFFSet?` values were valid and matched
- each configuration batch completed with an empty SCPI error queue

The original state was restored afterward: CH1 `50 mV/div`, approximately
`-149.217 mV` offset, main timebase `200 us/div`, zero horizontal offset, and
trigger status `TD`. Router LAN parity later passed as recorded above.

### 2026-06-28 - USB Screenshot Terminator Regression

During cursor hardware validation, manual CH1 time cursor commands completed
successfully with `-1 ms`, `+1 ms`, `delta_x=2 ms`, and
`inverse_delta_x=500 Hz`. A subsequent standalone USB screenshot timed out and
the instrument application became unresponsive.

The failure was traced to a transport regression from the earlier LAN
binary-block fix: screenshot, screen-waveform, and memory callers requested
`read_binary_block(consume_terminator=True)`, causing `VisaTransport` to issue
one extra `viRead(1)` after the declared payload. That is unsafe on the tested
DHO804D firmware and was unrelated to the successful cursor SCPI commands.

The corrected boundary is:

- driver operations request exact binary payloads without terminator reads
- `VisaTransport` never reads past the declared payload, even if a caller asks
  to consume a terminator
- `TCPTransport` drains optional `LF`/`CRLF` inside its own bounded socket logic
- regression tests verify a TCP query remains aligned after a block and VISA
  performs no extra read

After rebooting the scope, the corrected `display_png` path completed in 3.7
seconds, produced a valid `1024 x 600` track-cursor screenshot, and left the
instrument responsive to `*IDN?`, cursor, and trigger-status queries.

### 2026-06-28 - DHO804D USB Cursor Measurement Smoke Test

Validated `scope_cursor_measure` over USB/VISA:

- manual time, CH1: A/B `-1 ms` and `+1 ms`, `delta_x=2 ms`,
  `inverse_delta_x=500 Hz`
- manual amplitude, CH1: A/B `50 mV` and `250 mV`, `delta_y=200 mV`
- track time, CH1/CH2: positions `-400 us` and `+400 us`, final
  `delta_x=800 us`, `inverse_delta_x=1.25 kHz`

The first track call queried calculations immediately after writing positions
and received the previous `AXValue`, `BXValue`, and deltas. A valid screenshot
and later pure queries showed the final values. The tool now waits for bounded
`settle_s` (default 0.5 seconds) before readback; the repeated hardware call
returned the final values on its first response.

Track source selection automatically enabled CH2 as documented. Test cleanup
restored cursor mode `OFF` and CH2 display `0`. Final `*IDN?` returned the
expected DHO804D identity, trigger status was `TD`, and both error-queue checks
were empty. Manual time cursor parity later passed through the X1 Pro router
LAN path.

### 2026-06-27 - DHO804D USB/LAN Single-Trigger Capture Smoke Test

Validated `scope_capture_single` against the same DHO804D over USB/VISA and
raw LAN TCP SCPI. Both transports reported `SING` sweep mode and observed:

```text
WAIT -> STOP
triggered: true
timed_out: false
points: 1000
run_after_capture: true
status_after_restore.trigger_status: TD
```

Each successful run saved `metadata.json`, `waveform.csv`, `preview.png`, and
a valid `1024 x 600` `screen.png`. USB measured approximately `0.3038 Vpp`; LAN
measured approximately `0.3021 Vpp` on the same CH1 square wave.

The first LAN run exposed a stream-boundary bug: the preceding screen-waveform
block left its newline in the TCP stream, so screenshot parsing began with
`\n#` and later SCPI reads received image bytes. `TCPTransport` now drains its
optional socket terminator and tolerates leading CR/LF; driver calls remain
transport-independent and request exact payloads. The repeated LAN run
completed with clean RUN readback.

### 2026-06-27 - DHO804D LAN WebControl W1 Smoke Test

Validated the read-only `scope_webcontrol_status` handler against the configured
DHO804D LAN target:

```text
host: 192.168.42.3
web_port: 80
HTTP status: 200 OK
content type: text/html
body bytes read: 3594
body truncated: false
page title: RIGOL Web Control
control page URL: http://192.168.42.3/control.html
```

Detected evidence:

- RIGOL marker
- WebControl marker
- `control.html` link

The probe performed only a bounded `HTTP GET /`. It did not open WebSocket
channels or send pointer/touch input. This validation covers W1 discovery only;
it does not claim browser-panel viewing or automated remote control.

### 2026-06-27 - DHO804D LAN WebControl W2 Smoke Test

Validated `scope_webcontrol_capture` with headless Microsoft Edge against the
instrument-provided `control.html` page.

Observed result after a separately authorized autoset prepared a stable waveform:

```text
page_url: http://192.168.42.3/control.html
selector: #pic
canvas: 1024 x 600
decoded_packets: 94
keyframes_observed: 12
remote_panel.png: valid 1024 x 600 PNG with stable triggered waveform
```

The DHO804D firmware emitted H.264 NAL headers such as `0x25`, so IDR
detection uses the standard low-five-bit NAL type
(`header & 0x1f == 5`) rather than comparing the entire byte with `0x65`.

Two consecutive independent browser capture sessions passed. Browser contexts
and browsers were closed after each call. W2 sent no pointer/touch input and did
not run autoset or change oscilloscope settings; autoset was a separate smoke
test preparation step.

### 2026-06-27 - DHO804D LAN WebControl W3 Smoke Test

Validated `scope_webcontrol_input` with headless Microsoft Edge and explicit
human confirmation. Every action used panel pixel coordinates and saved
before/after PNG evidence plus metadata.

Verified actions:

- mouse `click` at `(990, 80)` opened the Display menu
- mouse `drag` moved the waveform-brightness slider from 50% to 66%
- a second drag restored waveform brightness to 50%
- touchscreen `tap` at `(772, 105)` closed the Display menu

Each session observed at least one H.264 keyframe before input and a new
keyframe afterward. A final read-only LAN SCPI status query confirmed the
expected acquisition, trigger, timebase, and CH1 settings remained in place.
The brightness restoration was also confirmed visually at 50% before closing
the menu.

### 2026-06-26 - DHO804D USB/VISA Smoke Test

Validated after the transport/driver refactor on branch `feature/driver-transport-split`.

Commands passed:

- `rigol_dho804d_visa.py list`
- `rigol_dho804d_visa.py idn`
- `rigol_dho804d_visa.py status --channel 1`
- `rigol_dho804d_visa.py read-screen --channel 1 --points 1000`
- `scope_acquire_screen(channel=1, points=1000)` through the pure Python MCP handler path

Observed identity:

```text
RIGOL TECHNOLOGIES,DHO804D,YOUR_SCOPE_SERIAL,00.01.05
```

Observed capture evidence:

- `metadata.json`
- `waveform.csv`
- `preview.png`

Observed waveform summary from handler path:

```text
points: 1000
x_increment_s: 2e-06
time_span_s: 0.001998
min_v: about -0.00512
max_v: about 0.29697
vpp_v: about 0.30209
mean_v: about 0.14605
```

### 2026-06-26 - DHO804D USB/VISA Screenshot Probes

Validated direct screenshot commands over USB/VISA after discovering that binary block reads must not consume an extra trailing byte by default.

Successful commands:

- `:SAVE:IMAGe:FORMat PNG` followed by `:SAVE:IMAGe:DATA?`
- `:DISPlay:DATA? PNG`
- `:DISPlay:DATA?`

Both returned valid PNG image payloads with 1024 x 600 screen captures when the host read exactly the advertised IEEE 488.2 binary block payload length.

Default project behavior:

- Use `:DISPlay:DATA? PNG` first because it is a stateless display read and does not change the user's save-image format setting.
- Use `:DISPlay:DATA?` and then `:SAVE:IMAGe:FORMat PNG` plus `:SAVE:IMAGe:DATA?` as fallbacks.

Important note:

Earlier tests that attempted to read one extra byte after the PNG payload caused the DHO804D `RIGOL_SCOPE` application to crash/restart. This is treated as a host-side binary block reader bug in `scopebench-mcp`, with a possible instrument-side robustness issue. The transport now defaults to exact-length payload reads.

### 2026-06-26 - DHO804D USB/VISA MCP Screenshot Smoke Test

Validated the current `scope_acquire_screen` MCP handler path with:

```text
channel=1
points=1000
include_screenshot=true
screenshot_method=display_png
```

Observed files:

- `captures\hardware_smoke_usb_ch1_display_png_2\metadata.json`
- `captures\hardware_smoke_usb_ch1_display_png_2\waveform.csv`
- `captures\hardware_smoke_usb_ch1_display_png_2\preview.png`
- `captures\hardware_smoke_usb_ch1_display_png_2\screen.png`

Observed `screen.png`:

```text
size: 79154 bytes
header: 89504e470d0a1a0a
format: PNG
```

The instrument responded to `*IDN?` before and after the screenshot capture.

Observed waveform summary from the handler path:

```text
points: 1000
min_v: about -0.00683
max_v: about 0.29697
vpp_v: about 0.30379
mean_v: about 0.14565
```

### 2026-06-26 - DHO804D USB/VISA Task 1-3 Smoke Tests

Validated connection targeting, configuration tools, and standalone screenshot on the DHO804D.

Connection targeting passed:

- `rigol_dho804d_visa.py list`
- `rigol_dho804d_visa.py idn`
- `rigol_dho804d_visa.py --resource USB0::0x1AB1::0x044D::YOUR_SCOPE_SERIAL::INSTR --serial YOUR_SCOPE_SERIAL idn`
- `scope_list()`
- `scope_identify()`
- `scope_identify(resource="USB0::0x1AB1::0x044D::YOUR_SCOPE_SERIAL::INSTR")`
- `scope_identify(serial="YOUR_SCOPE_SERIAL")`

Observed identity:

```text
RIGOL TECHNOLOGIES,DHO804D,YOUR_SCOPE_SERIAL,00.01.05
```

Configuration tools passed over USB/VISA:

- `scope_configure_channel(channel=1, enabled=True, coupling="DC", scale_v_per_div=0.1, offset_v=0, probe_ratio=10, serial="YOUR_SCOPE_SERIAL")`
- `scope_configure_timebase(scale_s_per_div=0.001, offset_s=0, serial="YOUR_SCOPE_SERIAL")`
- `scope_configure_trigger(source_channel=1, level_v=0.14, slope="positive", serial="YOUR_SCOPE_SERIAL")`
- `scope_configure_acquisition(acquisition_type="normal", memory_depth="AUTO", serial="YOUR_SCOPE_SERIAL")`

Hardware note:

- On DHO804D firmware `00.01.05`, write probe ratio before channel scale. Writing `:CHANnel1:PROBe 10` after `:CHANnel1:SCALe 0.1` changed the effective scale readback to `1.000000E+00`; writing probe first then scale produced `channel_scale: 1.000000E-01`.

Screenshot tools passed over USB/VISA:

- `scope_acquire_screen(channel=1, points=1000, screenshot_method="display_png", serial="YOUR_SCOPE_SERIAL")`
- `scope_screenshot(screenshot_method="display_png", serial="YOUR_SCOPE_SERIAL")`

Observed files:

- `captures\hardware_smoke_usb_task3_acquire\metadata.json`
- `captures\hardware_smoke_usb_task3_acquire\waveform.csv`
- `captures\hardware_smoke_usb_task3_acquire\preview.png`
- `captures\hardware_smoke_usb_task3_acquire\screen.png`
- `captures\hardware_smoke_usb_task3_screen_only\metadata.json`
- `captures\hardware_smoke_usb_task3_screen_only\screen.png`

Observed image sizes:

```text
captures\hardware_smoke_usb_task3_acquire\screen.png: 84911 bytes
captures\hardware_smoke_usb_task3_acquire\preview.png: 6641 bytes
captures\hardware_smoke_usb_task3_screen_only\screen.png: 80543 bytes
```

The instrument responded to `*IDN?` after screenshot capture.

### 2026-06-26 - DHO804D LAN Task 4 Probe

Initial physical LAN setup:

```text
Scope IP: 192.168.10.3
PC Ethernet IP: 192.168.10.2/24
Gateway on scope: 192.168.10.2
Scope LAN status: CONNECTED
Scope MAC: YOUR_SCOPE_MAC
```

Observed behavior:

- ICMP ping did not produce reliable replies.
- `Test-NetConnection 192.168.10.3 -Port 5555` initially reported TCP connect success, but later bound-socket checks showed those connects were not proof of scope reachability.
- The host had an active tunnel interface (`mihomo Meta Tunnel`) with source address `198.18.0.1`; unbound TCP probes could follow that route and create false positives.
- When socket probes were bound to the PC Ethernet source address, ports `80`, `8080`, `111`, `5025`, and `5555` timed out.
- Current NI/Ultra Sigma VISA resource discovery still listed only the USB resource.
- LAN VISA attempts failed for:
  - `TCPIP::192.168.10.3::INSTR`
  - `TCPIP0::192.168.10.3::INSTR`
  - `TCPIP0::192.168.10.3::inst0::INSTR`
  - `TCPIP0::192.168.10.3::5555::SOCKET`
  - `TCPIP0::192.168.10.3::5025::SOCKET`

Follow-up isolated-subnet setup:

```text
Scope IP: 192.168.42.3
PC Ethernet IP: 192.168.42.2/24
Gateway on scope: 192.168.42.2
Scope LAN status via front panel and USB SCPI: CONNECTED
Scope MAC shown on front panel: YOUR_SCOPE_MAC
```

Observed behavior on the isolated subnet:

- USB/VISA queries confirmed the scope-reported LAN status and IP settings.
- Bound ping from `192.168.42.2` to `192.168.42.3` failed.
- The Windows neighbor table showed `192.168.42.3` as unreachable with MAC `00-00-00-00-00-00`, not the scope MAC.
- Bound TCP probes to likely LAN control ports timed out.
- Rebooting the scope cleared some LAN settings, so static IP persistence needs its own validation before claiming LAN stability.

Current conclusion:

This test did not prove LAN support. The later 2026-06-27 test below showed
that the missing step was applying the LAN configuration through SCPI with
`:LAN:APPLy`, then validating the path with source-bound probes.

### 2026-06-27 - DHO804D LAN TCP SCPI Smoke Test

Validated direct PC-to-scope Ethernet after USB-assisted LAN configuration.

Setup:

```text
Scope USB resource: USB0::0x1AB1::0x044D::YOUR_SCOPE_SERIAL::INSTR
Scope LAN IP: 192.168.42.3
PC Ethernet IP: 192.168.42.2/24
Scope gateway: 192.168.42.2
Scope MAC: YOUR_SCOPE_MAC
Raw SCPI port: 5555
```

USB/VISA LAN configuration sequence:

```text
:LAN:DHCP OFF
:LAN:AUToip OFF
:LAN:MANual ON
:LAN:IPADdress 192.168.42.3
:LAN:SMASk 255.255.255.0
:LAN:GATeway 192.168.42.2
:LAN:DNS 0.0.0.0
:LAN:APPLy
```

Observed USB/VISA readback after apply:

```text
:LAN:STATus? => CONNECTED
:LAN:IPADdress? => 192.168.42.3
:LAN:SMASk? => 255.255.255.0
:LAN:GATeway? => 192.168.42.2
:SYSTem:ERRor? => 0,"No error"
```

Network and protocol validation:

- Windows Ethernet link was up at 100 Mbps.
- PC Ethernet address `192.168.42.2` was `Preferred`.
- Source-bound ping from `192.168.42.2` to `192.168.42.3` returned 2/2 replies with about 1 ms latency.
- Source-bound TCP probes connected to ports `80`, `8080`, `111`, and `5555`.
- Port `5025` refused connections.
- Raw TCP SCPI on `192.168.42.3:5555` returned:

```text
*IDN? => RIGOL TECHNOLOGIES,DHO804D,YOUR_SCOPE_SERIAL,00.01.05
:SYSTem:ERRor? => 0,"No error"
```

MCP handler LAN smoke tests passed:

```text
scope_configure_lan_static(ip_address="192.168.42.3", subnet_mask="255.255.255.0", gateway="192.168.42.2", dns="0.0.0.0", confirm_network_change=True, serial="YOUR_SCOPE_SERIAL")
scope_identify(transport="lan", host="192.168.42.3", port=5555, serial="YOUR_SCOPE_SERIAL")
scope_status(transport="lan", host="192.168.42.3", port=5555, channel=1, serial="YOUR_SCOPE_SERIAL")
```

Important notes:

- Unbound `Test-NetConnection` results can be false positives when the host has
  an active tunnel adapter. Treat source-bound ping/TCP probes or ARP/MAC
  evidence as authoritative.
- Do not assume front-panel IP display alone means the LAN service has applied
  the address. For DHO804D bring-up, use USB/VISA to write the static LAN
  settings, send `:LAN:APPLy`, read back `:LAN:*?` fields, then test LAN.

### 2026-06-27 - DHO804D LAN MCP Parity Smoke Test

Validated that the implemented MCP tools used over USB/VISA also work over the
verified DHO804D LAN raw TCP SCPI path.

Target:

```text
transport: lan
host: 192.168.42.3
port: 5555
serial: YOUR_SCOPE_SERIAL
```

Small command tools passed:

- `scope_status(channel=1, transport="lan", host="192.168.42.3", port=5555, serial="YOUR_SCOPE_SERIAL")`
- `scope_measure(channel=1, measurements=["frequency", "period", "vpp", "mean", "rms", "duty"], transport="lan", host="192.168.42.3", port=5555, serial="YOUR_SCOPE_SERIAL")`
- `scope_configure_channel(channel=1, enabled=True, coupling="DC", scale_v_per_div=0.05, offset_v=0, probe_ratio=1, transport="lan", host="192.168.42.3", port=5555, serial="YOUR_SCOPE_SERIAL")`
- `scope_configure_timebase(channel=1, scale_s_per_div=0.000002, offset_s=0, transport="lan", host="192.168.42.3", port=5555, serial="YOUR_SCOPE_SERIAL")`
- `scope_configure_trigger(channel=1, source_channel=1, level_v=0, slope="positive", transport="lan", host="192.168.42.3", port=5555, serial="YOUR_SCOPE_SERIAL")`
- `scope_configure_acquisition(channel=1, acquisition_type="normal", memory_depth="AUTO", transport="lan", host="192.168.42.3", port=5555, serial="YOUR_SCOPE_SERIAL")`
- `scope_control(action="run" | "stop", channel=1, wait_s=1, transport="lan", host="192.168.42.3", port=5555, serial="YOUR_SCOPE_SERIAL")`

Binary block tools passed:

- `scope_screenshot(..., transport="lan", screenshot_method="display_png")`
- `scope_acquire_screen(channel=1, points=1000, transport="lan", screenshot_method="display_png")`
- `scope_acquire_memory(channel=1, points=5000, stop_before_capture=True, transport="lan")`

Observed LAN capture files:

```text
captures\hardware_smoke_lan_screen_only\metadata.json
captures\hardware_smoke_lan_screen_only\screen.png
captures\hardware_smoke_lan_ch1\metadata.json
captures\hardware_smoke_lan_ch1\waveform.csv
captures\hardware_smoke_lan_ch1\preview.png
captures\hardware_smoke_lan_ch1\screen.png
captures\hardware_smoke_lan_memory_ch1\metadata.json
captures\hardware_smoke_lan_memory_ch1\waveform.csv
captures\hardware_smoke_lan_memory_ch1\preview.png
```

Observed measurement behavior:

- `vpp`, `mean`, and `rms` returned valid values for the current bench state.
- `frequency`, `period`, and `duty` returned DHO sentinel values
  `9.9000E+37` and were correctly reported as `valid: false`.

Implementation note:

- The first LAN RAW memory attempt exposed a TCP binary-block terminator issue:
  after `:WAVeform:DATA?`, the DHO804D can leave a trailing newline before the
  next text query. `TCPTransport` now drains optional socket framing after the
  exact payload before `read_memory_waveform` checks `:SYSTem:ERRor?`. The
  retry passed, and the scope was restored to RUN. USB/VISA must not perform
  the corresponding extra read.

### 2026-06-26 - DHO804D USB/VISA MCP Measurement Smoke Test

Validated the current `scope_measure` MCP handler path over USB/VISA with serial
targeting:

```text
scope_measure(
  channel=1,
  measurements=[
    "frequency",
    "period",
    "vpp",
    "vmax",
    "vmin",
    "mean",
    "rms",
    "duty",
    "negative_duty",
    "rise_time",
    "fall_time",
  ],
  serial="YOUR_SCOPE_SERIAL",
)
```

Observed identity:

```text
RIGOL TECHNOLOGIES,DHO804D,YOUR_SCOPE_SERIAL,00.01.05
```

Observed measurement behavior:

- The DHO804D accepted all queried `:MEASure:ITEM? <item>,CHANnel1` commands.
- With the current bench signal state, the instrument returned `9.9000E+37`
  for each requested measurement.
- `scope_measure` correctly returned those sentinel values with `valid: false`.
- `:SYSTem:ERRor?` returned `0,"No error"` after the measurement smoke test.
- The instrument responded to `*IDN?` after the measurement smoke test.

### 2026-06-26 - DHO804D USB/VISA MCP Autoscale Smoke Test

Validated the current `scope_autoscale` MCP handler path over USB/VISA with
serial targeting after explicit human confirmation that the physical setup was
ready for autoscale:

```text
scope_autoscale(
  channel=1,
  confirm_physical_setup=True,
  wait_s=5,
  serial="YOUR_SCOPE_SERIAL",
)
```

SCPI command note:

- An earlier hardware smoke attempt sent `:AUToscale` and the DHO804D returned
  `-100,"Command err"`, which also appeared on the instrument display as a
  remote command error.
- The DHO800 Programming Guide documents `:AUToset` as the waveform automatic
  setup command.
- `:SYSTem:AUToscale` only enables/disables the AUTO feature; it is not the
  command that executes autoscale.

Corrected command behavior:

- `scope_autoscale` now sends `:AUToset`.
- The corrected smoke test returned readback status successfully.
- `:SYSTem:ERRor?` returned `0,"No error"` after the corrected smoke test.
- The instrument responded to `*IDN?` after the corrected smoke test.

Observed readback highlights:

```text
trigger_status: TD
trigger_mode: EDGE
trigger_source: CHAN1
trigger_level: 1.488351E-1
time_scale: 2.000000E-4
channel_scale: 5.000000E-02
channel_offset: -1.488351E-01
```

### 2026-06-26 - DHO804D USB/VISA MCP Stopped Memory Smoke Test

Validated the current `scope_acquire_memory` MCP handler path over USB/VISA
with serial targeting after explicit human confirmation that stopping
acquisition was acceptable:

```text
scope_acquire_memory(
  channel=1,
  points=10000,
  stop_before_capture=True,
  serial="YOUR_SCOPE_SERIAL",
)
```

Observed identity:

```text
RIGOL TECHNOLOGIES,DHO804D,YOUR_SCOPE_SERIAL,00.01.05
```

Observed capture behavior:

- The tool explicitly stopped acquisition, then used DHO800 RAW waveform mode.
- The capture returned 10000 points from CH1.
- `:SYSTem:ERRor?` returned `0,"No error"` after the memory smoke test.
- The instrument responded to `*IDN?` after the memory smoke test.
- The generated capture files remained under ignored `captures/` output.

Observed files:

```text
captures\hardware_smoke_usb_memory_ch1\metadata.json
captures\hardware_smoke_usb_memory_ch1\waveform.csv
captures\hardware_smoke_usb_memory_ch1\preview.png
```

Observed waveform summary:

```text
points: 10000
x_increment_s: 4e-07
time_span_s: 0.0039996
min_v: about -0.0034134
max_v: about 0.2986725
vpp_v: about 0.3020859
mean_v: about 0.1473717
```

### 2026-06-26 - DHO804D USB/VISA MCP Acquisition Control Smoke Test

Validated the current `scope_control` MCP handler path over USB/VISA with
serial targeting:

```text
scope_control(action="run", channel=1, serial="YOUR_SCOPE_SERIAL")
scope_control(action="stop", channel=1, serial="YOUR_SCOPE_SERIAL")
```

Observed behavior:

- `action="run"` sent `:RUN` and returned readback status with
  `trigger_status: TD` in the current bench state.
- `action="stop"` sent `:STOP` and returned readback status with
  `trigger_status: STOP`.
- An immediate status query after `:RUN` can briefly return the previous
  `STOP` state. A delayed readback about 5 seconds later returned
  `trigger_status: TD`, matching the front-panel RUN indication. The tool now
  supports a short `wait_s` delay before readback.
- `:SYSTem:ERRor?` returned `0,"No error"` after the smoke test.
- The instrument responded to `*IDN?` after the smoke test.

### 2026-06-28 - DHO804D Chunked Deep-Memory USB/LAN Parity

Validated the v0.3.0 chunked `scope_acquire_memory` path against DHO804D serial
`YOUR_SCOPE_SERIAL`, firmware `00.01.05`, over both USB/VISA and router LAN TCP
SCPI port 5555.

The scope was temporarily changed from its original 10k record depth to 1M,
allowed to acquire, and then stopped for a 250k-point CH1 RAW read. Both
transports returned the same structural evidence:

```text
available_points: 1000000
points: 250000
chunks_completed: 3
chunk ranges: 1..100000, 100001..200000, 200001..250000
x_increment_s: 3.2e-09
time_span_s: 0.0007999968
CSV lines: 250001
metadata complete: true
preview PNG: valid
```

USB completed in about 2.30 seconds and LAN in about 2.28 seconds. Every chunk
verified STOP before and after the binary transfer and checked the SCPI error
queue. The tests did not request a screenshot and USB/VISA never read beyond a
binary block's declared payload. The original 10k depth and RUN state were
restored; final trigger readback was `TD`.

This validates the 250k three-chunk workflow on the tested model and
transports. The public hard cap remains 1M points; larger captures are not yet
claimed as verified.

### 2026-06-29 - DHO804D Statistical Measurement USB/LAN Parity

Validated `scope_measure_statistics` with CH1 Vpp against DHO804D serial
`YOUR_SCOPE_SERIAL`, firmware `00.01.05`, over USB/VISA and router LAN TCP SCPI
port 5555.

- Baseline statistics display was OFF and configured `COUNt` was 1000.
- `start` enabled statistics, opened VPP on CH1, reset global history, and
  returned immediately with display/count readback.
- A later `read` returned valid current, minimum, maximum, average, standard
  deviation, and accumulated `CNT` fields with correct units.
- USB accumulated 47 samples in the first window; LAN accumulated 35. These
  were separate time windows and are not compared as one event.
- Global `reset` succeeded. The next separate read returned 21 samples over USB
  and 9 over LAN because acquisition continued between calls; zero is not a
  required post-reset readback.
- `stop` restored statistics display OFF on both transports, configured count
  remained 1000, and acquisition remained active with final `TD` readback.
- Start/reset/stop passed SCPI error-queue checks.

The statistics state is instrument-global. Concurrent front-panel or remote
clients can reconfigure or reset it between calls.

### 2026-06-29 - DHO804D Pulse-Width Trigger USB/LAN Parity

Validated the D3a `scope_configure_pulse_trigger` path against DHO804D serial
`YOUR_SCOPE_SERIAL`, firmware `00.01.05`.

USB/VISA passed all documented DHO800 pulse-width conditions:

```text
greater_than: positive, lower 3 us, readback GRE
less_than:    negative, upper 5 us, readback LESS
between:      positive, lower 2 us, upper 5 us, readback GLES
source:       CHAN1
level:        0.148547 V
mode:         PULS
```

Router LAN TCP SCPI port `5555` repeated representative positive
`greater_than 3 us` configuration with matching semantic and raw readback.
The instrument answered `*IDN?` after both paths. The original edge trigger
source, slope, and level were restored through USB, acquisition returned to
active `TD`, and final USB/LAN status matched. D3a transferred no binary data;
SINGLE evidence composition remains a separate D3b validation.

### 2026-06-29 - DHO804D Pulse-Width SINGLE USB/LAN Parity

Validated `scope_capture_pulse` on a low-voltage CH1 square wave measured as
`1 kHz`, `1 ms` period, `50%` positive duty, and about `0.307 Vpp`.

USB/VISA and router LAN TCP SCPI port `5555` both configured positive
`greater_than 250 us` at `0.148835 V`, read back `PULS/CHAN1/POS/GRE`, and
observed `WAIT -> STOP`. Each path saved:

```text
points: 1000
x_increment_s: 2e-6
time_span_s: 0.001998
waveform CSV: valid
preview PNG: valid
scope screenshot: valid 1024 x 600
operation type: pulse_width_single_capture
```

The separate captures showed the same stable square-wave event. USB returned
about `0.3072 Vpp`; LAN returned about `0.3021 Vpp`. Both restored active `TD`
when `run_after_capture=True`, while intentionally retaining pulse trigger.

A USB `greater_than 10 s` case exercised the timeout path: it observed WAIT,
timed out after `0.5 s`, sent STOP, returned no evidence files, and transferred
no waveform or screenshot block. The scope answered `*IDN?` after binary
captures. Final cleanup restored the original edge trigger and active `TD`;
USB and LAN status matched.

### 2026-06-29 - DHO804D Pulse SINGLE Same-Event Memory Parity

Validated optional `memory_points` on `scope_capture_pulse` over USB/VISA and
router LAN TCP SCPI port `5555`.

At the original 10k record depth, each transport captured one positive
`greater_than 250 us` SINGLE event and saved:

```text
screen points: 1000
screen x increment: 2 us
memory points: 10000
memory chunks: 1
memory x increment: 400 ns
memory span: 3.9996 ms
memory CSV lines: 10001
screen screenshot: valid 1024 x 600 PNG
screen/memory event ID: matching
```

Both screenshots visibly showed stable CH1/CH2 square waves and STOP. The RAW
memory evidence intentionally used only trigger-source CH1. USB memory summary
was about `0.3038 Vpp`; LAN was about `0.3021 Vpp` in a separate event.

The scope was then temporarily configured to 1M depth. USB and LAN each saved
250k source-channel RAW points from one pulse-triggered event:

```text
available points: 1000000
chunks: 1..100000, 100001..200000, 200001..250000
memory x increment: 3.2 ns
memory span: 799.9968 us
memory CSV lines: 250001
metadata complete: true
preview PNG: valid
single arm count: 1
same-event ID: matching
```

USB memory writing took about `1.50 s`; LAN took about `1.77 s`. Both summaries
were about `0.3072 Vpp`. Some captures explicitly observed `WAIT -> STOP`; fast
events that reached a stable immediate STOP used the existing confirmation
path. Every memory chunk retained STOP and passed its SCPI error check.

All captures restored active `TD` only after requested evidence completed, and
the instrument answered `*IDN?` after binary transfers. Final cleanup restored
EDGE trigger, 10k depth, and active acquisition; USB and LAN status matched.
The public hard cap remains 1M points.
