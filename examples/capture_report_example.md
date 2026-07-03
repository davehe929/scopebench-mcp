# Example Capture Report

This example follows the current `scope_acquire_screen` response shape. The exact values depend on the connected instrument and signal.
Here the caller requested 2000 NORMAL screen points and the instrument returned
1000; the saved files contain the actual unpadded payload.

```json
{
  "instrument": {
    "vendor": "RIGOL TECHNOLOGIES",
    "model": "DHO804D",
    "serial": "YOUR_SCOPE_SERIAL",
    "firmware": "00.01.05"
  },
  "transport": "usb",
  "resource": "USB0::0x1AB1::0x044D::YOUR_SCOPE_SERIAL::INSTR",
  "channel": 1,
  "requested_points": 2000,
  "points": 1000,
  "time_span_s": 0.00999,
  "x_increment_s": 0.00001,
  "summary": {
    "min_v": -0.0034,
    "max_v": 0.2168,
    "vpp_v": 0.2202,
    "mean_v": 0.1087
  },
  "measurements": {
    "frequency": {
      "value": 1000.0,
      "unit": "Hz",
      "raw": "1.000000E+03",
      "valid": true,
      "scpi_item": "FREQuency"
    },
    "vpp": {
      "value": 0.2202,
      "unit": "V",
      "raw": "2.202000E-01",
      "valid": true,
      "scpi_item": "VPP"
    }
  },
  "status": {
    "trigger_status": "RUN",
    "trigger_mode": "EDGE",
    "trigger_source": "CHAN1",
    "trigger_level": "0.14",
    "time_scale": "0.001",
    "acq_depth": "AUTO",
    "channel_display": "1",
    "channel_scale": "0.05",
    "channel_offset": "0",
    "channel_coupling": "DC"
  },
  "files": {
    "directory": "captures/example_pwm_ch1",
    "metadata": "captures/example_pwm_ch1/metadata.json",
    "waveform_csv": "captures/example_pwm_ch1/waveform.csv",
    "preview_image": "captures/example_pwm_ch1/preview.png",
    "screen_image": "captures/example_pwm_ch1/screen.png"
  },
  "screenshot_method": "display_png"
}
```

For a standalone `scope_screenshot` response, no waveform CSV is written:

```json
{
  "instrument": {
    "vendor": "RIGOL TECHNOLOGIES",
    "model": "DHO804D",
    "serial": "YOUR_SCOPE_SERIAL",
    "firmware": "00.01.05"
  },
  "transport": "usb",
  "resource": "USB0::0x1AB1::0x044D::YOUR_SCOPE_SERIAL::INSTR",
  "files": {
    "directory": "captures/example_screen_only",
    "metadata": "captures/example_screen_only/metadata.json",
    "screen_image": "captures/example_screen_only/screen.png"
  },
  "screenshot_method": "display_png"
}
```
