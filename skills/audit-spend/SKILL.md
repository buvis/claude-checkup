---
name: audit-spend
description: Use when finding where tokens actually went in past transcripts (cost shares, models, top sessions, projects). Triggers on "audit spend", "token spend", "where did my tokens go".
---

# Audit Token Spend

Mine past session transcripts for measured token usage and flag prefix, session
and model-tier drift. The counting and findings run in `scripts/audit_spend.py`.
For static component sizes, use `audit-context`. For a controlled boot-prefix
probe, use `audit-prefix`.

## Step 1: Run the audit

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/audit_spend.py"
```

Per the script-failure contract in
`${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`, surface stderr and stop if it
exits non-zero.

| Flag | Effect |
|------|--------|
| `--days <n>` | Window to scan. Default 14. |
| `--budget-prefix <tokens>` | Budget for the median first-turn context. Default 50000. |
| `--json-only` | Prints the JSON only and writes no report file. |

Stdout is one JSON object `{audit, scanned, findings, summary, metrics}`. The
`metrics` keys are `totals`, `weighted_shares`, `first_turn_context`,
`model_mix`, `sidechain`, `top_sessions` and `projects`. Shares are fractions
from 0 to 1. Weighted values are Opus-relative shares, not dollars.

Without `--json-only`, the script also writes
`docs/dev/project-management/audit-results/audit-spend-<YYYY-MM-DD>.md` under the
working directory and prints its path on stderr. A same-day run overwrites it.

## Step 2: Present the result

Group findings by severity, most urgent first. Render each on one line as
`- [SEVERITY] {title} - {fix}`. Omit empty groups. A `fix` names a lever (prefix
diet, session hand-off, tier routing), not a command. Nothing here is
destructive, so there is no consent step.

An `INFO` "incomplete scan" finding means input was skipped, so the totals are
incomplete. Say so.

Then report the main metrics: cost shares by token class, first-turn context,
model mix, sidechain share, top sessions and projects. End with the `summary`
counts.
