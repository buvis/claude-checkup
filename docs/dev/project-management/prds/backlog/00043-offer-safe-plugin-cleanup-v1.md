---
design: run
eligibility: test -f docs/dev/project-management/prds/done/00018-fix-audit-accuracy-and-add-dimensions-v1.md && test -f docs/dev/project-management/prds/done/00038-correct-release-notes-before-release-v1.md && test -f docs/dev/project-management/prds/done/00039-use-real-window-and-one-budget-v1.md && test -f docs/dev/project-management/prds/done/00040-count-files-claude-code-loads-v1.md && test -f docs/dev/project-management/prds/done/00041-share-one-hook-command-reader-v1.md && test -f docs/dev/project-management/prds/done/00042-mask-secrets-in-audit-output-v1.md
default_model: opus
model_tier_rationale: the output is a command that moves plugin folders, and a shared reader changes for four audits
---
# The filesystem audit offers to delete plugin folders that are in use, and real work behind a link

Source: agoge runs of 2026-12-27: findings 5 (high, verified, trudy), 24 (medium, verified, walter), 25 (medium, verified, wendy), 26 (medium, verified, trudy) of 78 in `docs/dev/project-management/audit-results/agoge-2026-12-27.md`; finding 3 (medium, verified, trudy) of 27 in `docs/dev/project-management/audit-results/agoge-2026-12-27-4.md`.

## Problem

The plugin check prints `rm -rf` for each cached plugin folder that it takes for old. It is wrong in five ways:

- It reads only the first install record of a plugin. A version that another project uses is called stale. On the author's setup it offers to delete aegis 0.5.0, which a project record uses.
- It follows a linked cache entry and offers to delete the folders of the real repository behind it.
- It joins the version text and the names to the path. For version `1.0.0+build.5` the client made the folder `1.0.0-build.5`, and for the plugin `pl.x@my.mk` the folder `my-mk/pl-x`. The live folder then looks old or orphaned, and other audits do not find the plugin at all.
- It does not quote the path, so a folder name can split or inject a command.
- It lists the folders inside one leftover clone (`temp_git_...`) as nine orphaned plugins. On the author's setup these are nine of sixteen offers.

The changelog says that these cleanups are moves that can be undone. The script still prints a delete.

## Solution

Take the folder of a plugin from `installPath`, treat the folder of each record as in use, never offer a linked folder, and let the script build a quoted move into the trash root. Report one leftover clone as one finding.

## Requirements

### Must have
- The folder of a record is its `installPath` when that is a non-empty text and names an existing folder below `<config>/plugins/cache`; else `<plugin folder>/<version>` when that folder exists; else the record has no folder. Compare resolved paths.
- A record belongs to the plugin folder that its folder lies in. A record without a usable `installPath` belongs to the plugin folder whose `<plugin>@<marketplace>` equals the key, each after replacing every character outside `A-Za-z0-9_-` with `-`.
- A version folder is in use when it is the folder of any record. When a record of a plugin has no folder, nothing of that plugin is offered. A plugin folder is orphaned only when no record belongs to it.
- The config, context, sessions and authoring audits read a plugin from the folder in use of its first record that has one, also when the version text and the folder name differ.
- The references audit ignores each problem of `iter_mcp_sources` whose file label starts with `plugin:`, because it reads the plugin files itself. Its findings stay the same.
- A marketplace folder, plugin folder or version folder that is a symbolic link is never offered for cleanup and never entered for cleanup. Each link gives one finding: `INFO plugin cache entry is a link, not checked for cleanup: <path>`, with the path of the link itself and an empty fix. The real version folders beside a linked one are still checked. An orphaned plugin folder that holds a link is not offered.
- `cache/temp_git_*` is not a marketplace. It gives one finding when its modification time is older than 24 hours: `LOW leftover clone in the plugin cache: <name>`. A younger one gives none, because an install can be running.
- The fix of each stale, orphaned or leftover folder is `mkdir -p <trash parent> && mv -n <source> <destination>  # frees <size> when the trash is emptied`, with each path quoted by `shlex.quote`. The destination is `<config>/_checkup_trash/<UTC date>/plugins/cache/...`, with the path below the config folder kept. When the destination exists, `-<HHMMSS>` of `now` is added to its name. `shlex.quote` is the quoting that `checks_projects.py` uses.
- When a path, the config folder included, holds a character that `reference/conventions.md` forbids in a command (a newline, `|`, `"`, `$`, a backtick or a backslash), the fix is: `Move this folder by hand: its name is not safe in a command`.
- No finding of the filesystem audit holds `rm -rf`.
- When the manifest cannot be used, no stale and no orphaned folder is offered, as today; links and leftover clones are still reported.
- The titles `stale cached version ...` and `orphaned plugin cache ...` stay.

### Nice to have
- None.

## Implementation

### Module: plugin reader
- **Location**: `lib/plugins.py`, `lib/tests/test_plugins.py`
- **Responsibility**: pair each cached plugin with all its install records
- **Exports**: `read_installed_plugins(config)` returns each key with the tuple of its records; `PluginInfo` gets `active_dirs` (the existing folders in use, first record first), `active_dir` (the first one or `None`), `unplaced` (a record has no folder) and `linked` (the marketplace or plugin folder is a link). `stale_versions` never holds a linked folder. `is_orphan` means that no record belongs to the folder
- New symbols: `active_dirs`, `active_dir`, `unplaced`, `linked`, `test_plugin_with_a_cleaned_name_is_not_an_orphan`, `test_record_with_a_missing_install_path_uses_the_version`, `test_record_without_a_folder_stops_all_offers`, `test_version_of_a_second_scope_is_in_use`, `test_folder_is_taken_from_install_path`, `test_record_without_install_path_uses_the_version`, `test_linked_entry_has_no_stale_versions`, `test_leftover_clone_is_not_a_marketplace`
- **Risk**: the return type changes for five callers, and the references audit uses one of them; all of them are in this PRD (`check_authoring.py` comes with PRD 00018)

### Module: callers
- **Location**: `skills/audit-config/scripts/checks_security.py`, `skills/audit-config/scripts/test_checks.py`, `skills/audit-context/scripts/audit_context.py`, `skills/audit-context/scripts/test_audit_context.py`, `skills/audit-sessions/scripts/parser.py`, `skills/audit-sessions/scripts/test_inventory.py`, `skills/audit-authoring/scripts/check_authoring.py`, `skills/audit-authoring/scripts/test_authoring_checks.py`, `skills/audit-references/scripts/references.py`
- **Responsibility**: read plugin files below `active_dir`; a guard on `active_version` becomes a guard on `active_dir`
- **Exports**: none
- New symbols: `test_plugin_with_a_cleaned_folder_name_is_audited`, `test_plugin_with_a_cleaned_folder_name_is_counted`, `test_plugin_with_a_cleaned_folder_name_is_inventoried`, `test_plugin_with_a_cleaned_folder_name_is_discovered`
- **Risk**: a plugin that was silently skipped now adds findings and tokens

### Module: cleanup offers
- **Location**: `skills/audit-filesystem/scripts/checks_plugins.py`, `skills/audit-filesystem/scripts/audit_filesystem.py`, `skills/audit-filesystem/scripts/test_filesystem.py`, `skills/audit-filesystem/SKILL.md`, `lib/tests/test_cleanup_contract.py`, `CHANGELOG.md`
- **Responsibility**: offer only what is safe to move, as a finished command
- **Exports**: `check_plugins(config, now)`
- New symbols: `test_offers_are_quoted_moves_into_the_trash`, `test_unsafe_name_is_left_to_the_user`, `test_link_is_reported_and_not_offered`, `test_leftover_clone_is_one_finding`, `test_young_clone_is_not_reported`, `test_filesystem_skill_offers_no_delete`
- **Risk**: fewer offers than today; that is the purpose

### Dependencies
- plugin reader: No dependencies (foundation)
- callers: Depends on [plugin reader]
- cleanup offers: Depends on [plugin reader]

## Test Strategy

Run a test file with `uv run --with pytest python -m pytest <file> -q`. All tests build a cache and a manifest under `tmp_path`; no test moves a folder. `test_offers_are_quoted_moves_into_the_trash` splits the fix with `shlex.split` and compares the words.

Evidence of the findings, as the runs recorded it:

```text
Report agoge-2026-12-27.md, finding 5. **Evidence** (verified, confirmed). `cache/mk/linked` pointed to a repository. The output was `rm -rf .../cache/mk/linked/.git`, and the same for `docs` and `src`. In scratch, the move that the skill text prefers also took `.git` out of the real repository (it can be restored).

Report agoge-2026-12-27.md, finding 24. **Evidence** (verified, confirmed). Records written by the real `claude` command: project 1.0.0 and user 2.0.0. Output: `stale cached version tool 2.0.0 (active is 1.0.0) | rm -rf .../tool/2.0.0`. After a move of 2.0.0 the plugin still showed as enabled; a git marketplace was not tested.

Report agoge-2026-12-27.md, finding 25. **Evidence** (verified, confirmed). `LOW stale cached version pl 0.9.0 (active is 1.0.0) | FIX: rm -rf <config>/plugins/cache/mk/pl/0.9.0`, the same as in 0.2.2. The full audit also says that the `fix` field is "usually ready to apply". What a model then shows was not run.

Report agoge-2026-12-27.md, finding 26. **Evidence** (verified, confirmed). Exact output: `rm -rf .../pl/1.0; echo INJECTED_MARKER > marker.txt #` and `rm -rf .../pl/My Stuff`. The lines were not run this time; the 2026-12-25 run did so. Project moves are quoted now and held against five hostile names.

Report agoge-2026-12-27-4.md, finding 3. **Evidence** (verified, confirmed). The real client recorded version `1.0.0+build.5` and made the folder `1.0.0-build.5`. The config audit reported the control plugin's server and nothing for this one, with `skipped: []`. The filesystem audit printed `stale cached version bld 1.0.0-build.5 (active is 1.0.0+build.5)` with an `rm -rf` of the only installed copy. The master repeated both.
```

## Tasks

### Phase 0: Foundation
- [ ] Return all records from `read_installed_plugins`, and give `PluginInfo` the folders in use. Add the eight tests and watch them fail first. Change the three tests that pin one record for each key (`test_read_installed_plugins_flattens_records`, `test_enumerate_marks_stale_versions`, `test_enumerate_handles_unknown_version`). In the same task, change the record loop in `_mcp_containers` of `checks_security.py`: a key is unparseable when any of its records is not an object, or has a `version` that is neither a text nor null. Acceptance: `uv run --with pytest python -m pytest lib/tests/test_plugins.py skills/audit-config skills/audit-references -q` passes.

### Phase 1: Callers and offers
- [ ] Read plugin files below `active_dir` in the config, context, sessions and authoring audits, and drop the `plugin:` problems in `_mcp_names` of `references.py` (depends on: Phase 0). Acceptance: `uv run --with pytest python -m pytest skills/audit-config skills/audit-context skills/audit-sessions skills/audit-authoring skills/audit-references -q` passes, and `rg "cache_dir / info.active_version" skills` finds nothing.
- [ ] Build the moves, the link finding and the clone finding in `checks_plugins.py` (depends on: Phase 0). The calls of `check_plugins` in `test_filesystem.py` get `now`, and `test_check_plugins_never_suggests_deleting_on_bad_manifest` also asserts that no fix holds `mv `. Acceptance: `uv run --with pytest python -m pytest skills/audit-filesystem -q` passes, and `rg "rm -rf" skills/audit-filesystem/scripts/checks_plugins.py` finds nothing.

### Phase 2: Texts
- [ ] Correct `skills/audit-filesystem/SKILL.md` (depends on: Phase 1). In Step 2, replace the paragraph that starts with "Only the stale plugin version" with: "The stale plugin version, orphaned plugin cache and leftover clone findings carry a move into the trash root. No finding of this audit carries a delete." In Step 4, replace the item about plugin versions with: "- For each stale plugin version, orphaned plugin cache and leftover clone, offer the move from its `fix`, as one group that the user can approve together. Journal each move as kind `trash`." Replace the three tests of `lib/tests/test_cleanup_contract.py` that ask for the old sentences (`test_filesystem_plugin_cleanup_is_offered_as_grouped_trash_moves`, `test_filesystem_rm_rf_fix_is_neither_run_nor_offered_as_written`, `test_filesystem_step_2_report_shows_the_move_not_the_rm_rf`) with `test_filesystem_skill_offers_no_delete`: the skill holds no `rm -rf`, and the Step 4 item names the group, the trash and the journal kind. Leave `reference/conventions.md` as it is: its rule covers every audit. Acceptance: `uv run --with pytest python -m pytest lib/tests/test_cleanup_contract.py -q` passes, and `rg "rm -rf" skills/audit-filesystem/SKILL.md` finds nothing.
- [ ] Add to `CHANGELOG.md` under Fixed: "- **audit-filesystem**: a plugin version that any project uses, a linked cache entry and a version with a `+` in its name are no longer offered for cleanup; the offers are now quoted moves into the trash folder instead of `rm -rf`, and a leftover install clone is one finding." and "- **audits**: the config, context, sessions and authoring audits now read a plugin from its recorded install folder, so a version such as `1.0.0+build.5` is no longer skipped." (depends on: Phase 1). Acceptance: `rg -c "a plugin version that any project uses|from its recorded install folder" CHANGELOG.md` prints 2.

## Success Criteria

- The checks of all tasks pass, and `dev/bin/release-checks` passes.
