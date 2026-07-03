# v0.3.1 Release Audit - 2026-07-04

Status: renamed package audit, final exact-name availability recheck, tag
selection, and new-name consumer retests passed; final public release is
blocked only on repository/package publication.

## Public Identity

- Distribution: `scopebench-mcp`
- Python import package: `scopebench_mcp`
- CLI: `scopebench-mcp`
- Skill export CLI: `scopebench-mcp-skill`
- Canonical Skill: `skill/scopebench-mcp/SKILL.md`
- MCP server name: `FastMCP("scopebench-mcp")`

The previous working name `scope-mcp` is occupied by an unrelated PyPI project
and must not be used for public install instructions.

Read-only registry checks on 2026-07-04:

- PyPI JSON API for `scopebench-mcp`: `{"message": "Not Found"}`.
- TestPyPI JSON API for `scopebench-mcp`: `{"message": "Not Found"}`.
- GitHub repository search for `scopebench-mcp` in repository names:
  `total_count: 0`.

The PyPI project HTML page returned a client challenge page with HTTP 200, so
the JSON API result is the availability evidence used for this audit.

Final exact-name recheck before committing this release audit on 2026-07-04
returned the same results:

- PyPI JSON API for `scopebench-mcp`: `{"message": "Not Found"}`.
- TestPyPI JSON API for `scopebench-mcp`: `{"message": "Not Found"}`.
- GitHub repository search for `scopebench-mcp` in repository names:
  `total_count: 0`, `incomplete_results: false`.

## Clean Audit Environment

The project `.venv` was not used as release evidence because it had been used
before and after the rename. A fresh private audit environment was created at:

```text
.private/audit/release_audit_venv_20260704_scopebench/
```

That environment installed `build`, `twine`, and `PyYAML`, then ran the release
checks below.

## No-Hardware Verification

Using the clean audit environment with `PYTHONPATH=src`:

- `python -m unittest discover -s tests`: ran 163 tests; OK, 5 skipped because
  the audit environment did not install the optional MCP SDK.
- `python -m compileall -q src tests`: passed.
- `python -m pip check`: no broken requirements.
- `git diff --check`: passed.

## Package Verification

Fresh artifacts were rebuilt after the final exact-name availability recheck
and bilingual README update under:

```text
.private/audit/scopebench_final_dist_20260704_bilingual_readme/
```

Artifacts:

```text
scopebench_mcp-0.3.1-py3-none-any.whl
SHA256 535C264906357349134E6968BC3AB5C597919ED94237493C30B1B30DC6719422
```

`twine check` passed for both the wheel and sdist. The sdist hash should be
recorded in the release bundle's external `SHA256SUMS` after documentation is
frozen, because this dry-run document itself is included in the sdist.

Wheel metadata reports:

```text
Name: scopebench-mcp
Version: 0.3.1
```

Wheel console scripts:

```text
scopebench-mcp = scopebench_mcp.__main__:main
scopebench-mcp-skill = scopebench_mcp.skill_bundle:main
```

The wheel contains the bundled Skill at:

```text
scopebench_mcp/_bundled_skill/scopebench-mcp/SKILL.md
```

Wheel and sdist manifest/path checks found no `.private/` directory, `.codex/`
directory, `captures/` directory, `docs/handoff_current.md`, old `scope_mcp/`
package path, or old `skill/scope-mcp` path. The sdist contains only the v0.3.1
release dry-run and release notes from the public release documentation set.

## Skill Verification

The canonical Skill passed the `skill-creator` `quick_validate.py` check.

The built wheel was installed into a separate clean smoke-test environment at:

```text
.private/audit/install_smoke_venv_20260704_scopebench/
```

`scopebench-mcp-skill` exported the bundled Skill to:

```text
.private/audit/install_smoke_skill_export_20260704_scopebench/
```

The exported `SKILL.md` hash matched the repository canonical Skill:

```text
B27295E5D7E75B9FBBD2A189EE119849CD5DCEAD248CF2C0F45A492EA63F61DB
```

The exported Skill also passed `quick_validate.py`.

## Installed-Wheel Smoke

The wheel plus MCP extra was installed into the clean smoke-test environment:

```text
scopebench_mcp-0.3.1-py3-none-any.whl[mcp]
```

Smoke checks passed:

- `scopebench-mcp.exe` exists.
- `scopebench-mcp-skill.exe` exists.
- old `scope-mcp.exe` does not exist.
- installed metadata reports `scopebench-mcp 0.3.1`.
- `scopebench_mcp.mcp_server.create_server().list_tools()` registered 24 tools.
- `scope_network_status` is present.
- `pip check` reports no broken requirements.

No oscilloscope hardware was accessed during this audit.

## Hardware Evidence Status

The formal DHO804D MCP hardware gate passed on 2026-07-02 before the public
rename. It remains evidence for the underlying implementation behavior:

- USB discovery and identity matched the validated DHO804D.
- `scope_network_status` read the LAN address and matched USB/LAN identity over
  raw SCPI port `5555`.
- Authorized AUTO, measurement, evidence capture, restoration, and read-only
  WebControl capture passed through a fresh candidate-wheel stdio MCP server.

After the public rename, fresh consumer/client retests used the release bundle
under `.private/releases/scopebench-mcp-v0.3.1/`:

- Qoder with DeepSeek V4 Pro: PASS. A clean venv installed the wheel, used
  `scopebench-mcp.exe`, loaded `skill/scopebench-mcp/SKILL.md`, registered 24
  tools including `scope_network_status`, verified no old `scope-mcp.exe` was
  present, completed the DHO804D USB workflow, verified USB/LAN identity, ran
  autoscale, measured a valid 1 kHz signal, saved evidence files, and reported
  no front-panel error. Qoder noted one environment-specific issue: relative
  default `captures` output was denied by the Windows sandbox, while an
  explicit absolute capture path worked.
- CodeBuddy with its default Claude-backed model: PASS based on operator
  observation and screenshots. It configured the new MCP server, registered 24
  tools including `scope_network_status`, waited for user physical-setup
  confirmation, then completed identify, status, network status, autoscale,
  CH1/CH2 measurement, CH1/CH2 screen evidence, and RUN restore/check.
- Antigravity with Gemini 3.1 Pro: PASS. A clean venv installed the release
  wheel, used `scopebench-mcp.exe`, loaded the new Skill, confirmed no old
  command was on PATH, registered 24 tools including `scope_network_status`,
  completed USB identity, USB-to-LAN verification, LAN autoscale, LAN
  measurements, LAN screen evidence, and RUN restore with no reported
  front-panel or communication errors.
- Trae Work with Doubao Seed 2.1 Pro: INCOMPLETE, not a release failure. A clean
  venv installed the wheel, verified the new command names, started the MCP
  server, registered 24 tools, and loaded the Skill. Hardware communication was
  blocked by that host's incomplete/broken system VISA runtime:
  `viOpenDefaultRM()` raised an access violation before any meaningful
  instrument workflow could run.

## Remaining Release Work

Tag decision complete: public tag `v0.3.1` is the final public release tag
and points to the release commit containing this audit.

1. Push the public repository branch and tag.
2. Publish or upload the package artifacts from the release bundle.
3. If publication is delayed, recheck PyPI, TestPyPI, and GitHub exact-name
   availability for `scopebench-mcp` again immediately before registration or
   upload.

## Current Conclusion

The renamed package artifacts, no-hardware release checks, and new-name
consumer retests pass. The remaining release work is publication packaging and
upload only.
