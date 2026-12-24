---
prd: docs/dev/project-management/prds/wip/00005-audit-mcp-servers-where-they-live-v1.md
review: 2
date: 2026-12-24
head_sha: f3d048bc6f3927d12d680b3dc9a454194010c4da
codex_thread_id: 01a2a8ae-0165-77f1-9d32-e9697349bcb6
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 12bc6eb7
  carl: d4d6b1f5
---

# Review: 00005-audit-mcp-servers-where-they-live-v1

Diff range: `e41a041b794ff734213996e545717be50467f43c..f3d048bc6f3927d12d680b3dc9a454194010c4da`

codex_rung_guard: not fired

## Review Summary

Incremental review of rework tasks 6 to 9 against PRD 00005. One critical finding, one high finding.

- Alice, Blake and Bob (codex, resumed thread) completed.
- Carl failed twice with exit 1: backend copilot, model gemini-3.8-flash, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- Alice reports the ten cycle 1 fixes resolved as written, on Python 3.10 or later.
- The critical finding was reproduced against HEAD: `/usr/bin/python3` (3.9.6) ends in a TypeError traceback with one ordinary `npx -y` server, and Python 3.15.3 reports that server as HIGH. `git blame` puts both lines in rework commit 469c294. Alice rated it high, Blake critical; the higher rating is kept.
- The `jq` finding was reproduced: a string-valued project entry ends the command with exit 5.
- The test counts were read by hand from the `dev/bin/release-checks` log. autopilot could not parse the pytest summary format, so it wrote no counts itself.
- Consolidation came from the script, then four rows were folded by hand into the row that names the same defect in other words: Python 3.9 crash, non-object server entry, weak test assertions, servers of other projects. Consensus was raised to match.
- Two fail-first replay lines were added as rows (finder `mech-check`).
- Verification queue: none written. No lens raised a VERIFY item.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [2/3] | 🔴 | The audit crashes with `TypeError` on Python 3.9, because `Optional[str]` in PEP 604 form, `Optional[list]` in PEP 604 form and `Optional[dict]` in PEP 604 form are evaluated at runtime inside `isinstance`. Reproduced with macOS `/usr/bin/python3` (3.9.6): exit 1 with one plugin install record, and with one ordinary MCP server. Anyone who installed this plugin has an install record, and README.md:72 asks only for `python3`. It passes on the default newer `python3`, so the green suite does not catch it | skills/audit-config/scripts/checks_security.py:125 | general | ALICE, BLAKE |
| R2 | [2/3] | 🟠 | `audit-mcp-health` now lists servers from every project in `.claude.json`, but Steps 2 and 5 still mark any server with no live tools as Disconnected and advise "check server command/config or remove". Another project's servers cannot load in this session, so working configs are flagged for removal. Servers of disabled plugins are likely flagged the same way, since "active version" is not the same as enabled | skills/audit-mcp-health/SKILL.md:82 | general | BLAKE, BOB |
| R3 | [3/3] | 🟡 | A server entry that is not an object (for example `"x": "npx -y pkg"`) passes through `_drop_malformed`, and `check_mcp` skips it, so no finding says results are incomplete. Report it as malformed, as for wrongly typed fields | skills/audit-config/scripts/checks_security.py:142 | 6 | ALICE, BLAKE, BOB |
| R4 | [2/3] | 🟡 | The new `mcpServers` tests have weak assertions: `!= f"global {filename}"` accepts any wrong project label, and `len(both) > len(one)` accepts any extra finding, not the duplicate-server one. Assert `project .claude/{filename}` and the exact duplicate finding | skills/audit-config/scripts/test_audit_config.py:405 | 7 | ALICE, BOB |
| R5 | [1/3] | 🟡 | With `CLAUDE_CONFIG_DIR` set explicitly to `$HOME/.claude`, the script picks the user file by path equality and reads `~/.claude.json`. SKILL.md says the user file is then `$CLAUDE_CONFIG_DIR/.claude.json`. The script and skill disagree, and the file it skips is skipped silently | skills/audit-config/scripts/checks_security.py:105 | general | BLAKE |
| R6 | [1/3] | 🟡 | Step 1 now depends on `jq`, which the PRD does not name and README Requirements does not list, and no fallback is given. Both commands also hardcode `~/.claude.json`, and the `$CLAUDE_CONFIG_DIR` override comes only after them | skills/audit-mcp-health/SKILL.md:23 | general | BLAKE |
| R7 | [1/3] | 🟡 | The new project query fails on string-valued project entries or `mcpServers` references. Array-valued `mcpServers` produce numeric server names. Filter project entries and server mappings by object type before extracting keys. | skills/audit-mcp-health/SKILL.md:24 | 8 | BOB |
| R8 | [1/3] | 🟡 | The integer boundary tests assume Python always uses a 4300-digit conversion limit. A configured limit changes both expected outcomes. Set the limit explicitly in a fixture and restore its previous value afterward. | skills/audit-config/scripts/test_audit_config.py:326 | 7 | BOB |
| R9 | [1/3] | 🟡 | `_duplicate_mcp` converts each invalid mapping to an empty dictionary before computing an intersection. Return `[]` immediately when either value is not a dictionary. | skills/audit-config/scripts/checks_settings.py:44 | 7 | BOB |
| R10 | [1/3] | 🟡 | 18 touched tests pass against the pre-change code (fail-first replay). They are tests from cycle 1 or earlier that the rework only moved onto shared fixtures | skills/audit-config/scripts/test_audit_config.py | general | mech-check |
| R11 | [1/3] | 🟡 | 75 touched tests pass against the pre-change code (fail-first replay). They are tests from cycle 1 or earlier that the rework only moved onto shared fixtures | skills/audit-config/scripts/test_checks.py | general | mech-check |
| R12 | [1/3] | ⚪ | Unrequested finding types were added: HIGH "malformed field" with field stripping, INFO "mcpServers is not an inline object", and install-record validation | skills/audit-config/scripts/checks_security.py:138 | general | BLAKE |
| R13 | [1/3] | ⚪ | Plugin labels differ: the script emits `plugin:<name>@<marketplace>`, while the skill reports `plugin:<name>`. The Phase 1 exit criterion says skill and script agree on sources | skills/audit-config/scripts/checks_security.py:134 | general | BLAKE |
| R14 | [1/3] | ⚪ | When the audit runs from `$HOME`, the project settings paths are the global settings files. Each server and env finding from them is then reported twice under two labels; only the unparseable-file findings are deduplicated | skills/audit-config/scripts/checks_security.py:90 | general | BLAKE |

### Auto-dismissed (ledger)

- [BLAKE] 🟡 The specified interface is `iter_mcp_sources(config, project_dir)`. The implementation adds a required third parameter `problems`, so the specified call raises `TypeError` (a test asserts this) | File: skills/audit-config/scripts/checks_security.py:153 — single-voice
- [BLAKE] ⚪ PRD gap: a secret in an HTTP or SSE server's `headers` (for example `Authorization: Bearer ...`) is never scanned. Reproduced on the newer `python3`: zero findings | File: skills/audit-config/scripts/checks_security.py:49 — single-voice
- [BLAKE] ⚪ PRD gap: servers that a plugin declares in a plugin-root `.mcp.json` are not enumerated by the script or the skill, despite the "every real source" success metric. I saw no such file in this machine's plugin cache | File: skills/audit-config/scripts/checks_security.py:132 — single-voice

## Alice

[ALICE] 🟠 The rework crashes the whole audit on Python 3.9, the stock macOS `/usr/bin/python3`: `list | None` and `dict | None` are evaluated at runtime (TypeError), and line 125 does the same with `str | None` for every plugin install record. Reproduced with 3.9.6 and one `npx -y` server in `.mcp.json`: HEAD ends in a traceback, e41a041 reports the HIGH finding. README.md:72 asks only for `python3` on PATH, and the suite runs under uv's newer interpreter so it misses this. Use tuples such as `(list, type(None))` in both places | File: skills/audit-config/scripts/checks_security.py:143 | Task: 6
[ALICE] ⚪ A server entry that is not an object (for example `"x": "npx -y pkg"`) passes through `_drop_malformed`, and `check_mcp` skips it, so no finding says results are incomplete. Report it as malformed, as for wrongly typed fields | File: skills/audit-config/scripts/checks_security.py:142 | Task: 6
[ALICE] ⚪ The new `mcpServers` tests have weak assertions: `!= f"global {filename}"` accepts any wrong project label, and `len(both) > len(one)` accepts any extra finding, not the duplicate-server one. Assert `project .claude/{filename}` and the exact duplicate finding | File: skills/audit-config/scripts/test_audit_config.py:405 | Task: 7

R1: pass
R2: pass
R3: pass
R4: fail
R6: pass
R7: pass
R8: pass
R9: fail
R10: pass
R11: pass
R12: pass
R13: pass

## Blake

[BLAKE] 🔴 The audit crashes with `TypeError` on Python 3.9, because `str | None`, `list | None` and `dict | None` are evaluated at runtime inside `isinstance`. Reproduced with macOS `/usr/bin/python3` (3.9.6): exit 1 with one plugin install record, and with one ordinary MCP server. Anyone who installed this plugin has an install record, and README.md:72 asks only for `python3`. It passes on the default newer `python3`, so the green suite does not catch it | File: skills/audit-config/scripts/checks_security.py:125 (also :143) | Task: general
[BLAKE] 🟠 `audit-mcp-health` now lists servers from every project in `.claude.json`, but Steps 2 and 5 still mark any server with no live tools as Disconnected and advise "check server command/config or remove". Another project's servers cannot load in this session, so working configs are flagged for removal. Servers of disabled plugins are likely flagged the same way, since "active version" is not the same as enabled | File: skills/audit-mcp-health/SKILL.md:82 (also :31, :51) | Task: general
[BLAKE] 🟡 With `CLAUDE_CONFIG_DIR` set explicitly to `$HOME/.claude`, the script picks the user file by path equality and reads `~/.claude.json`. SKILL.md says the user file is then `$CLAUDE_CONFIG_DIR/.claude.json`. The script and skill disagree, and the file it skips is skipped silently | File: skills/audit-config/scripts/checks_security.py:105 (vs skills/audit-mcp-health/SKILL.md:28) | Task: general
[BLAKE] 🟡 A server entry that is not an object (for example `"s": "npx -y x"`) is skipped with no finding, so the audit reads as clean. Reproduced: exit 0, zero findings. Wrongly typed fields and a non-object `mcpServers` are reported, but this case is not | File: skills/audit-config/scripts/checks_security.py:142 (also :39) | Task: general
[BLAKE] 🟡 Step 1 now depends on `jq`, which the PRD does not name and README Requirements does not list, and no fallback is given. Both commands also hardcode `~/.claude.json`, and the `$CLAUDE_CONFIG_DIR` override comes only after them | File: skills/audit-mcp-health/SKILL.md:23 | Task: general
[BLAKE] 🟡 The specified interface is `iter_mcp_sources(config, project_dir)`. The implementation adds a required third parameter `problems`, so the specified call raises `TypeError` (a test asserts this) | File: skills/audit-config/scripts/checks_security.py:153 | Task: general
[BLAKE] ⚪ Unrequested finding types were added: HIGH "malformed field" with field stripping, INFO "mcpServers is not an inline object", and install-record validation | File: skills/audit-config/scripts/checks_security.py:138 (also :123, :159) | Task: general
[BLAKE] ⚪ Plugin labels differ: the script emits `plugin:<name>@<marketplace>`, while the skill reports `plugin:<name>`. The Phase 1 exit criterion says skill and script agree on sources | File: skills/audit-config/scripts/checks_security.py:134 (vs skills/audit-mcp-health/SKILL.md:31) | Task: general
[BLAKE] ⚪ When the audit runs from `$HOME`, the project settings paths are the global settings files. Each server and env finding from them is then reported twice under two labels; only the unparseable-file findings are deduplicated | File: skills/audit-config/scripts/checks_security.py:90 | Task: general
[BLAKE] ⚪ PRD gap: a secret in an HTTP or SSE server's `headers` (for example `Authorization: Bearer ...`) is never scanned. Reproduced on the newer `python3`: zero findings | File: skills/audit-config/scripts/checks_security.py:49 | Task: general
[BLAKE] ⚪ PRD gap: servers that a plugin declares in a plugin-root `.mcp.json` are not enumerated by the script or the skill, despite the "every real source" success metric. I saw no such file in this machine's plugin cache | File: skills/audit-config/scripts/checks_security.py:132 | Task: general

B1: fail
B2: pass
B3: fail
B4: pass
B5: pass
B6: fail
B7: fail
B8: fail
B9: pass
B10: pass
B11: pass
B12: pass
B13: pass
B14: pass
B15: pass
B16: pass
B17: pass
B18: pass
B19: pass

## Bob

FIX:
- [BOB] 🟡 `_drop_malformed` passes non-object server entries through unchanged. `check_mcp` silently skips them. Report one HIGH per malformed entry, retain valid siblings and add a regression test. | File: skills/audit-config/scripts/checks_security.py:142 | Task: 6
- [BOB] 🟡 The new project query fails on string-valued project entries or `mcpServers` references. Array-valued `mcpServers` produce numeric server names. Filter project entries and server mappings by object type before extracting keys. | File: skills/audit-mcp-health/SKILL.md:24 | Task: 8
- [BOB] 🟡 Step 1 now enumerates every project, but Step 2 checks every server against the current session. Servers belonging exclusively to other projects can receive false Disconnected findings and removal advice. Mark those connections unknown and exclude them from disconnected findings. | File: skills/audit-mcp-health/SKILL.md:46 | Task: 8
- [BOB] 🟡 The project-side assertion accepts any label except the global label. Assert the exact `project .claude/{filename}` label to catch incorrect project attribution. | File: skills/audit-config/scripts/test_audit_config.py:405 | Task: 7
- [BOB] 🟡 The duplicate regression test accepts any increase in finding count. Assert the expected LOW duplicate finding and server name so unrelated findings cannot satisfy the test. | File: skills/audit-config/scripts/test_audit_config.py:430 | Task: 7
- [BOB] 🟡 The integer boundary tests assume Python always uses a 4300-digit conversion limit. A configured limit changes both expected outcomes. Set the limit explicitly in a fixture and restore its previous value afterward. | File: skills/audit-config/scripts/test_audit_config.py:326 | Task: 7
- [BOB] 🟡 `_duplicate_mcp` converts each invalid mapping to an empty dictionary before computing an intersection. Return `[]` immediately when either value is not a dictionary. | File: skills/audit-config/scripts/checks_settings.py:44 | Task: 7

VERIFY:
- (none)

KNOWN:
- (none)

R1: fail
R2: fail
R3: pass
R4: pass
R6: pass
R7: fail
R8: pass
R9: fail
R10: fail
R11: pass
R12: pass
R13: pass
D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

Verdict: 14 findings
Tests: 328 passed, 0 failed, 0 skipped (suite run this cycle)
