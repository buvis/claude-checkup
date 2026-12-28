---
design: skip
eligibility: test -f docs/dev/project-management/prds/done/00018-fix-audit-accuracy-and-add-dimensions-v1.md && test -f docs/dev/project-management/prds/done/00038-correct-release-notes-before-release-v1.md && test -f docs/dev/project-management/prds/done/00039-use-real-window-and-one-budget-v1.md && test -f docs/dev/project-management/prds/done/00040-count-files-claude-code-loads-v1.md && test -f docs/dev/project-management/prds/done/00042-mask-secrets-in-audit-output-v1.md && test -f docs/dev/project-management/prds/done/00043-offer-safe-plugin-cleanup-v1.md && test -f docs/dev/project-management/prds/done/00046-fix-session-audit-counts-and-size-v1.md && test -f docs/dev/project-management/prds/done/00047-fix-skill-validator-links-and-errors-v1.md
default_model: opus
model_tier_rationale: one reader replaces three file patterns in three audits, and a wrong rule drops skills without an error
---
# Three audits count plugin skills that Claude Code does not offer, and miss some that it does

Source: agoge runs of 2026-12-27: findings 3 (medium, verified, heidi), 6 (low, verified, walter) of 12 in `docs/dev/project-management/audit-results/agoge-2026-12-27-5.md`.

## Problem

The authoring, context and session audits take each folder below `skills/` of each installed plugin. Claude Code decides in another way:

- A marketplace can say which skills belong to a plugin. The public Anthropic skills repository does this: two of its plugins offer 16 skills, and the audits count 38, because each plugin holds a copy of the whole repository.
- A plugin can keep skills in another folder. The audits do not see them and do not say so.
- A plugin that is switched off, or that belongs to another project, offers nothing. The authoring audit still reports HIGH findings for it, and takes command rules from an aegis plugin that is off.

Users get findings for skills that they do not have, and totals that are too high.

## Solution

One function in `lib/plugins.py` returns the skill files that a plugin offers, by the rules below. The three audits use it. The authoring audit leaves out plugins that are off, with the function that PRD 00040 adds.

The rules follow the plugin reference of the Claude Code documentation. They were checked on 2026-12-28 with Claude Code 2.1.358: eight test plugins from a local marketplace, installed with `claude plugin install`, listed with `claude -p /context`.

| Plugin | Offered skills |
|---|---|
| no `plugin.json`, source `./`, marketplace entry `"skills": ["./skills/a1"]`, folder also holds `skills/a2` | `a1` |
| `plugin.json` with `"skills": "./custom/"`, folders `skills/b1` and `custom/b2` | `b1`, `b2` |
| `plugin.json`, source `./c`, marketplace entry `"skills": ["./extra/c2"]`, folder `skills/c1` | `c1`, `c2` |
| `plugin.json` with `"skills": ["./only/h2"]`, which holds `SKILL.md` itself, folder `skills/h1` | `h1`, `h2` |
| `SKILL.md` in the plugin folder, no `skills/` folder, no `skills` key | that one |
| switched off with `claude plugin disable` | none |
| installed, but no settings file names it in `enabledPlugins` | none |
| installed for another project | none here, its skills there |

The install record holds what the marketplace said, so no marketplace file is read: `"entryDeclarations": {"skills": ["./skills/a1"], "strict": false, "relativeSource": "./"}`. Older records do not have this key.

## Requirements

### Must have
- The skill folders of a plugin are: each folder below `skills/`, unless the next rule excludes it; plus each path in `skills` of `.claude-plugin/plugin.json`; plus each path in `entryDeclarations.skills` of its install record. `skills` can be a text or a list; an item that is not a text is ignored.
- `skills/` is not scanned when `entryDeclarations.relativeSource` is the marketplace root (`.` or `./`) and `entryDeclarations.skills` is a list that is not empty.
- A path that holds `SKILL.md` is one skill. For any other path, each folder directly below it that holds `SKILL.md` is a skill.
- `SKILL.md` in the plugin folder is the only skill when there is no `skills/` folder and neither place has a `skills` key.
- A path that leaves the plugin folder after it is resolved is ignored. Each `SKILL.md` is returned once, sorted by path.
- The context, authoring and session audits read plugin skills only through this function.
- The authoring audit leaves out a plugin that `plugin_is_on` calls off: its skills are not checked, and the command rules of an aegis plugin that is off do not apply. The settings files are those of PRD 00040: `<project>/.claude/settings.local.json`, `<project>/.claude/settings.json`, `<config>/settings.json`.
- When a settings file exists and cannot be read, the authoring audit gives the note that it gives today, and a plugin that no readable file names counts as on. A skill is then checked rather than dropped.
- The session audit does not look at `enabledPlugins`, because its history covers all projects.

### Nice to have
- None.

## Implementation

### Module: offered skills
- **Location**: `lib/plugins.py`, `lib/tests/test_plugins.py`
- **Responsibility**: say which skill files a plugin offers
- **Exports**: `offered_skills(info: PluginInfo) -> list[Path]`, which returns the `SKILL.md` paths below `active_dir`, or an empty list without one; `PluginInfo` gets `declarations`, the `entryDeclarations` object of the record that gives `active_dir`, or an empty object
- New symbols: `offered_skills`, `declarations`, `active_dir`, `plugin_is_on`, `entryDeclarations`, `entryDeclarations.skills`, `entryDeclarations.relativeSource`, `test_offered_skills_match_the_client`, `test_record_without_declarations_offers_the_skills_folder`, `test_skill_path_outside_the_plugin_is_ignored`, `test_wrongly_typed_skills_key_is_ignored`
- **Risk**: the client can change its rules; the docstring names the version that was checked

### Module: callers
- **Location**: `skills/audit-context/scripts/audit_context.py`, `skills/audit-context/scripts/test_audit_context.py`, `skills/audit-authoring/scripts/check_authoring.py`, `skills/audit-authoring/scripts/test_authoring_checks.py`, `skills/audit-authoring/scripts/test_authoring_run.py`, `skills/audit-authoring/SKILL.md`, `skills/audit-sessions/scripts/parser.py`, `skills/audit-sessions/scripts/test_inventory.py`, `CHANGELOG.md`
- **Responsibility**: use the function, and leave out plugins that are off
- **Exports**: `run(config, project_dir=None)` and `discover_skills(config, project_dir=None)` in `check_authoring.py`; `main` gets `--project-dir`, default the current folder. `None` reads no project settings
- New symbols: `test_unoffered_plugin_skill_is_not_counted`, `test_unoffered_plugin_skill_is_not_checked`, `test_skill_in_a_declared_folder_is_checked`, `test_switched_off_plugin_is_not_checked`, `test_rules_of_a_switched_off_aegis_do_not_apply`, `test_unoffered_plugin_skill_is_not_inventoried`
- **Risk**: totals fall for users of such plugins; the changelog says so

### Dependencies
- offered skills: No dependencies (foundation)
- callers: Depends on [offered skills]

## Test Strategy

Run a test file with `uv run --with pytest python -m pytest <file> -q`. `test_offered_skills_match_the_client` has one case for each of the first five rows of the table; each case builds the plugin folder and the install record under `tmp_path`. No test starts the client. Existing tests of the authoring audit that install a plugin also switch it on in `settings.json`; their expected findings do not change.

Evidence of the findings, as the runs recorded it:

```text
Report agoge-2026-12-27-5.md, finding 3. **Evidence** (verified, confirmed). The public Anthropic skills repository is built this way. The master installed two of its plugins, `document-skills` and `example-skills`, from a local copy with another marketplace name. The client lists 16 skills. The authoring audit scans 38, and the context audit also lists 38. The other direction: a plugin with `"skills": "./custom/"` is listed by the client, but its planted dead path is not reported and no note is given.

Report agoge-2026-12-27-5.md, finding 6. **Evidence** (verified, confirmed). Two plugins set to `false` in `enabledPlugins`: the audit still gives `HIGH skill references missing path references/gone.md` for the first and `MEDIUM instruction runs cat, denied by aegis` for a personal skill. walter saw the same after a real `claude plugin disable`, where the client lists none of these skills, and for a plugin of another project.
```

## Tasks

### Phase 0: Foundation
- [ ] Add `offered_skills` and `declarations` with the four tests, and watch them fail first. Acceptance: `uv run --with pytest python -m pytest lib/tests/test_plugins.py -q` passes.

### Phase 1: Callers
- [ ] Use `offered_skills` in the context audit and in the inventory of the session audit (depends on: Phase 0). Watch both new tests fail first. Acceptance: `uv run --with pytest python -m pytest skills/audit-context skills/audit-sessions -q` passes.
- [ ] Use `offered_skills` and `plugin_is_on` in `discover_skills` and `_deny_words` of `check_authoring.py`, and add `--project-dir` (depends on: Phase 0). Watch the four new tests fail first. Acceptance: `uv run --with pytest python -m pytest skills/audit-authoring -q` passes.
- [ ] In `skills/audit-authoring/SKILL.md`, replace the paragraph that starts with "For plugins with several cached versions" with: "Take plugin skills only from plugins that are on, and only the skills that the plugin offers. The check script below knows both rules." (depends on: previous task). Acceptance: `rg -c "only the skills that the plugin offers" skills/audit-authoring/SKILL.md` prints 1.
- [ ] Add to `CHANGELOG.md` under Fixed: "- **audits**: the authoring, context and session audits now read only the plugin skills that Claude Code offers: skills that a marketplace entry leaves out no longer count, and skills in a folder that the plugin names are no longer missed. The authoring audit also leaves out plugins that are switched off." (depends on: previous tasks). Acceptance: `rg -c "now read only the plugin skills that Claude Code offers" CHANGELOG.md` prints 1.

## Success Criteria

- The checks of all tasks pass, and `dev/bin/release-checks` passes.
