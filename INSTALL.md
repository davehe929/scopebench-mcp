# Install scopebench-mcp v0.3.1

This release contains two parts:

1. the Python wheel that runs the stdio MCP server;
2. the canonical Agent Skill that teaches compatible AI clients how to use the
   oscilloscope tools safely.

The public Python distribution name is `scopebench-mcp`. Do not install the
unrelated `scope-mcp` project from PyPI. Use the wheel attached to this
project's GitHub Release bundle until `scopebench-mcp` is published.

## 1. Create an isolated environment

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install ".\scopebench_mcp-0.3.1-py3-none-any.whl[mcp]"
```

For browser-rendered LAN WebControl capture:

```powershell
.venv\Scripts\python -m pip install ".\scopebench_mcp-0.3.1-py3-none-any.whl[mcp,webcontrol]"
.venv\Scripts\playwright install chromium
```

An installed Microsoft Edge or Chrome can be selected at tool-call time instead
of downloading Playwright Chromium.

## 2. Register the MCP server

Point the client at the executable inside the environment:

```json
{
  "mcpServers": {
    "scopebench-mcp": {
      "command": "C:\\absolute\\path\\to\\.venv\\Scripts\\scopebench-mcp.exe",
      "args": []
    }
  }
}
```

Use an absolute path when the client does not inherit the environment's
`PATH`. Restart the MCP connection after changing the package or configuration;
the stdio process does not hot-reload.

## 3. Install the Agent Skill

Choose the Skill directory documented by the client, then export the canonical
Skill from the installed wheel. The destination includes the final
`scopebench-mcp` directory and must not already exist:

```powershell
.venv\Scripts\scopebench-mcp-skill "C:\path\to\client-skills\scopebench-mcp"
```

Typical project-local locations include:

- Codex: `.agents/skills/scopebench-mcp/`
- Cursor: `.cursor/skills/scopebench-mcp/` or `.agents/skills/scopebench-mcp/`
- Claude Code: `.claude/skills/scopebench-mcp/`
- Qoder: `.qoder/skills/scopebench-mcp/`
- CodeBuddy: `.codebuddy/skills/scopebench-mcp/`

Antigravity commonly uses a user-level Gemini skills directory. See
`docs/client_platform_compatibility.md` and the current client documentation
before choosing its target.

The release bundle also contains `skill/scopebench-mcp/SKILL.md` for manual copying.
The export command intentionally refuses to replace an existing Skill; remove
or archive the old directory explicitly before upgrading.

## 4. Verify installation

Start a fresh client conversation and ask it to list the registered
oscilloscope MCP tools without accessing hardware. A v0.3.1 installation
registers 24 tools.

Do not power, probe, or access an oscilloscope until the operator has confirmed
the physical setup and authorized the intended workflow. The Skill provides the
session-scoped safety procedure.
