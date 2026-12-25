---
eligibility: test -f docs/dev/project-management/prds/done/00001-add-safe-delete-remediation-to-claude-checkup-v1.md
---

# Fix False Filesystem Audit Signals

> Source: full-config audit run 2026-07-10 (report: ~/.claude/docs/dev/project-management/audit-results/2026-07-10.md); every defect below was observed live during that run.
> Target repo: **claude-checkup** plugin.
> Amended 2026-07-14: defect 1 re-observed live (active ~/.claude project again dated 2026-01-23); fifth false-signal class added - the memory age heuristic flagged 12 memories, all 12 were keeps.
> Amended 2026-07-19: defects 1, 2, 4 re-observed live (report: ~/.claude/docs/dev/project-management/audit-results/2026-07-19.md); two new classes added as defects 6-7.
> Amended 2026-08-02: defects 1, 3, 4, 7 re-observed live for the FOURTH run (report: ~/.claude/docs/dev/project-management/audit-results/2026-08-02.md). Defect 1's root cause is now isolated - see the note under it. Counts this run: 7/7 dormancy findings false. This PRD has been re-confirmed at every audit since 2026-07-10 and never actioned; the repeated re-observation is itself the argument for scheduling it.
> Amended 2026-08-09: defects 1-6 re-observed live for the FIFTH run (report: ~/.claude/docs/dev/project-management/audit-results/2026-08-09.md). Counts this run: 7/7 dormancy findings false; 18 age-flagged memories, spot-checks all keeps or self-documenting. Two NEW classes added as defects 9-10.
> Split 2026-12-10 (backlog review decision walk): this PRD keeps defects 1, 5 and 10 (lib + audit-filesystem). Defects 2 and 6 (audit-config) moved to PRD 00019; defects 3, 7, 8 and 9 (audit-sessions, audit-context, audit-authoring) moved to PRD 00020. The settings-key task (defect 4) was deleted: PRD 00004 owns the key list. Defect numbers are kept for traceability.
> Prerequisite: PRD 00001, which pins the trash root that defect 10's fix text names.

## Overview

### Problem Statement

These filesystem checks report wrong or stale verdicts, which erodes trust in every report:

1. **Dormant-project false positives**: `audit_filesystem.py` reported `/Users/bob/.claude` "dormant (last session 2026-01-23, >90d)" while an interactive session was running in that very project (7 of 7 dormant findings suspect). The last-session probe reads something other than actual transcript activity.

   **Root cause (isolated 2026-08-02).** `lib/claude_paths.py:148-162` `last_session_date()` collects `modified` stamps from `sessions-index.json` and returns their max; it only falls back to the newest `*.jsonl` mtime when that list is empty. `sessions-index.json` is a legacy file the current CLI no longer maintains - the copy in `-Users-bob--claude/` was last written 2026-04-17 and holds entries dated 2026-01-23, while that project's newest transcript is from today. Exactly 7 project dirs still carry the file and exactly 7 dormancy findings were emitted, a 1:1 match: every dormancy verdict comes from the stale index and none from real transcript activity.
5. **Memory age heuristic**: `audit_filesystem.py` flags project memories >30d old as stale. The 2026-07-14 run flagged 12; a review found 12 keeps (durable facts: npm version permanence, dependency pins, design invariants). Age predicts nothing; the two real drifts found the same day (a GC'd spike dir, a removed hook file) were path contradictions the age check cannot see - and one of those two was itself a false alarm because the memory documented the removal in its own text.
10. **Destructive fix text vs archive convention** (2026-08-09): `audit_filesystem.py` emits `rm -rf` fix commands for orphan project configs, but on this machine `~/.claude/projects` symlinks into the git-tracked cellar repo whose standing rule is archive-to-`projects-archive/`, never delete. A fix field that names a destructive command the operator's own conventions forbid trains the operator to distrust (or worse, blindly trust) fix fields. PRD 00001 makes a trash move the plugin's one reversible delete, so the fix never needs `rm -rf`.

### Target Users

The maintainer running periodic health checks who acts on findings without re-verifying each one.

### Success Metrics

- A project with a session transcript modified within the window is never reported dormant.
- Memory age alone never yields a finding above INFO; contradiction findings (missing cited path) quote the citing line so self-documented removals are visible without opening the file.
- An orphan project config's fix text is a move, never `rm -rf`: into the sibling `projects-archive/` dir when it exists, else into PRD 00001's trash root.
- Each fix ships a regression test that fails against the old code.

### Non-Goals

- Rewriting the audits' architecture or report schema.
- The other false-signal classes: PRD 00004 (settings keys), PRD 00019 (config usage and deny list), PRD 00020 (sessions, context, authoring).

## Functional Decomposition

### Capability: Truthful dormancy detection

#### Feature: Transcript-mtime dormancy probe
- **Description**: dormancy derives from `max(index_stamps + jsonl_mtimes)` in `last_session_date` (`lib/claude_paths.py:134-148`): the newest of the `sessions-index.json` stamps and the `*.jsonl` mtimes under the project dir.
- **Inputs**: a project config dir under `~/.claude/projects/`.
- **Outputs**: last-active timestamp; dormant only if that timestamp is older than the threshold.
- **Behavior**: no transcripts at all keeps the current "could not determine" INFO path.

### Capability: Age-free memory staleness

#### Feature: Contradiction-based staleness verdicts
- **Description**: memory staleness keys on contradictions, never on mtime.
- **Inputs**: memory `*.md` files; project last-active timestamps (from the fixed dormancy probe).
- **Outputs**: LOW "memory cites missing path <p>" per contradiction, with the citing line quoted verbatim in the finding; age alone produces at most INFO, and only for memories in projects active within the window (dormant-project memories are exempt - they cost nothing until the project wakes).
- **Behavior**: path tokens are `~/...` and absolute-path references, existence-checked; the `fix` field says "verify - the memory may document the removal itself" (observed 2026-07-14: a flagged memory described its cited file as "since removed").

### Capability: Reversible orphan-config fix text

#### Feature: Archive-or-trash fix text
- **Description**: the orphan project config finding names a move, never a delete.
- **Inputs**: the orphan project dir; the audited config dir; whether `<config dir>/projects-archive/` exists.
- **Outputs**: fix `mv <project dir> <config dir>/projects-archive/` when that dir exists; otherwise fix `mkdir -p <config dir>/_checkup_trash/<YYYY-MM-DD>/projects && mv <project dir> <config dir>/_checkup_trash/<YYYY-MM-DD>/projects/` (PRD 00001's trash root, path relative to the config dir kept, UTC date of the run).
- **Behavior**: finding title, severity, file and the reclaim-size note stay as they are. The script moves nothing; whoever runs the fix writes the PRD 00001 journal line, as `reference/conventions.md` requires once PRD 00001 is done.

## Structural Decomposition

### Repository Structure

```
lib/
├── claude_paths.py              # last_session_date: max of index stamps and jsonl mtimes
└── tests/
    └── test_claude_paths.py     # dormancy regression cases
skills/
├── audit-filesystem/SKILL.md    # prose that follows the new memory verdict and fix text
└── audit-filesystem/scripts/
    ├── checks_memory.py         # contradiction-based staleness
    ├── checks_projects.py       # archive-or-trash fix text
    └── test_filesystem.py       # memory and fix-text regression cases
CHANGELOG.md                     # [Unreleased] / Fixed entry in the same commit as each fix
```

### Module: claude_paths (lib)
- **Maps to capability**: Truthful dormancy detection
- **Responsibility**: report the newest real activity of a project dir
- **Exports**: `last_session_date` (same signature)

### Module: audit-filesystem checks
- **Maps to capability**: Age-free memory staleness, Reversible orphan-config fix text
- **Responsibility**: memory and project-config findings whose verdicts and fix text can be trusted
- **Exports**: `check_memory`, `check_projects` (same signatures, same finding shape)

## Dependency Graph

### Foundation Layer (Phase 0)
No dependencies - built first.

- **claude_paths**: the dormancy probe fix.

### Core Layer (Phase 1)
- **audit-filesystem checks**: Depends on [claude_paths] for the active-project exemption, and on PRD 00001 (prerequisite) for the trash root in the fix text.

## Implementation Phases

### Phase 0: Dormancy
**Goal**: A live project is never reported dormant.

**Tasks**:
- [ ] Transcript-mtime dormancy probe: `last_session_date` in `lib/claude_paths.py` returns `max(index_stamps + jsonl_mtimes)` (no deps). Acceptance: regression test with a fresh-mtime transcript and a stale `sessions-index.json` in a fixture project fails on old code (dormant) and passes new (not dormant); no-transcript fixture stays INFO.

**Exit Criteria**: the test named in this phase passes, observed red once against the old code.

### Phase 1: Memory and fix text
**Goal**: Memory verdicts key on contradictions; orphan-config fixes are reversible.

**Tasks**:
- [ ] Contradiction-based memory staleness in `skills/audit-filesystem/scripts/checks_memory.py` (depends on: Phase 0). Premise: `rg -c "project memory is 60d old" skills/audit-filesystem/scripts/test_filesystem.py` prints 2 before the change; those two assertions pin the old age verdict and are rewritten, not deleted. Acceptance: fixture memory citing a missing path yields LOW with the citing line quoted; a 60d-old memory in a dormant project yields nothing; the same memory in an active project yields at most INFO; regression test shows the old >30d LOW disappearing (red against old code).
- [ ] Archive-or-trash fix text in `skills/audit-filesystem/scripts/checks_projects.py` (depends on: PRD 00001). Acceptance: fixture with a sibling `projects-archive/` dir yields the `mv ... projects-archive/` fix; fixture without one yields the trash-root `mv` fix whose path holds `_checkup_trash/` and the run's UTC date; no orphan finding's fix contains `rm -rf`; finding title and severity unchanged in both (red against old code on the second fixture).

**Exit Criteria**: the tests named in this phase pass.

## Test Strategy

### Critical Scenarios
- **Happy path**: project with a stale `sessions-index.json` and a transcript modified today → Expected: not dormant.
- **Edge case**: memory citing a missing path → Expected: LOW quoting the citing line. A 60d-old memory with no contradiction, in a dormant project → Expected: no finding; in an active project → Expected: at most INFO.
- **Error case**: orphan project config with no `projects-archive/` dir → Expected: fix moves it into the trash root; no `rm -rf` anywhere in the finding.
- **Fail-first**: dormancy and fix-text tests observed red once against the pre-change code.

## Risks

- **Dormancy probe cost**: stat of transcripts per project is cheap (hundreds of files); no mitigation needed.
- **Trash path drift from PRD 00001**: the fix text restates PRD 00001's trash root. Mitigation: the test asserts the `_checkup_trash/<date>/projects/` shape, so a change to the contract turns it red.
