# Decision Audit Log: 00011-add-audit-spend-skill-v1

PRD: `00011-add-audit-spend-skill-v1.md`
Started: 2026-12-25T21:39:28Z
Completed: 2026-12-25T21:39:28Z
Autonomous: 33  |  Deferred: 0  |  Doubts: 0

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: How does audit-spend count a turn, and how does it find the running session?

**Choice**: One turn is one unique message.id (139537 of 239531 real assistant rows repeat usage). The canary uses CLAUDE_CODE_SESSION_ID when set; no scanned project or no usable turn is always an error exit.

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: R1: An unreadable directory under `projects/` is dropped silently because `Path.glob` swallows the PermissionError. A probe with one readable and one chmod-000 project exited 0 with `projects: 1`, `unreadable_files: []` and no INFO finding, which breaks the skipped-input contract. Walk in a way that surfaces directory errors (for example `os.walk` with `onerror`), record them in `unreadable_files`, and add a test

**Choice**: auto-fix

**Rationale**: 3 of 3 reviewers; additive or mechanical fix

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: R2: The `box` fixture is defined identically in both new test files. Define it once in the skill's `conftest.py` and remove both copies

**Choice**: auto-fix

**Rationale**: 2 of 3 reviewers; additive or mechanical fix

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: R3: `--budget-prefix` accepts 0 and negative values (`--days` is validated, this flag is not), which yields a meaningless MEDIUM finding

**Choice**: auto-fix

**Rationale**: 2 of 3 reviewers; additive or mechanical fix

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: R4: The new Step 5 rule that blocks "Setup is clean" on skipped audit-spend input has no test, so deleting it leaves the suite green. Add an `audit-spend` case (`unparseable_lines`, `invalid_usage_rows`, `unreadable_files`) to the parametrized Step 5 conditions in `lib/tests/test_skipped_input_contract.py`, which already pins the other audits' lines

**Choice**: auto-fix

**Rationale**: 2 of 3 reviewers; additive or mechanical fix

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: R5: The canary only proves that a file named for the running session exists: `session_ids` is filled before the file is parsed, so a running transcript with zero usable turns (unreadable, or schema drift such as a changed `type` value, which line 92 skips uncounted) still passes while older sessions supply the report

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: R6: Flooring the median before comparison suppresses a genuine budget breach. Contexts of 50000 and 50001 have a median of 50000.5. Preserve the exact median for metrics and comparison, round only the title and add a boundary test.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: R7: An invalid first main turn disappears before boot detection. A pre-window turn with missing usage followed by a valid recent turn incorrectly contributes boot context. Track the first main turn independently of usage validity and test this sequence.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: R8: The single-session finding reports only a percentage and never identifies the largest session. Include its project and session in the fix text, preserving the required title, and assert both identifiers in the existing test.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: R9: Direct report writes can truncate the previous same-day report before a write failure. Write a temporary sibling, replace the target after success and test that a failed write preserves the previous report.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: R10: Raw model and path values containing pipes or newlines break Markdown tables. Escape cell delimiters and normalize line breaks during rendering. Add a fixture containing both characters.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: R11: No test renders the report with no first-turn context, so the `n/a` cells for median and p90 are never exercised

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: R12: The canary is skipped when `CLAUDE_CODE_SESSION_ID` is unset or empty, and nothing in `scanned` says it did not run

**Choice**: discard

**Rationale**: single-voice; the plan decision says that the canary applies only when the variable is set

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: R13: Error exits discard the fail-loud counters: if every row is invalid, stderr says only "no usable turn in the window" and gives no unparseable, invalid-usage or unreadable counts

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: R14: The PRD structure says SKILL.md does "present + offer" in the audit-filesystem shape, but it has no offer step (the PRD also says there is no consent path, so the intent is ambiguous)

**Choice**: discard

**Rationale**: single-voice; the PRD says that there is no consent path, so there is nothing to offer

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: R15: The report labels every share as Opus-weighted, although model mix and sidechain turn share use turn counts. Distinguish weighted spend shares from turn shares in the explanatory sentence.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: R16: The 100000-turn fixture does not establish performance over the approximately 5 GB real window. Run `time python3 skills/audit-spend/scripts/audit_spend.py --json-only` against the real configuration and confirm exit 0 within 60 seconds.

**Choice**: discard

**Rationale**: checked in cycle 1: exit 0 in 12.1 s on the real config dir (4602 files, 95237 turns)

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: R17: Confirm the authoring acceptance gate by running `python3 skills/audit-authoring/scripts/validate_skill.py skills/audit-spend` and checking for success.

**Choice**: discard

**Rationale**: checked in cycle 1: validate_skill.py reports that the skill is valid

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: An unreadable directory under `projects/` is dropped silently because `Path.glob` swallows the PermissionError. A probe with one readable and one chmod-000 project exited 0 with `projects: 1`, `unreadable_files: []` and no INFO finding, which breaks the skipped-input contract. Walk in a way that surfaces directory errors (for example `os.walk` with `onerror`), record them in `unreadable_files`, and add a test

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: The `box` fixture is defined identically in both new test files. Define it once in the skill's `conftest.py` and remove both copies

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: `--budget-prefix` accepts 0 and negative values (`--days` is validated, this flag is not), which yields a meaningless MEDIUM finding

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: The new Step 5 rule that blocks "Setup is clean" on skipped audit-spend input has no test, so deleting it leaves the suite green. Add an `audit-spend` case (`unparseable_lines`, `invalid_usage_rows`, `unreadable_files`) to the parametrized Step 5 conditions in `lib/tests/test_skipped_input_contract.py`, which already pins the other audits' lines

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: R1: The unreadable-directory fix misses a symlinked project whose target cannot be stat'ed: `project.is_dir()` returns False on Python 3.14 (in the CI matrix), so the project is dropped silently (probe: exit 0, `projects: 1`, `unreadable_files: []`), and on 3.9 the same input aborts the whole audit with exit 1; drop the `is_dir()` filter, walk every `root.glob("*")` entry, have `record` ignore only `NotADirectoryError` and `FileNotFoundError`, and add a test

**Choice**: tail-sweep

**Rationale**: 2 of 3 reviewers; swept after convergence

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: R2: One invalid UTF-8 byte is not skipped as one bad line. The decode error aborts the file read and drops the valid lines around it. Probe: one bad byte on line 3 of a 203-line transcript lost all 202 good turns and the run exited 1 with "no usable turn". The spec says to skip unparseable lines and count them.

**Choice**: discard

**Rationale**: single-voice; the file is listed in unreadable_files, so the loss is reported

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: R3: The canary passes on the running session's file name alone, because the id is recorded before the file is read. Probes: an unreadable current transcript, one with drifted usage fields, and one with a renamed row type all exited 0 when an older session still parsed. The renamed-type case raised no counter or finding at all. The spec expects schema drift to fail loud.

**Choice**: discard

**Rationale**: single-voice; re-raise of cycle 1 finding R5, already settled

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: R4: Directory errors accumulate in filesystem traversal order before transcript paths are sorted. Multiple unreadable directories can produce different JSON and Markdown ordering for identical inputs. Sort `unreadable_files` by path before reporting and test reversed traversal order.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: R5: The Step 5 test still passes if both `or` operators become `and`, allowing incomplete scans to receive a clean verdict. Pin both disjunctions in the spend condition patterns.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: R6: No test pins that symlinked project directories are still scanned, although the new walk depends on it (comment at line 151); replacing the per-project walk with `os.walk(root)` would silently drop them, so add a test that symlinks a project directory into `projects/` and asserts its turns are counted

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: R7: A token count too large for a float passes row validation and then crashes the whole audit ("int too large to convert to float", exit 1). It is not counted as one invalid usage row.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: R8: A message id copied into a second transcript is credited to whichever path sorts first, not to the original session. With random session ids, top-session and single-session shares can name the copy instead of the source.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: R9: The unreadable-directory test depends on `chmod(0)`, which does not prevent privileged runners from reading the directory. Mock `os.scandir` to raise `PermissionError` for the selected directory while preserving real traversal elsewhere.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: R10: Dispatch IDs `aff9f8b5` and `f5c476c0` each have two completion records with conflicting durations in both metrics files. The Autopilot metrics writer is outside this PRD's scope.

**Choice**: discard

**Rationale**: single-voice; the autopilot metrics writer is out of scope for this PRD

### [autonomous] 2026-12-25T21:39:28Z

**Decision**: The unreadable-directory fix misses a symlinked project whose target cannot be stat'ed: `project.is_dir()` returns False on Python 3.14 (in the CI matrix), so the project is dropped silently (probe: exit 0, `projects: 1`, `unreadable_files: []`), and on 3.9 the same input aborts the whole audit with exit 1; drop the `is_dir()` filter, walk every `root.glob("*")` entry, have `record` ignore only `NotADirectoryError` and `FileNotFoundError`, and add a test

**Choice**: auto-fixed

**Rationale**: fixed by review-close
