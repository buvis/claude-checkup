---
design: skip
default_model: sonnet
model_tier_rationale: transcription - every edit carries its final expression or text, and the Python 3.9 run fails loudly on a wrong one
ledger: deferred/202612241520-deferred.json
ledger_key: 22fc7c64957e 2579462b44c3 c3582ee3d6cd
source_prd: 00005-audit-mcp-servers-where-they-live-v1.md
severity: critical
---

# Fix The Python 3.9 Crash And False MCP Disconnect Findings

Source: `docs/dev/project-management/reviews/00005-audit-mcp-servers-where-they-live-v1-review-2.md` (R1 to R4), deferred at the rework cap of PRD 00005 in batch 202612241520. This PRD is the promoted form of triage stubs 00023, 00024 and 00025 and owns their ledger keys. PRD 00005 stays in `hold/` under critical-on-master custody until this PRD is done.

## Overview

### Problem Statement
PRD 00005 shipped to master with four open review findings.

1. CRITICAL (2 of 3 reviewers). The config audit ends in a TypeError traceback on Python 3.9, the stock macOS `/usr/bin/python3`. `skills/audit-config/scripts/checks_security.py:125` and `skills/audit-config/scripts/checks_security.py:143-144` evaluate a union with None inside `isinstance` at run time. Every machine with one plugin install record or one MCP server hits it, and README asks only for `python3`. Reproduced on Python 3.9.6 on 2026-12-25.
2. The suite cannot catch it. Three test files fail to collect on Python 3.9 (a union in a signature, with no annotations import), and CI runs 3.10 and 3.14 only.
3. HIGH (2 of 3). `skills/audit-mcp-health/SKILL.md` lists servers from every project, then marks each server with no live tools as Disconnected and advises "check server command/config or remove". Another project's servers cannot load in this session, so working configs are flagged for removal. A plugin that is not enabled for this session gets the same false finding.
4. MEDIUM (3 of 3). A server entry that is not an object (a string such as "npx -y pkg") passes `_drop_malformed`, and `check_mcp` skips it, so the audit reads as clean.
5. MEDIUM (2 of 3). Two tests accept wrong results: one accepts any project label except the global one, and one accepts any extra finding.

### Target Users
Anyone who runs `audit-config` or `audit-mcp-health`: above all on a Mac with no newer Python on PATH, and with MCP servers configured for more than one project.

### Success Metrics
- The whole suite passes on Python 3.9 with no skipped test: `uv run --no-project --python 3.9 --with pytest python -m pytest . -q` exits 0.
- CI runs the suite on 3.9, 3.10 and 3.14.
- `audit-mcp-health` gives no Disconnected finding and no removal advice for a server that this session cannot load.
- A server entry that is not an object yields one HIGH finding.

## Functional Decomposition

### Capability: Python 3.9 support
The supported floor becomes Python 3.9, and CI holds it.

#### Feature: Run-time type checks that work on 3.9
- **Description**: The two `isinstance` calls take tuples.
- **Inputs**: a plugin install record; an MCP server entry.
- **Outputs**: the same findings as on Python 3.10 and later.
- **Behavior**: line 125 becomes `isinstance(record.get("version"), (str, type(None)))`. In line 143 the pairs become `("args", (list, type(None)))` and `("env", (dict, type(None)))`. No other production line changes: a scratch run on 2026-12-25 with these edits and the annotations import gave 1211 passed and 5 failed on Python 3.9.6, and the 5 are the integer-limit cases of the next feature.

#### Feature: A suite that collects and passes on 3.9
- **Description**: The test files defer annotations, and the two integer-limit cases run only where the interpreter has that limit.
- **Inputs**: the three test files that fail to collect; the two parametrized tests that write a JSON integer of more than 4300 digits.
- **Outputs**: zero collection errors and zero failures on Python 3.9.6 and on the default interpreter.
- **Behavior**: `from __future__ import annotations` becomes the first statement of the three files. `test_run_reports_unloadable_settings_once_and_keeps_scanning` (case id huge-integer) and `test_mcp_sources_reports_json_the_parser_refuses` (case id int) expect the JSON parser to refuse the integer. Python 3.9.6 has no integer-string limit and loads the file. Build each parametrize list so that the case is present only when the `sys` module has the attribute get_int_max_str_digits. Do not use a skip marker: the suite has no skipped test today, and the Acceptance commands prove that the cases still run where the limit exists.

#### Feature: CI and README name the floor
- **Description**: CI runs 3.9, and README states the floor.
- **Inputs**: `.github/workflows/test.yml`, `README.md`.
- **Outputs**: matrix `["3.9", "3.10", "3.14"]`; README Requirements line reads "`python3` (3.9 or later) on PATH".
- **Behavior**: text edits only.

### Capability: Truthful MCP health
A server that this session cannot load is not called disconnected.

#### Feature: A status for servers this session cannot load
- **Description**: Step 2 of `skills/audit-mcp-health/SKILL.md` gets a third connection status.
- **Inputs**: the sources that Step 1 records.
- **Outputs**: per server, exactly one of Connected, Disconnected, "Not loadable here".
- **Behavior**: A source is loadable here when it is global, when it belongs to the working directory (its settings files, its `.mcp.json`, its own project entry in `.claude.json`), or when it is a plugin enabled for this session. A plugin is enabled for this session when its install record has scope user or a projectPath equal to the working directory, and no settings file of Step 1 sets it to false under `enabledPlugins`. A server is loadable here when at least one of its sources is. Status is Connected when the tool count is above 0, Disconnected when it is 0 and the server is loadable here, and "Not loadable here" when it is 0 and the server is not loadable here.

#### Feature: Findings and verdicts follow the status
- **Description**: Steps 4, 5 and 6 use the new status.
- **Inputs**: the status of each server.
- **Outputs**: no finding and no removal advice for a "Not loadable here" server.
- **Behavior**: Step 4 sorts Connected, then Disconnected, then "Not loadable here". Step 5 writes the Disconnected finding only for status Disconnected and says that a "Not loadable here" server gets no finding, because zero tools is no evidence there. The closing line becomes "No issues found. All loadable servers are connected." In Step 6 the first verdict rule keys on status Disconnected alone, and the bullet on other-project servers names the status "Not loadable here".

### Capability: Complete MCP input reporting
A malformed server entry is reported, and the tests pin the exact result.

#### Feature: Non-object server entry
- **Description**: `_drop_malformed` reports a server entry that is not an object.
- **Inputs**: a servers mapping with a string, list or number as one entry.
- **Outputs**: one HIGH finding per such entry; valid siblings are still checked.
- **Behavior**: for an entry that is not a dict, append `Finding("HIGH", f"MCP server '{name}' is not an object; results incomplete", "Fix the server definition, then re-run the audit", label, audit="config")` and leave the entry out of the returned mapping.

#### Feature: Exact test assertions
- **Description**: The two weak assertions name the expected result.
- **Inputs**: `test_run_treats_one_sided_non_object_mcp_servers_as_empty`, `test_run_still_compares_object_mcp_servers_across_levels`.
- **Outputs**: a wrong project label or an unrelated extra finding fails the test.
- **Behavior**: the project branch of the first test asserts that the label equals `f"project .claude/{filename}"`. The second test asserts that exactly one finding of the run with both levels has severity LOW and a title that starts with "MCP server 'shared' in" and ends with "duplicates global", and that the run with one level has none.

## Structural Decomposition

### Repository Structure

```
skills/
├── audit-config/scripts/
│   ├── checks_security.py       # tuple isinstance; HIGH for a non-object server entry
│   ├── test_checks.py           # integer-limit case; non-object entry regression test
│   └── test_audit_config.py     # integer-limit case; exact label and duplicate assertions
├── audit-authoring/scripts/test_validate_skill.py   # annotations import
├── audit-prefix/scripts/
│   ├── test_audit_prefix.py     # annotations import
│   └── test_probe.py            # annotations import
└── audit-mcp-health/SKILL.md    # third status; findings and verdicts follow it
.github/workflows/test.yml       # matrix adds "3.9"
README.md                        # Requirements: python3 (3.9 or later)
CHANGELOG.md                     # [Unreleased] / Fixed, in the same commit as each fix
```

### Module: audit-config security checks
- **Maps to capability**: Python 3.9 support, Complete MCP input reporting
- **Responsibility**: enumerate MCP sources and report malformed input, on every supported Python
- **Exports**: `_drop_malformed`, `iter_mcp_sources` (same signatures)

### Module: tests
- **Maps to capability**: Python 3.9 support, Complete MCP input reporting
- **Responsibility**: collect and pass on Python 3.9; pin exact labels and findings
- **Exports**: none
- New symbols: `test_run_reports_non_object_server_entry_and_keeps_siblings`

### Module: audit-mcp-health prose
- **Maps to capability**: Truthful MCP health
- **Responsibility**: the status, finding and verdict rules of the skill
- **Exports**: `skills/audit-mcp-health/SKILL.md`

### Module: CI and docs
- **Maps to capability**: Python 3.9 support
- **Responsibility**: run the floor in CI and state it
- **Exports**: `.github/workflows/test.yml`, `README.md`, `CHANGELOG.md`

## Dependency Graph

### Foundation Layer (Phase 0)
No dependencies - built first.

- **audit-config security checks, tests**: the 3.9 fix and a suite that runs on 3.9.

### Core Layer (Phase 1)
- **audit-config security checks, tests**: Depends on [Phase 0] for a suite that runs on both interpreters.
- **audit-mcp-health prose**: No code dependency; edits one file.

### Integration Layer (Phase 2)
- **CI and docs**: Depends on [Phase 0, Phase 1]; the 3.9 leg must be green before CI holds it.

## Implementation Phases

### Phase 0: Foundation
**Goal**: The suite runs and passes on Python 3.9.

**Tasks**:
- [ ] In `skills/audit-config/scripts/checks_security.py`, replace the three run-time unions with the tuples of "Run-time type checks that work on 3.9"; add the annotations import to `skills/audit-authoring/scripts/test_validate_skill.py`, `skills/audit-prefix/scripts/test_audit_prefix.py` and `skills/audit-prefix/scripts/test_probe.py`; make the two integer-limit cases in `skills/audit-config/scripts/test_audit_config.py` and `skills/audit-config/scripts/test_checks.py` conditional; add the `[Unreleased]` / Fixed entry to `CHANGELOG.md` (no deps). Acceptance: `uv run --no-project --python 3.9 --with pytest python -m pytest skills/audit-config/scripts skills/audit-authoring/scripts skills/audit-prefix/scripts -q` exits 0 (observed red before the change: three collection errors); on the default interpreter both integer-limit cases still run: `uv run --no-project --with pytest python -m pytest skills/audit-config/scripts -q -k "huge-integer"` exits 0, and so does the same command with `-k "test_mcp_sources_reports_json_the_parser_refuses and int"` (exit 5 would mean that the case is gone).

**Exit Criteria**: the first Acceptance command exits 0.

### Phase 1: Core
**Goal**: Malformed entries are reported, tests pin exact results, and MCP health stops flagging servers it cannot see.

**Tasks**:
- [ ] Report a non-object server entry in `_drop_malformed` of `skills/audit-config/scripts/checks_security.py`, with the regression test `test_run_reports_non_object_server_entry_and_keeps_siblings` in `skills/audit-config/scripts/test_audit_config.py` and the Fixed entry in `CHANGELOG.md` (depends on: Phase 0). Acceptance: the test passes; it gives a string entry and a valid sibling with an `npx -y` command, and asserts one HIGH "is not an object" finding plus the sibling's own finding (observed red before the change: no HIGH finding).
- [ ] Strengthen the two assertions of "Exact test assertions" in `skills/audit-config/scripts/test_audit_config.py` (depends on: Phase 0). Premise: `rg -c "len\(both\) > len\(one\)" skills/audit-config/scripts/test_audit_config.py` prints 1 before the change; if it prints 0, skip this task and report. Acceptance: that command prints nothing after the change; `rg -c '!= f"global' skills/audit-config/scripts/test_audit_config.py` prints nothing; both tests pass.
- [ ] Rewrite Steps 2, 4, 5 and 6 of `skills/audit-mcp-health/SKILL.md` per "A status for servers this session cannot load" and "Findings and verdicts follow the status", with the Fixed entry in `CHANGELOG.md` (no code deps). Acceptance: `rg -c "Not loadable here" skills/audit-mcp-health/SKILL.md` prints 4 or more; `rg -n "All loadable servers are connected" skills/audit-mcp-health/SKILL.md` prints one line; `rg -n "this session could have loaded it" skills/audit-mcp-health/SKILL.md` prints nothing; `python3 skills/audit-authoring/scripts/validate_skill.py skills/audit-mcp-health` exits 0.

**Exit Criteria**: the three Acceptance sets hold.

### Phase 2: Integration
**Goal**: CI and README hold the floor.

**Tasks**:
- [ ] Add "3.9" to the matrix of `.github/workflows/test.yml` and state the floor in `README.md` (depends on: Phase 1). Acceptance: `rg -n '"3.9", "3.10", "3.14"' .github/workflows/test.yml` prints one line; `rg -n "3.9 or later" README.md` prints one line.

**Exit Criteria**: `uv run --no-project --python 3.9 --with pytest python -m pytest . -q` exits 0 with no skipped test, and the same command without `--python 3.9` exits 0.

## Test Strategy

### Critical Scenarios
- **Happy path**: one plugin install record and one `npx -y` server on Python 3.9 → Expected: the HIGH finding of the server, no traceback.
- **Edge case**: a server configured only under another project's entry, with no live tools → Expected: status "Not loadable here", no finding, never the verdict reason "unused".
- **Error case**: a string where a server object is expected → Expected: one HIGH "is not an object" finding, and the sibling server is still checked.

### Hand-off after the batch
1. Start an attended `/autopilot:run-autopilot`. It asks about the custody of PRD 00005.
2. Choose "accept". The critical finding is fixed by this PRD, so the commits of PRD 00005 stay on master.
3. Run `git mv docs/dev/project-management/prds/hold/00005-audit-mcp-servers-where-they-live-v1.md docs/dev/project-management/prds/done/` and commit.
4. Run `git push origin master`. The push guard allows it after step 2.
5. Run `gh run watch` and select the newest `test.yml` run. The 3.9, 3.10 and 3.14 jobs pass.

## Risks

- **Floor choice**: PRD 00007 named 3.10 as an unproven portfolio guess. This PRD sets 3.9 because the stock macOS interpreter is 3.9.6 and the fix is three expressions. If 3.10 is wanted instead, replace the capability with a version check that exits with one clear line.
- **Runner image**: the GitHub runner may stop offering Python 3.9. The 3.9 leg then fails at setup, loudly; raise the floor in the workflow and README in one commit.
- **Interpreter without the integer limit**: Python 3.9.6 loads a 4301-digit integer. The conditional case keeps the test honest on both kinds of interpreter; the deep-nesting case still covers the refusal path everywhere.
- **Plugin enablement rule**: the rule reads install scope and `enabledPlugins` only. A plugin disabled by another mechanism still reads as loadable and can get a Disconnected finding; the finding text names that cause already ("broken, disabled, not approved or abandoned").
