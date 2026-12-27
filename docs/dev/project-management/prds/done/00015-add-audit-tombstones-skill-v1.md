---
eligibility: test -f docs/dev/project-management/prds/done/00023-fix-python-39-crash-and-false-mcp-disconnects-v1.md
---

# Add an audit-tombstones skill to claude-checkup

> Closed 2026-12-27: the code is on master, and PRD 00029 closed the open review findings.

> Source: 2026-07-14 setup-review walkthrough in the buvis home repo (finding 12,
> from S5). Sibling PRDs: 00014 (native-parity), 00016 (references), 00017
> (fix-findings). Root cause the whole set addresses: detection is strong,
> application is manual - decided-dead things keep running.

## Overview

### Problem Statement

Things die by prose here - a memory note, a PRD in hold, a decision in chat -
while their artifacts keep running. pidash was sentenced 2026-07-13 (memory +
PRD 00063) and still fired six hooks for a day-plus; a duplicate gateguard was
parked in hold while double-firing every call; a serena hook matcher outlived
its server. No audit catches this class because every artifact still *resolves*
- the skills-inventory agent verified pidash's deps as present while they were
being deleted. Nothing makes a retirement decision machine-checkable.

### Target Users

Operators who retire subsystems and need the decision enforced until the
artifacts are actually gone.

### Success Metrics

- A JSON register (name, decided-on date, successor, artifact globs) at
  `~/.local/state/claude-checkup/tombstones.json` is read and each entry
  checked: any surviving artifact is reported LOUD with its age-since-death.
  The plugin ships only an example register; the live one is machine data and
  never lives inside the plugin.
- On the 2026-07-14 machine state (post-cleanup) the register is green; seeded
  with a pidash entry against pre-cleanup state it would have flagged all six
  hooks plus `~/.pidash`.
- Read-only: reports survivors, never deletes (that is fix-findings, 00017).

## Functional Decomposition

### Capability: Tombstone enforcement

#### Feature: Register parse
- **Description**: read the tombstone register.
- **Inputs**: the live register `--register PATH`, default
  `~/.local/state/claude-checkup/tombstones.json` (the same per-machine root as
  PRD 00013's prefix history); a JSON list where each entry has `name`,
  `decided_on`, `successor`, `artifacts` (glob list).
- **Outputs**: parsed entries; malformed entries reported, not skipped silently.
- **Behavior**: an empty or missing register reports "no tombstones tracked" and
  exits 0 (the tool is opt-in per machine). The plugin ships
  `references/tombstones.example.json` (one pidash entry) and never reads it as
  the register; the SKILL.md tells the user to copy it to the live path to
  start.

#### Feature: Survivor check
- **Description**: for each tombstone, test whether any named artifact still
  exists.
- **Inputs**: entry globs, resolved against the filesystem and settings.json
  (a hook command string counts as a surviving artifact).
- **Outputs**: per-tombstone survivor list with days-since-`decided_on`.
- **Behavior**: a settings/hook reference is a survivor even if the script file
  is already deleted (a dangling registration is the worst survivor) - this is
  where audit-tombstones and audit-references (00016) touch; tombstones checks
  KNOWN-dead names, references checks ALL pointers.

### Capability: Reporting

#### Feature: Loud survivor report
- **Description**: render survivors, loudest for the oldest deaths.
- **Inputs**: survivor lists.
- **Outputs**: checkup-format report ending in the how-to-proceed block.
- **Behavior**: zero survivors renders a one-line green; any survivor is a
  non-zero-severity finding.

## Structural Decomposition

### Repository Structure

```
skills/audit-tombstones/
├── SKILL.md                         # Maps to: all features
├── references/tombstones.example.json  # Maps to: Register parse (example only)
├── scripts/tombstones.py            # Maps to: survivor check + report
└── scripts/test_tombstones.py       # Maps to: tests
skills/audit-claude-config/SKILL.md  # Changed: add to umbrella run
```

### Module: tombstones skill
- **Maps to capability**: Tombstone enforcement, Reporting
- **Responsibility**: parse register, test artifacts, report survivors
- **Exports**: `tombstones.py` CLI; validator-green SKILL.md
- New symbols: `decided_on`, `successor`, `artifacts`

## Dependency Graph

### Foundation Layer (Phase 0)
No dependencies - built first.

- **register + survivor check**: pure reads of the JSON register, filesystem, settings.json

### Core Layer (Phase 1)
- **report + umbrella wiring**: Depends on [register + survivor check]

### Integration Layer (Phase 2)
- none (heading retained per template)

## Implementation Phases

### Phase 0: Foundation
**Goal**: Register-driven survivor detection.

**Tasks**:
- [ ] `tombstones.py` + example register + tests (no deps) - Acceptance: unit
  tests, each passing `--register` with a tmp path, cover a green tombstone (all
  artifacts gone), a survivor (a glob still matches), a settings-string
  survivor, a malformed entry, and a missing register ("no tombstones tracked",
  exit 0); a pidash fixture (pre-cleanup tree) flags six hooks + `~/.pidash`; a
  test asserts `references/tombstones.example.json` parses as JSON.

**Exit Criteria**: detection green with fixtures.

### Phase 1: Core
**Goal**: Report wired into the umbrella audit.

**Tasks**:
- [ ] Report + how-to-proceed; validator-green SKILL.md; add to
  `audit-claude-config` (depends on: Phase 0) - Acceptance: create-skill
  validator green; description <=250 chars; umbrella run includes a tombstones
  section.

**Exit Criteria**: Success Metrics all verifiably true.

### Phase 2: Integration
**Goal**: none - retained for template parity.

**Tasks**:
No tasks.

**Exit Criteria**: n/a.

## Test Strategy

### Critical Scenarios
- **Happy path**: pidash tombstone, all artifacts gone → Expected: green line.
- **Edge case**: a hook script deleted but its settings.json registration
  remains → Expected: flagged as a survivor (dangling registration).
- **Error case**: register file missing → Expected: "no tombstones tracked",
  exit 0.

## Risks

- **Register never updated on new retirements**: documented as the one upkeep
  duty; the fix-findings composition makes acting on survivors cheap enough that
  keeping the register current pays off.
- **Glob over-matches a live artifact**: globs are per-entry and reviewed when
  written; a false survivor is a loud report, never an auto-deletion.
