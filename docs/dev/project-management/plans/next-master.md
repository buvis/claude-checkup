# Plan for master

Scope: the whole repository

Purpose: finish the PRDs that the autopilot batches of 2026-12-24 and 2026-12-25 parked in `prds/hold/`.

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
>>> - [ ] Run the backlog PRDs with the autopilot loop (waiting for the autopilot loop)
   Wait check: `! ls docs/dev/project-management/prds/backlog/*.md && ! ls docs/dev/project-management/prds/wip/*.md`
   Why: seven PRDs are in `prds/backlog/`. Four can run now: 00021 (one open task: merge `feature/payload-release-wiring`; the payload is built on the branch), 00029, 00031 and 00033 (fix PRDs for the review findings that stopped 00015, 00016 and 00026). 00017 opens after 00029. 00018 and 00020 open after 00033.
   Do: start `autoclaude` in the repo root. It runs each PRD with the full review.
   Check: `prds/backlog/` and `prds/wip/` hold no PRD. For each PRD that the loop parked, read the newest report in `autopilot/reports/`.
   State 2026-12-27: 00020, 00021, 00029, 00031 and 00033 are done and merged into local master (3151 tests passed). 00018 stopped because its file list missed seven files; the list is repaired, and the loop runs it in the worktree of `feature/00033-close-frontmatter-confinement-gaps`. 00017 is in `prds/hold/`: its design failed twice, and a session in the worktree of `feature/00029-fix-tombstone-candidates-in-nested-commands` repairs it.
   State 2026-12-27, later: 00018 is done on `feature/00033-close-frontmatter-confinement-gaps` (not on master yet). Merge that branch into master; `prds/backlog/` and `prds/wip/` are empty there.
   Before a release: decide findings 1, 24 and 25 of `audit-results/agoge-2026-12-27-4.md`.
   Before the claude-plugins marketplace change of 00021: `validate-versions.mjs` must accept `git-subdir` with `path` (stub `prds/hold/00037-*`).
- [x] Move PRDs 00015, 00016, 00026 and 00008 from hold to done (waiting for PRDs 00029, 00031 and 00033)
   Wait check: `ls docs/dev/project-management/prds/done/00029-* docs/dev/project-management/prds/done/00031-* docs/dev/project-management/prds/done/00033-*`
   Why: the code of these four PRDs is on master. Each stopped at the review cap on findings that a fix PRD now owns: 00029 for 00015, 00031 for 00016, 00033 for 00026. PRD 00026 was the fix PRD of 00008.
   Do: for each fix PRD in `prds/done/`, `git mv` its original from `prds/hold/` to `prds/done/`. Add a closing note below its title: the date and the fix PRD that closed its review findings. Move 00008 with 00026. Leave an original in `prds/hold/` while its fix PRD is not in `prds/done/`.
   Check: `prds/hold/` holds none of the four.
- [ ] Re-elicit PRD 00010 audit-routing and write its v2
   Why: the backlog review of 2026-12-10 parked it (stale paths, inputs in another repo, placeholders, 322 lines) and said to re-elicit it before it returns. PRD 00113 of the `~/.claude` repo is blocked on it.
   Do: run `/elicit-requirements` with `prds/hold/00010-add-audit-routing-skill-v1.md` as the idea. Then run `/create-prd` for a v2 under the same number. Ask the user only for a fact that only the user has.
   Order: after the loop run. A second session that writes on master makes the loop stand down.
