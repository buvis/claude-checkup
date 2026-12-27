---
head_sha: 86c7a7f9c02738ca87f88ad8ff568f28fb6912e4
reviewers: fanout, blake, eve, bob
---

## Fanout

**00031-keep-shell-commands-out-of-reference-pointers-v1-c1**
No blocking findings. One HIGH (interpreter's first argument) refuted. Advisory: tab-separated option stays whole (MEDIUM, fixed in 436c51a), _SHELL_SYNTAX unpinned (MEDIUM, fixed in 436c51a), comment and launch-path notes (LOW).

## Blake

**00031-keep-shell-commands-out-of-reference-pointers-v1-c1**
HIGH: a shell command without shell syntax or " -" stays one pointer (confirmed, fixed in 436c51a for bash/sh/zsh -c). MEDIUM: a command not ending in a script suffix is not split. LOW: launch path bypass; paths with shell characters are split; FIFO CLAUDE.md still hangs audit-config.

## Eve

**00031-keep-shell-commands-out-of-reference-pointers-v1-c1**
First pass: HIGH (same as Blake, fixed), MEDIUM _SHELL_SYNTAX unpinned (fixed), MEDIUM _read_object FIFO guard unpinned.
Delta pass, surviving:
- MEDIUM: a command string stays one pointer behind a wrapper (sudo, env -i, mise exec, timeout, nice, busybox) or under dash/ksh/fish.
- MEDIUM: tests pin only bare bash with exact -c.
- LOW: `bash script.sh -c "/a/My Dir/o.py"` now gives "Dir/o.py".
- LOW: _exec_targets docstring says words are never split.
- LOW: [command, *args] is built twice.

## Bob

**00031-keep-shell-commands-out-of-reference-pointers-v1-c1**
First run reviewed nothing (codex sandbox denied reads). Retry with inlined inputs: HIGH interpreter first argument (refuted), HIGH suffix guard (refuted, predates change), HIGH tab option (confirmed, fixed). MEDIUM: stat/read race on FIFO swap; no new "/a/My Dir/o.py" assertion (existing test covers it).

Carl (gemini) did not report: model gemini-3.8-flash is not available on copilot.

Verdict: 5 findings
Tests: 2840 passed, 0 failed, 0 skipped (fast-track batch suite)
codex_rung_guard: not fired
