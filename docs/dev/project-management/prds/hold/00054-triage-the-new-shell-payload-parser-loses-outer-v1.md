---
catchup: skip
design: skip
ledger: deferred/202612281027-deferred.json
ledger_key: 64ee92b2d086
source_prd: 00041-share-one-hook-command-reader-v1.md
severity: high
---

# Triage: The new shell payload parser loses outer expansion. In `bash -c "bash '$HOME/...

## Problem

Deferred finding with no PRD owner when this stub was minted: batch `202612281027`, ledger `deferred/202612281027-deferred.json`, type `cap-overflow`, cycle `2`, consensus `1/3`, op_id `15b56cfd397f-dd2`, raised against `00041-share-one-hook-command-reader-v1.md`.

Issue: The new shell payload parser loses outer expansion. In `bash -c "bash '$HOME/hooks/a.sh'"`, the outer shell expands `$HOME`, but the recursive reader assigns `UNEXPANDED` and skips the script. Preserve the outer quoting context and test against an exec payload where the single quotes really prevent expansion

## Solution

Attended triage. A human promotes this finding into a backlog PRD through normal PRD authoring and review, or closes it. Autopilot never drains `docs/dev/project-management/prds/hold/`, and this stub is never auto-promoted.

## Requirements

### Must have
- A triage decision for ledger key `64ee92b2d086`: a backlog PRD, or closed.

### Nice to have
- None until triage.

## Implementation

### Module: triage
- **Location**: `docs/dev/project-management/prds/hold/`
- **Responsibility**: hold ledger key `64ee92b2d086` from `00041-share-one-hook-command-reader-v1.md` until a human triages it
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
