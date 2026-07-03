# v0.3.1 Release Dry Run — 2026-07-02

Status: implementation and formal hardware gate complete; release commit and
tag pending.

Planned tag:

```text
scope-mcp-v0.3.1
```

## Scope

- 24th MCP tool: read-only `scope_network_status`
- automatic USB-to-LAN IP and serial-identity verification
- WebControl Sync Playwright isolation from the MCP asyncio loop
- session-scoped safety authorization guidance
- AUTO-first starting workflow for approved low-voltage bench signals
- Windows client dogfooding results across Codex, Qoder, Antigravity, and
  CodeBuddy

## No-Hardware Verification

- Project environment: 160 tests passed.
- Bundled Python environment: 160 tests passed, with five MCP-optional tests
  skipped because that environment does not include the optional MCP SDK.
- `compileall` passed for `src` and `tests` in both Python environments.
- `pip check` reported no broken requirements in the project environment.
- MCP schema registered 24 tools including `scope_network_status`.
- Server-boundary tests proved WebControl capture and input handlers execute
  outside the MCP asyncio-loop thread.
- `git diff --check` passed.

## Package Verification

Final local wheel:

```text
.private/builds/v0.3.1-final-20260702/scope_mcp-0.3.1-py3-none-any.whl
SHA256 E3DB45EADDA126DE9193CFEDD2CF097FFC80E97EF687CB39BCA7DB2653B88C3E
```

The wheel installed into an isolated target directory, imported from that
directory, reported version `0.3.1`, and registered 24 tools. It contains 20
package/metadata entries and no `.private`, test, capture, agent-configuration,
or `AGENTS.md` content.

The runtime Python-file digest is:

```text
177B2B3171F5A8C191D5E31F0C1473AA20FEEBD827D38592880A5AF4BB7CE8F3
```

That digest exactly matches the earlier candidate wheel used for the formal
hardware test. The final rebuild changed documentation metadata only.

## Formal MCP Hardware Gate

The DHO804D was tested through an official MCP SDK client and a fresh
candidate-wheel stdio server. No direct handler, driver, SCPI, or internal
hardware test script was used.

- USB discovery and identity matched serial `DHO8N282100201`, firmware
  `00.01.05`.
- `scope_network_status` read connected manual LAN at `192.168.42.3/24`, MAC
  `00:19:AF:9E:BE:98`, then verified the same serial over raw SCPI port `5555`.
  No LAN write or `:LAN:APPLy` was sent.
- One session authorization covered AUTO and the subsequent low-voltage
  workflow without per-call prompting.
- AUTO produced a plausible display state. CH1/CH2 each measured `1.000 kHz`
  and about `2.964 Vpp`; 1000-point CH1 CSV/preview/screen evidence completed.
- Baseline channel, timebase, trigger, acquisition, and RUN state restoration
  reported no errors. The only difference was 4 uV of CH2 offset quantization.
- Read-only WebControl capture through installed Edge saved a `1024 x 600`
  panel after 50 decoded packets and 10 keyframes, without the former Sync
  API/asyncio-loop error.
- WebControl input was not sent.
- The operator reported no front-panel remote-command execution error or other
  instrument error during the consolidated workflow.

## Standalone Consumer Retest — 2026-07-03

Fresh standalone v0.3.1 wheel + Skill bundles were installed without repository
context in Qoder and CodeBuddy. Both used new client-specific virtual
environments and restarted stdio MCP processes.

Both clients confirmed:

- artifact hashes and package version `0.3.1`
- the updated Skill and exactly 24 registered tools
- the canonical `scope_measure` enum and `scope_network_status` schema
- USB identity plus read-only LAN discovery at `192.168.42.3:5555` with a
  matching serial
- one session authorization followed by uninterrupted AUTO, measurement,
  capture, restoration, and read-only WebControl workflows
- CH1/CH2 at `1.000 kHz` and about `2.96 Vpp`
- 1000-point waveform and screen evidence with baseline restoration
- read-only Edge WebControl capture at `1024 x 600` without the v0.3.0 asyncio
  error
- no source-repository access or direct handler/driver calls

Qoder explicitly recorded no front-panel error. CodeBuddy marked the overall
retest PASS, although its report left the final operator-observation field
unfilled. The operator confirmed both client tests were OK.

Antigravity could not be rerun for v0.3.1. Its v0.3.0 wheel + Skill hardware
workflow had already passed; the missing v0.3.1 repeat is recorded rather than
inferred and does not block this release.

## Public-Tree Hygiene

- No tracked `.private` content or generated capture evidence exists.
- `captures/.gitkeep` is the only tracked entry under `captures/`.
- No tracked vendor PDF/CHM/ZIP artifact was found.
- No tracked file exceeds 1 MB.
- Local `.codex/`, build artifacts, reports, and hardware evidence remain
  ignored and outside the release commit.

## Remaining Boundaries

- macOS/Linux LAN and WebControl remain expected rather than hardware-verified.
- Direct macOS/Linux USB is not implemented.
- LAN-only automatic subnet scanning is not included; use a stable configured
  host or DHCP reservation.
- Playwright-managed browser binaries must match the invoking Python
  environment, or callers must select a supported installed browser channel.

## Release Actions Still Pending

1. Review and commit the consumer-retest documentation.
2. Create annotated tag `scope-mcp-v0.3.1` at the documentation-closure commit.
