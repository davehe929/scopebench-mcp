# MCP Tool Design Draft

## Connection Model

A connection target can be USB or LAN.

```json
{
  "transport": "usb",
  "resource": "USB0::0x1AB1::0x044D::DHO8N282100201::INSTR",
  "serial": "DHO8N282100201"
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

## Tool Candidates

Implementation note: keep pure Python tool handlers separate from the MCP SDK wrapper. This allows tests to exercise tool behavior with a fake transport and no hardware.

### `scope_list`

List discoverable scopes. For LAN v0, this may only validate configured hosts. For USB, use VISA resource discovery.

Return all candidate resources rather than picking the first RIGOL instrument. Include raw resource strings and parsed serial numbers when available so users can target a specific scope.

For LAN v0, return configured host/port targets with `verified: false` unless the tool actually opens a connection. This prevents callers from mistaking a configured LAN target for a tested connection.

### `scope_identify`

Return `*IDN?` parsed into vendor, model, serial, firmware, and raw string.

### `scope_status`

Return channel, timebase, trigger, acquisition, and waveform read settings.

### `scope_configure_channel`

Inputs:

- channel
- enabled
- coupling
- scale_v_per_div
- offset_v
- probe_ratio

### `scope_configure_timebase`

Inputs:

- scale_s_per_div
- offset_s

### `scope_configure_trigger`

Inputs:

- source channel
- edge slope
- level_v
- mode if supported

### `scope_configure_acquisition`

Inputs:

- acquisition_type: `NORMAL`, `AVERAGE`, `PEAK`, or `HIGH_RESOLUTION`
- memory_depth: `AUTO`, `1K`, `10K`, `100K`, `1M`, `10M`, `25M`, or model-supported values
- averages, if `AVERAGE` is selected and supported

Acquisition settings affect waveform semantics and capture duration. Tools should avoid silently setting large memory depths before a memory capture.

### `scope_acquire_screen`

Read the current screen waveform with a limited point count.

Return:

- metadata
- summary statistics
- file path for waveform data
- file path for a scope screen image or rendered waveform preview image
- optional downsampled points for quick display

The image is useful for both humans and AI agents. It gives a compact visual summary of waveform shape, trigger stability, clipping, noise, and unusual features without requiring the caller to inspect every sample.

When verified on DHO800, prefer direct screen capture through `:DISPlay:DATA?` because it preserves the full scope UI, including graticule, channel markers, trigger level, measurements, and menus. Use a locally rendered preview as a fallback.

### `scope_acquire_memory`

Read stopped memory waveform in chunks. This should save to file and return summary only. Do not emit millions of samples in the tool response.

Before acquisition, check trigger/acquisition state. If the instrument is running or waiting for trigger, stop acquisition first or return a clear error. Memory waveform reads should be chunked and should report progress when the MCP client supports it.

### `scope_screenshot`

Capture the current scope screen image without necessarily reading waveform samples.

Return:

- metadata
- file path for image data
- image format
- instrument identity

This can be useful when the user or AI agent needs a quick visual state check.

### `scope_measure`

Use instrument-side measurement when possible, such as frequency, period, Vpp, mean, RMS, duty, rise time, and fall time.

## Response Shape

Prefer structured JSON like:

```json
{
  "instrument": {
    "vendor": "RIGOL TECHNOLOGIES",
    "model": "DHO804D",
    "serial": "DHO8N282100201",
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
    "csv": "captures/20260625_ch1.csv",
    "metadata": "captures/20260625_ch1.json",
    "screen_image": "captures/20260625_ch1.png"
  }
}
```

