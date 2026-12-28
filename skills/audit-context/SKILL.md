---
name: audit-context
description: Use when auditing token overhead or context budget. Estimates per-component tokens, classifies as always-loaded/on-demand/hidden tax. Triggers on "audit context", "check token usage", "context budget", "how much context am I using", "token overhead".
---

# Audit Context Budget

Estimate always-loaded token overhead per component and report the biggest
trim opportunities. The counting, token math, classification, and totals run in
`scripts/audit_context.py` (deterministic -- the model cannot reliably char-count
across hundreds of files). You supply the one thing the script cannot see: the
live MCP tool count.

## Step 1: Count live MCP tools

Look at this session's deferred tool list and count the `mcp__*` tool names.
That count is authoritative for what is actually loaded now (a script only sees
configured servers, not the live list).

## Step 2: Run the audit

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/audit_context.py" --mcp-tools <count>
```

The window follows the model that the client uses. If this session states its own
context window, pass it with `--context-window <tokens>`. Per the script-failure
contract in `${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`, surface stderr and
stop if it exits non-zero.

Output is `{audit, totals, window, window_source, pct_of_window, budget,
over_budget, note, skipped, components}`; each component is
`{label, kind, classification, tokens}`. `skipped` lists the paths
that exist but could not be used: unreadable, not a regular file, not UTF-8,
malformed `settings.json`, over 5 MB (200 MB for the transcript), past the 20 MB
total for one run, or a directory with more than 10000 entries. These checks cover
only `settings.json`, the global `CLAUDE.md` and its imports, `rules/*.md`, the
newest transcript, and the `rules` and `projects` directories. They do not cover
skills or project memory files: such a file is listed only when it cannot be
opened.

## Step 3: Present the budget

Report the `totals` (always_loaded, hidden_tax, on_demand, loaded_overhead),
`pct_of_window` and `window_source` (where the window comes from), then the top
components by `tokens`. Pass through the `note`:
counts are estimates, and settings.json is read only for the model's window (it
is not loaded into context).

When `skipped` is not empty, print each path under
"INFO: could not read (not counted)" and say that the totals are incomplete.
A skipped settings file is different: the totals are not affected, but say that
the window can be wrong and `pct_of_window` is unreliable. For a skipped
global `CLAUDE.md`, say that its imports were not counted either. For a skipped
directory, say that the counts under it are possibly incomplete. Every entry is
INFO severity.

If `pct_of_window` is above 30 or `over_budget` is true, call it out as a warning
that always-loaded overhead is high and worth trimming.

Caveat to state: project `CLAUDE.md`/memory files are counted per project, but
only the *active* project's are loaded in any one session -- so the sum is an
upper bound across projects, not simultaneous load.

## Step 4: Recommend trims

List the top 3 `always_loaded` + `hidden_tax` components with a concrete action
and the tokens it would save (e.g. disable an unused MCP server, archive an
inactive project's CLAUDE.md, slim a large global CLAUDE.md). On-demand content
(skill/command bodies) is not counted against the budget -- do not recommend
trimming it for context reasons.
