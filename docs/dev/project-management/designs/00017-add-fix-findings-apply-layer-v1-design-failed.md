# Design: fix-findings apply layer (PRD 00017)

## Architecture fit

A new skill `skills/fix-findings/` beside the audits. Audits stay read-only; this
skill is the only scripted writer. Deterministic work (parse, classify, apply,
plan, undo) lives in one script; `SKILL.md` only runs it and asks for consent.
It implements the trash root, settings backup and undo journal of
`reference/conventions.md` and defines none of its own. `audit-tombstones` is the
one manifest emitter. The two skills share a file format, not code.

## Module placement

New:
- `skills/fix-findings/SKILL.md`
- `skills/fix-findings/scripts/fix_findings.py`
- `skills/fix-findings/scripts/test_fix_findings.py`
- `reference/fix-manifest-schema.md`

Edit:
- `skills/audit-tombstones/scripts/tombstones.py` (`--manifest`)
- `skills/audit-tombstones/scripts/test_tombstones.py` (emitter tests)
- `skills/audit-tombstones/SKILL.md` (document `--manifest`)
- `README.md` (list the skill), `CHANGELOG.md` (`[Unreleased]` / `Added`)

`dist/` is not rebuilt here; `dev/bin/release-build` does that at release.
No new `conftest.py`: the test file inserts its own directory into `sys.path`.

## Interfaces & contracts

### Manifest (`reference/fix-manifest-schema.md`)

```json
{"version": 1, "actions": [{"action": str, "target": str | object, "source_finding": str}]}
```

- `version` must be the integer `1`.
- `source_finding` is a non-empty string.
- Accepted `action` values: `trash-path`, `remove-settings-entry`,
  `add-permission`, `enable-plugin`, `grant-scope`. Any other value rejects the
  whole manifest.
- A `classification` key is ignored. Other unknown keys are ignored.
- `trash-path` target: an absolute path string, already normalized
  (`os.path.normpath(t) == t`) and not starting with `//`.
- `remove-settings-entry` target: an object with `file` (absolute, normalized,
  not starting with `//`) and exactly one of:
  - `"hook": {"event": str, "sha256": str}`: one hook registration of that event;
  - `"statusLine": str`: the sha256 of the `statusLine` object;
  - `"permission": str, "value": str`: the permission list name and one entry.
- The hook digest is `sha256(json.dumps([matcher, node], sort_keys=True,
  separators=(",", ":")))` in hex, where `matcher` is the enclosing group's
  `matcher` or `null` (also `null` for a flat group). The `statusLine` digest is
  the same over the `statusLine` object. A manifest never holds a hook command, which can hold credentials.
  A registration is a node that `_registration_nodes` yields: a nested hook node
  or a flat group, with no positional index in the manifest.
- `add-permission`, `enable-plugin`, `grant-scope` target: a non-empty string or
  object; it is only printed.

### Script `fix_findings.py`

```python
NARROWING = "narrowing"
WIDENING = "widening"

class ManifestError(Exception): ...
class Blocked(Exception): ...          # a step that stops the run

@dataclass(frozen=True)
class Action:
    action: str
    target: str | dict
    source_finding: str

def parse_manifest(text: str) -> list[Action]      # raises ManifestError
def classify(action: str, target: object) -> str   # NARROWING | WIDENING, pure
def refusal(action: Action, config: Path, project_dir: Path, removed: list[Action]) -> str | None
def plan(actions: list[Action], config: Path, project_dir: Path) -> str
def apply(actions: list[Action], config: Path, project_dir: Path, now: datetime) -> tuple[str, int]
def undo(run_id: str, config: Path, now: datetime) -> tuple[str, int]
def main(argv: list[str] | None = None) -> int
```

CLI: exactly one of `--plan <manifest>`, `--apply <manifest>`, `--undo <run id>`;
optional `--config-dir <dir>` (default `claude_paths.config_dir()`) and
`--project-dir <dir>` (default the current directory). There is no
flag that overrides the classification.

Exit codes: `0` every narrowing action applied or already gone (widening items
listed do not change this); `1` blocked, a journal failure, or an incomplete
undo; `2` invalid manifest or usage.

### Classifier: explicit narrowing allowlist

`classify` returns `WIDENING` unless one of these holds:

- `trash-path`, target is a string, and its casefolded basename is not `.claude`
  and does not match `*settings*.json` (trashing a settings file drops its deny
  rules).
- `remove-settings-entry`, target is a dict, the basename of `file` is
  `settings.json` or `settings.local.json`, the dict has exactly the keys of one
  form above (`file` a string; `hook` an object with exactly the string fields
  `event` and `sha256`; `statusLine`, `permission` and `value` strings), and for
  the permission form `permission` is
  `allow` or `additionalDirectories`.

Everything else is widening, including `deny` and `ask` entries, any other
target shape (a key path, a whole event or object) and any unknown action. This
is stricter than the PRD's "remove-settings-entry is narrowing", as its Success
Metrics ("removes, deletes, tightens" only) and Risks ("explicit narrowing
allowlist") require. Only whole registrations can be removed, never a `matcher`,
`args`, `if` or `timeout`.

### `refusal` (checked by both `--plan` and `--apply`, just before each action)

Returns a reason, so the item is printed under "apply by hand", when:
- a path that would reach the journal (target, settings `file`, config dir,
  destination, backup) holds `|`, `"`, `$`, a backtick, a backslash, ` -> ` or
  a non-printable character (`not str.isprintable()`);
- a trash target is `/`, the home dir, the config dir or an ancestor of it;
- a trash target is the trash root, inside it, or an ancestor of it, or is the
  journal (existing paths are compared with `os.path.samefile` on the target
  and on each ancestor, so case variants on a case-insensitive disk match);
- a trash target is, or is an ancestor of, any path visited while resolving an
  active settings file link by link (every parent, every intermediate link and
  every link target);
- `remove-settings-entry`: the settings `file` is a symlink or is not owned by
  the current user;
- a trash directory holds, at any depth, a name matching `*settings*.json` or
  `.claude` (casefolded), or the walk hits an unreadable folder or more than
  10000 entries;
- a trash target is still referenced: any `command` or `args` string of a live
  hook or `statusLine` contains the target path or its basename (casefolded,
  after expanding `~`, `$HOME`, `$CLAUDE_CONFIG_DIR`, `$CLAUDE_PROJECT_DIR` and
  their `${}` forms), or a settings file cannot be parsed. It also splits each
  string into words; a word that is an existing path is resolved with
  `os.path.realpath`, and the target is referenced when that real path is the
  target or lies inside it (aliases through symlinks). Resolution uses
  `os.stat` first, so a `PermissionError` is raised, not swallowed. A word that
  still holds a `$`, a backtick, `*`, `?`, `[` or `{` is unresolved: the target
  is referenced when the word's fixed prefix (the text before the first such
  character, cut back to its last `/`) is empty while the word holds a `/`, or
  is the target or an ancestor of it. This check reads the
  settings live, so it does not depend on the manifest or its order. `--plan`
  passes as `removed` the earlier removals that it did not leave to the human,
  and skips their registrations; `--apply` passes `[]`. A `PermissionError` in
  any check is not a refusal: it raises `Blocked`.

Active settings files: `settings.json` and `settings.local.json` in `config` and
in `<project_dir>/.claude`, plus every settings `file` the manifest names.

### Apply

- Lock: `--apply` and `--undo` hold `fcntl.flock(LOCK_EX | LOCK_NB)` on
  `<config>/checkup-undo-log.lock` for the whole run; if it is taken, exit 1.
- The journal and the lock file must be absent or regular files (`os.lstat`),
  and are opened with `O_NOFOLLOW`. A journal over 20 MiB blocks; it is read
  line by line.
- Run id: `now` in UTC as `%Y-%m-%dT%H:%M:%S.%fZ`. All journal lines of the run
  carry it, and `--apply` prints `run id: <id>`.
- Paths: trash root `<config>/_checkup_trash/<UTC YYYY-MM-DD>/`, journal
  `<config>/checkup-undo-log.md`, backup
  `<trash root>/settings-backup/<HHMMSS>-<global|project>-<file name>`.
  `global` when the settings file's parent is the config dir, else `project`.
  A taken backup name uses the next second; at most 100 are tried, then
  `Blocked`. This holds for undo's safety copy too.
- Trash destination: path relative to the config dir, else
  `external/<absolute path without the leading slash>`. A taken name gets
  `-<HHMMSS>`, then later seconds. At most 100 names are tried, then `Blocked`.
- A destination (trash or backup) is taken when it exists or when any journal
  line names it as destination, so an undone run's path is never reused and a
  repeated undo cannot restore another run's file.
- Before each action (undo's safety copy included), the journal size plus the
  new line must stay within 20 MiB, else `Blocked`; so a journal the tool wrote
  can always be read back. A new settings text over 5 MiB is `Blocked` too.
- Containment: trash folders are created one level at a time with mode `0o700`;
  each component from `_checkup_trash` down to the destination's parent must be
  a real directory (`os.lstat`), never a symlink. Checked before every write or
  move there, in apply and undo.
- Move with `os.rename` only (a symlink moves as a link). `EXDEV` blocks with
  "different filesystem, move by hand". Success means source gone and
  destination present.
- Existence is tested with `os.lstat`, in apply and undo (never `exists` or
  `lexists`): only `FileNotFoundError` means absent;
  `PermissionError` is a denial.
- Inputs: the manifest and every settings file must be a regular file of at most
  5 MiB; a manifest holds at most 1000 actions.
- Settings edit: read the bytes once; parse them and locate the entry (a hook:
  the first registration of the event with that digest, searched over the whole
  event; a group left with `"hooks": []` stays). Create the backup exclusively
  (`os.open`, `O_EXCL`, mode `0o600`) from those same bytes. Write the new JSON
  (`indent=2`, `ensure_ascii=False`, trailing newline) to a temp file next to
  `os.path.realpath(file)` with the live file's mode. Read the file again: if
  its bytes changed, `Blocked`. Then `os.replace`.
- Missing trash target, missing settings file, absent permission entry,
  absent `statusLine`, or a hook event with no registration left: report
  `already gone`, no journal line, continue. A digest that matches nothing
  while the event still has registrations (or a different `statusLine`) raises
  `Blocked` ("settings changed, run the audit again").
- The journal line and the new settings text are encoded to UTF-8 before the
  action. The temp file is removed on failure.
- `OSError` (permission denial included), `UnicodeError`, unparseable settings, or a failed
  check raises `Blocked`: stop, report the action and the error, list the actions
  not run, exit 1. No retry.
- Before the first action, open the journal for append (create the config dir
  entry if needed). If that fails, nothing runs. If an append fails later, print
  the unwritten line and stop. If the journal does not end with a newline,
  write one first.
- Journal line, exactly:
  `- <run id> | <kind> | <source> -> <destination> | undo: <command>` with kind
  `trash` (`test ! -e "<source>" && mkdir -p "<source parent>" && mv -n "<destination>" "<source>"`)
  or `settings-edit` (`cp -p "<destination>" "<source>"`).
- Order: actions run in manifest order. Widening and refused items are collected
  and printed under `apply by hand`. After a `remove-settings-entry` that
  classifies narrowing but is refused, every later `trash-path` is also left to
  the human (its file may still be registered). The report ends with
  `applied <a>, already gone <g>, by hand <h>`.

### Undo

- Select journal lines whose timestamp equals the run id; process in reverse
  file order (read with `newline="\n"`, split on `\n` only). No line: exit 1.
- Nothing from the journal is passed to a shell. For each line, rebuild the undo
  command from kind, source and destination with the same formatter `apply`
  uses. Only an exact match is executed, in Python, and only when the
  destination lies under `<config>/_checkup_trash/`. Any other line is reported
  `not restored: run by hand` with the line.
- `trash`: needs the destination present and the source absent; make the
  parent; `os.rename`. Else report `not restored` with the reason.
- A line is valid only if it is consistent: for `trash`, the destination equals
  the trash destination of the source (with or without a `-<HHMMSS>` suffix);
  for `settings-edit`, the source basename is `settings.json` or
  `settings.local.json` and the destination is a `settings-backup` file whose
  name ends `-<level>-<source basename>`. An invalid line is `not restored`.
- `settings-edit`: the settings path must not be a symlink and, when present,
  must be owned by the current user. The backup must be a regular file that parses as JSON. If
  the settings file exists, first copy it to a new backup (mode `0o600`) and
  journal that as a `settings-edit` under a new run id (printed, so this undo
  can be undone). Stage the restored bytes in a temp file next to the
  `realpath` of the settings file, keep the live file's mode (`0o600` when it is
  absent), and `os.replace`. Print a warning that all later edits of the file,
  permission rules included, were reverted. SKILL asks consent first.
- A permission denial stops the whole undo at once. Another failure skips that
  line and goes on. After a `trash` line fails, every `settings-edit` line of
  the run is skipped (a restored hook must not run a file that is not back).
  Any `not restored` gives exit 1.

### Emitter (`tombstones.py`)

- `--manifest <file>`: also write the manifest. The file is opened with mode
  `"x"`; an existing file is an error (stderr, exit 1). The report is unchanged.
  With no survivors, `actions` is `[]`.
- `_registration_nodes(settings: object) -> Iterator[tuple[str, list[str | int], object, dict] | None]`
  yields `(event, container path, matcher, node)`; `_registrations` consumes it, so
  its current output is unchanged.
- `build_manifest(register: Path, config: Path, project_dir: Path, today: date) -> tuple[dict, list[str]]`
  (manifest, notes). `run` and `build_manifest` share one scan helper, so the
  titles and survivors agree. Notes go to stderr.
- A registration gets a removal only when the retired artifact is the program it
  runs: the command is one simple command (no shell operator, `$(`, backtick,
  newline or unbalanced quote), and either its first word matches, or its first
  word is an interpreter (`python`, `python3`, `bash`, `sh`, `zsh`, `node`,
  `ruby`, `perl`) and its second word matches. Exec form uses `command` and
  `args` as the words. A tombstone with any other matching registration gets no
  removal for that registration and no `trash-path` at all, with a note "needs
  a hand edit".
- When the settings scan is incomplete (unreadable file, a command too long, or
  any `None` from `_registration_nodes`), no `trash-path` is emitted, with a
  note.
- A command that `shlex` cannot split (unbalanced quote) also makes the scan
  incomplete.
- One removal per matched registration node (`source_finding`: the first title
  in report order), all removals first, then the `trash-path` actions (sorted,
  unique disk survivors), so a hook leaves the settings before its file moves.

## Data flow

register + settings -> `tombstones.py --manifest` -> manifest file ->
`fix_findings.py --plan` (classify, refusal, print) -> user consent ->
`--apply` (backup/move, journal) -> `--undo <run id>` (journal -> restore).

## Reuse inventory

- `lib/claude_paths.py` `config_dir()`: default config dir.
- `skills/audit-tombstones/scripts/tombstones.py` `load_register`,
  `settings_commands`, `_registrations`, `_word_candidates`,
  `command_candidates`, `_resolve`, `_is_registered`, `filesystem_survivors`:
  the emitter reuses the report's matching, so manifest and report agree.
- `reference/conventions.md` "Reversible cleanup" and "Undo journal": contract.
- Trash, journal or classifier code: nothing found, greps tried:
  `trash|undo|journal|settings-backup|classification` in `lib`, `skills`, `dev`,
  `reference` (only prose and unrelated uses).

## Alternatives considered

1. Smallest diff: `SKILL.md` only, the model follows `conventions.md` by hand.
   Rejected: the PRD asks for a script; hand execution is the failure it fixes,
   and the never-widen rule could not be tested.
2. Run the journal's `undo:` strings with `sh -c`. Rejected: executes text from
   a file. Rebuild-and-compare gives the same effect without a shell.
3. Chosen: one stdlib script with a pure classifier. The extra size buys a
   testable never-widen rule and a tested undo.

## Risks & edge cases

- Accepted, fixed by the PRD: `remove-settings-entry` of a hook is narrowing,
  although a guard hook (for example `PreToolUse`) can deny tool calls, so its
  removal can allow more. The PRD states this classification and its motive is
  retired hooks. Limits: only a whole registration whose program is a retired
  artifact is emitted; `--plan` names the event of each removal and marks
  `PreToolUse`, `PermissionRequest` and `UserPromptSubmit` with "may block tool
  calls today"; the SKILL requires consent before `--apply`.
- A registration edited after the scan no longer matches its digest and blocks
  the run, so its file is not trashed.
- A hand-written manifest cannot trash a file that a live registration names:
  the live reference check refuses it.
- An unknown action in a manifest rejects the file (exit 2, nothing runs);
  `classify` also returns widening for it, as the PRD's two rules require.
- A settings rewrite changes formatting; undo restores the exact bytes.
- Accepted, fixed by `conventions.md` ("restoring a settings backup also
  reverts every later edit"): undo restores the registrations as they were
  before the run, also when an artifact was already gone at apply time.
- Accepted: ACLs on a settings file are not copied by the atomic replace.
- Accepted: identical registrations under one matcher are interchangeable.
- Accepted, single-user tool (the lock serializes `fix_findings` runs): an edit
  by another program in the short time
  between the last re-read and `os.replace`, or a destination created between
  the existence test and `os.rename`, is not detected.
- Accepted, fixed by `conventions.md` (a line is written only after success): a
  crash or full disk between an action and its journal line leaves no line. The
  item is still in the trash root or settings backup, at a predictable path, and
  `--apply` prints each intended action before it runs it.
- A journal editor already has the user's rights; the consistency rules stop a
  damaged line, not an attacker.
- Emptied trash: undo reports each unrestorable item. Nothing here empties it.
- A backup can hold a secret; the SKILL says so.
- Likely next changes: more emitters (schema is versioned), a `disable` action
  (new action type plus journal kind), trash across filesystems (would replace
  the `os.rename` limit).

## Test strategy outline

`test_fix_findings.py` on a `tmp_path` config dir:
- classifier: each allowlisted location, each widening type, deny/ask removal,
  whole `permissions`/`hooks`, settings-file trash, unknown action;
  `classification: narrowing` on a widening action stays widening.
- parser: bad JSON, wrong version, unknown action, relative path, missing field.
- no override flag: `--force`-like arguments exit 2.
- `--plan` leaves the tree byte-identical.
- three `trash-path` actions: apply, three journal lines of one run id in the
  exact format, undo restores the tree.
- settings removal: backup exists, entry gone, undo restores bytes.
- mixed manifest: grant printed under `apply by hand`, not executed, exit 0.
- `PermissionError` patched on the second move: stops after one journal line,
  third not run, no retry (call count), exit 1.
- undo: occupied source, emptied trash, tampered undo command (not executed).
- refusals, collision suffix, target already gone, stale digest, `//` target,
  case-variant settings name, missing settings file at undo, nested `.claude`
  in a trash folder, symlinked settings target, symlinked trash folder, still
  referenced file, settings changed during edit, backup mode `0o600`,
  taken lock, symlinked journal, symlinked settings file, alias reference,
  intermediate settings link, glob reference, apply-undo-apply-undo of one
  path, journal at capacity, permission denial during undo, settings restore skipped after a failed trash
  restore, over-size manifest.

`test_tombstones.py`: a survivor yields a manifest; `apply` trashes the artifact
and removes the registration; `undo` restores both; an existing manifest file is
not overwritten; the manifest holds no command text (`s3cr3t` case);
`guard.py && pidash.py` and `guard.py --skip pidash.py` emit no action.

## Review log

- dispatch 1 non-blockers 5-11 and questions 12-13: all folded into the sections above.
dispatch 1 (claude): cardinal-sin 0, blocker 4, non-blocker 7, question 2
- dispatch 2 blockers fixed above, or bounded and accepted in Risks where the PRD or `conventions.md` fixes the behavior; non-blockers (matcher in digest, incomplete scan, journal paths) folded in.
dispatch 2 (codex): cardinal-sin 0, blocker 16, non-blocker 3, question 2
dispatch 3 (codex): cardinal-sin 0, blocker 10, non-blocker 3, question 0
- run 1 failed (blockers open after dispatch 3); they are fixed or accepted above; loop-mode retry follows.

dispatch 1 (claude): cardinal-sin 0, blocker 0, non-blocker 7, question 1
- retry dispatch 1 non-blockers, for the implementor: (1) undo treats "source present, destination absent" as already restored, not a failure; (2) pass the manifest's settings files to `refusal`; (3) a completed run that leaves a narrowing item by hand exits 0, `--plan` exits 0; (4) `--plan` shows already-gone and stale-digest outcomes; (5) absolutize `--config-dir` and `--project-dir` in emitter and CLI; (6) match the basename against whole path segments, not substrings; (7) any unreadable or too-long finding of the shared scan suppresses `trash-path`.
- retry dispatch 1 question: the trash walk is the exception to the PermissionError rule (refusal, run goes on); the interpreter test uses the first word's basename.
dispatch 2 (codex): cardinal-sin 0, blocker 3, non-blocker 2, question 1
- retry dispatch 2: blockers, the two non-blockers and the question are fixed above.
dispatch 3 (codex): cardinal-sin 0, blocker 3, non-blocker 0, question 0

### Open blockers (retry run, proposed fixes not applied)

1. Relative glob bypasses the live-reference check (`cd "$HOME/hooks" && bash retired-*.sh`). Fix: refuse the trash when an unresolved relative glob can match the target basename.
2. Journal capacity can block undo of a settings edit (no room for the safety-copy line). Fix: reserve that line's room before each settings edit.
3. A reserved trash directory can be reused as a destination parent, so a repeated undo restores a later run's partial directory. Fix: never build a destination beneath a path that a journal line names.
