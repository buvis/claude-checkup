---
catchup: skip
design: skip
ledger: deferred/202612241520-deferred.json
ledger_key: edb3f8c80f48
source_prd: 00008-test-and-slim-validate-skill-v1.md
severity: high
---

# Triage: One unreadable construct discards every frontmatter field. Name, description,...

## Problem

Deferred finding with no PRD owner when this stub was minted: batch `202612241520`, ledger `deferred/202612241520-deferred.json`, type `cap-overflow`, cycle `2`, consensus `1/3`, op_id `48fdf3433e2b-dd0`, raised against `00008-test-and-slim-validate-skill-v1.md`.

Issue: One unreadable construct discards every frontmatter field. Name, description, typed-field and ALLOWED_FIELDS checks are all skipped, the warning names no key, and the CLI exits 0. Reproduced on valid YAML with `context: thread` plus `colour: red`, plus nested `metadata:` containing `the users' guide` or `5" disk`: result is only `<whole block>`, no errors. An odd apostrophe in a nested `hooks:` command does the same. The spec requires listing only the affected key and still checking the rest

## Solution

Attended triage. A human promotes this finding into a backlog PRD through normal PRD authoring and review, or closes it. Autopilot never drains `docs/dev/project-management/prds/hold/`, and this stub is never auto-promoted.

## Requirements

### Must have
- A triage decision for ledger key `edb3f8c80f48`: a backlog PRD, or closed.

### Nice to have
- None until triage.

## Implementation

### Module: triage
- **Location**: `docs/dev/project-management/prds/hold/`
- **Responsibility**: hold ledger key `edb3f8c80f48` from `00008-test-and-slim-validate-skill-v1.md` until a human triages it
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
