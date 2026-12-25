---
eligibility: test -f docs/dev/project-management/prds/done/00023-fix-python-39-crash-and-false-mcp-disconnects-v1.md
---

# Make Audits Fail Loud On Unreadable Inputs

> Source: evolution assessment 2026-07-08, finding C3 (HIGH); all line numbers re-verified in-repo 2026-07-09.
> Target repo: **claude-checkup** plugin.

## Overview

### Problem Statement
Five audit scripts silently skip inputs they cannot read or parse, then report a clean result. A user who trusts the report gets manufactured confidence:

1. **Config audit**: `skills/audit-config/scripts/audit_config.py:27-33` - `_load` returns `({}, "")` on `OSError`/`JSONDecodeError`, and coerces non-dict JSON to `{}` (`:31`). `run()` then skips falsy settings (`:62-64`). A malformed `settings.json` yields a clean report, zero findings, no "unparseable" marker.
2. **Hook scan**: `skills/audit-config/scripts/checks_hooks.py:64-68` - `_scan_script` returns `[]` when a hook script exists but is unreadable, so injection/suppression checks silently never ran.
3. **Secrets scan**: `skills/audit-config/scripts/checks_security.py:170-173` - an unreadable CLAUDE.md hits `continue`; the secrets scan is silently incomplete.
4. **Sessions**: `skills/audit-sessions/scripts/parser.py:299-300` - an unreadable session returns `None`; `skills/audit-sessions/scripts/analyze.py:536-538` drops it silently. The precedent for counting exists (`skipped_short`, `skills/audit-sessions/scripts/analyze.py:533,541-545`, reported as `sessions_skipped_short` at `:583`) - unparseable files just never use it.
5. **Context audit**: `skills/audit-context/scripts/audit_context.py:40-45` (and `:50-53`) - an unreadable component reads as `(0, 0)`, so it appears to cost zero tokens instead of "unknown".

This violates the repo's own contract: `reference/conventions.md:45-49` ("Never fabricate findings when the script did not produce them" - a clean verdict over unread input fabricates the verdict) and the INFO semantics at `:28-31` (INFO exists exactly for "could not determine").

Missing files are normal and stay silent. A file that **exists but cannot be read or parsed** must surface.

### Target Users
The maintainer running periodic health checks who needs "clean" to mean "everything was actually scanned".

### Success Metrics
- Every exists-but-unreadable/unparseable input produces a visible marker: a Finding where the script emits findings, a `skipped` entry in the report's `scanned`/summary block everywhere.
- Severity by check: HIGH for a settings file or hook script (the audit's core subject; results are materially incomplete), INFO for a CLAUDE.md scan gap, an unparseable session, or a context component (per conventions, "could not determine").
- Missing files still produce no finding (no noise regression).
- `reference/conventions.md` states the rule once: a skipped input is reportable, never silent.
- Each script's skip path has a regression test that fails against the old code.

### Non-Goals
- Per-line malformed JSONL entries inside a stream (skipping those matches `lib/claude_paths.iter_jsonl` by design).
- Changing exit codes. Reports still exit 0 with findings; the Script-failure contract already covers crashes.
- Retrying, repairing, or partially parsing broken files.

## Functional Decomposition

### Capability: Loud skip in the config audit
Malformed settings can no longer produce a clean report.

#### Feature: `_load` error channel
- **Description**: `_load` distinguishes missing / parsed / broken.
- **Inputs**: a settings path.
- **Outputs**: `(data, raw, error)` where `error` is `None` (parsed or missing) or a short reason ("invalid JSON: ...", "not a JSON object", "unreadable: ...").
- **Behavior**: `run()` emits a HIGH Finding per broken file ("audit input unparseable; results incomplete") and records it under `scanned.skipped`; missing files stay silent.

### Capability: Loud skip in the per-file checks
Hook and secrets scans admit what they could not scan.

#### Feature: Unreadable hook script finding
- **Description**: `_scan_script` reports instead of returning `[]`.
- **Inputs**: an existing but unreadable script path.
- **Outputs**: one HIGH Finding ("hook script exists but could not be read; not scanned - the hook likely fails at runtime too").
- **Behavior**: missing scripts keep their existing handling; only the exists-but-unreadable branch changes.

#### Feature: Unreadable CLAUDE.md finding
- **Description**: `check_secrets` marks the gap.
- **Inputs**: an existing CLAUDE.md that raises `OSError`/`UnicodeDecodeError`.
- **Outputs**: one INFO Finding ("could not scan for secrets; scan incomplete").
- **Behavior**: replaces the bare `continue` at `skills/audit-config/scripts/checks_security.py:173`.

### Capability: Loud skip in sessions and context
Counters and skip lists where findings do not fit.

#### Feature: Unparseable-session counter
- **Description**: count sessions `parse_session` returned `None` for.
- **Inputs**: the discovery loop in `skills/audit-sessions/scripts/analyze.py:529-538`.
- **Outputs**: `sessions_unparseable` in the report next to `sessions_skipped_short`, plus one aggregate INFO finding when the count is > 0.
- **Behavior**: mirrors the existing `skipped_short` pattern.

#### Feature: Context skipped list
- **Description**: unreadable components stop masquerading as 0-token components.
- **Inputs**: `_counts` / `_split_frontmatter` failures in `audit_context.py`.
- **Outputs**: a `skipped` list of paths in the report dict (the context report has no findings array); the SKILL.md render step prints it.
- **Behavior**: the component is listed as skipped instead of contributing a silent 0.

## Structural Decomposition

### Repository Structure (claude-checkup repo)

```
reference/
└── conventions.md                          # add the "skipped input is reportable" rule
skills/
├── audit-claude-config/SKILL.md            # Step 5 wording: no "clean" verdict over unread input (design doc)
├── audit-config/SKILL.md                   # render the skipped settings files
├── audit-sessions/SKILL.md                 # render the unparseable-session count
├── audit-config/scripts/
│   ├── audit_config.py                     # _load error channel; HIGH finding; scanned.skipped
│   ├── checks_hooks.py                     # unreadable-script HIGH finding
│   ├── checks_security.py                  # unreadable-CLAUDE.md INFO finding
│   ├── test_audit_config.py                # malformed/missing/non-dict settings cases
│   └── test_checks.py                      # hook + CLAUDE.md skip cases
├── audit-sessions/scripts/
│   ├── parser.py                           # no behavior change needed beyond returning None (kept)
│   ├── analyze.py                          # sessions_unparseable counter + aggregate INFO finding
│   └── test_analyze.py                     # unparseable-session case
└── audit-context/
    ├── SKILL.md                            # render the skipped list
    └── scripts/
        ├── audit_context.py                # skipped list in report
        └── test_audit_context.py           # unreadable-component case
CHANGELOG.md                                # [Unreleased] / Fixed entry with each fix commit
```

### Module: audit_config (config audit entry)
- **Maps to capability**: Loud skip in the config audit.
- **Responsibility**: Turn `_load` failures into a HIGH Finding plus a `scanned.skipped` entry.
- **Exports**: unchanged report schema plus `scanned.skipped: [ {file, reason} ]`.

### Module: analyze (sessions audit entry)
- **Maps to capability**: Loud skip in sessions and context.
- **Responsibility**: Count sessions that `parse_session` returns `None` for, and report the count with one aggregate INFO finding.
- **Exports**: unchanged report schema plus a count beside `sessions_skipped_short`.
- New symbols: `sessions_unparseable`

### Module: conventions (reference)
- **Maps to capability**: all - states the contract once.
- **Responsibility**: "An input that exists but cannot be read or parsed is reported (Finding or skipped entry), never silently dropped. Missing files are not findings."

## Dependency Graph

### Foundation Layer (Phase 0)
- **conventions.md rule + `_load` error channel**: No dependencies. The contract and its flagship implementation (the security-relevant settings files).

### Core Layer (Phase 1)
- **remaining four skip sites**: Depend on [Phase 0 contract] for wording and severity mapping; mechanically independent of each other.

## Implementation Phases

### Phase 0: Contract and config audit
**Goal**: A malformed settings.json can never produce a clean report again.

**Tasks**:
- [ ] Add the skipped-input rule to `reference/conventions.md` (one short section under the Script-failure contract) (no deps). Acceptance: the rule distinguishes missing (silent) from exists-but-unreadable (reported) and names the two surfacing forms (Finding, `skipped` entry).
- [ ] Change `_load` to return `(data, raw, error)`; in `run()` emit a HIGH Finding per broken file and add it to `scanned.skipped` (no deps). Acceptance: regression tests - invalid JSON, non-dict JSON, and unreadable bytes each yield exactly one HIGH finding + one skipped entry; a missing file yields neither; each test fails against the old code.

**Exit Criteria**: `audit_config.py` reports every broken settings file; conventions.md states the rule.

### Phase 1: Remaining skip sites
**Goal**: Hooks, secrets, sessions, context follow the same contract.

**Tasks**:
- [ ] `checks_hooks._scan_script`: exists-but-unreadable script emits a HIGH Finding (depends on: Phase 0). Acceptance: test with invalid-UTF-8 script bytes fails on old code, passes new.
- [ ] `checks_security.check_secrets`: unreadable CLAUDE.md emits an INFO Finding (depends on: Phase 0). Acceptance: test with invalid-UTF-8 CLAUDE.md; secrets in the other, readable files still found.
- [ ] `analyze.discover_sessions`: count `parse_session() is None` as `sessions_unparseable`; report it beside `sessions_skipped_short` and add one aggregate INFO finding when > 0 (depends on: Phase 0). Acceptance: test with one binary-garbage .jsonl among valid sessions shows count 1 + the finding.
- [ ] `audit_context`: collect unreadable component paths into a `skipped` list in the report; update SKILL.md render step to print it (depends on: Phase 0). Acceptance: test with an unreadable SKILL.md shows the path under `skipped` and no 0-token component for it.

**Exit Criteria**: All five C3 sites surface skips; full suite green; no new finding for merely-missing files.

## Test Strategy

### Critical Scenarios (pytest, per script)
- **Malformed settings**: `settings.json` containing `{oops` -> HIGH finding + `scanned.skipped` entry; report not clean.
- **Non-dict settings**: `settings.json` containing `[1,2]` -> HIGH finding (today: silently `{}`).
- **Missing settings**: no file -> zero findings from this feature (noise guard).
- **Unreadable hook script**: existing file, invalid UTF-8 -> HIGH finding naming the script.
- **Unreadable CLAUDE.md**: INFO finding; scan of remaining files unaffected.
- **Unparseable session**: `sessions_unparseable == 1`, aggregate INFO finding present.
- **Unreadable context component**: listed in `skipped`, absent from components.
- **Fail-first**: each regression test is run once against the pre-change code and observed red (mandated by the bug-fix testing rule).

## Risks

- **Noise on odd machines**: exotic encodings could spray findings. Mitigation: the severity mapping keeps non-core gaps at INFO, and missing files stay silent; HIGH is reserved for the two inputs the audit exists to inspect.
- **Report-schema consumers**: SKILL.md render steps must show the new `skipped` fields or the work is invisible. Mitigation: the audit-context task includes its SKILL.md; audit-config's existing severity-block render already shows the new Findings.
- **Merge friction with 00006**: both touch `parser.py`/`analyze.py`. Mitigation: this PRD's analyze diff is ~10 lines in `discover_sessions`; land either order, rebase is trivial.
