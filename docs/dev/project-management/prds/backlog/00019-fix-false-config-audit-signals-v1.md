# Fix False Config Audit Signals

> Source: split from PRD 00009 on 2026-12-10 (backlog review decision walk); defects 2 and 6 keep their PRD 00009 numbers. Evidence: ~/.claude/docs/dev/project-management/audit-results/2026-07-19.md (defect 6) and ~/.claude/docs/dev/project-management/audit-results/2026-09-05.md (defect 2: 101 LOW "no usage" findings, every grant).
> Target repo: **claude-checkup** plugin (`audit-config` skill).
> Prerequisite: PRD 00004, which edits the same file (`skills/audit-config/scripts/checks_permissions.py`) first.

## Overview

### Problem Statement

Two audit-config checks report verdicts that the user's real setup contradicts:

2. **Permission-usage contradiction**: `check_unused_permissions` emits LOW "permission X has no usage in tracked history" for every grant. Its source, `_observed_tools` (`skills/audit-config/scripts/checks_permissions.py:171-179`), reads the retired instincts directory, which was retired 2026-08-26 and never delivered. The live usage record is the warden audit log `~/.claude/warden-audit.jsonl`, one JSON object per Bash command with the command in its `cmd` field; `telemetry_sources` (`lib/claude_paths.py:151-156`) already counts that file as telemetry.
6. **Deny-list level-merge blindness** (2026-07-19): `check_permissions` (`skills/audit-config/scripts/checks_permissions.py:113-143`) emits MEDIUM "allow list present but no deny list defined" per settings file. It flagged project `.claude/settings.local.json` while global settings.json carries a 13-entry deny list (.env/secrets/SSH keys). Permission deny rules merge across levels, so the check must look at the union, not one file.

### Target Users

The maintainer running `audit config` who acts on its permission findings without re-verifying each one.

### Success Metrics

- Permission-usage verdicts read the warden audit log: a Bash grant whose command word leads a logged `cmd` is never reported "no usage", and grants the log cannot see (every non-Bash grant: MCP, Read/Edit/Write and the rest) report "usage not tracked", never "no usage".
- "No deny list" fires only when no settings level defines a deny list.
- Each fix ships a regression test that fails against the old code.

### Non-Goals

- The settings-key list (PRD 00004 owns it).
- The shallow `_merge` of `skills/audit-config/scripts/audit_config.py:36-39` (named in PRD 00007's Non-Goals; not fixed here).
- Changes to `lib/claude_paths.py`.

## Functional Decomposition

### Capability: Telemetry-backed usage verdicts

#### Feature: Warden-audit usage source
- **Description**: `_observed_tools` reads the `cmd` field of `<config dir>/warden-audit.jsonl` instead of the retired instincts directory.
- **Inputs**: permission entries; the warden audit log.
- **Outputs**: "no usage" only for a Bash grant (`Bash(<cmd>:*)` or `Bash(<cmd> ...)`) whose command word never leads a logged `cmd`; one INFO "telemetry absent" when the log does not exist; INFO "usage not tracked" for every non-Bash grant, never "no usage".
- **Behavior**: telemetry presence is the log file's existence (the instincts entry of `telemetry_sources` no longer decides it); a missing log returns only the one telemetry-absent INFO and no per-grant finding, as the early return on `any_usage_telemetry` does today (`skills/audit-config/scripts/checks_permissions.py:150-156`); match the grant's command word against the first token of each logged `cmd`; a bare `Bash` grant has no command word, so any logged `cmd` clears it; skip malformed lines.

### Capability: Level-merged deny check

#### Feature: Deny union across levels
- **Description**: the "no deny list" check looks at the deny entries of all four settings files together.
- **Inputs**: the four loaded settings dicts in `run()` of `skills/audit-config/scripts/audit_config.py`.
- **Outputs**: `check_permissions(settings, source, raw_text, deny_elsewhere=False)`; when `deny_elsewhere` is true, the MEDIUM "allow list present but no deny list defined" finding is not emitted for that file.
- **Behavior**: `run()` passes `deny_elsewhere=True` to each file when any of the four files has a non-empty `permissions.deny`. The per-file allow-vs-deny conflict check is unchanged. With no deny list at any level, the finding stays per file as today.

## Structural Decomposition

### Repository Structure

```
skills/
└── audit-config/scripts/
    ├── checks_permissions.py   # warden-audit usage source; deny_elsewhere keyword
    ├── audit_config.py         # compute the deny union, pass deny_elsewhere
    ├── test_checks.py          # usage-source cases
    └── test_audit_config.py    # level-merge cases
```

### Module: checks_permissions
- **Maps to capability**: Telemetry-backed usage verdicts, Level-merged deny check
- **Responsibility**: usage verdicts from the warden audit log; the no-deny finding only when it is true
- **Exports**: `check_unused_permissions` (same signature), `check_permissions` (one new keyword)
- New symbols: `deny_elsewhere`

### Module: audit_config
- **Maps to capability**: Level-merged deny check
- **Responsibility**: compute whether any level defines a deny list and pass it on
- **Exports**: `run` (same report shape)

## Dependency Graph

### Foundation Layer (Phase 0)
No code dependencies. Prerequisite: PRD 00004 is done (same file).

- **checks_permissions usage source**: the warden-audit fix.

### Core Layer (Phase 1)
- **deny union**: Depends on [checks_permissions] (same file, sequenced to keep each commit reviewable).

## Implementation Phases

### Phase 0: Usage source
**Goal**: No grant is called unused on the strength of a retired data source.

**Tasks**:
- [ ] Warden-audit usage source in `skills/audit-config/scripts/checks_permissions.py` (no deps). Premise: `rg -c "instincts" skills/audit-config/scripts/test_checks.py` prints 3 before the change; those fixture lines move to a `warden-audit.jsonl` fixture, they are not deleted. Acceptance: a fixture `warden-audit.jsonl` with a `{"cmd": "gh pr list"}` line clears a `Bash(gh:*)` grant from "no usage"; a log without it keeps the finding; a missing log yields the telemetry-absent INFO; an `mcp__X__*` grant yields the usage-not-tracked INFO; a malformed line is skipped. Red against the old code on the first fixture (it reads the retired instincts directory).

**Exit Criteria**: the tests named in this phase pass.

### Phase 1: Deny union
**Goal**: A project file is not blamed for a deny list that a global file already provides.

**Tasks**:
- [ ] Level-merged deny check in `skills/audit-config/scripts/checks_permissions.py` and `skills/audit-config/scripts/audit_config.py` (depends on: Phase 0). Acceptance: fixture with a project allow list and a global deny list produces zero "no deny list" findings; fixture with deny absent at every level still produces the MEDIUM per file that has an allow list (red against old code on the first fixture); the existing direct `check_permissions` test that expects "no deny list" still passes unchanged.

**Exit Criteria**: the tests named in this phase pass.

## Test Strategy

### Critical Scenarios
- **Happy path**: warden log holds `gh pr list`; grant `Bash(gh:*)` → Expected: no "no usage" finding.
- **Edge case**: project settings.local.json has an allow list and no deny list; global settings.json has a deny list → Expected: no "no deny list" finding.
- **Error case**: warden log missing → Expected: one INFO "telemetry absent"; no LOW "no usage" findings.
- **Fail-first**: both regression tests observed red once against the pre-change code.

## Risks

- **Telemetry format drift**: the warden audit JSONL schema may change (warden owns it). Mitigation: tolerate missing fields per line (skip, don't crash), covered by a malformed-line test.
- **INFO volume**: one "usage not tracked" INFO per non-Bash grant can be long. Mitigation: conventions render INFO last and imply no action; the alternative (a false "no usage") is the bug this PRD removes.
