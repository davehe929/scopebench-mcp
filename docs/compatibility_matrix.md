# Compatibility Matrix

| Vendor | Series | Model | Transport | Status | Notes |
| --- | --- | --- | --- | --- | --- |
| RIGOL | DHO800 | DHO804D | USB VISA | Verified manually | `*IDN?`, status, setup, and screen waveform capture tested. |
| RIGOL | DHO800 | DHO804D | LAN TCP SCPI | Planned | Same SCPI driver should work through TCP transport once implemented. |
| RIGOL | DHO900 | TBD | USB/LAN | Planned | Likely similar command set; needs hardware verification. |

## Verified DHO804D

```text
Model: RIGOL DHO804D
Serial: DHO8N282100201
Firmware: 00.01.05
USB resource: USB0::0x1AB1::0x044D::DHO8N282100201::INSTR
```

