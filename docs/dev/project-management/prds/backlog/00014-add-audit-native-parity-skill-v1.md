---
eligibility: test -f docs/dev/project-management/prds/done/00023-fix-python-39-crash-and-false-mcp-disconnects-v1.md
---

# Add an audit-native-parity skill to claude-checkup

> Source: 2026-07-14 setup-review walkthrough in the buvis home repo (finding 11).
> Sibling ideas from the same review (S5): audit-tombstones, audit-references,
> fix-findings - separate PRDs. This one watches for bespoke components whose
> native Claude Code twin has reached parity.

## Overview

### Problem Statement

Homegrown components accumulate against a platform that keeps shipping native
equivalents, and nothing watches the overlap. The 2026-07-14 audit (S6 in
~/.claude/docs/dev/project-management/audit-results/2026-07-14-claude-setup-brutal-review.md)
found five on one machine: a personal `notify.py` beside native
`agentPushNotifEnabled`, a `review-fanout.workflow.js` beside the native
Workflow tool (its port PRD parked in hold), `track_cost.py` beside native
`telemetry/`, the autoclaude loop beside native cron/scheduled agents, warden's
`ask` surface beside the autoMode classifier. None of the six existing checkup audits looks for this class, so it
is re-discovered by accident, if at all, and the maintenance bill for a
superseded component always lands at the worst moment.

### Target Users

Operators running a homegrown Claude layer (hooks, wrappers, workflows) who want
to fold bespoke code back to native as the platform catches up - and stop adding
features to components with a native twin.

### Success Metrics

- The skill reports each registered bespoke component with: its native twin, a
  parity verdict (none / partial / full), and a fold recommendation.
- A component with no registry entry is reported as "unclassified" so the
  register cannot silently rot to a stale world-view (the honest failure mode).
- Read-only: proposes, never folds (folding is fix-findings' job, S5).

## Functional Decomposition

### Capability: Parity register

#### Feature: Component register
- **Description**: a checked-in register mapping each bespoke component to its
  candidate native twin and last verdict.
- **Inputs**: `references/parity-register.json`, a JSON list of objects with
  `component`, `twin` and `verdict` (`none` / `partial` / `full`); the live
  config surface (global settings.json and settings.local.json hooks, the
  workflows dir).
- **Outputs**: parsed register + a list of live bespoke components not in it.
- **Behavior**: a live bespoke component is (a) each token of a hook `command`
  in the global settings.json or settings.local.json `hooks` block that ends in
  `.py`, `.js`, `.mjs` or `.sh`, or (b) each `*.workflow.js` file in
  `<config dir>/workflows/`; it is identified by its file base name. Plugin
  hooks and wrappers outside the config dir are not enumerated, so register
  entries for them get verdicts but never appear as unclassified. Unregistered
  components surface as "unclassified", never ignored; the register is the
  upkeep surface and its staleness is reported, not hidden.
- **Seed entries** (five, component -> twin): `notify.py` -> the
  `agentPushNotifEnabled` setting; `review-fanout.workflow.js` -> the native
  Workflow tool; `track_cost.py` -> native telemetry; autoclaude loop -> native
  cron/scheduled agents; warden ask surface -> the `autoMode` classifier.
  No native Tasks entry: the review names no bespoke twin for it (decided 2026-12-12).

#### Feature: Native-feature detection
- **Description**: determine whether each twin exists and how complete it is in
  the installed Claude Code.
- **Inputs**: `claude --version` and the settings JSON schema (native flags
  like `agentPushNotifEnabled` and enableWorkflows).
- **Outputs**: per-twin availability.
- **Behavior**: version and schema are the only ground truth; the skill reads
  no changelog and keeps no state between runs.

### Capability: Reporting

#### Feature: Fold-candidate report
- **Description**: render the register x parity matrix with a recommendation
  each (keep / stop-extending / fold).
- **Inputs**: register, availability.
- **Outputs**: report following the checkup house format; ends with the
  standard how-to-proceed block.
- **Behavior**: a "fold" recommendation names the tombstone it would create
  (composes with audit-tombstones, S5); no action taken.

## Structural Decomposition

### Repository Structure

```
skills/audit-native-parity/
├── SKILL.md                         # Maps to: all three features
├── references/parity-register.json  # Maps to: Component register (seeded)
├── scripts/parity_report.py         # Maps to: detection + reporting
├── scripts/conftest.py              # sys.path bootstrap for lib/ (same pattern as audit-prefix)
└── scripts/test_parity_report.py    # Maps to: tests
skills/audit-claude-config/SKILL.md  # Changed: add audit-native-parity to the umbrella run
README.md                            # skill table row, audit count, python3 helper list
CHANGELOG.md                         # [Unreleased] / Added entry in the same commit
```

### Module: parity skill
- **Maps to capability**: Parity register, Reporting
- **Responsibility**: read register + config, detect native availability, report
- **Exports**: `parity_report.py` CLI; SKILL.md trigger-led description (<=250 chars)
- New symbols: `component`, `twin`, `verdict`, `partial`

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
- [ ] Seed `parity-register.json` with the five seed entries + write
  `parity_report.py` detection (no deps) - Acceptance: unit tests cover a
  registered-and-available twin, a registered-and-absent twin, an unclassified
  hook script and an unclassified `*.workflow.js` file (the two enumeration
  rules), and a plugin hook that is never enumerated; a test asserts the
  shipped register parses as JSON and holds five entries; `claude --version`
  parse pinned by a fixture.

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
No tasks.

**Exit Criteria**: n/a.

## Test Strategy

### Critical Scenarios
- **Happy path**: register lists notify.py -> agentPushNotifEnabled, flag present
  → Expected: "fold candidate" with a named tombstone.
- **Edge case**: a bespoke workflow file not in the register → Expected:
  "unclassified", reported, not skipped.
- **Error case**: register file is not valid JSON → Expected: non-zero exit
  with the parse error on stderr (the script-failure contract), no report.

## Risks

- **Register rot** (new bespoke components never added): the unclassified-report
  rule turns silence into a visible gap every run.
- **False "full parity"** folding something still needed: verdicts gate on
  version+schema only; folding is a separate, reversible step
  (fix-findings, trash-first).
