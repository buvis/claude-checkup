---
design: skip
eligibility: test -f docs/dev/project-management/prds/done/00023-fix-python-39-crash-and-false-mcp-disconnects-v1.md
---

# Add audit-frictions Skill

> Source: 2026-07-14 dev-repo transcript mining
> (`~/.claude/dev/local/discovery/inbox/workflow-opportunities-2026-07-14.md`; link-ok: file trashed 2026-08-26).
> Target repo: **claude-checkup** plugin.

## Overview

### Problem Statement

Recurring session frictions stay invisible until someone hand-mines
transcripts. The 2026-07-14 pass found ~150 hook-blocked coreutils calls, ~60
Edit-before-Read failures, and 100-150 Edits of state.json per batch - weeks
after the waste started. Worse, ad-hoc mining misleads: a 58-char error
truncation manufactured a phantom "failing hook" that survived until
full-message forensics, and subagent_prompt_overrun string counts looked
like events until sampled `task_aborts[]` arrays proved empty. The tool must
encode both lessons: full messages, events only.

### Target Users

The maintainer deciding where to spend prompt/harness fixes; debrief flows
that want friction trends per repo.

### Success Metrics

- One command reports, per project: tool-error taxonomy with FULL messages,
  hook blocks attributed to plugin+script+blocked command, edit-thrash top
  files, Edit-before-Read and modified-since-read counts.
- Only `tool_result` entries with `is_error: true` are counted - never raw
  string presence.
- Fixture transcripts that reproduce the two 2026-07-14 classes (20 hook-blocked
  `head` calls from `prefer_tools.py`; 20 "modified since read" errors on one
  `state.json`) each produce their finding.

## Functional Decomposition

### Capability: Error-event mining

#### Feature: audit_frictions.py
- **Description**: walk transcripts (window `--days`, default 30; `--project` filter) and count error events.
- **Inputs**: assistant `tool_use` entries (id→name map, Edit/Write file paths, Bash commands) and user `tool_result` entries with `is_error: true`.
- **Outputs**: JSON `{audit, scanned, findings, summary, metrics}`; metrics: error counts by tool, deduped FULL error messages ranked by count (never truncated - stored whole), edit counts per file (top 10), per-error-class counts ("has not been read yet", "modified since read"), blocked-hook events.
- **Behavior**: event = an `is_error` tool_result, nothing else; a `string_presence_is_not_evidence` note is emitted in the report header naming the 2026-07-14 overrun misread. Malformed lines counted fail-loud (00003 contract).

### Capability: Hook-block attribution

#### Feature: Block parser
- **Description**: decompose `PreToolUse:<Tool> hook error: [<command>]: <message>` results.
- **Inputs**: matching error messages.
- **Outputs**: per (plugin script, blocked command head) counts, e.g. `prefer_tools.py / head: 48`.
- **Behavior**: script name extracted from the bracketed command; the blocked binary from the message's backtick token when present; unparseable blocks fall into a raw bucket, never dropped.

### Capability: Findings

#### Feature: Threshold findings
- **Description**: metrics to shared-schema findings (`reference/conventions.md`).
- **Inputs**: metrics; named threshold constants.
- **Outputs**: LOW "hook-blocked `<cmd>` x<n> (>=20): add prompt-side prophylaxis (dispatch-prologue precedent)"; MEDIUM "file <f> hit modified-since-read x<n> (>=20): shared-writer contention, route writes through one owner (statectl precedent)"; LOW "Edit-before-Read x<n> (>=20) in <project>: read-first gap".
- **Behavior**: `fix` text names the precedent mechanism, not a command; nothing destructive, no consent path.

## Structural Decomposition

### Repository Structure

```
skills/audit-frictions/
├── SKILL.md                       # Maps to: Findings (present + summarize)
└── scripts/
    ├── audit_frictions.py         # Maps to: Error-event mining, Hook-block attribution, Findings
    └── test_audit_frictions.py    # Maps to: tests (fixture transcripts)
skills/audit-claude-config/SKILL.md  # registry line for audit-frictions (wired as audit-filesystem is)
README.md                          # skill table row, audit count, python3 helper list
CHANGELOG.md                       # feat entry (same commit)
```

### Module: audit-frictions script
- **Maps to capability**: all three
- **Responsibility**: deterministic event mining; stdlib-only; full-message discipline.
- **Exports**: CLI (`--days`, `--project`, `--json-only`), shared-schema findings.
- New symbols: `string_presence_is_not_evidence`

### Module: audit-frictions skill prose
- **Maps to capability**: Findings
- **Responsibility**: run, present grouped, summarize; sibling of audit-sessions (counting logic stays in this script, prose stays thin).
- **Exports**: SKILL.md, trigger-led description <= 250 chars.

## Dependency Graph

### Foundation Layer (Phase 0)
No dependencies - built first.

- **audit-frictions script**: mining + attribution + thresholds + tests.

### Core Layer (Phase 1)
- **audit-frictions skill prose**: Depends on [script].

### Integration Layer (Phase 2)
- **plugin wiring + changelog**: Depends on [both]; wiring as in 00011: the orchestrator registry line in `skills/audit-claude-config/SKILL.md` plus the `README.md` rows (skills auto-register from `skills/`).

## Implementation Phases

### Phase 0: Foundation
**Goal**: Event mining proven on fixtures.

**Tasks**:
- [ ] Implement audit_frictions.py + tests (no deps) - Acceptance: fixtures cover: is_error-only counting (a fixture line CONTAINING an error string but not is_error must count zero - the overrun regression pinned as a test), full-message retention (a 500-char error asserted byte-identical in output), hook-block parsing incl. unparseable bucket, edit-thrash ranking, each threshold firing and staying quiet, and the two 2026-07-14 class fixtures of the Success Metrics each yielding their finding (LOW hook-blocked `head`, MEDIUM modified-since-read on `state.json`).

**Exit Criteria**: pytest for `test_audit_frictions.py` green.

### Phase 1: Core
**Goal**: Skill wraps the script.

**Tasks**:
- [ ] Write SKILL.md (run/present/summarize, conventions reference, the string-presence caveat in prose) (depends on: Phase 0) - Acceptance: create-skill validator passes.

**Exit Criteria**: skill invocable, findings grouped.

### Phase 2: Integration
**Goal**: Registered, changelogged.

**Tasks**:
- [ ] Wire as audit-filesystem is wired: add the registry line to `skills/audit-claude-config/SKILL.md`, and the skill table row, the audit count and the `python3` helper list entry to `README.md`; add CHANGELOG `### Added` entry in the same commit (depends on: Phase 1) - Acceptance: `rg -n "audit-frictions" skills/audit-claude-config/SKILL.md README.md` prints a line from each file; repo suite green; entry present.

**Exit Criteria**: full suite green.

## Test Strategy

### Critical Scenarios
- **Happy path**: fixture with 3 error classes → exact counts, full messages intact.
- **Edge case**: error string inside a non-error tool_result → zero events (regression test for the overrun misread).
- **Error case**: transcript line with tool_result but unknown tool_use_id → counted under tool "?" and reported, never crashes.

## Risks

- **Overlap with audit-sessions**: scope discipline - this skill owns error events and thrash; audit-sessions keeps behavioral patterns; shared walking code goes to the lib if 00006 has landed (premise re-check at execution).
- **Message PII/size**: full messages stay in the local report only; report notes they are verbatim tool output.
