---
catchup: skip
design: skip
ledger: deferred/202612271510-deferred.json
ledger_key: 1c699814a2d8
source_prd: 00021-exclude-dev-files-from-plugin-payload-v1.md
severity: high
---

# Triage: PRD hand-off steps 3-4 will fail the central repo CI (buvis/claude-plugins)....

> Closed 2026-12-27 (attended triage, no PRD): the finding is right, but the change belongs to `buvis/claude-plugins`, and a PRD of this repo cannot change another repo. The step "Let the claude-plugins validator accept the git-subdir source" of `docs/dev/project-management/plans/next-master.md` owns it and holds the exact change. It must be done before hand-off step 3 of PRD 00021.

## Problem

Deferred finding with no PRD owner when this stub was minted: batch `202612271510`, ledger `deferred/202612271510-deferred.json`, type `deferred_decision`, cycle `2`, consensus `1/3`, raised against `00021-exclude-dev-files-from-plugin-payload-v1.md`.

Issue: PRD hand-off steps 3-4 will fail the central repo CI (buvis/claude-plugins). validate-versions.mjs rejects any claude-checkup source other than url (line 56) and any path pin (line 59), and .github/workflows/validate-versions.yml runs it. The git-subdir object with path dist/claude-checkup turns it red. Make the validator accept git-subdir with path before the marketplace change.

## Solution

Attended triage. A human promotes this finding into a backlog PRD through normal PRD authoring and review, or closes it. Autopilot never drains `docs/dev/project-management/prds/hold/`, and this stub is never auto-promoted.

## Requirements

### Must have
- A triage decision for ledger key `1c699814a2d8`: a backlog PRD, or closed.

### Nice to have
- None until triage.

## Implementation

### Module: triage
- **Location**: `docs/dev/project-management/prds/hold/`
- **Responsibility**: hold ledger key `1c699814a2d8` from `00021-exclude-dev-files-from-plugin-payload-v1.md` until a human triages it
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
