# Backlog review - claude-checkup - 2026-12-10

Verdict: GO (2026-12-11 closing pass: 0 of 35 Blocking open; `ground_prd.py` 0 blocking rows; `check_links.py` 0 rows under backlog/; lenses A and C re-ran on the six PRDs rewritten by the decision walk and their 7 Blocking findings are fixed; 20 of 20 backlog PRDs READY; 00010 on HOLD)

Update 2026-12-10: the decision walk (end of this report) did steps 2-5 of the path below. Step 1 is partly done: commit bd5325c started tracking `docs/`; the eight dirty tracked files belong to the user and stay uncommitted. Step 6 is left for the older grounding rows.

Update 2026-12-24: step 1 is done. The eight files are committed: `b9fea81` moves the report root to `docs/dev/project-management/`, `bc7f9f9` holds the formatter-only changes. `1e53db5` tracks the capsule and the keepers. The suite passed before the commits (108 tests).

Mode: report-only. Steps 8-9 did not run. No PRD was edited, moved or committed.

Minimal path to GO, in order:

1. Commit or stash the dirty work tree and commit `docs/` (see Gaps, item 1).
2. Move 00010 to `hold/` (stale, cross-repo, 322 lines).
3. Reshape 00009 and 00018 (overlap with 00004, 00005, 00008 and with each other).
4. Decide the three cross-PRD contracts: trash and undo journal (00001, 00009, 00017), `lib/frontmatter.py` (00006, 00008), `validate_skill.py` ownership (00008, 00009, 00018).
5. Take the attended steps out of 00002, 00007, 00013 (live MCP run, GitHub push and watch, nested `claude -p`).
6. Apply the in-place text fixes below, then re-run `ground_prd.py` and `check_links.py`.

## Map

Map after the closing pass (2026-12-11). READY = no blocking `ground_prd.py` or backlog `check_links.py` row and no open Blocking finding. Lenses A and C re-ran on 00009, 00018, 00019, 00020, 00021, 00022 (the PRDs the decision walk rewrote); the other PRDs keep the lens results of the 2026-12-10 run and its fix pass.

| # | PRD | template | lines | subsystems | depends on | verdict |
|---|-----|----------|-------|------------|------------|---------|
| 00001 | add-safe-delete-remediation | standard | 119 | reference/conventions.md, audit-filesystem + audit-config SKILL.md (prose only) | none; the one trash and undo contract for 00009 and 00017 | READY |
| 00003 | make-audits-fail-loud | standard | 163 | conventions.md, audit-config, audit-sessions, audit-context scripts | none; same files as 00005, 00006 | READY |
| 00004 | fix-permission-classifier-fail-open | standard | 131 | audit-config scripts | none; only owner of the settings-key list | READY |
| 00005 | audit-mcp-servers-where-they-live | standard | 127 | audit-config scripts, audit-mcp-health SKILL.md Step 1 and Step 3 | 00003 contract (soft) | READY |
| 00006 | route-audit-sessions-through-lib | standard | 147 | lib/, audit-sessions scripts | none; creates lib/frontmatter.py `fields()` | READY |
| 00007 | add-ci-pytest-workflow | standard | 90 | .github/workflows | none; push and red check are a hand-off | READY |
| 00008 | test-and-slim-validate-skill | standard | 126 | lib/frontmatter.py `typed_fields()`, audit-authoring scripts | 00006 (prerequisite), 00007 (CI line) | READY |
| 00009 | fix-false-audit-signals (part a) | standard | 132 | lib/claude_paths.py, audit-filesystem scripts | 00001 (prerequisite) | READY |
| 00011 | add-audit-spend-skill | standard | 133 | new skill | 00003 contract | READY |
| 00012 | add-audit-frictions-skill | standard | 139 | new skill | 00003, 00006, 00011 (premise) | READY |
| 00013 | add-audit-prefix-skill | standard | 134 | new skill, `claude -p` subprocess (mocked) | 00003, 00011 (premise) | READY |
| 00014 | add-audit-native-parity-skill | standard | 173 | new skill, orchestrator SKILL.md | names 00015, 00017 (higher) | READY |
| 00015 | add-audit-tombstones-skill | standard | 155 | new skill, orchestrator SKILL.md | names 00017 (higher) | READY |
| 00016 | add-audit-references-skill | standard | 155 | new skill, audit-config SKILL.md | names 00017 (higher); home PRD 00081 (done) | READY |
| 00017 | add-fix-findings-apply-layer | standard | 181 | new skill, reference/, audit-tombstones | 00001 (prerequisite), 00015 | READY |
| 00018 | fix-audit-accuracy-and-add-dimensions (audit-authoring) | standard | 158 | five SKILL.md files, audit-authoring scripts | 00008 (prerequisite); after 00001, 00005, 00020 | READY |
| 00019 | fix-false-config-audit-signals (00009 part b) | standard | 113 | audit-config scripts | 00004 (prerequisite) | READY |
| 00020 | fix-false-sessions-context-authoring-signals (00009 part c + 00018 R8c) | standard | 150 | audit-sessions, audit-context, audit-authoring | 00003, 00006, 00008 (prerequisites) | READY |
| 00021 | exclude-dev-files-from-plugin-payload (00018 R9) | standard | 116 | dev/bin, dist/, self-ref marketplace.json | none; hand-off in claude-plugins | READY |
| 00022 | add-mcp-connector-justification-rubric (was 00002) | standard | 105 | audit-mcp-health SKILL.md (prose only) | after 00005 | READY |
| hold/00010 | add-audit-routing-skill | standard + Open Questions | 322 | new skill, store outside repo, orchestrator, other repos | home-repo PRDs 00059, 00065 to 00070 (not in this repo) | HOLD |

Frontmatter today: 00011, 00012, 00013 carry `design: skip`. No PRD carries `default_model` or `model_tier_rationale`.

## Findings

### Blocking

Step 1 mechanical gates

- [00003, 00004, 00005, 00006, 00007, 00008, 00009] Grounding gate: `ground_prd.py` exits 1 with `missing` rows (00003: 9, 00004: 2, 00005: 3, 00006: 13, 00007: 1, 00008: 5, 00009: 1). Cause in all but one row: citations use a bare file name (`audit_config.py:27-33`, `parser.py:313-314`) so the script cannot resolve them. Manual check: the cited ranges in `audit_config.py`, `checks_permissions.py`, `checks_settings.py`, `checks_security.py`, `checks_hooks.py`, `analyze.py`, `claude_paths.py`, `audit_context.py`, `validate_skill.py`, `audit-mcp-health/SKILL.md` are still correct. The `parser.py` ranges are stale: `_parse_ts` is at 162 (PRD 00006 says 147-155), `_FRONTMATTER_RE` at 325 (says 306), the `plugins/installed` glob at 333 (says 313-314), the unreadable-session `return None` at 314-315 (PRD 00003 says 295-296). 00009 line 62 `lib/claude_paths.py:155` is correct for `warden_audit` but the line's backticked symbols are not on it. -> fails as: wrong-TDD lock-in, or stall on a dangling citation. Fix: write every citation repo-relative (`skills/audit-config/scripts/audit_config.py:27-33`); correct the four `parser.py` ranges; in 00009 line 62 cite `lib/claude_paths.py:151-156` and `checks_permissions.py:171-179` separately.
- [00002, 00003, 00004, 00005, 00006, 00008, 00009, 00011, 00012, 00014, 00015, 00017] Grounding gate: `unresolved` symbol rows (00002: 12, 00003: 2, 00004: 16, 00005: 2, 00006: 5, 00008: 1, 00009: 14, 00011: 2, 00012: 2, 00014: 3, 00015: 4, 00017: 2). Real new symbols with no `New symbols:` line: `sessions_unparseable` (00003), `iter_mcp_sources`, `check_settings_env` (00005), `parse_iso`, `iter_jsonl_numbered` (00006), `string_presence_is_not_evidence` (00012). The rest are literal values the script reads as symbols (settings keys, `keep`, `shred`, `narrowing`, `decided_on`, server names). -> fails as: wrong-TDD lock-in. Fix: add a `New symbols:` line to the Module block that creates each new symbol; list new settings keys, enum values and register fields on the same line of the module that introduces them.
- [00009, 00010, 00011, 00012, 00018] Citation check: `check_links.py` reports dangling Source citations under `~/.claude/dev/local/` (that tree no longer exists). 00009 lines 3, 6, 7, 9; 00010 line 3; 00011 line 8; 00012 line 8; 00018 line 7 and "Notes". Verified today: `2026-07-10.md`, `2026-08-02.md` and `2026-07-14-cost-speed-quality-triage.md` exist under `~/.claude/docs/dev/project-management/audit-results/`. Not found: `discovery/00064-deepen-model-escalation.md`; not checked: `2026-07-19.md`, `2026-08-09.md`, the inbox file, the 2026-07-19 authoring report. -> fails as: stall (implementor premise check on a dangling pointer). Fix: repoint each line to `~/.claude/docs/dev/project-management/audit-results/<file>`, or add `link-ok:` on a line whose target is gone for good.
- Not findings (forward references to runtime outputs the PRD creates): 00001 `~/.claude/_checkup_trash/`, `~/.claude/checkup-undo-log.md`; 00011 line 56 and 00013 line 50 are covered by the output-path finding below; references to home-repo PRD numbers (00059, 00065-00070, 00075-00079, 00081, 00113) are listed under skipped as unverified.

00001

- [00001] B/C contracts, "Feature: Undo journal" and Phase 0 task: Acceptance says "the boundary names the trash path, the journal path, and the line format", but the PRD gives no line format ("timestamp, item, what changed, exact undo command" only) and no settings-backup location. PRD 00017 builds an undo record on the same ground. -> fails as: wrong-TDD lock-in (invented contract that another PRD consumes). Fix: add the exact journal line (for example `- <ISO-8601 UTC> | <kind> | <source> -> <destination> | undo: <command>`) and the backup path to the Undo journal feature.
- [00001] E collision with 00009 and 00017: 00001 reserves `rm -rf` for "regenerable caches or an explicit user request"; 00009 defect 10 keeps "falling back to `rm -rf`" for orphan project configs; 00017 defines "a dated trash dir (reusing the purge-devlocal trash-first convention)" and "an undo record" with no path. Three end shapes for one problem. -> fails as: goal reversal (00009 and 00017 undo the single contract 00001 sets). Fix: make 00001's `~/.claude/_checkup_trash/<date>/` and `~/.claude/checkup-undo-log.md` the only contract; point 00009 defect 10 and 00017 "Trash-first apply" at it.

00002

- [00002] B, Phase 1 task "Run the rubric against the user's current servers": needs the live MCP configuration and a model-led skill run, names no output file, and its Exit Criteria is "A worked example report exists". -> fails as: unattended hang, then rework thrash (no artifact to check). Fix: delete Phase 1 and the Core Layer; replace with a worked example table inside `skills/audit-mcp-health/SKILL.md`, Acceptance `rg -n "replace" skills/audit-mcp-health/SKILL.md` shows the three verdict rows.
- [00002] C one value per name: Success Metrics say `keep` / `replace-with-CLI-or-skill` / `drop`; the task and Test Strategy say `keep`/`replace`/`drop`. -> fails as: wrong-TDD lock-in. Fix: use `keep` / `replace` / `drop` everywhere.

00004

- [00004] B, Phase 1 Exit Criteria: "running the audit against the reference machine's real settings produces no unknown-key noise and reports any bare grant". This needs the user's live `~/.claude/settings.json` and a judgment of "noise". Success Metrics and Test Strategy say "the four live keys" while the task lists ten. -> fails as: rework thrash. Fix: Exit Criteria becomes "the tests named in this phase pass"; replace "the four live keys" with "the ten keys of the Phase 1 task" in Success Metrics, the feature Outputs and Test Strategy.

00006 and 00008

- [00006, 00008] E contract conflict on `lib/frontmatter.py`: 00006 defines `fields(text) -> dict[str, str]` "(or equivalent)" for `name`/`description`. 00008 needs block scalars, booleans, one-level lists and a "too complex" signal, says "one contract stated in both" and "the second extends its tests only". The two contracts differ, and 00006 always runs first. -> fails as: wrong-TDD lock-in (00008's test author extends tests for behavior the 00006 file does not have). Fix: 00006: delete "(or equivalent)" and the "whichever lands first" risk line. 00008: delete every "create it here / reuse if landed" branch; the Phase 1 task becomes "Extend `lib/frontmatter.py` (created by PRD 00006) with ..." and names the new function and its return shape.
- [00006] B, "Feature: Numbered JSONL iteration": "the helper raises or signals rather than swallowing at file level; design doc fixes the exact shape". Two readings of a contract that PRD 00003 also depends on. -> fails as: wrong-TDD lock-in. Fix: state one shape, for example "`iter_jsonl_numbered` raises `OSError`/`UnicodeDecodeError` to the caller; `parse_session` catches both and returns `None`".
- [00008] E/H collision with 00018 R6 and 00009 defect 9: 00008 makes `validate_skill.py` stdlib-only and split. 00018 R6 re-vendors it from the canonical create-skill copy (verified: that copy has `import yaml` at line 17 and already carries the `^TODO:` fix) and adds a vendor-sync release check. 00009 adds its own TODO-scan fix. After 00008, R6 reverts the rewrite and the sync check can never pass. -> fails as: goal reversal. Fix: decide the owner of the file. Recommended: keep 00008, drop 00018 R6, keep 00009's TODO task (it runs after the split).

00007

- [00007] B, Phase 1 "Push and watch the first run", "On a throwaway branch, break one assertion, push, observe the red check, then delete the branch"; Phase 0 Exit Criteria "Workflow file merged to master". Needs GitHub network access, a wait on Actions, a remote branch delete, and a link "in the PRD completion notes". -> fails as: unattended hang. Fix: keep Phase 0 only with Acceptance "`.github/workflows/test.yml` parses and its steps list contains `pytest`"; move the green/red proof to a hand-off step for the user, or HOLD the PRD for an attended run.
- [00007] D/E stale count: "Green path: ... `107 passed`". The suite has 108 tests today, and 00003-00006 run first and add more. -> fails as: rework thrash (create-prd Metric rule). Fix: delete the count; write "all tests pass, none skipped".

00009

- [00009] A structure: no `## Structural Decomposition` (no Repository Structure tree, no Module block), no `## Dependency Graph`, phases have no **Goal**, Test Strategy has no `### Critical Scenarios`. Five `#### Feature:` blocks, ten tasks: the deny-list, context-window, trigger-test, TODO-scan and archive-fix tasks have no feature. -> fails as: coverage-gate block (reviewers key on feature headings that do not exist for half the work). Fix: reshape (see Reshapes), each part on `assets/standard.md` with one feature per task group.
- [00009] E duplicate and contradiction with 00004: "Feature: Versioned known-keys list" and its task repeat 00004 Phase 1. 00004 keeps the "typo" hint ("unknown settings key (typo, or newer than this audit?)"); 00009 demands "never 'typo?'" and a list-reviewed date. 00004 adds `skipAutoPermissionPrompt` to `KNOWN_KEYS`; 00009 calls it "genuinely dead". 00009 also names `audit_config.py`; the code is in `checks_settings.py`. -> fails as: goal reversal (00009 rewrites what 00004 just shipped). Fix: delete the feature and task from 00009; if the dated-list wording is wanted, move it into 00004.
- [00009] B contract, "Feature: Transcript-mtime dormancy probe": the feature says dormancy "derives from the newest `*.jsonl` mtime"; the root-cause note says "take `max(index_stamps + jsonl_mtimes)`"; the task names `audit_filesystem.py` while the function is `last_session_date` in `lib/claude_paths.py:134-148`. -> fails as: wrong-TDD lock-in. Fix: one expression (`max` of index stamps and jsonl mtimes) and the real location in feature and task.
- [00009] B, Phase 1 Exit Criteria: "a rerun of the full audit on this machine produces none of the five false-signal classes". It needs a model-led audit of the live machine, and the PRD lists ten classes. -> fails as: rework thrash. Fix: replace with "the tests named in this phase pass".

00010

- [00010] A/B placeholders and deferred decisions: `<plugin data home>/routing/`, `<orchestrator registration>`, "JSONL or the repo's established storage convention; located at implementation time, created if none exists", "locate its registration mechanism at implementation time", and the `## Open Questions` entry on ntfy "settled in design". -> fails as: wrong-TDD lock-in (planner guesses paths and store format) and unattended hang (open question).
- [00010] D grounding: every input path is from the retired layout (`dev/local/autopilot/loop-metrics.jsonl`, `dev/local/reviews/`, `dev/local/prds/done/`); `~/.claude/dev/local` does not exist today. The format references it must re-read (`run-autopilot/references/*.md`) and the PRDs it tracks (00059, 00065-00070) live in other repos. The Phase 2 task "run live once" sweeps `gita ls` repos and writes a store outside this repo, which the unattended write fence denies. -> fails as: stall. Fix: HOLD; re-elicit against the current layout before it returns.
- [00010] F size: 322 lines, three capabilities, tree rooted at `claude-checkup/` (see the tree finding under 00014-00017). -> fails as: stall. Fix: split after re-elicitation (parser, store + baseline, report + wiring).

00011, 00012, 00013

- [00011, 00013] D/B output paths: 00011 "Outputs: `~/.claude/dev/local/audit-results/audit-spend-<YYYY-MM-DD>.md`"; 00013 "history file `~/.claude/dev/local/audit-results/prefix-history.jsonl`". The `dev/local` convention is retired; this repo's own pending change moves the orchestrator report to `docs/dev/project-management/audit-results/`. -> fails as: wrong-TDD lock-in (tests pin a retired path). Fix: 00011 writes to `docs/dev/project-management/audit-results/audit-spend-<YYYY-MM-DD>.md` under the working directory, like the orchestrator; 00013 needs a decision (history is machine data, so a path under `~/.local/state/` or the config dir).
- [00011] B, Phase 0 Exit Criteria: "a live run on this machine completes < 60s and its numbers are sane against the 2026-07-14 report's order of magnitude". "Sane" is not checkable and the cited report path is dangling. -> fails as: rework thrash. Fix: "pytest for `test_audit_spend.py` green"; move the 60-second budget to a named test on a fixture.
- [00012] B, Phase 0 Exit Criteria: "live run reproduces the 2026-07-14 classes (prefer_tools blocks, state.json contention) on this machine's history". The default window is 30 days and the history is five months old. -> fails as: rework thrash (criterion cannot be met). Fix: delete the clause; the fixture tests already pin both classes.
- [00013] B credentials, Phase 1 "Wire the real `claude -p` probe ... one live run on this machine ... output pasted in the task report": a nested `claude -p` from a Bash tool shell has no `CLAUDE_CODE_OAUTH_TOKEN` and falls back to the Keychain login (rules/claude-environment.md). -> fails as: unattended hang. Fix: Acceptance becomes a test with the subprocess mocked that asserts the command line, cwd and 120 s timeout; move the live run to a hand-off step.
- [00013] C severity enum: "probe failure ... is a loud ERROR finding" and "probe times out → ERROR finding, non-zero exit". `lib/findings.py:12` allows only CRITICAL, HIGH, MEDIUM, LOW, INFO, and `reference/conventions.md` says a non-zero exit means the skill reports FAIL with stderr, with no findings. -> fails as: wrong-TDD lock-in. Fix: "probe failure: message on stderr, exit 1, no history row, no findings JSON".

00014, 00015, 00016, 00017

- [00010, 00014, 00015, 00016, 00017] C path rule, `### Repository Structure`: the tree starts with a `claude-checkup/` root line, so every listed path reads as `claude-checkup/skills/...`. The plan-expansion gate (`run-autopilot/cli/policy.py`, `_tree_entries`) compares planned files to the tree and stalls at 2 or more unlisted directories. Each of these PRDs plans files in 2 to 4 directories. (Code read to line 152; path normalization after that not traced.) -> fails as: stall. Fix: delete the `claude-checkup/` line and outdent the tree; list each test file (`test_parity_report.py`, `test_tombstones.py`, `test_references.py`, `test_fix_findings.py`); in 00017 replace `skills/{audit-tombstones,audit-references,audit-config}/` with `skills/audit-tombstones/scripts/tombstones.py`.
- [00014, 00015] H stdlib rule: both add a `.yaml` register (`references/parity-register.yaml`, `references/tombstones.yaml`) read by a script. The repo is stdlib-only apart from the PyYAML import that 00008 removes ("the direction is removal"). -> fails as: goal reversal. Fix: use JSON registers (`parity-register.json`, `tombstones.json`), or state that the script uses `lib/frontmatter.py` and limit the register to its subset.
- [00014] B contract: "a list of live bespoke components not in it" has no rule for what counts as a bespoke component; "the settings JSON schema" has no source; "a changelog delta since the last run" has no source and no place where "last run" is stored; the PRD says "six" overlaps and lists five. -> fails as: wrong-TDD lock-in (invented predicate). Fix: name the enumeration rule (for example: each hook `command` script in settings.json plus each file in the workflows directory), drop the changelog delta or name its file, and list the six register entries.
- [00015] B contract, "Feature: Register parse": "`references/tombstones.yaml` (or a per-machine path)". A register inside the plugin is replaced on each plugin update and holds one machine's data; the alternative path is not named. -> fails as: wrong-TDD lock-in. Fix: name one path outside the plugin (for example `<config dir>/checkup/tombstones.json`) and ship only an example file.
- [00015, 00016] E order: "each survivor line names the fix-findings action that would clear it (00017)" and "each finding names the fix-findings remedy (00017)". The action names are defined by 00017, which runs later. -> fails as: order break. Fix: delete both clauses; 00017 Phase 2 adds the emitter. Or inline the four action names from 00017.
- [00017] B contract: the manifest carries `classification` as a field and the classifier also computes it (which one wins is not stated); "trash-first (nothing hard-deleted)" sits beside actions named `delete-file` and `git-rm`; the trash dir and the undo record have no path or format; "purge-devlocal" and `--empty-trash-days` name a skill that no longer exists under that name (`purge-devtmp` is installed). -> fails as: wrong-TDD lock-in. Fix: `classification` is always computed and a manifest value is ignored; define each action as a move to 00001's trash path; use 00001's journal; delete the purge-devlocal references.

00018

- [00018] A structure: not on any create-prd template. No Functional or Structural Decomposition, no Dependency Graph, no phases, no task lines, no per-task Acceptance; the title carries the number. R1 offers two designs ("use `../../reference/conventions.md` ... or move the file under each skill"). -> fails as: wrong-TDD lock-in (the planner derives tasks and acceptance from nine requirement bullets). Fix: reshape on `assets/standard.md` (see Reshapes).
- [00018] E, R5: "audit-config vs audit-claude-config descriptions get disjoint trigger sets (orchestrator: "full audit"/"health check" only ...)". PRD 00009 defect 8 says the fix shipped in `60f177e` and "do NOT re-edit the description"; the shipped description still lists "audit claude config", so R5 as written forces a re-edit. -> fails as: goal reversal. Fix: delete R5.
- [00018] E, R3 and R2: R3 repeats 00005 ("Feature: Step 1 source list"); R2's `audit-mcp-health:46` rewrite depends on 00009's usage-source decision. -> fails as: rework thrash (two PRDs rewrite the same lines with different wording). Fix: delete R3; move the R2 line-46 edit into 00005 Phase 1.
- [00018] B, Acceptance: "Running audit-authoring end-to-end on the buvis home setup produces zero failed Reads and zero false-positive validator WARNs". A model-led audit of the live home setup, judged by eye. -> fails as: unattended hang. Fix: per-requirement tests on fixtures.

### Non-blocking

- [all] A frontmatter: no PRD carries `default_model` or `model_tier_rationale` (create-prd step 5.6 decides it for every PRD). See Frontmatter tuning.
- [00001] C mapping: one Module block (conventions) for three files; the tree holds a non-file line "`lib/ └── (optional) trash + journal helper`"; task lines name "`audit-filesystem` Step 4", not `skills/audit-filesystem/SKILL.md`. Fix: add a Module block for the two SKILL.md files, delete the `lib/` line, use repo-relative paths.
- [00001] B: Test Strategy scenarios describe runtime behavior of prose skills with no test. Fix: turn each Acceptance into an `rg` assertion on the edited file.
- [00001] G: Risk "the trash becomes one more channel [audit-filesystem] covers" has no task. Fix: add the task or delete the claim.
- [00002] E: "the separate remediation skill (`00001`)" - 00001's Non-Goals say it adds no skill. `feedback_context_cap_for_cost` is a memory name from another repo. Fix: reword both.
- [00002] F: self-declared "Priority: LOW ... do this only after higher-value work" but holds number 2, and runs before 00005 on the same SKILL.md.
- [00003] C: Module blocks only for `audit_config` and conventions; four more scripts in the tree have none.
- [00003, 00006, 00008, 00009] Path rule: task lines use module names (`checks_hooks._scan_script`, `audit_filesystem.py`), not repo-relative paths. Full lane only, so the loop survives.
- [00004] B: "the design doc fixes the final set via the test table" (DESTRUCTIVE_BASH) while the task fixes it at `rm`, `dd`, `shred`. Fix: delete the design-doc clause.
- [00006] Metric rule: "107+ tests green", "the count rises from ~32 to ~77" on the reference machine. Fix: name the tests.
- [00008] D: "declared nowhere" is wrong - `README.md:74` lists PyYAML as a requirement, and the PRD has no task to remove that line. Fix: add `README.md` to the tree and a task.
- [00008] C: the last Phase 1 task ("Update the CI install line if PRD 00007's workflow landed with a PyYAML mention") can never fire (00007 pins `pip install pytest`) and names a file outside the tree. Fix: delete the CI half.
- [00008] B: "no function in the file exceeds 50 lines (checked in review)". Fix: a test that walks the AST.
- [00008] B: Phase 0 needs PyYAML in the interpreter that runs pytest. `release-checks` uses `uv run --with pytest`, which has no PyYAML; the mise python has PyYAML but no pytest. Fix: state the command (`uv run --with pytest --with pyyaml python -m pytest ...`).
- [00009] D: defect 2 retargets `_observed_tools`, but `telemetry_sources` in `lib/claude_paths.py:151-156` still counts the retired `instincts/projects.json`. Fix: add it to the task.
- [00009] B: "or probes tool availability if cheaply detectable" - an either/or design. Fix: keep the mapping only.
- [00011, 00013] E: both emit MEDIUM "boot prefix ... exceeds budget 50000" from different measurements. Fix: 00011 reports the number and leaves the budget finding to 00013.
- [00011, 00012, 00013] B: "Wire per the registration premise" - `.claude-plugin/plugin.json` lists no skills, so skills register from `skills/` and "wire" is empty. Fix: say so, or name the orchestrator and README edits.
- [00012] B: Phase 1 Acceptance is "create-skill validator passes" with no command. Fix: `python3 skills/audit-authoring/scripts/validate_skill.py skills/audit-frictions`.
- [00014, 00015, 00016] A: Phase 2 holds `- [ ] none` with no Acceptance; it counts as a PRD task line. Fix: replace the checkbox with "No tasks.".
- [00014, 00015, 00016] B: "running `audit-claude-config` includes a native-parity section", "Exit Criteria: Success Metrics all verifiably true". Fix: `rg -n "audit-native-parity" skills/audit-claude-config/SKILL.md` and named tests.
- [00014-00017] Changelog rule: none lists `CHANGELOG.md` in its tree or tasks (00011-00013 do).
- [00015] B: severity of a survivor is "LOUD" / "non-zero-severity". Fix: name one (HIGH).
- [00016] G: needs the configured-MCP-server list, including plugin manifests. 00005 builds exactly that (`iter_mcp_sources`) and defers the `lib/` move "when a second audit needs it". 00016 is the second. Fix: 00016 imports or promotes it.
- [00016] E: overlaps 00018 R8a (file paths inside skill bodies) and 00015 (settings-string survivors).
- [00017] D: tree puts the schema in `references/` at the repo root; the repo has `reference/`. Fix: `reference/fix-manifest-schema.md`.
- [00003, 00006] Citations to `parser.py` are stale by 15-20 lines (see the first Blocking finding); symbols are named, so planning survives.
- [meta] `meta/project-capsule.md` lists `00001-audit-sessions-analyze-reliability-v1` and `00002-audit-accuracy-output-polish-v1` as done. `done/` is empty and git has no PRD history, so the numbers 00001 and 00002 now name different work. On-disk numbers are unique.

### Questions

- [00001, 00017] Is 00017 the scripted form of 00001's contract? If yes, should 00001 shrink to the prose contract only and 00017 implement it, or should they merge?
- [00004] Risks: "flag in the design doc if a split (Read -> HIGH) is preferred". Is bare `Read` CRITICAL or HIGH? The answer belongs in the PRD.
- [00005] "an exists-but-unparseable file surfaces" - as which finding, at which severity, given that `iter_mcp_sources` yields only `(source_label, servers_dict)`?
- [00007] Are `actions/checkout@v6`, `actions/setup-python@v6` and Python 3.14 the current portfolio pins? Not checkable in this repo.
- [00010] Is the routing report still wanted in this plugin, now that autopilot lives in `agent-plugins` and the layout changed?
- [00010, 00014, 00015] These encode one machine's world (gita, qwen, pidash, `notify.py`, home PRD numbers) in a released plugin. Is that intended, or should the data live outside the plugin with only the mechanism shipped?
- [00011-00016] Which new skills join the `audit-claude-config` sweep? 00010, 00014, 00015 say yes; 00011, 00012, 00013, 00016 say nothing.
- [00013] Where does the prefix history live?
- [00015] How does an `artifacts` glob match a settings.json hook command string?
- [00018] R6: must the vendored validator track the create-skill copy at all once 00008 lands?

## Reshapes

- HOLD 00010. Reason: stale paths, cross-repo inputs, placeholders, 322 lines.
- Split 00009 by subsystem, known-keys part removed (00004 owns it): (a) `lib/` + audit-filesystem: dormancy, memory staleness, archive fix; (b) audit-config: warden usage source, level-merged deny list; (c) audit-sessions, audit-context, audit-authoring: tool recommendations, window and rules, trigger test, TODO scan. Part (a) keeps 00009.
- Rewrite 00018 on the standard template and cut it down: drop R5 (shipped), drop R3 (00005), move R2 line 46 to 00005, settle R6 against 00008, fold R8c into 00009 part (c). Remaining: R1, R2 (audit-authoring lines 25-26), R4, R7, R8a, R8b, R8d as one audit-authoring PRD; R9 packaging as its own small PRD (the release logic lives in `../claude-plugins/scripts/release-plugin`; only `dev/bin/release-build` is in this repo).
- Renumber 00002 behind 00005, or merge it into 00005 as a last phase. Reason: same SKILL.md, 00005 corrects the inputs the rubric reads, and 00002 calls itself low priority.
- Decide 00001 against 00017 (see Questions) before either runs.
- Adjacency once reshaped: 00004 then 00009(b); 00005 then 00002; 00006 then 00008 then 00009(c).

## Gaps

1. Repo state. `docs/` is untracked in git, so no backlog PRD is committed (create-prd step 6). Eight tracked files carry uncommitted edits, including `checks_permissions.py`, `parser.py`, `test_checks.py` and `test_analyze.py`, which 00003, 00004 and 00006 edit. The first PRD commit would sweep them in.
2. The shallow `_merge` bug (`audit_config.py:36-39`) is named in 00007's Non-Goals "so it is not lost". No PRD fixes it.
3. Evolution findings C6 and C7 (correction-token and rejection false positives), named in 00006's Non-Goals, have no PRD.
4. No PRD updates `README.md` (skill table, PyYAML requirement) or the capsule for up to eight new skills.
5. No discovery docs exist in this repo (`discovery/` and `intake/` are absent), so must-have traceability cannot be checked. Sources are audit reports in another repo.
6. 00018 R1-R4, R7, R9 are fixes with no regression test named.
7. Strategic: the evolution assessment behind 00003-00008 is from 2026-07-08. Run `/assess-evolution` before adding more audit skills.

## End state after this batch

If everything ran as written, the plugin would grow from six audits to thirteen plus an apply layer, with fail-loud inputs, a closed-world permission classifier, real MCP sources and CI. It would also hold three deletion conventions (00001 prose, 00009 archive-or-rm, 00017 trash), two frontmatter contracts in one file, a validator rewritten and then re-vendored, YAML registers in a stdlib-only repo, two "boot prefix over budget" findings, and report paths split between `docs/dev/project-management/audit-results/` and the retired `dev/local/`. README and capsule would describe six skills. The fix PRDs (00003-00006) are close to ready; the new-skill PRDs (00010-00017) need contracts settled first.

## Frontmatter tuning

| PRD | suggestion | why |
|-----|------------|-----|
| 00001 | `design: skip`, `catchup: skip`, `lane: solo` | prose edits to three markdown files |
| 00002 | `design: skip`, `lane: solo` | one SKILL.md prose edit |
| 00003 | `default_model: sonnet` | exact sites and tests given; additive |
| 00004 | `default_model: sonnet` | exact expressions given |
| 00005 | `default_model: opus` | cross-cutting source enumeration, new contract |
| 00006 | `default_model: opus` | equivalence obligation (`parse_iso`, frontmatter) |
| 00007 | `design: skip`, `catchup: skip` | one YAML file |
| 00008 | `default_model: opus`, `rework_cap: 3` | behavior-identical rewrite of a 159-line function |
| 00009 | after split: `catchup: force` on each part | runs after 00004 and 00008 changed the same files |
| 00011, 00012 | keep `design: skip`; `default_model: sonnet` | single script with fixtures |
| 00013 | `default_model: opus` | subprocess timing |
| 00014, 00015, 00016 | `default_model: opus` | invented predicates until contracts are fixed |
| 00017 | `default_model: opus`, `design_gate: user` | destructive blast radius, writes outside the repo at run time |

## Checks skipped or limited

- plan-tasks steps 4-4.7 were consulted by heading and key lines (`rg`), not read in full. No task looks near the 150K budget; that judgment is an estimate.
- Lens D ran inline for all 18 PRDs (the skill suggests subagents above about 8); this session had no subagent tool.
- `ground_prd.py` and `check_links.py` both ran (exit 1 each). `wip/`, `done/` are empty; `hold/`, `discovery/`, `intake/` do not exist.
- Unverified grounding: all home-repo PRD numbers and files; `~/.claude.json` contents; the 77-skill and 45-plugin-skill counts; GitHub Action versions; the 2026-07-19 and 2026-08-09 report paths; the audit-filesystem `rm -rf` and `sessions-index.json` claims beyond the code read; `policy.py` path normalization past line 152.
- Test suite today: 108 passed (`uv run --with pytest python -m pytest . -q`); plain `python3 -m pytest` fails with "No module named pytest".

## Decisions applied

Fix pass 2026-12-10, after the report-only run. Scope: the 17 Blocking findings that need no user decision. 00010 (HOLD) was not edited. 14 closed, 2 partly applied (still open), 1 deferred. 18 findings that need the user stay open. Open Blocking: 21 of 35.

- [00003-00009] Grounding gate, `missing` rows: partly applied, still open. Every citation is repo-relative. The `parser.py` ranges are corrected to the work tree (162-170, 303-315, 314-315, 325, 332-333); the work tree holds uncommitted edits to `parser.py`, and HEAD is 1 to 5 lines lower. 00009 line 62 is split into two lines that cite `checks_permissions.py:171-179` and `lib/claude_paths.py:151-156`. Rows 34 -> 5. The 5 rows left cite the correct lines (read and confirmed); the script fails them because no backticked symbol of the PRD line occurs in the cited range: 00004:11, 00006:11, 00006:12, 00006:13, 00008:3. Closes when: the PRD lines are reworded or the gate rule changes.
- [00002-00017] Grounding gate, `unresolved` rows: partly applied, still open. `New symbols:` lines added to the creating Module block in 00002, 00004, 00005, 00011, 00012, 00015, 00017. The ten settings keys declared in 00004 also clear the 00009 and 00014 rows. Rows 65 -> 19. Deferred: `sessions_unparseable` (00003), `parse_iso` and `iter_jsonl_numbered` (00006): no Module block exists for the file that creates them, and a new Module block is an authoring change (Non-blocking finding, out of scope). Not declared, because they are not new symbols of the PRD: server names and a memory name (00002), `ModuleNotFoundError` (00008), `isSidechain` (00011), `subagent_prompt_overrun` (00012), `enableWorkflows` (00014).
- [00009, 00011, 00012, 00018] Citation check: applied. 00009 lines 3, 6, 7, 9, 00011 line 8 and 00018 line 7 and Notes point to the home `audit-results` tree; all six target files exist. 00012 line 8 carries `link-ok:` (the inbox file is in the home `.trash/2026-08-26`). 00010 line 3 skipped (HOLD). Rows left in touched files, not in this finding: 00009:21 and 00018:21 (retired instincts dir), 00011:26 and 00016:8 (home PRD numbers), 00011:56 and 00013:50 (output paths, need the user).
- [00002] Verdict names: applied. `keep` / `replace` / `drop` in Success Metrics.
- [00004] Phase 1 Exit Criteria and "four live keys": applied in Success Metrics, feature Outputs, Test Strategy and Exit Criteria.
- [00006] Numbered JSONL contract: applied. `iter_jsonl_numbered` raises; `parse_session` catches and returns `None`.
- [00007] Stale test count: applied in Test Strategy. The "107" in the Source line and the Problem Statement is history and stays.
- [00009] Dormancy contract: applied. Feature and task name `max(index_stamps + jsonl_mtimes)` and `last_session_date` in `lib/claude_paths.py` (confirmed at 134-148; the only caller is `checks_projects.py:38`).
- [00009] Phase 1 Exit Criteria: applied.
- [00011] Phase 0 Exit Criteria: applied. The 60-second budget is now a fixture test in the task Acceptance.
- [00012] Phase 0 Exit Criteria: applied. Live-run clause deleted.
- [00013] Live `claude -p` Acceptance: applied. Acceptance is a mocked-subprocess test; the live run is a hand-off step; Phase 1 Exit Criteria follows.
- [00013] ERROR severity: applied in the feature Behavior, the Phase 0 Acceptance and the Error case. Confirmed: `lib/findings.py:12` has no ERROR; `reference/conventions.md:47-48` defines the non-zero exit.
- [00014, 00015, 00016, 00017] Tree root line: applied. Confirmed in `policy.py` `_tree_entries`: a first line that ends in `/` prefixes every path below it. Root line deleted, tree outdented, test files listed, the 00017 brace line replaced. A missing space before `#` in two 00014 lines is fixed, because the parser needs it. 00010 skipped (HOLD).
- [00015, 00016] Forward reference to 00017 action names: applied. Both clauses deleted.
- [00018] R5: applied. R5 deleted. Confirmed: the shipped `audit-claude-config` description still lists "audit claude config", and 00009 defect 8 forbids a new edit.
- [00018] Acceptance on the live home setup: deferred. The fix needs new per-requirement fixture tests, which is authoring. It belongs to the rewrite of 00018 on the template (see Reshapes).

Gates after the pass: `ground_prd.py` exit 1, 24 blocking rows (99 before). `check_links.py` exit 1, 28 rows (16 in backlog PRDs, 12 in this report).

### Decision walk 2026-12-10

The main session made these decisions under the user's standing authorization; this walk applied them. Numbers come from the create-prd rule (next free number across backlog, wip, done, hold, discovery and all branches; the highest was 00018). Allocated in decision order: 00019 = 00009 part (b); 00020 = 00009 part (c) plus 00018 R8c; 00021 = 00018 R9; 00022 = 00002, renumbered.

1. 00010 HOLD: moved to hold/ with `mv`, text unchanged. Re-elicit before it returns: (a) the placeholder paths `<plugin data home>/routing/` and `<orchestrator registration>`; (b) the open ntfy question; (c) the retired inputs `dev/local/autopilot/loop-metrics.jsonl`, `dev/local/reviews/`, `dev/local/prds/done/`, and the source discovery doc 00064 (deepen-model-escalation), which is gone; (d) the cross-repo inputs: home PRDs 00059, 00065 to 00070 and 00113, and the run-autopilot and review-work-completion format references, which now live in agent-plugins; (e) a split in three: parser; store and baseline; report and wiring.
2. 00001 is the one trash and undo contract. Journal line `- <ISO-8601 UTC> | <kind> | <source> -> <destination> | undo: <command>`, kinds `disable`, `trash`, `settings-edit`, `delete`; trash root `~/.claude/_checkup_trash/<YYYY-MM-DD>/`; journal `~/.claude/checkup-undo-log.md`; settings backup `<trash root>/settings-backup/<HHMMSS>-<level>-<file name>`; `$CLAUDE_CONFIG_DIR` replaces `~/.claude` when set (link-ok: runtime paths). 00009 defect 10: a move into `projects-archive/` when it exists, else into the trash root; never `rm -rf`. 00017: two actions (trash-path, remove-settings-entry), each a move or backup into the trash root with one journal line; `classification` is always computed and a manifest value is ignored; `--undo <run id>` replays the undo commands of one run; the purge-devlocal and `--empty-trash-days` references are deleted. 00001 is a named prerequisite of 00017 and of 00009. Trees: the optional `lib/` line of 00001 is deleted; 00017 uses `reference/fix-manifest-schema.md`; no backlog tree has a root line or a brace glob.
3. 00002 became 00022 (`git mv`), so it runs after 00005. Phase 1 (the live run) and the Core Layer are deleted. The deliverable is a worked example table in `skills/audit-mcp-health/SKILL.md`, one row each for `keep`, `replace`, `drop`; Acceptance is `rg` for one row per verdict.
4. 00006 creates `fields(text) -> dict[str, str]`; "(or equivalent)" and the "whichever lands first" risk are deleted. 00008 extends the file with `typed_fields(text) -> tuple[dict[str, str | bool | int | list[str]] | None, list[str]]`. The dict holds plain and quoted strings, block scalars, booleans, plain integers and one-level string lists; it is None when the block is not a mapping. The list names the top-level keys that are too complex (nested map, anchor or alias, flow collection); those keys stay out of the dict. Integers are in so that the current wrong-type verdicts (for example `allowed-tools: 5`) keep their result. Create-or-reuse branches are deleted; 00006 is a named prerequisite of 00008.
5. 00007: Phase 0 only. Acceptance: the workflow YAML parses and its steps contain `pytest` (a `uv run --with pyyaml` one-liner). The push, the first green run, the red-branch proof and the branch delete are a numbered "Hand-off after the batch" list under Test Strategy, not tasks. "107 passed" and "107-test" are deleted.
6. 00009 split on `assets/standard.md`, one feature per task group. (a) 00009 keeps defects 1, 5, 10: dormancy in `lib/claude_paths.py`, memory staleness, archive-or-trash fix text. (b) 00019 takes defects 2 and 6: warden-audit usage source, level-merged deny check (`deny_elsewhere`); 00004 is its prerequisite. (c) 00020 takes defects 3, 7, 8, 9 and R8c. The known-keys feature and task are deleted. The dated-list wording was not kept; 00004 changed by one sentence that names it the only owner of the key list, and its typo hint and `skipAutoPermissionPrompt` stay.
7. 00018 rewritten on `assets/standard.md` (file name kept): R1, R2 (Discover lines), R4, R7, R8a, R8b, R8d as one audit-authoring PRD with a new `check_authoring.py` and fixture tests in place of the live-machine acceptance. R5 was already deleted by the fix pass; R3 dropped; the R2 line-46 edit is in 00005 Phase 1 (Step 3 says MCP usage is not tracked, because the warden log holds Bash commands only); R6 deleted (00008 owns `validate_skill.py`); R8c is in 00020; R9 is 00021. R1 pick: one shared file referenced from each skill, not a copy per skill, because copies drift, the edit is text only, and a stdlib test can resolve the path. It is spelled `${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`, the user's idiom for a path outside the skill dir (`rules/claude-tooling.md` measured on 2026-08-25 that it resolves in a SKILL.md body); it is the same file as the `../../reference/conventions.md` design. 00021: `dev/bin/build-payload` writes `dist/claude-checkup/`, `dev/bin/release-build` runs it, and the self-ref marketplace source moves there; the central marketplace switch to `git-subdir` is a hand-off step.
8. 00011: output `docs/dev/project-management/audit-results/audit-spend-<YYYY-MM-DD>.md` under the working directory (link-ok: written at run time). The home PRD citation (00075 to 00079) carries `link-ok:`. "Sane against" was already replaced by the fix pass; the dated report path joined the Phase 0 fixture Acceptance.
9. 00012: the Success Metric that needed five months of live history is now two fixture transcripts (20 hook-blocked `head` calls; 20 modified-since-read errors on one `state.json`), asserted in Phase 0; Exit Criteria names `test_audit_frictions.py`. The Source citation already carried `link-ok:` from the fix pass.
10. 00013: this repo has no per-machine state convention (searched for local/state, XDG and data-home paths), so the history is `~/.local/state/claude-checkup/prefix-history.jsonl`, with `--history PATH` for tests. ERROR was already replaced by the fix pass.
11. 00014 and 00015 use JSON registers. 00014: a bespoke component is each hook `command` token that ends in .py, .js, .mjs or .sh in the global settings.json or settings.local.json, and each `*.workflow.js` in `<config dir>/workflows/`, by base name; plugin hooks are not enumerated. The changelog delta is dropped (no state between runs). Six entries listed with fields `component`, `twin`, `verdict`; the sixth (autopilot task list to native Tasks) is marked as a guess, because the source review names no bespoke twin for Tasks. 00015: the plugin ships `references/tombstones.example.json`; the live register is `~/.local/state/claude-checkup/tombstones.json` (the 00013 root), with `--register PATH` for tests.
12. 00016 already met both rules (fix pass). 00017 now lists `skills/audit-tombstones/scripts/test_tombstones.py` and the `reference/` schema path.

Gates after the walk: `ground_prd.py` exit 1, 20 blocking rows (24 before the walk). All 20 are older rows in text this walk did not write: 00003 (2), 00004 (1), 00006 (9), 00008 (2), 00011 (1), 00012 (1), 00014 (1), 00022 (3, server names and a memory name). Text this walk wrote has 0 rows; `New symbols:` lines were added in 00001, 00008, 00014, 00018, 00019 and 00020. `check_links.py` exit 1, 21 rows: 2 in backlog PRDs (00001 line 12 `projects-archive/`, 00016 line 8 home PRD 00081, both older), 5 in hold/00010 (not edited), 13 in this report (older finding text), 1 in `meta/project-capsule.md`. The renumber of 00002 made 3 of them: capsule line 23 and this report's two lines that name 00002 (the [meta] finding and the fix-pass line on `New symbols:`). The capsule and the [meta] finding name the done PRD 00002 of batch 202606091341, which is different work with no file; the fix-pass line holds a number range. All three are history and stay as written. Every backlog PRD is at most 181 lines.

Closing pass 2026-12-11 (grounding rows, link rows, "No tasks." lines, lenses A and C on the six rewritten PRDs). Citations are checked against the work tree; `parser.py` and `checks_permissions.py` hold uncommitted user edits.

- 00001: line 12 no longer names `~/.claude/projects-archive/` (absent on this machine); it says a `projects-archive/` dir under the config dir and cites `skills/audit-filesystem/SKILL.md:53-56`. Link row closed.
- 00003: new Module block "analyze (sessions audit entry)" with `New symbols: sessions_unparseable`. 2 rows closed.
- 00004: line 11 names `classify_permission` and cites its whole body `checks_permissions.py:78-103`; the fallback stays at `:103`. 1 row closed.
- 00006: lines 11-13 name a symbol inside each cited range (`skill_usage` for `analyze.py:586-589`, `Path.home` for `:596`, `json.loads` for `parser.py:303-315`); ranges unchanged, read and confirmed. New Module block "lib/claude_paths" with `New symbols: parse_iso, iter_jsonl_numbered`. 9 rows closed.
- 00008: line 3 cites `validate_skill.py:16,78` (the `yaml` import and its `yaml.safe_load` call); ModuleNotFoundError is plain text (a Python builtin, not a PRD symbol). 2 rows closed.
- 00009: lens C, Blocking (wrong-TDD lock-in): Test Strategy exempted contradiction findings in dormant projects, while the feature and the task give LOW for every contradiction and exempt only age. Test Strategy now matches the feature; the Success Metric "never fires on age alone" now reads "never yields a finding above INFO", as the feature says. Fixed.
- 00011, 00012, 00014: isSidechain (transcript field), subagent_prompt_overrun (string in a home report), enableWorkflows (Claude Code setting) are external names, now plain text. 3 rows closed.
- 00014, 00015, 00016: the Phase 2 line "- [ ] none" is now "No tasks.".
- 00016: line 8 points to `~/.claude/docs/dev/project-management/prds/done/00081-prevent-reference-rot-v1.md` (exists; PRD 00081 is done). Link row closed.
- 00018: lens C, Blocking (wrong-TDD lock-in): `dead_references(skill_dir, plugin_root)` took a `plugin_root` argument, but the Behavior resolved the placeholder against the skill dir's grandparent. Behavior now resolves against `plugin_root`; the caller passes the grandparent for a plugin skill and this repo, and None for a personal skill (placeholder tokens skipped). `plugin_root` added to New symbols. Fixed.
- 00019: lens C, Blocking (wrong-TDD lock-in): the Outputs gave "one INFO" for a missing log and also "usage not tracked" per non-Bash grant, with no rule for a missing log. Behavior now says a missing log returns only the one INFO, as the `any_usage_telemetry` early return does today (`checks_permissions.py:150-156`). Fixed.
- 00020: lens C, Blocking (rework thrash): the Success Metric locked "either description", the feature locks only the orchestrator. Metric now matches the feature. Fixed.
- 00021: lens C, two Blocking: (1) Phase 0 Acceptance required "every non-test .py", which includes `conftest.py`, that the Behavior excludes (wrong-TDD lock-in); the Acceptance now names the exclusions. (2) The Phase 1 task commits `dist/claude-checkup/`, which the tree did not list, so the plan-expansion gate can stall (stall); the tree now lists it. Fixed.
- 00022: three external names (context7, exa, the memory feedback_context_cap_for_cost) are plain text; 3 rows closed. Lens C/E, Blocking (wrong-TDD lock-in): the rubric Inputs named two server sources while PRD 00005, which runs first, fixes five; Inputs now point at Step 1 as PRD 00005 leaves it. Fixed.
- Lens A on the six: all on `assets/standard.md`, headings in order, every task line has an Acceptance, no stubs, all at most 158 lines. No finding.
- Non-blocking, left open: (a) 00018 and 00021 have a Module block only for the code module; the SKILL.md files (00018) and `release-build` and `marketplace.json` (00021) map to no Module block. (b) 00021 Phase 1 Acceptance runs `git ls-files dist/claude-checkup` and `jq`, so it holds only after the commit and needs jq. (c) 00009 "at most INFO" for an age-only memory in an active project lets the test pick INFO or nothing. (d) 00022 Non-Goals still call 00001 a "remediation skill" (older finding).
- Questions for the author, answered 2026-12-12 by the main session (reversible text): (a) 00019: a bare `Bash` grant is cleared by any logged `cmd`. (b) 00022: a stale server gets `drop` even when both prongs hold; its failing prong reads "unused".

Gates after the closing pass: `ground_prd.py` exit 0, 0 blocking rows (20 before). `check_links.py` exit 1, 19 rows, 0 under backlog/: 5 in hold/00010, 13 in this report (older finding text), 1 in `meta/project-capsule.md`.
