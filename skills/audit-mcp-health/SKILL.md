---
name: audit-mcp-health
description: Use when auditing MCP servers or cleaning up stale ones. Cross-references configured servers vs live tools, flags disconnected servers. Triggers on "audit mcp", "mcp health", "check mcp servers", "stale mcp", "mcp cleanup".
---

# Audit MCP Server Health

Cross-reference configured MCP servers against the live deferred tool list. Detect disconnected or bloated servers. Report with actionable findings.

## Step 1: Gather configured servers

Collect the `mcpServers` entries from all five source kinds. Each key is a server name. Skip any that do not exist.

1. The four settings files: `~/.claude/settings.json`, `~/.claude/settings.local.json`, and the working directory's `.claude/settings.json` and `.claude/settings.local.json`.
2. `~/.claude.json`, top-level `mcpServers`.
3. `~/.claude.json`, `projects.<path>.mcpServers`.
4. The project `.mcp.json`.
5. `.claude-plugin/plugin.json` of each active plugin version. Active versions are listed in `~/.claude/plugins/installed_plugins.json`.

`~/.claude.json` is large and can hold secrets. Do not read the whole file. Extract only the server names:

```
jq '.mcpServers // {} | keys' ~/.claude.json
jq -c '.projects // {} | to_entries[] | {path: .key, servers: (.value.mcpServers // {} | keys)} | select(.servers != [])' ~/.claude.json
```

Note: `~/.claude/projects/*/` holds session transcripts, **not** settings -- do not look there.
(Use `$CLAUDE_CONFIG_DIR` in place of `~/.claude` when it is set. The user file is then
`$CLAUDE_CONFIG_DIR/.claude.json`, not `~/.claude.json`.) Record for each server:
- Server name (the JSON key)
- Source: "global" (user settings files or top-level `~/.claude.json`), "project" with project path (project settings files, `.mcp.json`, or `projects.<path>`), or "plugin:<name>" (plugin manifest)

If a server name appears in both global and a project config, flag it as a duplicate in findings.

## Step 2: Count live tools from deferred tool list

The system prompt contains deferred tool entries. MCP tools use the prefix `mcp__<normalized_server>__<tool_name>`.

Server name normalization in the prefix: spaces become underscores, special characters are normalized. The prefix also includes the MCP hub name (e.g., `claude_ai_` for Claude.ai-hosted servers, `serena` for local servers). Examples:
- "Cloudflare Developer Platform" in settings -> `mcp__claude_ai_Cloudflare_Developer_Platform__*`
- "Google Calendar" in settings -> `mcp__claude_ai_Google_Calendar__*`
- "serena" in settings -> `mcp__serena__*`
- "youtube_transcript" in settings -> `mcp__youtube_transcript__*`

Plugin servers (source "plugin:<name>") use `mcp__plugin_<plugin>_<server>__*` instead. Match them by that prefix, not by the server name alone.

For each configured server, search the deferred tool list for matching `mcp__*` tool names. Use ToolSearch to query for each server's tools if needed.

Record per server:
- Tool count (number of matching deferred tool entries)
- Connection status: "Connected" if tool_count > 0, "Disconnected" if 0

## Step 3: Mark usage as unknown

MCP usage is not tracked: no source records MCP tool calls (the warden audit log holds Bash commands only). Record "Last Used" as `unknown` for every server and skip the never-used category in Step 5. Absence of telemetry is not evidence that a server is unused.

## Step 4: Produce the report

Print the table:

```
MCP SERVER HEALTH AUDIT
=======================

Server                   Source    Tools   Status        Last Used
----------------------------------------------------------------------
Cloudflare               global      25   Connected     unknown
Gmail                    global       6   Connected     unknown
serena                   global      28   Connected     unknown
Context7                 global       2   Connected     unknown
Google Calendar          global       1   Connected     unknown
youtube_transcript       global       0   Disconnected  unknown
```

Sort order: Connected servers first (by tool count descending), then Disconnected.

## Step 5: Generate findings

Evaluate each server and list actionable findings numbered sequentially:

**Disconnected servers** (configured but no tools in deferred list):
- "{name}: configured but not connected (no tools in deferred list) - check server command/config or remove"

**High tool count** (>20 tools):
- "{name}: {count} tools, ~{count * 50} always-loaded tokens in deferred list - verify all needed"

**Duplicate configs** (same server name in global and project):
- "{name}: configured in both global and {project_path} - consolidate to avoid conflicts"

Only include findings that apply. If no findings, print "No issues found. All servers are connected."
