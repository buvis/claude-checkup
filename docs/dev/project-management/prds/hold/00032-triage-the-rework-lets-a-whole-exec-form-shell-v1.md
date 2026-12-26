---
catchup: skip
design: skip
ledger: deferred/202612251821-deferred.json
ledger_key: ae068ef3a0f7
source_prd: 00016-add-audit-references-skill-v1.md
severity: high
---

# Triage: The rework lets a whole exec-form shell command become a pointer target. With...

## Problem

Deferred finding with no PRD owner when this stub was minted: batch `202612251821`, ledger `deferred/202612251821-deferred.json`, type `cap-overflow`, cycle `2`, consensus `2/3`, op_id `ce1b9019aa0c-dd0`, raised against `00016-add-audit-references-skill-v1.md`.

Issue: The rework lets a whole exec-form shell command become a pointer target. With `command: "bash"` and `args: ["-c", "/opt/a.sh --password=EXAMPLEVALUE ; /opt/b.sh"]`, the report title prints the full string, inline values included (probed). This breaks the rule that `Pointer.target` never holds a raw command. It follows the letter of amendment rule 2, so narrow that rule: keep the whole element only when it has no shell syntax and no ` -` option, else use `_script_parts(word)`, and add a `-c` test.

## Solution

Attended triage. A human promotes this finding into a backlog PRD through normal PRD authoring and review, or closes it. Autopilot never drains `docs/dev/project-management/prds/hold/`, and this stub is never auto-promoted.

## Requirements

### Must have
- A triage decision for ledger key `ae068ef3a0f7`: a backlog PRD, or closed.

### Nice to have
- None until triage.

## Implementation

### Module: triage
- **Location**: `docs/dev/project-management/prds/hold/`
- **Responsibility**: hold ledger key `ae068ef3a0f7` from `00016-add-audit-references-skill-v1.md` until a human triages it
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
