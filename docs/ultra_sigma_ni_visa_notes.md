# Ultra Sigma And NI-VISA Notes

## What We Observed

The DHO804D became usable over USB after installing RIGOL Ultra Sigma / NI-VISA components. Windows reported the instrument as:

```text
Class: USBTestAndMeasurementDevice
FriendlyName: USB Test and Measurement Device (IVI)
Status: OK
```

The verified VISA resource was:

```text
USB0::0x1AB1::0x044D::YOUR_SCOPE_SERIAL::INSTR
```

Direct VISA calls through `C:\Windows\System32\visa64.dll` worked without relying on the Ultra Sigma GUI.

## Ultra Sigma GUI Hang

Ultra Sigma 1.6.1 was observed hanging at `Load file...`. This did not prevent direct VISA/SCPI access.

Practical conclusion:

- Ultra Sigma may be useful to install drivers/runtime.
- The GUI is not required by `scopebench-mcp`.
- If the GUI hangs, close or kill it and keep using direct VISA access.

## Windows Startup Compatibility Warning

A Windows Program Compatibility Assistant warning was observed at startup:

```text
This module was blocked from loading into the Local Security Authority.
\Device\HarddiskVolume3\Program Files\National Instruments\Shared\mDNS Responder\nimdnsNSP.dll
```

This is related to NI's mDNS/network discovery component and Windows LSA protection. It is not caused by the oscilloscope being powered off.

Practical conclusion for USB mode:

- It does not block direct USB VISA waveform reading.
- It is safe to cancel the dialog or suppress it if the workflow still works.
- Do not disable Windows security just to silence it.
- If LAN auto-discovery is needed later, revisit NI/RIGOL discovery components or avoid them by using manual IP configuration.

## Dependency Position

`scopebench-mcp` should not depend on Ultra Sigma GUI. It may depend on one of these transport options:

- USB VISA: requires a VISA runtime and USBTMC driver.
- LAN TCP SCPI: requires network connectivity to the scope and no VISA runtime.

