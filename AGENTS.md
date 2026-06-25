# AGENTS.md

This repository is `scope-mcp`: an MCP server + skill project that lets AI agents use oscilloscopes.

## Project Goal

Build a focused, standalone framework for AI-controlled oscilloscopes:

- connect to supported oscilloscopes
- configure channel, timebase, trigger, and acquisition settings
- acquire waveform and measurement data
- save large waveform data to files
- return concise structured evidence to AI agents through MCP tools
- provide a skill that teaches agents how to use the tools safely and effectively

The first hardware target is RIGOL DHO800 series, verified with a DHO804D.

## Scope

In scope for the first version:

- RIGOL DHO800 first, with DHO804D as the validation device
- USB VISA / USBTMC transport
- LAN TCP SCPI transport with manual host/port
- MCP server tools
- Codex/AI skill
- screen waveform acquisition
- basic instrument status and measurement summaries
- CSV / JSON capture evidence
- examples and documentation

Out of scope for the first version:

- GUI application
- full multi-vendor abstraction
- power supplies, meters, logic analyzers, electronic loads
- automatic circuit diagnosis platform
- automatic physical wiring decisions
- high-voltage/non-isolated measurement automation
- complex network auto-discovery

## Architecture Direction

Keep these layers separate:

```text
AI agent
  -> skill guidance
  -> MCP tools
  -> scope driver
  -> transport
      -> USB VISA / USBTMC
      -> LAN TCP SCPI
  -> oscilloscope
```

Driver logic should not care whether the transport is USB or LAN. Transport should expose a small interface like:

- `write(command)`
- `query(command)`
- `read_binary_block()`

## Safety Boundary

The user is responsible for physical probing, probe ground, voltage limits, isolation, and power state.

AI/tools may control the oscilloscope and analyze captured data, but must not claim to verify physical safety. For mains voltage, motor drive, high current, battery packs, or non-isolated supplies, ask for explicit human confirmation before suggesting measurement settings.

## Data Handling

Do not return huge waveform arrays directly in chat/tool output. Save large captures to files and return:

- metadata path
- waveform path
- concise summary statistics
- enough preview/downsampled points for quick inspection if useful

## Documentation Rules

This repository must stand alone. Do not reference external local project directories as required sources of truth.

Downloaded vendor PDFs/CHM files may be stored under `.private/docs/vendor/` for local development. The public repository should keep vendor references in `docs/vendor_references.md` as official links, versions, and checksums unless redistribution rights are confirmed.

## Current Important Files

- `README.md` - public-facing project entry
- `docs/README.md` - documentation index
- `docs/project_brief_zh.md` - Chinese project brief and memory
- `docs/roadmap.md` - implementation roadmap
- `docs/development_plan.md` - technical decisions, milestones, and task plan
- `docs/idea_bank.md` - early ideas not yet promoted to implementation commitments
- `docs/mcp_tool_design.md` - MCP tool design draft
- `docs/open_source_release_strategy.md` - private-development/public-release policy and Apache-2.0 decision
- `docs/compatibility_matrix.md` - verified/planned hardware support
- `docs/usb_lan_strategy.md` - USB/LAN transport strategy
- `docs/ultra_sigma_ni_visa_notes.md` - Windows/NI-VISA notes
- `docs/hardware_smoke_tests.md` - manual hardware validation steps
- `docs/vendor_references.md` - public-safe vendor reference notes
- `src/scope_mcp/drivers/rigol_dho804d_visa.py` - imported working DHO804D USB/VISA helper
- `skill/scope-mcp/SKILL.md` - skill draft

Local-only handoff notes, commercial notes, and downloaded vendor manuals may exist under `.private/`. They are not part of the public repository.

## Development Notes

Prefer small, testable steps:

1. Preserve the existing DHO804D USB helper behavior.
2. Extract transport-independent driver code.
3. Add LAN transport.
4. Add MCP tools around stable driver calls.
5. Improve skill guidance after tools exist.

When adding code, keep outputs structured and agent-friendly.

