# USB And LAN Strategy

`scopebench-mcp` should treat USB and LAN as transports under the same RIGOL SCPI driver.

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
- Use port `5555` by default for the verified DHO804D path while keeping the port configurable for other models and firmware.
- Close raw TCP client sockets with a best-effort shutdown before close.
- Keep no-hardware tests covering repeated short open/query/close cycles. If real hardware refuses rapid reconnects, document the observed cooldown or single-client behavior and add retry/backoff at the handler layer rather than assuming client-side `SO_REUSEADDR` is sufficient.

Direct Ethernet note:

- Treat PC-to-scope direct Ethernet as a hardware/network smoke-test variable, not as the recommended default topology.
- When testing direct Ethernet on Windows, bind probe sockets or `ping -S` to the intended Ethernet source IP so VPN/proxy/tunnel routes cannot create false positives.
- Confirm the Windows neighbor/ARP table shows the scope MAC before interpreting TCP connect results.
- For repeatable remote bench setups, prefer a small switch/router or Wi-Fi client bridge so the scope, board-control host, camera, and MCP host share a normal LAN.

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

Verified DHO804D behavior:

- Static LAN configuration can be applied over USB/VISA with `:LAN:APPLy`.
- Raw TCP SCPI responds on port `5555`; port `5025` refused connections on the
  tested firmware.
- The same MCP configuration, measurement, control, screenshot, screen capture,
  and bounded memory-capture tools passed over USB/VISA and LAN.

