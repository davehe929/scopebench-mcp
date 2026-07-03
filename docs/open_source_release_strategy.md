# Open Source Release Strategy

This project should start as a private development repository and become public only when the first useful release is ready.

## Platform

Use GitHub as the primary public open-source platform.

Reasons:

- MCP, AI agent, and Python tooling communities are centered on GitHub.
- GitHub Issues, Actions, Releases, and tags are familiar to open-source users.
- Future PyPI publishing and CI integration are easiest from GitHub.

A Gitee mirror can be added later if useful for access in China, but GitHub should remain the primary source of truth.

## License

Use Apache License 2.0 for the public project.

Rationale:

- The project is infrastructure for tools, agents, and lab workflows.
- Apache-2.0 is permissive and allows commercial use, modification, redistribution, and closed-source integration.
- It includes an explicit patent license, which makes adoption easier for companies, labs, hardware vendors, and larger organizations.
- It keeps the project friendly to commercial and open-source users while making the legal boundary clearer than MIT for institutional adopters.

Add the standard Apache-2.0 `LICENSE` file before the first public release.

## Repository Model

Use two repository roles:

```text
private development repository
  -> full local history, small commits, experiments, internal notes

public repository
  -> clean version snapshots, release tags, public docs only
```

The private development repository may contain frequent small commits and short-lived feature branches. These commits do not need to be visible to the public.

The public repository should show only curated, larger version commits and release tags.

## Before First Public Release

Before publishing:

1. Verify `.private/` is ignored and not present in public history.
2. Verify downloaded vendor PDFs, CHM files, installers, or other redistributed vendor files are not included.
3. Keep vendor references as official links, versions, and checksums in `docs/vendor_references.md`.
4. Verify no commercial strategy notes, internal handoff notes, or private planning files are in the public tree.
5. Add Apache-2.0 `LICENSE`.
6. Add or update README quickstart, safety boundary, compatibility matrix, and hardware smoke test docs.
7. Run no-hardware tests.
8. Run hardware smoke tests for any support claims.

Then create a clean public repository from the prepared working tree with a single initial public commit:

```text
chore: initial public release
```

Tag the first public release with the version that users actually receive:

```text
v0.3.1
```

The earlier `v0.1.0`, `v0.2.0`, and `v0.3.0` labels were private development
milestones. Do not recreate them as public releases merely to make the public
repository start at 0.1.0. Version numbers describe product maturity, not the
number of releases visible in a repository.

## After Public Release

Continue private development in the private repository. Publish public updates as curated snapshots.

Recommended public history shape:

```text
main
  chore: initial public release       tag: v0.3.1
  release: v0.4.0                     tag: v0.4.0
  release: v0.5.0                     tag: v0.5.0
```

Public `main` should stay clean and readable. Avoid pushing every private development commit to the public repository.

## Public Merge Policy

If the public repository accepts external pull requests:

- use squash merge by default
- avoid merge commits for ordinary PRs
- avoid exposing noisy intermediate commits on `main`
- keep release commits and tags clear

This preserves a clean public history while still allowing community contributions.

## Version Plan

The local USB/VISA checkpoint is tagged `usb-mvp-20260626`. Since then, the
same DHO804D has also passed LAN TCP SCPI parity validation, direct screenshot,
configuration, measurement, acquisition-control, autoscale, and bounded memory
capture smoke tests.

The first curated public release includes the current verified USB+LAN feature
set instead of publishing the older capability slices as separate releases:

- `v0.3.1` (first public release): verified DHO804D USB/VISA and LAN TCP SCPI,
  MCP tools, screenshots, capture reports, measurements, configuration,
  acquisition control, bounded stopped-memory capture, multi-channel and timing
  evidence, optional LAN WebControl, chunked deep-memory evidence, statistical
  measurements, pulse-width trigger composition, read-only USB-to-LAN address
  bootstrap, and client-compatibility fixes.
- `v1.0.0`: stable documented release with a broader tested compatibility
  matrix.

Do not tag a release as supporting hardware or transports that have not been tested.

## Public Positioning

Use cautious wording:

```text
scopebench-mcp is an open-source MCP server and skill for AI-controlled oscilloscopes.
Initial target: RIGOL DHO800 series, validated with DHO804D.
```

Include trademark caution:

```text
This project is not affiliated with RIGOL. RIGOL is a trademark of its owner.
```
