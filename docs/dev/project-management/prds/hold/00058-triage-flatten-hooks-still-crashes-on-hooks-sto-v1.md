---
catchup: skip
design: skip
ledger: deferred/202612281027-deferred.json
ledger_key: 2e33a233406a
source_prd: 00041-share-one-hook-command-reader-v1.md
severity: high
---

# Triage: `flatten_hooks` still crashes on `{"hooks":{"Stop":[{"hooks":5}]}}` (TypeErro...

## Problem

Deferred finding with no PRD owner when this stub was minted: batch `202612281027`, ledger `deferred/202612281027-deferred.json`, type `cap-overflow`, cycle `2`, consensus `3/3`, op_id `15b56cfd397f-dd6`, raised against `00041-share-one-hook-command-reader-v1.md`.

Issue: `flatten_hooks` still crashes on `{"hooks":{"Stop":[{"hooks":5}]}}` (TypeError) because iteration begins before the nested container is validated, and on a top-level `hooks` that is not an object (AttributeError). The new changelog line says that a malformed hook entry no longer stops the audit. Validate both containers and test that later valid groups still run

## Solution

Attended triage. A human promotes this finding into a backlog PRD through normal PRD authoring and review, or closes it. Autopilot never drains `docs/dev/project-management/prds/hold/`, and this stub is never auto-promoted.

## Requirements

### Must have
- A triage decision for ledger key `2e33a233406a`: a backlog PRD, or closed.

### Nice to have
- None until triage.

## Implementation

### Module: triage
- **Location**: `docs/dev/project-management/prds/hold/`
- **Responsibility**: hold ledger key `2e33a233406a` from `00041-share-one-hook-command-reader-v1.md` until a human triages it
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
