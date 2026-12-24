---
catchup: skip
design: skip
ledger: deferred/202612241520-deferred.json
ledger_key: 118b81afbc23
source_prd: 00008-test-and-slim-validate-skill-v1.md
severity: high
---

# Triage: A top-level line that is not `key:` form returns too-complex instead of the s...

## Problem

Deferred finding with no PRD owner when this stub was minted: batch `202612241520`, ledger `deferred/202612241520-deferred.json`, type `cap-overflow`, cycle `2`, consensus `1/3`, op_id `48fdf3433e2b-dd2`, raised against `00008-test-and-slim-validate-skill-v1.md`.

Issue: A top-level line that is not `key:` form returns too-complex instead of the specified `None`. Frontmatter `name:x` parses as a plain string in YAML, so it is not a mapping, yet it now warns and exits 0 instead of "Frontmatter must be a YAML dictionary" with exit 1. The tests pin this behaviour (lib/tests/test_frontmatter.py:456)

## Solution

Attended triage. A human promotes this finding into a backlog PRD through normal PRD authoring and review, or closes it. Autopilot never drains `docs/dev/project-management/prds/hold/`, and this stub is never auto-promoted.

## Requirements

### Must have
- A triage decision for ledger key `118b81afbc23`: a backlog PRD, or closed.

### Nice to have
- None until triage.

## Implementation

### Module: triage
- **Location**: `docs/dev/project-management/prds/hold/`
- **Responsibility**: hold ledger key `118b81afbc23` from `00008-test-and-slim-validate-skill-v1.md` until a human triages it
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
