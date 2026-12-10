---
design: skip
---

# Add audit-prefix Skill (Boot-Context Budget)

> Source: 2026-07-14 cost triage - boot prefix measured at median 57.4K
> tokens, re-read every turn; a diet PRD (~/.claude 00072) targets <=49K but
> nothing guards against regrowth.
> Target repo: **claude-checkup** plugin.

## Overview

### Problem Statement

The always-loaded boot context (system prompt, rules, skill catalog, plugin
injections, memory index) is re-read on every API turn, so its size is a
per-turn tax on every session. It grew to 57.4K tokens unnoticed. After the
diet lands there is no regression guard: the next plugin or rules file that
quietly adds 8K per session will not be seen until the next hand-rolled
triage. Bundle-size discipline exists for web apps; the agent needs the same.

### Target Users

The maintainer; any plugin-install or rules-edit session that wants a quick
"what did that cost per turn" answer.

### Success Metrics

- One command measures the current boot prefix in tokens, compares against a
  stored budget and the previous measurement, and appends to a history file.
- Exceeding budget yields MEDIUM; >10% creep since last run yields LOW.
- Attribution columns (rules bytes, memory index bytes, skill count, enabled
  plugin count) let the maintainer see what moved without deep-diving.

## Functional Decomposition

### Capability: Measured probe

#### Feature: Boot-prefix measurement
- **Description**: measure the first-turn context of a fresh session.
- **Inputs**: default mode runs `claude -p "reply ok"` (subprocess, cwd = target project, default `~/.claude`); `--skip-probe` mode instead parses the newest existing session of that project (cheaper, less controlled - flagged in output).
- **Outputs**: tokens = first assistant message's `input_tokens + cache_read_input_tokens + cache_creation_input_tokens` from the project's newest transcript.
- **Behavior**: probe failure (non-zero exit, no fresh transcript within 120s, unparseable usage) is loud: message on stderr, exit 1, no history row, no findings JSON - never a silent zero. The probe consumes one small API call; the report states it.

### Capability: Budget and history

#### Feature: prefix-history ledger
- **Description**: append-only history with budget comparison.
- **Inputs**: measured tokens; `--budget` (default 50000); history file `--history PATH`, default `~/.local/state/claude-checkup/prefix-history.jsonl` (the repo has no per-machine state convention, so this PRD sets one: machine data lives under `~/.local/state/claude-checkup/`).
- **Outputs**: appended row `{ts, project, tokens, budget, mode}`; findings: tokens > budget → MEDIUM "boot prefix <n> exceeds budget <b>"; tokens > previous * 1.10 → LOW "prefix creep +<p>% since <date>".
- **Behavior**: first run (no history) records baseline and reports INFO only; history is data, lives outside the plugin; the script creates the directory when it is missing.

### Capability: Attribution context

#### Feature: Component columns
- **Description**: best-effort attribution alongside the measurement.
- **Inputs**: `~/.claude` tree: byte sizes of CLAUDE.md/AGENTS.md + rules/*.md and the project memory MEMORY.md; counts of `skills/*/` dirs and enabledPlugins=true in settings.json.
- **Outputs**: columns in the report next to current and previous measurement.
- **Behavior**: explicitly labeled estimates (bytes, not tokens); audit-context remains the deep estimator - this feature only answers "what moved since last time".

## Structural Decomposition

### Repository Structure

```
skills/audit-prefix/
├── SKILL.md                      # Maps to: present + budget verdict
└── scripts/
    ├── audit_prefix.py           # Maps to: all three capabilities
    └── test_audit_prefix.py      # Maps to: tests (probe mocked, fixtures)
CHANGELOG.md                      # feat entry (same commit)
```

### Module: audit-prefix script
- **Maps to capability**: Measured probe, Budget and history, Attribution context
- **Responsibility**: probe orchestration, transcript parse, history append, thresholds; stdlib-only; probe subprocess isolated behind one function for test mocking.
- **Exports**: CLI (`--budget`, `--skip-probe`, `--project`, `--history`, `--json-only`).

### Module: audit-prefix skill prose
- **Maps to capability**: Budget and history
- **Responsibility**: run, present verdict + columns, note the one-API-call cost.
- **Exports**: SKILL.md, trigger-led description <= 250 chars.

## Dependency Graph

### Foundation Layer (Phase 0)
No dependencies - built first.

- **audit-prefix script**: parse + history + thresholds with a mocked probe.

### Core Layer (Phase 1)
- **live probe path**: Depends on [script core] - subprocess wiring + timeout.

### Integration Layer (Phase 2)
- **skill prose + wiring + changelog**: Depends on [both]; registration premise as in 00011.

## Implementation Phases

### Phase 0: Foundation
**Goal**: Everything but the live probe proven on fixtures.

**Tasks**:
- [ ] Implement audit_prefix.py with a mockable probe + test_audit_prefix.py (no deps) - Acceptance: fixtures cover transcript parse, baseline-run INFO, budget-exceeded MEDIUM, creep LOW, probe-failure path (stderr message, exit 1, no history row, no findings JSON), history append shape.

**Exit Criteria**: pytest green with probe mocked.

### Phase 1: Core
**Goal**: Live probe works headlessly.

**Tasks**:
- [ ] Wire the real `claude -p` probe with a 120s timeout and newest-transcript resolution (depends on: Phase 0) - Acceptance: a test with the subprocess mocked asserts the command line, the cwd and the 120s timeout. The live run is a hand-off step for the user after this PRD completes, not a task.

**Exit Criteria**: the mocked-subprocess test passes.

### Phase 2: Integration
**Goal**: Skill shipped and changelogged.

**Tasks**:
- [ ] SKILL.md + registration premise + CHANGELOG `### Added` in the same commit (depends on: Phase 1) - Acceptance: create-skill validator passes; repo suite green; entry present.

**Exit Criteria**: full suite green.

## Test Strategy

### Critical Scenarios
- **Happy path**: mocked probe returns fixture transcript → correct tokens, history row, no findings under budget.
- **Edge case**: previous row 40K, measured 46K, budget 50K → creep LOW fires, budget MEDIUM does not.
- **Error case**: probe times out → message on stderr, exit 1, no history row, no findings JSON.

## Risks

- **Probe measures the probe's own project context**: cwd pinned to the target project and the parsed transcript verified to belong to it (path-encoded project dir match) - wrong-project parse is the failure the 120s/newest checks guard.
- **Budget staleness after intentional growth**: the fix text tells the maintainer how to raise the budget deliberately (`--budget` + history note), so the guard never becomes a nag to ignore.
