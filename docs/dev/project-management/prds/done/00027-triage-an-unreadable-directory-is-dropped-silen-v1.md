---
catchup: skip
design: skip
ledger: deferred/202612251821-deferred.json
ledger_key: 961140104775
source_prd: 00003-make-audits-fail-loud-on-unreadable-inputs-v1.md
severity: high
---

# Triage: An unreadable directory is dropped silently by every glob. Reproduced with ch...

> Closed 2026-12-27 (attended triage, no PRD): the approved design of PRD 00003 accepts this limit (its review log: a glob yields nothing for a directory that cannot be listed), and no such directory exists in a config today; the reproduction needs `chmod 000` on a project directory. Open it again with a new PRD if a real config shows it.

## Problem

Deferred finding with no PRD owner when this stub was minted: batch `202612251821`, ledger `deferred/202612251821-deferred.json`, type `deferral`, cycle `1`, raised against `00003-make-audits-fail-loud-on-unreadable-inputs-v1.md`.

Issue: An unreadable directory is dropped silently by every glob. Reproduced with chmod 000 on `projects/<p>`, which holds a CLAUDE.md with a GitHub token, a memory file and a session: audit_config gives 0 findings and empty skipped, audit_context gives no components and empty skipped, and analyze gives 0 sessions and sessions_unparseable 0. An unreadable `projects/` or `skills/` root does the same

## Solution

Attended triage. A human promotes this finding into a backlog PRD through normal PRD authoring and review, or closes it. Autopilot never drains `docs/dev/project-management/prds/hold/`, and this stub is never auto-promoted.

## Requirements

### Must have
- A triage decision for ledger key `961140104775`: a backlog PRD, or closed.

### Nice to have
- None until triage.

## Implementation

### Module: triage
- **Location**: `docs/dev/project-management/prds/hold/`
- **Responsibility**: hold ledger key `961140104775` from `00003-make-audits-fail-loud-on-unreadable-inputs-v1.md` until a human triages it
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
