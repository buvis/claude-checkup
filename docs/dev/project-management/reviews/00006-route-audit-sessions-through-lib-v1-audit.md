# Decision Audit Log: 00006-route-audit-sessions-through-lib-v1

PRD: `00006-route-audit-sessions-through-lib-v1.md`
Started: 2026-12-24T18:11:33Z
Completed: 2026-12-24T18:11:33Z
Autonomous: 10  |  Deferred: 0  |  Doubts: 0

### [autonomous] 2026-12-24T18:11:33Z

**Decision**: design approach for 00006

**Choice**: manifest-selected active plugin versions, inventory keys plugin:directory

**Rationale**: matches Skill ids in transcripts and audit_context; no open blockers, non-blockers in design Review log

### [autonomous] 2026-12-24T18:11:33Z

**Decision**: task 3 test demanded message_count ignore junk lines, which changes detection heuristics

**Choice**: restored message_count = last line number and corrected the test expectation

**Rationale**: PRD non-goal: no heuristic changes

### [autonomous] 2026-12-24T18:11:33Z

**Decision**: Plugin skills now produce `skill_unused` findings, but SKILL.md still says to fix them by editing the SKILL.md `description`. For a `plugin:skill` key that edits a cache copy, which the next plugin update overwrites. Say to change the plugin source instead (the design review log raised this)

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-24T18:11:33Z

**Decision**: Duplicate test: `test_inventory_is_empty_without_skills` repeats `test_empty_config_dir_yields_empty_inventory` (skills/audit-sessions/scripts/test_inventory.py:36) with the same call and assertion. Delete the copy in test_parser_lib.py

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-24T18:11:33Z

**Decision**: A wrongly shaped or non-UTF-8 installed_plugins.json aborts the whole analyzer, including all transcript findings, now that the inventory reads it (reproduced: `"plugins": []` raises AttributeError, a string record AttributeError, a numeric version TypeError, bad bytes UnicodeDecodeError); audit-config already guards these at skills/audit-config/scripts/checks_security.py:120

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-24T18:11:33Z

**Decision**: The script now follows `CLAUDE_CONFIG_DIR`, but the Step 5 remediation targets are still hardcoded `~/.claude/...` paths. With the variable set, fixes go to a different config dir from the one audited

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-24T18:11:33Z

**Decision**: The task and design contract require `from __future__ import annotations` in the new module, and it is missing. It still runs on Python 3.9

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-24T18:11:33Z

**Decision**: malformed installed_plugins.json aborts audit-sessions; design assigned it to PRD 00003, whose design excludes lib/plugins.py

**Choice**: swept in this PRD (task 6)

**Rationale**: no PRD owns it, two reviewers raised it, and this PRD made the inventory read the manifest

### [autonomous] 2026-12-24T18:11:33Z

**Decision**: 14 single-voice medium/low findings of cycle 1 (review-1.md R6 to R19)

**Choice**: discarded, listed in the ledger

**Rationale**: single-voice rule; R19 (inventory count) was checked by hand: 90 skills, 43 from plugins

### [autonomous] 2026-12-24T18:11:33Z

**Decision**: task 6 lib fix would have let audit-filesystem suggest rm -rf on live plugin caches when the manifest is unusable

**Choice**: fixed in task 6, beyond the finding's files (3fb8ccb, fd9bbde); micro lane kept although CHANGELOG and the guard took it past 2 files

**Rationale**: deletion suggestions are a data-loss risk introduced by the sweep's own change; covered by tests and reviewer pass (two LOW notes left as is)
