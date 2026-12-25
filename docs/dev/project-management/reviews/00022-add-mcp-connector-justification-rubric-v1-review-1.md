---
prd: docs/dev/project-management/prds/wip/00022-add-mcp-connector-justification-rubric-v1.md
review: 1
date: 2026-12-25
head_sha: 7bb7ad53117fd986f1c5cd723e64590e7394ed9b
codex_thread_id: 01a2ab3d-96ba-7e71-8320-d673132f6873
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 07c349ba
  carl: 4290cc49
---

# Review: 00022-add-mcp-connector-justification-rubric-v1

Diff range: `56c57c2f7e65d23df3031b1414261ebaedf49c50..7bb7ad53117fd986f1c5cd723e64590e7394ed9b`

codex_rung_guard: not fired

## Review Summary

Reviewed: 1 completed task against PRD 00022. No critical and no high finding.

- Alice, Blake and Bob (codex, inlined prompt) completed. Context pack: ok.
- Carl failed twice with exit 1: backend copilot, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- **Consolidation was corrected model-side.** `consolidate_findings.py` left the two paraphrases of R1 (Alice and Bob, same line) in separate rows. The table below merges them. Bob listed his as KNOWN, because the design contract asks for the broader rule.
- The diff touches no code. The full suite still ran at HEAD: 1216 passed (Python 3.14.6, `docs/dev/tmp/gate-00022-c1.log`).

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [2/3] | ⚪ | The duplicate-name rule is broader than its reason. Plugin tools have their own prefix, and another project's config cannot supply live tools, yet those rows are still judged from the name alone. Limit the rule to a name configured in both global and working-directory sources | skills/audit-mcp-health/SKILL.md:112 | 1 | ALICE, BOB |
| R2 | [1/3] | 🟡 | The `unused` rule counts every plugin server as loadable here. A plugin installed at project or local scope for another project (this machine's installed_plugins.json has such records) shows 0 tools, so a working server gets `drop` and advice to disable its plugin. Narrow "plugin" to plugins installed and enabled for this session, and judge the others on the two prongs | skills/audit-mcp-health/SKILL.md:122 | 1 | ALICE |
| R3 | [1/3] | 🟡 | The report header says not to weigh per-session tokens, but the unchanged "High tool count" finding in the same report still claims "~{count * 50} always-loaded tokens in deferred list". The user gets two opposite instructions, against the PRD's deferral-aware framing. | skills/audit-mcp-health/SKILL.md:86 | 1 | BLAKE |
| R4 | [1/3] | 🟡 | A server configured only for another project has no visible tools, so Step 2 marks it Disconnected and Step 5 says "not connected ... check server command/config or remove". Step 6 (line 126) says this session cannot see it, never calls it unused, and can give it `keep`. One report then advises both removing and keeping the same server. | skills/audit-mcp-health/SKILL.md:84 | 1 | BLAKE |
| R5 | [1/3] | 🟡 | The plugin instruction applies even to a `keep` verdict. Limit disabling advice to `drop` and `replace`. Retain the plugin if any sibling server earns `keep`. | skills/audit-mcp-health/SKILL.md:130 | 1 | BOB |
| R6 | [1/3] | 🟡 | Both acceptance checks still pass if the verdict rules and deferral caveat disappear. Add regression checks for the caveat, unused precedence, other-project exemption and substitute fallback. | skills/audit-mcp-health/SKILL.md:157 | 1 | BOB |
| R7 | [1/3] | ⚪ | `unused` rests on Step 2's Disconnected status, which counts only deferred tool entries. A server whose `mcp__*` tools are loaded directly would get `drop`. Also require that no directly loaded tool matches its prefix | skills/audit-mcp-health/SKILL.md:122 | 1 | ALICE |
| R8 | [1/3] | ⚪ | The README skill row still describes only live-tool and disconnected-server checks, not the new keep, replace or drop verdicts | README.md:20 | 1 | ALICE |
| R9 | [1/3] | ⚪ | One observation of zero tools yields `drop`, sorted first. An expired token, a network outage, an unapproved or disabled server, or a name-normalization miss all look the same, and there is no re-check before the verdict. The reason text names some of these causes, and nothing is removed automatically. | skills/audit-mcp-health/SKILL.md:120 | 1 | BLAKE |
| R10 | [1/3] | ⚪ | Prongs hold when there is no evidence, so an unrecognized server ends as `keep` with substitute `-`. It never gets the PRD's generic "wrap the API in a skill if stateless" note, which appears only on `replace` (line 144). The `keep` rests on an assumption, not on both prongs being shown to hold. | skills/audit-mcp-health/SKILL.md:102 | 1 | BLAKE |
| R11 | [1/3] | ⚪ | The `universal` prong is redefined as "recurs in the scope that configures it". A project server then fails only if it serves a one-off task, which is weaker than the PRD's "universal to the user's work". | skills/audit-mcp-health/SKILL.md:104 | 1 | BLAKE |
| R12 | [1/3] | ⚪ | Step 6 says "Never read configuration values", but Step 1 prescribes names-only extraction only for `~/.claude.json`. Settings files, `.mcp.json` and plugin manifests can hold secrets in `env` or headers and have no such extraction, so the rule is not enforceable as written. | skills/audit-mcp-health/SKILL.md:112 | 1 | BLAKE |
| R13 | [1/3] | ⚪ | Verdicts are declared "not findings" (line 131), while the `audit-claude-config` orchestrator records and saves only status, counts and findings. In a full audit, the saved report can drop every keep/replace/drop verdict and the deferral caveat. | skills/audit-claude-config/SKILL.md:35 | general | BLAKE |
| R14 | [1/3] | ⚪ | Server names and project paths can contain pipes or line breaks that break the fixed-width output contract. Escape these characters in displayed fields. | skills/audit-mcp-health/SKILL.md:148 | 1 | BOB |
| R15 | [1/3] | ⚪ | The substitute map can override an available alternative with an unavailable one. The approved contract explicitly gives mapped substitutes precedence. | skills/audit-mcp-health/SKILL.md:144 | 1 | BOB |

## Alice

Findings: R1, R2, R7, R8.

R1: pass
R2: pass
R3: pass
R4: pass
R6: pass
R7: pass
R8: pass
R9: pass
R10: pass
R11: pass
R12: pass
R13: pass

## Blake

Findings: R3, R4, R9, R10, R11, R12, R13.

B1: pass
B2: pass
B3: pass
B4: pass
B5: pass
B6: pass
B7: pass
B8: pass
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

Findings: R1, R5, R6, R14, R15. FIX holds the plugin advice, the acceptance checks and the escaping. KNOWN holds the duplicate-name rule (R1) and the substitute precedence. VERIFY: none.

R1: fail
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

D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

Verdict: 15 findings
Tests: none (docs-only)
