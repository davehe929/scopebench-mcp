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

Optional CSV output:

```powershell
python src\scope_mcp\drivers\rigol_dho804d_visa.py read-screen --channel 1 --points 1000 --csv captures\manual_usb_ch1.csv
```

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
