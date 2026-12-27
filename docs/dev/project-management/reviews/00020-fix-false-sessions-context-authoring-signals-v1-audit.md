# Decision Audit Log: 00020-fix-false-sessions-context-authoring-signals-v1

PRD: `00020-fix-false-sessions-context-authoring-signals-v1.md`
Started: 2026-12-27T19:33:14Z
Completed: 2026-12-27T19:33:14Z
Autonomous: 7  |  Deferred: 0  |  Doubts: 0

### [autonomous] 2026-12-27T19:33:14Z

**Decision**: Task 5 test todo_in_double_span expected stripping of a double-backtick span holding a lone backtick

**Choice**: Changed the test case to a plain double-backtick span

**Rationale**: The design moves the four re.sub calls unchanged, which cannot strip such a span

### [autonomous] 2026-12-27T19:33:14Z

**Decision**: Pat task 5: fence regexes are not anchored to line starts, so a fence marker mentioned in prose can pair with a later fence and hide a real TODO (validate_skill.py _strip_code)

**Choice**: Not fixed in the task; left for the PRD review

**Rationale**: The design moves the four re.sub calls unchanged and they also drive the reference check

### [autonomous] 2026-12-27T19:33:14Z

**Decision**: `_strip_code` mis-pairs fences: the patterns match a fence marker anywhere in a line and ignore the fence length. A TODO in a three-backtick block inside a four-backtick fence still warns, and a bare TODO line between two inline mentions of a fence marker (for example `~~~` in backticks) is silently swallowed. Track the opening fence character and length at line starts. Add a regression test for each case.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-27T19:33:14Z

**Decision**: `_project_memory` runs twice in every `run` (at line 359 and at line 270 inside `_memory_extras`), so each project and memory directory is listed again and the two snapshots can differ. Call it once in `run`, then pass the list to both the `_prose` loop and `_memory_extras`.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-27T19:33:14Z

**Decision**: The new chmod-0 tests have no root or `geteuid` skip, unlike skills/audit-context/scripts/test_audit_context.py:498, so they fail when run as root. The unguarded `os.mkfifo` in a parametrize list at line 283 also breaks collection where `mkfifo` is absent.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-27T19:33:14Z

**Decision**: Cycle 1 review rows R5 to R18 were each raised by one reviewer; R4 (test file length) predates the PRD

**Choice**: Discarded all 15 and recorded each in the review ledger

**Rationale**: Single-voice medium and low rows are discarded by rule; R4 is unrelated restructuring

### [autonomous] 2026-12-27T19:33:14Z

**Decision**: The consolidation script gave every row one reviewer because it missed paraphrases of the same defect

**Choice**: Merged five script rows into R1 to R4 by hand and swept R1 to R3

**Rationale**: Two reviewers named the same defect at the same place; the fence defect was reproduced with a probe
