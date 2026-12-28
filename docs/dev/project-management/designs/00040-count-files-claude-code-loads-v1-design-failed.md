# Design: count the files that Claude Code loads (PRD 00040)

## Architecture fit

Deterministic work stays in scripts (capsule invariant). The loader model is a new script module beside `audit_context.py`; it has no limits of its own and reads through callables that the audit gives it. `lib/` owns the two shared rules: the plugin switch (`lib/plugins.py`) and the text estimate (`lib/tokens.py`). No new layer, no dependency.

## Module placement

New:
- `skills/audit-context/scripts/loaded_files.py`
- `skills/audit-context/scripts/test_loaded_files.py`

Edit:
- `skills/audit-context/scripts/audit_context.py`
- `skills/audit-context/scripts/test_audit_context.py`, `test_audit_context_components.py`, `test_audit_context_skipped.py`
- `skills/audit-context/scripts/test_audit_context_output.py` (not in the PRD tree; it pins word counts and lists files of `projects/q/`, so the PRD's "existing tests change where the rule changed" covers it; same folder as the listed tests)
- `skills/audit-context/SKILL.md`, `skills/audit-authoring/SKILL.md`, `CHANGELOG.md`
- `lib/plugins.py`, `lib/tests/test_plugins.py`, `lib/tokens.py`, `lib/tests/test_tokens.py`

## Interfaces & contracts

### `lib/tokens.py`

```python
def text_tokens(text: str) -> int:
    return round(len(text.encode("utf-8", "replace")) / 3)
```
`prose_tokens` and `WORD_TO_TOKEN` are removed, last. Tests: `test_text_without_spaces_is_counted_by_size`, `test_english_text_is_counted_by_size`.

### `lib/plugins.py`

```python
def plugin_is_on(key: str, settings: list[dict]) -> bool:
```
`settings` is in deciding order. The first dict whose `enabledPlugins` is a dict holding `key` decides: `return value is True`. An `enabledPlugins` that is not a dict names no plugin. No file names it: `False`. `key` is `"<plugin>@<marketplace>"`. Tests: `test_first_settings_file_that_names_a_plugin_decides`, `test_plugin_that_no_file_names_is_off`.

### `skills/audit-context/scripts/loaded_files.py`

Module docstring names the client version: Claude Code 2.1.358. It starts with `from __future__ import annotations` (Python 3.9). It imports `typed_fields` from `frontmatter` (the importer has already put `lib/` on `sys.path`; tests get it from `conftest.py`).

```python
@dataclass(frozen=True)
class LoadedFile:
    label: str
    kind: str   # "memory" or "rule"
    text: str   # what the client loads; the memory index is cut

def loaded_files(config: Path, project_dir: Path | None,
                 read: Callable[[Path], str | None],
                 list_dir: Callable[[Path], list[Path]]) -> list[LoadedFile]:
def import_targets(text: str) -> list[str]:
def memory_root(project_dir: Path) -> Path:
def memory_dir(config: Path, project_dir: Path) -> Path:
```

`import_targets`: first strip one leading `"\ufeff"` and turn `"\r\n"` into `"\n"`. Then find the protected spans with ONE left-to-right `finditer` of one regex alternation, so that the leftmost construct wins. The text is never rewritten. (a) a code fence of 3+ backticks (no backtick later on the opener line) or 3+ tildes; the opener line may start with any indent and any run of list (`- `, `* `, `+ `, `1. `) and blockquote (`> `) markers; closed by a line of the same character at least as long (same prefixes allowed), or by the end of the text; (b) `<!--` up to `-->`, or to the end of the text when it is not closed; (c) an inline code span: a backtick run closed by a run of the same length, not across a blank line, a new list item or a fence line. Then take every match of `(?:^|\s)@((?:[^\s\\]|\\ )+)` on the same text. Drop a match whose `@` lies inside a span. Cut its group 1 where the next span starts, and drop it when nothing is left. Return the rest in order, with `\ ` replaced by a space. So ``word`code`@a.md`` gives nothing (no whitespace before `@`), and ``@a.md`code` `` gives `a.md`. `test_import_in_code_or_comment_is_not_loaded` covers both sides of a code span and of a comment, a fence on a list line, and backticks in neighbouring list items.

`memory_root`: `start = Path(os.path.realpath(project_dir))`. For `start` then each parent: if `<d>/.git` exists, then: when it is a regular file, read at most 4096 bytes; take the path after `gitdir:`; make a relative one absolute against `<d>` with `os.path.normpath`; when it holds `/.git/worktrees/`, return the part in front of that `/.git/`. In all other cases with a `.git` (also an unreadable file) return `<d>`. No `.git`: return `start`.

`memory_dir`: `config / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(memory_root(project_dir))) / "memory"`.

`loaded_files`:
- Identity of a file: `(st_dev, st_ino)` of `os.stat(path)`. When `os.stat` raises `OSError`, `ValueError` or `RuntimeError`, there is no identity, and `read(path)` is still called: it is silent for a missing file and records the others.
- Take one file: skip it when its identity is seen; `text = read(path)`; skip on `None`; strip one leading BOM; for a rule, `values, complex = typed_fields(text.replace("\r\n", "\n"))`, and skip it when `"paths" in (values or {})` or `"paths" in complex`; else mark the identity and append. An identity whose `read` returned `None` is remembered in a second set and never read again. A skipped conditional rule is not listed and its imports are not read. Its identity goes into an `excluded` set, and an import whose identity is in `excluded` is skipped, so an explicit `@rules/x.md` does not load it either (all rule walks run before the first import). The `paths` test applies to files of the `rules/` walks only; another imported file with a `paths` key is loaded. One test imports a conditional rule whose body imports a child, and finds neither.
- Direct order and labels:
  1. `config/CLAUDE.md` → `~/.claude/CLAUDE.md`, `memory`
  2. `config/rules/**/*.md` → `rules/<relative posix>`, `rule`
  3. only with a `project_dir` (`project = Path(os.path.realpath(project_dir))`): `CLAUDE.md` of `reversed(project.parents)` then of `project` → `project:<os.path.relpath(path, project)>` (posix), `memory`
  4. `project/.claude/CLAUDE.md`, `project/CLAUDE.local.md` → `project:.claude/CLAUDE.md`, `project:CLAUDE.local.md`, `memory`
  5. `project/.claude/rules/**/*.md` → `project:.claude/rules/<relative posix>`, `rule`
  6. `memory_dir(config, project_dir)/MEMORY.md` → `<name>/memory/MEMORY.md`, `memory`; text is `"\n".join(text.split("\n")[:200]).encode("utf-8")[:25000].decode("utf-8", "ignore")`
- Rule walk: an explicit stack, no recursion. The identity of the `rules/` root is recorded as entered first. Entries come from `list_dir`. An entry for which `os.path.isdir` is true is entered, whatever its name, unless its identity was entered before; any other entry whose name ends `.md` is a candidate. Candidates are sorted by their relative posix path.
- Imports: breadth first, after all direct files: all targets of the direct files (level 1), then those of level 1 files (level 2), to level 4. Targets of level 4 files are not followed. Label `import:<target as returned by import_targets>` (so `\ ` shows as a space), kind `memory`. A target starting `~` is `Path(target).expanduser()`; on `RuntimeError` it stays unexpanded, so that `read` records it. Any other target is `<folder of the holding file as written, not resolved>/<target>`; an absolute target wins the join. `..` is not collapsed in text.

Tests: `test_import_is_found_inside_a_sentence_and_a_list_item`, `test_import_in_code_or_comment_is_not_loaded`, `test_imports_stop_after_four_levels`, `test_import_cycle_ends`, `test_rule_with_a_paths_header_is_not_loaded`, `test_rules_in_subfolders_are_loaded`, `test_parent_claude_md_is_loaded`, `test_memory_index_is_cut_after_200_lines`, `test_memory_root_of_a_linked_worktree_is_the_main_repository`, `test_file_reached_by_two_paths_is_listed_once`.

### `audit_context.py`

`run(config, mcp_tools, window=None, project_dir=None)` and `main` keep their signatures. Removed: `_project_memory`, `_memory_extras`, `_import_targets`, `_counts`, `_prose`, `_context_window`, `_session_start_words`.

```python
def _read_settings(config: Path, project_dir: Path | None, skipped: list[str],
                   texts: dict[tuple[int, int], str | None]) -> list[tuple[str, dict]]:
```
Order: `<project>/.claude/settings.local.json`, `<project>/.claude/settings.json`, `<config>/settings.json`. `texts` is filled with the result of each read, keyed by the file's `(st_dev, st_ino)` (no entry when `os.stat` fails). A path whose identity is already a key is left out (project `.claude` is the config folder, or a link). The `read` callable of `loaded_files` returns `texts[identity]` for a key, without a second read, so a settings file that is also imported is read and charged to the byte budget once; one test imports `@.claude/settings.json` with an explicit window and counts the opens. Read with `_read_bounded`; content that is not a JSON object is skipped. Called once per run, also with `--context-window`; the window is `model_window(configured_model(settings)[0])` only when `window is None`.

```python
def _read_direct(path: Path, skipped: list[str]) -> str | None:
    resolved = _resolve(path, Path(), skipped)   # records expansion and access failures
    if resolved is None: return None
    return _read_bounded(path, skipped)          # path as written
```
The `read` callable given to `loaded_files` calls this and also adds the `(st_dev, st_ino)` of each file that returned text to a local set `seen`. `loaded_files` calls `list_dir` only for the rule walks, and the audit's `list_dir` holds ONE budget of `MAX_DIR_ENTRIES` entries over all its calls of the run:

```python
def _list_dir(directory: Path, skipped: list[str], limit: int | None = None) -> list[Path]:
def _walk_lister(skipped: list[str]) -> Callable[[Path], list[Path]]:
```
`_list_dir` gets the optional `limit` (`None` means `MAX_DIR_ENTRIES`, read at call time). It takes at most `limit + 1` entries from `os.scandir`, records the directory when there are more than `limit`, and returns at most `limit`, sorted. The cap is applied while the folder is read, not after. `_walk_lister` keeps `left = MAX_DIR_ENTRIES`; each call is `paths = _list_dir(d, skipped, left)`, then `left -= len(paths)`. With `left == 0` a call reads at most one entry and records `d` only when it is not empty. So all walks of a run read at most `MAX_DIR_ENTRIES` entries plus one per call, and the calls are at most the entries handed out plus the two roots. A test walks a tree of empty files in several folders over a small limit and counts the entries that `os.scandir` yields.

Personal and project agents and commands, and project skill folders, are listed with `_list_dir` (one level, capped), never with `glob`. An agent or command is an entry whose name ends `.md`; a project skill is an entry `<folder>` for which `os.path.lexists(<folder>/SKILL.md)`. User skills and plugin files stay as today.

```python
def _read_text(path: Path) -> str | None:                 # "" for a missing file, None if unreadable
def _split_frontmatter(path: Path) -> tuple[str, str] | None:  # (header, body), cut as today
def _authored(label, kind, path, skipped) -> list[Component]:
def _agent(label, kind, path, skipped) -> list[Component]:
def _session_start_text(line: str) -> list[str]:
```
- Components of `loaded_files`: `Component(f.label, f.kind, ALWAYS, text_tokens(f.text))`.
- Topic files: only with a `project_dir`. Each `*.md` entry of `_list_dir(memory_dir(config, project_dir), skipped)` except the name `MEMORY.md`, and except one whose identity is in `seen`: `<name>/memory/<file>`, `memory`, `on_demand`, read with `_read_text` (a `None` adds the path to `skipped`).
- `_authored`: header class is `on_demand` when `listed_text(values or {}, complex) is None`, with `values, complex = typed_fields(f"---{header}\n---")`; else `always_loaded`. Body is `on_demand` with ` (body)`.
- `_agent` takes the kind: header `hidden_tax`, body `on_demand`.
- Personal: `<config>/agents/*.md` → `agent:<stem>`, `user-agent`; `<config>/commands/*.md` → `command:<stem>`, `user-command`; skills unchanged (`skill:<folder>`, `user-skill`).
- Project, only with a `project_dir` and only when `<project>/.claude` is not the config folder (`os.path.samefile`, an `OSError` means not the same): `project:agent:<stem>` / `project-agent`, `project:command:<stem>` / `project-command`, `project:skill:<folder>` / `project-skill`.
- `_scan_plugins(config, settings, skipped)`: `settings` is the list of dicts; a plugin with `plugin_is_on(f"{info.name}@{info.marketplace}", settings)` false adds nothing and its files are not read.
- Hook output: the string parts of each SessionStart attachment, joined over the whole transcript, counted once with `text_tokens`; no component when the joined text is empty.
- `note`: `token counts are estimates (UTF-8 bytes / 3, MCP name x 50); settings files are read only for the model and the enabled plugins; a resumed or compacted session sums every SessionStart attachment`

Tests to add: `test_disabled_plugin_is_not_counted`, `test_unlisted_skill_header_is_on_demand`, `test_other_projects_are_not_listed`, `test_memory_topic_files_are_on_demand`, `test_user_agents_and_commands_are_counted`, `test_project_agents_commands_and_skills_are_counted`.

## Data flow

`_read_settings` → window and `enabledPlugins`. `loaded_files(config, project_dir, read, list_dir)` → memory and rule components. Then topic files, hook output of the newest transcript, personal and project agents, commands and skills, enabled plugins, MCP estimate. Totals, sort and output are unchanged.

Read order under the 20 MB budget: settings first, then direct files, then imports.

## Reuse inventory

- `_resolve`, `_read_bounded`, `_list_dir`, `_open_regular`, `_record_skip`, `_newest_transcript` (`audit_context.py`): keep and reuse as they are.
- `typed_fields` (`lib/frontmatter.py:66`): conditional rules and the listed test.
- `listed_text` (`lib/skill_listing.py:9`): unlisted skills and commands.
- `configured_model`, `model_window` (`lib/context_window.py`): window.
- `enumerate_plugins`, `read_installed_plugins` (`lib/plugins.py`): plugin roots.
- `_import_targets` fence rule (`audit_context.py:258`): its opener and closer rule moves into the new regex.
- An HTML-comment or code-span stripper, a git-root finder, a memory-folder encoder: nothing found, greps tried: `def |gitdir|enabledPlugins` over `lib` and `skills`. `decode_project_dir` (`lib/claude_paths.py:35`) is the opposite direction and is not used.

## Alternatives considered

1. Smallest diff: keep `audit_context.py` as one file and extend `_memory_extras` with recursion, parents and project files. It grows past 600 lines and the client's rules stay mixed with limits and output. Rejected.
2. **Chosen:** a pure loader module that returns `LoadedFile`s and reads through callables. The extra size buys tests of the client's rules without the audit's limits, and one place to change when the client changes.
3. Ask the client (`claude -p /context`) and parse its list: exact, but costs an API call, needs the client, and the PRD forbids it in tests. Rejected.

## Risks & edge cases

- The client can change its rules; the docstring names the observed version.
- A link below `rules/` to a large tree is walked as the client would; each folder once, and all walks together take at most `MAX_DIR_ENTRIES` entries.
- A topic file that is the same inode as a conditional rule is listed nowhere (accepted: it needs a link between the two folders).
- A `@word` in prose that names a folder is listed in `skipped` as not regular (PRD rule for imports).
- The client may shorten very long memory folder names; not observed, not modelled.
- Dense JSON stays under-counted (PRD).
- `test_payload_ships_no_module_that_only_tests_and_conftest_import` is red until `audit_context.py` imports `loaded_files` (PRD task note).
- Likely next changes: managed-policy `CLAUDE.md`, `claudeMdExcludes`, `--add-dir`. Each is one more source in `loaded_files`; nothing here blocks them.

## Test strategy outline

Fixtures build a config folder and a project folder under `tmp_path`; tests find the memory folder with `memory_dir`, and one test asserts a literal folder name for a path with `_`, `.` and a non-ASCII letter. A CLI test with exact totals changes into an empty folder under `tmp_path` first. `SKILL.md` also says that a skipped settings file can change the totals (the plugin switch), and the `--project-dir` help says "project whose files and settings are counted (default: the current folder)". No client runs. Existing tests change only as the PRD's Test Strategy lists, plus the same changes in `test_audit_context_output.py`: word pins become byte sizes, files of `projects/` get a project folder, counted plugins are switched on. Two more tests pin a rule that changed: `test_explicit_window_reads_no_settings_file` becomes "each settings file is opened exactly once, also with an explicit window, and the window is unchanged"; `test_counts_only_whole_line_imports_outside_code_fences` becomes "inline, bullet, trailing-word and nested imports are counted, fenced ones are not". Tests of the removed `_counts` move to `_read_text` with the same cases. `test_run_lists_project_memory_once` (patches `_project_memory`) is replaced by a test that each memory file is listed once. Size checks: 32,756 bytes → 10,919; 3,850 → 1,283; 20,000 Japanese characters → 20,000.

## Review log

Second run. The first run (`...-design-failed-1.md`) ended with one open blocker; it and the findings logged there are folded into this draft.
- non-blocker (d1): a fence closer must not take a list marker (only indent and `>`), else `- ```` inside a fence ends it early.
- non-blocker (d1): the regex must not backtrack badly: each prefix marker needs mandatory whitespace after it, and a code span opens and closes on whole backtick runs.
- non-blocker (d1): an unclosed `<!--` in mid-line should be plain text; run to the end only when it starts its line.
- non-blocker (d1): `test_audit_context_output.py` cases (on-demand body size, `import:a.md`, `projects/q` cases, `words=1`) and the `projects` case of `test_entry_limit_applies_to_every_project_directory` need new sizes or layouts, not weaker assertions.
- non-blocker (d1): visit rule folders in sorted path order (push in reverse, check identity at pop) so the label of a twice-linked folder is fixed; share the entered set between the two walks.
dispatch 1 (claude): cardinal-sin 0, blocker 0, non-blocker 5, question 0
- non-blocker (d2): hard-linked memory topic files count twice; add each counted topic identity to `seen`.
- non-blocker (d2): the 200-line cut drops the ending of line 200; keep it.
- non-blocker (d2): the label of a target with `\ ` should keep the spelling as written; unescape only for the path.
dispatch 2 (codex): cardinal-sin 0, blocker 2, non-blocker 3, question 0
dispatch 3 (codex): cardinal-sin 0, blocker 1, non-blocker 0, question 0
- open blocker (d3): when the walk budget is exhausted, a conditional rule that the walk never saw is not in `excluded`, so an `@` import loads it and its imports.
- proposed fix, not reviewed: do not rely on the walk. An imported file whose path lies below `<config>/rules/` or `<project>/.claude/rules/` (compare real paths) takes the same `paths` test as a walked rule. Test: exhaust the budget before the project rule walk, import the conditional rule, and find neither it nor its child.
