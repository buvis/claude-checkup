# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- **audit-tombstones**: `--manifest` prints the survivors as a fix manifest (JSON) in place of the report, so that fix-findings can move the clear ones to the trash folder and list the rest to apply by hand; a check that could not finish is named on stderr.
- **fix-findings**: `--undo <run id>` moves the items of one run from the trash folder back to where they were, and reports each item that it cannot restore.
- **fix-findings**: a documented fix manifest format (`reference/fix-manifest-schema.md`) lists the fixes of an audit as typed actions; a manifest with an unknown action is rejected as a whole.
- **audit-authoring**: a new check script reports paths a personal or active plugin skill names in its code but that do not exist, and a `CHANGELOG.md` kept inside a skill folder. It reads paths that start with `scripts/`, `references/`, `reference/`, `assets/` or a placeholder; other ways to write a path are not checked.
- **audit-authoring**: the check script also reports a skill script that the skill runs by path but that is not executable. For a personal skill it gives the `chmod +x` command that fixes it; for a plugin skill it points to the plugin's source repo.
- **audit-authoring**: the check script also reports a `bash` or `sh` instruction in a skill that runs a command your settings or the aegis plugin deny; a deny list it cannot read is noted. It looks at only the first word of each command, not inside loops, conditions or `$(...)`.
- **audit-authoring**: run the check script on a config folder to get one JSON report of all its findings, including a skill listing that is longer than its budget in Claude Code (`skillListingBudgetFraction`, 1% of the context window when it is not set); skill listing fields or a plugin manifest it cannot read are noted.
- **audit-prefix**: measure the boot prefix of a fresh session against a token budget and get warned when it grows; a first run only records the baseline.
- **audit-mcp-health**: each configured MCP server now gets a keep, replace or drop recommendation with the failing prong, a substitute and a reason; nothing is removed.
- **audits**: cleanups you approve now disable items or move them to a dated trash folder instead of deleting them, back up settings files before an edit, and log each action with its undo command.
- **audit-filesystem**: stale plugin versions, orphaned plugin caches, orphan project configs and stale memories are now offered as restorable moves instead of deletions.
- **audit-config**: an approved settings fix now backs up the settings file first, logs the edit in the undo journal, and tells you to rotate a removed secret that the backup still holds.
- **audit-spend**: see where tokens went over the last 14 days (cost shares by token class, boot context, model mix, top sessions, projects), with findings for prefix, session and tier drift; input it cannot read is reported.
- **audit-claude-config**: the full audit now also runs audit-spend.
- **audit-frictions**: see which tool errors and hook blocks recur over the last 30 days, per project and with whole messages, with findings for hook-blocked commands, contended files and edits before a read; input it cannot read is reported, and a run that can open no transcript fails and says why.
- **audit-claude-config**: the full audit now also runs audit-frictions.
- **audit-native-parity**: see which of your own hooks, wrappers and workflows have a native Claude Code twin, each with a verdict and a keep, stop-extending or fold recommendation; unregistered ones are listed as unclassified, and nothing is changed. It downloads the public settings list, so it needs a network connection.
- **audit-claude-config**: the full audit now also runs audit-native-parity.
- **audit-tombstones**: see which components you retired are still on disk or still registered in Claude Code settings, oldest retirement first, each with its age and successor; a check that could not finish is reported, and nothing is changed.
- **audit-claude-config**: the full audit now also runs audit-tombstones.
- **audit-references**: see which hook scripts, MCP matchers, `Skill()` permissions, enabled plugins and skill dependencies in your Claude Code config point at something that no longer exists; a pointer it cannot check is listed as "could not verify", and nothing is changed.
- **fix-findings**: `fix_findings.py --plan <manifest>` shows which hook files and skills of a fix manifest can move to the trash folder, and lists every other action under "apply by hand" with its reason; nothing is changed.
- **fix-findings**: `fix_findings.py --apply <manifest>` moves the clear hook files and skills of a fix manifest to the dated trash folder and logs each move with its undo command; every other action is listed under "apply by hand", and a failed step stops the run and shows what did not run.
- **fix-findings**: new skill that gets a fix manifest, shows the plan, applies it only after you agree, and undoes a run on request.

### Changed

- **audit-authoring**: the non-executable check flags only scripts that a skill runs by path, and `README.md` is exempt.
- **audits**: the full audit now saves its report to `docs/dev/project-management/audit-results/` in the current project instead of `dev/local/audit-results/`, and audit-spend and audit-frictions save a report there too. A report can hold private text: read it before you commit it.
- **install**: installs from this repo's own marketplace no longer carry tests and dev files.
- **audits**: Python 3.9, the stock macOS `python3`, is now the stated minimum.

### Fixed

- **audit-config**: hooks are now checked when their script path is quoted, uses `$HOME`, `$CLAUDE_PROJECT_DIR` or `$CLAUDE_CONFIG_DIR`, stands in a separate `args` list or is started through `bash -c`, and a download that runs code directly in the settings is reported; working hooks are no longer called "not found".
- **audit-config**: a hook that starts a folder or `/dev/stdin` is no longer called "not found", a malformed hook entry no longer stops the audit, and the suggested `chmod +x` command now quotes the script path.
- **audit-references**: a hook under `~/.claude` that exists is no longer called dangling when `CLAUDE_CONFIG_DIR` points to another folder.
- **audits**: skills now cite the shared conventions file by its plugin-root path, so it is found from any working directory.
- **audit-authoring**: skill discovery now uses `rg --files` commands that run when the build registers no Glob tool, and honors `CLAUDE_CONFIG_DIR`.
- **audit-sessions**: the rule-addition advice now points at the user-global instructions file (`AGENTS.md` when `CLAUDE.md` imports it) instead of always `CLAUDE.md`.
- **audit-config**: a settings or MCP file that is a pipe or another special file is now reported as unreadable instead of hanging the audit.
- **audit-filesystem**: the fix for an orphan project config is now a move into `projects-archive/` or the dated trash folder instead of `rm -rf`.
- **audit-filesystem**: memories are now flagged when they cite a missing path, with the citing line quoted; age alone is INFO at most and only in active projects. Elided paths ending in `...` are skipped.
- **audit-filesystem**: an active project with a stale `sessions-index.json` is no longer reported dormant.
- **audit-context**: an inaccessible or non-regular global `CLAUDE.md` is now listed in `skipped` instead of crashing or blocking the audit.
- **audit-context**: the percentage now uses the window of the model that you use (400K for current models, 200K or 1M for older ones), taken from `ANTHROPIC_MODEL`, the project settings or your settings, instead of always 200K; the report says where the window came from, and `--context-window` still overrides it.
- **audit-context**: a start above 50,000 tokens is now a warning, as in audit-prefix and audit-spend, and the full audit no longer says "Setup is clean" then.
- **audit-context**: rules, whole-line `@` imports of the global `CLAUDE.md` and the newest session's SessionStart hook output now count as always loaded; one that cannot be read is listed in `skipped`.
- **audit-config**: a hook script whose metadata cannot be read is now reported as unreadable and listed in `scanned.skipped` instead of crashing the audit or being called missing.
- **audit-config**: an allow list is no longer reported as having no deny list when another global or project settings file defines one.
- **audit-config**: unused permission grants are now judged from the warden audit log, so used Bash grants are no longer reported as unused, other tools' grants are reported as "usage not tracked", and no grant is called unused when the log records no allowed commands.
- **audit-config**: permission grants the classifier cannot grade are now reported as INFO for manual review instead of being silently dropped, bare `Bash`/`Write`/`Edit`/`Read`/`WebFetch` grants are graded like their `(*)` forms, and `rm`, `dd` and `shred` grants are graded HIGH.
- **audit-config**: current Claude Code settings keys such as `statusLine`, `autoMode` and `fastMode` are no longer reported as unknown, and unknown keys are now INFO instead of MEDIUM.
- **audit-config**: a grant finding now points at the line in the allow list, not at a hook matcher with the same name higher in the file.
- **audit-config**: MCP servers in `.claude.json`, project `.mcp.json` and active plugin manifests are now audited, hardcoded secrets in settings `env` are reported, and a non-UTF-8 config file no longer crashes the audit.
- **audit-config**: a wrongly typed MCP server field, or a wrong value inside a plugin install record, is now reported as incomplete results instead of crashing the audit or being skipped silently.
- **audit-config**: a settings file that cannot be loaded (huge integer, deep nesting) or a non-object `mcpServers` value no longer crashes the audit.
- **audit-config**: an MCP server entry that is not an object is now reported as HIGH instead of being skipped silently.
- **audit-config**: a settings file that exists but cannot be read or parsed is now listed in `scanned.skipped` with the reason, next to its HIGH finding.
- **audit-config**: a hook script that exists but cannot be read is now reported as HIGH and listed in `scanned.skipped` instead of being skipped silently.
- **audit-config**: a `CLAUDE.md` that exists but cannot be read is now reported as an incomplete secrets scan and listed in `scanned.skipped` instead of being skipped silently.
- **audit-mcp-health**: servers that this session cannot load (another project's servers, plugins not enabled here) now show as "Not loadable here" and are no longer reported as disconnected or suggested for removal as unused.
- **audit-mcp-health**: servers from `.claude.json`, settings files, project `.mcp.json` and active plugin manifests are now gathered, with plugin servers shown as `plugin:<name>`.
- **audit-mcp-health**: no longer searches a retired usage source; "Last Used" is reported as `unknown` and no server is flagged as never used, because MCP tool calls are not tracked.
- **audit-mcp-health**: servers configured for any project are now listed with their project path, and working plugin servers are no longer reported as disconnected.
- **audit-sessions**: plugin skills are now inventoried from the plugin cache (so `never_invoked` and `skill_unused` can grow sharply, which is not a regression), and `CLAUDE_CONFIG_DIR` is honored.
- **audit-sessions**: session files that exist but cannot be read or parsed are now counted in `scanned.sessions_unparseable`, with up to 10 paths listed in one INFO finding, instead of being skipped silently.
- **audit-sessions**: findings for `grep`/`ag` and `find` in Bash now recommend `rg` and `rg --files` instead of the Grep and Glob tools.
- **audit-context**: a memory, skill, agent or command file that exists but cannot be read is now listed in `skipped` instead of being counted as 0 tokens.
- **audit-claude-config**: the full audit no longer says "Setup is clean" when a HIGH finding exists or an input could not be read, and names the unread inputs.
- **audit-filesystem**: an unreadable plugin manifest no longer marks every plugin cache as orphaned and suggests deleting it.
- **audit-authoring**: the skill validator no longer needs PyYAML, and frontmatter too complex for its built-in parser is reported as a warning.
- **audit-authoring**: the skill validator now reports a `SKILL.md` it cannot read as UTF-8 as an error instead of crashing, and reads it as UTF-8 under any locale.
- **audit-authoring**: one frontmatter value the skill validator cannot read (wrapped text, escaped quotes, quoted brackets) no longer hides problems in the other fields, and a stray line between fields is now an error.
- **audit-authoring**: the skill validator now reports a skill directory it may not search, or a missing shared `lib/`, with a clear message instead of a traceback.
- **audit-authoring**: one unreadable frontmatter value, such as an unclosed quote or bracket, no longer hides the other fields from the skill validator.
- **audit-authoring**: a frontmatter line such as `name:x` (no space after the colon) is now an error; the other fields are checked after you correct it.
- **audit-authoring**: the skill validator no longer warns about a TODO placeholder when the TODO is in inline code or in a closed code fence of `SKILL.md`.
- **audit-authoring**: a tab in a frontmatter value no longer makes the skill validator skip every field check.
- **audit-authoring**: a closing bracket or quote at the start of a line, a line that holds only a tab, or a comment after a tab no longer makes the skill validator skip every field check, and stray text starting with a character such as `.` or `<` is now an error.
- **audit-authoring**: the skill validator now warns about a `scripts/`, `references/` or `assets/` directory it cannot list instead of crashing.
- **audit-authoring**: a link into a directory the skill validator may not read no longer crashes it or counts as a broken reference; it is now a warning.

## [0.2.2] - 2026-08-29

### Fixed

- **audit-sessions**: SDK-driven prompts (`promptSource: "sdk"`) are no longer counted as user prompts, so the generated persona prompts that open every autopilot reviewer and implementor session stop inflating repeated-prompt, skill-negative and rule-violation findings. Measured over 406 transcripts: 170 of 416 surviving prompts were machine-written, a 41% over-count.
- **audit-claude-config**: the description now leads with "runs EVERY audit at once into one merged report" and points at `audit-config` for settings.json alone, so the two skills stop competing over near-identical trigger phrases ("audit config" vs "audit claude config").

## [0.2.1] - 2026-07-05

### Fixed

- **audit-sessions**: harness-injected messages (`<task-notification>`, `<command-message>`, `[Request interrupted by user...]`) are no longer treated as user prompts, so autopilot task notifications after a Skill call stop producing bogus skill-negative findings and repeated-prompt clusters.
- **audit-sessions**: drop the duplicate `negative_followup` block from the session report's `skill_usage`; the same skill-negative facts already appear in `findings`.
- **audit-sessions**: the bash-pipe rule no longer flags a space-padded pipe inside a quoted regex (e.g. `rg 'foo | bar' file`), including escaped quotes (e.g. `rg "foo \" | bar" file`); real pipes between heterogeneous commands are still reported.
- **audit-sessions**: `token_heavy_session` and `compaction_early` findings now carry a concrete `evidence` anchor matching the standard `session`/`line`/`snippet` shape every other detector emits, plus the triggering metric, instead of an empty list.
- **audit-config**: sensitive-path grants are matched at a path boundary, so a directory whose name merely starts with a sensitive prefix (e.g. `Read(~/.sshconfig-backup)`) is no longer graded HIGH, while real files under a sensitive dir and Bash grants embedding one (e.g. `Bash(cat ~/.ssh/id_rsa:*)`) stay HIGH.
- **audit-context**: a SKILL.md that opens a `---` frontmatter fence but never closes it now counts its words toward always-loaded overhead instead of silently reporting zero.
- **audit-authoring**: rule findings now carry a consistent severity across all five categories (Contradictions, Redundancy, Shadowing, Staleness, CLAUDE.md-overlap), not just Contradictions.
- **audit-filesystem**: routes again from the secondary trigger phrases "clean plugin cache" and "memory cleanup" (dropped in the v0.2 merge), within the 250-char description budget.

## [0.2.0] - 2026-06-09

### Added

- **audit-config**: one scripted audit of settings.json covering permission risk, hook health (all event types; existence, executability, suppression, injection, performance), cross-level settings conflicts, hardcoded secrets, and risky MCP servers. Merges the old `audit-security`, `audit-permissions`, `audit-hooks`, and `audit-settings`.
- **audit-filesystem**: one scripted audit of `~/.claude` hygiene covering plugin-cache staleness/orphans/reclaimable disk, orphaned and dormant project configs, and MEMORY.md index/staleness. Merges the old `audit-plugins`, `audit-project-orphans`, and `audit-memory`.
- **audit-authoring**: skill structural validation plus model-led skill-quality, duplicate-name, and rule conflict/redundancy/shadowing/staleness checks. Merges the old `audit-skills` and `audit-rules`.

### Removed

- **audit-security, audit-permissions, audit-hooks, audit-settings**: merged into `audit-config`. Their `/audit-*` commands no longer resolve; the trigger phrases (e.g. "audit security", "audit hooks") now route to `audit-config`.
- **audit-plugins, audit-project-orphans, audit-memory**: merged into `audit-filesystem`.
- **audit-skills, audit-rules**: merged into `audit-authoring`. The false-positive-prone skill-quality heuristics (paragraph-duplication, guardrail-keyword, pairwise description similarity) were dropped.

### Changed

- **audit-context**: now backed by `audit_context.py` so token counts are reproducible (the model no longer hand-counts across hundreds of files). Excludes settings.json (not loaded into context) and takes `--context-window` instead of hardcoding 1M.
- **audit-claude-config**: slimmed to a 6-audit registry with `full`/`fast` modes, a single markdown-table dashboard, and an `Issue`/`Fix` remediation block. Dropped the security/health/efficiency argument matrix and the unreliable diff-against-previous-report step. `/doctor` and warden run only when present; fixed the reference to the nonexistent `warden:audit` (now `warden:review-decisions`).
- **claude-checkup**: deterministic logic (config-dir resolution, the lossy project-dir decoder, JSONL reading, token heuristic, finding model, plugin-cache enumeration) moved into a shared `lib/`.

### Fixed

- **audit-filesystem**: a project dir whose source path cannot be verified is reported as INFO and never given an `rm -rf` target (previously a mis-decoded path could be suggested for deletion). Memory type parsing tolerates `metadata.type` nesting, ending a false "no type" flood. Disk sizing is portable (no BSD-only `stat`/`du`).
- **audit-config**: every finding now carries a resolved `file:line` (no more `settings.json:None`); `Bash(*:*)`/`Bash(sudo …)` are detected; Bearer/Google secrets are flagged in `mcpServers.env`, not just CLAUDE.md; all hook event types are scanned (`UserPromptSubmit`/`PreCompact` no longer skipped); and when usage telemetry is absent, "unused" is downgraded to an INFO note instead of a removal recommendation. Honours `CLAUDE_CONFIG_DIR`; reads project settings from the working dir's `.claude/`, not the empty `~/.claude/projects/*/settings.json` path.

## [0.1.2] - 2026-05-17

### Fixed

- **audit-sessions**: the `Bash(grep)` rule-violation check no longer flags `rg`. `rg` is permitted by the aegis tools policy, so flagging it produced ~1800 false-positive violations per audit.

### Changed

- **claude-checkup**: renamed plugin from `audit-suite` to `claude-checkup`. Install command is now `/plugin install claude-checkup@buvis-plugins`; the old `audit-suite` name no longer resolves. Skill names (`audit-security`, `audit-skills`, ...) and the orchestrator command (`/audit-claude-config`) are unchanged.

## [0.1.1] - 2026-05-11

### Changed

- Helper-script paths in `audit-security`, `audit-sessions`, and `audit-skills` now use `${CLAUDE_SKILL_DIR}` (the env var Claude Code exports into the Bash tool for plugin skills) instead of hardcoded `~/.claude/skills/...` paths. Required so the scripts resolve when running from the plugin install rather than the personal skills directory.

### Added

- Bundled `validate_skill.py` inside `audit-skills/scripts/` (snapshot of the validator from the `create-skill` skill) so the audit is self-contained and does not depend on `create-skill` being installed locally.

## [0.1.0] - 2026-05-10

### Added

- Initial release with 13 audit skills:
  - `audit-claude-config` — orchestrator that runs every audit and produces a unified dashboard plus prioritized remediation plan
  - `audit-security` — hardcoded secrets, loose permissions, hook injection, risky MCP servers
  - `audit-permissions` — permission sprawl, unused grants, escalations
  - `audit-hooks` — hook health, existence, executability, silent failures, performance
  - `audit-settings` — settings conflicts across global/project/local scopes
  - `audit-mcp-health` — MCP server reachability, freshness, last-used tracking
  - `audit-plugins` — plugin freshness, stale cached versions, disk reclamation
  - `audit-memory` — memory index consistency, orphan and missing entries
  - `audit-skills` — skill structural validation, frontmatter, trigger patterns
  - `audit-rules` — rule conflicts, shadowing, redundancies, staleness
  - `audit-context` — per-component token overhead, cache classification
  - `audit-sessions` — session transcript analysis, anomalies, unused skills
  - `audit-project-orphans` — stale project configs in `~/.claude/projects/`
- Python helper scripts with full pytest coverage for `audit-security` (17 tests) and `audit-sessions` (26 tests).
