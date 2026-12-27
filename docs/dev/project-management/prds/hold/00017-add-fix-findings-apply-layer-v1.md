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
- `fix-findings --apply <manifest>` executes every action as a move into PRD
  00001's trash root (nothing hard-deleted; everything recoverable) and appends
  one PRD 00001 journal line per executed action.
- Every action is classified narrowing (removes/deletes/tightens) or widening
  (adds/grants/loosens); narrowing applies, widening is listed for the human and
  never auto-applied.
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
- **Behavior**: trash-path and remove-settings-entry are narrowing; anything
  that adds a permission, enables a plugin, or grants scope is widening.
  Unknown → widening (the safe default: withhold auto-apply).

### Capability: Safe apply

#### Feature: Trash-first apply
- **Description**: execute narrowing actions reversibly.
- **Inputs**: classified manifest; `--apply`.
- **Outputs**: `trash-path` moves the target into PRD 00001's trash root with
  its path relative to the config dir kept (journal kind "trash");
  `remove-settings-entry` first copies the settings file to PRD 00001's
  settings-backup path, then removes the entry (journal kind `settings-edit`).
  Each executed action appends one journal line in PRD 00001's format to PRD
  00001's journal file.
- **Behavior**: all lines of one `--apply` run carry the run's start timestamp,
  which `--apply` prints as the run id. Widening actions are printed under
  "apply by hand", never executed. A blocked step (permission denial) stops and
  reports; it never retries or forces.

#### Feature: Plan and undo
- **Description**: dry-run and reversal.
- **Inputs**: `--plan`, or `--undo <run id>` (the start timestamp `--apply`
  printed).
- **Outputs**: `--plan` prints the classified action list and touches nothing;
  `--undo` runs the `undo:` command of every journal line with that timestamp,
  in reverse file order.
- **Behavior**: undo is best-effort and loud about anything it cannot restore
  (e.g. trash already emptied).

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
  Acceptance: unit tests cover each narrowing action, each widening action, and
  unknown→widening; a widening action that carries `classification: narrowing`
  in the manifest still classifies widening; an invalid manifest is rejected
  loudly.

**Exit Criteria**: classifier green; unknown defaults to widening (proven).

### Phase 1: Core
**Goal**: Apply is reversible and never widens.

**Tasks**:
- [ ] `--plan`/`--apply`/`--undo` on PRD 00001's trash root, settings-backup
  path and journal (depends on: Phase 0) - Acceptance: on a fixture config dir
  and manifest, `--plan` changes nothing; `--apply` moves files into the dated
  trash root and removes the settings entry after the backup copy; each
  executed action appends exactly one journal line that matches PRD 00001's
  format; widening actions are NOT executed; `--undo <run id>` restores the
  fixture exactly; a simulated permission denial stops without retry.

**Exit Criteria**: apply/undo round-trips a fixture; widening never auto-applied.

### Phase 2: Integration
**Goal**: One real emitter proves the contract end-to-end.

**Tasks**:
- [ ] audit-tombstones (00015) emits a fix manifest for its survivors; fix-findings
  consumes it (depends on: Phase 1, PRD 00015) - Acceptance: a tombstone survivor
  produces a manifest whose `--apply` trashes the artifact and whose `--undo`
  restores it. If 00015 has not landed, a hand-written equivalent manifest fixture
  satisfies acceptance (premise re-check: skip the live-emitter wiring, report it).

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

## Risks

- **A misclassified widening action gets auto-applied**: unknown→widening plus an
  explicit narrowing allowlist; the classifier is the most-tested unit.
- **Trash emptied before undo**: undo is loud about unrestorable items; nothing
  in this plugin empties the trash root, so only a manual cleanup ends the
  recovery window, and the SKILL says so.
- **Scope temptation to auto-apply widening "just this once"**: forbidden by
  design; the classifier has no override flag, and that absence is a test.
