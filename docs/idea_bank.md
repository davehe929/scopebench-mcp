# Idea Bank

This file collects early ideas that are not yet decisions, roadmap commitments, or stable design requirements.

Move an idea into `development_plan.md`, `roadmap.md`, or a dedicated design document only after it becomes concrete enough to implement or document for users.

## Capture And Evidence

- Treat a capture as an evidence package, not just waveform samples.
- Include both data and image artifacts whenever possible.
- Explore whether AI agents can use scope screenshots as a compact visual summary before reading full waveform data.
- Compare direct scope screenshots with locally rendered waveform previews for AI interpretation quality.
- Consider storing a small downsampled preview array in metadata for quick plotting by clients.
- Consider adding a human-readable Markdown capture report next to JSON metadata.
- Compare direct DHO800 `:DISPlay:DATA?` screenshots with local rendered previews for AI interpretation quality.

## AI Workflow

- Build default agent workflows for common hardware bring-up tasks:
  - PWM verification
  - reset pulse timing
  - power rail startup
  - UART-like activity check
  - audio-level signal check
- Let the skill teach agents to ask for signal expectations before changing settings.
- Add reusable prompts for interpreting capture evidence.
- Explore whether the MCP server should expose a "suggest next scope settings" helper, or whether that should remain only in the skill.

## Safety And Trust

- Add a short safety checklist to the skill for high-voltage, motor drive, battery pack, high-current, and non-isolated measurements.
- Consider a tool-level `safety_context` input that lets the caller declare whether a measurement is low-voltage isolated, unknown, or high-risk.
- Consider refusing or warning on risky workflows unless the user has explicitly confirmed physical safety.
- Keep wording clear that the tool can control the scope but cannot verify physical wiring safety.

## Transports

- Add Linux USBTMC support through `/dev/usbtmcN`.
- Evaluate `pyvisa-py` plus libusb as an optional cross-platform USB transport.
- Investigate whether common RIGOL LAN ports differ by series or firmware.
- Consider a simple LAN connection test tool before full discovery.
- Defer complex network auto-discovery until manual LAN mode is stable.

## RIGOL Support

- Start with DHO804D as the validation device.
- Expand carefully to DHO800 and DHO900 after the driver shape stabilizes.
- Keep a compatibility matrix with model, firmware, transport, tested commands, and known limitations.
- Avoid claiming support for a model until basic identify/status/acquire-screen workflows have been tested.

## MCP And Client Experience

- Decide whether stdio or Streamable HTTP should be the primary documented transport for first-time users.
- Provide sample MCP client configuration files.
- Add a fake/simulated transport for CI and MCP tool demos without hardware.
- Consider a resource that lists recent capture files and metadata.
- Consider a prompt template exposed by the MCP server for "analyze this capture".
- Explore whether acquisition configuration should be a separate tool or bundled into higher-level capture workflows.

## File Formats

- CSV is easy for users and agents, but large captures may need a more efficient format later.
- Consider optional NPY or Parquet for large data if dependencies remain reasonable.
- Keep JSON metadata stable and versioned.
- Include enough metadata to reproduce the capture context: identity, firmware, transport, channel config, timebase, trigger, acquisition mode, waveform preamble, and file hashes.

## Documentation And Examples

- Add a "known good first capture" walkthrough for DHO804D.
- Add example reports with waveform image, metadata, and summary.
- Document vendor manual references with official links and checksums instead of committing PDFs.
- Add troubleshooting pages for VISA DLL missing, USBTMC driver issues, LAN connection timeouts, and waveform read timeouts.
