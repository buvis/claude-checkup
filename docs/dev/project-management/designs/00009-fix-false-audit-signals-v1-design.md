# Design: Fix False Filesystem Audit Signals

## Architecture fit

Deterministic audit work stays in helper scripts; shared path/telemetry logic stays in `lib/`. The dormancy probe is in `lib/claude_paths.py`; memory and project verdicts are in `skills/audit-filesystem/scripts/`. No new module, no change to the finding schema.

## Module placement

Edits only:

- `lib/claude_paths.py`, `lib/tests/test_claude_paths.py`
- `skills/audit-filesystem/scripts/checks_memory.py`, `checks_projects.py`, `test_filesystem.py`
- `skills/audit-filesystem/SKILL.md` (lines 35, 39-45, 52-55 describe the old behaviour)
- `CHANGELOG.md` (`[Unreleased]` / `Fixed`, in the same commit as each fix)

## Interfaces & contracts

### `last_session_date(project_dir: Path) -> datetime | None` (same signature)

- Returns the max over: every parseable `modified` stamp of `_index_entries(project_dir)`, and the mtime (UTC aware) of every `project_dir.glob("*.jsonl")`.
- An index stamp with no timezone is read as UTC (`replace(tzinfo=timezone.utc)`).
- A transcript whose `stat()` raises `OSError` (broken symlink, removed during the run) is skipped.
- Returns `None` when there is no stamp and no readable transcript. `check_projects` then emits no dormant finding (unchanged). The PRD's "no-transcript fixture stays INFO" means the existing INFO "source path could not be resolved" for an unresolvable dir; a resolvable dir with no transcripts emits nothing, as today. Both are tested.

### `check_memory(config: Path, now: datetime) -> list[Finding]` (same signature)

Unknown-type and index findings are unchanged. All findings keep `audit="filesystem"`.

Contradiction finding, for every memory file in `present` (never `MEMORY.md`), whatever its type, age or project activity:

- severity `LOW`
- title of the first finding for a citing line: `f"{project}/{name}: memory cites missing path {token}, cited as: {line.strip()}"` (never truncated)
- title of every further missing token on that same line: `f"{project}/{name}: memory cites missing path {token}, cited on the same line as {first_token}"`
- every contradiction gets its own `LOW`; there is no cap. Each line is quoted once, so total output grows linearly with the file
- applies to dormant projects too: the PRD's dormant exemption covers only the age finding
- fix `"verify - the memory may document the removal itself"`
- file `str(path)`, line = 1-based line number of the first citing line
- one finding per (file, token)

Path tokens. New private helper `_missing_paths(text: str, config: Path) -> Iterator[tuple[int, str, str]]` yields `(line_no, token, line)`, one per distinct token. `config` is the audited config dir; "under it" is a component-aware prefix test (`startswith(os.path.join(str(root), ""))`) for `config` and `config.resolve()`:

- Candidate: a run starting `~/` or `/`, preceded by start of line, whitespace, backtick, quote, `(`, `[` or `=`, and ending before whitespace, backtick, quote, `(`, `)`, `,`, `;` or `|`. So relative paths never match. A candidate whose whitespace-delimited chunk holds `://` before it is part of a URL and is skipped.
- Strip trailing `.`, `:`, `!`, `]`, then a `#anchor` or `:<line>[-<line>][:<col>]` suffix, then trailing `.`, `:`.
- Skip templates: the token contains any of `* ? < > { } $ [ ]`, or `...`, or `…`.
- Skip tokens that contain a backslash (escaped spaces), a NUL, or `:/` or `:~` (colon-joined lists).
- Skip tokens written under `/tmp/`, `/private/tmp/`, `/var/folders/` or `/private/var/folders/` unless they are under the audited config dir: temp files are expected to vanish. Tests must therefore cite missing paths under `~/` or under the fixture config dir.
- Skip absolute tokens that have fewer than two components or whose first component is not an existing directory (slash commands such as `/login`, URL routes such as `/api/v1`).
- `~/` expands with `os.path.expanduser`.
- Missing means `os.stat` raises `FileNotFoundError` or `NotADirectoryError`. Any other `OSError` (permission denied, name too long) and `ValueError` are not contradictions.
- Skip a missing path when its parent holds an entry that starts with `<basename> ` (a path with spaces, cut at the space). If listing the parent raises `OSError` (missing or unreadable parent), there is no spaced sibling and the path is still reported.

Age finding (replaces the two `LOW` age findings):

- severity `INFO`
- titles unchanged: `f"{project}/{name}: project memory is {age}d old (>30d)"` and `f"{project}/{name}: user memory is {age}d old (>180d)"`, thresholds from `STALENESS_DAYS["memory_project"]` / `["memory_user"]`
- fix `""`
- emitted only when the project is active: `last = last_session_date(memory_dir.parent)`; `last is not None and (now - last).days <= STALENESS_DAYS["project_orphan"]`
- `feedback` and `reference` memories get no age finding (unchanged)

### `check_projects(config: Path, now: datetime) -> list[Finding]` (same signature)

Only the orphan finding's `fix` changes. Severity `LOW`, title, `file` and the trailing `  # reclaims {human_size(size)}` stay. Every path in the command goes through `shlex.quote`.

- `archive` is the first existing directory of `(config / "projects").resolve().parent / "projects-archive"` (the sibling of the real projects dir, which may be a symlink) and `config / "projects-archive"`. The PRD words both (Success Metrics: sibling; Feature Inputs: config dir); they are equal without a symlink. When `archive` exists: `f"mv {quote(str(project_dir))} {quote(str(archive) + '/')}  # reclaims ..."`
- otherwise (no archive), with `trash = config / "_checkup_trash" / now.astimezone(timezone.utc).date().isoformat() / "projects"`: `f"mkdir -p {quote(str(trash))} && mv {quote(str(project_dir))} {quote(str(trash) + '/')}  # reclaims ..."`

The script moves nothing and writes no journal.

### SKILL.md text

Orphan findings carry a move (archive or trash), never a delete; whoever runs it follows `reference/conventions.md`. The script covers index consistency, type, missing cited paths and informational age. The model-led step judges flagged paths and finds near-duplicates. The stale-plugin-cache `rm -rf` fixes are untouched. Also update SKILL.md lines 55-56 (a missing-path finding means verify, not remove) and the module docstrings of `checks_projects.py` and `checks_memory.py`. The `# reclaims` note stays per PRD: it is the size a later purge would free.

## Data flow

`audit_filesystem.run(config, now)` calls `check_projects` and `check_memory`; both call `last_session_date` on `config/projects/<dir>`. `check_memory` additionally reads each memory file (already read today) and stats the cited paths.

## Reuse inventory

- `claude_paths._index_entries`, `claude_paths._parse_iso` (`lib/claude_paths.py`): index stamps.
- `claude_paths.last_session_date`: the activity signal for the memory exemption; no second probe.
- `claude_paths.STALENESS_DAYS`: all windows.
- `findings.Finding` (`lib/findings.py`): has a `line` field for the citing line.
- `disk.dir_size`, `disk.human_size`: reclaim note.
- Path-token extraction and missing-path check: nothing found, greps tried: `rg "_checkup_trash|shlex|projects-archive|last_session_date|STALENESS_DAYS"`, plus a read of `checks_memory.py` and `claude_paths.py`.

## Alternatives considered

1. Smallest diff: replace the early return in `last_session_date` with one combined max, drop the age branches, swap the fix string. This is the chosen design for the probe and the fix text.
2. Delete the index reading and use transcript mtimes only. Rejected: the PRD pins the max of both, and a project whose transcripts were pruned still has index stamps.
3. Memory paths: a bare regex plus `os.path.exists`. Rejected: templates, slash commands, spaced paths and permission errors would all report as missing, which is the false-signal class this PRD removes. The extra filters are the size bought.

## Risks & edge cases

- PRD 00001 (prerequisite) is on hold. Its trash root is pinned in its text, and this PRD's fix text restates it; the journal line starts to apply when 00001 lands.
- A same-named non-empty directory already in the destination makes `mv SRC DEST/` fail ("Directory not empty"); the source stays in place.
- A memory that cites a path on another machine reports LOW; the quoted line and the `fix` text cover it.
- A missing path with a space where the truncated parent is also gone can still report.
- Likely next changes: PRD 00017 (apply layer) consumes `fix` strings; PRD 00019/00020 touch other audits. Shell-string fixes would have to be parsed by 00017; that is already true of every `fix` today.

## Test strategy outline

- `test_claude_paths.py`: stale index plus fresh transcript returns the transcript time (red on old code); newer index stamp wins; naive stamp; broken transcript symlink.
- `test_filesystem.py`: stale index plus fresh transcript gives no dormant finding (red); no-transcript fixture gives no dormant finding.
- Memory: missing `~/` and absolute path yield LOW quoting the line with its number; existing path, URL, slash command, template and spaced path yield nothing; 60d memory in a dormant project yields nothing; in an active project yields INFO only (red). Rewrite both `project memory is 60d old` assertions. `HOME` is monkeypatched.
- Fix text: archive dir present and absent; trash shape `_checkup_trash/<date>/projects/`; no orphan fix contains `rm -rf`; a config path with a space is quoted; title and severity unchanged; a symlinked `projects` dir with the archive beside its target yields that archive.
- Negative cases for escaped space, colon-joined list and temp path; a missing path whose parent is also missing still reports.

## Review log

dispatch 1 (claude): cardinal-sin 0, blocker 1, non-blocker 5, question 1
- fixed: blocker (symlinked projects dir archive lookup)
- non-blockers (folded into the text): no-transcript acceptance wording; escaped-space, colon-list and temp false positives; parent-listing and ValueError handling; mv collision statement; doc edit list
- question: whether a move should still say "reclaims" (kept, PRD requires it)
dispatch 2 (codex): cardinal-sin 1, blocker 2, non-blocker 5, question 0
- fixed: cardinal-sin (bounded titles and per-file finding count); blocker (config passed to `_missing_paths`)
- rejected: blocker "dormant memories still produce contradiction findings" (PRD Feature "Contradiction-based staleness verdicts" scopes the dormant exemption to age; its dormant scenario says "with no contradiction")
- non-blocker, fixed in passing: URL query values matched as paths
- non-blocker, open: filenames with `,()` or `;` are cut even inside backticks
- non-blocker, open: `_index_entries` crashes on a non-list `entries` or an undecodable index (PRD 00003 territory)
- non-blocker, open: a directory named `*.jsonl` counts as a transcript
- non-blocker, open: the spaced-sibling check lists the parent once per missing token
dispatch 3 (codex): cardinal-sin 1, blocker 1, non-blocker 4, question 0
- fixed after the last dispatch, not re-verified: cardinal-sin (token outside the title bound) and blocker (truncation and cap broke the PRD) - both closed by quoting each citing line once, with no truncation or cap
- non-blocker, fixed in passing: component-aware config containment
- non-blockers, open: as listed under dispatch 2
