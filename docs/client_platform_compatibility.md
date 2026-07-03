# Client And Platform Compatibility

`scopebench-mcp` has two independently portable surfaces:

- The MCP server exposes hardware tools over the standard MCP protocol.
- The `SKILL.md` file teaches an AI client how to use those tools safely.

The server and skill content can be shared across clients, but installation is
not zero-configuration. Each client has its own MCP configuration file and
skill discovery directory.

## Client Support

| Client | MCP | Agent Skill | Typical project location |
| --- | --- | --- | --- |
| Codex app, CLI, and IDE extension | stdio MCP | Agent Skills | `.agents/skills/scopebench-mcp/` |
| Cursor editor and CLI | stdio MCP | Agent Skills | `.cursor/mcp.json`, `.cursor/skills/` or `.agents/skills/` |
| Claude Code | stdio MCP | Agent Skills | `.mcp.json`, `.claude/skills/scopebench-mcp/` |
| Qoder IDE and CLI | stdio MCP | `SKILL.md` skills | Qoder MCP settings, `.qoder/skills/scopebench-mcp/` |
| Antigravity IDE | stdio MCP | Agent Skills | Antigravity MCP settings, `~/.gemini/config/skills/scopebench-mcp/` |
| CodeBuddy IDE and CLI | stdio MCP | `SKILL.md` skills | CodeBuddy MCP settings, `.codebuddy/skills/scopebench-mcp/` |

Plain VS Code is an editor rather than an MCP client. Use an MCP-capable AI
extension such as the Codex extension, or another extension that explicitly
supports local stdio MCP servers. Configuration is owned by that extension,
not by VS Code itself.

The canonical project Skill lives at `skill/scopebench-mcp/SKILL.md` and is also
embedded in the release wheel. After installing the wheel, export the same
canonical directory to the exact location recognized by the selected client:

```text
scopebench-mcp-skill <client-skill-root>/scopebench-mcp
```

The command refuses to overwrite an existing directory. This keeps upgrades
explicit and prevents a package install from silently modifying client-owned
configuration. A release bundle also carries `skill/scopebench-mcp/SKILL.md` as a
standalone artifact for clients or users that prefer manual copying.

Official references:

- [Codex MCP](https://developers.openai.com/codex/mcp)
- [Codex Agent Skills](https://developers.openai.com/codex/skills)
- [Cursor MCP](https://docs.cursor.com/context/model-context-protocol)
- [Cursor Agent Skills](https://cursor.com/docs/skills)
- [Claude Code MCP](https://code.claude.com/docs/en/mcp)
- [Claude Code Skills](https://code.claude.com/docs/en/skills)
- [Qoder MCP](https://docs.qoder.com/user-guide/chat/model-context-protocol)
- [Qoder CLI Skills](https://docs.qoder.com/en/cli/Skills)
- [Antigravity MCP](https://antigravity.google/docs/mcp)
- [Antigravity Skills](https://antigravity.google/docs/skills?app=antigravity-ide)
- [CodeBuddy MCP](https://www.codebuddy.ai/docs/ide/User-guide/MCP)
- [CodeBuddy Skills](https://www.codebuddy.ai/docs/zh/cli/skills)

## Verified Client Workflow

Windows Codex app end-to-end use was hardware-validated on 2026-06-30 with the
canonical `scopebench-mcp` skill, the installed stdio MCP entry point, and a DHO804D
over USB/VISA. The workflow discovered and identified the scope, saved CH1/CH2
state, applied temporary channel/timebase settings, read multi-channel
measurements, captured both channels from one SINGLE event, restored RUN, and
verified the original instrument state.

On the tested installation, first-time setup required an explicit executable
path for the venv-installed `scopebench-mcp.exe`, the canonical Skill in a Codex
skill discovery directory, and a fresh Codex conversation after adding the MCP
server. The wheel now provides `scopebench-mcp-skill` as a generic, non-overwriting
export command; client registration remains intentionally user-controlled.

The stdio server is a long-lived Python process and does not hot-reload source
edits. After changing server or driver code, restart the client's MCP connection
or open a fresh conversation before hardware validation. A 2026-06-30 control
run in a stale Codex conversation reproduced an already-fixed SCPI range error;
two fresh-process repeats then passed without the front-panel error.

Operator-run black-box consumer evaluations also installed the released wheel
and canonical Skill without repository context in Qoder, Antigravity, and
CodeBuddy. All three registered 23 v0.3.0 tools and completed DHO804D hardware
workflows through stdio MCP. CodeBuddy exposed a v0.3.0 scheduling defect in
the optional browser-rendered WebControl capture: synchronous Playwright ran on
the MCP asyncio-loop thread. v0.3.1 moves browser capture/input work to a worker
thread and adds a server-boundary regression test. A fresh candidate-wheel MCP
server passed read-only DHO804D WebControl capture on 2026-07-02 through the
installed Edge channel without the former event-loop error.

Standalone v0.3.1 consumer retests then passed in Qoder and CodeBuddy on
2026-07-03. Each registered 24 tools, discovered and verified LAN through
`scope_network_status`, used one session authorization for AUTO and evidence
capture, restored the baseline, and captured WebControl through Edge without
the v0.3.0 error. Antigravity could not be rerun for v0.3.1; its successful
v0.3.0 hardware workflow remains the latest evidence for that client.

## Platform And Hardware Boundary

The Python package and stdio MCP entry point are platform-oriented, but the
hardware transport determines what is usable on a given machine.

| Host path | Current status |
| --- | --- |
| Windows plus DHO804D USB | Verified through the Windows `visa64.dll` transport |
| Windows plus DHO804D LAN | Verified through raw TCP SCPI on port `5555` |
| macOS/Linux plus DHO800 LAN | Expected to work through the standard-library TCP transport; not yet hardware-smoke-tested |
| macOS/Linux plus WebControl | Expected to work with Playwright and Chromium; not yet hardware-smoke-tested |
| macOS/Linux plus scope USB | Not implemented in the current Windows-VISA transport |

The practical macOS path today is to put the Mac and oscilloscope on the same
trusted LAN and run `scopebench-mcp` locally on the Mac. Direct USB on macOS needs a
future transport such as `pyvisa-py` plus libusb, a supported native VISA
runtime, or a dedicated USBTMC backend.

If the oscilloscope is attached by USB to another computer, a local stdio MCP
process on the Mac cannot use that USB session directly. Use the oscilloscope's
LAN transport, run the AI client on the hardware-connected computer, or add a
separately secured remote MCP deployment in a future release.

## Release Direction

A future portability task should add:

- client-specific MCP configuration examples
- optional client-specific adapters on top of the generic Skill exporter
- a macOS LAN and WebControl smoke record
- a separate cross-platform USB transport milestone

Do not describe a client or host path as hardware-verified until an actual
oscilloscope command and evidence capture have passed on that path.
