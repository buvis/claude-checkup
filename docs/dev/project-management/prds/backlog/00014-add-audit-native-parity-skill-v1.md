# Add an audit-native-parity skill to claude-checkup

> Source: 2026-07-14 setup-review walkthrough in the buvis home repo (finding 11).
> Sibling ideas from the same review (S5): audit-tombstones, audit-references,
> fix-findings - separate PRDs. This one watches for bespoke components whose
> native Claude Code twin has reached parity.

## Overview

### Problem Statement

Homegrown components accumulate against a platform that keeps shipping native
equivalents, and nothing watches the overlap. The 2026-07-14 audit found six on
one machine: a personal `notify.py` beside native `agentPushNotifEnabled`, a
`review-fanout.workflow.js` beside the native Workflow tool (its port PRD parked
in hold), `track_cost.py` beside native `telemetry/`, the autoclaude loop beside
native cron/scheduled agents, and warden's `ask` surface beside the autoMode
classifier. None of the six existing checkup audits looks for this class, so it
is re-discovered by accident, if at all, and the maintenance bill for a
superseded component always lands at the worst moment.

### Target Users

Operators running a homegrown Claude layer (hooks, wrappers, workflows) who want
to fold bespoke code back to native as the platform catches up - and stop adding
features to components with a native twin.

### Success Metrics

- The skill reports each registered bespoke component with: its native twin, a
  parity verdict (none / partial / full), and a fold recommendation.
- It diffs the Claude Code changelog (or `claude --version` + release notes)
  since the last run and flags newly-arrived native features that match a
  registered component.
- A component with no registry entry is reported as "unclassified" so the
  register cannot silently rot to a stale world-view (the honest failure mode).
- Read-only: proposes, never folds (folding is fix-findings' job, S5).

## Functional Decomposition

### Capability: Parity register

#### Feature: Component register
- **Description**: a checked-in register mapping each bespoke component to its
  candidate native twin and last verdict.
- **Inputs**: `references/parity-register.yaml` (seeded with the six 2026-07-14
  overlaps); the live config surface (settings.json, hooks, workflows dir).
- **Outputs**: parsed register + a list of live bespoke components not in it.
- **Behavior**: unregistered components surface as "unclassified", never
  ignored; the register is the upkeep surface and its staleness is reported, not
  hidden.

#### Feature: Native-feature detection
- **Description**: determine whether each twin exists and how complete it is in
  the installed Claude Code.
- **Inputs**: `claude --version`, the settings JSON schema (native flags like
  `agentPushNotifEnabled`, `enableWorkflows`), and a changelog delta since the
  last run.
- **Outputs**: per-twin availability + a "newly arrived since last run" set.
- **Behavior**: version and schema are ground truth; changelog text is a hint,
  never the sole basis for a "full" verdict.

### Capability: Reporting

#### Feature: Fold-candidate report
- **Description**: render the register x parity matrix with a recommendation
  each (keep / stop-extending / fold).
- **Inputs**: register, availability, changelog delta.
- **Outputs**: report following the checkup house format; ends with the
  standard how-to-proceed block.
- **Behavior**: a "fold" recommendation names the tombstone it would create
  (composes with audit-tombstones, S5); no action taken.

## Structural Decomposition

### Repository Structure

```
skills/audit-native-parity/
├── SKILL.md                         # Maps to: all three features
├── references/parity-register.yaml  # Maps to: Component register (seeded)
├── scripts/parity_report.py         # Maps to: detection + reporting
└── scripts/test_parity_report.py    # Maps to: tests
skills/audit-claude-config/SKILL.md  # Changed: add audit-native-parity to the umbrella run
```

### Module: parity skill
- **Maps to capability**: Parity register, Reporting
- **Responsibility**: read register + config, detect native availability, report
- **Exports**: `parity_report.py` CLI; SKILL.md trigger-led description (<=250 chars)

### Module: umbrella wiring
- **Maps to capability**: Reporting
- **Responsibility**: include native-parity in the full `audit-claude-config` sweep
- **Exports**: one added invocation line

## Dependency Graph

### Foundation Layer (Phase 0)
No dependencies - built first.

- **register + detection script**: pure reads of config and version

### Core Layer (Phase 1)
- **report + umbrella wiring**: Depends on [register + detection script]

### Integration Layer (Phase 2)
- none (heading retained per template)

## Implementation Phases

### Phase 0: Foundation
**Goal**: Register parses; native detection is correct.

**Tasks**:
- [ ] Seed `parity-register.yaml` with the six 2026-07-14 overlaps + write
  `parity_report.py` detection (no deps) - Acceptance: unit tests cover a
  registered-and-available twin, a registered-and-absent twin, and an
  unclassified live component; `claude --version` parse pinned by a fixture.

**Exit Criteria**: detection green with pinned fixtures.

### Phase 1: Core
**Goal**: A usable report, wired into the umbrella audit.

**Tasks**:
- [ ] Report + how-to-proceed block; validator-green SKILL.md; add to
  `audit-claude-config` (depends on: Phase 0) - Acceptance: create-skill
  validator green; description <=250 chars; running `audit-claude-config`
  includes a native-parity section.

**Exit Criteria**: Success Metrics all verifiably true.

### Phase 2: Integration
**Goal**: none - retained for template parity.

**Tasks**:
- [ ] none

**Exit Criteria**: n/a.

## Test Strategy

### Critical Scenarios
- **Happy path**: register lists notify.py -> agentPushNotifEnabled, flag present
  → Expected: "fold candidate" with a named tombstone.
- **Edge case**: a bespoke workflow file not in the register → Expected:
  "unclassified", reported, not skipped.
- **Error case**: changelog unreachable → Expected: report proceeds on
  version+schema ground truth and says the changelog delta was unavailable.

## Risks

- **Register rot** (new bespoke components never added): the unclassified-report
  rule turns silence into a visible gap every run.
- **False "full parity"** folding something still needed: verdicts gate on
  version+schema, not changelog prose; folding is a separate, reversible step
  (fix-findings, trash-first).
