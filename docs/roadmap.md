# Roadmap

## P0 - Project Seed

- Import the tested DHO804D VISA helper.
- Preserve field notes from the initial DHO804D validation.
- Define MCP + skill architecture.
- Define first tool schema and capture report shape.

## P1 - RIGOL Driver Core

- Extract transport-independent SCPI driver from the existing helper.
- Add a common transport interface: `write`, `query`, `read_binary_block`.
- Keep USB VISA support working on Windows through the existing `visa64.dll` path.
- Add LAN TCP SCPI support with manual host/port configuration; keep the default port configurable until DHO800 behavior is verified.
- Return structured Python objects instead of only printing CLI output.
- Keep `rigol_dho804d_visa.py` as a compatibility wrapper for the existing verified commands.

## P2 - MCP Server MVP

Use the official MCP Python SDK for the server layer. Keep the driver and transport layers usable without MCP-specific imports.

Expose tools such as:

- `scope_list`
- `scope_identify`
- `scope_status`
- `scope_configure_channel`
- `scope_configure_timebase`
- `scope_configure_trigger`
- `scope_autoscale`
- `scope_acquire_screen`
- `scope_save_waveform`

Each tool should return concise JSON plus file paths for large data.

## P3 - Skill MVP

Create a Codex skill that teaches AI agents:

- How to discover/connect to the scope.
- When to use screen waveform, stopped memory, or instrument measurements.
- How to avoid reading huge memory captures into chat.
- How to choose conservative defaults.
- What physical safety assumptions must remain with the user.

## P4 - Evidence Reports

- Save capture metadata as JSON.
- Save waveform as CSV and optionally NPY.
- Save oscilloscope screen images when supported, or render waveform preview PNGs from captured data.
- Include model, serial, firmware, transport, timebase, trigger, channel config, and measurement summary.
- Add examples for PWM, power rail startup, reset pulse, UART-like signal, and audio-level signal.

Deep memory capture should be intentional and chunked. The first MCP MVP should limit point counts and avoid unrestricted 25 Mpts style reads.

## P5 - RIGOL Series Expansion

After DHO800 works reliably:

- Test DHO900.
- Test other RIGOL DS/MSO series if hardware is available.
- Keep compatibility data in `docs/compatibility_matrix.md`.


