---
eligibility: test -f docs/dev/project-management/prds/done/00003-make-audits-fail-loud-on-unreadable-inputs-v1.md && test -f docs/dev/project-management/prds/done/00026-confine-unreadable-frontmatter-values-v1.md
---

# Fix False Sessions, Context And Authoring Audit Signals

> Source: split from PRD 00009 on 2026-12-10 (backlog review decision walk); defects 3, 7, 8 and 9 keep their PRD 00009 numbers. Evidence: ~/.claude/docs/dev/project-management/audit-results/2026-07-10.md (defect 3), ~/.claude/docs/dev/project-management/audit-results/2026-07-19.md (defect 7), ~/.claude/docs/dev/project-management/audit-results/2026-08-02.md (defect 8), ~/.claude/docs/dev/project-management/audit-results/2026-08-09.md (defect 9). Requirement R8c folded in from PRD 00018 the same day (source: ~/.claude/docs/dev/project-management/audit-results/2026-07-19-authoring-efficiency-audit.md).
> Target repo: **claude-checkup** plugin (`audit-sessions`, `audit-context`, `audit-authoring` skills).
> Prerequisites: PRD 00003 and PRD 00006 (same audit-context and audit-sessions files), PRD 00008 (splits `validate_skill.py` and adds `typed_fields` to `lib/frontmatter.py`).

## Overview

### Problem Statement

3. **Stale tool-preference rules**: `detect_rule_violations` (`skills/audit-sessions/scripts/analyze.py:175-184`) titles two rules "Use Grep tool instead of Bash(grep/ag)" and "Use Glob tool instead of Bash(find)". Neither tool is registered in the running build (absent since 2.1.117); the user's policy routes to `rg` and `rg --files`. 199 of 333 rule-violation hits in the 2026-07-10 run were aimed at tools that do not exist.
7. **Context-audit window and rules blind spot** (2026-07-19): `skills/audit-context/scripts/audit_context.py:153-154` defaults the window to 200K while the configured model is `claude-fable-5[1m]` (reported 21.9% vs a true 4.4%), and the audit counts skills/memory/CLAUDE.md but not `~/.claude/rules/*.md` or the files CLAUDE.md imports (`@AGENTS.md`, ~8K tokens here). The two omissions make the headline percentage wrong in both directions.
8. **Confusable trigger sets** (2026-08-02): `audit-config` and `audit-claude-config` advertised trigger phrases differing by one word, so a request for a 2-minute settings check could launch the full orchestrator. The description fix shipped in commit `60f177e`: the orchestrator now leads with "Use when running EVERY audit at once" and names `audit-config` as the single-dimension alternative. The two descriptions still list "audit config" and "audit claude config" as triggers; that one-word-apart pair stays (PRD 00018's R5, which would remove it, was dropped). What remains is a test that stops the shipped disambiguation from regressing. Do NOT re-edit the descriptions.
9. **Skill-validator TODO false positive** (2026-08-09): `skills/audit-authoring/scripts/validate_skill.py:181-182` warns "SKILL.md body still contains TODO placeholders" on any body that mentions TODO, including `create-prd`, which only quotes the marker inside backticks. The scan cannot tell mention from use.
R8c. **Unmeasured boot injections** (PRD 00018): the context audit never counts SessionStart hook output, which Claude Code injects into every session, and no test pins that each project's MEMORY.md index counts as always loaded.

### Target Users

The maintainer running periodic health checks who acts on findings without re-verifying each one.

### Success Metrics

- No session-audit finding recommends a tool the build does not register; grep/find events are still counted.
- The context audit's window matches the configured model, and its always-loaded total includes `rules/*.md`, CLAUDE.md imports, SessionStart hook output and the MEMORY.md index.
- A test fails if the orchestrator description loses the shipped disambiguation, or if either description exceeds 250 characters.
- A TODO inside inline code or a code fence never produces the validator warning; a bare TODO line still does.
- Each fix ships a regression test that fails against the old code (the trigger test locks shipped behavior, so it passes on day one).

### Non-Goals

- Re-editing the `audit-config` or `audit-claude-config` descriptions.
- Probing which tools the running build registers (the mapping below is fixed text).

## Functional Decomposition

### Capability: Build-true tool recommendations

#### Feature: Recommend only existing tools
- **Description**: the two rule titles name the policy alternatives.
- **Inputs**: the rule table in `detect_rule_violations`.
- **Outputs**: `bash_grep` title "Use rg instead of Bash(grep/ag)"; `bash_find` title "Use rg --files instead of Bash(find)".
- **Behavior**: counts, rule ids and the other four rules unchanged.

### Capability: True context overhead

#### Feature: Model-aware window
- **Description**: the window follows the configured model unless the user overrides it.
- **Inputs**: the `model` value of `<config dir>/settings.json`; `--context-window`.
- **Outputs**: window 1000000 when the model string contains `[1m]`, else 200000; an explicit `--context-window` wins.
- **Behavior**: the audit-context SKILL.md stops telling the model to pass the flag by hand.

#### Feature: Missing always-loaded components
- **Description**: count what Claude Code loads into every session but the audit skips.
- **Inputs**: `<config dir>/rules/*.md`; each `@<path>` import line of `<config dir>/CLAUDE.md`, resolved against the config dir; the newest transcript under `<config dir>/projects/`.
- **Outputs**: one always_loaded component per rules file and per imported file; one always_loaded component "SessionStart hook output (newest session)" whose tokens are `prose_tokens` of the word count of the `content` text of every transcript entry whose `attachment` object has `hookEvent` "SessionStart" (format verified 2026-12-10); each project's `memory/MEMORY.md` stays always_loaded.
- **Behavior**: no transcript, or none with SessionStart output, adds no component. An unreadable file follows PRD 00003's skipped-list contract.

### Capability: Trustworthy authoring checks

#### Feature: Trigger-split regression test
- **Description**: a test that pins the shipped disambiguation of the two descriptions.
- **Inputs**: `skills/audit-config/SKILL.md` and `skills/audit-claude-config/SKILL.md`, parsed with `typed_fields` (block scalar descriptions included).
- **Outputs**: assertions: the orchestrator description starts with "Use when running EVERY audit at once" and names `audit-config`; both descriptions are at most 250 characters.
- **Behavior**: test only; no description edit.

#### Feature: Code-aware TODO scan
- **Description**: the body TODO check ignores quoted markers.
- **Inputs**: the SKILL.md body.
- **Outputs**: the warning fires only when TODO appears outside inline code spans and fenced blocks.
- **Behavior**: strip inline code and fences the same way the reference check already does (`skills/audit-authoring/scripts/validate_skill.py:192-197`), then scan.

## Structural Decomposition

### Repository Structure

```
skills/
├── audit-sessions/scripts/
│   ├── analyze.py                # two rule titles
│   └── test_analyze.py           # no "Grep tool" / "Glob tool" text
├── audit-context/
│   ├── SKILL.md                  # window flag is an override only
│   └── scripts/
│       ├── audit_context.py      # model window; rules, imports, SessionStart output
│       └── test_audit_context.py # window and component cases
└── audit-authoring/scripts/
    ├── validate_skill.py         # code-aware TODO scan
    ├── test_validate_skill.py    # TODO cases (file created by PRD 00008)
    └── test_trigger_split.py     # NEW: description lock
```

### Module: analyze (audit-sessions)
- **Maps to capability**: Build-true tool recommendations
- **Responsibility**: rule titles that name existing tools
- **Exports**: `detect_rule_violations` (same shape)

### Module: audit_context
- **Maps to capability**: True context overhead
- **Responsibility**: always-loaded estimate and window that match the real session
- **Exports**: `run` (same report shape, more components), CLI with `--context-window` as an override
- New symbols: `hookEvent`, `attachment`

### Module: authoring checks
- **Maps to capability**: Trustworthy authoring checks
- **Responsibility**: validator warnings that mean what they say; a lock on the trigger split
- **Exports**: `validate_skill` (same contract); `test_trigger_split.py`

## Dependency Graph

### Foundation Layer (Phase 0)
No code dependencies. Prerequisites: PRDs 00003, 00006 and 00008 are done.

- **analyze rule titles**, **audit_context**: independent of each other.

### Core Layer (Phase 1)
- **authoring checks**: Depends on PRD 00008's `typed_fields` and its split `validate_skill.py`.

## Implementation Phases

### Phase 0: Sessions and context
**Goal**: Session and context findings match the build and the configured model.

**Tasks**:
- [ ] Build-true tool recommendations in `skills/audit-sessions/scripts/analyze.py` (no deps). Acceptance: a test asserts no rule title or finding text contains "Grep tool" or "Glob tool" and that a fixture session with `grep` and `find` Bash calls still yields both counts (red against old code).
- [ ] Model-aware window in `skills/audit-context/scripts/audit_context.py` and the matching `skills/audit-context/SKILL.md` lines 26-27 (no deps). Acceptance: fixture settings with a model containing `[1m]` and no flag gives window 1000000; without `[1m]` gives 200000; `--context-window 500000` wins over both (red against old code on the first case).
- [ ] Missing always-loaded components in `skills/audit-context/scripts/audit_context.py` (no deps). Acceptance: a fixture config dir with one `rules/x.md`, a CLAUDE.md holding `@AGENTS.md`, an `AGENTS.md`, a project `memory/MEMORY.md` and a newest transcript with one SessionStart attachment yields always_loaded components for the rules file, `AGENTS.md`, the MEMORY.md index and the SessionStart output; a fixture with no transcript adds no SessionStart component (red against old code on the first fixture).

**Exit Criteria**: the tests named in this phase pass.

### Phase 1: Authoring
**Goal**: Authoring checks stop crying wolf and the trigger split stays fixed.

**Tasks**:
- [ ] Add `skills/audit-authoring/scripts/test_trigger_split.py` as "Feature: Trigger-split regression test" states (no deps beyond PRD 00008). Acceptance: the test passes on the shipped descriptions; it fails when a fixture copy of the orchestrator description drops "EVERY audit" or grows past 250 characters.
- [ ] Code-aware TODO scan in `skills/audit-authoring/scripts/validate_skill.py` (no deps beyond PRD 00008). Acceptance: a fixture SKILL.md quoting `TODO` inside backticks or a code fence produces no WARN; a bare `TODO: fill this in` line still does (red against old code on the first fixture).

**Exit Criteria**: the tests named in this phase pass.

## Test Strategy

### Critical Scenarios
- **Happy path**: settings model `claude-fable-5[1m]`, rules dir with two files → Expected: window 1000000; both rules files listed as always_loaded.
- **Edge case**: SKILL.md body that only quotes `TODO` in backticks → Expected: no TODO warning.
- **Error case**: no transcripts under `projects/` → Expected: no SessionStart component, no crash.
- **Fail-first**: every fix test observed red once against the pre-change code.

## Risks

- **Transcript format drift**: the SessionStart attachment shape is Claude Code's. Mitigation: the reader keys on two fields and skips any line without them, so drift loses one component rather than crashing.
- **Three files shared with PRDs 00003, 00006 and 00008**: Mitigation: this PRD runs after all three; set `catchup: force` when it is drained.
