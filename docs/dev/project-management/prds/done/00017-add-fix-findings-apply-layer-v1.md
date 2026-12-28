---
eligibility: test -f docs/dev/project-management/prds/done/00001-add-safe-delete-remediation-to-claude-checkup-v1.md && test -f docs/dev/project-management/prds/done/00029-fix-tombstone-candidates-in-nested-commands-v1.md
---

# Add a fix-findings apply layer to claude-checkup

> Source: 2026-07-14 setup-review walkthrough in the buvis home repo (finding 12,
> from S5). Sibling PRDs: 00014 (native-parity), 00015 (tombstones), 00016
> (references). This is the capstone: the other audits detect, this one applies.
> Prerequisite: PRD 00001. It pins the one trash root, settings-backup path, undo
> journal and journal line in `reference/conventions.md`; this PRD scripts that
> contract and defines no trash or undo record of its own.

> Correction (2026-12-27): the design failed its review twice, because the text
> below asked for more than the goal needs. The goal stands: never widen access,
> always reversible. The rule is now: act only on the clear case, leave every
> other case to the person. See "Decisions of 2026-12-27" for each change.

> Split (2026-12-28): this PRD is the first part. It moves files into the trash
> root and back, and changes no settings file. Edits of settings files are PRD
> 00059 (`prds/hold/`), because the third review still found blockers there.

## Overview

### Problem Statement

Detection was never the gap - application was. pidash was flagged by the cost
triage (2026-07-14) and the config audit (2026-07-10) and kept running until a
human said "remove it". Every claude-checkup audit ends in a markdown report
that a human then hand-executes, so findings die in reports. The auto-mode
classifier demonstrated the safe primitive this session: it denied a settings
*rewrite* as self-modification but allowed pure *deletions* - narrowing changes
are safe to apply, widening changes are not.

### Target Users

Operators who run audits and want the safe, mechanical fixes applied without
hand-transcribing them.

### Success Metrics

- Audits can emit a machine-applicable fix manifest (a typed list of actions:
  trash-path, remove-settings-entry).
- `fix-findings --apply <manifest>` executes each clear trash-path action
  reversibly: the file moves into PRD 00001's trash root (nothing hard-deleted;
  everything recoverable). It appends one PRD 00001 journal line per executed
  action. It lists each settings entry for the human and edits no settings file.
- Every action is classified narrowing (removes/deletes/tightens) or widening
  (adds/grants/loosens, or can remove a guard). A clear trash-path action
  applies. Each other action is listed for the human with the reason and never
  auto-applied.
- A dry-run (`--plan`) prints exactly what would happen and touches nothing.

## Functional Decomposition

### Capability: Fix manifest

#### Feature: Manifest schema
- **Description**: a typed, audit-emitted list of remediation actions.
- **Inputs**: produced by audits (tombstones/references/config) or hand-written.
- **Outputs**: validated manifest objects: `{action, target, source_finding}`.
- **Behavior**: an unrecognized action type is rejected at parse (fail-loud),
  never silently skipped. A `classification` key in the manifest is ignored:
  the classifier always computes the classification.

#### Feature: Narrowing/widening classifier
- **Description**: label each action by blast direction.
- **Inputs**: the action.
- **Outputs**: `narrowing` | `widening`.
- **Behavior**: trash-path is narrowing. remove-settings-entry is narrowing only
  for a `permissions.allow` entry. Any other settings removal, each hook
  included, is widening, because a deny rule or a guard can go with it. Anything
  that adds a permission, enables a plugin, or grants scope is widening. Unknown
  → widening (the safe default: withhold auto-apply).

### Capability: Safe apply

#### Feature: Trash-first apply
- **Description**: execute narrowing actions reversibly.
- **Inputs**: classified manifest; `--apply`.
- **Outputs**: `trash-path` moves the target into PRD 00001's trash root with
  its path relative to the config dir kept (journal kind "trash").
  `remove-settings-entry` is listed for the human.
  Each executed action appends one journal line in PRD 00001's format to PRD
  00001's journal file.
- **Behavior**: all lines of one `--apply` run carry the run's start timestamp,
  which `--apply` prints as the run id. Widening actions are printed under
  "apply by hand", never executed. So is each narrowing action that is not
  clearly safe: a trash target that is not a hook file directly in `hooks/` or a
  plain skill directly in `skills/` of the config dir; a target that the settings,
  another file in `hooks/`, or a skill, agent or command definition still names,
  or may name; a target with the same name as another skill, agent, command or
  hook file; a taken trash path. A blocked step (permission denial) stops and
  reports; it never retries or forces. No output holds the text of a hook command.

#### Feature: Plan and undo
- **Description**: dry-run and reversal.
- **Inputs**: `--plan`, or `--undo <run id>` (the start timestamp `--apply`
  printed).
- **Outputs**: `--plan` prints the classified action list and touches nothing;
  `--undo` reverses every journal line with that timestamp, in reverse file
  order, with the effect of its `undo:` command. It passes no journal text to a
  shell.
- **Behavior**: undo is best-effort and loud about anything it cannot restore
  (e.g. trash already emptied). A second undo of one run changes nothing.

## Structural Decomposition

### Repository Structure

```
skills/fix-findings/
├── SKILL.md                      # Maps to: all features
├── scripts/fix_findings.py       # Maps to: parse, classify, apply, plan, undo
└── scripts/test_fix_findings.py  # Maps to: tests
reference/fix-manifest-schema.md   # Maps to: Manifest schema (shared contract)
skills/audit-tombstones/scripts/tombstones.py       # emits a manifest (reference consumer)
skills/audit-tombstones/scripts/test_tombstones.py  # emitter test (Phase 2)
skills/audit-tombstones/SKILL.md                    # documents --manifest
README.md                          # lists the skill
CHANGELOG.md                       # [Unreleased], Added
```

### Module: fix-findings
- **Maps to capability**: Fix manifest, Safe apply
- **Responsibility**: validate manifest, classify, apply trash-first, plan, undo
- **Exports**: `fix_findings.py` CLI (`--plan`/`--apply`/`--undo`); the manifest
  schema other skills import
- New symbols: `narrowing`, `widening`

## Dependency Graph

### Foundation Layer (Phase 0)
No code dependencies - built first. Prerequisite: PRD 00001 (the trash and
journal contract in `reference/conventions.md`) is done.

- **manifest schema + classifier**: pure data + pure function

### Core Layer (Phase 1)
- **apply/plan/undo**: Depends on [manifest schema + classifier]

### Integration Layer (Phase 2)
- **audit emitters**: Depends on [manifest schema] - one audit (tombstones) emits
  a manifest as the reference consumer; others follow in their own PRDs

## Implementation Phases

### Phase 0: Foundation
**Goal**: Schema and classifier are correct and safe by default.

**Tasks**:
- [ ] Manifest schema + narrowing/widening classifier + tests (no deps) -
  Acceptance: unit tests cover each narrowing action, each widening action (the
  removal of a `deny` entry and of a `Stop` hook included), and
  unknown→widening; a widening action that carries `classification: narrowing`
  in the manifest still classifies widening; an invalid manifest is rejected
  loudly.

**Exit Criteria**: classifier green; unknown defaults to widening (proven).

### Phase 1: Core
**Goal**: Apply is reversible and never widens.

**Tasks**:
- [ ] `--plan`/`--apply`/`--undo` on PRD 00001's trash root and journal (depends
  on: Phase 0) - Acceptance: on a fixture config dir and manifest, `--plan`
  changes nothing; `--apply` moves files into the dated trash root; each executed
  action appends exactly one journal line that matches PRD 00001's format;
  widening actions are NOT executed; no settings file changes; a file that a live
  hook command or another hook file still names is NOT moved; `--undo <run id>`
  restores the fixture exactly; a simulated permission denial stops without
  retry.

**Exit Criteria**: apply/undo round-trips a fixture; widening never auto-applied.

### Phase 2: Integration
**Goal**: One real emitter proves the contract end-to-end.

**Tasks**:
- [ ] audit-tombstones (00015) emits a fix manifest for its survivors; fix-findings
  consumes it (depends on: Phase 1, PRD 00015) - Acceptance: a tombstone survivor
  produces a manifest whose `--apply` trashes the artifact and whose `--undo`
  restores it; a survivor that settings still register is listed by hand, both
  the settings entry and the file. If 00015 has not landed, a hand-written
  equivalent manifest fixture satisfies acceptance (premise re-check: skip the
  live-emitter wiring, report it).

**Exit Criteria**: Success Metrics all verifiably true.

## Test Strategy

### Critical Scenarios
- **Happy path**: manifest of three trash-path actions → `--apply` moves all
  three into the trash root, three journal lines written, `--undo` restores all
  three.
- **Edge case**: manifest mixes a trash-path action and a permission-grant →
  Expected: the move applied, grant printed under "apply by hand", exit reports
  the split.
- **Error case**: apply hits a permission denial on step 2 of 3 → Expected: stop
  after step 1, report the denial, leave one valid journal line for step 1.
- **Unclear case**: a live hook command holds a wildcard or an unknown variable →
  Expected: no file moves, each trash-path is printed under "apply by hand".

## Decisions of 2026-12-27

Decision 4, and in decision 1 the limit to two folders, are of 2026-12-28.
Each one replaces a rule of the first version that forced complexity. The two
failed design runs are in `designs/00017-*-design-failed.md`.

1. **Trash only a hook file in `hooks/` and a plain skill in `skills/` of the
   config dir.** Was: any path. A path elsewhere can be a settings file, a plugin
   with a guard hook, or a rule text that restricts Claude. An agent definition
   can itself restrict tools. A plain skill has its folder name, no hooks and no
   plugin in it. The first design needed ten refusal rules and still missed
   plugins. Cost: agents, commands and a target such as `~/.pidash` are listed for
   the human.
2. **The human removes each hook registration.** Was: every settings removal is
   narrowing. A hook of any event can be a guard: a `PreToolUse` hook can deny, a
   `Stop` hook can block the end of a turn. To find which program a command runs
   also needs shell analysis, and an undo could bring a hook back without its
   file. Cost: for a retired hook the human removes the settings entry that the
   tool names, then the tool moves the file with a new manifest.
3. **An unclear hook command stops every trash move.** Was: resolve what the
   shell would run. A wildcard, an unknown variable or a command substitution
   makes the command unclear. The tool does not parse further. On the author's
   setup 0 of 22 hook commands are unclear. The tool also searches the other
   hook files and the skill, agent and command definitions for the name, in the
   config dir and in the `.claude` folder of the project. On the same setup,
   settings never name 15 of the 18 hook scripts; only another hook file does.
   Logs and tool caches are not searched: they name every script and load none.
   A skill, agent or command definition with its own `hooks` counts as unclear,
   and so does a command that runs in a folder that the tool cannot know.
4. **No edit of a settings file in this part** (2026-12-28). Was: remove a
   settings entry after a backup, and restore the backup on undo. Three reviews
   found new ways in which that undo gives a permission back or loses a guard, and
   no audit emits an action for a `permissions.allow` entry yet. PRD 00059 holds
   this part with its findings. Cost: the human removes these entries.
5. **A taken trash path is left to the human.** Was: a `-<HHMMSS>` suffix. A path
   that the journal already names counts as taken, also after an undo. So one
   trash path has one journal line, and a repeated undo cannot touch the item of
   another run. Cost: the tool moves an item of one name once per day.

## Risks

- **A misclassified widening action gets auto-applied**: unknown→widening plus an
  explicit narrowing allowlist; the classifier is the most-tested unit.
- **A live script loads a trashed file without naming it** (a loader that takes
  every file of a folder, a hook script outside `hooks/`, the settings of another
  project): not detectable from text. `--plan` prints what it did not check, the
  human consents before `--apply`, and `--undo` restores the file.
- **Trash emptied before undo**: undo is loud about unrestorable items; nothing
  in this plugin empties the trash root, so only a manual cleanup ends the
  recovery window, and the SKILL says so.
- **Scope temptation to auto-apply widening "just this once"**: forbidden by
  design; the classifier has no override flag, and that absence is a test.
