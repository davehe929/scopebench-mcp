# Product Scope

## One-Sentence Positioning

`scopebench-mcp` lets AI agents use oscilloscopes through MCP: connect, configure, acquire waveforms, and return structured measurement evidence.

## Initial Target

The first target is RIGOL DHO800 series, verified on DHO804D. DHO900 and other RIGOL series can be added once the driver shape is stable.

## Core Principle

Keep the project scoped to oscilloscopes. Do not turn it into a generic AI lab platform in the first phase.

## Primary Users

- Hardware engineers who already own a supported scope.
- AI/coding-agent users doing board bring-up.
- Makers and embedded developers who want reproducible measurement captures.

## Useful Outcomes

- AI can read a live waveform without the user manually exporting CSV.
- AI can adjust basic oscilloscope settings with conservative defaults.
- AI can save a capture report with settings, waveform summary, data path, and screen/preview image path.
- AI can compare captures across firmware or hardware revisions.

## Open Source Notes

Repository/package name: `scopebench-mcp`.

Suggested tagline:

```text
MCP server + skill for AI-controlled oscilloscopes.
```

Initial README note:

```text
Initial support: RIGOL DHO800 series over USB/LAN.
```

Use trademark caution:

```text
This project is not affiliated with RIGOL. RIGOL is a trademark of its owner.
```

