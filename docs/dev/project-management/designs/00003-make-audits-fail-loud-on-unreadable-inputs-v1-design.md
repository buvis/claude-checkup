# Design: make audits fail loud on unreadable inputs

## Architecture fit

All changes are deterministic logic in the per-skill `scripts/` helpers, plus one rule in `reference/conventions.md` and small render notes in two SKILL.md files. No new module, no `lib/` change, no exit-code change.

One rule everywhere: missing is silent; exists but cannot be read or parsed is reported.

## Module placement

All edits to existing files:

- `reference/conventions.md`: new section `## Skipped-input contract` directly after `## Script-failure contract`.
- `skills/audit-config/scripts/audit_config.py`, `checks_hooks.py`, `checks_security.py`, `test_audit_config.py`, `test_checks.py`
- `skills/audit-sessions/scripts/analyze.py`, `test_analyze.py`; `skills/audit-sessions/SKILL.md`
- `skills/audit-context/scripts/audit_context.py`, `test_audit_context.py`; `skills/audit-context/SKILL.md`
- `skills/audit-claude-config/SKILL.md` (Step 5 wording)
- `CHANGELOG.md`: `[Unreleased]` / `Fixed` entry with each `fix` commit.

`parser.py` is not changed.

## Interfaces & contracts

### Report compatibility

Every report change is additive: `scanned.skipped`, `scanned.sessions_unparseable`, top-level `skipped`, and one new finding category. No field is renamed, removed or retyped, so no migration runs and no version bump of the report is needed. The reports are one-shot stdout JSON; no script reads an earlier report back. The only consumers are the SKILL.md render steps, which ship in the same plugin release and treat an absent field as empty.

### conventions.md

> ## Skipped-input contract
>
> An input that exists but cannot be read or parsed is reported, never silently dropped: as a Finding where the script emits findings, and as a `skipped` entry (or count) in the report. Missing files are not findings.

### audit_config.py

`_load(path: Path) -> tuple[dict, str, str | None]` returns `(data, raw, error)`:

| case | result |
|---|---|
| `FileNotFoundError`, `NotADirectoryError` | `({}, "", None)` |
| other `OSError`, `UnicodeDecodeError` | `({}, "", f"unreadable: {exc}")` |
| `ValueError` (includes `json.JSONDecodeError` and oversized integers), `RecursionError` from `json.loads` | `({}, "", f"invalid JSON: {exc}")` |
| valid JSON, not a dict | `({}, "", "not a JSON object")` |
| dict | `(data, raw, None)` |

The read and the parse are two separate `try` blocks, so `UnicodeDecodeError` (also a `ValueError`) is reported as `unreadable`. `UnicodeDecodeError` is not an `OSError`; today it crashes the script, so it must be caught explicitly.

For each broken settings file `run()` appends `Finding("HIGH", "audit input unparseable; results incomplete", "Repair the file, then re-run the audit", str(path), audit="config")` and `{"file": str(path), "reason": error}` to `skipped`.

The report gains `scanned.skipped: list[{"file": str, "reason": str}]`, always present (empty when nothing was skipped). It covers settings files, hook scripts and CLAUDE.md files. A file is listed once (a hook script referenced by several hooks gets one entry).

### checks_hooks.py

- `check_hooks(settings: dict, source: str, config: Path, skipped: list[dict] | None = None) -> list[Finding]`
- `_scan_script(script: Path, event: str, skipped: list[dict] | None = None) -> list[Finding]`: on `(OSError, UnicodeDecodeError)` returns `[Finding("HIGH", "hook script exists but could not be read; not scanned - the hook likely fails at runtime too", "Fix the file's permissions or encoding, then re-run", str(script), audit="config")]` and records `{"file": str(script), "reason": f"unreadable: {exc}"}`.
- `FileNotFoundError` and `NotADirectoryError` in `_scan_script` (script vanished after the existence check) return `[]`, handled before the general `OSError` branch.
- The missing-script branch (`CRITICAL hook script not found`) is unchanged. It is an existing configuration check, not part of the skip rule.

### checks_security.py

`check_secrets(config: Path, skipped: list[dict] | None = None) -> list[Finding]`:

- `FileNotFoundError`, `NotADirectoryError`: `continue` (silent; the global CLAUDE.md is often absent).
- other `OSError`, `UnicodeDecodeError`: append `Finding("INFO", "could not scan for secrets; scan incomplete", "", str(md), audit="config")`, record the skipped entry, `continue`.

### analyze.py

`discover_sessions(projects_dir, days, min_messages=10) -> tuple[list[SessionData], int, int, list[Path]]`: third element is the exact count of unparseable files; fourth is a sample of at most `UNPARSEABLE_SAMPLE = 10` of their paths (the first in sorted order), so the report size is bounded. When `parse_session` returns `None`, one probe `with jsonl.open("rb") as fh: has_content = bool(fh.read(1))` decides: `FileNotFoundError` or `NotADirectoryError` (dangling symlink) stays silent; any other `OSError` counts the file, whatever its size; a successful read of nothing (readable empty file) stays silent; otherwise the file is counted. No `is_file()` or `stat()` call. The lookback window does not apply (an unparsed file has no timestamp). The existing 2-tuple unpack in `test_analyze.py` is updated.

`analyze()`:

- `scanned.sessions_unparseable: int` beside `sessions_skipped_short`, always present.
- when > 0, appends exactly one finding, after `_annotate_projects`:

```python
{
    "category": "unparseable_session",
    "classification": "scan_gap",
    "severity": "INFO",
    "title": f"{n} session file(s) could not be parsed; not analyzed",
    "frequency": n,
    "sessions": [p.stem for p in sample],
    "projects": sorted({p.parent.name for p in sample}),
    "evidence": [{"session": p.stem, "line": 0, "snippet": str(p), "project": p.parent.name} for p in sample],
    "details": {"count": n},
}
```

`skills/audit-sessions/SKILL.md`: add `unparseable_session` to the category list; Step 4 header gets `Unparseable sessions (not analyzed): {scanned.sessions_unparseable}` when > 0, followed by each `evidence[].snippet` path of the `unparseable_session` finding and, when the count exceeds the sample, `... and {count - len(sample)} more`; `scan_gap` findings are not ranked by impact and offer no remediation.

### audit_context.py

- `_counts(path: Path) -> tuple[int, int] | None`: `None` on `OSError`; `FileNotFoundError` and `NotADirectoryError` (dangling symlink) return `(0, 0)` as today, so missing stays silent.
- `_split_frontmatter(path: Path) -> tuple[int, int] | None`: same rule.
- `_prose`, `_authored`, `_agent` take a `skipped: list[str]` argument; on `None` they append `str(path)` and contribute no `Component` (`_prose` returns `list[Component]`, so callers use `+=`).
- `_scan_plugins(config: Path, skipped: list[str])`.
- Report gains top-level `skipped: list[str]`, always present.
- `errors="replace"` stays: bad bytes still give a usable estimate, so only `OSError` skips.

`skills/audit-context/SKILL.md`: output shape gains `skipped`; Step 3 prints each path under "INFO: could not read (not counted)" and says totals are incomplete. Every context `skipped` entry is INFO severity.

### audit-claude-config/SKILL.md

Step 5 must not print "Setup is clean" when any audit has a HIGH finding, a non-empty config `scanned.skipped`, `scanned.sessions_unparseable > 0`, or a non-empty context `skipped`; it names the unread inputs (sessions: the sampled paths plus the count of the rest) instead.

The standalone `skills/audit-config/SKILL.md` render step prints each `scanned.skipped` entry as `{file}: {reason}`; add that file to the edits.

## Data flow

`run()` / `analyze()` owns the skip list, passes it down to the readers, and puts it in the report. The SKILL.md render step shows it.

## Reuse inventory

- `lib/findings.py` `Finding`, `sort_findings`, `to_dict`: config findings, unchanged (INFO already supported).
- `analyze.py` `skipped_short` counter in `discover_sessions`: pattern to mirror.
- `lib/claude_paths.iter_jsonl`: skips unreadable files silently by design for per-line streams; not usable here.
- A shared "read or report why" helper: nothing found, greps tried: `skipped|unreadable|read_text|UnicodeDecodeError` over `skills` and `lib`. Not added: the four readers return different shapes and need different severities.

## Alternatives considered

1. **Chosen: smallest edit at each of the five sites**, with an optional `skipped` list parameter in the config checks.
2. Derive `scanned.skipped` from finding titles in `run()`: smaller signature change, but couples the report to title text. Rejected.
3. Shared `read_or_reason()` helper in `lib/`: one place for the missing/broken split, but each caller still maps severity and shape itself. Not worth a new abstraction.

## Risks & edge cases

- `parse_session` returns `None` for a non-empty file made only of blank lines; it is counted. Acceptable, rare.
- A JSONL line that is valid JSON but not an object crashes `_SessionBuilder.consume`. That is loud, not silent, and pre-existing; out of scope.
- Other silent readers (`lib/plugins.py` manifest, `lib/claude_paths.py` sessions index) are outside the PRD's five sites.
- Likely next changes: PRD 00006 moves `audit-sessions` onto `lib/` and must keep the unreadable/empty distinction; PRD 00017 (apply findings) must not act on INFO scan gaps.
- Tests must not rely on `chmod` alone (root ignores it): use invalid UTF-8 bytes or a directory in place of the file.

## Test strategy outline

Each case is seen failing on the old code first.

- `_load`/`run()`: `{oops`, `[1,2]`, invalid UTF-8: one HIGH finding and one skipped entry each; missing file: neither.
- hooks: invalid-UTF-8 `.py` hook script: one HIGH finding and one skipped entry; same script in two hooks: one skipped entry.
- secrets: invalid-UTF-8 CLAUDE.md: INFO plus skipped entry; a secret in another CLAUDE.md is still found; no CLAUDE.md: nothing.
- sessions: one binary `.jsonl` among valid ones: count 1 plus finding; a readable empty file: count 0; an unreadable empty file (`PermissionError` injected on open, size 0): count 1; 12 binary files: count 12, 10 sample entries.
- `_load`: deeply nested JSON (`RecursionError`) is one HIGH finding, and another valid settings file is still audited.
- context, `_split_frontmatter` path: a directory named `skills/x/SKILL.md`: path in `skipped`, no component for it, totals unaffected.
- context, plugin path: a directory named `agents/a.md` in a plugin cache fixture: path in `skipped` (covers `_agent` and `_scan_plugins`).
- context, `_counts` path: a directory named `projects/p/memory/m.md`: path in `skipped`, no component for it, totals unaffected.

## Review log

- non-blocker: `audit-claude-config/SKILL.md` can show PASS for a context audit with a non-empty `skipped`; `scan_gap` findings have no `fix`/`file` for its render step.
- non-blocker: a broken `installed_plugins.json` (`lib/plugins.py`) and unreadable skills in `load_skill_inventory` are still silent.
- non-blocker (fixed in the contract: contradicts "missing is silent"): dangling symlinks in context audit.
- non-blocker: `is_file()` guards (context CLAUDE.md, hook script, `*.jsonl`) treat a directory or unsearchable path as missing.
- non-blocker: `Path.glob` yields nothing for an unlistable directory; accepted limit.
- non-blocker: running from `$HOME` reads the same settings file twice, giving two findings and two entries.
- non-blocker: the lookback exemption reports an old corrupt session on every run.
- question: a broken hook script referenced twice gives one `skipped` entry; is one finding per reference intended?
- question: `test_analyze.py` has two 2-tuple unpacks (lines 704, 713); both need updating.
- dispatch 1 (claude): cardinal-sin 0, blocker 0, non-blocker 7, question 2
- non-blocker: `is_file()` then `stat()` can race with a deleted or inaccessible session file.
- non-blocker: tests use decode errors only; `PermissionError` paths and `_counts` are not explicitly covered.
- question: the missing-hook CRITICAL is an existing configuration check, not part of the skip rule; is that clear enough?
- dispatch 2 (codex): cardinal-sin 1, blocker 1, non-blocker 2, question 1
- non-blocker (fixed): a hook script that vanishes before the read would be reported as unreadable.
- non-blocker: an unreadable zero-byte session file is treated as empty.
- question (answered in the contract): context skips are INFO.
- dispatch 3 (codex): cardinal-sin 1, blocker 1, non-blocker 2, question 1
- run 1 result: failed (dispatch 3 findings open); doc amended for both, loop-mode re-invocation follows.
- non-blocker (fixed): the orchestrator could print "Setup is clean" over unread input.
- non-blocker (fixed): unparseable-session sample paths were never rendered.
- non-blocker (fixed): no test for the plugin skip path.
- dispatch 1 (claude): cardinal-sin 0, blocker 0, non-blocker 3, question 0
- non-blocker (fixed): renderers could not name sessions beyond the sample.
- non-blocker (fixed): the orchestrator verdict depended on finding wording.
- question (answered in the contract): the standalone config render shows skip reasons.
- dispatch 2 (codex): cardinal-sin 0, blocker 1, non-blocker 2, question 1
- non-blocker: the probe is a second read, so a transient failure on the first open of an empty file is lost.
- non-blocker: the hook finding title (PRD wording) predicts a runtime failure that a non-UTF-8 script may not have.
- question (answered): the new Step 5 conditions add to the existing CRITICAL rule and do not replace it.
- dispatch 3 (codex): cardinal-sin 0, blocker 0, non-blocker 2, question 1
