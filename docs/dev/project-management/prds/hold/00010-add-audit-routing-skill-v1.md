# Add audit-routing Skill

> Source: `~/.claude/dev/local/discovery/00064-deepen-model-escalation.md`
> (requirement 5; Q2, Q3; absorbs the home repo's backlog PRD 00059
> audit-qwen, now in its hold/ as a merge-absorbed original). PRD D of the
> escalation initiative; the initiative's other PRDs live in the home repo
> (00065-00070). This PRD is placed in claude-checkup because the skill,
> its store, and its orchestrator wiring all live here (a PRD must not span
> repos).
>
> **Downstream dependency, recorded 2026-08-18:** `~/.claude` PRD
> `00113-tune-routing-from-outcomes-v1.md` is **blocked on this PRD** and sits in that repo's
> `hold/` because of it. It was parked twice for what looked like data starvation; the actual
> blocker is that the `audit-routing` capability this PRD adds does not exist, so there is
> nothing to tune thresholds from. `~/.claude`'s drain cannot reach this file, so 00113 stays
> parked until this ships. Whoever drains claude-checkup should know that this one PRD unblocks
> work in another repo.

## Overview

### Problem Statement

The home repo's routing initiative (sonnet-first builds, cheaper task
defaults, in-loop escalation) changes where money goes, and its safety story
is "monitor + manual revert". But nothing measures the things that decide a
revert: cost per completed PRD, review cycles, stall rate, per-rung
escalation success. qwen telemetry is still write-only (00059's gap: fences
and Quinn's weight can never move on evidence). Worse, the raw inputs
evaporate: `dev/local/autopilot/` is GC'd at 14 days, so any analysis that
re-reads batch artifacts loses history and the pre-change baseline silently
disappears. The user runs checkup regularly; the checkup plugin is where this
measurement belongs, with a durable store that outlives the GC.

### Target Users

The solo operator running `/audit-claude-config` style checkups and deciding
whether the routing initiative keeps its savings or gets its kill-switches
pulled; the home repo's tuning PRD (00070), which consumes this store.

### Success Metrics

- One checkup run reports, across all registered repos: median cost_usd per
  completed PRD vs the frozen baseline, review-cycles/PRD, stall rate,
  per-rung escalation success, and cheap-share (haiku+qwen, including qwen
  utilization and exclusion-reason histogram).
- The durable store outlives the 14-day GC: metrics and per-PRD outcomes are
  accumulated on every run; re-runs never double-count.
- The pre-change baseline (median cost_usd/PRD over PRDs completed before
  home PRD 00065 landed) is frozen on the first run and never recomputed.
- Every number comes from a deterministic Python parse; the model only
  narrates (no LLM-derived figures).
- Data starvation yields HOLD-style honesty (counts needed, stated plainly),
  never invented rates.

## Functional Decomposition

### Capability: Telemetry sweep

Find and parse every routing telemetry artifact across repos (widens 00059's
sweep from qwen-only to all routing).

#### Feature: Repo and artifact discovery

- **Description**: Enumerate repos and collect their telemetry files.
- **Inputs**: `gita ls` output (the registered-repo set) plus `~/.claude`;
  each repo's `dev/local/` (resolve symlinks).
- **Outputs**: Per repo: `dev/local/autopilot/loop-metrics.jsonl`, batch
  reports (`dev/local/autopilot/reports/*-report.md`), archived state
  snapshots, live `state.json` when present, review files
  (`dev/local/reviews/*-review-*.md`).
- **Behavior**: Missing dirs or repos without artifacts become a per-repo
  "no data" row; unreadable files land under an UNPARSED heading, never
  dropped without trace.

#### Feature: Deterministic parser

- **Description**: Extract counts from the artifact kinds.
- **Inputs**: The discovered files.
- **Outputs**: Per session (loop-metrics line): cost_usd, tokens_out, model,
  phase_launched, signal, and prd when the field exists (home PRD 00067 adds
  it; older lines lack it). Per state snapshot: `tasks[].attempts[]` chains
  including the 00065 attribution fields (escalation_reason, escalated_from,
  diagnosis, repair_used, breaker_skipped) when present, plus stall_reason,
  replan_count, review_cycles, fable_request status. Per batch report:
  implementor mix, breaker line. Per review file: reviewers frontmatter,
  advisory vs consolidated rows (Quinn precision inputs, from 00059).
- **Behavior**: stdlib-only Python; regexes pinned to the formats defined in
  `run-autopilot/references/batch-report-format.md`,
  `run-autopilot/references/state-schema.md`, and
  `review-work-completion/references/output-formats.md` in the home repo.
  Premise: re-read those references at implementation time and pin to the
  text as it exists then; per-file parse status makes drift show up as
  UNPARSED, not silent zeros. Absent 00065/00067 fields render as legacy
  share, reported explicitly.

### Capability: Durable store and baseline

Outlive the GC; freeze the before-picture (M5).

#### Feature: Accumulating store

- **Description**: Persist parsed outcomes under the plugin's own data home.
- **Inputs**: Parser output per run.
- **Outputs**: An append-with-dedup store (JSONL or the repo's established
  storage convention; located at implementation time, created if none
  exists) keyed so re-runs upsert instead of double-count (session key:
  repo + metrics line identity; PRD key: repo + prd id). A schema doc next
  to the store - the contract home PRD 00070's tuner premise-checks.
- **Behavior**: Every run sweeps, parses, and merges before reporting; GC'd
  source files are fine once their rows are stored.

#### Feature: Baseline freeze

- **Description**: The pre-change median is captured once.
- **Inputs**: The store's per-PRD cost data; the home repo's
  `dev/local/prds/done/` listing (is 00065 done yet, and since when).
- **Outputs**: A frozen baseline record (median cost_usd/PRD, sample count,
  freeze date, coverage caveat) stored beside the store schema.
- **Behavior**: Frozen on first run and never recomputed. If 00065 is not
  yet done at first run, all observed completed PRDs are baseline. If some
  pre-00065 metrics were already GC'd unseen, freeze over what exists and
  stamp the caveat loudly (fail loud, not wide). Later runs compare against
  the frozen record only.

### Capability: Routing report card

Rates, trends, and the absorbed qwen card (M5 + 00059).

#### Feature: Routing rates

- **Description**: The initiative's watch numbers.
- **Inputs**: The store.
- **Outputs**: Median cost_usd/PRD vs baseline (target −40%, judged softly
  per Q3), review-cycles/PRD, stall rate, per-rung escalation success
  (entered-rung → gate-pass, from attribution fields), cheap-share of
  completed tasks, mis-diagnosis visibility (diagnosis outcomes vs later
  escalations).
- **Behavior**: Aggregate plus per-repo and per-batch; legacy rows (missing
  fields) counted and shown as legacy, excluded from rung-specific rates.

#### Feature: qwen report card

- **Description**: 00059's card, absorbed as a subsection.
- **Inputs**: The store's qwen rows.
- **Outputs**: qwen dispatch rate, preflight outcome histogram, gate pass
  rate, Quinn concurrence precision, exclusion-reason histogram (including
  memory_pressure once home PRD 00066 lands), breaker trips; a
  WIDEN/NARROW/HOLD verdict with 00059's exact thresholds (HOLD under 10
  attempts; WIDEN at ≥0.8 over ≥10 with fence candidates ranked by exclusion
  histogram; NARROW below 0.5 over ≥6 pointing at the engine question;
  Quinn precision reported, never auto-acted on).
- **Behavior**: Deterministic; verdict thresholds stated in the output.

#### Feature: Checkup orchestrator wiring

- **Description**: The skill runs as part of the regular global checkup.
- **Inputs**: The plugin's global orchestrator (locate its registration
  mechanism at implementation time) and skill conventions.
- **Outputs**: `skills/audit-routing/SKILL.md` (triggers: "audit routing",
  "routing report", "cost per prd", "qwen report card"), registered in the
  orchestrator; report artifact written per the repo's audit-results
  convention.
- **Behavior**: The model runs the script and shows its numbers verbatim;
  prose interpretation stays clearly separated from computed sections.
  Whether the skill also pushes an ntfy alert on regression or stays
  pull-only is settled in design - open question below.

## Structural Decomposition

### Repository Structure

```
claude-checkup/
├── skills/audit-routing/
│   ├── SKILL.md                   # Maps to: orchestrator wiring
│   └── scripts/
│       ├── audit_routing.py       # Maps to: sweep + store + report card
│       ├── test_audit_routing.py  # Maps to: parser/store/rate tests
│       └── fixtures/              # Synthetic metrics/state/report/review samples
├── <plugin data home>/routing/    # Maps to: durable store + baseline + schema doc
│                                  # (exact path per repo convention, located at
│                                  # implementation time)
└── <orchestrator registration>    # Maps to: orchestrator wiring (existing file)
```

### Module: audit_routing script

- **Maps to capability**: Telemetry sweep, Durable store and baseline,
  Routing report card
- **Responsibility**: Discover, parse deterministically, merge into the
  store, freeze/compare the baseline, print the report card.
- **Exports**: `audit_routing.py` CLI (`--output FILE` optional; `--repo
  PATH` repeatable to override discovery; `--store PATH` override for
  tests).

### Module: durable store

- **Maps to capability**: Durable store and baseline
- **Responsibility**: Upsert-keyed persistence + frozen baseline record +
  schema doc (the 00070 contract).
- **Exports**: store files + `STORE-SCHEMA.md`.

### Module: audit-routing skill

- **Maps to capability**: Routing report card
- **Responsibility**: Trigger routing, narration rules, orchestrator
  registration.
- **Exports**: SKILL.md.

## Dependency Graph

### Foundation Layer (Phase 0)

No dependencies - built first.

- **audit_routing script (discovery + parser + fixtures)**: everything else
  consumes its rows.

### Core Layer (Phase 1)

- **durable store**: Depends on [parser] (rows to persist).
- **report card rates**: Depends on [durable store].

### Integration Layer (Phase 2)

- **audit-routing skill + orchestrator wiring**: Depends on [report card
  rates].

## Implementation Phases

### Phase 0: Foundation

**Goal**: Artifacts parse deterministically with visible failure modes.

**Tasks**:

- [ ] Re-read the home repo's format references (batch-report-format.md,
  state-schema.md, output-formats.md), pin parse regexes, and build
  synthetic fixtures (no deps) - Premise: formats are read as they exist at
  implementation time (the 00065-00067 fields may or may not have landed;
  fixtures cover both). Acceptance: fixtures include legacy artifacts
  without the new fields, current-format artifacts with them, and one
  malformed file; the premise re-read is recorded.
- [ ] Implement discovery + parser with per-file parse status (no deps) -
  Acceptance: tests prove correct counts on fixtures, legacy rows flagged
  legacy, malformed file → UNPARSED, missing dirs → "no data" row, no crash.

**Exit Criteria**: Parser tests green on all fixtures.

### Phase 1: Core

**Goal**: Rows persist, the baseline freezes, rates compute.

**Tasks**:

- [ ] Implement the durable store with upsert keys and the schema doc
  (depends on: Phase 0) - Premise: follow the repo's storage/lib conventions
  as they exist at implementation time (backlog PRDs 00006/00007 may have
  landed). Acceptance: tests prove a re-run over the same artifacts changes
  nothing (no double-count) and new artifacts append; STORE-SCHEMA.md
  matches the written rows.
- [ ] Implement baseline freeze + comparison (depends on: durable store) -
  Acceptance: tests cover first-run freeze (with and without 00065 done),
  never-recompute on later runs, and the GC'd-history caveat stamping.
- [ ] Implement routing rates + the absorbed qwen card (depends on: durable
  store) - Acceptance: tests cover median-vs-baseline, per-rung success from
  attribution fixtures, legacy-share reporting, and 00059's exact verdict
  thresholds (HOLD/WIDEN/NARROW cases).

**Exit Criteria**: Store, baseline, and rate tests green.

### Phase 2: Integration

**Goal**: Part of the regular checkup, usable as one command.

**Tasks**:

- [ ] Write SKILL.md, register in the global orchestrator, and run live once
  (depends on: Phase 1) - Premise: locate the orchestrator's registration
  mechanism as it exists; follow the audit-* skill conventions. Acceptance:
  skill validator passes; orchestrator run includes audit-routing; the live
  run completes with honest starvation output if data is thin; report
  artifact lands per the repo's audit-results convention.

**Exit Criteria**: One checkup run yields the routing report card; all tests
green.

## Test Strategy

### Critical Scenarios

- **Happy path**: fixtures spanning two batches with attribution fields →
  correct medians vs frozen baseline, per-rung success rates, qwen card with
  a WIDEN verdict.
- **Edge case**: store re-run over identical artifacts → byte-identical
  store (no double-count); legacy-only fixtures → all rates marked legacy,
  verdict HOLD.
- **Edge case**: first run with 00065 not yet done → baseline freezes over
  everything observed; a later run never re-freezes.
- **Error case**: renamed heading in a batch report → UNPARSED names the
  file; rates exclude it; nothing silently zeroes.

## Risks

- **Baseline evaporation**: the 14-day GC may eat pre-initiative metrics
  before the first run; run this skill soon after it lands; the freeze
  stamps a coverage caveat when history is partial.
- **Cross-repo format drift**: the parsed formats live in the home repo and
  keep evolving (00065-00067 add fields); premise re-reads at
  implementation, per-file parse status, and legacy-row reporting keep drift
  loud.
- **Store bloat**: append-with-dedup JSONL rows are small; no database until
  numbers say otherwise.
- **Report fatigue**: the card leads with the three decision numbers (cost
  vs baseline, review-cycles, stall rate); everything else is below the
  fold.

## Open Questions

- Does audit-routing push an ntfy alert when a regression crosses a
  threshold, or stay pull-only inside checkup runs? (Design phase; the
  discovery leans pull-only since checkup runs are regular.)
