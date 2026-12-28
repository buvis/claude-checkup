---
catchup: skip
design: skip
ledger: deferred/202612281027-deferred.json
ledger_key: 02e47b377752
source_prd: 00041-share-one-hook-command-reader-v1.md
severity: high
---

# Triage: Rework regression: quoted command text that holds an option before its script...

## Problem

Deferred finding with no PRD owner when this stub was minted: batch `202612281027`, ledger `deferred/202612281027-deferred.json`, type `cap-overflow`, cycle `2`, consensus `1/3`, op_id `15b56cfd397f-dd0`, raised against `00041-share-one-hook-command-reader-v1.md`.

Issue: Rework regression: quoted command text that holds an option before its script keeps only the program. `eval "/usr/bin/nice -n 10 /x/risky.sh"` yields `/usr/bin/nice`, so the risky script is not scanned and a missing one is not reported; the pre-PRD reader and 910f9f7 gave `/x/risky.sh`. `ssh host "/usr/bin/python3 -u /srv/x.py"` and exec `bash -c` with an inner `eval` fail the same way. Look for a second path in the text behind the cut, not only in `head`, and add a case with an option before the script

## Solution

Attended triage. A human promotes this finding into a backlog PRD through normal PRD authoring and review, or closes it. Autopilot never drains `docs/dev/project-management/prds/hold/`, and this stub is never auto-promoted.

## Requirements

### Must have
- A triage decision for ledger key `02e47b377752`: a backlog PRD, or closed.

### Nice to have
- None until triage.

## Implementation

### Module: triage
- **Location**: `docs/dev/project-management/prds/hold/`
- **Responsibility**: hold ledger key `02e47b377752` from `00041-share-one-hook-command-reader-v1.md` until a human triages it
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
