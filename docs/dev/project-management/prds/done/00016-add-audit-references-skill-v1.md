---
eligibility: test -f docs/dev/project-management/prds/done/00023-fix-python-39-crash-and-false-mcp-disconnects-v1.md
---

# Add an audit-references skill (config surface) to claude-checkup

> Closed 2026-12-27: the code is on master, and PRD 00031 closed the open review findings.

> Source: 2026-07-14 setup-review walkthrough in the buvis home repo (finding 12,
> from S5). Sibling PRDs: 00014 (native-parity), 00015 (tombstones), 00017
> (fix-findings).
>
> **Scope boundary (do not collide with home PRD 00081):** home
> `~/.claude/docs/dev/project-management/prds/done/00081-prevent-reference-rot-v1.md` (done) owns the `dev/local` + project-memory citation
> surface and wires into purge-devlocal and review-prd-backlog. THIS skill owns
> the **Claude config surface only**: settings.json, hooks, permissions, plugin
> and skill wiring. The two must not overlap; this PRD's checks explicitly
> exclude dev/local and memory (00081's turf) and say so in the report header.

## Overview

### Problem Statement

Config pointers go stale silently and no audit follows them. The 2026-07-14
review found a `mcp__serena__.*` hook matcher for an unconfigured server, a
`context-mode-cache-heal.mjs` SessionStart hook for an uninstalled plugin,
permission `Skill(superpowers:*)` and `Skill(agent-introspection-debugging)`
entries for skills that no longer exist, and - created by a fix mid-session -
23 skill-doc references to just-deleted hooks. Each dangling pointer is a latent
failure (a hook command pointing at a missing script, a matcher that never
matches) that surfaces only when something breaks.

### Target Users

Operators whose config accretes hooks, permissions, and plugin wiring over time.

### Success Metrics

- One command reports every dangling config pointer: a settings hook `command`
  whose script file is missing; a hook matcher naming an MCP namespace with no
  configured server; a permission `Skill(...)`/plugin entry not in the installed
  set; a skill `## Dependencies` path that does not resolve.
- On the 2026-07-14 pre-cleanup state it would have flagged the serena matcher,
  the context-mode heal hook, and the two dead Skill() permissions; on
  post-cleanup state it is green.
- Explicitly OUT of scope (reported as "see home PRD 00081"): dev/local
  citations, project-memory `file:line` claims.
- Read-only: reports, never edits (fix-findings, 00017).

## Functional Decomposition

### Capability: Pointer extraction

#### Feature: Enumerate config pointers
- **Description**: collect every resolvable pointer from the config surface.
- **Inputs**: settings.json (hook `command` strings, hook matchers, permission
  allow/deny entries, enabledPlugins), installed_plugins.json, the live MCP
  server list, `skills/*/SKILL.md` `## Dependencies` sections.
- **Outputs**: a typed pointer list (kind, source location, target).
- **Behavior**: parsing tolerates absent optional blocks; a source it cannot
  parse is reported, never dropped.

### Capability: Resolution check

#### Feature: Resolve each pointer
- **Description**: test whether each pointer's target exists.
- **Inputs**: the pointer list; filesystem; installed plugin/skill sets; MCP
  namespace list.
- **Outputs**: dangling-pointer findings with source `file:line` and target.
- **Behavior**: MCP-namespace resolution uses the live configured servers (not
  a hardcoded list); a plugin-provided skill counts as installed.

### Capability: Reporting

#### Feature: Dangling-pointer report
- **Description**: render findings grouped by kind.
- **Inputs**: findings.
- **Outputs**: checkup-format report; header states the dev/local + memory
  exclusion and points at home 00081; ends with the how-to-proceed block.
- **Behavior**: zero danglers renders green.

## Structural Decomposition

### Repository Structure

```
skills/audit-references/
├── SKILL.md                    # Maps to: all features
├── scripts/references.py       # Maps to: extraction + resolution + report
└── scripts/test_references.py  # Maps to: tests
skills/audit-config/SKILL.md    # Changed: cross-link (audit-config already reads settings)
```

### Module: references skill
- **Maps to capability**: Pointer extraction, Resolution check, Reporting
- **Responsibility**: enumerate config pointers, resolve, report danglers
- **Exports**: `references.py` CLI; validator-green SKILL.md

## Dependency Graph

### Foundation Layer (Phase 0)
No dependencies - built first.

- **extraction + resolution**: pure reads of config, filesystem, installed sets

### Core Layer (Phase 1)
- **report + audit-config cross-link**: Depends on [extraction + resolution]

### Integration Layer (Phase 2)
- none (heading retained per template)

## Implementation Phases

### Phase 0: Foundation
**Goal**: Correct pointer extraction and resolution.

**Tasks**:
- [ ] `references.py` extraction + resolution + tests (no deps) - Acceptance:
  unit tests cover a missing hook script, a matcher for an absent MCP server, a
  `Skill()` permission not installed, a broken skill dependency path, and a
  clean control; the dev/local/memory exclusion is asserted (those pointers are
  not enumerated).

**Exit Criteria**: detection green with fixtures.

### Phase 1: Core
**Goal**: Usable report.

**Tasks**:
- [ ] Report + how-to-proceed + scope-boundary header; validator-green SKILL.md;
  cross-link from audit-config (depends on: Phase 0) - Acceptance: create-skill
  validator green; description <=250 chars; report header names home PRD 00081
  as the dev/local/memory owner.

**Exit Criteria**: Success Metrics all verifiably true.

### Phase 2: Integration
**Goal**: none - retained for template parity.

**Tasks**:
No tasks.

**Exit Criteria**: n/a.

## Test Strategy

### Critical Scenarios
- **Happy path**: settings with a hook pointing at a missing script → Expected:
  one dangling-pointer finding at the right `file:line`.
- **Edge case**: a matcher for a server configured via a plugin (not
  .claude.json) → Expected: resolves as present, no false dangling.
- **Error case**: installed_plugins.json unreadable → Expected: plugin-pointer
  checks report "could not verify" rather than flagging everything dangling.

## Risks

- **Scope creep into 00081's surface**: the exclusion is asserted by a test, not
  just documented; dev/local and memory pointers are never enumerated here.
- **False danglers from unusual-but-valid wiring** (plugin-provided skills, env
  interpolation in hook commands): resolution treats unverifiable targets as
  "could not verify", never as confirmed dangling.
