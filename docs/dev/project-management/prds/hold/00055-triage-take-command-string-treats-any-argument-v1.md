---
catchup: skip
design: skip
ledger: deferred/202612281027-deferred.json
ledger_key: 93b56d1c7080
source_prd: 00041-share-one-hook-command-reader-v1.md
severity: high
---

# Triage: `_take_command_string` treats any argument named `bash`, `sh` or `zsh` as a l...

## Problem

Deferred finding with no PRD owner when this stub was minted: batch `202612281027`, ledger `deferred/202612281027-deferred.json`, type `cap-overflow`, cycle `2`, consensus `1/3`, op_id `15b56cfd397f-dd3`, raised against `00041-share-one-hook-command-reader-v1.md`.

Issue: `_take_command_string` treats any argument named `bash`, `sh` or `zsh` as a launched shell. `exec_targets("echo", ["bash", "-c", "$HOME/ghost.sh"])` now checks a literal argument as an expanded script. Restrict payload recognition to executable positions and supported wrappers

## Solution

Attended triage. A human promotes this finding into a backlog PRD through normal PRD authoring and review, or closes it. Autopilot never drains `docs/dev/project-management/prds/hold/`, and this stub is never auto-promoted.

## Requirements

### Must have
- A triage decision for ledger key `93b56d1c7080`: a backlog PRD, or closed.

### Nice to have
- None until triage.

## Implementation

### Module: triage
- **Location**: `docs/dev/project-management/prds/hold/`
- **Responsibility**: hold ledger key `93b56d1c7080` from `00041-share-one-hook-command-reader-v1.md` until a human triages it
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
