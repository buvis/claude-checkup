# Plan for master

Scope: the whole repository

Purpose: finish the PRDs that the autopilot batches of 2026-12-24 and 2026-12-25 parked in `prds/hold/`, and the PRDs from the product checks of 2026-12-27.

- [x] Decide: custody of PRD 00005
   Why: batch 202612241520 stopped PRD 00005 on a CRITICAL finding (the audits crashed on Python 3.9). Its 21 commits are on master (9675b04..f3d048b). PRD 00023 fixed the crash: the whole suite passes on Python 3.9 (2820 passed on 2026-12-27).
   Do: after the answer of the user, run `autopilot custody resolve --prd 00005-audit-mcp-servers-where-they-live-v1 --choice <choice>`. For `accept`, move the PRD from `prds/hold/` to `prds/done/`.
   Check: `autopilot custody list` prints no line.
   Answer of the user, 2026-12-27: `accept`. The other options were `branch-and-revert` and `revert`.
- [x] Push master and check the CI run on Python 3.9
   Why: master is more than 400 commits ahead of origin, so the workflow `.github/workflows/test.yml` (Python 3.9, 3.10, 3.14) never ran on this code. The push guard refuses a push while the custody of PRD 00005 is open.
   Do: `git push origin master`. Then watch the run of `test.yml` with `gh run watch`.
   Check: the Python 3.9 job is green.
   Done 2026-12-27: pushed 9a0c62f..13504e9. The first run (52119141509) failed in two places. The 3.9 job could not install Python 3.9 on Ubuntu 26.04. The 3.10 job failed two tests, because the open spy of `test_audit_context.py` cannot see `Path.open` on Python 3.10. Product code was correct. Fixes: one `test(audit-context)` commit and one `ops(ci)` commit (the 3.9 job runs on ubuntu-24.04). The second run (52120336293, commit aca16ad) is green on Python 3.9, 3.10 and 3.14.
- [x] Finish PRD 00018 (waiting for session t2d3)
   Wait check: `test -f docs/dev/project-management/prds/done/00018-fix-audit-accuracy-and-add-dimensions-v1.md`
   Why: all PRDs from 00038 on change files of PRD 00018, and their `eligibility:` lines wait for it.
   Danger: a plain `git merge` of this branch moves PRDs 00038 to 00050 from `prds/backlog/` to `prds/done/`, because the branch empties `prds/backlog/` and git takes that for a renamed folder. They would then count as finished. Merge with `git -c merge.directoryRenames=false merge feature/00033-close-frontmatter-confinement-gaps`. One conflict stays, in this file: keep the text of master.
   Check after the merge: `prds/backlog/` holds the 13 PRDs 00038 to 00050, and `prds/done/` holds 00018.
   State 2026-12-28: built and reviewed on `feature/00033-close-frontmatter-confinement-gaps` (3331 tests passed). Session t2d3 brings it to master. PRDs 00020, 00021, 00029, 00031 and 00033 are done and on local master.
- [x] Move PRDs 00015, 00016, 00026 and 00008 from hold to done (waiting for PRDs 00029, 00031 and 00033)
   Wait check: `ls docs/dev/project-management/prds/done/00029-* docs/dev/project-management/prds/done/00031-* docs/dev/project-management/prds/done/00033-*`
   Why: the code of these four PRDs is on master. Each stopped at the review cap on findings that a fix PRD now owns: 00029 for 00015, 00031 for 00016, 00033 for 00026. PRD 00026 was the fix PRD of 00008.
   Do: for each fix PRD in `prds/done/`, `git mv` its original from `prds/hold/` to `prds/done/`. Add a closing note below its title: the date and the fix PRD that closed its review findings. Move 00008 with 00026. Leave an original in `prds/hold/` while its fix PRD is not in `prds/done/`.
   Check: `prds/hold/` holds none of the four.
- [x] Triage the product checks of 2026-12-27 into PRDs 00038 to 00050 and review them
   Decisions: the Minutes of `audit-results/agoge-2026-12-27.md`, `-2.md`, `-3.md` and `-4.md` (`-4.md` also holds the decisions on `-5.md`).
   Review: `audit-results/backlog-review-2026-12-28.md`, verdict GO.
- [x] Run PRD 00038 correct-release-notes-before-release
   Do: the loop (`autoclaude`) takes `prds/backlog/00038-correct-release-notes-before-release-v1.md` after PRD 00018.
   Check: the PRD is in `prds/done/`.
   Before a release: it corrects changelog lines that are not true, and a test that is red on Homebrew Python 3.14.
- [x] Correct the two changelog entries on the skill validator that 0.2.2 disproves
   Why: the review of PRD 00038 (`reviews/00038-correct-release-notes-before-release-v1-review-1.md`, R3 and R6) found faults that no released version had. Tag `v0.2.2` parses with `yaml.safe_load` and imports no shared `lib/`.
   Do: in `[Unreleased]` of `CHANGELOG.md`, remove the entry "one frontmatter value the skill validator cannot read (wrapped text, ...)". In the entry "the skill validator now reports a skill directory it may not search", remove ", or a missing shared `lib/`,".
   Check: `rg "wrapped text, escaped quotes|a missing shared" CHANGELOG.md` finds nothing.
   Order: after PRD 00038 is in `prds/done/`, before a release.
- [x] Run PRD 00039 use-real-window-and-one-budget
   Do: the loop (`autoclaude`) takes `prds/backlog/00039-use-real-window-and-one-budget-v1.md` after PRD 00018 and 00038.
   Check: the PRD is in `prds/done/`.
   Before a release: it corrects the context window and the listing check, which are not released yet.
>>> - [ ] Let the claude-plugins validator accept the git-subdir source
   Why: hand-off step 3 of PRD 00021 sets the source `{"source": "git-subdir", "url": "https://github.com/buvis/claude-checkup.git", "path": "dist/claude-checkup"}`. The check of `buvis/claude-plugins` rejects it, so its CI turns red.
   Do: in the repo `buvis/claude-plugins`, change `entryProblem` in `scripts/validate-versions.mjs`. Accept `git-subdir` with a safe relative `path`, and read `<path>/.claude-plugin/plugin.json` there. Still reject `ref`, `sha` and all other source types. Add the cases to `scripts/validate-versions.test.mjs`.
   Check: the tests of that repo pass, and the entry above is accepted.
   Order: before hand-off step 3 of PRD 00021.
- [ ] Run PRD 00040 count-files-claude-code-loads
   Do: the loop (`autoclaude`) takes `prds/backlog/00040-count-files-claude-code-loads-v1.md` after PRD 00018 and 00038, 00039.
   Held 2026-12-28 (design failed twice, 1 open blocker). To resume: apply the proposed fix in
   `designs/00040-count-files-claude-code-loads-v1-design-failed.md`, save it as `...-design.md`,
   and move the PRD from `prds/hold/` to `prds/backlog/`. PRDs 00043 to 00050 wait for it.
   Check: the PRD is in `prds/done/`.
- [ ] Run PRD 00041 share-one-hook-command-reader
   Do: the loop (`autoclaude`) takes `prds/backlog/00041-share-one-hook-command-reader-v1.md` after PRD 00018 and 00038.
   Held 2026-12-28 (`cap_regression` after 2 review cycles). The PRD is in `prds/hold/`; its commits are on master, not pushed.
   Triage stubs 00051 to 00058 are in `prds/hold/`. PRDs 00042 to 00050 are not eligible while 00040 and 00041 are held.
   See `autopilot/deferred/202612281027-deferred.json` (batch 202612281027).
   To resume: repair R1 to R7 of `reviews/00041-share-one-hook-command-reader-v1-review-2.md` in one rework, each with a regression test. R1, R2, R3, R4 and R6 are regressions of the first rework, so compare with the reader before the PRD. Do not push master before that.
   Start: after 2027-01-03 10:00, when the weekly Claude limit resets (decided 2026-12-28 by session t2d3; 00040 and 00041 first, then the loop).
   Check: the PRD is in `prds/done/`.
- [ ] Run PRD 00042 mask-secrets-in-audit-output
   Do: the loop (`autoclaude`) takes `prds/backlog/00042-mask-secrets-in-audit-output-v1.md` after PRD 00018 and 00038, 00039, 00041.
   Check: the PRD is in `prds/done/`.
- [ ] Run PRD 00043 offer-safe-plugin-cleanup
   Do: the loop (`autoclaude`) takes `prds/backlog/00043-offer-safe-plugin-cleanup-v1.md` after PRD 00018 and 00038, 00039, 00040, 00041, 00042.
   Check: the PRD is in `prds/done/`.
- [ ] Run PRD 00044 scan-more-places-for-secrets
   Do: the loop (`autoclaude`) takes `prds/backlog/00044-scan-more-places-for-secrets-v1.md` after PRD 00018 and 00041, 00042, 00043.
   Check: the PRD is in `prds/done/`.
- [ ] Run PRD 00045 grade-open-permissions
   Do: the loop (`autoclaude`) takes `prds/backlog/00045-grade-open-permissions-v1.md` after PRD 00018 and 00041, 00042, 00043, 00044.
   Check: the PRD is in `prds/done/`.
- [ ] Run PRD 00046 fix-session-audit-counts-and-size
   Do: the loop (`autoclaude`) takes `prds/backlog/00046-fix-session-audit-counts-and-size-v1.md` after PRD 00018 and 00042, 00043.
   Check: the PRD is in `prds/done/`.
- [ ] Run PRD 00047 fix-skill-validator-links-and-errors
   Do: the loop (`autoclaude`) takes `prds/backlog/00047-fix-skill-validator-links-and-errors-v1.md` after PRD 00018 and 00038, 00040.
   Check: the PRD is in `prds/done/`.
- [ ] Run PRD 00048 write-report-files-safely
   Do: the loop (`autoclaude`) takes `prds/backlog/00048-write-report-files-safely-v1.md` after PRD 00018 and 00038, 00039, 00042.
   Check: the PRD is in `prds/done/`.
- [ ] Run PRD 00049 remove-advice-false-on-ordinary-setups
   Do: the loop (`autoclaude`) takes `prds/backlog/00049-remove-advice-false-on-ordinary-setups-v1.md` after PRD 00018 and 00039, 00041, 00042, 00043, 00044, 00045, 00048.
   Check: the PRD is in `prds/done/`.
- [ ] Run PRD 00050 count-only-offered-plugin-skills
   Do: the loop (`autoclaude`) takes `prds/backlog/00050-count-only-offered-plugin-skills-v1.md` after PRD 00018 and 00038, 00039, 00040, 00042, 00043, 00046, 00047.
   Check: the PRD is in `prds/done/`.
- [x] Finish PRD 00017 (waiting for session t2d3)
   Wait check: `ls docs/dev/project-management/prds/done/00017-*`
   State 2026-12-28: its design is repaired in the worktree of `feature/00029-fix-tombstone-candidates-in-nested-commands`. It shares no file with PRDs 00038 to 00050, so it can run beside them.
   Before the merge: PRD number 00051 is used twice. On that branch it is `hold/00051-remove-allow-entries-with-fix-findings-v1.md`, on master it is a triage stub of PRD 00041. Give the one of the branch the next free number, also in the references to it.
   Done 2026-12-28: built, reviewed (2 cycles) and merged into master. The PRD about settings edits is now `hold/00059-remove-allow-entries-with-fix-findings-v1.md`. Its product check is `audit-results/agoge-2026-12-28-2.md`: 0 critical, 0 high, 4 medium, 8 low.
- [ ] Make the non-ASCII undo test of fix-findings pass on Linux
   Why: the review of PRD 00017 found that `test_non_ascii_config_dir_is_read_as_utf8_in_an_ascii_locale` (`skills/fix-findings/scripts/test_fix_findings_undo.py`) must fail on Linux. There, Python 3.9 decodes the path as ASCII, and `_is_unsafe` rejects the result, so the script exits with 2. Not run on Linux.
   Do: run the test on Linux with Python 3.9. If it fails, compare the path after `os.fsencode` and a UTF-8 decode, or limit the test to systems with a UTF-8 file system encoding.
   Check: `test.yml` is green on Python 3.9, 3.10 and 3.14.
   Order: before the next push of master.
- [ ] Run one complete product check with `/run-agoge` (waiting for the last open PRD)
   Wait check: `! ls docs/dev/project-management/prds/backlog/*.md && ! ls docs/dev/project-management/prds/wip/*.md && ls docs/dev/project-management/prds/done/00017-* && ! pgrep -f '[a]utoclaude'`
   Why: the checks of 2026-12-27 each looked at one branch. One run must see all PRDs together.
   Do: when all PRDs are merged into master and no loop runs, run `/run-agoge --refresh-profile` in the repo root. Then triage its report.
   Check: a new report is in `audit-results/`, and its findings are decided.
- [ ] Re-elicit PRD 00010 audit-routing and write its v2
   Why: the backlog review of 2026-12-10 parked it (stale paths, inputs in another repo, placeholders, 322 lines) and said to re-elicit it before it returns. PRD 00113 of the `~/.claude` repo is blocked on it.
   Do: run `/elicit-requirements` with `prds/hold/00010-add-audit-routing-skill-v1.md` as the idea. Then run `/create-prd` for a v2 under the same number. Ask the user only for a fact that only the user has.
   Order: after the loop run. A second session that writes on master makes the loop stand down.
- [ ] Remove the merged worktrees 00029, 00031 and 00033 (waiting for their tabs to close)
   Wait check: `! lsof -a -d cwd | rg -q worktrees/claude-checkup/`
   Why: all three branches are merged into master, and the folders hold only caches and session logs outside git (measured 2026-12-28 15:55).
   Do: `git worktree remove` for each of the three folders below `~/git/src/worktrees/claude-checkup/`, then `git branch -d` for each branch.
   Check: `git worktree list` shows master only.
