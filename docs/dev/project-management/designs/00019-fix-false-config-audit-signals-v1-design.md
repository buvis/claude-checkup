# Design: Fix False Config Audit Signals

## Architecture fit

Both fixes are deterministic checks, so they stay in the `audit-config` helper scripts (`skills/audit-config/scripts/`), not in `SKILL.md`. `lib/` is unchanged (PRD non-goal).

## Module placement

Edits only, no new files:

- `skills/audit-config/scripts/checks_permissions.py`: new usage source; `deny_elsewhere` keyword.
- `skills/audit-config/scripts/audit_config.py`: compute the deny union in `run()`.
- `skills/audit-config/scripts/test_checks.py`, `test_audit_config.py`: tests.
- `CHANGELOG.md`: one `Fixed` line under `[Unreleased]` in each of the two fix commits.

## Interfaces & contracts

In `checks_permissions.py`:

```python
def check_permissions(settings: dict, source: str, raw_text: str, deny_elsewhere: bool = False) -> list[Finding]
def check_unused_permissions(allow: list[str], config: Path) -> list[Finding]   # signature unchanged
def _logged_commands(log: Path) -> tuple[set[str], list[str] | None] | None
```

`_logged_commands` replaces `_observed_tools`. `log` is the live `warden-audit.jsonl`. It returns `None` when the live log cannot be opened (`OSError`, which covers a missing file); presence is decided by the live file only. It also reads the rotated `log.with_name(log.name + ".1")` when that opens (warden renames the log there at 5 MB); an `OSError` on `.1` is ignored. It opens each with `encoding="utf-8", errors="replace"` and parses each line with `json.loads`. It skips a line that raises `ValueError` or `RecursionError` or is not an object.

The first element is the set of first whitespace-separated tokens of every non-blank string `cmd`. The second element is `allow_dates`: `None` when no row has `decision == "allow"`; otherwise the sorted list of `ts[:10]` of the allow rows whose `ts` is a string (possibly empty). Warden's default `auditAllowDecisions: false` writes no allow rows, so without one the absence of a command proves nothing. That includes an empty log and rows without `decision`.

This is a deliberate refinement of the PRD, which assumes every command is logged. The PRD acceptance fixtures therefore carry `"decision": "allow"`, as real warden rows do.

`check_unused_permissions`, in order:

1. `allow` empty: return `[]`.
2. `logged = _logged_commands(config / "warden-audit.jsonl")`. If `logged` is `None`: return exactly one finding, the current one unchanged: severity `INFO`, title `f"{len(allow)} permission grants present; usage telemetry absent, cannot determine which are unused"`, fix `"No action -- do not remove grants based on missing usage data"`, `audit="config"`.
3. Otherwise `used, allow_dates = logged`. For each entry, `tool, _ = split_permission(entry)`.
   - `tool != "Bash"`: severity `INFO`, title `f"permission {entry}: usage not tracked"`, fix `"No action -- the warden audit log records Bash commands only"`, `audit="config"`.
   - `tool == "Bash"`: `word = _bash_tool(entry) or "*"`. The grant is used when `any(fnmatch.fnmatchcase(cmd, word) for cmd in used)`. If not used and `allow_dates is not None`: severity `LOW`, title `f"permission {entry} has no usage in the warden audit log{window}"`, where `window = f" between {allow_dates[0]} and {allow_dates[-1]}"` if `allow_dates` else `""`; fix `"Check before removing; the log covers a limited window"`, `audit="config"`.

4. When `allow_dates is None`, emit no LOW "no usage" finding. If at least one Bash grant would have had one, emit instead exactly one finding: severity `INFO`, title `"warden audit log records no allow decisions; cannot determine which Bash grants are unused"`, fix `"Set auditAllowDecisions: true in warden.yaml; do not remove grants based on this log"`, `audit="config"`.

`fnmatchcase` makes `Bash`, `Bash(*)` and `Bash(:*)` clear on any logged command, and handles a wildcard in the command word (`Bash(git*)`).

Delete the `from claude_paths import any_usage_telemetry, iter_jsonl` line. Add `import json`. Update the module docstring only if it becomes wrong.

In `check_permissions`, the last condition becomes `if allow and not deny and not deny_elsewhere:`. The allow-vs-deny conflict loop is unchanged.

In `audit_config.run()`, before the per-file loop:

```python
deny_elsewhere = any((s.get("permissions") or {}).get("deny") for _, s, _ in per_file)
```

and the call becomes `check_permissions(settings, label, raw, deny_elsewhere=deny_elsewhere)`.

`skills/audit-config/SKILL.md` needs no edit unless its telemetry sentence becomes false.

## Data flow

`run()` loads the four settings files, derives `deny_elsewhere` from all four, and passes it to each `check_permissions` call. `check_unused_permissions(global_allow, config)` reads `<config>/warden-audit.jsonl` and its `.1` once, line by line, keeps only the distinct first tokens, and matches each Bash grant against them.

## Reuse inventory

- `checks_permissions.split_permission(entry)` gives the tool name; use it to tell Bash grants from others.
- `checks_permissions._bash_tool(entry)` gives a Bash grant's command word; use it as is.
- `fnmatch` is already imported in `checks_permissions.py`.
- `claude_paths.iter_jsonl(path)` (`lib/claude_paths.py`): not used. It swallows `OSError` (a missing or unreadable log would look empty, so every Bash grant would read "no usage") and lets `UnicodeDecodeError` propagate (one bad byte would crash the audit). `lib/` changes are a non-goal.
- `claude_paths.any_usage_telemetry` / `telemetry_sources`: not used. They still count the retired instincts file. Greps tried: `rg -n "telemetry|warden|instincts|observed_tools" skills lib`.
- `conftest` `write` fixture (used by `test_audit_config.py`) writes settings and log fixtures.

## Alternatives considered

1. Smallest diff: keep `any_usage_telemetry` and only swap the body of `_observed_tools` to read `cmd`. Rejected: an instincts-only config would report every grant unused, and the PRD says the log's existence decides presence.
2. Chosen: `_logged_commands` returns `None` for "no telemetry". One function answers both presence and content, so they cannot disagree. No extra size over option 1.
3. Change `lib/claude_paths.py` (drop instincts, harden `iter_jsonl`). Rejected: PRD non-goal.

For short or partial history (warden keeps about two 5 MB files, 1-2 days on a busy machine): (a) chosen: require an allow row and state the covered dates in the finding; (b) suppress LOW below a minimum span such as `STALENESS_DAYS["permission"]` (30), rejected because a busy user would never get a verdict and the PRD asks for one; (c) trust any log, rejected as the false positive this PRD removes. After a toggle of `auditAllowDecisions` the dates show what the claim rests on.

For the deny union, the alternative was to merge the deny lists and emit one global finding. Rejected: the PRD keeps the finding per file when no level has a deny list.

## Risks & edge cases

- Only the first token of each `cmd` is matched (PRD rule). A tool that only ever runs after `cd x &&`, after an env assignment, or inside a pipe can be reported "no usage". The finding is LOW and says "Check before removing".
- Only one rotation (`.1`) is kept by warden, so history is bounded; the finding names the window.
- Toggling `auditAllowDecisions` leaves a mixed log; the window in the title is the only guard.
- Known limits: `bypassPermissions` and `WARDEN_YOLO` env var runs are not logged; a custom `auditPath` is not followed; `audit: false` leaves a stale log that still counts.
- Denied and asked commands count as usage (intended: the PRD says "logged cmd", and the error keeps a grant).
- A deny list in one project silences the "no deny list" finding for global settings too (the PRD asks for exactly this).
- One INFO per non-Bash grant can be long (accepted in the PRD).
- `telemetry_sources` still lists instincts, with no production caller left after this change. Removing it is out of scope.
- Likely next changes: matching the full grant prefix (`git push`) would need the whole `cmd` kept, a local change in `_logged_commands`; a second usage source (MCP call log) would add a branch beside the Bash test. Neither is boxed in.

## Test strategy outline

`test_checks.py`:

- Replace the instincts fixture in `test_unused_permissions_with_telemetry_flags_unobserved` with a `warden-audit.jsonl` holding `{"ts": "2026-01-02T00:00:00Z", "cmd": "gh pr list", "decision": "allow"}`; `Bash(gh:*)` produces no finding; `Bash(npm:*)` keeps the LOW "no usage". The three `instincts` lines move to this fixture. Red against the old code.
- `mcp__X__*` and `Edit(./src/**)` yield INFO "usage not tracked", never "no usage".
- Missing log: the existing test stays unchanged.
- Malformed line, non-object line and missing `cmd` are skipped; a non-UTF-8 byte does not crash and later lines still count.
- A command present only in `warden-audit.jsonl.1` clears its grant.
- A log with only `ask`/`deny` rows, an empty log, and rows without `decision` each yield the one "records no allow decisions" INFO and no "no usage"; adding an `allow` row restores the LOW finding with its dates in the title.
- An allow row only in `.1` enables the LOW finding.
- Missing live log with `.1` present: "telemetry absent".
- Bare `Bash` is cleared by any logged command.

`test_audit_config.py`:

- Project `settings.local.json` with an allow list, global `settings.json` with a deny list: zero "no deny list" findings. Red against the old code.
- No deny anywhere: one MEDIUM per file with an allow list.
- The existing direct `check_permissions` test stays unchanged.

Run `python3 -m pytest` from the repo root.

## Review log
dispatch 1 (claude): cardinal-sin 0, blocker 2, non-blocker 3, question 2
- non-blocker: bypass/yolo, custom auditPath and `audit: false` are not visible in the log (recorded under Risks)
- non-blocker: denied/asked commands count as usage (recorded as intended)
- non-blocker: first-token matching misses prefixed commands (about 1.4% of logged rows)
- question: non-UTF-8 test wording (clarified in Test strategy)
- question: project deny list silences the global finding (PRD behaviour, recorded under Risks)
dispatch 2: codex unavailable, Claude fallback
dispatch 2 (claude-fallback): cardinal-sin 0, blocker 2, non-blocker 4, question 1
- non-blocker: None-unpack order, yolo wording, test gaps, import wording (all fixed in the doc)
- question: the new INFO's fix names a config setting; conventions bar INFO from implying removal, which it does not
dispatch 3: codex unavailable, Claude fallback (one engagement re-run after a zero-finding pass)
dispatch 3 (claude-fallback): cardinal-sin 0, blocker 0, non-blocker 5, question 1
- non-blocker: a `[...]` in a command word is read as a character class; planner: match with `cmd == word or fnmatchcase(cmd, word)` and test it
- non-blocker: a multi-line Bash grant falls to "usage not tracked" (never a false "no usage")
- non-blocker: a damaged non-date `ts` string can garble the window in the title
- non-blocker: planner: add a test that instincts present with no warden log gives "telemetry absent"
- non-blocker: planner: add tests for `Bash(gh pr *)` and `Bash(git*)`
- question: PRD fixtures lack `decision`; the design's refinement stands
