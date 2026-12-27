---
name: audit-prefix
description: Use when measuring the boot prefix of a Claude Code session and tracking its growth against a budget. Triggers on "audit prefix", "boot context budget", "prefix creep".
---

# Audit Boot Prefix

Measure the input tokens a fresh session starts with, compare them with a budget
and with the previous run, and show what contributes. The measuring, history and
verdict run in `scripts/audit_prefix.py`. For a per-component token estimate,
use `audit-context`: it stays the deep estimator.

## Step 1: Run the audit

Tell the user that the default run makes one small API call (a fresh
`claude -p "reply ok"` session in the project).

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/audit_prefix.py"
```

Per the script-failure contract in
`${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`, surface stderr and stop if it
exits non-zero.

| Flag | Effect |
|------|--------|
| `--skip-probe` | No API call: reads the newest existing transcript of the project. Cheaper but less controlled, because that session may have started under different conditions. |
| `--budget <tokens>` | Raises (or lowers) the budget deliberately. Default 50000. |
| `--project <dir>` | Project to measure. Default is the config dir (`~/.claude`). |
| `--history <file>` | History file. Default `~/.local/state/claude-checkup/prefix-history.jsonl`. |
| `--json-only` | Prints one JSON object instead of the text report. |

Each successful run appends a row to the history file. "Previous" is the last row
recorded for the same project.

The text report shows the current tokens and budget, the previous tokens (or
`none`), a note on how the value was measured, the contributors, and one line per
finding. The JSON object is
`{audit, tokens, budget, previous, note, columns, findings}`, where `columns` is
`{rules_bytes, memory_bytes, skill_count, plugin_count}`.

## Step 2: Present the result

State the verdict from the findings:

- `MEDIUM`: the boot prefix exceeds the budget (not on a first run).
- `LOW`: prefix creep, more than 10% growth since the previous run.
- `INFO`: first run for this project, baseline recorded. It is the only finding
  of a first run, and it says when the prefix exceeds the budget.
- No findings: within budget, with no creep.

A finding does not change the exit code; the script exits 0.

Then report the current and previous tokens, the columns and the `note`. The
columns are size estimates in bytes and counts, not tokens. `rules_bytes`,
`skill_count` and `plugin_count` come from the config dir; `memory_bytes` is the
project's `MEMORY.md`.
