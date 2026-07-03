# scopebench-mcp v0.2.0

`scopebench-mcp` v0.2.0 expands the verified RIGOL DHO804D support from the USB/LAN
MVP into multi-channel observation, synchronized event evidence, and optional
LAN WebControl.

## Highlights

- Read concise measurements from multiple analog channels while preserving the
  original single-channel response.
- Read DHO800 RR/RF/FR/FF delay and phase measurements between two channels.
- Configure manual or track cursors and return structured position and delta
  readback.
- Return requested and actual readback for absolute vertical and horizontal
  position changes.
- Capture selected channels from one frozen SINGLE acquisition. The tool arms
  once, verifies STOP after every sequential waveform transfer, and writes one
  event index with per-channel CSV and preview files.
- Discover, view, and deliberately operate the DHO804D LAN WebControl panel
  through bounded Playwright tools. Pointer input remains confirmation-gated
  and saves before/after evidence.

## Transport And Evidence Reliability

- USB/VISA binary readers stop exactly at the IEEE 488.2 advertised payload.
  This avoids an extra read that can hang DHO804D firmware `00.01.05` after a
  screenshot.
- Raw TCP consumes optional CR/LF framing inside the transport so consecutive
  waveform, screenshot, and text transactions remain aligned.
- Large waveform arrays remain in capture files rather than MCP responses.
- Multi-channel SINGLE metadata records read order, STOP checks, common
  horizontal sampling, trigger transitions, and optional RUN restoration.

## Hardware Validation

Validated instrument:

```text
RIGOL TECHNOLOGIES,DHO804D,YOUR_SCOPE_SERIAL,00.01.05
USB0::0x1AB1::0x044D::YOUR_SCOPE_SERIAL::INSTR
```

Verified paths:

- Windows USB VISA / USBTMC
- raw LAN TCP SCPI at manual host/port, using port `5555`
- LAN HTTP WebControl at port `80`
- direct static Ethernet
- Beirui Pgyer X1 Pro topology with the PC on Wi-Fi and the scope on wired LAN
- static LAN address persistence after instrument power-off/power-on

The X1 Pro smoke covered identity, status, configuration, measurements,
cursor, RUN/STOP, screenshots, screen waveform capture, synchronized CH1/CH2
SINGLE evidence, and read-only WebControl video capture. Instrument ports were
not exposed to WAN.

## Compatibility Notes

- DHO800 is the initial target, but hardware claims are currently based on one
  DHO804D with firmware `00.01.05`.
- LAN discovery remains intentionally manual. Supply an explicit host and port.
- USB targeting accepts explicit VISA resource and optional serial identity
  confirmation. Ambiguous devices are not selected silently.
- DHO800 duty-cycle values are ratios; `0.5` means 50%.
- Nearly coincident same-edge timing measurements can return the DHO sentinel
  `9.9E37`; validity remains explicit per item.
- Track cursor calculations require a short bounded settle delay on the tested
  firmware.
- WebControl coordinates depend on model, firmware, and the visible menu.

## Safety

The user remains responsible for probe grounding, voltage limits, isolation,
and physical wiring. `scopebench-mcp` controls and observes the instrument; it does
not verify that a physical measurement setup is electrically safe.

## Next

v0.3.0 starts with bounded chunked deep-memory capture, followed by statistical
measurement sessions and pulse-width trigger composition with SINGLE capture.
