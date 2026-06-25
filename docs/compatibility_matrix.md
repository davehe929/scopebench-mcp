# Compatibility Matrix

| Vendor | Series | Model | Transport | Status | Notes |
| --- | --- | --- | --- | --- | --- |
| RIGOL | DHO800 | DHO804D | USB VISA | Verified manually | `*IDN?`, status, setup, screen waveform capture, and MCP handler capture report tested. |
| RIGOL | DHO800 | DHO804D | LAN TCP SCPI | Planned | Same SCPI driver should work through TCP transport once implemented. |
| RIGOL | DHO900 | TBD | USB/LAN | Planned | Likely similar command set; needs hardware verification. |

## Verified DHO804D

```text
Model: RIGOL DHO804D
Serial: DHO8N282100201
Firmware: 00.01.05
USB resource: USB0::0x1AB1::0x044D::DHO8N282100201::INSTR
```

## Validation Log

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
RIGOL TECHNOLOGIES,DHO804D,DHO8N282100201,00.01.05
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

Earlier tests that attempted to read one extra byte after the PNG payload caused the DHO804D `RIGOL_SCOPE` application to crash/restart. This is treated as a host-side binary block reader bug in `scope-mcp`, with a possible instrument-side robustness issue. The transport now defaults to exact-length payload reads.

