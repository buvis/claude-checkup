---
eligibility: test -f docs/dev/project-management/prds/done/00023-fix-python-39-crash-and-false-mcp-disconnects-v1.md
---

# Add Reversible Cleanup And An Undo Journal To claude-checkup

> Source: ECC catchup 2026-06-19. Distills the one safety mechanism claude-checkup's audits lack from ECC's `config-gc` skill.
> Target repo: **claude-checkup** plugin.
> NOTE: supersedes this PRD's original premise ("the audits are report-only"). They are not - verified 2026-06-19: `audit-config` Step 3 and `audit-filesystem` Step 4 both remediate after confirmation, and both defer to `reference/conventions.md`. Scope is reduced accordingly.

## Overview

### Problem Statement
claude-checkup's audits already remediate, with confirmation, and already share one consent boundary (`reference/conventions.md`, "Consent and safety boundary", lines 51-59). `audit-config` Step 3 applies a ready `fix` field after asking; `audit-filesystem` Step 4 offers `rm -rf` copy-paste for stale plugin versions, deletion-or-archive for orphan projects, and review-and-remove for memories. What is missing is the half that makes cleanup safe to get wrong:

1. **Reversibility.** The default destructive action is hard `rm -rf` (irreversible). Only orphan *projects* get an archive-move, into a `projects-archive/` dir under the config dir (`skills/audit-filesystem/SKILL.md:53-56`); skills, hooks, rules, plugin versions, and memories are deleted outright.
2. **An undo record.** Nothing logs what was deleted or edited, or how to reverse it. After a copy-pasted `rm -rf` or a settings.json edit, there is no trail.

ECC's `config-gc` pairs both: soft-delete first (`.disabled` rename, then a dated trash) plus an append-only journal with per-item undo commands. Porting `config-gc` whole would duplicate the audits the user already has; the reusable delta is just reversibility plus the journal, added to the shared boundary both audits already obey.

### Target Users
The maintainer running periodic config cleanup who wants a mistaken deletion to be recoverable.

### Success Metrics
- The shared consent boundary requires soft-delete-first for restorable items: `.disabled` rename (skills, hooks, rules) or move into the trash root, with hard `rm -rf` reserved for regenerable caches or an explicit user request.
- Every executed destructive action (delete, move, settings edit) appends one line to the undo journal in the exact format of "Feature: Undo journal".
- Settings edits copy the whole file into the trash root first; that copy holds the removed entry verbatim (JSON has no inline undo).
- Both audit skills follow the new contract by pointing at the updated boundary; no audit logic is duplicated.
- This is the one trash and undo contract of the plugin. PRD 00009 (orphan-config fix text) and PRD 00017 (fix-findings apply layer) use it as written and define no trash or journal of their own.

### Non-Goals
- New scanning or a new skill. This is a contract change in the shared reference plus the two skills' remediation steps.
- Re-confirming per item with `[y/n/skip]`. The existing boundary already requires confirmation and grouped approval; do not regress that into one-by-one prompts.

## Functional Decomposition

### Capability: Reversible destructive actions
Make a wrong deletion recoverable.

#### Feature: Soft-delete-first rule
- **Description**: Prefer a reversible move/rename over `rm -rf` for restorable items.
- **Inputs**: a confirmed finding's target (path, kind).
- **Outputs**: a soft-delete action (rename to `.disabled`, or move into the trash root).
- **Behavior**: skills/hooks/rules become `.disabled`; other files/dirs move into the trash root and keep their path relative to the config dir (`projects/x` goes to `<trash root>/projects/x`); regenerable caches or explicit-request items may still use hard `rm -rf`. The rule lives in `reference/conventions.md` so both audits inherit it.

#### Feature: Undo journal
- **Description**: One append-only record of every destructive action, plus the fixed paths it points at.
- **Inputs**: the action taken (kind, source, destination or backup, finding).
- **Outputs**: these exact paths and this exact line (`$CLAUDE_CONFIG_DIR` replaces `~/.claude` when set, as the skills already do; the paths are created on first use):
  - trash root: `~/.claude/_checkup_trash/<YYYY-MM-DD>/` (UTC date of the action; link-ok: runtime path)
  - settings backup: `~/.claude/_checkup_trash/<YYYY-MM-DD>/settings-backup/<HHMMSS>-<level>-<file name>`, where `<level>` is `global` or `project` (link-ok: runtime path)
  - journal: `~/.claude/checkup-undo-log.md` (link-ok: runtime path)
  - journal line: `- <ISO-8601 UTC> | <kind> | <source> -> <destination> | undo: <command>`
- **Behavior**: `<kind>` is one of `disable`, `trash`, `settings-edit`, `delete`. A `settings-edit` line names the settings file as source and the backup as destination, and its undo command copies the backup back. A `delete` line has destination `-` and undo `none (regenerable)`. Lines are written only for actions actually executed, one line per action.

### Capability: Boundary inheritance
Keep the rule in one place.

#### Feature: Skill alignment
- **Description**: The two audit remediation steps obey the updated boundary.
- **Inputs**: `audit-filesystem` Step 4, `audit-config` Step 3.
- **Outputs**: steps that soft-delete and journal, by reference.
- **Behavior**: replace the bare `rm -rf`-only offer with soft-delete-first plus journal; keep the existing confirmation and grouping.

## Structural Decomposition

### Repository Structure (claude-checkup repo)

```
reference/
└── conventions.md            # extend "Consent and safety boundary": soft-delete-first + undo journal
skills/
├── audit-filesystem/SKILL.md # Step 4 follows the updated boundary
├── audit-config/SKILL.md     # Step 3 follows the updated boundary
└── audit-claude-config/SKILL.md # the consent-boundary citation line only (design doc)
CHANGELOG.md                  # [Unreleased] entry in the same commit as each change
```

### Module: conventions (reference)
- **Maps to capability**: Reversible destructive actions + Boundary inheritance.
- **Responsibility**: State soft-delete-first and the undo-journal contract once.
- **Exports**: prose contract (no code).
- New symbols: `trash`

## Dependency Graph

### Foundation Layer (Phase 0)
- **conventions.md**: No dependencies. Add the soft-delete-first rule and the undo-journal contract to the consent boundary.

### Core Layer (Phase 1)
- **audit skills**: Depend on [conventions]. Point Step 4 / Step 3 at the new contract; drop the bare `rm -rf`-only offer.

## Implementation Phases

### Phase 0: Foundation
**Goal**: One contract for reversible cleanup.

**Tasks**:
- [ ] Extend `reference/conventions.md` "Consent and safety boundary" with soft-delete-first (`.disabled` / trash root; `rm -rf` reserved) and the paths, journal line and kinds of "Feature: Undo journal", copied verbatim (no deps). Acceptance: `rg -nF "_checkup_trash/<YYYY-MM-DD>/settings-backup/<HHMMSS>-<level>-<file name>" reference/conventions.md`, `rg -nF "checkup-undo-log.md" reference/conventions.md` and `rg -nF "| <kind> | <source> -> <destination> | undo: <command>" reference/conventions.md` each print one line.

**Exit Criteria**: The shared boundary fully specifies reversible cleanup and the journal.

### Phase 1: Core
**Goal**: Audits use it.

**Tasks**:
- [ ] Update `audit-filesystem` Step 4: soft-delete-first for skills/hooks/rules/plugin versions; journal every action (depends on: Phase 0). Acceptance: the step no longer offers a bare `rm -rf` for restorable items and references the journal.
- [ ] Update `audit-config` Step 3: copy settings.json to the settings-backup path before the edit, journal the edit as `settings-edit` (depends on: Phase 0). Acceptance: `rg -n "settings-backup" skills/audit-config/SKILL.md` and `rg -n "checkup-undo-log.md" skills/audit-config/SKILL.md` each print a line.

**Exit Criteria**: Both audits soft-delete where possible and journal every destructive action.

## Test Strategy

### Critical Scenarios (skill examples / self-check)
- **Soft-delete skill**: an overlapping skill is renamed `.disabled` and journaled; the undo line restores the name.
- **Trash move**: a stale file moves into the trash root and is journaled; undo restores it.
- **Settings edit**: a redundant `permissions.allow` entry is removed after a backup, recorded verbatim, and journaled.
- **Hard delete reserved**: a regenerable cache may still use `rm -rf`, and is journaled.
- **No INFO action**: an INFO "could not determine" finding still triggers no deletion (existing rule preserved).

## Risks

- **Trash growth**: soft-deletes accumulate under the trash root. Mitigation: `audit-filesystem` already sweeps caches by age and size; the trash becomes one more channel it covers.
- **Scope creep into a script**: a journal/trash helper could balloon. Mitigation: this PRD is a prose contract plus the two skills following it; PRD 00017 scripts the same contract and adds no second one.
- **Confirmation regression**: do not turn grouped approval into per-item prompts. Mitigation: the Non-Goals call this out; reuse the existing boundary's grouping.
