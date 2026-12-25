# Decision Audit Log: 00009-fix-false-audit-signals-v1

PRD: `00009-fix-false-audit-signals-v1.md`
Started: 2026-12-25T21:07:09Z
Completed: 2026-12-25T21:07:09Z
Autonomous: 19  |  Deferred: 0  |  Doubts: 0

### [autonomous] 2026-12-25T21:07:09Z

**Decision**: R5: Existing files are reported as missing: the path token stops at `(` `)` `,` `;` or an apostrophe, so existing `report(1).txt` and `a,b.txt` give LOW "missing path .../report" and ".../a" (reproduced with mocked stat/listdir). The sibling fallback only covers names cut at a space

**Choice**: discard

**Rationale**: single-voice; the reviewed design records names cut at these delimiters as an accepted limit

### [autonomous] 2026-12-25T21:07:09Z

**Decision**: R6: Missing cited paths are silently skipped when written as `**~/x**`, `_~/x_`, `<~/x>`, `{~/x}`, `file:~/x`, or followed by `?` (all reproduced, no finding). SKILL.md Step 3 now has the model review only flagged paths, so nothing else catches these

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T21:07:09Z

**Decision**: R7: Spec requires the citing line quoted verbatim in each contradiction finding, but a second or later missing path on a line gets only "cited on the same line as X". Findings sort by title, so it can appear before or apart from the one holding the quote, and a test pins this behaviour (skills/audit-filesystem/scripts/test_memory_paths.py:94)

**Choice**: discard

**Rationale**: single-voice; the reviewed design quotes each citing line once and points further tokens to it

### [autonomous] 2026-12-25T21:07:09Z

**Decision**: R8: Archive discovery can raise PermissionError on Python 3.9 when an archive symlink points inside an inaccessible directory. Handle the failed probe explicitly and test that the audit continues without recommending an unverified destination.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T21:07:09Z

**Decision**: R9: The symlink test accepts either the original or resolved source path, although the contract requires the original. Replace the either-or assertion with `assert source == str(pdir)`.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T21:07:09Z

**Decision**: R10: No test covers multiple candidates in one whitespace-delimited chunk. Add `[~/gone/a.md](~/gone/b.md)` and assert both findings and their citation text.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T21:07:09Z

**Decision**: R11: The recorded assumptions identify a conflict between the prescribed plain `mv` and the cleanup convention requiring `mv -n`. Compare both generated commands with the PRD 00001 collision rule using an existing same-named empty destination directory.

**Choice**: discard

**Rationale**: single-voice; checked in cycle 1: plain mv replaces an empty destination dir and refuses a non-empty one, so nothing is lost; the design pins plain mv

### [autonomous] 2026-12-25T21:07:09Z

**Decision**: R12: The new memory activity probe inherits the previously recorded malformed-index risk. Run `check_memory` with a valid memory and separately an undecodable index and an index containing `"entries": 1`. Check that both audits complete.

**Choice**: discard

**Rationale**: single-voice; checked in cycle 1: both audits crash on such an index, but check_projects reads the same index first and already crashed on it before this PRD; the design puts it out of scope

### [autonomous] 2026-12-25T21:07:09Z

**Decision**: R13: [MECH] Three touched tests pass against the base revision. They preserve index precedence, project isolation and top-level transcript selection. These behaviors predate the dormancy fix.

**Choice**: discard

**Rationale**: the tests guard behavior that must not change and pass on the old code by design

### [autonomous] 2026-12-25T21:07:09Z

**Decision**: R14: [MECH] Nine touched cases pass against the base revision. They preserve existing dormancy, unresolved-source and age-window behavior outside the changed verdicts.

**Choice**: discard

**Rationale**: the tests guard behavior that must not change and pass on the old code by design

### [autonomous] 2026-12-25T21:07:09Z

**Decision**: R15: [MECH] Four touched cases pass against the base revision. Empty-project handling and the audit's read-only behavior predate the fix-text change.

**Choice**: discard

**Rationale**: the tests guard behavior that must not change and pass on the old code by design

### [autonomous] 2026-12-25T21:07:09Z

**Decision**: R16: The loop variable `age` shadows the parametrized `age` argument of the same test; rename it to `transcript_age`

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T21:07:09Z

**Decision**: R17: Carve-outs the spec does not list: absolute paths under /tmp, /private/tmp and /var/folders (outside the config dir), single-segment absolute paths, and paths whose first directory does not exist are never checked. A removed scratch or spike dir in temp is therefore never flagged, and SKILL.md does not mention these limits

**Choice**: discard

**Rationale**: single-voice; the reviewed design lists these skip rules

### [autonomous] 2026-12-25T21:07:09Z

**Decision**: R18: Memory files are stat'ed and read with no error guard: a dangling `*.md` symlink, an unreadable file, or a directory named `*.md` crashes the whole filesystem audit instead of being reported (conventions.md "Skipped-input contract"). This looks older than this change (read from the code, not reproduced)

**Choice**: discard

**Rationale**: single-voice; older than this PRD

### [autonomous] 2026-12-25T21:07:09Z

**Decision**: R19: A directory named `*.jsonl` contributes its mtime as activity. The reviewed design explicitly includes every matching entry and records this limitation, so changing the selection rule exceeds the approved contract.

**Choice**: discard

**Rationale**: single-voice; the reviewed design records it as an accepted limit

### [autonomous] 2026-12-25T21:07:09Z

**Decision**: SKILL.md Step 4 still says to offer `projects-archive/` in the config dir or the trash root, but the new `fix` prefers the `projects-archive/` beside a symlinked projects target (skills/audit-filesystem/scripts/checks_projects.py:34); in that setup, the one the PRD cites, a model following Step 4 can pick another destination than the fix, so add a sentence that the destination comes from the finding's `fix` and keep the sentence pinned by lib/tests/test_cleanup_contract.py

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T21:07:09Z

**Decision**: Trailing ASCII ellipsis is stripped before the template check (skills/audit-filesystem/scripts/checks_memory.py:70), so an elided path such as `~/Library/zz-nope-...` is reported LOW as missing `~/Library/zz-nope-` while the same text ending in `…` is skipped (reproduced with `_missing_paths`); check `...` on the raw `match.group()` before the rstrip and add a trailing-ellipsis case to the skipped-lines test

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T21:07:09Z

**Decision**: The `mv` command string is built twice (lines 37 and 42); set `dest = archive or config / "_checkup_trash" / today / "projects"`, build `move` once, and prefix `mkdir -p {quote(str(dest))} && ` only when `archive` is None

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T21:07:09Z

**Decision**: The age threshold lookup repeats inside a nested f-string. Bind the threshold once inside the active project/user branch and reuse it for comparison and reporting.

**Choice**: auto-fixed

**Rationale**: fixed by review-close
