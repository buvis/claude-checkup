---
design: skip
eligibility: test -f docs/dev/project-management/prds/done/00023-fix-python-39-crash-and-false-mcp-disconnects-v1.md
---

# Add audit-spend Skill

> Source: 2026-07-14 cost triage in ~/.claude (report:
> `~/.claude/docs/dev/project-management/audit-results/2026-07-14-cost-speed-quality-triage.md`).
> Target repo: **claude-checkup** plugin.

## Overview

### Problem Statement

Nothing measures where tokens actually go. The 2026-07-14 triage had to be
hand-rolled (result: 78% of weighted spend was cache read/write, boot prefix
median 57.4K tokens, Opus on 62% of turns, one session holding ~7% of a
fortnight) after weeks of unexplained usage-limit throttling. audit-context
estimates static component sizes; no tool reports measured flow from
transcripts, so prefix creep and model-mix drift surface only when limits
start biting.

### Target Users

The maintainer running periodic health checks; the tiering program
(~/.claude PRDs 00075-00079; link-ok: home-repo PRD numbers) which needs
model-mix evidence.

### Success Metrics

- One command yields: token totals by class, weighted cost shares, first-turn
  context median/p90, model mix by turns, top sessions, per-project rollup.
- Thresholds produce findings in the shared schema; a clean setup reports 0.
- Runs over 14 days of transcripts in under 60 seconds.

## Functional Decomposition

### Capability: Transcript flow mining

#### Feature: audit_spend.py
- **Description**: walk `~/.claude/projects/*/*.jsonl` (recursive, window `--days`, default 14) and aggregate usage.
- **Inputs**: transcript JSONL (assistant `message.usage` fields; the transcript's isSidechain flag; `message.model`).
- **Outputs**: JSON `{audit, scanned, findings, summary, metrics}` where `metrics` carries: totals per token class, weighted shares (relative weights in one documented constant: input 15 / output 75 / cache-read 1.5 / cache-write 18.75 - Opus-relative, shares not dollars), first-turn context median/p90, model mix by turn count, sidechain share, top-5 sessions by weighted cost, per-project rollup.
- **Behavior**: skip unparseable lines (fail-loud counter in `scanned`, per repo 00003 contract). Canary premise, enforced in code: the scan must find the currently running session's project; zero projects scanned is an error exit, not an empty report.

### Capability: Findings and report

#### Feature: Threshold findings
- **Description**: convert metrics to findings in the shared schema (`reference/conventions.md`).
- **Inputs**: metrics block; thresholds as named constants.
- **Outputs**: MEDIUM "boot prefix median <n> exceeds budget 50000"; LOW "single session holds <p>% (>5%) of window spend"; LOW "top-tier models carry <p>% (>60%) of turns - tiering gap".
- **Behavior**: `fix` fields name the lever (prefix diet, session hand-off, tier routing), not a command; nothing here is destructive so no consent path.

#### Feature: Markdown report artifact
- **Description**: besides stdout JSON, write a dated report.
- **Inputs**: metrics + findings.
- **Outputs**: `docs/dev/project-management/audit-results/audit-spend-<YYYY-MM-DD>.md` under the working directory, like the orchestrator report (link-ok: written at run time).
- **Behavior**: overwrite same-day file (idempotent reruns); create the directory when it is missing.

## Structural Decomposition

### Repository Structure

```
skills/audit-spend/
├── SKILL.md                     # Maps to: Findings and report (present + offer)
└── scripts/
    ├── audit_spend.py           # Maps to: Transcript flow mining, Threshold findings
    └── test_audit_spend.py      # Maps to: tests (fixture transcripts)
skills/audit-claude-config/SKILL.md  # registry line for audit-spend (wired as audit-filesystem is)
README.md                        # skill table row, audit count, python3 helper list
CHANGELOG.md                     # feat entry (same commit as the feature)
```

### Module: audit-spend script
- **Maps to capability**: Transcript flow mining, Findings and report
- **Responsibility**: deterministic mining and thresholds; stdlib-only.
- **Exports**: CLI (`--days`, `--budget-prefix`, `--json-only`), shared-schema findings.
- New symbols: `metrics`

### Module: audit-spend skill prose
- **Maps to capability**: Findings and report
- **Responsibility**: run script, present findings grouped by severity, end with summary counts (mirror audit-filesystem's SKILL.md shape).
- **Exports**: SKILL.md with trigger-led description <= 250 chars.

## Dependency Graph

### Foundation Layer (Phase 0)
No dependencies - built first.

- **audit-spend script**: mining + thresholds + tests.

### Core Layer (Phase 1)
- **audit-spend skill prose**: Depends on [audit-spend script].

### Integration Layer (Phase 2)
- **plugin wiring + changelog**: Depends on [both]. Checked 2026-12-25: skills auto-register from `skills/` (`.claude-plugin/plugin.json` lists none), so wiring is the orchestrator registry line in `skills/audit-claude-config/SKILL.md` plus the `README.md` rows, as for audit-filesystem.

## Implementation Phases

### Phase 0: Foundation
**Goal**: Deterministic mining proven on fixtures.

**Tasks**:
- [ ] Implement audit_spend.py + test_audit_spend.py (no deps) - Acceptance: fixtures cover usage aggregation, sidechain split, first-turn median, model mix, each threshold firing and staying quiet, malformed-line tolerance with fail-loud counts, the zero-projects error exit, the dated report written to the "Markdown report artifact" path under a tmp working directory, and a fixture test that asserts the scan completes in under 60 seconds.

**Exit Criteria**: pytest for `test_audit_spend.py` green.

### Phase 1: Core
**Goal**: Skill wraps the script per plugin conventions.

**Tasks**:
- [ ] Write SKILL.md (run/present/summarize steps, conventions.md reference) (depends on: Phase 0) - Acceptance: create-skill validator passes; description trigger-led and <= 250 chars.

**Exit Criteria**: skill invocable; findings render grouped.

### Phase 2: Integration
**Goal**: Registered, changelogged, shippable.

**Tasks**:
- [ ] Wire as audit-filesystem is wired: add the registry line to `skills/audit-claude-config/SKILL.md`, and the skill table row, the audit count and the `python3` helper list entry to `README.md`; add CHANGELOG `### Added` entry in the same commit (depends on: Phase 1) - Acceptance: `rg -n "audit-spend" skills/audit-claude-config/SKILL.md README.md` prints a line from each file; repo test suite green; CHANGELOG staged with the feature commit.

**Exit Criteria**: full suite green; entry present under [Unreleased].

## Test Strategy

### Critical Scenarios
- **Happy path**: fixture with known usage numbers → exact expected totals, shares, medians.
- **Edge case**: session with only sidechain turns → counted in sidechain split, never in first-turn stats.
- **Error case**: transcripts dir empty → non-zero exit with a clear message (never a silent empty report).

## Risks

- **Transcript schema drift**: pin parsed fields in one place; the canary premise turns drift into a loud failure (00009's lesson applied in advance).
- **Weighted shares mistaken for dollars**: label as relative shares everywhere; weights constant documents the assumption.
