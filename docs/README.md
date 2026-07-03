# Documentation Index

This directory keeps the public project notes for `scopebench-mcp`: goals, roadmap, hardware notes, tool design, capture evidence shape, and skill guidance.

## Start Here

- `project_brief_zh.md`
  中文总纲：项目目标、为什么是 MCP + skill、当前已有基础、第一版范围、安全边界和下一步。

- `roadmap.md`
  Implementation roadmap from project seed to MCP MVP.

- `development_plan.md`
  Goals, architecture, technical decisions, milestones, and open questions for implementation.

- `mcp_tool_design.md`
  MCP tool names, inputs, and response-shape draft.

- `client_platform_compatibility.md`
  MCP client, Agent Skill, macOS, and hardware-transport compatibility boundaries.

## Project Notes

- `product_scope.md`
  Product scope and positioning.

- `vendor_references.md`
  Public-safe notes for vendor manuals and downloads.

- `hardware_smoke_tests.md`
  Manual hardware validation steps for USB/VISA and LAN.

- `open_source_release_strategy.md`
  Private-development/public-release strategy, GitHub platform choice, Apache-2.0 license decision, and clean public history policy.

- `release_dry_run_20260626.md`
  Local pre-release dry-run record for the USB/VISA MVP checkpoint.

- `release_dry_run_20260627.md`
  Local pre-release dry-run record for the verified USB+LAN MVP checkpoint.

- `release_notes_v0.2.0.md`
  Release notes for multi-channel observation, synchronized evidence, Router
  LAN validation, and optional WebControl.

- `release_dry_run_20260628_v0.2.0.md`
  Final local package, test, hardware-claim, and public-tree dry run for
  v0.2.0.

- `release_notes_v0.3.0.md`
  Release notes for bounded deep-memory capture, statistical measurement
  sessions, pulse-width-triggered evidence, and client/platform compatibility.

- `release_notes_v0.3.1.md`
  Release notes for client dogfooding, read-only USB-to-LAN bootstrap,
  WebControl event-loop compatibility, and session-scoped automation guidance.

- `release_dry_run_20260702_v0.3.1.md`
  Final local test, package, formal-MCP hardware, and public-tree dry run for
  v0.3.1.

- `release_dry_run_20260629_v0.3.0.md`
  Final local package, test, schema, hardware-claim, compatibility, and
  public-tree dry run for v0.3.0.

## Examples

- `../examples/mcp_client_config.json`
  Minimal MCP client configuration for launching `scopebench-mcp`.

- `../examples/usb_dho804d_flow.md`
  USB/VISA DHO804D discovery, configuration, screenshot, and screen waveform flow.

- `../examples/capture_report_example.md`
  Example response shapes and capture report file layout.

## RIGOL / Hardware Notes

- `rigol_dho804d_scope_notes.md`
  Field notes from the initial DHO804D validation.

- `compatibility_matrix.md`
  Verified and planned RIGOL compatibility matrix.

- `usb_lan_strategy.md`
  USB VISA and LAN TCP SCPI transport strategy.

- `ultra_sigma_ni_visa_notes.md`
  Ultra Sigma, NI-VISA, Windows compatibility warning, and driver notes.

## Local-Only Notes

Internal planning notes, handoff notes, and downloaded vendor manuals can live under `.private/` during development. That directory is ignored and should not be published with the open-source repository.
