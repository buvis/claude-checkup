---
design: run
eligibility: test -f docs/dev/project-management/prds/done/00018-fix-audit-accuracy-and-add-dimensions-v1.md && test -f docs/dev/project-management/prds/done/00038-correct-release-notes-before-release-v1.md && test -f docs/dev/project-management/prds/done/00039-use-real-window-and-one-budget-v1.md
default_model: opus
model_tier_rationale: a loader model with import, scope and deduplication rules that must equal the client, with changed totals for every user
---
# The context audit counts files that Claude Code does not load, and misses files that it loads

Source: agoge runs of 2026-12-27: findings 11 (high, verified, walter), 32 (medium, verified, walter) of 78 in `docs/dev/project-management/audit-results/agoge-2026-12-27.md`; findings 2 (medium, verified, wendy and heidi), 5 (medium, verified, walter) of 27 in `docs/dev/project-management/audit-results/agoge-2026-12-27-4.md`.

## Problem

The context audit says what Claude Code loads at each start. Its list differs from the real one in both directions.

- It counts the `CLAUDE.md` and each memory file of every project, although a session loads only the memory index of its own project. On the author's setup that is 393 files and 160,704 of 169,637 tokens; the client reports a start of about 75,845.
- It counts plugins that are switched off, and rules with a `paths:` header, which load only on demand.
- It misses `CLAUDE.md` files of the working folder, imports that do not stand alone on a line, imports inside imported files, rules in subfolders, and user agents and commands.
- It counts words. A text without spaces counts as 1 token, and technical English comes out 44% too low.

Users trust the number and trim the wrong files.

## Solution

Build the list by the rules of the client, for one working folder. Count tokens from the size of the text: UTF-8 bytes divided by 3.

The rules were observed on 2026-12-27 with Claude Code 2.1.358 (`claude -p /context` on a fixture). `<config>` is the config folder, `<project>` the working folder. Direct files, in this order:

| File | Label | Kind |
|---|---|---|
| `<config>/CLAUDE.md` | `~/.claude/CLAUDE.md` | `memory` |
| `<config>/rules/`, each `.md` file at any depth, sorted by path | `rules/<path below rules>` | `rule` |
| `CLAUDE.md` of each parent folder of `<project>`, outermost first, then of `<project>` | `project:<path relative to the project>`, for example `project:../CLAUDE.md` | `memory` |
| `<project>/.claude/CLAUDE.md`, then `<project>/CLAUDE.local.md` | `project:.claude/CLAUDE.md`, `project:CLAUDE.local.md` | `memory` |
| `<project>/.claude/rules/`, each `.md` file at any depth, sorted by path | `project:.claude/rules/<path below rules>` | `rule` |
| `<config>/projects/<name>/memory/MEMORY.md`, first 200 lines and at most 25,000 bytes | `<name>/memory/MEMORY.md` | `memory` |

After all direct files come the imports of these files, then the imports of those imports: label `import:<target as written>`, kind `memory`. All are `always_loaded`. A file keeps the label that it gets first.

## Requirements

### Must have
- **Imports**: a target is a match of `(?:^|\s)@((?:[^\s\\]|\\ )+)` outside inline code, code fences and HTML comments, in each loaded file, also in a rule. `\ ` in a target is a space. A byte order mark at the start of a file is removed first. A relative target starts at the folder of the file that holds it, `~` is the home folder. Imports go four levels deep below a direct file. A target that does not exist is silent.
- **Once**: two paths are the same file when their device and inode are the same. A folder below `rules/` is entered whatever its name, and never twice.
- **Conditional rules**: a rule whose header has the key `paths` (as `typed_fields` of `lib/frontmatter.py` reads it, also when its value is too complex) is not listed, and its imports are not followed.
- **Memory folder**: `<name>` is the memory root with each character outside `A-Za-z0-9` replaced by `-`. The memory root is the nearest folder from `<project>` upward that holds `.git`. When that `.git` is a file whose `gitdir:` path holds `/.git/worktrees/`, the root is the folder in front of that `/.git/`. Without a `.git`, it is `<project>`.
- The other `.md` files directly in the same memory folder are listed as `on_demand`, label `<name>/memory/<file>`, kind `memory`. Files of other projects are not listed.
- Agents, commands and skills are cut into header and body as `_split_frontmatter` cuts them today. The body is `on_demand` with ` (body)` after the label. Personal ones: `<config>/agents/*.md` (`agent:<stem>`, `user-agent`, header `hidden_tax`), `<config>/commands/*.md` (`command:<stem>`, `user-command`, header `always_loaded`), skills as today. Those of `<project>/.claude/`: `project:agent:<stem>`, `project:command:<stem>`, `project:skill:<folder>` with the kinds `project-agent`, `project-command`, `project-skill` and the same classes. When `<project>/.claude` is `<config>`, the project ones are left out.
- A plugin is counted only when its key is `true` in `enabledPlugins`. The first file that names the plugin decides; a plugin that no file names is off: `<project>/.claude/settings.local.json`, `<project>/.claude/settings.json`, `<config>/settings.json`.
- A skill or command that `listed_text` of `lib/skill_listing.py` (PRD 00039) does not list has its header as `on_demand`.
- Each settings file is read once, for the model and for `enabledPlugins`, also with `--context-window`. A settings file that exists and cannot be used is in `skipped`.
- Direct files and imports are read with `_read_bounded`: a file that is not UTF-8, not regular or too large is in `skipped`. Topic files, agents, commands and skills are read as today. The limits `MAX_INPUT_BYTES`, `MAX_TOTAL_INPUT_BYTES` and `MAX_DIR_ENTRIES` stay in force.
- `run(..., project_dir=None)` lists no project files, no project agents, commands or skills, and no project memory.
- The start hook output still comes from the newest session of any project. Its words become the text of its parts, counted by size and rounded once.
- The `note` is: `token counts are estimates (UTF-8 bytes / 3, MCP name x 50); settings files are read only for the model and the enabled plugins; a resumed or compacted session sums every SessionStart attachment`.

### Nice to have
- None.

## Implementation

### Module: loaded files
- **Location**: `skills/audit-context/scripts/loaded_files.py`, `skills/audit-context/scripts/test_loaded_files.py`
- **Responsibility**: return the files that the client loads, by the table and the rules above
- **Exports**: `loaded_files(config: Path, project_dir: Path | None, read, list_dir) -> list[LoadedFile]`, where `LoadedFile` has `label`, `kind` and `text`. `read(path) -> str | None` and `list_dir(path) -> list[Path]` are given by the audit, hold its limits and write to its `skipped` list. `import_targets(text) -> list[str]`; `memory_root(project_dir) -> Path`; `memory_dir(config, project_dir) -> Path`
- New symbols: `loaded_files`, `LoadedFile`, `read`, `list_dir`, `import_targets`, `memory_root`, `memory_dir`, `test_import_is_found_inside_a_sentence_and_a_list_item`, `test_import_in_code_or_comment_is_not_loaded`, `test_imports_stop_after_four_levels`, `test_import_cycle_ends`, `test_rule_with_a_paths_header_is_not_loaded`, `test_rules_in_subfolders_are_loaded`, `test_parent_claude_md_is_loaded`, `test_memory_index_is_cut_after_200_lines`, `test_memory_root_of_a_linked_worktree_is_the_main_repository`, `test_file_reached_by_two_paths_is_listed_once`
- **Risk**: the client can change its rules; the module names the client version that it follows

### Module: context audit
- **Location**: `skills/audit-context/scripts/audit_context.py`, `skills/audit-context/scripts/test_audit_context.py`, `skills/audit-context/scripts/test_audit_context_components.py`, `skills/audit-context/scripts/test_audit_context_skipped.py`, `skills/audit-context/SKILL.md`
- **Responsibility**: turn the files into components; count agents, commands, skills and enabled plugins
- **Exports**: `run` and `main` keep their signatures from PRD 00039
- New symbols: `listed_text`, `user-agent`, `user-command`, `project-agent`, `project-command`, `project-skill`, `test_disabled_plugin_is_not_counted`, `test_unlisted_skill_header_is_on_demand`, `test_other_projects_are_not_listed`, `test_memory_topic_files_are_on_demand`, `test_user_agents_and_commands_are_counted`, `test_project_agents_commands_and_skills_are_counted`
- **Risk**: totals change for every user; the changelog says so

### Module: plugin switch
- **Location**: `lib/plugins.py`, `lib/tests/test_plugins.py`
- **Responsibility**: say whether a plugin is on
- **Exports**: `plugin_is_on(key: str, settings: list[dict]) -> bool`, which takes the settings objects in the order above; an `enabledPlugins` that is not an object names no plugin
- New symbols: `plugin_is_on`, `test_first_settings_file_that_names_a_plugin_decides`, `test_plugin_that_no_file_names_is_off`
- **Risk**: none known; the client was observed on 2026-12-28 (key removed: no skill of the plugin was listed)

### Module: token estimate
- **Location**: `lib/tokens.py`, `lib/tests/test_tokens.py`, `skills/audit-authoring/SKILL.md`, `CHANGELOG.md`
- **Responsibility**: own the estimate for text
- **Exports**: `text_tokens(text: str) -> int`; `prose_tokens` is removed; the context audit is its last user after PRD 00039
- New symbols: `text_tokens`, `test_text_without_spaces_is_counted_by_size`, `test_english_text_is_counted_by_size`
- **Risk**: dense JSON is still too low (19,260 against 33.9k); such files are not loaded at the start

### Dependencies
- token estimate: No dependencies (foundation)
- loaded files: No dependencies (foundation)
- plugin switch: No dependencies (foundation)
- context audit: Depends on [token estimate, loaded files, plugin switch]

## Test Strategy

Run a test file with `uv run --with pytest python -m pytest <file> -q`. All tests build a config folder and a project folder under `tmp_path`. No test starts the client; the rules above are the contract. The estimate against the client: a rule file of 32,756 bytes gives 10,919 (client 11.8k, words x 1.3 gave 6,639); one of 3,850 bytes gives 1,283 (1.4k, 785); 20,000 Japanese characters give 20,000 (19.3k, 1).

Existing tests change where the rule changed, and only there: each test that lists files of `projects/` gets a project folder or loses that file; each test that pins a word count gets the size of its text; each test that counts a plugin also switches it on; a rule folder named `broken.md` is entered and no longer in `skipped`; `test_explicit_window_wins_over_bad_settings` and `test_explicit_window_never_touches_failing_settings` now expect the bad settings file in `skipped`, with the window unchanged; `test_note_says_settings_is_read_only_for_the_window` gets the new note. No test is removed without a replacement for its rule.

Evidence of the findings, as the runs recorded it:

```text
Report agoge-2026-12-27.md, finding 11. **Evidence** (verified, confirmed). Seeded: 20,000 words in an imported `AGENTS.md`, 20,000 in `rules/big.md`, 10,000 in the project `CLAUDE.md`. The audit listed none of them and counted `~/.claude/CLAUDE.md` as 1 token.

Report agoge-2026-12-27.md, finding 32. **Evidence** (verified, confirmed). After `claude plugin disable` the total stayed at 2609. Three topic files counted 3,900 each beside the index at 3.

Report agoge-2026-12-27-4.md, finding 2. **Evidence** (verified, confirmed). Missed, but in the client's list: `See @a.md for details.`, `- @b.md`, a file imported by an imported file, and an import after a byte order mark. Counted, but not in the client's list: an import inside an HTML comment (1,300 tokens) and a rule with a `paths:` header (1,305). `@Rules/r1.md` beside `rules/r1.md` counts twice on a Mac disk. `skipped` was `[]` each time. The master repeated these cases.

Report agoge-2026-12-27-4.md, finding 5. **Evidence** (verified, confirmed). 20,000 characters without spaces in `rules/ja.md` gave 1 token. A 25 KB English rule gave 6,500. 50 KB of JSON without spaces gave 1 as well. The master repeated the first two.
```

## Tasks

### Phase 0: Foundation
- [ ] Add `text_tokens` as `round(len(text.encode("utf-8", "replace")) / 3)` and its two tests. Acceptance: `uv run --with pytest python -m pytest lib/tests/test_tokens.py -q` passes.
- [ ] Add `import_targets(text)` with its two tests. Until the audit imports `loaded_files.py`, `test_payload_ships_no_module_that_only_tests_and_conftest_import` is red; this is expected. Acceptance: `uv run --with pytest python -m pytest skills/audit-context/scripts/test_loaded_files.py -q -k "inside_a_sentence or in_code"` passes.
- [ ] Add `memory_root` and `memory_dir`. Acceptance: the same file passes with `-k memory_root`.
- [ ] Add `plugin_is_on` with its two tests. Acceptance: `uv run --with pytest python -m pytest lib/tests/test_plugins.py -q` passes.

### Phase 1: Core
- [ ] Add `loaded_files` with the table and the rules above (depends on: Phase 0). Acceptance: `uv run --with pytest python -m pytest skills/audit-context/scripts/test_loaded_files.py -q` passes.
- [ ] Build the memory and rule components of `run` from `loaded_files`, add the topic files, and remove `_project_memory`, `_memory_extras` and `_import_targets` (depends on: previous task). Acceptance: `uv run --with pytest python -m pytest skills/audit-context dev/tests/test_build_payload.py -q` passes.
- [ ] Count personal and project agents and commands and project skills, leave out plugins that are off, and move the header of an unlisted skill to `on_demand` (depends on: previous task). Count each text with `text_tokens`, also the start hook output, and set the new `note`. Acceptance: `uv run --with pytest python -m pytest skills/audit-context -q` passes, and `rg "prose_tokens" skills/audit-context` finds nothing.
- [ ] In `skills/audit-authoring/SKILL.md` replace "Use the heuristic words x 1.3" with "Use the size in bytes divided by 3". Then remove `prose_tokens` with its test (depends on: previous task). Acceptance: `uv run --with pytest python -m pytest lib/tests/test_tokens.py skills/audit-authoring -q` passes, `rg "prose_tokens" lib skills` finds nothing, and `rg "x 1\.3" skills` finds nothing.

### Phase 2: Texts
- [ ] Update `skills/audit-context/SKILL.md` (depends on: Phase 1). Say that the components are those of one session in the current folder, and that only the start hook output comes from the newest session of any project. Remove the caveat about an upper bound across projects. Name `--project-dir`. In Step 3 quote the new `note`. Describe `skipped` for the new list. In Step 4 replace "archive an inactive project's CLAUDE.md" with "slim this project's CLAUDE.md or memory index". Acceptance: `rg "upper bound|inactive project" skills/audit-context/SKILL.md` finds nothing, and `rg -c "project-dir" skills/audit-context/SKILL.md` prints 1 or more.
- [ ] Add to `CHANGELOG.md` under Changed: "- **audit-context**: the budget now counts the files that Claude Code loads for the current folder: nested and inline `@` imports, rules in subfolders, the project's `CLAUDE.md` files, user agents and commands, and only this project's memory index. Files of other projects, switched-off plugins and rules with a `paths:` header no longer count, and tokens are estimated from the size of the text, so totals change." In the Fixed entry that starts with "**audit-context**: rules, whole-line `@` imports", replace "rules, whole-line `@` imports of the global `CLAUDE.md` and the newest session's SessionStart hook output now count" with "rules and the newest session's SessionStart hook output now count" (depends on: Phase 1). Acceptance: `rg -c "the budget now counts the files that Claude Code loads" CHANGELOG.md` prints 1, and `rg "whole-line" CHANGELOG.md` finds nothing.

## Success Criteria

- The checks of all tasks pass, and `dev/bin/release-checks` passes.
