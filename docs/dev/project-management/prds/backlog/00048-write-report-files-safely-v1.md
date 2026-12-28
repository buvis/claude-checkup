---
design: skip
eligibility: test -f docs/dev/project-management/prds/done/00018-fix-audit-accuracy-and-add-dimensions-v1.md && test -f docs/dev/project-management/prds/done/00038-correct-release-notes-before-release-v1.md && test -f docs/dev/project-management/prds/done/00039-use-real-window-and-one-budget-v1.md && test -f docs/dev/project-management/prds/done/00042-mask-secrets-in-audit-output-v1.md
default_model: opus
model_tier_rationale: a file write in an untrusted folder, where a mistake overwrites a user file
---
# The spend and frictions audits can overwrite a file outside the project, and lose their result when they cannot write

Source: agoge runs of 2026-12-27: findings 1 (high, verified, trudy), 56 (low, verified, heidi and walter) of 78 in `docs/dev/project-management/audit-results/agoge-2026-12-27.md`.

## Problem

Both audits save a report at a path in the current folder that anyone can predict. When that path, or a folder above it, is a symbolic link, the audit follows it and overwrites another file. An untrusted project can thus destroy a file of the user.

Both audits write the file before they print the result. In a folder that is read-only, the scan is good, but nothing is printed.

## Solution

One shared function writes the report. It refuses a link below the current folder and opens the file without following a link. The audits print the result first and treat a failed write as a note.

## Requirements

### Must have
- When the report path or a folder between the current folder and it is a symbolic link, no file is written, and stderr says `<audit>: report not written: <path> is a link`, with the absolute path of the link itself.
- When the report path exists and is not a regular file, for example a pipe, no file is written, and the audit does not wait.
- When the write fails for another reason, stderr says `<audit>: report not written: <error>`.
- In both cases stdout holds the complete JSON, and the exit code is 0.
- A report of the same day is overwritten, as today. A new report file is readable by its owner only (mode 0600).
- A scan that fails still ends with code 1 and an empty stdout, as today. `--json-only` still writes no file.
- The two skills say: when stderr says `report not written`, tell the user why and go on with the result.

### Nice to have
- None.

## Implementation

### Module: report writer
- **Location**: `lib/report_files.py`, `lib/tests/test_report_files.py`
- **Responsibility**: write one text file below a folder without following a link
- **Exports**: `write_report(base: Path, relative: Path, text: str) -> Path`, which raises `OSError`. It creates missing folders one by one, checks each folder below `base` and the file itself with `lstat`, and opens the file with `O_NOFOLLOW` and `O_NONBLOCK` where the system has them. `base` and the folders above it are not checked. `relative` is a constant of the caller, not absolute and without `..`
- New symbols: `write_report`, `O_NOFOLLOW`, `O_NONBLOCK`, `test_pipe_at_the_report_path_is_refused`, `test_linked_report_file_is_refused_and_its_target_is_unchanged`, `test_linked_folder_is_refused`, `test_same_day_report_is_replaced`, `test_new_report_is_private_to_its_owner`, `test_text_with_surrogates_is_written_escaped`
- **Risk**: a user who links the report folder elsewhere gets no file; the message names the link. Accepted: a process that swaps a folder for a link between the check and the write, a hard link at the report path, and an old report that keeps its mode

### Module: audits
- **Location**: `skills/audit-spend/scripts/audit_spend.py`, `skills/audit-spend/scripts/test_audit_spend.py`, `skills/audit-spend/scripts/test_audit_spend_findings.py`, `skills/audit-spend/SKILL.md`, `skills/audit-frictions/scripts/audit_frictions.py`, `skills/audit-frictions/scripts/test_audit_frictions.py`, `skills/audit-frictions/SKILL.md`, `CHANGELOG.md`
- **Responsibility**: print the result, then save it
- **Exports**: none
- New symbols: `test_result_is_printed_when_the_report_cannot_be_written`, `test_linked_report_is_not_written_and_the_result_is_printed`
- **Risk**: a failed write no longer gives code 1; the skill text covers it

### Dependencies
- report writer: No dependencies (foundation)
- audits: Depends on [report writer]

## Test Strategy

Run a test file with `uv run --with pytest python -m pytest <file> -q`. The link tests plant the link under `tmp_path` and compare the bytes of its target before and after. The read-only test skips when the user is root. A surrogate in the text is written with `backslashreplace`, as the frictions audit does today.

Evidence of the findings, as the runs recorded it:

```text
Report agoge-2026-12-27.md, finding 1. **Evidence** (verified, confirmed). `audit-spend-2026-12-27.md` was planted as a link to `victim.txt`. After `audit_spend.py` (rc 0) the first line of `victim.txt` was `# Spend audit 2026-12-27`. The master repeated it with the same result. That `git clone` delivers such a link was not shown.

Report agoge-2026-12-27.md, finding 56. **Evidence** (verified, confirmed). Working folder with mode 555: rc 1, `[Errno 13] Permission denied`, 0 bytes on stdout. With `--json-only` it works.
```

## Tasks

### Phase 0: Writer
- [ ] Add `lib/report_files.py` with its six tests. Until an audit imports the module, `test_payload_ships_no_module_that_only_tests_and_conftest_import` is red; this is expected. Acceptance: `uv run --with pytest python -m pytest lib/tests/test_report_files.py -q` passes.

### Phase 1: Audits
- [ ] Add both tests to each audit, watch them fail, then print the JSON first, with `flush=True`, and call `write_report` after it (depends on: Phase 0). Catch only `OSError` of the write. `test_report_that_cannot_be_written_is_an_error` in `test_audit_spend_findings.py` now expects code 0 and the full JSON; rename it. Acceptance: `uv run --with pytest python -m pytest skills/audit-spend skills/audit-frictions -q` passes.
- [ ] Add the sentence about `report not written` to both `SKILL.md` files, below the paragraph that names the report path (depends on: previous task). Acceptance: `rg -l "report not written" skills --glob SKILL.md` lists two files.
- [ ] Update `CHANGELOG.md` (depends on: previous task). When the Added entries of audit-spend and audit-frictions are under `[Unreleased]`: add "The saved report never follows a link." to each of the two. Acceptance: `rg -c "The saved report never follows a link" CHANGELOG.md` prints 2. Only when they are in a released section: add under Fixed "- **audit-spend**, **audit-frictions**: a report path that is a link is refused instead of overwriting the file behind it, and a report that cannot be written no longer loses the result." Acceptance: `rg -c "a report path that is a link is refused" CHANGELOG.md` prints 1.

## Success Criteria

- The checks of all tasks pass, and `dev/bin/release-checks` passes.
