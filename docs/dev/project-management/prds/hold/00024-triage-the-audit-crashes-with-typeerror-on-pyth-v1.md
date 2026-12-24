---
catchup: skip
design: skip
ledger: deferred/202612241520-deferred.json
ledger_key: 2579462b44c3
source_prd: 00005-audit-mcp-servers-where-they-live-v1.md
severity: critical
---

# Triage: The audit crashes with `TypeError` on Python 3.9, because `Optional[str]` in...

## Problem

Deferred finding with no PRD owner when this stub was minted: batch `202612241520`, ledger `deferred/202612241520-deferred.json`, type `cap-overflow`, cycle `2`, consensus `2/3`, op_id `9aec9b268740-dd0`, raised against `00005-audit-mcp-servers-where-they-live-v1.md`.

Issue: The audit crashes with `TypeError` on Python 3.9, because `Optional[str]` in PEP 604 form, `Optional[list]` in PEP 604 form and `Optional[dict]` in PEP 604 form are evaluated at runtime inside `isinstance`. Reproduced with macOS `/usr/bin/python3` (3.9.6): exit 1 with one plugin install record, and with one ordinary MCP server. Anyone who installed this plugin has an install record, and README.md:72 asks only for `python3`. It passes on the default newer `python3`, so the green suite does not catch it

## Solution

Attended triage. A human promotes this finding into a backlog PRD through normal PRD authoring and review, or closes it. Autopilot never drains `docs/dev/project-management/prds/hold/`, and this stub is never auto-promoted.

## Requirements

### Must have
- A triage decision for ledger key `2579462b44c3`: a backlog PRD, or closed.

### Nice to have
- None until triage.

## Implementation

### Module: triage
- **Location**: `docs/dev/project-management/prds/hold/`
- **Responsibility**: hold ledger key `2579462b44c3` from `00005-audit-mcp-servers-where-they-live-v1.md` until a human triages it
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
