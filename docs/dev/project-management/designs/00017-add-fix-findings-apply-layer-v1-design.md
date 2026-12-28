# Design: fix-findings apply layer (PRD 00017)

One rule shapes this design: **act only on the clear case, leave every other case
to the person.** "By hand" below means: print the action under `apply by hand`
with one reason, change nothing, go on with the next action.

The only change that this tool makes is a move into the trash root, and the move
back. It moves two things: one hook file, and one plain skill. It never writes a
settings file: that is PRD 00051.

## Architecture fit

A new skill `skills/fix-findings/` beside the audits. The audits stay read-only;
this skill is the only scripted writer. One script does the deterministic work
(parse, classify, plan, apply, undo). `SKILL.md` runs it and asks for consent. It
implements the trash root and the undo journal of `reference/conventions.md`.
`audit-tombstones` is the one manifest emitter.

`fix_findings.py` imports the settings scan from `audit-tombstones/scripts`, so
the report and the apply read hook commands in the same way. The bootstrap is the
one of `audit-references/scripts/references.py` (lines 21-26). Python floor: 3.9.

It is a local tool for one user. It protects that user from a wrong or stale
manifest and from their own later changes. It does not protect against a program
that can already write in the config dir: such a program can edit the settings.

## Module placement

New:
- `skills/fix-findings/SKILL.md`
- `skills/fix-findings/scripts/fix_findings.py`
- `skills/fix-findings/scripts/test_fix_findings.py`
- `reference/fix-manifest-schema.md`

Edit:
- `skills/audit-tombstones/scripts/tombstones.py` (`--manifest`, helpers, one
  bounded file read)
- `skills/audit-tombstones/scripts/test_tombstones.py` (emitter tests)
- `skills/audit-tombstones/SKILL.md` (one table row for `--manifest`)
- `README.md` (one table row, and the `python3` script list)
- `CHANGELOG.md` (`[Unreleased]` / `Added`, one line per `feat` commit)

`dist/` changes only at release (`dev/bin/release-build`). Do not rebuild it here.

## Interfaces & contracts

### Manifest (`reference/fix-manifest-schema.md`)

```json
{"version": 1, "actions": [{"action": "trash-path", "target": "/abs/path", "source_finding": "text"}]}
```

- `version` is the integer `1`. `source_finding` is a non-empty string. Unknown
  keys, `classification` included, are ignored.
- `action` is one of `trash-path`, `remove-settings-entry`, `add-permission`,
  `enable-plugin`, `grant-scope`. Any other value rejects the whole manifest.
- `target` is a non-empty string or a non-empty object:
  - `trash-path`: an absolute path string. An object rejects the whole manifest; a
    string that is no absolute path is by hand (check 2);
  - `remove-settings-entry`: `{"file": str, "allow": str}` for one
    `permissions.allow` entry, `{"file": str, "event": str}` for the hooks of one
    event. The parser accepts any other non-empty object too, and lists it.
- Only `trash-path` is applied. Each other action is listed for the person.
- A manifest never holds a hook command: a command can hold credentials.

### `fix_findings.py`

```python
NARROWING, WIDENING = "narrowing", "widening"
ACTIONS = ("trash-path", "remove-settings-entry", "add-permission", "enable-plugin", "grant-scope")
TRASH_FOLDERS = ("hooks", "skills")
SETTINGS_NAMES = ("settings.json", "settings.local.json")
MAX_ENTRIES = 5000            # directory entries examined in one search
MAX_LINKS = 40                # links followed for one path
SEARCH_SKIP = ("__pycache__", ".*_cache", "*.log", "*-cache.json")  # fnmatch on a name

class ManifestError(Exception): ...
class Blocked(Exception): ...          # an executed step failed: the run stops

@dataclass(frozen=True)
class Action:
    action: str
    target: object
    source_finding: str

def parse_manifest(text: str) -> list[Action]            # raises ManifestError
def classify(action: str, target: object) -> str         # pure
def is_present(path: str) -> bool                        # raises OSError
def trail(path: str) -> list[str]                        # raises OSError
def definition_keys(text: str) -> dict | None            # pure
def names_trash_path(line: str, destination: str) -> bool   # pure
def settings_lead_inside(config: Path, project_dir: Path) -> bool   # raises OSError
def run(actions: list[Action], config: Path, project_dir: Path, now: datetime, execute: bool) -> int
def undo(run_id: str, config: Path, project_dir: Path) -> int
def main(argv: list[str] | None = None) -> int
```

CLI: exactly one of `--plan <manifest>`, `--apply <manifest>`, `--undo <run id>`;
optional `--config-dir` (default `claude_paths.config_dir()`) and `--project-dir`
(default: current directory). `main` makes both absolute with `os.path.abspath`,
and exits 2 when one of them holds a `..` segment before that: behind a link, `..`
is another folder than `abspath` gives. No flag overrides the classification.

`--plan` is `run(..., execute=False)` and `--apply` is `run(..., execute=True)`:
one code path, so the plan and the apply decide in the same way.

Exit codes: `0` the run finished (by-hand items do not change this); `1` a step
was blocked, the journal is not usable, or an undo was not complete; `2` invalid
manifest, missing config dir, or usage.

Each file, the manifest and the journal included, is read with
`tombstones.read_limited`, which accepts only a regular file of at most
`tombstones.MAX_BYTES`.

### `classify`: an explicit narrowing allowlist

`NARROWING` only for:
- `trash-path`;
- `remove-settings-entry` with exactly the keys `file` and `allow`, both strings.

Everything else is `WIDENING`: every hook registration, `statusLine`, `deny` and
`ask` entries, any other shape, any unknown action. A hook of any event can be a
guard (a `Stop` hook can block the end of a turn), so its removal is never clear.

A narrowing `remove-settings-entry` is by hand too, with the reason `settings
files are edited by hand`. The checks below are for `trash-path`.

### `trail`: every path that opening a path goes through

Walks an absolute path from `/`, one segment at a time. Adds each step (resolved
parent plus segment) to the list. When a step is a link, goes on with the text of
the link in its place. The last element is the real path. More than `MAX_LINKS`
links: `OSError`. A step that does not exist is not an error.

So a path needs the target when the target is in its trail: the path is the
target, is inside it, or reaches either through any link of a chain.

### `definition_keys`: the frontmatter of a skill, agent or command

Turns CRLF into LF. Text that does not start with `---` (after a BOM and blank
space) has no frontmatter: `{}`. Otherwise it returns the keys of
`lib/frontmatter.py` `typed_fields`, and `None` when that is no mapping, gives no
key at all, or has `hooks` among the keys, or `hooks`, `name` or `DOCUMENT` among
the keys that it could not read. So `None` means: it registers hooks, or nobody
knows.

### `settings_lead_inside`: the check before every mode

True when the trail of one of the four active settings files (`SETTINGS_NAMES` in
`<config>` and in `<project_dir>/.claude`), also of a link that leads to nothing,
holds the real path of `<config>/hooks`, `<config>/skills`, the trash root or the
journal, or a path inside one of them (`casefold()`). Then `--plan`, `--apply` and
`--undo` do nothing and exit 1: `a settings file leads into a folder that this tool
changes`. An `OSError` counts as true. So no move, no undo and no journal line can
change, add or remove an active settings file.

### By-hand checks of a trash move

The **target path** below is `<real path of config>/<folder>/<name>`. A comparison
that finds a hit uses `casefold()`; one that leaves something out of a search
compares the exact path. "Present", "absent" and "taken" always mean
`is_present`, here, in the move and in the undo: `os.lstat` works (a link counts as
present), and only `FileNotFoundError` or `NotADirectoryError` means absent. Any
other error is raised.

Run in this order, just before the move, on live files. The first check with a hit
gives the reason. An `OSError` or `ValueError` in a check is also a by-hand
reason: nothing ran yet. A target that equals an earlier one that moved (for
`--plan`: that would move) is `nothing to do`.

1. The target holds one of `|`, `"`, `$`, `>`, a backtick or a backslash, or is not
   `str.isprintable()`. (`main` exits 2 when the config dir itself does.)
2. The target is not exactly `<config>/<folder>/<name>`, with `folder` in
   `TRASH_FOLDERS` and a real directory (`os.lstat`, so a linked folder is by
   hand), and `name` one normal ASCII path segment (not empty, `.` or `..`).
   After this check, an absent target is `nothing to do`, and the checks below do
   not run.
   A present target must be one of these, else it is by hand:
   - in `hooks`: a file or a link to a file, no folder;
   - in `skills`: a folder or a link to a folder that holds a regular `SKILL.md`
     and no `.claude-plugin` entry (such a folder loads as a plugin with its own
     hooks). `definition_keys` of that `SKILL.md` gives at least one key, and `name`
     is absent or equals the folder name.
3. The trash path of the target is taken, or a journal line names it
   (`names_trash_path`), or a folder between `<config>` and it is present and is not
   a real directory (`os.lstat`). So one trash path has one journal line, ever.
4. `settings_commands` returned a finding: one of the four active settings files
   (`SETTINGS_NAMES` in `<config>` and in `<project_dir>/.claude`) cannot be read
   whole.
5. The manifest holds an action whose target object has a `file` that is not one
   of the four active settings files. Reason: `run this from the project of <file>`.
6. A live registration is unclear (`is_unclear`), or `resolved_registrations`
   returned a finding (a command too long to check), or the folder that it runs in
   is not known: one of its candidates
   - is `cd`, `pushd`, `popd` or `chdir`, or starts with `-C`, `--chdir`,
     `--directory` or `--cwd`; or
   - is a relative path with a `/` that is absent below `<project_dir>`.
7. Something live needs the target:
   - a candidate of a live registration contains the stem (`Path(name).stem`) of
     the target, or its last path segment is `<folder>` (a loader of the whole
     folder, in any spelling);
   - the target path is in the trail of an absolute candidate, or the last path of
     that trail is above the target path;
   - the target path is in the trail of `<project_dir>/<candidate>` for a relative
     candidate (hooks run in the project folder).
8. Another file needs the target. The search set, in `<config>` and in
   `<project_dir>/.claude` (once when they are the same folder), is every file
   below `hooks`, `agents` and `commands`, each `skills/*/SKILL.md`, and the active
   settings files (their other keys can name a skill or a script), without the
   target and what is below it. A file or folder whose name matches
   `SEARCH_SKIP` is left out: logs and tool caches name everything and load
   nothing. A hit is:
   - the stem of the target occurs in the text (`utf-8`, `errors="ignore"`) of a
     file, read through a link; for a settings file also in
     `json.dumps(json.loads(text), ensure_ascii=False)`, which has no escaped names;
   - `definition_keys` gives `None` for a `SKILL.md`, or for a `.md` file below
     `agents` or `commands`: its hooks are not in the scan of check 6 and 7;
   - the stem of a file, or of the folder of a `SKILL.md`, equals the stem of the
     target: the removal can make an item of the same name active;
   - the target path is in the trail of any path of the search set, or of a link
     directly in `skills`;
   - what cannot be searched: a link to a folder below `hooks`, `agents` or
     `commands`, an entry of the search set that is no regular file and no folder
     after its links (a broken link, a pipe), a file that is too large, more than
     `MAX_ENTRIES` directory entries of any kind.
   The reason lists every file that names the target, at most 10, then the count.

For `--plan`, check 8 leaves out the paths of moves that the plan already counted.
`--apply` uses the same set; there it changes nothing.

### Move and journal

Paths of one run, with `run_id = now` in UTC as `%Y-%m-%dT%H:%M:%S.%fZ`:

```python
def trash_path(config: Path, run_id: str, source: str) -> str
    # <config>/_checkup_trash/<run_id[:10]>/<folder>/<name>
def journal_line(run_id: str, source: str, destination: str) -> str
    # - <run_id> | trash | "<source>" -> "<destination>" | undo: test ! -e "<source>" && mkdir -p "<source parent>" && mv -n "<destination>" "<source>"
```

This is the `trash` row of the kinds table in `conventions.md`, with the double
quotes that "Reversible cleanup" asks for in journal lines.

`names_trash_path(line, destination)` is true when the line holds
`"<destination>"` or ` -> <destination> | `: the forms of a tool line and of a
hand-written line per `conventions.md`.

**Journal check**, before the first action, for `--plan` too. Unless all of this
holds, nothing runs, exit 1:
- the journal `<config>/checkup-undo-log.md` is absent, or it is a regular file
  (`os.lstat`) with one hard link;
- its size, plus 1 when its last byte is not a newline, plus the lines of all
  `trash-path` actions whose target has the form of check 2, is at most
  `MAX_BYTES`. So `--undo` can always read what `--apply` wrote.

`--apply` then opens it with `O_RDWR | O_APPEND | O_CREAT | O_NOFOLLOW |
O_NONBLOCK` (mode `0o600`), takes `fcntl.flock(LOCK_EX | LOCK_NB)` until the end of
the run, repeats the whole journal check on the open file, and reads the lines for
check 3 from it. If this fails, nothing runs (exit 1). If the last byte is not a
newline, write one first.

**Move**: make the parent folder of the trash path, `os.rename`, check that the
source is gone and the destination is present, then write, flush and sync the
journal line. An `OSError` in the move is `Blocked`: print the action and the
error, print the actions that did not run, exit 1. No retry, no force. If the
journal write fails: print the unwritten line, stop, exit 1.

### Output

- `--apply` prints `run id: <run_id>` first.
- One line per action before it runs: `<classification> <action> <target> (<source_finding>)`.
- `apply by hand:` with one line per by-hand action and its reason.
- `not checked: other projects and other .claude folders, managed settings, plugins, MCP servers, scripts outside the hooks folders, other files of a skill, instruction files, built-in items of the same name, logs and caches, files that a script loads without naming them`
- Last line: `applied <a>, nothing to do <n>, by hand <h>`; for `--plan`:
  `would apply <a>, nothing to do <n>, by hand <h>`.
- Targets, findings, reasons, error texts and rejected journal lines are printed
  with `json.dumps`, so a control character cannot reach the terminal. The one
  exception is an unwritten journal line: check 1 made it safe, and the person
  copies it.
- A target object is printed only as its `file`, `event` and `allow` values that are
  strings, plus `other fields not shown` when it has others: a hand-written
  manifest can hold a command.
- No output holds text of a hook command: it can hold credentials. A reason of
  check 6 or 7 names only the settings file and the event. An error in any check
  is printed as its class name and `strerror`, never as `str(error)`, which can
  hold a candidate.

### `undo`

The run id must match `\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z` in full, else
exit 2. Open the journal read-only with the same tests and lock. Too large → exit
1, with the advice to use the `undo:` commands by hand. Keep the lines that start
with `- <run id> | `. None → exit 1.

Go through them in reverse file order. A line counts only when it is exactly what
`apply` writes: take `source` from it, then `source` passes check 1 and the form
of check 2 (its folder may also be absent), and the line equals
`journal_line(run_id, source, trash_path(config, run_id, source))`. Any other line
is `not restored`, with the line. No journal text goes to a shell.

The first row that fits gives the result:

| state | result |
|-------|--------|
| source present, destination absent | `nothing to do: the source is present and the trash holds nothing` |
| both present, or both absent | `not restored`, with the reason |
| another journal line names the destination (`names_trash_path`) | `not restored: another line names this trash path`, with that line |
| a folder between `<config>` and the destination is no real directory | `not restored`, with the folder |
| source absent, destination present | make the parent, `os.rename`, check that the source is present and the destination is gone: `restored` |

An `OSError` on a line, or a failed check after the move, is `not restored`, with
the error; the other lines still run. Any `not restored` → exit 1. Undo writes no
journal line: a second undo finds `nothing to do`.

### `tombstones.py`

```python
def known_dirs(config: Path, project_dir: Path) -> dict[str, str]
    # the dict that run() builds today
def is_unclear(command: str, args: tuple[str, ...] | None) -> bool
    # one of the texts, without the known variables (_VARIABLE), holds ".." or one of * ? [ ] { } $ ` \ or NUL
def build_manifest(register: Path, config: Path, project_dir: Path, today: date) -> dict
MAX_BYTES = 5 * 1024 * 1024  # of one file read
def read_limited(path: Path) -> bytes
    # opens with O_RDONLY | O_NONBLOCK and follows links; OSError when the open file is
    # no regular file (fstat) or gives more than MAX_BYTES bytes
```

- `load_register` and `settings_commands` use `read_limited` in place of
  `read_bytes`. Their errors stay as they are: a pipe or an over-size file is now
  "cannot use register" or "cannot read", as any other `OSError`.
- `_resolved_registrations` becomes `resolved_registrations`. No behavior change.
- `build_manifest` makes both dirs absolute, then for each tombstone:
  - for each registration that the report flags for it (`_is_registered` with the
    candidates): `remove-settings-entry` with `file` and `event`, for the person;
  - for each disk survivor: `trash-path`.
  All settings entries come first, then the trash moves (sorted). Equal actions
  appear once. `source_finding` is `<name>: dead since <decided_on>`, for a
  settings entry followed by `, remove each <event> hook that matches <raw>`: the
  artifact as the register writes it. So one line stands for every such hook of
  the event. No survivor → `actions` is `[]`.
- `--manifest` (a flag): print the manifest as JSON in place of the report. The
  script writes no file. An unusable register: the stderr line and exit 1 of today.
  Without the flag nothing changes. The emitter decides nothing about safety:
  `fix_findings.py` checks each action live.

### `SKILL.md` of fix-findings

Frontmatter: `name: fix-findings`; `description: Use when applying the safe fixes
of an audit from a fix manifest, or undoing such a run. Triggers on "fix
findings", "apply audit fixes", "undo checkup fixes".`

Run every step from the root of the main checkout, or give that folder as
`--project-dir`: from another folder the script does not see the project's hooks.

Steps: (1) get a manifest (the output of `tombstones.py --manifest`, saved as a new
file in a temporary folder, or hand-written per
`${CLAUDE_PLUGIN_ROOT}/reference/fix-manifest-schema.md`); (2) run `--plan` and
show the whole output; (3) ask for consent; (4) run `--apply`, give the run id;
(5) leave the `apply by hand` items to the person, who edits per
`${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`; a retired hook needs its settings
entry removed first, then a new manifest moves its file; (6) `--undo <run id>` on
request, newest run first. It says: nothing here empties the trash root, and
emptying it ends the recovery window; a trashed item can still hold a secret.
Script failure follows the contract in `conventions.md`.

## Data flow

register + settings + disk → `tombstones.py --manifest` → manifest →
`fix_findings.py --plan` (classify, checks) → consent → `--apply` (same checks,
then move, then journal line) → `--undo <run id>` (journal → move back).

## Reuse inventory

- `lib/claude_paths.py` `config_dir()`: default config dir.
- `lib/frontmatter.py` `typed_fields(text)`: the name and keys of a `SKILL.md`, and
  the keys that it could not read (`DOCUMENT` for the whole block).
- `skills/audit-tombstones/scripts/tombstones.py`: `settings_commands`,
  `resolved_registrations` (with its candidates), `_VARIABLE`, `_is_registered`,
  `filesystem_survivors`, `load_register`. The apply uses the first two for its
  live check, so no second reader of hook commands exists.
- `skills/audit-references/scripts/references.py:21-26`: the import bootstrap for a
  sibling skill's scripts.
- `reference/conventions.md` "Reversible cleanup" and "Undo journal": the contract.
- `trail`: `os.path.realpath` gives only the end of a link chain, and the standard
  library has no function for the steps. Nothing in the repo does it.
- Trash, journal or manifest code: nothing found, greps tried:
  `trash|undo|journal|settings-backup|manifest|classif` in `lib`, `skills`, `dev`
  (only prose and the permission classifier of audit-config, a different thing).

## Alternatives considered

1. Smallest diff: `SKILL.md` only, the model follows `conventions.md` by hand.
   Rejected: hand execution is the failure that the PRD fixes, and the
   never-widen rule could not be tested.
2. The failed design plus its three proposed fixes. Rejected: each fix adds a
   special case (glob matching, journal space reservation, a scan of all earlier
   destinations). It also trashed hook scripts that a dispatcher loads.
3. Also edit settings files (`permissions.allow` entries, observer hooks), with a
   backup and an undo. Rejected for this PRD after three reviews: most of the open
   blockers were about this part, and no audit emits an `allow` action yet. It is
   PRD 00051.
4. Also move agents and commands. Rejected after review: an agent definition can
   itself be the restriction (its `tools`, the `agent` key of the settings), and it
   is known by its frontmatter `name`, not by its file name. `commands` holds
   nested folders with the same problem. They stay with the person.
5. Chosen: one kind of change, an allowlist for the target, and one text search
   instead of shell analysis. The extra size over option 1 buys a tested
   never-widen rule and a tested undo.

## Risks & edge cases

- **By hand too often.** One unclear hook command, a test file that names the
  script, or a common name leaves the move to the person. Intended: the reason
  names the file, and nothing is lost. Measured on the author's setup: 0 of 22
  commands are unclear, no link is below `hooks`, `agents` or `commands`, and each of
  the 49 skills is a plain skill with an equal name. Each of the 18 hook scripts has
  a test below `hooks/tests/` that names it. So a retired hook moves only after the
  person removed its settings entry and its tests, which a retirement needs anyway.
- **Two retired files that name each other** stay by hand. A chain clears when the
  naming file moves first, or with a new run.
- **A script loads a file without naming it, or a live script outside the `hooks`
  folders names it.** Accepted: the first is not visible in text. The second would
  need a read of every live program (on the author's setup one is 29 MB, too
  large, and would put every move by hand). The `not checked` line says so,
  consent comes first, and undo restores the file.
- **A file that is code but has the name of a log or a cache** is not read. The
  `not checked` line says so. Without `SEARCH_SKIP`, logs and caches name all 18
  hook scripts and all 49 skills of the author's setup, so nothing would move.
- **The live check changes between plan and apply.** The apply checks again just
  before each move. An action that was by hand in the plan can then run; it passed
  every check live.
- **Crash or failed journal write after a move.** Accepted, fixed by
  `conventions.md` (a line only after success, then stop). The item is in the trash
  root at a path that encodes its source, and the output names it before the move.
- **Another program writes in the moment between the last check and the rename.**
  Accepted for a single-user tool. The lock covers two runs of this tool.
- **Trash root as a link, for example to another disk**: every move is by hand.
- **Name case on a case-insensitive disk**: undo gives the name the case of the
  manifest. The name checks ignore case.
- **Limits**: `MAX_BYTES` for each file, `MAX_ENTRIES` for the search (323 entries on
  the author's setup), `MAX_LINKS` for a link chain. Old trash stays until the
  person deletes it, per `conventions.md`.
- **The same item twice on one day**: after an undo, the tool does not move an item
  of that name again on the same UTC day. The person can, or the tool tomorrow.
- **Owner and rollback**: the person who runs it owns the run. Undo is the
  rollback, the journal and the output are the record. The schema has a `version`.
- Likely next changes: settings edits (PRD 00051: a second journal kind, a second
  set of checks); more emitters (they only write a manifest); targets outside the
  config dir such as `~/.pidash` (`conventions.md` has `external/`; it needs its
  own allowlist in check 2 and in `trash_path`).

## Test strategy outline

`test_fix_findings.py`, on a `tmp_path` config dir with an isolated `HOME`:
- `classify`: each narrowing form; each widening action; a hook entry of
  `PreToolUse` and of `Stop`, `statusLine`, `deny`, an extra key, an unknown
  action; `classification: narrowing` on a widening action stays widening.
- `parse_manifest`: bad JSON, wrong version, unknown action, missing field, empty
  target, over-size file. An override flag such as `--force` exits 2.
- `trail`: a plain path, a relative link, an absolute link, a chain that passes
  through a folder and leaves it, `..` in a link, a loop (`OSError`); the last
  element equals `os.path.realpath`.
- `--plan` leaves the tree byte-identical and predicts what `--apply` then does.
- Three trash moves: three journal lines of one run id in the exact format; undo
  restores the tree; a second undo changes nothing and exits 0.
- No settings file ever changes: an `allow` entry, a `deny` entry and a hook entry
  are all printed under `apply by hand`, and the settings bytes stay equal.
- Undo of an emptied trash root: `not restored`, exit 1.
- Run A, its undo, run B with the same target on the same day: by hand. After a
  failed journal write the trash path is taken, so a second move is by hand too.
- By hand, nothing moved: a target in `agents` or `commands` or elsewhere, a
  relative path, a nested target, an ancestor, a plugin folder, a settings file; a
  folder in `hooks`; a skill with `.claude-plugin`, without `SKILL.md`, with another
  `name`, with a `hooks` key, with frontmatter that cannot be read; a skill that a
  settings key names; `hooks` without read permission; a live command that ends in
  the folder (`make -C$HOME/.claude/hooks`); `skills/live/SKILL.md` as a link into
  the target; `skills` as a link to the config dir; a live command that names
  the target directly, through a link, through its folder, with a wildcard
  (`cd "$HOME/hooks" && bash retired-*.sh`), with an unknown variable, with `..`
  through the target; a dispatcher in `hooks/` that imports the target, as a file
  and as a link to a file elsewhere; `hooks/live.py` as a link to the target, and
  as a link that passes through the target; a linked folder and a broken link below
  `hooks` and `agents`; a script in the project's `.claude/hooks` or an agent
  definition that names it; a project skill of the same name; an unreadable
  settings file and a pipe in its place (the test has a time limit); a taken trash
  path; a linked folder on the trash path; a manifest with a settings entry of
  another project.
- A name in `hooks/x.log` or in `hooks/.ruff_cache/` does not stop the move.
- A relative link as target: moved, one journal line, undo restores the link.
- The same action twice: `--plan` and `--apply` both count one and one `nothing
  to do`.
- `os.rename` patched to raise `PermissionError` on the second move: one journal
  line, the third action does not run, one call per action, exit 1.
- Journal: a link, a hard link to `settings.json`, a pipe, a held lock, a size that
  the run would pass (`--plan` and `--apply` both stop before any change), a
  failing append (prints the unwritten line), a file without a final newline; a
  changed undo command is not executed.
- Mixed manifest: the move happens, the grant is printed under `apply by hand`,
  exit 0. An escape sequence in a file name that a reason shows is printed escaped.
- No output of any mode holds command text (`s3cr3t` case): a command that names the
  target, an unclear one, one with a quoted word over 255 characters that makes
  `os.lstat` fail, and a hand-written settings target with a `command` field.
- Undo when a hand-written line has the same destination, quoted or not: `not
  restored`. Two items `foo` and `foo.py` of one run are both restored.
- `definition_keys`: no frontmatter, CRLF, a fence that does not close, a nested
  `hooks` key, a flow mapping. An agent or a skill with a `hooks` key puts every
  move by hand.
- `settings_lead_inside`: `settings.json` as a link to a hook file, to the journal, as
  a dangling link into the trash root, and as a dangling link into a skill that an
  undo would bring back: no mode changes anything, exit 1. A link into a dotfiles
  repo is fine.
- The journal at the exact limit with and without a last newline: undo reads it. A
  journal that another run filled before the lock: nothing runs.
- By hand: `bash ./launch` with `<project>/launch` as a link to the target; a
  command with `cd`; `env -C subdir bash ./launch`; `make -Csubdir`; a relative path
  that the project does not have; a settings entry that writes the name with
  `\u0066`; two hook files whose names differ only in case, one naming the other
  (where the disk allows it). `--project-dir link/..` exits 2.

`test_tombstones.py`: an `is_unclear` table; a disk survivor yields a manifest that
`run` applies and `undo` reverses; a survivor that is still registered yields the
settings entry and the move, both by hand, and after the entry is gone a new
manifest moves the file; the manifest holds no command text (`s3cr3t` case);
`--manifest` prints JSON that `parse_manifest` accepts and creates no file; a pipe
as register or as settings file ends with an error, not a wait; an over-size
register is refused.

## Review log

A wider design, which also edited settings files, had three reviews on 2026-12-28
(cardinal-sin/blocker/non-blocker/question: claude 0/5/5/1, codex 1/9/2/0, codex
1/10/1/1). The third one still had blockers, so the PRD was split. Five of its ten
blockers belong to settings edits and are in PRD 00051. The others are fixed above:
bounded reads of regular files only, `..` in a command, link chains (`trail`), a
linked trash folder, a hard-linked journal, a journal limit that the plan sees.
The dispatches below are a new review of this smaller design.

Carried over, open:
- non-blocker: `//` in a command (the jq idiom `// empty`) resolves to `/`, which is
  above every target, so all moves go by hand with a reason that misleads. Safe; 0
  of 22 commands on the author's setup.

Dispatch 1. The four blockers are fixed above: a skill folder that is a plugin, a
frontmatter `name` that differs from the file name, the settings key `agent`, and an
error text that holds a hook command. Agents, commands and hook folders are no
longer moved.

- non-blocker, applied: a loader of the folder in another spelling; a `SKILL.md`
  that links into the target; the folder to run from; a clear undo message for an
  emptied trash; permission errors that `lexists` hides; which hook an entry means;
  the measured outcome on the author's setup.
- question, answered above: the shape of a `trash-path` target; hand-written journal
  lines in the undo.

dispatch 1 (claude): cardinal-sin 0, blocker 4, non-blocker 7, question 2

Dispatch 2. All findings are fixed above. The cardinal sin: `read_limited` for the
register and the settings. The blockers: settings that link to the journal, a
relative command behind a link, hooks in a definition, unread frontmatter, the
missing newline in the size, a quoted destination, a trash path after a failed
journal write (one path has one line now), case folding in an exclusion, `..` in a
folder argument, a manifest file that is a settings file.

- non-blocker, applied: `number` of a hook entry, escaped names in settings, a limit
  on directory entries, the check after an undo move.
- question, answered above: which target objects the parser accepts.

dispatch 2 (codex): cardinal-sin 1, blocker 10, non-blocker 4, question 1

Dispatch 3, the last one. It confirmed the fixes of dispatches 1 and 2, except two
that it could go around, and found three blockers. All three are closed above by
leaving something out:
- `--manifest <file>` could create an active settings file through a link. The
  emitter now prints the manifest and writes no file.
- An undo could bring back a file that a settings link leads to. Now no mode does
  anything when a settings file leads into a folder that the tool changes.
- `env -C subdir bash ./launch` ran a link that the search did not see. A command
  whose folder is not known now puts every move by hand.

No review ran after these three fixes: the limit is three dispatches. The author
checked the last two with a script on fixtures (each case of the finding is
caught) and on the real setup (0 of 22 commands by hand, no settings link).

- non-blocker, applied: a wrong hook number (the field is gone), command text in a
  hand-written target, the journal check under the lock, the claim about a failed
  journal write.
- non-blocker, open: a register with very long names can give a manifest over
  `MAX_BYTES`. `fix_findings.py` refuses it with exit 2, and nothing moves.
- question, answered above: the paths in a journal line are in double quotes.

dispatch 3 (codex): cardinal-sin 0, blocker 3, non-blocker 5, question 1
