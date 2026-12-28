# Decision Audit Log: 00039-use-real-window-and-one-budget-v1

PRD: `00039-use-real-window-and-one-budget-v1.md`
Started: 2026-12-28T11:14:28Z
Completed: 2026-12-28T11:14:28Z
Autonomous: 4  |  Deferred: 0  |  Doubts: 0

### [autonomous] 2026-12-28T11:14:28Z

**Decision**: `_listed_skills` silently ignores a `when_to_use` or `disable-model-invocation` field that the header parser finds too complex (for example `when_to_use: 2 files changed`, or a plain value wrapped onto a second line): its text disappears from the size, no "unreadable" note appears, and a warning can be missed (reproduced: size 6312). Report unreadable listing fields and add regression cases for both keys

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-28T11:14:28Z

**Decision**: `_budget_findings` skips the whole listing check when unrelated `permissions` or `permissions.deny` data has the wrong type (for example `"deny": null`), although the fraction and the model are usable, and no note says that the budget was not checked (reproduced). Check that settings is a dictionary independently of the deny-rule validation; add a case with a valid fraction, malformed deny rules and an overfull listing

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-28T11:14:28Z

**Decision**: New ratio assertions were added to three existing tests (`prose_tokens`, `config_tokens`, `mcp_*`) whose code this PRD does not change; they pass against the base revision. Remove those unrelated additions and keep the new shared-budget tests

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-28T11:14:28Z

**Decision**: R1: the listing size counts the skills of plugins that are off

**Choice**: discarded, no task

**Rationale**: backlog PRD 00050 leaves out plugins that are off in the authoring audit
