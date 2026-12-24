# Design: Route audit-sessions Through The Shared lib

## Architecture fit
`lib/` owns path, format and enumeration logic (imported as top-level names). `skills/audit-sessions/scripts/` keeps transcript parsing and heuristics. Only the entry script (`analyze.py`) and `conftest.py` touch `sys.path`; `parser.py` stays bootstrap-free.

## Module placement
- Edit `lib/claude_paths.py`: `parse_iso`, `iter_jsonl_numbered`.
- New `lib/frontmatter.py`, new `lib/tests/test_frontmatter.py`; extend `lib/tests/test_claude_paths.py`.
- Edit `skills/audit-sessions/scripts/analyze.py`: lib bootstrap, `--claude-dir` default.
- Edit `skills/audit-sessions/scripts/parser.py`: inventory, delete `_parse_ts`, `_FRONTMATTER_RE`, `_yaml_field`, inline JSONL loop.
- Edit `skills/audit-sessions/scripts/conftest.py`, `test_analyze.py`.
- Edit `CHANGELOG.md`.

## Interfaces & contracts
`lib/claude_paths.py`:
```python
def parse_iso(value: str | None) -> datetime | None:  # existing _parse_iso body, renamed
_parse_iso = parse_iso  # alias for existing callers

def iter_jsonl_numbered(path: Path) -> Iterator[tuple[int, dict]]:
```
- `iter_jsonl_numbered`: opens with `encoding="utf-8"`; `line_no` is the 1-based physical line (blank and malformed lines count); skips blank lines, `json.JSONDecodeError` lines and non-dict JSON values; does NOT catch `OSError` or `UnicodeDecodeError`.
- `iter_jsonl(path)` becomes a wrapper over it that keeps today's behavior: `except OSError: return`; `UnicodeDecodeError` still propagates.
- `parse_iso(None)`, `parse_iso("")` and garbage return `None` (the existing `except (ValueError, AttributeError)` covers them).

`lib/frontmatter.py` (stdlib only, must run on Python 3.9, `from __future__ import annotations`):
```python
def fields(text: str) -> dict[str, str]:
```
- Fence regex `^---\n(.*?)\n---` with `re.DOTALL`, applied with `.match`; no match (no frontmatter, unclosed fence) returns `{}`.
- A key line is a line that does not start with a space or tab and contains `:`; key = text before the first `:`. First occurrence wins.
- Value rules are exactly today's `_yaml_field`: rest stripped; if rest in `(">-", ">", "|", "|-")`, join with `" "` the stripped contiguous following lines, stopping at the first line that does not start with two spaces or a tab; else strip one pair of matching surrounding `"` or `'`.

`parser.py`:
```python
def load_skill_inventory(claude_dir: Path) -> dict[str, SkillMeta]:  # signature unchanged
```
- Personal skills: `claude_dir.glob("skills/*/SKILL.md")`, key = frontmatter `name` (unchanged).
- Plugin skills: `enumerate_plugins(claude_dir / "plugins" / "cache", read_installed_plugins(claude_dir))`; skip `not info.active_version`; glob `info.cache_dir / info.active_version` with `skills/*/SKILL.md`; key and `SkillMeta.name` = `f"{info.name}:{skill_md.parent.name}"` (directory name, as `audit_context._scan_plugins`). This is the id the `Skill` tool records in transcripts (e.g. `autopilot:work`). A plugin skill with no frontmatter or no `name` is still inventoried (empty description when no `description`). Checked 2026-12-24: every cached SKILL.md `name` equals its directory name.
- Unreadable file (`OSError`, `UnicodeDecodeError`): skip. Personal skill with no frontmatter or empty `name`: skip, as today. `triggers` extraction via `_QUOTED_RE` unchanged.
- `parse_session`: `for line_no, entry in iter_jsonl_numbered(path): builder.consume(line_no, entry)` inside `try/except (OSError, UnicodeDecodeError): return None`. `consume` uses `parse_iso(entry.get("timestamp"))`.

`analyze.py`:
- Before `from parser import ...`, add the bootstrap of `skills/audit-context/scripts/audit_context.py:21-25` (`_LIB = Path(__file__).resolve().parents[3] / "lib"`, `sys.exit(f"claude-checkup: shared lib not found at {_LIB}")` when missing, `sys.path.insert(0, ...)`).
- `arg_parser.add_argument("--claude-dir", type=Path, default=config_dir())` with `from claude_paths import config_dir`; an explicit flag still wins.

`conftest.py` (scripts dir): also insert `parents[3] / "lib"` on `sys.path`.

`CHANGELOG.md` `[Unreleased]` / `### Fixed`: one `**audit-sessions**:` line saying plugin skills are now inventoried from the plugin cache (so `never_invoked` grows sharply, which is not a regression) and `CLAUDE_CONFIG_DIR` is honored.

## Data flow
`config_dir()` -> `--claude-dir` -> `load_skill_inventory` (personal glob + manifest-selected cache versions) -> `detect_unused_skills` compares inventory keys with `skill_invocations` -> `skill_usage`. Sessions: `.jsonl` -> `iter_jsonl_numbered` -> `_SessionBuilder.consume` -> `parse_iso`.

## Reuse inventory
- `lib/claude_paths.py:29` `config_dir()`: CLI default.
- `lib/claude_paths.py:63` `_parse_iso`: promote; `:70` `iter_jsonl`: share the loop with the numbered variant.
- `lib/plugins.py:35,62` `read_installed_plugins`, `enumerate_plugins`: inventory.
- `skills/audit-context/scripts/audit_context.py:92-107` `_scan_plugins`: pattern to mirror, including the `plugin:skill` label.
- Frontmatter: nothing in `lib/`, greps tried: `frontmatter|_FRONTMATTER|_yaml_field` over `lib`, `skills`. `validate_skill.py` uses third-party PyYAML (not usable here); `audit_context._split_frontmatter` counts words only.

## Alternatives considered
1. Smallest diff: change only the glob to `plugins/cache/*/*/*/skills/*/SKILL.md`. Counts every stale version and keys by bare name; fails the PRD.
2. Chosen: PRD scope (manifest-selected active version, shared helpers, `plugin:skill` keys). The extra size buys correct verdicts and one implementation per helper.
3. Move the whole inventory loader into `lib/`: no second consumer, rejected.

## Risks & edge cases
- `never_invoked` grows sharply; flagged in CHANGELOG.
- A plugin skill invoked by bare name (without `plugin:`) still shows as never invoked. Matching bare names is a heuristic change, out of scope.
- User-typed slash commands are not `Skill` tool calls, so they do not count (unchanged).
- `read_installed_plugins` takes the first install record; a differing project-scope version is ignored (same as the other audits).
- Missing or non-JSON manifest: no plugin skills, silently (lib contract). Other malformed shapes (non-UTF-8, `plugins` not a dict, non-string version) raise, as they already do in `audit_context`; accepted here, hardening belongs to PRD 00003.
- A disabled plugin still counts as active (the manifest defines active).
- A JSON line that is not an object used to crash `consume`; it is now skipped.
- Likely next changes: PRD 00008 adds `typed_fields` to `lib.frontmatter` and leaves `fields` unchanged; PRD 00003 counts unreadable files (`parse_session` still returns `None`).

## Test strategy outline
- `test_claude_paths.py`: `parse_iso` with `Z`, offset, garbage, `""`, `None`; `_parse_iso is parse_iso`; numbering across blank/malformed/non-dict lines; `OSError` and `UnicodeDecodeError` raised; `iter_jsonl` behavior unchanged.
- `test_frontmatter.py`: table: none, unclosed fence, quoted, block scalar, first-key-wins.
- `test_analyze.py`: cache-layout fixture with `installed_plugins.json` -> `p:x` present, stale-version-only skill absent, uninstalled plugin absent (red on the old glob); invoked `p:x` not in `never_invoked`; `main()` with `CLAUDE_CONFIG_DIR` monkeypatched targets that dir.
- Run `dev/bin/release-checks`; run `/usr/bin/python3 skills/audit-sessions/scripts/analyze.py --help` from another cwd.

## Review log
- non-blocker: plugin `skill_unused` findings lead SKILL.md to propose editing a cache copy; SKILL.md should say to change the plugin source. CHANGELOG line should mention `skill_unused` too.
- non-blocker: disabled plugins count as active (added to Risks).
- non-blocker: malformed manifest shapes crash (Risks text corrected).
- non-blocker: PRD 00008 follow-up text was wrong (corrected).
- non-blocker: tests should pin `fields` against the repo's own SKILL.md files; only the presence assertion is red on the old glob; a `main()` test must patch `sys.argv` and create `<config>/projects`.
- question: block-scalar stop rule (clarified).
dispatch 1 (claude): cardinal-sin 0, blocker 1, non-blocker 5, question 1
- non-blocker: an unreadable plugin cache directory raises out of `enumerate_plugins` and aborts the audit.
- non-blocker: `default=config_dir()` can raise `RuntimeError` on an unresolvable `~user` override even when `--claude-dir` is given.
- non-blocker: tests should cover plugin skill without frontmatter / without name, name != directory, and nameless personal skill.
- question: the same plugin name in two marketplaces yields one `plugin:skill` key; intended, since transcripts cannot tell them apart.
dispatch 2 (codex): cardinal-sin 0, blocker 0, non-blocker 3, question 1
