---
catchup: skip
design: skip
ledger: deferred/202612281027-deferred.json
ledger_key: 95200dacf982
source_prd: 00041-share-one-hook-command-reader-v1.md
severity: high
---

# Triage: Rework regression: quoted command text that starts with a path and ends in a...

## Problem

Deferred finding with no PRD owner when this stub was minted: batch `202612281027`, ledger `deferred/202612281027-deferred.json`, type `cap-overflow`, cycle `2`, consensus `1/3`, op_id `15b56cfd397f-dd1`, raised against `00041-share-one-hook-command-reader-v1.md`.

Issue: Rework regression: quoted command text that starts with a path and ends in a relative script is now one target that holds its arguments. `ssh host "/usr/bin/login hunter2 deploy.sh"` makes the config audit print `INFO ... not fully read: /usr/bin/login hunter2 deploy.sh`, where the older readers gave `deploy.sh`. This prints a password and breaks "A target holds no text behind the path"; `"/usr/bin/python3 script.py"` also gives a false missing-file INFO. Split such text when it starts with a program followed by more words, and test both cases while keeping quoted paths with spaces whole

## Solution

Attended triage. A human promotes this finding into a backlog PRD through normal PRD authoring and review, or closes it. Autopilot never drains `docs/dev/project-management/prds/hold/`, and this stub is never auto-promoted.

## Requirements

### Must have
- A triage decision for ledger key `95200dacf982`: a backlog PRD, or closed.

### Nice to have
- None until triage.

## Implementation

### Module: triage
- **Location**: `docs/dev/project-management/prds/hold/`
- **Responsibility**: hold ledger key `95200dacf982` from `00041-share-one-hook-command-reader-v1.md` until a human triages it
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
