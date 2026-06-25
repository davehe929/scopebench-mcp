# USB And LAN Strategy

`scope-mcp` should treat USB and LAN as transports under the same RIGOL SCPI driver.

```text
MCP tool
  -> scope driver
      -> transport
          -> USB VISA / USBTMC
          -> LAN TCP SCPI
```

The high-level operations should not care which transport is active:

- identify scope
- read status
- configure channel
- configure trigger
- configure timebase
- acquire waveform
- save capture report

## USB VISA

Best for direct local development.

Pros:

- One cable.
- Already verified with the DHO804D.
- Works with the imported `rigol_dho804d_visa.py` helper.

Cons:

- Depends on VISA runtime and USBTMC driver.
- Windows may involve Ultra Sigma / NI-VISA installation quirks.
- Less convenient for containers or remote machines.

Short-term decision:

- Keep the verified Windows `visa64.dll` path working.
- Isolate this implementation inside the USB/VISA transport.
- Do not require VISA for LAN users.

Future cross-platform USB options:

- Linux USBTMC via `/dev/usbtmcN`.
- `pyvisa-py` plus libusb.
- Native VISA libraries on platforms where users already have them installed.

## LAN TCP SCPI

Best for open-source users and cross-platform use.

Pros:

- Fewer vendor-driver dependencies.
- Works across machines if the scope is reachable on the network.
- Good fit for MCP servers running on a lab PC or mini PC.

Cons:

- User must configure IP/network.
- Need to document the correct SCPI socket port for supported scopes.
- Auto-discovery should wait until manual host mode is stable.

Short-term decision:

- Use Python's standard `socket` library.
- Send SCPI commands terminated with `\n`.
- Make the port configurable.
- Use `5555` as the initial default only until DHO800 raw-socket behavior is verified against the programming guide and real hardware.

## v0 Recommendation

Implement both transports in the architecture. For execution order:

1. Keep USB VISA working because it is already verified.
2. Add LAN TCP SCPI with manual `host` and `port` configuration.
3. Make both return the same structured MCP responses.
4. Add discovery later.

Manual LAN setup is enough for v0:

```json
{
  "transport": "lan",
  "host": "192.168.1.80",
  "port": 5555
}
```

