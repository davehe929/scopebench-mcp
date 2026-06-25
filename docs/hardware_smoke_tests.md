# Hardware Smoke Tests

These tests require a real oscilloscope and should be run manually. They are not part of normal CI.

## USB/VISA DHO804D

Use the rear USB DEVICE port on the oscilloscope. The PC should have a working VISA runtime and USBTMC driver.

```powershell
python src\scope_mcp\drivers\rigol_dho804d_visa.py list
python src\scope_mcp\drivers\rigol_dho804d_visa.py idn
python src\scope_mcp\drivers\rigol_dho804d_visa.py status --channel 1
python src\scope_mcp\drivers\rigol_dho804d_visa.py read-screen --channel 1 --points 1000
```

Expected verified device identity:

```text
RIGOL TECHNOLOGIES,DHO804D,DHO8N282100201,00.01.05
```

Optional CSV output:

```powershell
python src\scope_mcp\drivers\rigol_dho804d_visa.py read-screen --channel 1 --points 1000 --csv captures\manual_usb_ch1.csv
```

MCP handler capture smoke test:

```powershell
$env:PYTHONPATH='src'
python -c "from scope_mcp.tool_handlers import scope_acquire_screen; print(scope_acquire_screen(channel=1, points=1000, captures_dir='captures', capture_name='hardware_smoke_usb_ch1'))"
```

Expected capture files:

- `captures\hardware_smoke_usb_ch1\metadata.json`
- `captures\hardware_smoke_usb_ch1\waveform.csv`
- `captures\hardware_smoke_usb_ch1\preview.png`
- `captures\hardware_smoke_usb_ch1\screen.png` when direct screenshot succeeds

To explicitly test the default DHO800 screen-image path:

```powershell
$env:PYTHONPATH='src'
python -c "from scope_mcp.tool_handlers import scope_acquire_screen; print(scope_acquire_screen(channel=1, points=1000, captures_dir='captures', capture_name='hardware_smoke_usb_ch1_display_png', include_screenshot=True, screenshot_method='display_png'))"
```

After this test, run `scope_identify` or `*IDN?` again to confirm the instrument remains responsive.

## LAN TCP SCPI

LAN behavior and the default raw-socket port must be verified against the DHO800 programming guide and real hardware.

Current MVP assumption:

```json
{
  "transport": "lan",
  "host": "192.168.1.80",
  "port": 5555
}
```

Before claiming LAN support for a model, verify at least:

- `*IDN?`
- `scope_status` equivalent queries
- `scope_acquire_screen` equivalent waveform read
- binary block reads with and without trailing newline terminators
