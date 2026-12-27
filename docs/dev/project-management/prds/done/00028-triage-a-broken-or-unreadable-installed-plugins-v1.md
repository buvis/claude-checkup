---
catchup: skip
design: skip
ledger: deferred/202612251821-deferred.json
ledger_key: 01315257fee7
source_prd: 00003-make-audits-fail-loud-on-unreadable-inputs-v1.md
severity: high
---

# Triage: A broken or unreadable installed_plugins.json makes every plugin skill, agent...

> Closed 2026-12-27 (attended triage, no PRD): the approved design of PRD 00003 keeps the plugin manifest reader outside its five sites, the config audit already reports a broken `installed_plugins.json` as HIGH, and no such file state was seen in a config. Open it again with a new PRD if the context audit understates a real config.

## Problem

Deferred finding with no PRD owner when this stub was minted: batch `202612251821`, ledger `deferred/202612251821-deferred.json`, type `deferral`, cycle `1`, raised against `00003-make-audits-fail-loud-on-unreadable-inputs-v1.md`.

Issue: A broken or unreadable installed_plugins.json makes every plugin skill, agent and command vanish from the context audit with an empty `skipped`, so the totals are understated and the report looks complete. `read_installed_plugins` returns an empty dict and its docstring says "the caller reports that" (lib/plugins.py:38), but this caller does not. `load_skill_inventory` in audit-sessions (skills/audit-sessions/scripts/parser.py:320) drops all plugin skills in the same way

## Solution

Attended triage. A human promotes this finding into a backlog PRD through normal PRD authoring and review, or closes it. Autopilot never drains `docs/dev/project-management/prds/hold/`, and this stub is never auto-promoted.

## Requirements

### Must have
- A triage decision for ledger key `01315257fee7`: a backlog PRD, or closed.

### Nice to have
- None until triage.

## Implementation

### Module: triage
- **Location**: `docs/dev/project-management/prds/hold/`
- **Responsibility**: hold ledger key `01315257fee7` from `00003-make-audits-fail-loud-on-unreadable-inputs-v1.md` until a human triages it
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
