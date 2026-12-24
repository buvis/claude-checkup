# Design: audit MCP servers where they live

## Architecture fit

Work stays in the `audit-config` script layer (`skills/audit-config/scripts/`) and the `audit-mcp-health` skill prose. `lib/plugins.py` supplies plugin enumeration and is not changed. `lib/findings.Finding` stays the only output type. The report shape is unchanged: only more findings, with new `file` labels.

## Module placement

All edits, no new files.

- `skills/audit-config/scripts/checks_security.py`: add `iter_mcp_sources`, `check_settings_env`, private readers.
- `skills/audit-config/scripts/audit_config.py`: wire both in `run()`.
- `skills/audit-config/scripts/test_checks.py` and `test_audit_config.py`: fixtures.
- `skills/audit-mcp-health/SKILL.md`: Steps 1 and 3, plus the Step 4 sample rows.
- `CHANGELOG.md`: `[Unreleased]` entry.

## Interfaces & contracts

```python
def iter_mcp_sources(config: Path, project_dir: Path, problems: list[Finding]) -> Iterator[tuple[str, dict]]
def check_settings_env(settings: dict, source: str) -> list[Finding]
def check_mcp(settings: dict, source: str) -> list[Finding]  # unchanged
```

`iter_mcp_sources` yields `(source_label, servers_dict)` only for non-empty dicts, in this order:

| source | file | label |
|---|---|---|
| global settings | `config/settings.json` | `global settings.json` |
| global local | `config/settings.local.json` | `global settings.local.json` |
| project settings | `project_dir/.claude/settings.json` | `project .claude/settings.json` |
| project local | `project_dir/.claude/settings.local.json` | `project .claude/settings.local.json` |
| user file, top level | `.claude.json` | `.claude.json` |
| user file, per project (sorted by path) | `.claude.json` | `.claude.json projects[<path>]` |
| project MCP file | `project_dir/.mcp.json` | `project .mcp.json` |
| active plugin manifest | `<cache_dir>/<active_version>/.claude-plugin/plugin.json` | `plugin:<name>@<marketplace>` |

- Location of `.claude.json`: `Path.home() / ".claude.json"` when `config == Path.home() / ".claude"`, else `config / ".claude.json"` (where Claude Code keeps it under `CLAUDE_CONFIG_DIR`). It never reads the real home for a fixture config.
- Plugins: `enumerate_plugins(config / "plugins" / "cache", read_installed_plugins(config))`; read only `info.cache_dir / info.active_version / ".claude-plugin" / "plugin.json"`, and skip `active_version is None`.
- A missing file is silent (`FileNotFoundError`, `NotADirectoryError`).
- An existing file that cannot be read, decoded or parsed, or whose top level is not an object, appends to `problems`: `Finding("HIGH", "audit input unparseable; results incomplete", "Repair the file, then re-run the audit", str(path), audit="config")`. This is PRD 00003's wording. `OSError`, `UnicodeDecodeError`, `json.JSONDecodeError` are all caught. Each path is reported once.
- `config/plugins/installed_plugins.json` goes through the same reader before `read_installed_plugins`, so a broken manifest is reported and not silently empty. `read_installed_plugins` raises on invalid UTF-8 (`UnicodeDecodeError`) and on a non-object `plugins` value (`AttributeError`), so it is called only when the pre-read succeeded and `data.get("plugins", {})` is a dict; otherwise the same HIGH finding is appended (once) and the plugin source is skipped.
- `audit_config._load` runs first over the settings files and catches only `OSError` and `JSONDecodeError`, so invalid UTF-8 crashes `run()` today. Add `UnicodeDecodeError` to its `except` clause; the iterator then reports the file.
- A non-object `projects` value or `projects[<path>]` entry in `.claude.json` is skipped silently (it holds no server definitions).
- A present, non-null `mcpServers` that is not an object (a plugin manifest may give a path string or a list) appends `Finding("INFO", "mcpServers is not an inline object; not scanned", "Check the referenced servers by hand", <label>, audit="config")` and yields nothing. It must never reach `check_mcp`, which calls `.items()`.
- `problems` is a required argument (the PRD names two arguments): a default would let a caller drop errors silently.

`check_settings_env`: for each `(key, val)` of `settings.get("env")` when it is a dict, and `val` is a str, `label = find_secret(val)`; on a hit, `Finding("CRITICAL", f"hardcoded {label} in env.{key}", "Reference an environment variable instead", source, audit="config")`. The secret value never appears in the finding.

`audit_config.run()`:

```python
for label, settings, raw in per_file:
    ...
    findings += check_settings_env(settings, label)   # replaces the check_mcp call
problems: list[Finding] = []
for label, servers in iter_mcp_sources(config, project_dir, problems):
    findings += check_mcp({"mcpServers": servers}, label)
findings += problems
```

`SKILL.md` Step 1 names the five source kinds: the four settings files, `~/.claude.json` top-level `mcpServers`, `~/.claude.json` `projects.<path>.mcpServers`, the project `.mcp.json`, and each active plugin version's `.claude-plugin/plugin.json`. Source column values: `global`, `project` (with path), `plugin:<name>`. Keep the `$CLAUDE_CONFIG_DIR` note.

`SKILL.md` Step 3: states that MCP usage is not tracked (no source records MCP tool calls; the warden audit log holds Bash commands only), "Last Used" is `unknown` for every server, Step 5 skips the never-used category. No tool call. The text must not contain `instincts` or `Grep`, and must contain `not tracked`. Step 4 sample rows show `unknown`.

## Data flow

`run()` loads the four settings files as before for the permission, hook, env and cross-level checks. `iter_mcp_sources` independently reads every MCP source and yields server dicts; each goes to `check_mcp` with its label. Read problems join the findings, then `sort_findings` orders everything.

## Reuse inventory

- `lib/plugins.read_installed_plugins(config)` and `enumerate_plugins(cache_dir, installed)`: active version and cache dir per plugin.
- `checks_security.check_mcp` and `find_secret`: used unchanged.
- `lib/findings.Finding`: output type.
- `audit_config._load`: not reused; it swallows parse errors and returns `{}`.
- Source-reading helper: nothing found, greps tried: `mcp|unreadable|unparseable|def _load|\.mcp\.json` over `lib` and `skills`.

## Alternatives considered

1. Smallest diff: keep the per-file `check_mcp` call and add a few extra `_load` calls in `run()`. Rejected: broken files stay silent, and the source list is buried in the orchestrator.
2. Chosen: one iterator in `checks_security.py` with a `problems` sink. The extra size buys one place that knows the sources and loud failures.
3. An enumerator in `lib/`. Rejected: PRD non-goal, single consumer.

## Risks & edge cases

- Likely next changes: plugin-root `.mcp.json` and path-string `mcpServers` in manifests (both real Claude Code forms the PRD does not list; the INFO finding marks the second); `audit-mcp-health` getting a script that reuses the iterator (move to `lib/` then); PRD 00003 changing settings loading, which must not double-report the same path.
- A broken settings file now yields one HIGH from the iterator; before, it was silent.
- `CLAUDE_CONFIG_DIR` set explicitly to `~/.claude` reads `~/.claude.json`, while Claude Code would use the file inside the dir. Accepted.
- A server entry with a non-string `command` can still crash the unchanged `check_mcp`; more sources reach it now. Out of scope (PRD keeps it unchanged).
- On the reference machine no cached plugin currently declares `mcpServers` (checked 2026-12-24), so the PRD's context-mode exit criterion can only be shown with a fixture.

## Test strategy outline

- One fixture tree with one server per source: each label appears once. A stale plugin version is ignored.
- npx `-y` in an active plugin manifest is HIGH; `0.0.0.0` in top-level and per-project `.claude.json` is HIGH each; a secret in `.mcp.json` server env is CRITICAL.
- Settings `env` with `ghp_...` and Bearer values is CRITICAL naming `env.<KEY>`; a non-dict `env` is silent.
- Unparseable `.mcp.json` and `installed_plugins.json` each give one HIGH; string `mcpServers` gives INFO and no crash.
- Empty world: no MCP findings.
- `HOME` is monkeypatched for the default-dir `.claude.json` branch.
- Fail-first: `run()`-level tests, one each for `.claude.json` top level, `.claude.json` per project, `.mcp.json`, plugin manifest and settings `env`, are all run against the old code and seen to fail before the implementation. The settings-file `mcpServers` source cannot be red (old code already scans it); it gets a regression test only.
- Invalid UTF-8 in a settings file and in `installed_plugins.json`, and `{"plugins": []}`, each give one HIGH and no crash.

## Review log

- non-blocker: `checks_settings._duplicate_mcp` can raise on string-valued `mcpServers` in settings files.
- non-blocker: a list-valued server `env` also crashes the unchanged `check_mcp`, wider than the Risks text says.
- non-blocker: Bearer tokens in server `headers` are not scanned (`check_mcp` is unchanged by the PRD); follow-up candidate.
- non-blocker: `read_installed_plugins` keeps only the first install record per plugin, so other installed versions are not scanned.
- non-blocker: the `$CLAUDE_CONFIG_DIR` note in Step 1 must say `$CLAUDE_CONFIG_DIR/.claude.json` for the user file.
- non-blocker: "last-used" wording in the audit-mcp-health frontmatter, Step 5 closing line and README, and "settings files only" wording in audit-config docs, goes stale.
- non-blocker: the "drop -y" fix text does not suit plugin manifests.
- question: behaviour for malformed `projects` (now stated: skipped).
dispatch 1 (claude): cardinal-sin 0, blocker 2, non-blocker 7, question 1
- non-blocker: install records that are not objects, or have a non-string `version`, still crash `enumerate_plugins` or the path join.
- non-blocker: audit-mcp-health Step 2 matches `mcp__<server>__*`; plugin server tools may carry a different prefix (unverified) and read as Disconnected.
- non-blocker: audit-mcp-health Step 5 high-tool-count rule still says "with low or no usage".
- non-blocker: Step 1 gives no way to read the large `~/.claude.json`; extracting server names with `jq` also keeps env secrets out of context.
- non-blocker: disabled plugins (`enabledPlugins` false) are scanned as active.
- question: whether plugin servers count in the duplicate-name finding.
dispatch 2: codex unavailable, Claude fallback
dispatch 2 (claude-fallback): cardinal-sin 0, blocker 0, non-blocker 5, question 1
