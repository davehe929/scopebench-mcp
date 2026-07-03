# scopebench-mcp v0.3.1

`scopebench-mcp` v0.3.1 focuses on client compatibility, unattended USB-to-LAN
bootstrap, and smoother safe automation rather than adding a new oscilloscope
measurement feature.

## Highlights

- Add read-only `scope_network_status`, the 24th MCP tool.
- Read LAN mode, connection state, IP address, subnet mask, gateway, DNS, and
  MAC through a known USB or LAN transport without writing settings.
- Optionally connect to the returned raw-SCPI address and require its `*IDN?`
  serial to match the original instrument before treating LAN as verified.
- Return disconnected, invalid-address, unreachable, and serial-mismatch cases
  as structured evidence instead of discarding successful USB readback.
- Run synchronous Playwright WebControl capture/input handlers on a worker
  thread so clients that execute MCP tools on an asyncio loop do not trigger
  Playwright's Sync API event-loop error.
- Clarify session-scoped safety authorization: one reminder and one bounded
  authorization per agent/MCP session, with renewed confirmation after a
  restart or material change in setup, risk, network configuration, or intended
  remote-panel action.
- Prefer the existing `scope_autoscale`/DHO `:AUToset` path as a convenient
  starting point for authorized, ordinary low-voltage bench signals, followed
  by status readback and deliberate refinement when needed.

## Client Dogfooding

The v0.3.0 wheel and canonical Skill were exercised without repository context
through Windows Codex, Qoder, Antigravity, and CodeBuddy. These workflows
covered different client integrations and model families while using the same
stdio MCP server and Skill contract.

Dogfooding exposed and informed the v0.3.1 changes:

- schema discoverability and DHO800 1000-point NORMAL bounds
- disabled-channel setting restoration order
- long-lived MCP processes requiring restart after server source changes
- overly broad interpretation of per-call diagnostic pacing
- missing read-only USB-to-LAN address bootstrap
- synchronous Playwright use on an MCP asyncio-loop thread

## Compatibility And Safety Boundaries

- `scope_network_status` does not actively scan a subnet. LAN-only deployments
  still need a configured stable host or DHCP reservation.
- An open port, ARP entry, or HTTP response is not sufficient instrument
  identity; use `*IDN?` and compare the serial.
- Confirmation booleans remain enforced by mutating tools. An agent may pass
  them without re-prompting when the call is inside the user's current,
  explicitly authorized session scope.
- AUTO changes oscilloscope settings and remains a starting point, not a final
  measurement conclusion.

## Validation Status

The renamed `scopebench-mcp` package passes the 2026-07-04 clean release audit:
163 no-hardware tests in a fresh audit environment with five MCP-optional tests
skipped, compilation, dependency, `twine check`, Skill validation, package
content checks, clean wheel install, Skill export, and MCP registration. The
built wheel reports `scopebench-mcp 0.3.1`, registers 24 tools, and contains no
private notes, tests, old package paths, or agent configuration.

Formal DHO804D testing through a fresh candidate-wheel stdio MCP server passed:

- read-only USB LAN status and automatic LAN `*IDN?` serial matching
- authorized AUTO, CH1/CH2 measurement, 1000-point evidence, and state restore
- read-only browser-rendered WebControl capture through installed Microsoft
  Edge, without the former Sync API/asyncio-loop error

Playwright-managed Chromium binaries remain version-specific. Install them from
the same Python environment with `playwright install chromium`, or explicitly
select a supported installed browser channel such as `msedge`.

Fresh standalone consumer retests with the renamed release bundle then passed
in Qoder, CodeBuddy, and Antigravity on 2026-07-04. Those clients used the
`scopebench-mcp` wheel, `scopebench-mcp` CLI, and `skill/scopebench-mcp` Skill,
registered 24 tools including `scope_network_status`, and completed or
confirmed the expected DHO804D workflows. Trae Work completed the software
install/MCP registration checks but could not run the hardware workflow because
that host's system VISA runtime raised an access violation before instrument
communication; that environment issue is recorded without treating it as a
release-bundle failure.
