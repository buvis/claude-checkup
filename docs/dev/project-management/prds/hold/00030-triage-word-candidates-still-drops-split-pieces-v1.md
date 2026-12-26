---
catchup: skip
design: skip
ledger: deferred/202612251821-deferred.json
ledger_key: b48d2e0de5c3
source_prd: 00015-add-audit-tombstones-skill-v1.md
severity: high
---

# Triage: `_word_candidates` still drops split pieces when a nested parse contains an o...

## Problem

Deferred finding with no PRD owner when this stub was minted: batch `202612251821`, ledger `deferred/202612251821-deferred.json`, type `cap-overflow`, cycle `2`, consensus `1/3`, op_id `6e75f68408ff-dd0`, raised against `00015-add-audit-tombstones-skill-v1.md`.

Issue: `_word_candidates` still drops split pieces when a nested parse contains an operator. For `bash -c 'grep -f"/gone/pidash" input; true'`, the nested parser produces `-f/gone/pidash` and loses the required `/gone/pidash` candidate. The audit can report green for this dangling reference. Always include `_PIECE_SPLIT.split(word)` as required by amended step 2. Add a regression test with and without `; true`.

## Solution

Attended triage. A human promotes this finding into a backlog PRD through normal PRD authoring and review, or closes it. Autopilot never drains `docs/dev/project-management/prds/hold/`, and this stub is never auto-promoted.

## Requirements

### Must have
- A triage decision for ledger key `b48d2e0de5c3`: a backlog PRD, or closed.

### Nice to have
- None until triage.

## Implementation

### Module: triage
- **Location**: `docs/dev/project-management/prds/hold/`
- **Responsibility**: hold ledger key `b48d2e0de5c3` from `00015-add-audit-tombstones-skill-v1.md` until a human triages it
- **Exports**: none

### Dependencies
- triage: No dependencies (foundation)

## Tasks

### Phase 0: Foundation
- [ ] triage: promote to backlog or close - Acceptance: this file is no longer under docs/dev/project-management/prds/hold/

### Phase 1: Core
No implementation tasks until attended triage.

## Success Criteria

- This file is no longer under `docs/dev/project-management/prds/hold/`.
