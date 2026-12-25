# Decision Audit Log: 00013-add-audit-prefix-skill-v1

PRD: `00013-add-audit-prefix-skill-v1.md`
Started: 2026-12-25T00:40:14Z
Completed: 2026-12-25T00:40:14Z
Autonomous: 37  |  Deferred: 1  |  Doubts: 0

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R1: A first run (no history row for the project) over the budget emits INFO plus MEDIUM, but the PRD says the first run "records baseline and reports INFO only". Report only the INFO baseline finding on a first run, and say in its text when the baseline exceeds the budget. Correct the test that pins the deviation (test_audit_prefix.py:140) and the severity text in SKILL.md.

**Choice**: auto-fix (rework task)

**Rationale**: The PRD sentence on first runs is specific, so it wins over the general budget rule

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R2: A malformed or oddly shaped `settings.json` breaks the whole measurement although the columns are best-effort. Malformed JSON gives exit 1 with no history row after the paid probe, and the error does not name the file; `[]`, `{"enabledPlugins": null}` or `{"enabledPlugins": []}` gives an uncaught AttributeError traceback. Handle it inside `_columns`: count 0 plugins, warn on stderr with the file path, keep the measurement, and test each shape.

**Choice**: auto-fix (rework task)

**Rationale**: Mechanical fix, reproduced by two reviewers

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R3: ProbeError drops the captured output of claude, so an expired login, a quota or a network failure shows only "non-zero exit status 1". Append a bounded tail of the child's stderr (stdout when stderr is empty) to the message, and test it.

**Choice**: auto-fix (rework task)

**Rationale**: Mechanical fix

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R5: Nonsense usage is accepted as a measurement: `true` records 1, -5 records -5, and both corrupt the history baseline. Require nonnegative integers, excluding booleans, and a positive total. Add regression cases for a boolean and a negative count.

**Choice**: auto-fix (rework task)

**Rationale**: Mechanical fix, reproduced

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R6: A previous history row for the same project with missing or wrong-typed `tokens` or `ts` raises KeyError or TypeError after the new row is appended: the run shows a traceback and no report, and the next run compares against the new row, so the creep is never reported. Use as previous only a row with a valid integer `tokens` and string `ts`, and build the report before the append. Add a test for each bad shape.

**Choice**: auto-fix (rework task)

**Rationale**: Mechanical fix, reproduced

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R7: The transcript dir is encoded from `absolute()`/`abspath`, not the real path. The child started in a symlinked cwd sees the physical path, so with a symlinked `--project` or config dir every probe ends "wrote no transcript" after a paid API call, and --skip-probe finds none or an old one. Resolve the path before encoding it (transcript and memory lookup) and add a symlink test.

**Choice**: auto-fix (rework task)

**Rationale**: Mechanical fix; replaces the recorded assumption that symlinks are not resolved

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R8: `_json_objects` reimplements `iter_jsonl_numbered` from lib/claude_paths.py, and it loads and parses the entire transcript to get the first assistant message. Read the history with the shared helper, and stop the transcript read at the first assistant record.

**Choice**: auto-fix (rework task)

**Rationale**: Reuse named in the task description

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R9: If the history file ends without a newline, the next row is glued to that line. Both become unparseable and are skipped silently, so the next run can report a fresh baseline and hide creep. Insert a newline first when the file does not end with one, and test it.

**Choice**: auto-fix (rework task)

**Rationale**: Mechanical fix

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R10: README says the orchestrator "runs them all", but the `audit-claude-config` registry does not include `audit-prefix`. The PRD does not ask for that wiring, so qualify the README text (line 6 and the orchestrator row) to say that `audit-prefix` runs on its own because its probe costs an API call.

**Choice**: auto-fix (rework task)

**Rationale**: The claim is false: skills/audit-claude-config/SKILL.md has no audit-prefix entry

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R11: The probe inherits the caller's stdin. If stdin is a pipe, `claude -p` can wait on it or add its content to the prompt, which changes the measurement. Pass `stdin=subprocess.DEVNULL` and assert it in the probe test.

**Choice**: auto-fix (rework task)

**Rationale**: Mechanical fix

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R12: Malformed JSON lines are silently discarded, so a damaged first assistant record causes measurement of a later turn. Reject a malformed nonblank transcript line that comes before the first assistant message (exit 1, message on stderr, no history row) and test this sequence. The history reader stays tolerant.

**Choice**: auto-fix (rework task)

**Rationale**: Mechanical fix; unparseable usage must be loud per the PRD

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R13: A newly appearing transcript with an old modification time qualifies as fresh. Record the probe start time and enforce the modification-time requirement.

**Choice**: discarded

**Rationale**: The code compares the directory listing before and after the probe, so a counted file did not exist when the probe started; an old mtime needs another tool to copy a transcript in with preserved times during the probe

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R14: The probe checks for transcripts only once after the subprocess exits. A delayed transcript can cause premature failure. Poll until the original 120-second deadline.

**Choice**: discarded

**Rationale**: subprocess.run returns after the claude process, the writer of the transcript, has exited, so there is no later writer to wait for; a missing file is the loud failure the PRD asks for

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R15: No test covers finding lines in the text report, which is the default mode the skill runs. Add a text-mode test that asserts severity, title and fix.

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R16: No budget is stored and read back, although the success metric says "compares against a stored budget". The fix text omits the history note that the Risks section requires.

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R17: The JSON report omits the mode field that the history row records.

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R18: The history fixture runs the production CLI against a scratch ledger to manufacture expected input. Write independent history rows directly.

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R19: The subprocess mock sleeps twice per invocation. Use controlled timestamps instead.

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R20: `previous` ignores `mode`, so a --skip-probe row becomes the baseline for the next probe run.

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R21: SKILL.md gives no tool timeout. The Bash tool default (120s) equals the probe timeout, so the harness can kill a slow probe before the script prints its own error.

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R22: JSON output carries no "estimate" label on `columns`; only the text report has it.

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R23: `skill_count` also counts hidden directories, unlike the `skills/*/` shell glob.

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R24: Growth from 40,000 to 44,001 tokens triggers LOW but displays +10%.

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R25: The marketplace description still says "6 audit skills" although this diff makes it seven.

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R26: Confirm the standalone skill validation acceptance gate with validate_skill.py.

**Choice**: discarded

**Rationale**: Ran in this cycle: `validate_skill.py skills/audit-prefix` reports that the skill is valid

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R27: Historical attribution changes cannot be reconstructed because the prescribed five-field ledger excludes component measurements.

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R1: The new run_probe tests sit in the main() test file, not in the run_probe test file. They need an import-time `real_run_probe` capture (line 15) to get round the autouse stub, and they add `_fail_subprocess`, which duplicates `_fake_claude` at skills/audit-prefix/scripts/test_probe.py:41. Move the tail and stdin tests to test_probe.py, use `_fake_claude(monkeypatch, error=subprocess.CalledProcessError(1, argv, stdout, stderr))`, and delete the capture and `_fail_subprocess`.

**Choice**: tail sweep (fix task)

**Rationale**: two reviewers, mechanical test move

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R2: Probe transcript selection is racy: any `.jsonl` that appears in the project dir during the probe window is a candidate and the newest mtime wins. A session started meanwhile in the same project (likely for the default `~/.claude`) that is still writing can beat the probe's own file, so its tokens are reported and appended to history as the probe result. Nothing checks that the chosen transcript is the "reply ok" session

**Choice**: discarded

**Rationale**: settled deferral from cycle 1: the PRD pins the command and the newest-transcript rule

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R3: `_previous_row` accepts negative token counts from earlier versions. A previous value of -5 produces a false LOW finding with a negative growth percentage. Reject negative counts, preserve the existing zero-count behavior and add a regression case.

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R4: Any string qualifies as a history timestamp, including an empty string or invalid date. Validate timestamps with the shared ISO parser and test fallback to the newest valid row.

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R5: Deeply nested settings JSON raises an uncaught RecursionError after the paid probe. Catch it alongside ValueError, following lib/plugins.py:43, and test that the warning and history append survive.

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R6: Text-mode buffering can decode invalid UTF-8 beyond the first valid assistant record and reject an otherwise usable measurement. Iterate over binary lines and decode each required line separately. Add a valid first record followed by an invalid UTF-8 byte.

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R7: Fail-first replay found 15 of 49 touched cases passing against the previous revision. The trailing-garbage test also passes with the old whole-file reader. Retain compatibility cases and add a guarded iterator that fails on any read after the first assistant record.

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R8: Both symlink regression tests exercise only skip-probe mode and omit the resolved history key. Add a mocked live-probe case and assert that real and symlink paths share one history baseline.

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R9: Dispatch IDs 8f72130f and 7a54779d each have two completion records with conflicting elapsed times in both metrics files. Correcting duplicate completion recording belongs to the Autopilot metrics writer outside this PRD.

**Choice**: discarded

**Rationale**: single-voice; the metrics writer belongs to the autopilot plugin, not this repo

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: R10: `memory_bytes` looks for MEMORY.md under the encoded project path itself. Claude Code keys auto memory by git repository root, so for a `--project` that is a repo subdirectory or worktree the column silently reads 0

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T00:40:14Z

**Decision**: The new run_probe tests sit in the main() test file, not in the run_probe test file. They need an import-time `real_run_probe` capture (line 15) to get round the autouse stub, and they add `_fail_subprocess`, which duplicates `_fake_claude` at skills/audit-prefix/scripts/test_probe.py:41. Move the tail and stdin tests to test_probe.py, use `_fake_claude(monkeypatch, error=subprocess.CalledProcessError(1, argv, stdout, stderr))`, and delete the capture and `_fail_subprocess`.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [deferred] 2026-12-25T00:40:14Z

**Decision**: Another session that starts in the same project during the probe can own the newest new transcript and be recorded silently as the probe's value. Nothing ties the file to the probe's session id. The PRD pins both the command line and the newest-transcript rule, so a reliable fix needs a contract change.

**Choice**: deferred

**Rationale**: deferred by review-close
