---
name: scope-mcp
description: Use when an AI agent needs to control a supported oscilloscope through the scope-mcp MCP server, configure channels/timebase/trigger, acquire waveform data, or interpret captured oscilloscope evidence.
---

# scope-mcp Skill Draft

Use this skill when the user asks you to use an oscilloscope through `scope-mcp`.

## Core Rule

The MCP server controls the instrument. This skill tells you how to use those tools safely and effectively.

## Default Workflow

1. Confirm what the user connected: channel, signal name, expected voltage range, expected frequency or event.
2. Call `scope_list` or `scope_identify`.
3. Call `scope_status` before changing settings or acquiring data.
4. Use conservative channel scale and trigger settings.
5. Prefer `scope_acquire_screen` with a small point count first.
6. Save raw waveform data, metadata, and a screen/preview image to files; return summary statistics and paths in the conversation.
7. Only use memory-depth captures when the user needs a rare event, long history, or stopped acquisition.

## Current Tools

- `scope_list`: list USB resources or return a configured LAN target. LAN targets are not verified unless the tool response says so.
- `scope_identify`: query and parse `*IDN?`.
- `scope_status`: read trigger, timebase, acquisition, and channel status.
- `scope_acquire_screen`: read a limited screen waveform, save CSV/metadata/local preview files, try to save a real scope screen image, and return concise evidence.

Memory waveform capture is planned but not implemented in the current tool set. Do not call `scope_acquire_memory` unless the tool is actually available.

## Do Not

- Do not assume physical probing is safe.
- Do not read millions of samples into the chat response.
- Do not silently change risky settings when the signal may be high voltage or non-isolated.
- Do not treat autoscale as the final answer; use it as a starting point, then read back the resulting settings.

## Capture Strategy

Use screen waveform for quick checks:

- continuity of signal
- approximate voltage range
- frequency estimate
- trigger sanity
- smoke tests

Use memory waveform only when needed:

- startup transient
- rare glitch
- long acquisition
- detailed edge timing

Future memory waveform tools should first check trigger/acquisition status. Memory capture should be done from a stopped acquisition for consistent data. If the scope is running or waiting for trigger, stop acquisition first when the user has asked for a memory capture; after capture, resume only if that is appropriate for the task.

Large captures must be saved to files, with only summaries returned to the user.

Prefer capture reports that include images. `screen_image` is the real oscilloscope display when direct screenshot capture succeeds; `preview_image` is the local waveform rendering and is always useful as a fallback. The real scope screenshot is better for graticule, channel markers, trigger level, measurements, and menus. The rendered preview is better for quick portable review of the acquired samples.

## Useful Summary Fields

- channel
- point count
- time span
- sample interval
- min voltage
- max voltage
- Vpp
- mean
- frequency estimate if reliable
- trigger status
- channel scale and offset
- timebase scale
- waveform data path
- metadata path
- preview image path
- screen image path when available

## Safety Boundary

The user is responsible for physical wiring, probe ground, voltage limits, isolation, and power state. If a measurement involves mains voltage, motor drive, battery packs, high current, or non-isolated supplies, stop and ask for explicit safety confirmation.

