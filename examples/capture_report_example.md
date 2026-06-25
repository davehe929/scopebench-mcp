# Example Capture Report

This is the target shape for reports produced by the future MCP server.

```json
{
  "instrument": {
    "vendor": "RIGOL TECHNOLOGIES",
    "model": "DHO804D",
    "serial": "DHO8N282100201",
    "firmware": "00.01.05"
  },
  "transport": "usb",
  "channel": 1,
  "signal_name": "example_pwm",
  "settings": {
    "channel_scale_v_per_div": 0.05,
    "channel_offset_v": 0,
    "timebase_scale_s_per_div": 0.001,
    "trigger_source": "CH1",
    "trigger_level_v": 0.14,
    "trigger_slope": "positive"
  },
  "waveform": {
    "points": 1000,
    "x_increment_s": 0.00001,
    "time_span_s": 0.00999,
    "min_v": -0.0034,
    "max_v": 0.2168,
    "vpp_v": 0.2202,
    "mean_v": 0.1087,
    "frequency_hz_estimate": 1000.0
  },
  "files": {
    "directory": "captures/example_pwm_ch1",
    "metadata": "captures/example_pwm_ch1/metadata.json",
    "waveform_csv": "captures/example_pwm_ch1/waveform.csv",
    "preview_image": "captures/example_pwm_ch1/preview.png"
  }
}
```

