# Design: audit-tombstones skill (PRD 00015)

## Architecture fit

A seventh focused, scripted audit skill in the existing shape: deterministic work
in `skills/audit-tombstones/scripts/tombstones.py`, shared model from `lib/`,
prose in `SKILL.md`, one registry line in the `audit-claude-config`
orchestrator. It is read-only.

## Module placement

New files:
- `skills/audit-tombstones/SKILL.md`
- `skills/audit-tombstones/references/tombstones.example.json`
- `skills/audit-tombstones/scripts/tombstones.py`
- `skills/audit-tombstones/scripts/test_tombstones.py`
- `skills/audit-tombstones/scripts/conftest.py` (copy of `skills/audit-prefix/scripts/conftest.py`)

Edits:
- `skills/audit-claude-config/SKILL.md`: add `audit-tombstones` to the registry after `audit-filesystem`, renumbering the entries below it.
- `README.md` and `CHANGELOG.md` (repo root): list the skill; `### Added` entry `**audit-tombstones**: ...` under `[Unreleased]`.

No file under `lib/` or another skill's `scripts/` changes.

## Interfaces & contracts

CLI: `tombstones.py [--register PATH] [--config-dir DIR] [--project-dir DIR]`
- `--register` default `Path.home() / ".local/state/claude-checkup/tombstones.json"`
- `--config-dir` default `claude_paths.config_dir()`
- `--project-dir` default `Path.cwd()`

**Register.** A JSON list of objects
`{"name": str, "decided_on": "YYYY-MM-DD", "successor": str, "artifacts": [str, ...]}`.
`name` is a non-empty string; `decided_on` matches `\d{4}-\d{2}-\d{2}` and then
parses with `date.fromisoformat`; `successor` is a string (may be empty);
`artifacts` is a non-empty list of non-empty strings.

**Pattern forms**, after expansion and `os.path.normpath`:
- absolute path or glob (`*`, `?`, `[...]` within one segment): checked on disk and in settings commands;
- bare name (no `/`), e.g. `pidash*`: checked in settings commands only, against a candidate's basename;
- the entry is malformed when a pattern is a relative path containing `/` (would depend on cwd), contains `**` (no recursive search) or contains NUL.

**Expansion** (patterns and command candidates): a leading `~`; `$HOME`,
`${HOME}`; `$CLAUDE_CONFIG_DIR`, `${CLAUDE_CONFIG_DIR}` (to `--config-dir`);
`$CLAUDE_PROJECT_DIR`, `${CLAUDE_PROJECT_DIR}` (to `--project-dir`).

**Path matching** is by segment, the same rule on disk and in commands: split
both on `/`; the pattern matches a path when the path has at least as many
segments and each pattern segment equals the path segment or `fnmatch.fnmatchcase`s
it (so an ancestor match counts and `*` never crosses `/`). In commands, a path
segment that holds one of `();<>|&` matches only an equal pattern segment, so a
wildcard never spans an operator (changed at the cycle 1 review gate). Matching has no
whitespace rule: a path with spaces (`/hooks/old pidash.sh`) matches
`/hooks/*pidash*`. What keeps a command line such as
`/hooks/x.sh --exclude pidash` from matching is the candidate set below, which
never holds the text of a shell-form `command` as one path.

**Functions:**
```python
MAX_ENTRIES = 10_000   # directory entries examined per pattern
MAX_MATCHES = 100      # matches kept per pattern
MAX_COMMAND = 4096     # characters of one command or args string examined

@dataclass(frozen=True)
class Tombstone:
    name: str
    decided_on: date
    successor: str
    artifacts: tuple[str, ...]

class RegisterError(Exception): ...

def load_register(path: Path) -> tuple[list[Tombstone], list[Finding]]  # raises RegisterError
def settings_commands(config: Path, project_dir: Path) -> tuple[list[tuple[str, str, str, tuple[str, ...] | None]], list[Finding]]  # (settings file, event, command, args; None = shell form)
def filesystem_survivors(pattern: str) -> tuple[list[str], list[str]]  # (matches, problems)
def command_candidates(command: str) -> set[str]
def path_matches(pattern: str, path: str) -> bool
def run(register: Path, config: Path, project_dir: Path, today: date) -> str  # the whole report
def main(argv: list[str] | None = None) -> int
```

**Register errors.** `load_register` opens the file directly (no `exists()`
pre-check). Only `FileNotFoundError` means missing. Any other `OSError`,
`UnicodeDecodeError`, `ValueError` (bad JSON), `RecursionError`, or a non-list
raises `RegisterError`; `main` prints one stderr line and exits 1. A missing
file, a whitespace-only file or `[]` prints exactly `no tombstones tracked`,
exit 0. Every completed check exits 0.

**Disk walk** (`filesystem_survivors`, path patterns only). Iterative, no
`glob` module, no recursion. Keep a frontier of paths starting at `/`; process
pattern segments left to right. For each frontier path and segment:
1. `os.lstat(path/segment)`: success keeps that literal child (so a literal `[`
   works); `FileNotFoundError`/`NotADirectoryError` mean no literal child; any
   other `OSError` is a problem `cannot read <path>`;
2. if the segment has `*`, `?` or `[` (also when step 1 found a literal child;
   union the two, deduplicated): iterate `os.scandir(path)` and keep names that `fnmatchcase` the segment (a
   name starting with `.` only if the segment does). `FileNotFoundError`/
   `NotADirectoryError` mean gone; any other `OSError`, raised on open or during
   iteration, is a problem.

Every entry examined (lstat or scandir item) counts toward `MAX_ENTRIES`; on
reaching it stop the pattern with problem `search budget exhausted: <pattern>`.
Past `MAX_MATCHES` matches, drop the rest with problem `more than 100 matches:
<pattern>`. Matches are the frontier after the last segment (a dangling symlink
counts). Each problem becomes an `INFO` finding
`tombstone check incomplete: <problem>`.

**Settings.** Files: `<config>/settings.json`, `<config>/settings.local.json`,
`<project>/.claude/settings.json`, `<project>/.claude/settings.local.json` (each
resolved path read once; a missing name does not use up its resolved path). Registrations: every `hooks.<event>[].hooks[]` entry (and a
flat entry with `type`) as `command` plus each `args` string, and
`statusLine.command` with event `statusLine`. A missing file is silent. A file
that cannot be read or parsed, is not an object, or holds a wrong-typed node on
that walk yields `INFO` `tombstone check incomplete: cannot read <path>`.

**Command candidates.** Matched per string (`command` and each `args` element,
never joined), as a SET so no split hides a survivor:
1. tokens = `shlex.shlex(s, posix=True, punctuation_chars=True)` with
   `whitespace_split=True`, `commenters = ""`. An operator token is a token made
   only of the characters `();<>|&` (an operator inside a longer quoted word
   stays part of that word). words = the other tokens. On `ValueError` (unbalanced quote): words = the
   pieces of `s` split on whitespace and on those operator characters, and `s`
   counts as holding an operator;
2. candidates = every word whole (a quoted argument keeps its spaces, so
   `bash "/hooks/old pidash.sh"` gives the path as one candidate); for every `=`
   in a word, the whole remainder after it (keeps `--opt="/path with spaces"`);
   and every piece of every word split on ``[\s=;&|()<>"'`]+``;
3. a word that differs from the string it came from and contains whitespace, a
   quote or one of the operator characters may be a nested shell string
   (`bash -c '...'`): apply 1-3 to it, at most 3 levels deep. The word itself always
   stays a candidate (changed at the cycle 1 review gate: dropping a word with an
   operator or an apostrophe gave a false green for a dangling registration);
4. the top-level string: a shell-form `command` is never a candidate itself,
   because the shell splits it. An `args` element is one argument, so it is
   handled as a word of step 3. With an `args` list, also an empty one, no shell
   reads `command` (exec form), so it is handled as an `args` element too.

So `/hooks/x.sh;MODE=pidash` gives `/hooks/x.sh`, `MODE=pidash` and `pidash`. As a
quoted word or an `args` element it also gives the whole text, which no wildcard
matches because of the `;`.
Each candidate is expanded and normpath'ed before matching.

A `command` or `args` string longer than `MAX_COMMAND` is cut to `MAX_COMMAND`
before step 1 and yields `INFO` `tombstone check incomplete: command too long in
<settings file> (<event>)`. This bounds candidate count and memory.

**Findings** (`audit="tombstones"`), `age = (today - decided_on).days`:
- `HIGH`, one per (tombstone, registration) that any pattern matches: title `<name>: dead since <decided_on> (<age> days), still registered: <event> hook matches <pattern>`; `file` = settings file. Command text is never printed (it can carry credentials and the report is saved in a tracked directory).
- `MEDIUM`, one per tombstone and distinct path on disk: title `<name>: dead since <decided_on> (<age> days), still on disk`; `file` = path.
- `MEDIUM`, malformed entry: `malformed tombstone #<index>: <reason>`; `file` = register.
- `INFO`: the incomplete-check cases.
- survivor `fix`: `remove it (successor: <successor or "none">)`.

Order: survivors first, age descending, then severity rank, then title;
malformed and `INFO` findings follow, by severity rank then title.

**Report.** No findings: the single line
`tombstones: green, <n> tracked, no survivors`. Otherwise `# Tombstones`, one
line per finding `- [SEVERITY] {title} ({location}) — {fix}` (location via
`findings.location`, omitted when empty), a `Summary:` line with counts, then
`## How to proceed`: (1) remove the settings registration first, then the files;
(2) if the retirement was reversed, delete the register entry; (3) nothing is
applied by this audit, ask the user before any change.

**Example register.** One pidash entry with artifacts
`["~/.pidash", "~/.claude/hooks/*pidash*"]`. The real hooks are all
`python3 ~/.claude/hooks/<x>.py` named `set-pidash-attention` (registered twice),
`cleanup-pidash-session`, `update-pidash-tasks`, `sync-pidash-on-agent-return`,
`clear-pidash-attention`; the test fixture uses these six and runs the shipped
example against them. Findings are never deduplicated across registrations.

## Data flow

register file -> `load_register` -> tombstones + malformed findings;
settings files -> `settings_commands` -> registrations + INFO findings;
per tombstone and pattern: `filesystem_survivors`, and `command_candidates` +
`path_matches` (or basename `fnmatchcase`) per registration -> findings -> sort
-> report on stdout.

## Reuse inventory

- `lib/findings.py`: `Finding`, `severity_rank`, `location`, `SEVERITIES`. (`sort_findings` has no age key, so sort locally.)
- `lib/claude_paths.py`: `config_dir()`.
- `skills/audit-prefix/scripts/audit_prefix.py:19`: the `lib/` sys.path bootstrap.
- `skills/audit-config/scripts/checks_hooks.py:33` `flatten_hooks`, `checks_security.settings_files`: same walk, but in another skill's `scripts/`, and `flatten_hooks` drops `args` and `statusLine`. A small local walk instead.
- `skills/audit-authoring/scripts/validate_skill.py`: validator for the new SKILL.md.
- Survivor or register helper: nothing found (`rg --files` over `skills/`, `lib/`).

## Alternatives considered

1. Smallest diff: add the check to `audit-config`. Rejected: the PRD asks for its own skill, and the check reads disk and a machine register.
2. `glob.glob` for disk plus raw substring search of settings text. Rejected: `glob` swallows read errors (false green), scans without limit and recurses per segment; a substring search cannot match globs and counts permission strings as hooks.
3. Chosen: standalone skill with a bounded segment walk and token-wise command matching. The extra size buys errors that are reported and a bounded run.

## Risks & edge cases

- Plugin `hooks.json`, `mcpServers` and hook `matcher` strings are not scanned; `SKILL.md` states this so green is not over-read.
- An entry with only bare names checks no files; `SKILL.md` tells the user to give each entry a path pattern.
- Commands that build a path at run time (other variables, concatenation) are matched only by bare names.
- A quoted word with spaces and no operator is read both ways: as one path and as a nested command. So `bash -c '/hooks/x.sh --exclude pidash'` is reported for `/hooks/*pidash*`. The two readings cannot be told apart without running the command; the audit shows a doubtful survivor, never hides a real one. `SKILL.md` states this.
- `os.scandir` of one huge directory is still bounded: iteration stops at the budget.
- Likely next changes: PRD 00016 (references) shares the settings walk, which can move to `lib/`; PRD 00017 (fix-findings) may add `--json-only`; plugin hook scanning. None is boxed in.

## Test strategy outline

`test_tombstones.py`, pytest with `tmp_path`, `HOME` monkeypatched, a register
path and fixed `today` on every run:
- green one-line output; glob survivor with age; literal path with `[`;
- dangling registration (script deleted) is `HIGH`; bare-name, `$HOME`, `args` and `$CLAUDE_PROJECT_DIR` forms;
- no hidden survivor: `#` before the path, path with spaces, `bash -c "... x.py; true"`, unbalanced quote, `bash -c 'python "/old tools/hook.py"'`, `bash -c 'run --script="/opt/Old Tools/run"'`;
- incomplete checks never print green: unreadable directory, budget exhausted (lower `MAX_ENTRIES`), unparseable settings;
- oldest death first across severities; malformed entries (`**`, NUL, relative) while later entries still run;
- inline token absent from the report;
- over-long command is `INFO`, never green; `hook[1].py` pattern reports both `hook[1].py` and `hook1.py`;
- candidate set against the pattern `/hooks/*pidash*`: the commands `/hooks/audit.sh --exclude pidash` and `/hooks/x.sh;MODE=pidash` are not flagged, and neither is `bash -c "/hooks/x.sh;MODE=pidash"` nor the `args` element `/hooks/x.sh;MODE=pidash`; the command `bash "/hooks/old pidash.sh"` and the `args` element `/hooks/old pidash.sh` are flagged;
- missing, empty, `[]` register; invalid JSON exit 1;
- pidash pre-cleanup fixture: exactly six hook findings plus `~/.pidash`;
- the example register loads with no malformed findings.

## Review log

Run 1 (3 dispatches) failed with 1 cardinal sin and 3 blockers open (unbounded `iglob` scan, swallowed `iglob` errors, recursion on deep patterns, lost quoted `=` value). This is run 2, rewritten to close them.

- non-blocker: two registrations under one event give identical lines; add a position such as `Notification[0].hooks[1]`.
- non-blocker: split candidates on `:` too.
- non-blocker: `Path.resolve()` raises on a symlink loop on 3.10; dedupe with `os.path.realpath`.
- non-blocker: relative hook commands are missed; say so in SKILL.md.
- non-blocker: SKILL.md limits should also name managed settings and other command-valued keys such as `apiKeyHelper`.
- non-blocker: SKILL.md should say bare names see only the basename.
- non-blocker: unencodable text could crash printing; `errors="backslashreplace"`.
- non-blocker: README's `python3` helper list also needs the skill.
- question: a hook with no `command` is silent (wrong type is INFO)?
- question: does the settings walk continue after a wrong-typed node (assume yes)?
- question: are matches kept when the budget is reached (assume yes)?
- question: is a future `decided_on` malformed or shown negative?
- question: is `<pattern>` in titles raw (assume raw)?
dispatch 1 (claude): cardinal-sin 0, blocker 0, non-blocker 8, question 5
- non-blocker: splitting a quoted path with spaces can yield a shorter prefix that falsely matches an artifact.
- non-blocker: dot files are skipped by disk wildcards but matched by command wildcards.
dispatch 2 (codex): cardinal-sin 1, blocker 2, non-blocker 2, question 0
- non-blocker: cutting an over-long command can break quoting; fall back to `s.split()`.
dispatch 3 (codex): cardinal-sin 0, blocker 2, non-blocker 1, question 0
Run 2 result: failed with 2 blockers open after dispatch 3.
1. The whitespace guard missed `bash "/hooks/old pidash.sh"` for `/hooks/*pidash*`. Suggested fix: keep quoted arguments as path candidates, and never wildcard-match composite command strings (include the whole string only for `args` elements).
2. The whole-command candidate `/hooks/x.sh;MODE=pidash` matched `/hooks/*pidash*`. Suggested fix: split on unquoted shell operators before wildcard matching.

Attended repair, 2026-12-25: both blockers closed by hand with the suggested fixes (path matching lost the whitespace rule; "Command candidates" steps 1-4; one new risk line; one new test line). The token lists of the examples were checked with `shlex` on Python 3.9.6 and on the default interpreter. No review dispatch ran on this repair. The implementation review of the PRD is the next check.
