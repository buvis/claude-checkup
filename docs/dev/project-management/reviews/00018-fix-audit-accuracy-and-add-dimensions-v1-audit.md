# Decision Audit Log: 00018-fix-audit-accuracy-and-add-dimensions-v1

PRD: `00018-fix-audit-accuracy-and-add-dimensions-v1.md`
Started: 2026-12-27T21:32:35Z
Completed: 2026-12-27T21:32:35Z
Autonomous: 5  |  Deferred: 0  |  Doubts: 0

### [autonomous] 2026-12-27T21:32:35Z

**Decision**: Reading a named pipe as settings, a skill, a hook or a manifest can hang the entire audit. Check for regular files before reading, including before calling the shared manifest reader. Add a CLI regression test with a FIFO and timeout.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-27T21:32:35Z

**Decision**: `dead_references` also emits the CHANGELOG.md finding, so its name hides a second, unrelated check (the PRD lists it under R4 hygiene, not R8a). Move lines 159-169 into a `_changelog_findings(skill_dir)` helper that `run` calls per skill, and point the CHANGELOG test at it; the report stays the same

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-27T21:32:35Z

**Decision**: 24 single-voice medium and low findings of review cycle 1 (R3, R4, R6 to R27)

**Choice**: discarded

**Rationale**: single-voice rule; each is in the PRD ledger with its reason. R6 (continued command line flags an interpreter-run test file) and R7 (the never-drop rule in SKILL.md cannot match) are real, not refuted

### [autonomous] 2026-12-27T21:32:35Z

**Decision**: 8 single-voice medium and low findings of review cycle 2 (R2 to R9)

**Choice**: discarded

**Rationale**: single-voice rule; each is in the PRD ledger. R2 (budget check skipped without its own note when settings are malformed) and R3 (unreadable SKILL.md named only in a count) were reproduced by the reviewer: real, not refuted

### [autonomous] 2026-12-27T21:32:35Z

**Decision**: The named-pipe test asserts only exit 0 and `audit == "authoring"`, not the unreadable note. No other test gives settings.json as a non-regular file, so a change that silently skips its deny rules would pass. Assert the expected INFO title for each parametrized case

**Choice**: auto-fixed

**Rationale**: fixed by review-close
