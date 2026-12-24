# Decision Audit Log: 00004-fix-permission-classifier-fail-open-v1

PRD: `00004-fix-permission-classifier-fail-open-v1.md`
Started: 2026-12-24T15:13:01Z
Completed: 2026-12-24T15:13:01Z
Autonomous: 7  |  Deferred: 0  |  Doubts: 0

### [autonomous] 2026-12-24T15:13:01Z

**Decision**: design: how to grade unrecognized grants

**Choice**: INFO fallback; only positive LOW beyond search tools is a strict scoped-write tree regex; no Bash, Read or MCP grant is LOW

**Rationale**: design run 1 failed on codex dispatch 3 blockers in wider LOW rules; run 2 passed. Open non-blockers are in the design Review log

### [autonomous] 2026-12-24T15:13:01Z

**Decision**: Newly reported bare grants can get the wrong file:line. `_find_line` returns the first quoted match anywhere in the file, so with a hooks `"matcher": "Bash"` above `permissions`, the CRITICAL bare-`Bash` finding points at the matcher (reproduced: line 5 instead of the allow entry). The title says `Bash(*)`, which is not in the file, so the line is the only locator. The design's claim that "line numbers stay correct" is false, and the tests use permissions-only fixtures so they cannot catch it. Start the search at the `"allow":` key and add a regression test with a matcher before `permissions`.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-24T15:13:01Z

**Decision**: The destructive-prefix regression test accepts every severity except HIGH, including silently dropped LOW. Assert MEDIUM for all three bounded commands.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-24T15:13:01Z

**Decision**: The trailing-newline test accepts any severity except LOW. Assert INFO to enforce the unmatched-grant contract.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-24T15:13:01Z

**Decision**: review cycle 1: R1-R3 (_find_line cites the wrong line, two loose test asserts)

**Choice**: tail sweep

**Rationale**: raised by two reviewers each; medium, mechanical fix

### [autonomous] 2026-12-24T15:13:01Z

**Decision**: review cycle 1: R4-R16, 13 single-reviewer medium and low findings

**Choice**: discarded, listed in the review ledger

**Rationale**: single-voice rule; none is critical or high

### [autonomous] 2026-12-24T15:13:01Z

**Decision**: tail sweep task 4 per-task review: _find_line starts at the first allow key in the file, not necessarily permissions.allow (checks_permissions.py:122)

**Choice**: noted, not fixed

**Rationale**: LOW finding; needs an earlier allow key plus a same-named hook matcher above permissions
