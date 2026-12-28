# Project Capsule: claude-checkup

Generated: 2026-12-27

## Key Invariants

- Deterministic audit work lives in helper Python scripts under each skill's `scripts/`; judgment calls stay with the model in `SKILL.md`. Don't move deterministic logic into the model layer.
- Shared helpers live in `lib/` and are imported as top-level names. `conftest.py` (root and per-skill) bootstraps `sys.path` to include `lib/`, mirroring each script's runtime bootstrap. Tests rely on this — run `pytest` from the repo root.
- Findings carry a severity (CRITICAL/HIGH/MEDIUM/LOW/INFO). INFO never implies a deletion.

## Architecture Decisions

- Six focused audit skills + one orchestrator (`audit-claude-config`). v0.2 restructure merged former granular skills (security/permissions/hooks/settings → `audit-config`; plugins/project-orphans/memory → `audit-filesystem`; skills+rules → `audit-authoring`).

## Component Boundaries

- `audit-sessions` parses session JSONL transcripts (`scripts/parser.py`) and emits workflow-improvement findings + a skill-usage summary (`scripts/analyze.py`). `test_analyze.py` covers analyze.

## Active Work

### Batch 202612281258 (complete, merged into master; branch feature/00029-fix-tombstone-candidates-in-nested-commands)
- [x] 00017-add-fix-findings-apply-layer-v1 (2 cycles, full lane; 4010 passed, 1 skipped; 1 item deferred: a non-ASCII undo test is likely to fail on Linux CI, check before push or PR)
- 00017 delivered (bounded reads and scan helpers in `tombstones.py`; manifest parser, classifier and schema document; path, frontmatter and journal helpers; `--plan` with every by-hand check; `--apply` with the locked journal; `--undo`; `tombstones.py --manifest`; fix-findings SKILL.md and README)

### Batch 202612281027 (in progress; master)
- [x] 00038-correct-release-notes-before-release-v1 (1 cycle, full lane, design skip; 3332 passed; nothing deferred)
- [x] 00039-use-real-window-and-one-budget-v1 (1 cycle, full lane, design skip; 3781 passed at 63135f8; nothing deferred): real window via `lib/context_window.py`, listing budget via `lib/skill_listing.py`, shared `BOOT_PREFIX_BUDGET` in `lib/tokens.py`
- hold: 00040-count-files-claude-code-loads-v1 (stalled, sub_skill_fail: design failed twice; 1 open blocker with its proposed fix in designs/00040-...-design-failed.md; 00043 to 00050 wait for it)
- hold: 00041-share-one-hook-command-reader-v1 (stalled, cap_regression after 2 review cycles; 7 high findings open, its commits are on master; how to resume: `plans/next-master.md`)
- [ ] backlog: 00042 to 00050 (from the product checks of 2026-12-27; order in `plans/next-master.md`)
- hold: 00010 (re-elicit)

Observations: the codex probe was unhealthy (nested sandbox). Two changelog faults that 0.2.2 disproves are a manual step in `plans/next-master.md`.

### Batch 202612272124 (complete; 1 done, drained; worktree `feature/00033-close-frontmatter-confinement-gaps`)
- [x] 00018-fix-audit-accuracy-and-add-dimensions-v1 (2 cycles, full lane; 3331 passed at 88c78dd; nothing deferred)

Observations: single-voice findings of both review cycles were discarded, some reproduced; reasons are in the 00018 ledger in reviews/. 00017 (design failed) stays in hold/.

### Batch 202612271910 (complete; 2 done, drained; worktree `feature/00033-close-frontmatter-confinement-gaps`)
- [x] 00033-close-frontmatter-confinement-gaps-v1 (1 cycle, full lane, no critical/high): three HIGH review-2 findings of PRD 00026 in `lib/frontmatter.py` and `validate_skill.py`
- hold: 00018-fix-audit-accuracy-and-add-dimensions-v1 (stalled, plan_expansion: its PRD tree omits CHANGELOG.md and six newer skills' SKILL.md; reviewed design is reusable; 00017 still waits for 00029)
- [x] 00020-fix-false-sessions-context-authoring-signals-v1 (1 cycle, full lane; design reused)
- backlog: 00017 (waits for 00029 in done/)
- Observations: `dev/bin/release-checks` prints no PASS/FAIL line; Carl was unavailable (`gemini-3.8-flash` not on copilot)
- `dist/claude-checkup/` is regenerated only by `dev/bin/release-build`; no test compares its bytes with the committed sources, and PRD 00033 does not list it
### Batch 202612271909 (branch feature/00029-fix-tombstone-candidates-in-nested-commands)
- [x] 00029-fix-tombstone-candidates-in-nested-commands-v1 (1 cycle, fast-track; 2834 passed; nothing deferred)
- [ ] 00017-add-fix-findings-apply-layer-v1: stalled in this batch (design failed twice), then split on 2026-12-28 and moved back to backlog/. It now only moves files into the trash root and back; the loop reuses designs/00017-add-fix-findings-apply-layer-v1-design.md. Settings edits are 00059 in hold/ (start when an audit emits a `permissions.allow` action)
- [ ] 00018, 00020: in this worktree's backlog
- `dist/claude-checkup/` is a committed built payload (`dev/bin/build-payload`); a source change under `skills/` or `lib/` must be rebuilt into it

Observations: the gemini review lane did not report (copilot rejects model gemini-3.8-flash).
### Batch 202612271909 (complete; 1 done, drained; this worktree, branch feature/00031-keep-shell-commands-out-of-reference-pointers)
- [x] 00031-keep-shell-commands-out-of-reference-pointers-v1 (1 cycle, fast-track; 1 medium finding deferred)
- [ ] backlog: 00017, 00018 and 00020; preconditions unmet in this worktree

Observations: not merged into master and not pushed at batch end. PRD 00016 stays in hold/ until this branch is on master.

### Batch 202612271510 (complete; 1 done, drained)
- [x] 00021-exclude-dev-files-from-plugin-payload-v1 (2 cycles; 1 high finding deferred to hold stub 00037)
- [ ] 00029, 00031, 00033: in prds/wip of their own worktrees
- [ ] backlog: 00017 (after 00029), 00018 and 00020 (after 00033); none eligible

Observations: before the claude-plugins marketplace switch, `validate-versions.mjs` there must accept `git-subdir` with `path` (stub 00037). `mint-stubs` does not see PRD numbers in other worktrees or in history.

### Batch 202612251821 (complete; 7 done, 4 stalled; the hold and backlog lines below show the state at batch end)
- [x] 00023-fix-python-39-crash-and-false-mcp-disconnects-v1 (1 cycle, fast-track)
- [x] 00001-add-safe-delete-remediation-to-claude-checkup-v1 (2 cycles, full lane; 3 medium findings deferred)
- [x] 00003-make-audits-fail-loud-on-unreadable-inputs-v1 (2 cycles, full lane; 2 high findings deferred to hold stubs 00027, 00028)
- [x] 00009-fix-false-audit-signals-v1 (1 cycle, full lane; reviewed design reused)
- [x] 00011-add-audit-spend-skill-v1 (2 cycles, full lane)
- [x] 00012-add-audit-frictions-skill-v1 (2 cycles, full lane)
- [x] 00014-add-audit-native-parity-skill-v1 (2 cycles, full lane; no live audit-claude-config run)
- hold: 00015-add-audit-tombstones-skill-v1 (stalled at review cycle 2, cap_regression, 1 high open; code is on master)
- hold: 00016-add-audit-references-skill-v1 (stalled at review cycle 2, cap_regression, R1 abe05d4; stubs 00031, 00032; code is on master)
- hold: 00021-exclude-dev-files-from-plugin-payload-v1 (stalled, sub_skill_fail: warden refused chmod and the first release-build run; builder is on master, wiring is on branch feature/payload-release-wiring; no PRD-level review ran; see the resume note in the PRD)
- hold: 00026-confine-unreadable-frontmatter-values-v1 (stalled at review cycle 2, cap_regression, 3 high open; stubs 00033 to 00036; code is on master; 00008 stays in hold/ until 00026 is done)
- [ ] backlog: 00017 (waits for 00015), 00018 and 00020 (wait for 00026); none is eligible, so the batch drained

Observations: the 3.9 CI leg has not run yet (push pending). `render report` needs an `issue` field on every deferred record. 00005 custody can now be resolved (attended only). The codex probe was unhealthy (nested sandbox).

### Backlog state 2026-12-27 (attended unblock; no product code changed on master)
- Open work is in `docs/dev/project-management/plans/next-master.md`.
- Run order of the loop: 00021, 00029, 00031, 00033, then 00017 (opens after 00029), 00018 and 00020 (open after 00033). Checked with autopilot's own selection, lane and plan-expansion rules, and with the create-prd grounding gate.
- 00021: Phase 1 is complete on branch `feature/payload-release-wiring` (e7b63f7): master is merged in, `dev/bin/release-build` has mode 755, `dist/claude-checkup/` is built and committed, and the whole suite passes there on Python 3.9 (2825 passed). One task is open: merge the branch (see the resume note in the PRD). The approval request 0c5e70a6aea8cf98c7bcf257585606e9 is obsolete: do not approve it.
- 00029, 00031, 00033: fix PRDs, promoted from the triage stubs 00029 to 00036 (they own all eight ledger keys). They close the HIGH review findings that stopped 00015, 00016 and 00026. Each fix and each regression test was proven in a throwaway worktree on Python 3.9: 2863 passed with the fixes, and 41 of the new test cases fail without them.
- Not in 00033: a frontmatter line that starts with a tab still makes the whole block unreadable (MEDIUM; the validator prints a warning; three tests of 00026 pin it). Accepted limit.
- Closed without a PRD: stubs 00027 and 00028 (in `done/`, each with a closing note).
- done: 00005 (the user accepted its custody on 2026-12-27; PRD 00023 fixed its findings).
- hold: 00015, 00016, 00026 and 00008 (their code is on master; they move to done/ after their fix PRDs, plan step 4), 00010 (re-elicit, plan step 5).
- Python floor: 3.9 (PRD 00023). The whole suite passes on 3.9 on master (2820 passed on 2026-12-27). CI is green on 3.9, 3.10 and 3.14 since the push of 2026-12-27 (run 52120336293). The 3.9 job runs on ubuntu-24.04, because setup-python has no 3.9 build for Ubuntu 26.04.
- Not done: no review dispatch ran on the hand-repaired designs of 00018 and 00020.
- Open items outside this repo (reported to the user, nothing filed):
  - create-prd and the autopilot plan-expansion gate: a `feat` or `fix` PRD must list `CHANGELOG.md` in its tree, or the repo root counts as an unlisted module and one more unlisted file stalls the PRD. Six PRDs stalled on it.
  - design-solution: a blocker that the reviewer finds at dispatch 3 fails the design, because no dispatch is left to confirm the fix. Five PRDs stalled on it, each with the fix already named.

### Batch 202612241520 (complete; the hold lines below show the state at batch end)
- [x] 00004-fix-permission-classifier-fail-open-v1 (1 cycle) - audit-config classifier: unrecognized grants -> INFO, bare tools -> CRITICAL, rm/dd/shred -> HIGH; KNOWN_KEYS refresh, unknown key -> INFO
- [x] 00006-route-audit-sessions-through-lib-v1 (1 cycle) - audit-sessions on `lib/`, plugin-skill inventory from the plugin cache, honors `CLAUDE_CONFIG_DIR`, tolerates a malformed plugin manifest
- [x] 00007-add-ci-pytest-workflow-v1 (1 cycle) - `.github/workflows/test.yml`, plain pytest on 3.10 and 3.14; not yet proven on GitHub (user push pending)
- [x] 00013-add-audit-prefix-skill-v1 (2 cycles) - new `audit-prefix` skill; runs on its own (not in the orchestrator, its probe costs an API call); concurrent-session probe race deferred
- hold: 00014 (stalled, plan_expansion: README.md, CHANGELOG.md, scripts/conftest.py are outside its PRD tree; design doc is reviewed and reusable)
- hold: 00015 (stalled, sub_skill_fail: design failed twice; draft kept in designs/00015-...-design-failed.md with 2 open matching blockers)
- hold: 00016 (stalled, sub_skill_fail: design failed twice; drafts in designs/00016-...-design-failed*.md, 3 open blockers with fixes listed)
- hold: 00017 (stalled, clarification: prerequisite PRD 00001 is not done; finish 00001, then move back to backlog/)
- hold: 00018 (stalled, sub_skill_fail: design failed twice; draft in designs/00018-...-design-failed.md with 1 open blocker and its proposed fix)
- [x] 00019-fix-false-config-audit-signals-v1 (1 cycle) - unused Bash grants judged from warden's audit log (needs `auditAllowDecisions: true` for a LOW verdict), deny lists merged across settings levels; the allow-row gate is deferred for your call
- hold: 00020 (stalled, sub_skill_fail: design failed twice; draft in designs/00020-...-design-failed.md with 1 open blocker and its proposed fix)
- hold: 00021 (stalled, sub_skill_fail: design failed twice; draft in designs/00021-...-design-failed.md with 1 open blocker and its proposed fix)
- [x] 00022-add-mcp-connector-justification-rubric-v1 (1 cycle) - `audit-mcp-health` judges each server keep/replace/drop (new Step 6); unchanged Step 5 wording can contradict those verdicts (discarded review findings, see its audit file)
- hold: 00001 (safe-delete remediation; PRD 00017 reuses its contract), 00003, 00005 (cap_critical, custody pending), 00008 (cap_regression, 4 open high findings in lib/frontmatter.py), 00009 (stalled, plan_expansion), 00010, 00011 (stalled, plan_expansion), 00012 (stalled, plan_expansion), 00023-00030 (triage)

Observations: `_find_line` in checks_permissions.py starts at the first `allow` key in the file, not necessarily `permissions.allow` (LOW, left open).

### Batch 202606091341 (complete)
- [x] 00001-audit-sessions-analyze-reliability-v1 (2 cycles) — 3 analyze.py defects fixed; doubt-review added 3 more fixes (escape-aware quote masking, evidence schema conformance, de-slop)
- [x] 00002-audit-accuracy-output-polish-v1 (2 cycles) — four LOW-severity accuracy/output fixes: R4 rule-audit severity scale (audit-authoring/SKILL.md), R5 path-boundary-aware SENSITIVE_PATHS (audit-config/checks_permissions.py, TDD), R6 restored secondary trigger phrases (audit-filesystem/SKILL.md, 235 chars), R7 unclosed-fence over-count (audit-context/audit_context.py, TDD). Doubt-review: 0 FIX/VERIFY, 2 KNOWN (R5 mid-path `/etc` over-flag + tilde/colon scope gaps, both by-design). Full suite 106 passed.

Observations: codex was usage-limited at Phase 8 (exit 4) for PRD 00002 — doubt-review fell back to Claude per the documented fallback path; rubric R1-R5 all pass, coverage gate green. R5's whole-entry boundary scan trades a rare mid-path `/etc` false-positive (over-flag, safe for a security audit) for the required Bash-grant embedding case (`Bash(cat ~/.ssh/id_rsa:*)`); this is by-design and surfaced as KNOWN. Pre-existing ruff debt (S101/SLF001/COM812 etc.) across the audit-sessions scripts remains untouched per surgical-changes; project does not gate on ruff.

## Related context

- Repo: only the wip PRD 00039 itself matched (`prds/wip/00039-...:19-50 — 0.032`); no other prior work.
- Portfolio: not queried.
- Topic: "context audit window model and listing budget". Index partly stale (memory stale=18, prd stale=5 dead=899, code stale=188 dead=718; 2026-12-28).

## GitHub State

- 0 open issues, 0 open PRs, no GitHub releases. `test` and CodeQL are green on master (2026-12-27). The failed `test` run 52119141509 was fixed by the next push.

## Project Health

- Clean tree, green. Small focused codebase. Test coverage ~93% per PRD success criteria.
