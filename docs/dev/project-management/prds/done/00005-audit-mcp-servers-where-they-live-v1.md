---
critical_on_master: 9675b04693beb646239a610bb3d5d431e57fe350..f3d048bc6f3927d12d680b3dc9a454194010c4da
ledger: deferred/202612241520-deferred.json#9aec9b268740
---
# Audit MCP Servers Where They Actually Live

> Closed 2026-12-27: the user accepted the custody of the commit range above (`autopilot custody resolve --choice accept`). The critical finding of its last review (the audits crashed on Python 3.9) and its other open findings are fixed by PRD 00023. The whole suite passes on Python 3.9 (2820 passed on 2026-12-27).

> Source: evolution assessment 2026-07-08, finding C5 (MED); source locations re-probed live 2026-07-09.
> Target repo: **claude-checkup** plugin (`audit-config` script + `audit-mcp-health` skill).

## Overview

### Problem Statement

> **Custody (cap_critical, batch 202612241520):** R1: checks_security.py:125 and :143 crash the audit on Python 3.9 (isinstance with a PEP 604 union), introduced by rework commit 469c294; see reviews/00005-audit-mcp-servers-where-they-live-v1-review-2.md Commits 9675b04693beb646239a610bb3d5d431e57fe350..f3d048bc6f3927d12d680b3dc9a454194010c4da (21) are live on master. Resolve with autopilot custody resolve.

The scripted MCP risk checks scan a location that is empty in practice, so they are near-dead:

1. **Wrong source**: `check_mcp` (`skills/audit-config/scripts/checks_security.py:33-51`) only ever receives the four settings files `audit_config.py` loads (`:49-58`, fed per-file at `:67`). On the reference machine `settings.json` holds **no** `mcpServers` key at all (verified 2026-07-09). Real definitions live elsewhere: `~/.claude.json` (top-level `mcpServers` plus per-project `projects.<path>.mcpServers`), project `.mcp.json`, and plugin manifests - live example: `plugins/cache/context-mode/context-mode/1.0.162/.claude-plugin/plugin.json` carries an `mcpServers` block. The npx `-y`, `0.0.0.0`, and env-secret checks therefore fire on nothing.
2. **Settings `env` never secret-scanned**: `check_secrets` (`skills/audit-config/scripts/checks_security.py:54-71`) reads only CLAUDE.md files, and `check_mcp` scans only each *server's* `env`. The top-level `env` block of settings.json (a KNOWN_KEY) is never checked against `SECRET_PATTERNS`, though it is a natural place to paste a token.
3. **Skill prose half-wrong**: `audit-mcp-health/SKILL.md` Step 1 (line 12) names `~/.claude/settings.json` as *the* global source. Lines 14-19 already point projects at `.mcp.json` and `projects.<path>.mcpServers` (fixed earlier), but the global step still reads the near-empty file, and plugin-manifest servers are absent everywhere.
4. **Step 3 reads a retired source**: `skills/audit-mcp-health/SKILL.md:41-53` searches the retired instincts directory with the native `Grep` tool (line 46), which this build does not register. No current source records MCP tool calls: `~/.claude/warden-audit.jsonl` holds Bash commands only (verified 2026-12-10: its only `mcp__` hits sit inside Bash command strings). Moved here from PRD 00018 (R2, line 46) on 2026-12-10.

### Target Users
The maintainer running MCP hygiene who needs the risk checks to inspect the servers that actually run, not a config location that stays empty.

### Success Metrics
- The scripted audit enumerates MCP definitions from every real source - the four settings files, `~/.claude.json` (top-level + per-project), the project's `.mcp.json`, and each active plugin version's `.claude-plugin/plugin.json` - and labels findings with their source.
- A hardcoded secret in any settings level's top-level `env` block yields a CRITICAL finding.
- `audit-mcp-health` Step 1 names the same source list; the global step no longer treats settings.json as the only global source.
- `audit-mcp-health` Step 3 reads no retired source and calls no unregistered tool; it reports last-used as "unknown" because no source records MCP tool calls.
- Fixture-backed tests cover one finding per source kind, each red against the old code.

### Non-Goals
- The connector-justification rubric (PRD 00022 owns that and runs after this PRD; this PRD only fixes inputs).
- Auto-removing or editing server configs (consent boundary unchanged).
- Live connectivity checks (Step 2 of the skill already covers the deferred-tool list).
- Promoting the enumerator into `lib/` (single consumer today; extract when a second audit needs it).

## Functional Decomposition

### Capability: Real-source enumeration
Feed the existing risk checks from where servers are defined.

#### Feature: MCP source iterator
- **Description**: Yield `(source_label, servers_dict)` pairs from all known locations.
- **Inputs**: config dir, project dir.
- **Outputs**: pairs for: each of the 4 settings files' `mcpServers`; `~/.claude.json` top-level `mcpServers`; each `projects.<path>.mcpServers` in `~/.claude.json`; project `.mcp.json`; each active plugin version's `.claude-plugin/plugin.json` `mcpServers` (via `lib.plugins.read_installed_plugins` + `enumerate_plugins`, active version only).
- **Behavior**: missing files are silent; an exists-but-unparseable file surfaces (born fail-loud, matching PRD 00003's contract without depending on it). `check_mcp` itself is unchanged - it already takes `(settings_like_dict, source)`.

#### Feature: Settings env secret scan
- **Description**: Run `SECRET_PATTERNS` over each settings level's top-level `env` values.
- **Inputs**: the per-file loop in `audit_config.run()`.
- **Outputs**: CRITICAL `hardcoded {label} in env.{KEY}` findings with the file label.
- **Behavior**: reuses `find_secret`; string values only, same as the MCP-env scan at `skills/audit-config/scripts/checks_security.py:46-50`.

### Capability: Skill input correction
The prose audit reads the same reality.

#### Feature: Step 1 source list
- **Description**: Rewrite `audit-mcp-health` Step 1's global-source instruction.
- **Inputs**: SKILL.md lines 10-23.
- **Outputs**: global sources = `~/.claude.json` (top-level `mcpServers`) and `~/.claude/settings.json`; plugin sources = active plugin manifests; existing project guidance kept.
- **Behavior**: source labels in the report gain "plugin:<name>" alongside "global"/"project".

#### Feature: Step 3 usage source
- **Description**: Replace the Step 3 search of the retired instincts directory with a plain statement that MCP usage is not tracked.
- **Inputs**: SKILL.md Step 3 (lines 41-53).
- **Outputs**: Step 3 says that no telemetry source records MCP tool calls (the warden audit log holds Bash commands only), so "Last Used" is "unknown" for every server and Step 5 skips the never-used category.
- **Behavior**: Step 3 makes no tool call; the Step 4 table keeps its "Last Used" column, filled with "unknown".

## Structural Decomposition

### Repository Structure (claude-checkup repo)

```
skills/
├── audit-config/scripts/
│   ├── checks_security.py    # iter_mcp_sources() + env-block secret scan helper
│   ├── audit_config.py       # feed check_mcp from iter_mcp_sources; call env scan
│   └── test_checks.py        # per-source fixtures + env-secret tests
└── audit-mcp-health/
    └── SKILL.md              # Step 1 source list corrected; plugin manifests added; Step 3 usage source
```

### Module: checks_security
- **Maps to capability**: Real-source enumeration.
- **Responsibility**: Know where MCP servers are defined; scan env blocks with the shared secret patterns.
- **Exports**: `check_mcp` (unchanged), `iter_mcp_sources(config, project_dir)`, `check_settings_env(settings, source)`.
- New symbols: `iter_mcp_sources`, `check_settings_env`

## Dependency Graph

### Foundation Layer (Phase 0)
- **iter_mcp_sources + env scan**: Depends only on existing `lib.plugins` helpers.

### Core Layer (Phase 1)
- **wiring + skill prose**: Depends on [Phase 0] for the source list the SKILL.md must mirror.

## Implementation Phases

### Phase 0: Enumerate and scan
**Goal**: The risk checks see every real server definition.

**Tasks**:
- [ ] Add `iter_mcp_sources(config, project_dir)` to `checks_security.py` covering settings files, `~/.claude.json` top-level and per-project, project `.mcp.json`, and active plugin `.claude-plugin/plugin.json` manifests (no deps). Acceptance: fixture tree with one server per source -> each appears once with the right label; unparseable existing source surfaces; tests red on old code (which finds only the settings-file server).
- [ ] Add `check_settings_env(settings, source)` scanning top-level `env` string values with `find_secret` (no deps). Acceptance: a `ghp_...` value in fixture settings env -> CRITICAL finding naming `env.<KEY>` and the file; red on old code.

**Exit Criteria**: New helpers tested in isolation; existing `check_mcp` untouched and green.

### Phase 1: Wire and align
**Goal**: The script and the skill both consume the real sources.

**Tasks**:
- [ ] In `audit_config.run()`, replace the per-settings-file `check_mcp` call with iteration over `iter_mcp_sources`, and call `check_settings_env` in the per-file loop (depends on: Phase 0). Acceptance: end-to-end run over a fixture config dir reports an npx `-y` server defined only in a plugin manifest; suite green.
- [ ] Rewrite `audit-mcp-health/SKILL.md` Step 1: global = `~/.claude.json` + settings.json, add active plugin manifests, keep the project guidance and the `$CLAUDE_CONFIG_DIR` note (depends on: Phase 0 source list). Acceptance: Step 1 names all five source kinds; the source column values include plugin servers.
- [ ] Rewrite `skills/audit-mcp-health/SKILL.md` Step 3 as "Feature: Step 3 usage source" states (no deps). Acceptance: `rg -n "instincts|Grep" skills/audit-mcp-health/SKILL.md` prints nothing; `rg -n "not tracked" skills/audit-mcp-health/SKILL.md` prints the Step 3 line.

**Exit Criteria**: `audit config` on the reference machine reports on the plugin-manifest server (context-mode) instead of nothing; SKILL.md and script agree on sources.

## Test Strategy

### Critical Scenarios (pytest fixtures)
- **Plugin-manifest server**: npx `-y` server in an active version's `.claude-plugin/plugin.json` -> HIGH, source `plugin:context-mode`-style label; a stale (non-active) version's manifest is ignored.
- **~/.claude.json servers**: `0.0.0.0` in a top-level server and a per-project server -> HIGH each, correct labels.
- **.mcp.json server**: secret in a server's `env` -> CRITICAL (existing rule, new source).
- **Settings env block**: Bearer token in top-level `env` -> CRITICAL.
- **Empty world**: no sources anywhere -> zero MCP findings, no crash.
- **Fail-first**: source-enumeration tests observed red against the old settings-only path.

## Risks

- **`~/.claude.json` is large and harness-owned**: schema may shift under us. Mitigation: read only the two `mcpServers` shapes, tolerate absence, and surface (not swallow) parse failures.
- **SKILL.md churn against 00022**: PRD 00022 edits the same SKILL.md (rubric). Mitigation: 00022 runs after this PRD; this PRD touches Step 1 and Step 3, 00022 touches the report/rubric steps.
- **Settings.json-can't-hold-mcpServers uncertainty**: the assessment flagged this claim UNVERIFIED, so settings files stay in the source list (harmless if always empty) rather than being dropped.
