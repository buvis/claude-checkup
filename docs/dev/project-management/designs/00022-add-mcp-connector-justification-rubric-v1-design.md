# Design: MCP connector-justification rubric (PRD 00022)

## Architecture fit

`audit-mcp-health` is a prose-only skill (no `scripts/`). The rubric is a judgment call, so it stays with the model in `SKILL.md`, per the capsule invariant. PRD 00005's Step 1 (five server sources) is already in the file.

## Module placement

- Edit `skills/audit-mcp-health/SKILL.md`: one caveat line in the Step 4 report template, one new `## Step 6` section after Step 5.
- Edit `CHANGELOG.md`: one `Added` bullet under `[Unreleased]`, prefix `**audit-mcp-health**:` (the repo owner's changelog rule for every `feat`).
- No new files. Steps 1-5 keep their numbers and behavior. The frontmatter `description` is unchanged.

## Interfaces & contracts

### Step 4 report header

Add this line directly under the `=======================` line of the report template:

```
Note: MCP tool schemas are deferred in this harness. Weigh startup, auth surface and config clutter, not per-session tokens.
```

### `## Step 6: Judge connector justification`

Verdict for every server and source pair from Step 1: `{ server, verdict, failingProng, reason }`.

- `verdict`: exactly one of `keep`, `replace`, `drop`.
- `failingProng`: exactly one of `-`, `universal`, `mcp-beats-cli`, `both`, `unused`.

The two prongs. Judge each on its own. A prong fails only on positive evidence; with none it holds, and `reason` says which prong was assumed and why (for example `universal assumed: no evidence on usage`, `mcp-beats-cli assumed: purpose unknown`).

1. `universal`: the server's use recurs across the work in the scope that configures it. It fails when evidence (CLAUDE.md or AGENTS.md, project type, the user's own statement) shows a global or plugin server serves only one project or a one-off task, or a project server serves only a one-off task. Knowing what a server does is not such evidence.
2. `mcp-beats-cli`: the server needs session state, streaming, an auth handshake or structured browsing that no CLI, native tool or skill already handles. It fails when a CLI, native tool or skill that handles the purpose can be named, or when the server only makes stateless request/response calls to an API and needs none of those four (so an auth handshake that nothing else handles keeps the prong holding).

Permitted evidence, per prong. `universal`: only CLAUDE.md and AGENTS.md (user level and working directory), the working directory's project type, and what the user said in this session. Consult them before judging; the server's name and tool names only identify which server a statement is about. `mcp-beats-cli`: the server's name and tool names, plus the CLIs, native tools and skills available in this session. Never read configuration values. When one name is configured in more than one source, live tools cannot be attributed to one of them: judge `mcp-beats-cli` for those rows from the name alone and say so.

Verdict rules, first match wins:

| Condition | Verdict | Failing prong |
|---|---|---|
| Unused: Disconnected, and this session could have loaded it (global, plugin, or the working directory's project) | `drop` | `unused` |
| Both prongs hold | `keep` | `-` |
| Only `mcp-beats-cli` fails | `replace` | `mcp-beats-cli` |
| Both fail (a substitute way exists) | `replace` | `both` |
| Only `universal` fails (no substitute, so remove it from this scope) | `drop` | `universal` |

- A server configured only for another project is never `unused`: this session cannot see its tools. Judge it on the two prongs and say so in `reason`.
- `unused` comes only from the Disconnected status. `Last Used: unknown` (Step 3) is not evidence.
- The `reason` for `unused` names the staleness: "stale: configured but no tools visible at audit time (broken, disabled, not approved or abandoned)".
- For `universal` drops, `reason` may suggest moving a global server into the one project that needs it.
- A plugin server cannot be removed alone; `reason` says the action is disabling the plugin and names the plugin's other servers that would go with it.
- Verdicts are suggestions, not extra findings: they do not add to the audit's finding count.

Substitute map, headed `Substitutes (as of 2026-12-25)`:

| Server | Substitute |
|---|---|
| github | the `gh` CLI |
| context7 and other doc-lookup servers | a doc-lookup skill |
| exa and other web-search servers | native web search |
| memory | native memory files |
| sequential-thinking | native reasoning |
| filesystem | native file tools |

A server not in the map with verdict `replace`: substitute is the CLI, native tool or skill named for prong 2, else `wrap the API in a skill if stateless`. A map entry names the substitute; it does not skip the prong test. Verdicts other than `replace` show `-`.

Output, printed after the Step 5 findings, as fixed-width text (no pipe characters):

```
CONNECTOR VERDICTS
Server        Source    Verdict   Failing prong   Substitute   Reason
```

Order: `drop`, then `replace`, then `keep`. Within a group, rank by impact: larger auth surface first (servers that by identity need an account or token), then startup cost (a locally launched process before a hosted one, where the identity tells), then config clutter (duplicate configs). Leave ties where unknown. End with: `Recommendations only. Nothing was removed.`

### Worked example

Exactly this table, under `### Worked example`, introduced as static examples rather than the user's servers:

| Server | Universal? | MCP beats CLI? | Verdict | Failing prong | Substitute |
|---|---|---|---|---|---|
| chrome-devtools (live browser debugging) | yes | yes | keep | - | - |
| github (one-shot REST calls that `gh` makes) | yes | no | replace | mcp-beats-cli | `gh` |
| old-browser-bridge (never connects) | yes | yes | drop | unused | - |

No other line in the file may contain `| keep |`, `| replace |` or `| drop |`.

## Data flow

Step 1 server list, Step 2 connection status and the permitted evidence of Step 6 feed Step 6, which prints the verdict table. Nothing is written to disk and no configuration is changed.

## Reuse inventory

- Server list and sources: `skills/audit-mcp-health/SKILL.md` Step 1. Reuse as is.
- Connection status: same file, Step 2. Source of `unused`.
- Usage data: none (same file, Step 3).
- Substitute map or rubric elsewhere: nothing found, greps tried: `rg -n -i "audit-mcp-health|connector|substitute|deferr" --glob "!docs/**" .`

## Alternatives considered

1. Extra columns on the Step 4 table (smallest diff). Rejected: the table is already wide, and Step 4 runs before the findings the rubric builds on.
2. New Step 6 with its own table (chosen). A few more lines; leaves existing steps untouched and gives `reason` room.
3. A Python helper holding the map and rules. Rejected: both prongs are judgment, and the PRD asks for skill behavior only.

## Risks & edge cases

- Over-aggressive `drop`: recommend only; other-project servers are never `unused`; a prong fails only on positive evidence.
- A broken or disabled server reads as `unused`; the `reason` lists those causes.
- Step 5 is unchanged: it may still flag other-project servers as disconnected, and its token estimate counts deferred tool names only. Both are follow-ups outside this PRD.
- The substitute map ages; it is dated and small.
- Likely next changes: real usage telemetry would widen `unused`; the remediation skill (PRD 00001) would consume the verdicts. Neither is boxed in by a text table with fixed enum values.

## Test strategy outline

- `rg -n "\| (keep|replace|drop) \|" skills/audit-mcp-health/SKILL.md` prints exactly three lines, one per verdict.
- `rg -n -i "failing prong" skills/audit-mcp-health/SKILL.md` prints at least one line.
- Read-through of the edited skill: caveat line, both prongs, verdict rules and substitute map are present (the `rg` checks alone do not cover them).
- `pytest` from the repo root stays green (frontmatter tests cover the skill).

## Review log
dispatch 1 (claude): cardinal-sin 0, blocker 1, non-blocker 4, question 1
- non-blocker: a plugin installed only for another project should not count as loadable.
- non-blocker: `unused` should also require no directly loaded `mcp__*` tool, not only no deferred one.
- non-blocker: only a global plus working-directory duplicate name is unattributable.
- non-blocker: verdicts are not saved in the audit-claude-config merged report (out of PRD scope).
- question: "universal" is deliberately read relative to the configuring scope, to avoid over-aggressive drop.
dispatch 2 (codex): cardinal-sin 0, blocker 1, non-blocker 2, question 1
- non-blocker: a demonstrated alternative should take precedence over the map entry.
- non-blocker: a plugin with both `keep` and `drop` servers should be recommended for retention.
- question: audit-claude-config status for a healthy audit with only suggestions (PASS or INFO).
dispatch 3 (codex): cardinal-sin 0, blocker 0, non-blocker 3, question 1
- non-blocker: `mcp-beats-cli` should also accept the user's statement of a required capability.
- non-blocker: a substitute should cover all known required capabilities.
- non-blocker: project evidence applies only to the project it describes, not to other-project servers.
- question: the verdict record should include `source` (the printed table already does).
