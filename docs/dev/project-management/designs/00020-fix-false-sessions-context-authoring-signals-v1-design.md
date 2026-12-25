# Design: Fix False Sessions, Context And Authoring Audit Signals (PRD 00020)

## Architecture fit

Deterministic work stays in each skill's `scripts/`; `SKILL.md` only renders. Shared helpers come from `lib/` (`tokens.prose_tokens`, `frontmatter.typed_fields`). No new module in `lib/`.

This design was drafted while PRD 00003 (skipped-list contract) was held, so it adds the shape that PRD specifies for the context report (top-level `skipped`: list of paths, always present), only for the inputs this PRD starts reading. Since 2026-12-25 the PRD's `eligibility:` gate makes this PRD wait for PRD 00003 and PRD 00026. When `run` already builds that `skipped` list, append to it and keep its shape; never add a second list. PRD 00008's deliverables that this PRD uses (`typed_fields`, `test_validate_skill.py`) are on master; PRD 00026 changes what `typed_fields` returns for an unreadable value, not its signature.

## Module placement

Edits:
- `skills/audit-sessions/scripts/analyze.py` (two titles), `skills/audit-sessions/scripts/test_analyze.py` (the assertion on "Grep tool" near line 770, plus new test)
- `skills/audit-context/scripts/audit_context.py`, `skills/audit-context/scripts/test_audit_context.py`, `skills/audit-context/SKILL.md`
- `skills/audit-authoring/scripts/validate_skill.py`, `skills/audit-authoring/scripts/test_validate_skill.py`
- `CHANGELOG.md` (user-visible fixes)

New: `skills/audit-authoring/scripts/test_trigger_split.py`.

## Interfaces & contracts

### analyze.py
In `detect_rule_violations`, only the two labels change:
- `("bash_grep", "Use rg instead of Bash(grep/ag)", _check_grep)`
- `("bash_find", "Use rg --files instead of Bash(find)", _check_find)`

### audit_context.py
- `def _context_window(config: Path, skipped: list[str]) -> int`: reads `config / "settings.json"`; returns `1_000_000` when the top-level `model` is a string containing `[1m]`, else `200_000`. Missing file: `200_000`, silent. Unreadable, invalid UTF-8, invalid JSON or non-object top level: `200_000` and `str(path)` appended to `skipped`.
- `def run(config: Path, mcp_tools: int, window: int | None = None) -> dict`: `window=None` means `_context_window(...)`. Report gains key `"skipped": list[str]` (always present, `[]` when empty). `note` gains: "settings.json is read only for the model's window".
- `--context-window`: `type=int, default=None`, help "override; default follows the model in settings.json (1000000 for [1m], else 200000)".
- `MAX_INPUT_BYTES = 5_000_000` and `MAX_TRANSCRIPT_BYTES = 200_000_000`, `MAX_DIR_ENTRIES = 10_000`, `MAX_TOTAL_INPUT_BYTES = 20_000_000` (module constants). The last one is a cumulative budget over every `_read_bounded` call in one `run`: a file that would pass it is recorded as skipped and not counted.
- All new filesystem access goes through four helpers; the new code calls no `Path.glob`, `read_text`, `is_file` or `exists`. Each catches `(OSError, RuntimeError, ValueError)`. `FileNotFoundError` and `NotADirectoryError` mean missing and stay silent; every other failure is recorded.
  - `def _record_skip(path: Path | str, skipped: list[str]) -> None`: appends `str(path)` once.
  - `def _resolve(raw: str | Path, base: Path, skipped: list[str]) -> Path | None`: `expanduser`, join to `base` when relative, then `os.stat` on that joined, unresolved path, then `resolve(strict=True)`, all inside one `try`. The `os.stat` is the access check: the kernel walks the path as written, so a directory without search permission fails there even when a later `..` cancels it (`resolve` drops `locked/..` from the text and never asks for that permission). The resolved path serves deduplication only. Failures are recorded against the joined, unresolved path. Used for imports, rules files and the `seen` seeds.
  - `def _list_dir(directory: Path, skipped: list[str]) -> list[Path]`: takes at most `MAX_DIR_ENTRIES + 1` entries from `os.scandir` (`itertools.islice`, before sorting); over the limit records the directory as skipped and keeps the first `MAX_DIR_ENTRIES`; returns them sorted, so an unreadable directory is recorded instead of silently yielding nothing.
  - `def _open_regular(path: Path, limit: int, skipped: list[str]) -> BinaryIO | None`: `os.open(path, os.O_RDONLY | os.O_NONBLOCK)`, then `os.fstat` on that descriptor; not a regular file or `st_size > limit` records a skip and closes. Checking the opened descriptor leaves no stat-then-open window, and `O_NONBLOCK` keeps a FIFO from blocking the open.
- `def _read_bounded(path: Path, skipped: list[str]) -> str | None`: `_open_regular`, then `read(MAX_INPUT_BYTES + 1)`; more than the limit (growth, a lying `st_size`) records a skip; decodes strict UTF-8. The one reader for settings.json, CLAUDE.md (for imports), rules and imports. `_context_window` also records a skip for `ValueError`/`RecursionError` from `json.loads`.
- `def _memory_extras(config: Path, claude_md_text: str | None, skipped: list[str]) -> list[Component]`:
  - `seen`: resolved paths of `config/CLAUDE.md` and of the `projects/*/CLAUDE.md` and `projects/*/memory/*.md` files found with `_list_dir`. A rules file or import is read first (so an unreadable one is recorded even if already listed) and then counted only if its resolved path is not in `seen`; a counted one is added. So none is counted twice (imported MEMORY.md, two rules symlinked to one file, repeated lines).
  - `run` reads `config/CLAUDE.md` once through `_read_bounded`, builds its existing component from that text (no component when the read fails) and passes the text to `_memory_extras` for import parsing. `_prose` is no longer used for it, so it has no unbounded or lossy read. The other existing readers (project CLAUDE.md, memory, skills) are unchanged and belong to PRD 00003.
  - rules: the `*.md` entries of `_list_dir(config / "rules")`; label `rules/<name>`, kind `"rule"`, `ALWAYS`.
  - imports: each line of `claude_md_text`, outside fenced code blocks, whose stripped form fully matches `^@(\S+)$`; label `import:<m>`, kind `"memory"`, `ALWAYS`. Missing targets are silent; a target that does not resolve is recorded as the raw text. Not recursive; inline imports are out of scope.
- `def _session_start_output(config: Path, skipped: list[str]) -> list[Component]`:
  - candidates: `*.jsonl` entries of `_list_dir(d)` for each directory `d` in `_list_dir(config / "projects")` (one level, so subagent transcripts are out). Newest by `stat().st_mtime`; a vanished candidate is ignored, another stat failure is recorded.
  - open the newest with `_open_regular(path, MAX_TRANSCRIPT_BYTES)`. Read with `readline(MAX_TRANSCRIPT_BYTES + 1)`, summing bytes; a total above the limit records a skip and yields no component. A line that is not a JSON object (`ValueError`, `RecursionError`, non-dict) is passed over, as `iter_jsonl` does. This replaces `iter_jsonl_numbered`, which takes a path and reads unbounded lines.
  - take an object only if `att = obj.get("attachment")` is a dict and `att.get("hookEvent") == "SessionStart"`. `content`: a `str` counts its `split()` words; a `list` counts the words of its `str` items; anything else counts 0. Only `content`, never `stdout` or `command`.
  - one component `Component("SessionStart hook output (newest session)", "hook-output", ALWAYS, prose_tokens(words))` when words > 0; otherwise none. A read or decode failure records a skip and yields none.
- `projects/*/memory/MEMORY.md` is already covered by the existing `projects/*/memory/*.md` glob and stays `ALWAYS`; pinned by test, no code change.

### audit-context/SKILL.md
Step 2: the window follows `settings.json`; `--context-window` is an override only. Output shape gains `skipped`. Step 3: when `skipped` is non-empty, list the paths and say they were not counted; a skipped `settings.json` instead means the window is an assumed 200000 and the percentage is unreliable. State that `skipped` covers only settings, rules, imports and the transcript, not skills or memory files (PRD 00003).

### validate_skill.py
- `def _strip_code(text: str) -> str`: the four `re.sub` calls now in `_check_references`, moved unchanged; `_check_references` calls it.
- `_check_body`: the TODO branch becomes `elif "TODO" in _strip_code(body):`. The empty-body branch still tests the raw `body`.

### test_trigger_split.py
- `def _violations(orchestrator_md: Path, config_md: Path) -> list[str]`: parse each with `typed_fields`, strip the description; report: orchestrator does not start with `"Use when running EVERY audit at once"`; orchestrator does not contain `"audit-config"`; either description longer than 250; either description missing or not a string.
- Real files give `[]`. Copies in `tmp_path` that drop "EVERY audit", drop `audit-config`, or pad past 250 give a non-empty list. No description edit.

## Data flow

Context: `run` builds `skipped`, resolves the window, appends existing components, then `_memory_extras` and `_session_start_output`, then totals and `pct_of_window` as today. Sessions and authoring flows are unchanged.

## Reuse inventory

- `lib/claude_paths.iter_jsonl` / `iter_jsonl_numbered`: not reused, they open by path and read unbounded lines; only their line-skipping rule is mirrored.
- `lib/tokens.prose_tokens`: word to token estimate.
- `audit_context._prose` / `Component`: component construction. `_prose` reads through `_counts`, which hides read errors, so the new readers read text themselves.
- `lib/frontmatter.typed_fields`: handles block scalar descriptions for the trigger test.
- `validate_skill._check_references` stripping: extracted as `_strip_code`.
- `@import` resolver or transcript "newest" helper: nothing found, greps tried: `rg -n "def " lib/claude_paths.py lib/plugins.py`, `rg -n "import|newest|mtime" lib skills`.

## Alternatives considered

1. Smallest diff: add globs for rules and `AGENTS.md` by name, leave the window flag to the model. Rejected: hardcodes one import and keeps the wrong window.
2. Chosen: parse whole-line `@` imports, derive the window from settings, count SessionStart `content`. About 60 more lines; matches any user's config.
3. Full Claude Code resolution (recursive imports, project and local settings precedence, `--model`/env overrides). Rejected: beyond the PRD, and the flag already overrides.

## Risks & edge cases

- The configured model can differ from the live session's model (`/model`, env, project settings). `--context-window` overrides.
- A resumed or compacted transcript can hold several SessionStart attachments; all are counted, as the PRD states, so the figure can be high for such a session.
- The newest transcript may be a headless run with different hooks. It is a sample, and the label says so.
- Transcript format is Claude Code's; drift loses one component.
- Likely next changes: 00003 (skips for skill/memory reads: append to the same `skipped`), recursive imports (loop inside `_memory_extras`), project rules. None is boxed in.
- Imported files are only word-counted; no content reaches the report, so an import pointing at a sensitive file leaks nothing.

## Test strategy outline

Each fix test is run red against the old code first.
- analyze: fixture with `grep` and `find` calls yields both counts, no "Grep tool"/"Glob tool" in any finding.
- window: `[1m]` gives 1000000; without gives 200000; explicit 500000 wins; broken settings gives 200000 and a `skipped` entry.
- components: the PRD fixture (rules file, `@AGENTS.md`, `MEMORY.md`, transcript with one SessionStart attachment); list-form content; no transcript adds none; duplicate, fenced and missing imports; an imported MEMORY.md counted once; non-UTF-8, directory/FIFO and oversized inputs land in `skipped`; a transcript that vanishes before stat is ignored; a directory over the entry limit and a set of files over the total budget (both patched small) land in `skipped`; a FIFO `CLAUDE.md` through `run` neither hangs nor is counted; an unreadable imported memory file is recorded; an import through an inaccessible directory followed by `..` is recorded; an unreadable rules or project directory (chmod 0) lands in `skipped` while siblings are still counted; an import with an embedded NUL does not crash; a file that exceeds the limit while `fstat` reports less (patched) is skipped. The transcript fixture uses the two real shapes (`hook_success` with string `content`, `hook_additional_context` with a list), with a `stdout` that must not be counted.
- TODO: backticked and fenced TODO give no WARN; bare `TODO:` does.
- trigger split: as in the contract.

## Review log

- non-blocker: path-scoped rules (`paths:` frontmatter) are counted `ALWAYS` although Claude Code loads them on demand.
- non-blocker: unreadable `CLAUDE.md` handling contradicts the existing `_prose` component (read once, strictly, and use it for both).
- non-blocker: SKILL.md "totals exclude them" is wrong for a skipped `settings.json`; it means the window is assumed 200000.
- non-blocker: report does not say the window comes from settings.json or the flag.
- non-blocker: deep-nesting/huge-int JSON, `~nosuchuser` expanduser and a transcript vanishing before stat can still crash; use `(OSError, ValueError, RecursionError)`.
- non-blocker: memory topic files stay `ALWAYS` (pre-existing); pin test should assert the `MEMORY.md` index only.
- non-blocker: resumed/compacted sessions sum every SessionStart attachment; say so in `note`.
- question: `_strip_code` leaves a TODO inside a four-backtick fence that wraps a three-backtick block.
- question: inline (mid-prose) `@path` imports are out of scope.
- dispatch 1 (claude): cardinal-sin 0, blocker 0, non-blocker 7, question 2
- non-blocker (dispatch 2): fenced `@path` examples in CLAUDE.md (now excluded in the contract).
- non-blocker (dispatch 2): skipped settings.json message was misleading (now stated in SKILL.md contract).
- non-blocker: TODO tests should cover tilde fences and a bare TODO after a code example.
- non-blocker: trigger tests should mutate one constraint at a time and assert the specific violation.
- question: skipped-list coverage of existing readers is left to PRD 00003.
- question: SessionStart shape confirmed on real transcripts; the test fixture pins it.
- dispatch 2 (codex): cardinal-sin 1, blocker 2, non-blocker 4, question 2
- dispatch 3 (codex): cardinal-sin 1, blocker 2, non-blocker 0, question 0
- run 1 failed on those three; run 2 redrafted the input contract (bounded descriptor reads, `os.scandir` listing, one resolve helper).
- run 2 non-blocker: decode each transcript line with utf-8 outside the JSON try; a decode failure records a skip (add a test).
- run 2 non-blocker: `_read_bounded` must record a skip on read OSError/UnicodeDecodeError and close the descriptor on every path.
- run 2 non-blocker: SKILL.md wording: a skipped CLAUDE.md means its imports were not counted; a skipped directory means nothing under it was counted.
- run 2 question: a newest transcript vanishing between stat and open is accepted silently.
- dispatch 1 (claude): cardinal-sin 0, blocker 0, non-blocker 3, question 1
- dispatch 2 (codex): cardinal-sin 1, blocker 2, non-blocker 0, question 0
- dispatch 3 (codex): cardinal-sin 0, blocker 1, non-blocker 3, question 0
- run 2 failed with one blocker open: `resolve(strict=True)` can collapse `..` after a mode-000 directory without a search-permission check. Proposed fix: `os.stat` the joined, unresolved path before resolving it for deduplication.
- attended repair, 2026-12-25: that blocker closed by hand with the proposed fix (`_resolve` text; the test "an import through an inaccessible directory followed by `..` is recorded" already covers it). The opening note on PRD 00003 follows the new eligibility gate. No review dispatch ran on this repair. The implementation review of the PRD is the next check. The non-blockers below stay open for the implementer.
- open non-blocker: share one directory-entry budget across scans.
- open non-blocker: do not re-read already counted imports (they consume the byte budget).
- open non-blocker: SKILL.md: a skipped directory is "possibly incomplete"; name the global CLAUDE.md in the covered inputs.
- result of the two autonomous runs: failed twice; stalled. The findings are all on the hardening of the new readers; the PRD fixes themselves drew no blocker.
