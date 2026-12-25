# Decision Audit Log: 00019-fix-false-config-audit-signals-v1

PRD: `00019-fix-false-config-audit-signals-v1.md`
Started: 2026-12-25T02:51:41Z
Completed: 2026-12-25T02:51:41Z
Autonomous: 11  |  Deferred: 1  |  Doubts: 0

### [autonomous] 2026-12-25T02:51:41Z

**Decision**: PRD assumes warden logs every command; by default it logs no allow rows and rotates at 5 MB

**Choice**: design: read live and .1 logs; LOW no-usage requires an allow row and states its date window; deny union via deny_elsewhere

**Rationale**: avoid the false positive this PRD removes; 5 non-blockers stay in the design Review log

### [autonomous] 2026-12-25T02:51:41Z

**Decision**: The `RecursionError` skip in `_logged_commands` has no test, so removing it from the `except` would let one deeply nested log line crash the audit with the suite still green. Add a deeply nested JSON line (for example `b"[" * 100_000`) to the bad-line parametrize list of `test_unused_permissions_bad_log_line_does_not_hide_later_lines` and keep the existing expected findings.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T02:51:41Z

**Decision**: `_logged_commands` nests six blocks deep (for, try, with, for, if, if), above the 4-level limit. Move open and parse into a per-file generator of JSON objects, and use guard clauses for the allow rows. Keep the live-log and rotated-log OSError behavior unchanged.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T02:51:41Z

**Decision**: A truthy malformed `deny` value, such as a string, suppresses the no-deny warning across all four settings files. Require a non-empty list of rule strings before counting it.

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T02:51:41Z

**Decision**: Eight touched test cases pass against the pre-change code (the no-deny, unparseable-file and same-file conflict tests, and two more), so they do not pin the new cross-level behavior.

**Choice**: discarded

**Rationale**: single-voice; these cases guard behavior the PRD says must stay unchanged (the MEDIUM per file when no level denies, the per-file conflict check), so they pass at base by design. 48 other cases fail at base

### [autonomous] 2026-12-25T02:51:41Z

**Decision**: README does not say that unused-grant verdicts now need warden's audit log with `auditAllowDecisions: true`; warden is still described only as enabling `/warden:review-decisions`.

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T02:51:41Z

**Decision**: Unspecified source: the `.1` rotation is read along with the live log, and its rows can clear grants and satisfy the allow-row gate.

**Choice**: discarded

**Rationale**: single-voice; specified by the design doc

### [autonomous] 2026-12-25T02:51:41Z

**Decision**: Unspecified output: the LOW title carries a date window built from the `ts` of allow rows, a field that the PRD never names.

**Choice**: discarded

**Rationale**: single-voice; specified by the design doc

### [autonomous] 2026-12-25T02:51:41Z

**Decision**: An unreadable or partly read `.1` rotation is swallowed silently. Grants used only in that file can then be reported LOW "no usage" with no sign that data is missing.

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T02:51:41Z

**Decision**: A live log that exists but cannot be opened is reported as "usage telemetry absent", which hides the read error.

**Choice**: discarded

**Rationale**: single-voice; specified by the design doc

### [autonomous] 2026-12-25T02:51:41Z

**Decision**: `{"permissions": null}` in a settings file crashes the audit: `check_permissions` calls `.get` on None, while the new union line in `run()` guards against it. Found by reading, not run.

**Choice**: discarded

**Rationale**: single-voice; that line is unchanged by this PRD

### [deferred] 2026-12-25T02:51:41Z

**Decision**: A Bash grant whose command word never leads a logged `cmd` is not reported "no usage" unless some row has `decision == "allow"`. An empty log, or one with only ask/deny or `cmd`-only rows, gives an INFO "records no allow decisions" instead. The PRD defines the verdict from `cmd` alone and says "a log without it keeps the finding"; it does not specify the extra gate.

**Choice**: deferred

**Rationale**: Requirements ambiguity: the design doc chose this gate on purpose, because warden's default writes no allow rows and the PRD rule would then report used grants as unused. The code stays; the user can overrule at batch end
