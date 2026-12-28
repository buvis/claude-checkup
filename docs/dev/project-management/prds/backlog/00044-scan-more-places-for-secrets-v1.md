---
design: skip
eligibility: test -f docs/dev/project-management/prds/done/00018-fix-audit-accuracy-and-add-dimensions-v1.md && test -f docs/dev/project-management/prds/done/00041-share-one-hook-command-reader-v1.md && test -f docs/dev/project-management/prds/done/00042-mask-secrets-in-audit-output-v1.md && test -f docs/dev/project-management/prds/done/00043-offer-safe-plugin-cleanup-v1.md
default_model: opus
model_tier_rationale: a security scan whose misses are silent, over several input shapes
---
# The secret scan and the server check report clean for places that they never read

Source: agoge runs of 2026-12-27: findings 4 (high, verified, trudy), 8 (high, verified, trudy), 13 (high, verified, heidi and wendy) of 78 in `docs/dev/project-management/audit-results/agoge-2026-12-27.md`.

## Problem

The config audit looks for secrets in `env` of the settings, in `env` of MCP servers, and in `CLAUDE.md` files. A token in a permission grant, a hook, a server header, address or argument, a rule file or the project's own `CLAUDE.md` passes without a word. In the check of 2026-12-27 a known GitHub token was missed in 11 of 13 places. An approved command that held a token stays in the settings as a grant, so this is a normal place for a leaked key.

A plugin can also declare its MCP servers in its own `.mcp.json` file. The audit reads only `plugin.json`, while the changelog says that plugin servers are audited.

A clean result then gives false confidence.

## Solution

Read each text value of the settings files, each text field of a server entry, and the rule and `CLAUDE.md` files of the user and the project. Read the `.mcp.json` of a plugin as the references audit already does.

## Requirements

### Must have
- Each string value in a settings file is scanned, at any depth, outside the top-level `mcpServers`, which the server check covers. A hit gives `CRITICAL hardcoded <label> in <path>`, for example `env.KEY`, `permissions.allow[3]` or `hooks.SessionStart[0].hooks[0].command`. The fix is "Remove the secret and rotate it; reference an environment variable instead".
- The title of a hit in `env` stays `hardcoded <label> in env.<KEY>`.
- Each string in `command`, `args`, `url`, `headers` and `env` of a server is scanned. A hit gives `CRITICAL MCP server '<name>' has a hardcoded <label> in <field>`, for example `env.KEY`, `headers.Authorization` or `args[2]`.
- These files are scanned line by line, with their line number: `CLAUDE.md` and `rules/**/*.md` of the config folder, `projects/*/CLAUDE.md` as today, and `CLAUDE.md`, `CLAUDE.local.md`, `.claude/CLAUDE.md` and `.claude/rules/**/*.md` of the project. A file that two names reach is scanned once. The check for a downloaded script that is piped into a shell covers the same files. The title names the file: `hardcoded <label> in <file name>`.
- `url` must be a text and `headers` an object; otherwise they are reported as malformed, as `command`, `args` and `env` are today.
- `.mcp.json` in the `active_dir` of a plugin (PRD 00043) is read in both shapes: with an `mcpServers` object, and as a bare object of servers. Its label is the label of the plugin.
- A file that exists and cannot be read is reported, as today. A missing file is silent.
- The finding never holds the token (PRD 00042 masks it).

### Nice to have
- None.

## Implementation

### Module: secret and server checks
- **Location**: `skills/audit-config/scripts/checks_security.py`, `skills/audit-config/scripts/audit_config.py`, `skills/audit-config/scripts/test_checks.py`, `skills/audit-config/scripts/test_checks_secrets_unreadable.py`, `skills/audit-config/scripts/test_secret_places.py`, `CHANGELOG.md`
- **Responsibility**: scan each place that can hold a secret, and each file that can declare a server
- **Exports**: `check_settings_secrets(settings, source)` replaces `check_settings_env`; `check_secrets(config, skipped=None, project_dir=None)`
- New symbols: `active_dir`, `check_settings_secrets`, `test_token_is_found_in_every_settings_place`, `test_token_is_found_in_every_server_field`, `test_token_is_found_in_rules_and_project_files`, `test_plugin_mcp_file_is_audited_in_both_shapes`, `test_clean_settings_give_no_secret_finding`
- **Risk**: more false alarms, for example an example token in a rule file; the line number lets the user judge

### Dependencies
- secret and server checks: No dependencies (foundation)

## Test Strategy

Run a test file with `uv run --with pytest python -m pytest <file> -q`. Build each fake token from two parts, so that no secret scanner reports the repository. The places are parameters of the first three tests: one planted token for each place, and one finding expected.

Evidence of the findings, as the runs recorded it:

```text
Report agoge-2026-12-27.md, finding 4. **Evidence** (verified, confirmed). Four of four fake tokens in grants were printed, with no "hardcoded" finding. New: a hook with `https://u:<TOKEN>@x.invalid/i.sh` gave `hook script not found: https:/u:<TOKEN>@...`. The references audit printed a token from a `Skill(...)` grant. The native-parity part used a stand-in `claude`.

Report agoge-2026-12-27.md, finding 8. **Evidence** (verified, confirmed). 9 of 15 token shapes in settings `env` were missed (OpenAI, Slack, Stripe, AWS temporary, GitLab, npm and others). A known GitHub token was missed in 11 of 13 places.

Report agoge-2026-12-27.md, finding 13. **Evidence** (verified, confirmed). A plugin with `npx -y` and a fake key in `.mcp.json` gave rc 0 and `findings: []`. The same server in `plugin.json` gave 1 CRITICAL and 1 HIGH.
```

## Tasks

### Phase 0: Scan
- [ ] Add `test_token_is_found_in_every_settings_place` and `test_clean_settings_give_no_secret_finding`, watch the first fail, then add `check_settings_secrets`. In `test_checks.py`, change the import and the four `test_settings_env_*` tests to it: they expect the new fix text, a finding for a token in a list or nested object, and a finding for a token outside `env`; the `mcpServers` case stays without a finding. Acceptance: `uv run --with pytest python -m pytest skills/audit-config -q` passes.
- [ ] Add `test_token_is_found_in_every_server_field`, watch it fail, then scan the five fields in `check_mcp` (depends on: previous task). Acceptance: `uv run --with pytest python -m pytest skills/audit-config -q -k server_field` passes.
- [ ] Add `test_token_is_found_in_rules_and_project_files`, watch it fail, then extend the file list of `check_secrets` and pass `project_dir` from `run` (depends on: previous task). Acceptance: `uv run --with pytest python -m pytest skills/audit-config -q -k "rules_and_project or unreadable"` passes.
- [ ] Add `test_plugin_mcp_file_is_audited_in_both_shapes`, watch it fail, then read the file in `_mcp_containers` (depends on: previous task). Acceptance: `uv run --with pytest python -m pytest skills/audit-config skills/audit-references -q` passes.
- [ ] Add to `CHANGELOG.md` under Fixed: "- **audit-config**: hardcoded secrets are now also found in permission grants, hooks, other settings values, MCP server headers, addresses and arguments, rule files and the project's own `CLAUDE.md` files." and "- **audit-config**: MCP servers in a plugin's own `.mcp.json` are now audited." (depends on: previous tasks). Acceptance: `rg -c "hardcoded secrets are now also found in permission grants|in a plugin's own .\.mcp\.json. are now audited" CHANGELOG.md` prints 2.

## Success Criteria

- The checks of all tasks pass, and `dev/bin/release-checks` passes.
