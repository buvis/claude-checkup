---
prd: docs/dev/project-management/prds/wip/00005-audit-mcp-servers-where-they-live-v1.md
review: 1
date: 2026-12-24
head_sha: e41a041b794ff734213996e545717be50467f43c
codex_thread_id: 01a2a8ae-0165-77f1-9d32-e9697349bcb6
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 896de0d5
  carl: 69131db3
---

# Review: 00005-audit-mcp-servers-where-they-live-v1

Diff range: `9675b04693beb646239a610bb3d5d431e57fe350..e41a041b794ff734213996e545717be50467f43c`

codex_rung_guard: not fired

## Review Summary

Reviewed: 5 completed tasks against PRD 00005. No critical finding, three high findings.

- Alice, Blake and Bob (codex) completed.
- Carl failed twice with exit 1: backend copilot, model gemini-3.8-flash, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- All three high findings were reproduced with a script against HEAD: each one ends `run()` with a traceback.
- The test counts were read by hand from the `dev/bin/release-checks` log. autopilot could not parse the pytest summary format, so it wrote no counts itself.
- Consolidation came from the script, then six rows were folded by hand into the row that names the same defect in other words: malformed server entry, malformed install record, `_load` exceptions, duplicated settings paths, duplicated test helpers, plugin tool prefix. Consensus was raised to match.
- The fail-first replay line was absorbed into the row that names the same tests (finder `mech-check`).
- Verification queue: none written. Bob's one VERIFY item names no runnable command (not queued: command shape).

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [3/3] | 🟠 | One malformed server entry crashes the whole audit, so every finding is lost. Reproduced with `"command": null` (TypeError), `"args": 5` (TypeError) and `"env": ["A=1"]` (AttributeError) in the project `.mcp.json`. The new iterator now feeds `check_mcp` from repo-controlled and third-party files without validating entries. `check_mcp` is to stay unchanged, so validate in the iterator or caller and surface a finding | skills/audit-config/scripts/checks_security.py:137 | general | ALICE, BLAKE, BOB |
| R2 | [3/3] | 🟡 | A non-object install record (`{"plugins":{"a@m":["x"]}}`) raises AttributeError, and a non-string `version` raises TypeError, so the audit crashes instead of reporting the manifest (both reproduced). This path is new because audit-config did not read installed plugins before; validate the records next to the existing `plugins` dict check and report them as unparseable | skills/audit-config/scripts/checks_security.py:116 | 1 | ALICE, BLAKE, BOB |
| R3 | [2/3] | 🟠 | `_load` raises `ValueError` or `RecursionError` on the same oversized integers and deeply nested JSON covered by the iterator tests. The audit stops before the iterator reports HIGH. Match `_read_object` exception handling and add `run()` regression tests. | skills/audit-config/scripts/audit_config.py:34 | 3 | BLAKE, BOB |
| R4 | [2/3] | 🟡 | Step 1 gives a per-project jq command that needs `<path>` but no way to list the project paths, and also forbids reading the whole file. The prose audit can miss servers that the script (which scans every project) reports; replace it with one command that emits each project path with its mcpServers keys | skills/audit-mcp-health/SKILL.md:24 | 4 | ALICE, BLAKE |
| R5 | [2/3] | 🟡 | The run-level settings env test checks the file label only for the global finding, so a wrong label on the project `env.CI_PAT` finding would still pass; assert the full (severity, title, file) tuples | skills/audit-config/scripts/test_audit_config.py:156 | 3 | ALICE, BOB |
| R6 | [2/3] | 🟡 | The four settings (label, path) pairs are now written twice, in run()'s per_file list and in _mcp_containers, so labels or paths can drift apart. Define them once in a small helper in checks_security and use it in both places | skills/audit-config/scripts/checks_security.py:92 | 3 | ALICE, BOB |
| R7 | [2/3] | 🟡 | The `home` fixture and the `_write`, `_plugin_manifest` and `_install` helpers are copied between test_checks.py and test_audit_config.py; move them into the existing conftest.py as fixtures | skills/audit-config/scripts/test_audit_config.py:13 | 3 | ALICE, BOB |
| R8 | [2/3] | 🟡 | Step 1 now gathers plugin servers, but Step 2 gives no `mcp__plugin_<plugin>_<server>__*` prefix rule. An agent matching on the server name counts 0 tools, marks a working plugin server Disconnected and advises removing it | skills/audit-mcp-health/SKILL.md:39 | general | BLAKE, BOB |
| R9 | [2/3] | ⚪ | The Step 3 heading still reads "Check session usage history" although the step now says usage is not tracked and checks nothing | skills/audit-mcp-health/SKILL.md:51 | 5 | ALICE, BLAKE |
| R10 | [1/3] | 🟠 | Non-object settings `mcpServers` can still crash `_duplicate_mcp` after the iterator records INFO. Treat non-dict values as empty mappings during duplicate comparison and test a list containing an object. | skills/audit-config/scripts/checks_settings.py:42 | 3 | BOB |
| R11 | [1/3] | 🟡 | With `CLAUDE_CONFIG_DIR` (or `--config-dir`) set to `~/.claude`, the script reads `~/.claude.json`, but the skill says the user file is then `$CLAUDE_CONFIG_DIR/.claude.json`. Script and skill disagree, and one of them silently misses the servers. The `jq` commands (SKILL.md:23-24) also hardcode `~/.claude.json` | skills/audit-config/scripts/checks_security.py:101 | general | BLAKE |
| R12 | [1/3] | 🟡 | The signature differs from the spec. The spec exports `iter_mcp_sources(config, project_dir)`, but the code requires a third `problems` accumulator, and a test pins the TypeError without it (test_checks.py:688) | skills/audit-config/scripts/checks_security.py:128 | general | BLAKE |
| R13 | [1/3] | 🟡 | The plugin manifest is validated, then reopened without exception handling. A concurrent rewrite can invalidate the first check. Handle decoding and shape errors from `read_installed_plugins` and report the existing HIGH finding. | skills/audit-config/scripts/checks_security.py:119 | 1 | BOB |
| R14 | [1/3] | ⚪ | The audit-config skill still says it audits "settings.json (global + project)", but it now also reads .claude.json, .mcp.json and plugin manifests | skills/audit-config/SKILL.md:11 | 3 | ALICE |
| R15 | [1/3] | ⚪ | The CHANGELOG line does not mention the new HIGH "audit input unparseable; results incomplete" finding that users will now see for broken config files | CHANGELOG.md:20 | 3 | ALICE |
| R16 | [1/3] | ⚪ | The script labels plugin findings `plugin:<name>@<marketplace>`, while the skill and CHANGELOG say `plugin:<name>` | skills/audit-config/scripts/checks_security.py:124 | general | BLAKE |
| R17 | [1/3] | ⚪ | Unspecified additions: a new INFO finding "mcpServers is not an inline object; not scanned", and a new `jq` runtime dependency in the skill with no fallback | skills/audit-mcp-health/SKILL.md:23 | general | BLAKE |
| R18 | [1/3] | ⚪ | Only the first install record per plugin is used. A plugin installed at several scopes with different versions has its other active manifests skipped silently | lib/plugins.py:50 | general | BLAKE |
| R19 | [1/3] | ⚪ | PRD gap: a plugin-root `.mcp.json` is not enumerated, and HTTP server `headers` (for example Bearer tokens in `.claude.json` or `.mcp.json`) are not secret-scanned | skills/audit-config/scripts/checks_security.py:36 | general | BLAKE |
| R20 | [1/3] | ⚪ | The docstring says settings files are parsed once. Both `_load` and `_mcp_containers` parse them. Remove “once”. | skills/audit-config/scripts/audit_config.py:4 | 3 | BOB |
| R21 | [1/3] | ⚪ | The mechanical replay confirms `test_run_reports_settings_mcp_server_exactly_once` and `test_run_with_empty_sources_has_no_mcp_findings` pass against the base. Both preserve existing behavior required by the PRD, so retain them as regression tests. | skills/audit-config/scripts/test_audit_config.py:159 | 3 | BOB, mech-check |

## Alice

[ALICE] 🟡 One malformed server entry in a newly scanned source (.claude.json, .mcp.json, plugin manifest) now aborts the whole config audit: `"command": null` raises TypeError and a list `env` raises AttributeError (both reproduced). The design doc records this as out of scope; it can be fixed without editing check_mcp, by filtering or reporting bad entries before the call | File: skills/audit-config/scripts/audit_config.py:73 | Task: 3
[ALICE] 🟡 A non-object install record (`{"plugins":{"a@m":["x"]}}`) raises AttributeError, and a non-string `version` raises TypeError, so the audit crashes instead of reporting the manifest (both reproduced). This path is new because audit-config did not read installed plugins before; validate the records next to the existing `plugins` dict check and report them as unparseable | File: skills/audit-config/scripts/checks_security.py:116 | Task: 1
[ALICE] 🟡 Step 1 gives a per-project jq command that needs `<path>` but no way to list the project paths, and also forbids reading the whole file. The prose audit can miss servers that the script (which scans every project) reports; replace it with one command that emits each project path with its mcpServers keys | File: skills/audit-mcp-health/SKILL.md:24 | Task: 4
[ALICE] 🟡 The four settings (label, path) pairs are now written twice, in run()'s per_file list and in _mcp_containers, so labels or paths can drift apart. Define them once in a small helper in checks_security and use it in both places | File: skills/audit-config/scripts/checks_security.py:92 | Task: 3
[ALICE] 🟡 The `home` fixture and the `_write`, `_plugin_manifest` and `_install` helpers are copied between test_checks.py and test_audit_config.py; move them into the existing conftest.py as fixtures | File: skills/audit-config/scripts/test_audit_config.py:13 | Task: 3
[ALICE] ⚪ The run-level settings env test checks the file label only for the global finding, so a wrong label on the project `env.CI_PAT` finding would still pass; assert the full (severity, title, file) tuples | File: skills/audit-config/scripts/test_audit_config.py:156 | Task: 3
[ALICE] ⚪ The Step 3 heading still reads "Check session usage history" although the step now says usage is not tracked and checks nothing | File: skills/audit-mcp-health/SKILL.md:51 | Task: 5
[ALICE] ⚪ The audit-config skill still says it audits "settings.json (global + project)", but it now also reads .claude.json, .mcp.json and plugin manifests | File: skills/audit-config/SKILL.md:11 | Task: 3
[ALICE] ⚪ The CHANGELOG line does not mention the new HIGH "audit input unparseable; results incomplete" finding that users will now see for broken config files | File: CHANGELOG.md:20 | Task: 3

R1: pass
R2: pass
R3: pass
R4: pass
R6: pass
R7: fail
R8: pass
R9: pass
R10: pass
R11: pass
R12: pass
R13: pass

## Blake

[BLAKE] 🟠 One malformed server entry crashes the whole audit, so every finding is lost. Reproduced with `"command": null` (TypeError), `"args": 5` (TypeError) and `"env": ["A=1"]` (AttributeError) in the project `.mcp.json`. The new iterator now feeds `check_mcp` from repo-controlled and third-party files without validating entries. `check_mcp` is to stay unchanged, so validate in the iterator or caller and surface a finding | File: skills/audit-config/scripts/checks_security.py:137 | Task: general
[BLAKE] 🟡 A malformed install record crashes audit-config with a traceback. Reproduced with `{"plugins":{"p@m":["junk"]}}` (AttributeError) and `"version": 2` (TypeError at the path join, checks_security.py:122). Only the type of the top-level `plugins` object is checked. The unguarded `iterdir()` calls in the same helper are also newly reachable from this audit | File: lib/plugins.py:71 | Task: general
[BLAKE] 🟡 With `CLAUDE_CONFIG_DIR` (or `--config-dir`) set to `~/.claude`, the script reads `~/.claude.json`, but the skill says the user file is then `$CLAUDE_CONFIG_DIR/.claude.json`. Script and skill disagree, and one of them silently misses the servers. The `jq` commands (SKILL.md:23-24) also hardcode `~/.claude.json` | File: skills/audit-config/scripts/checks_security.py:101 | Task: general
[BLAKE] 🟡 Step 1 now gathers plugin servers, but Step 2 gives no `mcp__plugin_<plugin>_<server>__*` prefix rule. An agent matching on the server name counts 0 tools, marks a working plugin server Disconnected and advises removing it | File: skills/audit-mcp-health/SKILL.md:39 | Task: general
[BLAKE] 🟡 The skill cannot enumerate per-project servers as the script does. Its `jq` command needs a `<path>`, nothing says which paths (cwd or all) or how to list them, and it forbids reading the whole file | File: skills/audit-mcp-health/SKILL.md:24 | Task: general
[BLAKE] 🟡 The signature differs from the spec. The spec exports `iter_mcp_sources(config, project_dir)`, but the code requires a third `problems` accumulator, and a test pins the TypeError without it (test_checks.py:688) | File: skills/audit-config/scripts/checks_security.py:128 | Task: general
[BLAKE] ⚪ `_load` does not catch RecursionError or a plain ValueError. A settings file with a 5000-digit integer crashes `run()` before the iterator can report it as unparseable (reproduced). The tests cover this only at iterator level | File: skills/audit-config/scripts/audit_config.py:34 | Task: general
[BLAKE] ⚪ Step 3 says to "skip the never-used category in Step 5", but Step 5 has no such category (dangling reference). The Step 3 heading still says "Check session usage history" | File: skills/audit-mcp-health/SKILL.md:53 | Task: general
[BLAKE] ⚪ The script labels plugin findings `plugin:<name>@<marketplace>`, while the skill and CHANGELOG say `plugin:<name>` | File: skills/audit-config/scripts/checks_security.py:124 | Task: general
[BLAKE] ⚪ Unspecified additions: a new INFO finding "mcpServers is not an inline object; not scanned", and a new `jq` runtime dependency in the skill with no fallback | File: skills/audit-mcp-health/SKILL.md:23 | Task: general
[BLAKE] ⚪ Only the first install record per plugin is used. A plugin installed at several scopes with different versions has its other active manifests skipped silently | File: lib/plugins.py:50 | Task: general
[BLAKE] ⚪ PRD gap: a plugin-root `.mcp.json` is not enumerated, and HTTP server `headers` (for example Bearer tokens in `.claude.json` or `.mcp.json`) are not secret-scanned | File: skills/audit-config/scripts/checks_security.py:36 | Task: general

B1: fail
B2: pass
B3: fail
B4: pass
B5: fail
B6: fail
B7: fail
B8: fail
B9: pass
B10: pass
B11: pass
B12: pass
B13: pass
B14: fail
B15: pass
B16: pass
B17: pass
B18: pass
B19: pass

## Bob

FIX:
- [BOB] 🟠 `_load` raises `ValueError` or `RecursionError` on the same oversized integers and deeply nested JSON covered by the iterator tests. The audit stops before the iterator reports HIGH. Match `_read_object` exception handling and add `run()` regression tests. | File: skills/audit-config/scripts/audit_config.py:34 | Task: 3
- [BOB] 🟠 Non-object settings `mcpServers` can still crash `_duplicate_mcp` after the iterator records INFO. Treat non-dict values as empty mappings during duplicate comparison and test a list containing an object. | File: skills/audit-config/scripts/checks_settings.py:42 | Task: 3
- [BOB] 🟡 The plugin manifest is validated, then reopened without exception handling. A concurrent rewrite can invalidate the first check. Handle decoding and shape errors from `read_installed_plugins` and report the existing HIGH finding. | File: skills/audit-config/scripts/checks_security.py:119 | Task: 1
- [BOB] 🟡 The settings env integration test checks only the global source label and omits both local settings files. Parameterize all four settings paths and assert each complete finding. | File: skills/audit-config/scripts/test_audit_config.py:144 | Task: 3
- [BOB] 🟡 Both test modules duplicate `_write`, `_plugin_manifest`, `_install` and HOME setup. Share the fixture construction through common pytest fixtures while preserving HOME isolation. | File: skills/audit-config/scripts/test_checks.py:440 | Task: general
- [BOB] 🟡 `run` reaches 50 lines against the project requirement of fewer than 50. Share the ordered settings path definitions with the iterator to remove duplicated source declarations. | File: skills/audit-config/scripts/audit_config.py:44 | Task: 3
- [BOB] ⚪ The docstring says settings files are parsed once. Both `_load` and `_mcp_containers` parse them. Remove “once”. | File: skills/audit-config/scripts/audit_config.py:4 | Task: 3

VERIFY:
- [BOB] ⚪ Plugin server names may differ from their live tool prefixes. Compare an enabled plugin manifest’s server key with its registered deferred tool names and confirm Step 2 reports Connected. | File: skills/audit-mcp-health/SKILL.md:34 | Task: 4

KNOWN:
- [BOB] 🟡 Malformed server `command`, `args` or `env` values can terminate the audit. The PRD explicitly preserves `check_mcp` unchanged. | File: skills/audit-config/scripts/checks_security.py:36 | Task: general
- [BOB] 🟡 Malformed install records and non-string versions can still break plugin enumeration. The design records this limitation and retains the existing plugin helpers. | File: skills/audit-config/scripts/checks_security.py:119 | Task: 1
- [BOB] ⚪ The mechanical replay confirms `test_run_reports_settings_mcp_server_exactly_once` and `test_run_with_empty_sources_has_no_mcp_findings` pass against the base. Both preserve existing behavior required by the PRD, so retain them as regression tests. | File: skills/audit-config/scripts/test_audit_config.py:159 | Task: 3

R1: fail
R2: fail
R3: pass
R4: fail
R6: pass
R7: fail
R8: pass
R9: fail
R10: fail
R11: pass
R12: fail
R13: pass
D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

Verdict: 21 findings
Tests: 272 passed, 0 failed, 0 skipped (suite run this cycle)
