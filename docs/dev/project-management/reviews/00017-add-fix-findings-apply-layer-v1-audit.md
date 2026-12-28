# Decision Audit Log: 00017-add-fix-findings-apply-layer-v1

PRD: `00017-add-fix-findings-apply-layer-v1.md`
Started: 2026-12-28T14:27:39Z
Completed: 2026-12-28T14:27:39Z
Autonomous: 16  |  Deferred: 1  |  Doubts: 0

### [autonomous] 2026-12-28T14:27:39Z

**Decision**: `_entry`, `_register` and `_hook` near-duplicate the helpers in skills/audit-tombstones/scripts/test_tombstones.py:37-49; import them as test_tombstones_reads.py already does

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-28T14:27:39Z

**Decision**: Journal destination checks compare path spellings. Apply through a config symlink, undo, then apply through the real config path on the same UTC day. The earlier undo can restore the later run's item. Compare destinations using the resolved config directory while retaining the original journal text. Test both spellings across runs.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-28T14:27:39Z

**Decision**: A partial journal write followed by an error can leave a fragment containing the quoted destination. Adding the printed recovery line then makes `_restore` reject it as a duplicate. Preserve the original journal size and remove the incomplete append under the lock, reporting any rollback failure. Test a short write followed by `ENOSPC` and recovery.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-28T14:27:39Z

**Decision**: `_move` loses the recovery line when rename succeeds but a subsequent presence check raises `OSError`. The item can be in trash without a journal entry or recovery instructions. Separate rename failure from verification failure and report the possible move and recovery line. Test a failing post-rename `lstat`.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-28T14:27:39Z

**Decision**: `main` accepts a nonexistent project directory. A typo silently removes the project's settings and hook definitions from the safety checks. Require an existing project directory before any mode and test missing directories and dangling links.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-28T14:27:39Z

**Decision**: Default `os.makedirs` permissions can widen access to trashed files. With a searchable config directory, private `hooks` directory and umask `022`, a readable hook becomes accessible through newly created trash directories. Create private trash directories and refuse an existing destination hierarchy that would widen access. Test directory modes.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-28T14:27:39Z

**Decision**: R1, R2, R5, R6, R9, R10: supported findings of cycle 1

**Choice**: rework tasks 9 and 10

**Rationale**: R2, R9 and R10 were reproduced with a probe, the others confirmed by reading. R10 is limited to private folders (0700) that the tool itself creates: a refusal of an existing trash folder would block every move after another audit made that folder

### [autonomous] 2026-12-28T14:27:39Z

**Decision**: R3: the journal path can be renamed before the lock

**Choice**: discarded

**Rationale**: accepted risk in the design: another program that writes in the config dir during a run; a replaced or deleted journal is caught by st_nlink

### [autonomous] 2026-12-28T14:27:39Z

**Decision**: R4: undo reports nothing to do before it checks the source parent

**Choice**: discarded

**Rationale**: the undo state table of the design puts this row first, and the message says that the trash holds nothing, so nothing is concealed

### [autonomous] 2026-12-28T14:27:39Z

**Decision**: R7: the apply search leaves out paths that the run already moved

**Choice**: discarded

**Rationale**: the design states the same exclusion set for plan and apply; it matters only when another program recreates a file during the run, an accepted risk

### [autonomous] 2026-12-28T14:27:39Z

**Decision**: R8: a dangling hooks link to the absent journal is by hand in the plan and clear in the apply

**Choice**: discarded

**Rationale**: the design allows an apply to do what passes every check live; the new journal is empty and names nothing

### [autonomous] 2026-12-28T14:27:39Z

**Decision**: R11 to R23 and R25 to R31: medium and low findings with one voice

**Choice**: discarded

**Rationale**: single-voice rule of the gate; each one is in the ledger

### [autonomous] 2026-12-28T14:27:39Z

**Decision**: The `_restore` half of the spelling fix has no test. In a temp copy, reverting it to `destination.casefold()` still passed all fix-findings tests (1029 passed, 1 skipped). Add an undo test where a hand-written line names the same trash path through another spelling of the config dir, and expect "another line names this trash path" // The alias regression test never exercises the new duplicate-destination check in `_restore`. Its second undo takes the source-present, destination-absent branch. Add a fixture with the destination still present and another journal line naming it through a config alias. Assert refusal and unchanged files.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-28T14:27:39Z

**Decision**: `test_fragment_that_cannot_be_taken_back_is_said` does not check that the fragment is reported: `assert set(outputs[1]) - set(outputs[0])` accepts any difference. In a temp copy, a bare `os.ftruncate` with no fragment message (the truncate error replaces the disk-full error) still passed all 53 tests of the file. Assert that the failing-truncate run's stderr holds "No space left on device" and "a fragment of the line" // `test_fragment_that_cannot_be_taken_back_is_said` accepts any difference between two output sets. An unrelated diagnostic satisfies the assertion. Keep the failed-truncation case and assert the recovery warning directly. The preceding test already covers successful truncation.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-28T14:27:39Z

**Decision**: R3 and R4 of cycle 2: another journal line or a leftover fragment that names the trash path makes undo refuse

**Choice**: discarded

**Rationale**: The undo state table of the design asks for this refusal. Probed: undo prints the line in the way, nothing is lost, and undo works after that line is removed

### [autonomous] 2026-12-28T14:27:39Z

**Decision**: R5 to R9 of cycle 2: medium and low findings with one voice

**Choice**: discarded

**Rationale**: Single-voice rule of the gate; each one is in the ledger

### [deferred] 2026-12-28T14:27:39Z

**Decision**: The non-ASCII undo test disables UTF-8 mode and locale coercion. Run `test_non_ascii_config_dir_is_read_as_utf8_in_an_ascii_locale` on Linux with Python 3.9 and an ASCII filesystem encoding. Check whether surrogate-escaped command-line paths trigger `_is_unsafe` before undo.

**Choice**: deferred

**Rationale**: One voice, so the gate allows no task. The finding is supported: an ASCII-decoded config dir counts as unsafe (probed), so this test exits 2 on Linux and the CI run of the pull request would be red. Not run on Linux.
