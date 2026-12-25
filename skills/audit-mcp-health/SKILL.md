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
- Connection status, exactly one of:
  - "Connected": tool_count > 0
  - "Disconnected": tool_count is 0 and the server is loadable here
  - "Not loadable here": tool_count is 0 and the server is not loadable here

A server is loadable here when at least one of its Step 1 sources is. A source is loadable here when it is:
- global,
- the working directory's own: its settings files, its `.mcp.json`, or its own project entry in `.claude.json`, or
- a plugin enabled for this session: its install record has scope `user` or a `projectPath` equal to the working directory, and no settings file of Step 1 sets it to `false` under `enabledPlugins`.

## Step 3: Mark usage as unknown

MCP usage is not tracked: no source records MCP tool calls (the warden audit log holds Bash commands only). Record "Last Used" as `unknown` for every server and skip the never-used category in Step 5. Absence of telemetry is not evidence that a server is unused.

## Step 4: Produce the report

Print the table:

```
MCP SERVER HEALTH AUDIT
=======================
Note: MCP tool schemas are deferred in this harness. Weigh startup, auth surface and config clutter, not per-session tokens.

Server                   Source    Tools   Status        Last Used
----------------------------------------------------------------------
Cloudflare               global      25   Connected     unknown
Gmail                    global       6   Connected     unknown
serena                   global      28   Connected     unknown
Context7                 global       2   Connected     unknown
Google Calendar          global       1   Connected     unknown
youtube_transcript       global       0   Disconnected  unknown
```

Sort order: Connected servers first (by tool count descending), then Disconnected, then "Not loadable here".

## Step 5: Generate findings

Evaluate each server and list actionable findings numbered sequentially:

**Disconnected servers** (status "Disconnected" only):
- "{name}: configured but not connected (no tools in deferred list) - check server command/config or remove"

A "Not loadable here" server gets no finding: zero tools is no evidence there.

**High tool count** (>20 tools):
- "{name}: {count} tools, ~{count * 50} always-loaded tokens in deferred list - verify all needed"

**Duplicate configs** (same server name in global and project):
- "{name}: configured in both global and {project_path} - consolidate to avoid conflicts"

Only include findings that apply. If no findings, print "No issues found. All loadable servers are connected."

## Step 6: Judge connector justification

Give a verdict for every server and source pair from Step 1: `{ server, verdict, failingProng, reason }`.

- `verdict`: exactly one of `keep`, `replace`, `drop`.
- `failingProng`: exactly one of `-`, `universal`, `mcp-beats-cli`, `both`, `unused`.

### The two prongs

Judge each prong on its own. A prong fails only on positive evidence. With none it holds, and `reason` says which prong was assumed and why (for example `universal assumed: no evidence on usage`, `mcp-beats-cli assumed: purpose unknown`).

1. `universal`: the server's use recurs across the work in the scope that configures it. It fails when evidence (CLAUDE.md or AGENTS.md, project type, the user's own statement) shows that a global or plugin server serves only one project or a one-off task, or that a project server serves only a one-off task. Knowing what a server does is not such evidence.
2. `mcp-beats-cli`: the server needs session state, streaming, an auth handshake or structured browsing that no CLI, native tool or skill already handles. It fails when you can name a CLI, native tool or skill that handles the purpose, or when the server only makes stateless request/response calls to an API and needs none of those four (so an auth handshake that nothing else handles keeps the prong holding).

Permitted evidence, per prong:

- `universal`: only CLAUDE.md and AGENTS.md (user level and working directory), the working directory's project type, and what the user said in this session. Consult them before judging. The server's name and tool names only identify which server a statement is about.
- `mcp-beats-cli`: the server's name and tool names, plus the CLIs, native tools and skills available in this session.

Never read configuration values. When one name is configured in both the global and the working-directory sources, live tools cannot be attributed to one of them: judge `mcp-beats-cli` for those rows from the name alone and say so.

### Verdict rules

First match wins.

| Condition | Verdict | Failing prong |
|---|---|---|
| Unused: status Disconnected | `drop` | `unused` |
| Both prongs hold | `keep` | `-` |
| Only `mcp-beats-cli` fails | `replace` | `mcp-beats-cli` |
| Both fail (a substitute way exists) | `replace` | `both` |
| Only `universal` fails (no substitute, so remove it from this scope) | `drop` | `universal` |

- A server with status "Not loadable here" (for example, configured only for another project) is never `unused`: this session cannot see its tools. Judge it on the two prongs and say so in `reason`.
- `unused` comes only from the Disconnected status. `Last Used: unknown` (Step 3) is not evidence.
- The `reason` for `unused` names the staleness: "stale: configured but no tools visible at audit time (broken, disabled, not approved or abandoned)".
- For `universal` drops, `reason` may suggest moving a global server into the one project that needs it.
- A plugin server cannot be removed alone. `reason` says the action is disabling the plugin and names the plugin's other servers that would go with it.
- Verdicts are suggestions, not extra findings: they do not add to the audit's finding count.

### Substitutes (as of 2026-12-25)

| Server | Substitute |
|---|---|
| github | the `gh` CLI |
| context7 and other doc-lookup servers | a doc-lookup skill |
| exa and other web-search servers | native web search |
| memory | native memory files |
| sequential-thinking | native reasoning |
| filesystem | native file tools |

For a server not in the map with verdict `replace`, the substitute is the CLI, native tool or skill named for prong 2, else `wrap the API in a skill if stateless`. A map entry names the substitute; it does not skip the prong test. Verdicts other than `replace` show `-`.

### Output

Print after the Step 5 findings, as fixed-width text (no pipe characters):

```
CONNECTOR VERDICTS
Server        Source    Verdict   Failing prong   Substitute   Reason
```

Order: `drop`, then `replace`, then `keep`. Within a group, rank by impact: larger auth surface first (servers that by identity need an account or token), then startup cost (a locally launched process before a hosted one, where the identity tells), then config clutter (duplicate configs). Leave ties where unknown. End with: `Recommendations only. Nothing was removed.`

### Worked example

These are static examples, not the user's servers.

| Server | Universal? | MCP beats CLI? | Verdict | Failing prong | Substitute |
|---|---|---|---|---|---|
| chrome-devtools (live browser debugging) | yes | yes | keep | - | - |
| github (one-shot REST calls that `gh` makes) | yes | no | replace | mcp-beats-cli | `gh` |
| old-browser-bridge (never connects) | yes | yes | drop | unused | - |
