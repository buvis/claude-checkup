# Fix False Audit Signals

> Source: full-config audit run 2026-07-10 (report: ~/.claude/docs/dev/project-management/audit-results/2026-07-10.md); every defect below was observed live during that run.
> Target repo: **claude-checkup** plugin.
> Amended 2026-07-14: defect 1 re-observed live (active ~/.claude project again dated 2026-01-23); fifth false-signal class added - the memory age heuristic flagged 12 memories, all 12 were keeps.
> Amended 2026-07-19: defects 1, 2, 4 re-observed live (report: ~/.claude/docs/dev/project-management/audit-results/2026-07-19.md); `skipWorkflowUsageWarning` added to the key-list refresh; two new classes added as defects 6-7 below.
> Amended 2026-08-02: defects 1, 3, 4, 7 re-observed live for the FOURTH run (report: ~/.claude/docs/dev/project-management/audit-results/2026-08-02.md). Defect 1's root cause is now isolated - see the note under it. Counts this run: 7/7 dormancy findings false, 206 of 493 rule violations mis-aimed (77 Grep + 129 Glob), 5 valid keys flagged unknown, context audit still missing `AGENTS.md` + 13 `rules/*.md` (~4,970 tokens). This PRD has been re-confirmed at every audit since 2026-07-10 and never actioned; the repeated re-observation is itself the argument for scheduling it.
> Amended 2026-08-03: finding M7 from the 2026-08-02 audit walkthrough folds in here (decision: ride in this PRD). The description disambiguation itself shipped same-day as `60f177e`; defect 8 and the Phase 1 regression-test task record what remains.
> Amended 2026-08-09: defects 1, 2, 3, 4, 5, 6 re-observed live for the FIFTH run (report: ~/.claude/docs/dev/project-management/audit-results/2026-08-09.md). Counts this run: 7/7 dormancy findings false; Context7 "no usage" while telemetry shows 35 calls (last 2026-05-31); 385 rule-violation recs aimed at absent Grep/Glob/Read-only policies; 5 valid keys flagged (fastMode verified VALID against settings docs this run - add it to the key list alongside the four already noted); 18 age-flagged memories, spot-checks all keeps or self-documenting. Two NEW classes added as defects 9-10.
> Amended 2026-09-06: defect 2 re-observed in the 2026-09-05 audit (101 LOW "no usage" findings, every grant). Source retargeted: the instincts plane was retired 2026-08-26 and never delivered, so the probe reads `~/.claude/warden-audit.jsonl` (already counted as telemetry by `lib/claude_paths.py:155`) instead; see the amended feature, task and risk. Defect 4 re-observed too: 8 valid keys flagged (statusLine, outputStyle, autoMode, modelSettings, feedbackDrafts, skillListingBudgetFraction, skipWorkflowUsageWarning, agentPushNotifEnabled); the key-list task gains the four new ones, and PRD 00004 carries the same list.

## Overview

### Problem Statement

These checks report wrong or stale verdicts, which erodes trust in every report:

1. **Dormant-project false positives**: `audit_filesystem.py` reported `/Users/bob/.claude` "dormant (last session 2026-01-23, >90d)" while an interactive session was running in that very project (7 of 7 dormant findings suspect). The last-session probe reads something other than actual transcript activity.

   **Root cause (isolated 2026-08-02).** `lib/claude_paths.py:134-148` `last_session_date()` collects `modified` stamps from `sessions-index.json` and returns their max; it only falls back to the newest `*.jsonl` mtime when that list is empty. `sessions-index.json` is a legacy file the current CLI no longer maintains - the copy in `-Users-bob--claude/` was last written 2026-04-17 and holds entries dated 2026-01-23, while that project's newest transcript is from today. Exactly 7 project dirs still carry the file and exactly 7 dormancy findings were emitted, a 1:1 match: every dormancy verdict comes from the stale index and none from real transcript activity. The fix in Phase 0 should take `max(index_stamps + jsonl_mtimes)` rather than preferring the index, so a stale index can never mask live transcripts.
2. **Permission-usage contradiction**: `audit_config.py` emitted LOW "permission mcp__claude_ai_Context7__* has no usage in tracked history" while the observe-tool telemetry (`~/.claude/instincts/projects/*/*.jsonl`) shows Context7 used as recently as 2026-05-02 and context-mode used the same day as the audit. The usage probe reads a narrower source than the telemetry the plugin itself documents.
3. **Stale tool-preference rules**: `audit-sessions/scripts/analyze.py` rule checks recommend "Use Grep tool" / "Use Glob tool" — tools absent from the running build (native bug, absent since 2.1.117; user rules/tools.md routes to rg/Read/Explore instead). 199 of 333 rule-violation hits in the 2026-07-10 run were mis-aimed at nonexistent tools.
4. **Settings-key schema lag**: `audit_config.py` flagged `agentPushNotifEnabled`, `autoMode`, and `skillListingBudgetFraction` as "unknown settings key (typo?)" — all three are valid current settings (verified against Claude Code docs 2026-07-10). Only `skipAutoPermissionPrompt` was genuinely dead.
5. **Memory age heuristic**: `audit_filesystem.py` flags project memories >30d old as stale. The 2026-07-14 run flagged 12; a review found 12 keeps (durable facts: npm version permanence, dependency pins, design invariants). Age predicts nothing; the two real drifts found the same day (a GC'd spike dir, a removed hook file) were path contradictions the age check cannot see — and one of those two was itself a false alarm because the memory documented the removal in its own text.
6. **Deny-list level-merge blindness** (2026-07-19): `audit_config.py` emitted MEDIUM "allow list present but no deny list defined" against project `.claude/settings.local.json` while global settings.json carries a 13-entry deny list (.env/secrets/SSH keys). Permission deny rules merge across levels, so the check must look at the union, not one file.
7. **Context-audit window and rules blind spot** (2026-07-19): `audit_context.py` defaults the window to 200K while the configured model is `claude-fable-5[1m]` (reported 21.9% vs a true 4.4%), and counts skills/memory/CLAUDE.md but not `~/.claude/rules/*.md` or `AGENTS.md` (~8K tokens here) — the two omissions make the headline percentage wrong in both directions.
8. **Confusable trigger sets** (2026-08-02): `audit-config` and `audit-claude-config` advertised trigger phrases differing by one word ("audit config" vs "audit claude config"), so a request for a 2-minute settings check can launch the full multi-audit orchestrator, or the reverse. **The description fix already shipped** (commit `60f177e`: the orchestrator now leads with "runs EVERY audit at once into one merged report" and names `audit-config` as the single-dimension alternative). What remains is the regression test that stops the two descriptions from converging again — do NOT re-edit the description.
9. **Skill-validator TODO false positive** (2026-08-09): `audit-authoring`'s `validate_skill.py` warned "SKILL.md body still contains TODO placeholders" on `create-prd`, whose only "TODO" is an instruction to *count* `TODO` markers in PRD drafts (SKILL.md line 116, inside backticks). The marker scan cannot tell mention from use; it should skip matches inside inline code/code fences (where skills quote the markers they police).
10. **Destructive fix text vs archive convention** (2026-08-09): `audit_filesystem.py` emits `rm -rf` fix commands for orphan project configs, but on this machine `~/.claude/projects` symlinks into the git-tracked cellar repo whose standing rule is archive-to-`projects-archive/`, never delete. A fix field that names a destructive command the operator's own conventions forbid trains the operator to distrust (or worse, blindly trust) fix fields. The fix should prefer a move-to-archive suggestion when a sibling `projects-archive/` dir exists, falling back to `rm -rf` only when it does not.

### Target Users

The maintainer running periodic health checks who acts on findings without re-verifying each one.

### Success Metrics

- A project with a session transcript modified within the window is never reported dormant.
- Permission-usage verdicts consult the warden audit log when present; a Bash grant whose command appears there is never reported "no usage", and grants the log cannot see (MCP, Read/Edit/Write) report "not tracked", never "no usage".
- Tool-preference rule checks either verify the recommended tool exists in the build or recommend the policy-approved alternative (rg/Read); zero recommendations for absent tools.
- Unknown-key check compares against a maintained key list with an escape hatch: unknown keys report as INFO "not in known list (list updated <date>)", never "typo?" at MEDIUM.
- Memory staleness never fires on age alone; contradiction findings (missing cited path) quote the citing line so self-documented removals are visible without opening the file.
- Each fix ships a regression test that fails against the old code.

### Non-Goals

- Rewriting the audits' architecture or report schema.
- Auto-updating the settings-key list from upstream (manual list refresh is fine).

## Functional Decomposition

### Capability: Truthful dormancy detection

#### Feature: Transcript-mtime dormancy probe
- **Description**: dormancy derives from `max(index_stamps + jsonl_mtimes)` in `last_session_date` (`lib/claude_paths.py:134-148`): the newest of the `sessions-index.json` stamps and the `*.jsonl` mtimes under the project dir.
- **Inputs**: a project config dir under `~/.claude/projects/`.
- **Outputs**: last-active timestamp; dormant only if that timestamp is older than the threshold.
- **Behavior**: no transcripts at all keeps the current "could not determine" INFO path.

### Capability: Telemetry-backed usage verdicts

#### Feature: Warden-audit usage source (amended 2026-09-06; the instincts dir it replaced was retired 2026-08-26)
- **Description**: the `audit_config.py` usage probe (`checks_permissions._observed_tools` at `skills/audit-config/scripts/checks_permissions.py:171-179`, today reading `config/instincts/projects`) reads the `cmd` field of `~/.claude/warden-audit.jsonl` instead.
  `telemetry_sources` (`lib/claude_paths.py:151-156`) already counts that file as telemetry.
- **Inputs**: permission entries; the warden audit log.
- **Outputs**: "no usage" only for a `Bash(<cmd>:*)` grant whose command word never leads a logged `cmd`; INFO "telemetry absent" when the log does not exist; INFO "usage not tracked" for grants the log cannot see (MCP, Read/Edit/Write), never "no usage".
- **Behavior**: match the grant's command word against the first token of each logged `cmd`; skip malformed lines.

### Capability: Build-aware tool recommendations

#### Feature: Recommend only existing tools
- **Description**: the analyze.py rule table maps grep/find/cat to the policy alternative (rg / rg --files / Read) instead of Grep/Glob, or probes tool availability if cheaply detectable.
- **Inputs**: session tool-use events.
- **Outputs**: rule_violation findings whose fix text names a tool that exists.
- **Behavior**: counts unchanged; only the recommendation text and rule titles change.

### Capability: Honest unknown-key reporting

#### Feature: Versioned known-keys list
- **Description**: known settings keys live in one data structure with a last-reviewed date; add the three verified keys.
- **Inputs**: settings.json top-level keys.
- **Outputs**: INFO finding "key not in known list (list reviewed <date>)" instead of MEDIUM "typo?".
- **Behavior**: severity downgrade + wording; genuinely suspicious keys still surface.

### Capability: Age-free memory staleness

#### Feature: Contradiction-based staleness verdicts
- **Description**: memory staleness keys on contradictions, never on mtime.
- **Inputs**: memory `*.md` files; project last-active timestamps (from the fixed dormancy probe).
- **Outputs**: LOW "memory cites missing path <p>" per contradiction, with the citing line quoted verbatim in the finding; age alone produces at most INFO, and only for memories in projects active within the window (dormant-project memories are exempt - they cost nothing until the project wakes).
- **Behavior**: path tokens are `~/...` and absolute-path references, existence-checked; the `fix` field says "verify - the memory may document the removal itself" (observed 2026-07-14: a flagged memory described its cited file as "since removed").

## Implementation Phases

### Phase 0: The two correctness bugs
**Tasks**:
- [ ] Transcript-mtime dormancy probe: `last_session_date` in `lib/claude_paths.py` returns `max(index_stamps + jsonl_mtimes)` (no deps). Acceptance: regression test with a fresh-mtime transcript in a fixture project fails on old code (dormant) and passes new (not dormant); no-transcript fixture stays INFO.
- [ ] Warden-audit usage source in `audit_config.py` (no deps). Acceptance: a fixture `warden-audit.jsonl` with a `{"cmd": "gh pr list"}` line clears a `Bash(gh:*)` grant from "no usage"; a log without it keeps the finding; a missing log yields the telemetry-absent INFO; an `mcp__X__*` grant yields the usage-not-tracked INFO; a malformed line is skipped. Red against the old code on the first fixture (it reads the retired instincts dir).

**Exit Criteria**: both false signals reproduced red, then green; suite passes.

### Phase 1: Recommendation hygiene
**Tasks**:
- [ ] Build-aware tool recommendations in `analyze.py` (depends on: nothing; independent). Acceptance: rule table test asserts no finding text contains "Grep tool" or "Glob tool"; grep/find events still counted.
- [ ] Versioned known-keys list in `audit_config.py` (depends on: nothing; independent). Acceptance: `agentPushNotifEnabled`/`autoMode`/`fastMode`/`skillListingBudgetFraction`/`skipWorkflowUsageWarning`/`statusLine`/`outputStyle`/`modelSettings`/`feedbackDrafts` produce zero findings; a fabricated key produces one INFO with the list-reviewed date.
- [ ] Contradiction-based memory staleness in `audit_filesystem.py` (depends on: Phase 0 dormancy probe, for the active-project exemption). Acceptance: fixture memory citing a missing path yields LOW with the citing line quoted; a 60d-old memory in a dormant project yields nothing; the same memory in an active project yields at most INFO; regression test shows the old >30d LOW disappearing (red against old code).
- [ ] Level-merged deny-list check in `audit_config.py` (depends on: nothing; independent). Acceptance: fixture with project allow list + global deny list produces zero "no deny list" findings; fixture with deny absent at every level still produces the MEDIUM (red against old code on the first fixture).
- [ ] Window-aware, rules-inclusive context audit in `audit_context.py` (depends on: nothing; independent). Acceptance: model string containing `[1m]` (or an explicit `--context-window`) sets the denominator; `rules/*.md` + `AGENTS.md`/`CLAUDE.md`-included files appear as always_loaded components; fixture asserts the 200K default no longer applies when settings name a 1M model.
- [ ] Regression test locking the orchestrator/settings trigger split (depends on: nothing; independent). **The description edit is already shipped in `60f177e`** - validator clean, 244 chars, orchestrator leads with "runs EVERY audit at once into one merged report" and names `audit-config` as the single-dimension alternative. This task is the test only: assert the two skills' trigger lists share no one-word-apart pair and that both descriptions stay within the 250-char listing cap. Do not re-edit the descriptions.
- [ ] Code-aware TODO-marker scan in `validate_skill.py` (depends on: nothing; independent). Acceptance: a fixture SKILL.md quoting `TODO` inside backticks or a code fence produces no WARN; a bare `TODO: fill this in` line still does (red against old code on the first fixture).
- [ ] Archive-aware orphan-config fix text in `audit_filesystem.py` (depends on: nothing; independent). Acceptance: fixture with a sibling `projects-archive/` dir yields a `mv ... projects-archive/` fix; without one, the `rm -rf` fix stands; finding title and severity unchanged in both.

**Exit Criteria**: the tests named in this phase pass.

## Test Strategy

- Fixture-driven pytest per script, mirroring the existing test layout under each skill's `scripts/`.
- Fail-first mandatory for the two correctness bugs (dormancy, usage) — observe red against pre-change code once.

## Risks

- **Telemetry format drift**: the warden audit JSONL schema may change (warden owns it); mitigation: tolerate missing fields per line (skip, don't crash), covered by a malformed-line test.
- **Dormancy probe cost**: stat of transcripts per project is cheap (hundreds of files); no mitigation needed.
