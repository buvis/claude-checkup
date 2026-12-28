# Design: share one hook command reader (PRD 00041)

## Architecture fit

`lib/` holds shared deterministic helpers imported as top-level names. The hook reader moves there. `skills/audit-config/scripts/checks_hooks.py` and `skills/audit-references/scripts/references.py` are its two users. No judgment moves into or out of the model layer.

## Module placement

- `git mv skills/audit-references/scripts/hook_commands.py lib/hook_commands.py`, then edit.
- New: `lib/tests/test_hook_commands.py`, `skills/audit-config/scripts/test_hook_forms.py`.
- Edit: `checks_hooks.py`, `audit_config.py`, `test_checks.py`, `skills/audit-config/SKILL.md`, `references.py`, `test_references*.py` (only where a new test lands), `skills/audit-references/SKILL.md`, `CHANGELOG.md`.
- `test_checks_hooks_unreadable.py`: expected to pass unchanged.
- `dist/` is not touched (only `dev/bin/release-build` writes it).

## Interfaces & contracts

### `lib/hook_commands.py`

```python
UNEXPANDED = "single-quoted variable is not expanded"   # was _UNEXPANDED
NO_SHELL = "no shell expands ~ or $HOME in exec form"    # was _NO_SHELL
_ARGUMENT = re.compile(
    r"(?<=\.sh)\s|(?<=\.bash)\s|(?<=\.py)\s|(?<=\.mjs)\s|(?<=\.js)\s|(?<=\.cjs)\s|(?<=\.ts)\s|\s(?=-)"
)
def is_excluded(raw: str, dependency: bool = False) -> bool
def command_targets(command: str, skip_excluded: bool = True) -> dict[str, str | None]
def exec_targets(command: str, args: list[str], skip_excluded: bool = True) -> dict[str, str | None]
def script_paths(target: str, config: Path, project_dir: Path | None) -> tuple[Path, ...]
```

`_UNRECOGNIZED` stays private. With `skip_excluded=False` no call to `is_excluded` drops anything, also inside `_script_parts` (it takes the flag).

Cutting and addresses:

- A launched word is cut with `_ARGUMENT.split(word, maxsplit=1)[0]`. This covers the words of `_launch_targets` (env word, program, interpreter script) and the `_first_program` result. A cut launched word with no `/` is dropped.
- `_launch_targets` keeps returning `(raw word, target, reason)`; raw is uncut. `is_excluded` and the single-quote test use raw.
- **A cut that removed text makes the target unsure.** A path may itself hold ` -` or `.js ` (`/Users/x/OneDrive - Acme/hooks/a.sh` cuts to `/Users/x/OneDrive`). So when the cut target differs from the uncut word, its reason is `_UNRECOGNIZED`, never `None`; `UNEXPANDED` and `NO_SHELL` still win over it. This holds for launched words, the `_first_program` result and whole `args` words. A missing one is then `INFO` in the config audit and "unverified" in the references audit, never CRITICAL or dangling. Consequence: `args: ["/opt/a.sh --token=V"]` with a missing script is `INFO`. Test in `lib/tests/test_hook_commands.py`: `test_cut_path_is_not_sure`, with the `OneDrive - Acme` path in both forms.
- In both `command_targets` and `exec_targets`, `launch_words` is the set of **raw** words (not targets), so a cut word is not split a second time.
- In `exec_targets`, for a non-launched arg that ends with a script suffix: `head = _ARGUMENT.split(word, maxsplit=1)[0]`; it is whole when `head.startswith(("/", "~/", "$"))`, has no URL and no shell syntax. Whole and not a `-c` command string: the target is `head`; else `_script_parts(word)`. The old `" -" not in word` test is removed.
- Every returned target passes `"@" not in target.split("/", 1)[0]`; others are addresses and are dropped.
- `exec_targets` keeps the `NO_SHELL` override for targets that match `_HOME`.

`script_paths`:

- Expands a leading `~/` and `$HOME`, `${HOME}`, `$CLAUDE_PROJECT_DIR`, `$CLAUDE_CONFIG_DIR` (braced too) anywhere. With `project_dir is None`, `$CLAUDE_PROJECT_DIR` stays unexpanded.
- Returns `()` for: a remaining leading `~`, a remaining character of `"$*?[{<"`, a relative path.
- If the raw target names neither `CLAUDE_CONFIG_DIR` nor `CLAUDE_PROJECT_DIR`, and the expanded path is `<home>/.claude` or below it: returns `(real path, config path)`, duplicates removed. Else one path.
- `<home>` is `os.path.expanduser("~")`.

Lookup rule for both users: try the candidates in order with stat. `FileNotFoundError` / `NotADirectoryError`: next candidate. Any other error or a success ends the lookup at that candidate. Missing only when every candidate is missing.

### `checks_hooks.py`

```python
def flatten_hooks(settings: dict) -> list[dict]      # record gains "args": hook.get("args")
def check_hooks(settings: dict, source: str, config: Path,
                skipped: list[dict] | None = None, project_dir: Path | None = None) -> list[Finding]
def _text_problems(text: str, event: str, subject: str) -> list[tuple[str, str, str]]  # (severity, title, fix)
```

- `resolve_executable` is removed.
- `args` is a list: `args = [a for a in args if isinstance(a, str)]`, targets from `exec_targets(cmd, args, skip_excluded=False)`, text `" ".join([cmd, *args])`. Else (absent or not a list): `command_targets(cmd, skip_excluded=False)`, text `cmd`.
- `_text_problems` is the one function for command text and script lines. `subject` is `"hook script"` or `f"{event} hook command"`. It returns at most one entry per problem:
  - interpolation: title `f"variable interpolation in {subject}"`. Severity `HIGH`; for a command text that holds `"sh -c"` it is `CRITICAL` (the script scan stays `HIGH`). Fix text stays as today for each of the two subjects.
  - suppression: title `f"{subject} {desc}"`, first matching pattern of `_SUPPRESSION` only.
  - `_EXFIL`: `MEDIUM`, `"possible exfiltration: HTTP POST in hook script"` for both subjects.
  - `_DOWNLOAD_EXEC`, event `SessionStart` only: `HIGH`, `"SessionStart hook downloads and executes a script"` for both subjects.
- Command findings have `file=source` and no line. Script findings keep file and line. The PreToolUse slow-operation and timeout checks stay, and the slow-operation check reads the joined text.
- Targets whose reason is `UNEXPANDED` or `NO_SHELL` are not checked.
- `paths = script_paths(target, config, project_dir)`; empty: not checked.
- All candidates missing, or none is a regular file (a `ValueError` from stat counts as missing):
  - reason `None`: `Finding("CRITICAL", f"hook script not found: {paths[0]}", "Remove the dead hook entry or restore the script", source, audit="config")`
  - else: `Finding("INFO", f"hook script not found, but the command was not fully read: {paths[0]}", "Check the command by hand", source, audit="config")`
- A candidate that is not a regular file does not end the lookup; the next candidate is tried.
- Other `OSError` from stat: `_report_unreadable`, as today.
- Existing `.sh` / `.bash` without the execute bit: the `HIGH ... not executable` finding, as today. Only `.sh`, `.bash`, `.py` files are read with `_scan_script`.

### `audit_config.py`

`run` starts with `config, project_dir = config.absolute(), project_dir.absolute()` and calls `check_hooks(settings, label, config, skipped, project_dir)`.

### `references.py`

- `from hook_commands import command_targets, exec_targets, is_excluded, script_paths` moves below the `sys.path` bootstrap loop (with `# noqa: E402` only if the repo's linter flags it).
- `_resolve_path`: for `kind == "hook-script"` (after the existing `unverified` early return), `paths = script_paths(pointer.target, env.config, env.project_dir)`. Empty: return `("unverified", _expand_path(pointer, env)[1])`. Else the lookup rule above: success `("ok", "")`; other `OSError`/`ValueError` `("unverified", "the path cannot be checked")`; all missing `("dangling", _DANGLING_FIX["hook-script"])`.
- `skill-dependency` keeps the current `_expand_path` route unchanged.
- The extraction calls keep the default `skip_excluded=True`.

### Docs

- `skills/audit-references/SKILL.md`: the file list names `lib/hook_commands.py`.
- `skills/audit-config/SKILL.md`: "missing `.sh`/`.py` hooks" becomes "missing hook scripts".
- `CHANGELOG.md` `[Unreleased]` / Fixed: the two lines given verbatim in the PRD's last task.

## Data flow

settings JSON -> `flatten_hooks` -> (command, args) -> joined text -> `_text_problems`; and `command_targets`/`exec_targets` -> `{target: reason}` -> `script_paths` -> candidates -> stat -> finding, or `_scan_script` -> `_text_problems` per line.

## Reuse inventory

- `skills/audit-references/scripts/hook_commands.py`: the whole reader, moved, not rewritten.
- `references.py:_expand_path` / `_VARIABLE`: the model for `script_paths` expansion; stays for skill dependencies and reason texts.
- `checks_hooks.py:_report_unreadable`, `_scan_script`, `_SUPPRESSION`, `_EXFIL`, `_DOWNLOAD_EXEC`: reused.
- `skills/audit-native-parity/scripts/parity_report.py:_hook_commands` yields raw command strings, not targets: not reusable here.
- Test fixtures `home`, `config`, `write` in `skills/audit-config/scripts/conftest.py`.

## Alternatives considered

1. Smallest diff: keep `resolve_executable`, switch it to `shlex.split` and expand variables. Fixes quoted and `$HOME` paths only; no exec form, no unsure/sure distinction, a second parser to keep in step.
2. `checks_hooks` imports the reader from the references skill's `scripts/` through `sys.path`. Smaller move, but couples one skill to another's internals; `lib/` exists for this.
3. Chosen: move the reader to `lib/`. The extra size buys one parser with existing tests for both audits.

## Risks & edge cases

- A harmless one-line hook can now get findings; severities equal the script scan's.
- A secret inside a script name can still be printed. PRD 00042 masks known token shapes.
- `script_paths` and `_expand_path` both expand variables; a new variable must go into both.
- A path that holds `"$*?[{<"` after expansion (a project folder with `[`) is not checked, as today.
- Likely next changes: PRD 00042 (masking, in `lib/`), PRD 00044 (more secret places). Neither is boxed in.

## Test strategy outline

- `lib/tests/test_hook_commands.py`: `test_target_holds_no_text_behind_the_path` (the three leak forms with a marker value and no `<>` around it, plus the quoted `"/x/My Scripts/a.sh"`), `test_script_paths_look_in_the_real_home_first`, `test_script_paths_expand_the_known_variables`, `test_script_paths_give_nothing_for_other_variables`. Watch the first fail before the cut.
- `test_hook_forms.py`: the nine tests named in the PRD, both forms where the requirement names both; the finding-1 table rows are the exec/shell parity cases.
- `test_references*.py`: `test_hook_in_the_real_home_is_not_dangling`.
- `test_checks.py`: `test_resolve_executable_expands_claude_dir` becomes a `script_paths` test; `test_flatten_hooks_skips_non_dict_entries` expects `"args": None`.
- Gate: the PRD's per-task commands, then `dev/bin/release-checks`, and Python 3.9 compatibility (no `X | Y` at runtime; annotations are under `from __future__ import annotations`).

## Review log

- non-blocker: a value behind an extensionless or `.rb`/`.pl` program in one quoted word is still kept in the target (`"/opt/deploy V"`).
- non-blocker: a suffix-less target that is a directory or `/dev/stdin` (`python3 /opt/pkgdir`) would give CRITICAL; consider applying "not a regular file is missing" only to targets with a script suffix.
- non-blocker: `_HOME.search` marks an exec path with `~` inside (`com~apple~CloudDocs`) as `NO_SHELL`, so it is not checked.
- non-blocker: a quoted path with a space in a compound command (`bash "/x/My Scripts/a.sh" || true`) yields only a relative part and is not checked.
- non-blocker: a URL holding `(`, `;` or similar can leave an address tail that reads as a path.
- question: "a cut launched word with no `/` is dropped" covers path words only; the `(head[0], program, _UNRECOGNIZED)` entry of `_launch_targets` stays.
- question: the config audit's two lookup exceptions (non-regular candidate tries the next; `ValueError` is missing) override the shared lookup rule.
- non-blocker: `test_check_hooks_*` in `test_checks.py` should use the `home` fixture now that the real home is read first.
- non-blocker: `_resolve_path` should fall back to "the path cannot be checked" if `_expand_path` gives no reason.
- non-blocker: today the config audit does check literal paths with `[`; the new rule skips them.
dispatch 1 (claude): cardinal-sin 0, blocker 1, non-blocker 8, question 2
dispatch 2: codex unavailable, Claude fallback
- non-blocker: an existing script whose path holds ` -` is now INFO/unverified and its body is not scanned; `test_cut_path_is_not_sure` should cover an existing script too.
- non-blocker: exec `bash -c "$HOME/x.sh"` gets `NO_SHELL` and is skipped, although a shell expands it.
- non-blocker: the config lookup must use `script.stat()` (`Path.stat`), as today; existing tests patch it.
- non-blocker: do not add a `# noqa` marker to the moved import (a hook refuses it); a plain import below the bootstrap works.
- question: the `_first_program` result is cut as returned; its reason is always `_UNRECOGNIZED`.
dispatch 2 (claude-fallback): cardinal-sin 0, blocker 0, non-blocker 4, question 1
