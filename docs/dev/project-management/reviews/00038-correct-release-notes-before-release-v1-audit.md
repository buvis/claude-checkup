# Decision Audit Log: 00038-correct-release-notes-before-release-v1

PRD: `00038-correct-release-notes-before-release-v1.md`
Started: 2026-12-28T09:53:16Z
Completed: 2026-12-28T09:53:16Z
Autonomous: 3  |  Deferred: 0  |  Doubts: 0

### [autonomous] 2026-12-28T09:53:16Z

**Decision**: test_this_repos_skills_have_no_dead_references failed on the task 6 sentence

**Choice**: removed backticks around the path prefixes in audit-authoring SKILL.md (778080c)

**Rationale**: words and check script logic stay unchanged

### [autonomous] 2026-12-28T09:53:16Z

**Decision**: The release note still says the non-executable finding comes "with the `chmod +x` command that fixes it", but task 7 now replaces that command for every plugin skill with "report it to the source repo of the plugin" (skills/audit-authoring/scripts/check_authoring.py:483-486), so the line promises more than the code does; limit it to personal skills and say that plugin skill findings point to the plugin's source repo

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-28T09:53:16Z

**Decision**: Cycle 1: R1 (3/3, low) and five single-voice findings (R3-R7)

**Choice**: discarded in the ledger; R3 and R6 moved to a step in plans/next-master.md

**Rationale**: R1 is a recorded build decision; single-voice rows make no task, but R3 and R6 are true against v0.2.2
