# Fix The Permission Classifier's Fail-Open Default

> Source: evolution assessment 2026-07-08, findings C1 (HIGH) + C4 (MED); classifier behavior re-verified live 2026-07-09 by importing `classify_permission`.
> Target repo: **claude-checkup** plugin (`audit-config` skill).

## Overview

### Problem Statement
The permission classifier defaults to harmless, and the reporter drops harmless - so the grants it does not recognize are exactly the ones that vanish:

1. **Fail-open default**: `classify_permission` (`skills/audit-config/scripts/checks_permissions.py:78-103`) ends in a fallback at `:103` that returns `("LOW", entry, "")` for any grant no rule matched, and `check_permissions` drops every LOW (`:121-122`). A bare `Bash`, `Write`, or `Edit` entry - equivalent to `Bash(*)`/`Write(*)`/`Edit(*)`, which `:83-85` grades CRITICAL - matches no rule (`_UNRESTRICTED` at `:20` requires parentheses) and is never reported. Verified live: `classify_permission('Bash') == ('LOW', 'Bash', '')`.
2. **Destructive tools under-graded**: `DESTRUCTIVE_BASH` (`:19`) is only `{docker, kubectl, git}`. `Bash(rm:*)`, `Bash(rm -rf:*)`, `Bash(dd:*)` fall through to `_BOUNDED_BASH` (`:98-100`) and grade MEDIUM "broad but bounded - tighten the scope if this grant is not exercised". Reported, but with the wrong severity and a misleading fix (the problem is the tool, not the breadth). Verified live.
3. **C4, allowlist rot**: `KNOWN_KEYS` (`skills/audit-config/scripts/checks_settings.py:15-20`) has drifted. Four live settings keys - `agentPushNotifEnabled`, `autoMode`, `skillListingBudgetFraction`, `skipAutoPermissionPrompt` - fire MEDIUM "unknown settings key (typo?)" findings today (verified against the reference machine's settings.json). An allowlist of harness keys will always drift; MEDIUM is the wrong cost for that. Amended 2026-09-06: the 2026-09-05 audit flagged 8 valid keys (statusLine, outputStyle, autoMode, modelSettings, feedbackDrafts, skillListingBudgetFraction, skipWorkflowUsageWarning, agentPushNotifEnabled); the refresh below carries all of them. This PRD is the only owner of the settings-key list (decided 2026-12-10; PRD 00009 no longer carries a key-list task).

### Target Users
The maintainer trusting `audit config` to surface every dangerous grant; a "clean" permissions section must mean no unrestricted or destructive grant exists.

### Success Metrics
- LOW is only ever assigned by positive identification (`_NARROW` match or a rule that examined the grant); the fallback becomes INFO ("unrecognized grant shape"), and INFO survives into the report.
- Bare `Bash`/`Write`/`Edit`/`Read` grade identically to `Bash(*)`/`Write(*)`/`Edit(*)`/`Read(*)` (CRITICAL) and appear in the report.
- `Bash(rm:*)` and friends grade HIGH via `DESTRUCTIVE_BASH` with the "destructive tool" reason, not MEDIUM "bounded".
- The ten keys of the Phase 1 task stop firing; a genuinely unknown key still surfaces, as INFO.
- Table-driven regression tests cover every changed classification, each red against the old code.

### Non-Goals
- New grant syntax (ask/deny semantics beyond the existing allow-vs-deny conflict check).
- Telemetry / unused-grant changes (`check_unused_permissions` untouched).
- Report-shape changes; only severities, reasons, and the LOW filter's inputs change.

## Functional Decomposition

### Capability: Closed-world classification
Nothing unrecognized can silently land in the dropped bucket.

#### Feature: Bare-tool normalization
- **Description**: Treat `Tool` as `Tool(*)` before classification.
- **Inputs**: an allow-list entry with no parenthesized pattern (`split_permission` returns `(entry, None)`).
- **Outputs**: the classification of the `Tool(*)` form.
- **Behavior**: bare `Bash`/`Write`/`Edit`/`Read` -> CRITICAL via `_UNRESTRICTED`; bare `WebFetch` -> MEDIUM via the existing `WebFetch(` rule; bare `Grep`/`Glob`/`WebSearch` stay LOW via `_NARROW` (which already matches the bare form).

#### Feature: INFO fallback
- **Description**: The unmatched-entry default becomes INFO with an explicit reason.
- **Inputs**: any entry no rule matched.
- **Outputs**: `("INFO", "unrecognized grant shape: {entry} - classifier cannot grade it", "Review manually; report the shape upstream if legitimate")`.
- **Behavior**: `check_permissions` keeps dropping LOW only, so the INFO surfaces; conventions already define INFO as "could not determine".

#### Feature: Destructive-tool coverage
- **Description**: Extend `DESTRUCTIVE_BASH` to the tools whose whole point is destruction.
- **Inputs**: the leading command word of a Bash grant (`_bash_tool`).
- **Outputs**: HIGH "grants all args to a destructive tool" for at least `rm`, `dd`, `shred` (plus the existing `docker`, `kubectl`, `git`).
- **Behavior**: the `:92` check already runs before `_BOUNDED_BASH`, so extending the set is sufficient; the design doc fixes the final set via the test table.

### Capability: Drift-tolerant settings check
Unknown keys inform instead of accusing.

#### Feature: KNOWN_KEYS refresh + INFO downgrade
- **Description**: Add the verified live keys (the four above plus statusLine, outputStyle, modelSettings, feedbackDrafts, skipWorkflowUsageWarning and fastMode, all seen live by 2026-09-05); downgrade the unknown-key finding to INFO.
- **Inputs**: effective settings dicts.
- **Outputs**: zero findings for the ten keys of the Phase 1 task; INFO "unknown settings key (typo, or newer than this audit?)" for others.
- **Behavior**: the finding text keeps the typo hint but stops implying action the user must take on every harness update.

## Structural Decomposition

### Repository Structure (claude-checkup repo)

```
skills/
└── audit-config/scripts/
    ├── checks_permissions.py   # normalization, INFO fallback, DESTRUCTIVE_BASH extension
    ├── checks_settings.py      # KNOWN_KEYS + INFO downgrade
    └── test_checks.py          # table-driven classification + settings-key tests
```

### Module: checks_permissions
- **Maps to capability**: Closed-world classification.
- **Responsibility**: Grade every allow entry; never let "unrecognized" alias "harmless".
- **Exports**: `classify_permission` (same signature), `DESTRUCTIVE_BASH`, `check_permissions` (unchanged shape).
- New symbols: `shred`

### Module: checks_settings
- **Maps to capability**: Drift-tolerant settings check.
- **Responsibility**: Flag unknown keys at a severity that survives allowlist rot.
- **Exports**: `KNOWN_KEYS`, `check_settings` (unchanged shape).
- New symbols: `agentPushNotifEnabled`, `autoMode`, `skillListingBudgetFraction`, `skipAutoPermissionPrompt`, `statusLine`, `outputStyle`, `modelSettings`, `feedbackDrafts`, `skipWorkflowUsageWarning`, `fastMode`

## Dependency Graph

### Foundation Layer (Phase 0)
- **classifier fixes**: No dependencies. Normalization, INFO fallback, DESTRUCTIVE_BASH - one module, one test table.

### Core Layer (Phase 1)
- **settings-key fixes**: No code dependency on Phase 0; sequenced second only to keep each commit reviewable.

## Implementation Phases

### Phase 0: Classifier
**Goal**: No dangerous grant can classify LOW or vanish.

**Tasks**:
- [ ] Normalize bare `Tool` to `Tool(*)` at the top of `classify_permission` (no deps). Acceptance: `Bash`/`Write`/`Edit`/`Read` -> CRITICAL and present in `check_permissions` output; `Grep` stays LOW-and-dropped; tests red on old code.
- [ ] Replace the `:103` fallback with the INFO "unrecognized grant shape" finding (no deps). Acceptance: an exotic entry (e.g. `SomeNewTool(x y)`) surfaces as INFO in the report; test red on old code.
- [ ] Extend `DESTRUCTIVE_BASH` with `rm`, `dd`, `shred` (no deps). Acceptance: `Bash(rm:*)` and `Bash(rm -rf:*)` -> HIGH with the destructive-tool reason; `Bash(git:*)` still HIGH (regression guard); tests red on old code for the rm cases.

**Exit Criteria**: Classification table in tests covers CRITICAL/HIGH/MEDIUM/LOW/INFO paths incl. every changed case; suite green.

### Phase 1: Settings keys
**Goal**: Live config audits produce no false typo findings.

**Tasks**:
- [ ] Add `agentPushNotifEnabled`, `autoMode`, `skillListingBudgetFraction`, `skipAutoPermissionPrompt`, `statusLine`, `outputStyle`, `modelSettings`, `feedbackDrafts`, `skipWorkflowUsageWarning`, `fastMode` to `KNOWN_KEYS` (depends on: Phase 0 merged, mechanical). Acceptance: a settings dict with the ten keys yields zero unknown-key findings; test red on old code.
- [ ] Downgrade `_unknown_keys` severity MEDIUM -> INFO and soften the message (depends on: same commit as above). Acceptance: a bogus key yields exactly one INFO finding.

**Exit Criteria**: The tests named in this phase pass.

## Test Strategy

### Critical Scenarios (pytest, table-driven in test_checks.py)
- **Bare unrestricted**: `Bash`, `Write`, `Edit`, `Read` -> CRITICAL, present in findings.
- **Explicit unrestricted regression**: `Bash(*)`, `Write(**)` still CRITICAL.
- **Destructive**: `Bash(rm:*)`, `Bash(rm -rf:*)`, `Bash(dd:*)`, `Bash(shred:*)` -> HIGH destructive; `Bash(docker:*)` unchanged.
- **Bounded regression**: `Bash(npm:*)` stays MEDIUM bounded.
- **Narrow regression**: `Grep`, `WebSearch` -> LOW, dropped from the report.
- **Unrecognized**: an unmatched shape -> INFO, present in the report.
- **Settings keys**: the ten keys of the Phase 1 task silent; unknown key -> INFO.
- **Fail-first**: every new expectation observed red once against the pre-change code.

## Risks

- **Severity inflation on bare `Read`**: CRITICAL for read-everything may feel loud. Mitigation: it is exactly how the explicit `Read(**)` form already grades (`:20`,`:83-85`); consistency is the fix - flag in the design doc if a split (Read -> HIGH) is preferred, and encode the decision in the test table.
- **INFO flood**: a user with many exotic grants gets a stack of INFO lines. Mitigation: conventions render INFO last and imply no action; the alternative (silent drop) is the bug this PRD removes.
- **Softer typo detection**: real typos now surface as INFO, easier to ignore. Mitigation: the message keeps the "typo?" hint; a wrong key is inert config, not a risk - INFO matches the conventions table.
