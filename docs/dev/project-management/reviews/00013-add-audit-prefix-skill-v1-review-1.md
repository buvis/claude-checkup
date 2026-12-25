---
prd: docs/dev/project-management/prds/wip/00013-add-audit-prefix-skill-v1.md
review: 1
date: 2026-12-25
head_sha: 87b7fd9e9c762a809085ee9c3763cc019a8b3469
codex_thread_id: 01a2aa8e-bb12-7743-8483-b634d8592aac
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 8f72130f
  carl: 7a54779d
---

# Review: 00013-add-audit-prefix-skill-v1

Diff range: `ebdb8dfc82e79d8d5a0e847b62de0325c129f5e2..87b7fd9e9c762a809085ee9c3763cc019a8b3469`

codex_rung_guard: not fired

## Review Summary

Reviewed: 3 completed tasks against PRD 00013. No critical finding, 6 high.

- Alice, Blake and Bob (codex, inlined prompt) completed. Context pack: ok.
- Carl failed twice with exit 1: backend copilot, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- **Consolidation was corrected model-side.** `consolidate_findings.py` printed 34 rows. It folded Blake's usage-validation finding into the settings.json row and left paraphrases of one defect in separate rows (history row, symlink, final newline, JSONL reader, README, stdin). The table below pairs them by hand.
- Severity of a merged row is the highest that a reviewer gave it.
- No reviewer ran a live `claude` probe. The PRD leaves that run to the user.
- The mechanical checks raised no line. The fail-first replay could not collect the two test files at the base commit, because the script did not exist there.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [3/3] | 🟠 | A first run (no history row for the project) over the budget emits INFO plus MEDIUM, but the PRD says the first run "records baseline and reports INFO only". Report only the INFO baseline finding on a first run, and say in its text when the baseline exceeds the budget. Correct the test that pins the deviation (test_audit_prefix.py:140) and the severity text in SKILL.md. | skills/audit-prefix/scripts/audit_prefix.py:120 | 1 | ALICE, BLAKE, BOB |
| R2 | [3/3] | 🟡 | A malformed or oddly shaped `settings.json` breaks the whole measurement although the columns are best-effort. Malformed JSON gives exit 1 with no history row after the paid probe, and the error does not name the file; `[]`, `{"enabledPlugins": null}` or `{"enabledPlugins": []}` gives an uncaught AttributeError traceback. Handle it inside `_columns`: count 0 plugins, warn on stderr with the file path, keep the measurement, and test each shape. | skills/audit-prefix/scripts/audit_prefix.py:99 | 1 | ALICE, BLAKE, BOB |
| R3 | [3/3] | 🟡 | ProbeError drops the captured output of claude, so an expired login, a quota or a network failure shows only "non-zero exit status 1". Append a bounded tail of the child's stderr (stdout when stderr is empty) to the message, and test it. | skills/audit-prefix/scripts/audit_prefix.py:49 | 2 | ALICE, BLAKE, BOB |
| R4 | [3/3] | 🟡 | Another session that starts in the same project during the probe can own the newest new transcript and be recorded silently as the probe's value. Nothing ties the file to the probe's session id. The PRD pins both the command line and the newest-transcript rule, so a reliable fix needs a contract change. | skills/audit-prefix/scripts/audit_prefix.py:50 | 2 | ALICE, BLAKE, BOB |
| R5 | [2/3] | 🟠 | Nonsense usage is accepted as a measurement: `true` records 1, -5 records -5, and both corrupt the history baseline. Require nonnegative integers, excluding booleans, and a positive total. Add regression cases for a boolean and a negative count. | skills/audit-prefix/scripts/audit_prefix.py:87 | 1 | BLAKE, BOB |
| R6 | [2/3] | 🟠 | A previous history row for the same project with missing or wrong-typed `tokens` or `ts` raises KeyError or TypeError after the new row is appended: the run shows a traceback and no report, and the next run compares against the new row, so the creep is never reported. Use as previous only a row with a valid integer `tokens` and string `ts`, and build the report before the append. Add a test for each bad shape. | skills/audit-prefix/scripts/audit_prefix.py:178 | 1 | BLAKE, BOB |
| R7 | [2/3] | 🟡 | The transcript dir is encoded from `absolute()`/`abspath`, not the real path. The child started in a symlinked cwd sees the physical path, so with a symlinked `--project` or config dir every probe ends "wrote no transcript" after a paid API call, and --skip-probe finds none or an old one. Resolve the path before encoding it (transcript and memory lookup) and add a symlink test. | skills/audit-prefix/scripts/audit_prefix.py:40 | 2 | ALICE, BLAKE |
| R8 | [2/3] | 🟡 | `_json_objects` reimplements `iter_jsonl_numbered` from lib/claude_paths.py, and it loads and parses the entire transcript to get the first assistant message. Read the history with the shared helper, and stop the transcript read at the first assistant record. | skills/audit-prefix/scripts/audit_prefix.py:67 | 1 | ALICE, BOB |
| R9 | [2/3] | 🟡 | If the history file ends without a newline, the next row is glued to that line. Both become unparseable and are skipped silently, so the next run can report a fresh baseline and hide creep. Insert a newline first when the file does not end with one, and test it. | skills/audit-prefix/scripts/audit_prefix.py:189 | 1 | BLAKE, BOB |
| R10 | [2/3] | 🟡 | README says the orchestrator "runs them all", but the `audit-claude-config` registry does not include `audit-prefix`. The PRD does not ask for that wiring, so qualify the README text (line 6 and the orchestrator row) to say that `audit-prefix` runs on its own because its probe costs an API call. | README.md:6 | 3 | ALICE, BOB |
| R11 | [2/3] | ⚪ | The probe inherits the caller's stdin. If stdin is a pipe, `claude -p` can wait on it or add its content to the prompt, which changes the measurement. Pass `stdin=subprocess.DEVNULL` and assert it in the probe test. | skills/audit-prefix/scripts/audit_prefix.py:44 | 2 | BLAKE, BOB |
| R12 | [1/3] | 🟠 | Malformed JSON lines are silently discarded, so a damaged first assistant record causes measurement of a later turn. Reject a malformed nonblank transcript line that comes before the first assistant message (exit 1, message on stderr, no history row) and test this sequence. The history reader stays tolerant. | skills/audit-prefix/scripts/audit_prefix.py:72 | 1 | BOB |
| R13 | [1/3] | 🟠 | A newly appearing transcript with an old modification time qualifies as fresh. Record the probe start time and enforce the modification-time requirement. | skills/audit-prefix/scripts/audit_prefix.py:50 | 2 | BOB |
| R14 | [1/3] | 🟠 | The probe checks for transcripts only once after the subprocess exits. A delayed transcript can cause premature failure. Poll until the original 120-second deadline. | skills/audit-prefix/scripts/audit_prefix.py:50 | 2 | BOB |
| R15 | [1/3] | 🟡 | No test covers finding lines in the text report, which is the default mode the skill runs. Add a text-mode test that asserts severity, title and fix. | skills/audit-prefix/scripts/audit_prefix.py:155 | 1 | ALICE |
| R16 | [1/3] | 🟡 | No budget is stored and read back, although the success metric says "compares against a stored budget". The fix text omits the history note that the Risks section requires. | skills/audit-prefix/scripts/audit_prefix.py:124 | 1 | BLAKE |
| R17 | [1/3] | 🟡 | The JSON report omits the mode field that the history row records. | skills/audit-prefix/scripts/audit_prefix.py:195 | 1 | BOB |
| R18 | [1/3] | 🟡 | The history fixture runs the production CLI against a scratch ledger to manufacture expected input. Write independent history rows directly. | skills/audit-prefix/scripts/test_audit_prefix.py:75 | 1 | BOB |
| R19 | [1/3] | 🟡 | The subprocess mock sleeps twice per invocation. Use controlled timestamps instead. | skills/audit-prefix/scripts/test_probe.py:48 | 2 | BOB |
| R20 | [1/3] | ⚪ | `previous` ignores `mode`, so a --skip-probe row becomes the baseline for the next probe run. | skills/audit-prefix/scripts/audit_prefix.py:179 | 1 | BLAKE |
| R21 | [1/3] | ⚪ | SKILL.md gives no tool timeout. The Bash tool default (120s) equals the probe timeout, so the harness can kill a slow probe before the script prints its own error. | skills/audit-prefix/SKILL.md:19 | 3 | BLAKE |
| R22 | [1/3] | ⚪ | JSON output carries no "estimate" label on `columns`; only the text report has it. | skills/audit-prefix/scripts/audit_prefix.py:194 | 1 | BLAKE |
| R23 | [1/3] | ⚪ | `skill_count` also counts hidden directories, unlike the `skills/*/` shell glob. | skills/audit-prefix/scripts/audit_prefix.py:108 | 1 | BLAKE |
| R24 | [1/3] | ⚪ | Growth from 40,000 to 44,001 tokens triggers LOW but displays +10%. | skills/audit-prefix/scripts/audit_prefix.py:133 | 1 | BOB |
| R25 | [1/3] | ⚪ | The marketplace description still says "6 audit skills" although this diff makes it seven. | .claude-plugin/marketplace.json:10 | 3 | ALICE |
| R26 | [1/3] | ⚪ | Confirm the standalone skill validation acceptance gate with validate_skill.py. | skills/audit-prefix/SKILL.md:1 | 3 | BOB |
| R27 | [1/3] | ⚪ | Historical attribution changes cannot be reconstructed because the prescribed five-field ledger excludes component measurements. | skills/audit-prefix/scripts/audit_prefix.py:181 | general | BOB |

## Alice

Nine findings: R1 (raised at low), R2, R3, R4, R7, R8, R10, R15 and R25.

R1: fail
R2: pass
R3: pass
R4: pass
R6: pass
R7: fail
R8: pass
R9: fail
R10: fail
R11: pass
R12: pass
R13: pass

## Blake

Fourteen findings: R1 to R7, R9, R11, R16 and R20 to R23.

B1: fail
B2: pass
B3: pass
B4: pass
B5: pass
B6: pass
B7: pass
B8: pass
B9: pass
B10: pass
B11: pass
B12: pass
B13: pass
B14: fail
B15: pass
B16: pass
B17: pass
B18: pass
B19: pass

## Bob

FIX: R1, R5, R6, R12, R13 and R14 at high; R2, R8, R9, R17, R18 and R19 at medium; R3, R11 and R24 at low.

VERIFY: R10 and R26.

KNOWN: R4 and R27.

R1: fail
R2: fail
R3: pass
R4: pass
R6: pass
R7: fail
R8: pass
R9: fail
R10: fail
R11: pass
R12: pass
R13: pass

D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

Verdict: 27 findings
Tests: 1117 passed, 0 failed, 0 skipped (reused from last-verification.json at cb45c01)
