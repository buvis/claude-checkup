---
design: skip
default_model: sonnet
model_tier_rationale: transcription - both edits and both tests are given as final text, and each test fails loudly on a wrong edit
ledger: deferred/202612251821-deferred.json
ledger_key: ec49037e9f5a ae068ef3a0f7
source_prd: 00016-add-audit-references-skill-v1.md
severity: high
---

# Keep Shell Commands Out Of Reference Pointers

Source: `docs/dev/project-management/reviews/00016-add-audit-references-skill-v1-review-2.md`, deferred at the rework cap of PRD 00016 in batch 202612251821 (stall site cap_regression, rework commit abe05d4). This PRD is the promoted form of triage stubs 00031 and 00032 and owns their ledger keys. PRD 00016 stays in `hold/` until this PRD is done.

## Overview

### Problem Statement
PRD 00016 is on master with two open review findings.

1. HIGH (2 of 3 reviewers). `_exec_targets` in `skills/audit-references/scripts/hook_commands.py:117-125` keeps a whole args element as one pointer target when it starts with a slash, a tilde or a dollar sign and ends in a script suffix. For the hook command "bash" with the args "-c" and "/opt/a.sh --password=EXAMPLEVALUE ; /opt/b.sh", the report title prints the whole shell command with its inline values. A pointer target must never hold a raw command. Reproduced on master on 2026-12-27.
2. MEDIUM (2 of 3). The changelog says that audit-config reports a settings file that is a pipe instead of hanging. That is false for settings files: `_load` in `skills/audit-config/scripts/audit_config.py:32` calls `read_text` before any check, so a FIFO in place of a settings file blocks the audit. Reproduced on master on 2026-12-27: the call does not return.

### Target Users
Anyone who runs `audit-references` or `audit-config`, above all on a config whose hooks use the exec form with a shell (`bash -c`).

### Success Metrics
- No pointer target holds shell syntax or an option of a command line; the script paths inside such an argument are still listed.
- `audit-config` reports a settings file that is a FIFO as unreadable within 5 seconds.

## Functional Decomposition

### Capability: Pointer targets are paths
An exec-form argument that is a command line gives its script paths, never itself.

#### Feature: A command-line argument is split
- **Description**: `_exec_targets` keeps an args element whole only when it holds no shell syntax and no option.
- **Inputs**: one args element that ends in a script suffix.
- **Outputs**: the element itself, or its script-like parts from `_script_parts`.
- **Behavior**: The assignment of `whole` gets exactly this text. An element with a space and no option ("/a/My Dir/o.py") stays whole, as the existing test `test_exec_form_reports_other_script_args_as_unverified` requires.

```python
        whole = (word.startswith(("/", "~/", "$")) and not _URL.search(word)
                 and not _SHELL_SYNTAX.intersection(word) and " -" not in word)
```

#### Feature: Regression test for the pointer
- **Description**: A new test pins the split.
- **Inputs**: `skills/audit-references/scripts/test_references_rework.py`.
- **Outputs**: three cases that fail before the fix and pass after it.
- **Behavior**: Add exactly this test in the "exec form" part of the file, after `test_exec_form_reports_other_script_args_as_unverified`:

```python
@pytest.mark.parametrize(
    "word",
    [
        "/opt/a.sh --password=EXAMPLEVALUE ; /opt/b.sh",
        "/opt/a.sh --password=EXAMPLEVALUE /opt/b.sh",
        "/opt/a.sh --password=EXAMPLEVALUE && /opt/b.sh",
    ],
)
def test_exec_form_shell_command_argument_is_split_and_never_a_pointer(tree, word):
    _hooks(tree, _exec("bash", "-c", word))

    pointers, _ = tree.extract()

    assert _verdicts(pointers) == [("/opt/a.sh", True), ("/opt/b.sh", True), ("bash", True)]
```

### Capability: Settings files that are not regular files
The settings loader never opens a FIFO or another special file.

#### Feature: The loader refuses a special file
- **Description**: `_load` checks the file type before it reads.
- **Inputs**: the path of a settings file.
- **Outputs**: for a FIFO, a socket or a device: empty data, empty text and an error that starts with "unreadable: ", holds "not a regular file" and holds the path. A missing file still gives no error. A directory still gives an error that holds the path.
- **Behavior**: Add `import errno` and `import stat` to the imports, in alphabetical order. The `try` block of `_load` starts with exactly these two lines, before the `read_text` line:

```python
        if not stat.S_ISREG(path.stat().st_mode):
            raise OSError(errno.EINVAL, "not a regular file", str(path))
```

#### Feature: Regression test for the loader
- **Description**: A new test with a time limit pins the refusal.
- **Inputs**: `skills/audit-config/scripts/test_audit_config_skipped.py`.
- **Outputs**: the test fails within 5 seconds before the fix and passes after it.
- **Behavior**: Add `import os` and `import threading` to the imports, in alphabetical order. Add exactly this test before `test_load_reports_a_permission_error`:

```python
@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="needs POSIX FIFOs")
def test_load_reports_a_fifo_without_blocking(tmp_path):
    path = tmp_path / "settings.json"
    os.mkfifo(path)
    result = []
    worker = threading.Thread(target=lambda: result.append(audit_config._load(path)), daemon=True)
    worker.start()
    worker.join(5)

    assert result, "_load blocked on the FIFO"
    data, raw, error = result[0]
    assert (data, raw) == ({}, "")
    assert error.startswith("unreadable: ")
    assert "not a regular file" in error and str(path) in error
```

## Structural Decomposition

### Repository Structure

```
skills/
├── audit-references/scripts/
│   ├── hook_commands.py             # the assignment of whole in _exec_targets
│   └── test_references_rework.py    # the pointer regression test
└── audit-config/scripts/
    ├── audit_config.py              # the file type check in _load
    └── test_audit_config_skipped.py # the FIFO regression test
CHANGELOG.md                         # [Unreleased] / Fixed, in the same commit as each fix
```

### Module: hook commands (audit-references)
- **Maps to capability**: Pointer targets are paths
- **Responsibility**: read the script targets of a hook command in shell form and in exec form
- **Exports**: `_exec_targets` (same signature)
- New symbols: `test_exec_form_shell_command_argument_is_split_and_never_a_pointer`

### Module: settings loader (audit-config)
- **Maps to capability**: Settings files that are not regular files
- **Responsibility**: load one settings file and name the reason when it cannot
- **Exports**: `_load` (same signature)
- New symbols: `test_load_reports_a_fifo_without_blocking`

## Dependency Graph

### Foundation Layer (Phase 0)
No dependencies - built first.

- **hook commands (audit-references)**: the split of a command-line argument and its test.

### Core Layer (Phase 1)
- **settings loader (audit-config)**: No code dependency on Phase 0; it edits other files.

### Integration Layer (Phase 2)
No module: Phases 0 and 1 hold the whole change.

## Implementation Phases

### Phase 0: Foundation
**Goal**: A shell command in an exec-form argument is never shown as a pointer.

**Tasks**:
- [ ] Add the test of "Regression test for the pointer" to `skills/audit-references/scripts/test_references_rework.py`, change the assignment of `whole` in `skills/audit-references/scripts/hook_commands.py` to the text of "A command-line argument is split", and add this line under `[Unreleased]` / Fixed in `CHANGELOG.md`: "- **audit-references**: a hook in exec form whose argument is a whole shell command now lists the script paths of that command instead of the command text with its inline values." (no deps). Acceptance: `uv run --no-project --with pytest python -m pytest skills/audit-references/scripts -q -k test_exec_form_shell_command_argument_is_split_and_never_a_pointer` exits 0 (observed red before the change on 2026-12-27: all three cases fail); `uv run --no-project --with pytest python -m pytest skills/audit-references/scripts -q` exits 0.

**Exit Criteria**: the Acceptance commands hold.

### Phase 1: Core
**Goal**: A settings file that is a FIFO is reported and does not block.

**Tasks**:
- [ ] Add the test of "Regression test for the loader" to `skills/audit-config/scripts/test_audit_config_skipped.py` and the file type check of "The loader refuses a special file" to `skills/audit-config/scripts/audit_config.py` (no deps). Premise: `rg -c "a pipe or another special file" CHANGELOG.md` prints 1 before the change; that line stays as written, because this task makes it true. If it prints 0, add this line under `[Unreleased]` / Fixed: "- **audit-config**: a settings file that is a pipe or another special file is now reported as unreadable instead of hanging the audit." Acceptance: `uv run --no-project --with pytest python -m pytest skills/audit-config/scripts -q -k "test_load_reports_a_fifo_without_blocking or test_load_reports_a_directory_in_place_of_the_file or test_load_stays_silent_when_the_file_is_missing"` exits 0 (observed red before the change on 2026-12-27: the FIFO test fails after 5 seconds with "_load blocked on the FIFO"); `uv run --no-project --with pytest python -m pytest skills/audit-config/scripts -q` exits 0.

**Exit Criteria**: the Acceptance commands hold.

### Phase 2: Integration
**Goal**: None. Phases 0 and 1 hold the whole change.

**Tasks**:
No tasks.

**Exit Criteria**: `uv run --no-project --python 3.9 --with pytest python -m pytest . -q` exits 0 with no skipped test, and the same command without `--python 3.9` exits 0.

## Test Strategy

### Critical Scenarios
- **Happy path**: exec form "bash", "-c", "/opt/a.sh --password=EXAMPLEVALUE ; /opt/b.sh" → Expected: the pointers "/opt/a.sh", "/opt/b.sh" and "bash", all unverified; no target holds "EXAMPLEVALUE".
- **Edge case**: exec form with the element "/a/My Dir/o.py" → Expected: unchanged, one whole pointer (existing test).
- **Error case**: a FIFO in place of a settings file → Expected: "unreadable: " with "not a regular file" and the path, within 5 seconds.

## Risks

- **A path with " -" in a directory name**: such an element is now split at spaces, and only its parts with a script suffix are listed. The parts are still reported as unverified, so nothing reads as checked.
- **A blocked worker thread**: on a regression the FIFO test leaves one daemon thread blocked until pytest ends. The thread is a daemon, so the run still ends.
