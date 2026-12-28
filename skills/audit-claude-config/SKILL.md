---
name: audit-claude-config
description: Use when running EVERY audit at once into one merged report, not a single dimension. For settings.json alone use audit-config. Triggers on "full config health check", "audit everything", "health check", "check my setup", "audit claude config".
---

# Audit Claude Config

Run the audit skills, print one dashboard, and build a prioritized remediation
plan. Findings, severities, and the consent boundary follow
`${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`.

## Modes

| Argument | Runs |
|----------|------|
| *(none)* / `full` | every audit + `/doctor` |
| `fast` | everything except `audit-sessions` (the slow one) |

## Audit registry (run in this order: scripted/fast first, slow last)

1. `/doctor` (built-in) — run only if available
2. `audit-config` — settings.json: permissions, hooks, secrets, MCP risk, conflicts
3. `audit-context` — token-budget overhead
4. `audit-filesystem` — plugin caches, project orphans, memory hygiene
5. `audit-tombstones` - retired components still on disk or registered
6. `audit-authoring` — skill + rule quality
7. `audit-mcp-health` — MCP servers vs live tools
8. `/warden:review-decisions` — run only if the warden plugin is installed
9. `audit-spend` - measured token spend from transcripts
10. `audit-frictions` - recurring tool errors and hook blocks from transcripts
11. `audit-native-parity` - bespoke components with a native twin
12. `audit-sessions` — transcript patterns (skipped in `fast` mode)

## Step 1: Run each audit

Run `/doctor` first if present; record its output (note critical issues but
continue). For each audit in the registry, invoke it via the Skill tool and
record: status (PASS = no findings, WARN = has findings, INFO = suggestions only,
FAIL = the audit errored), the finding count, the critical count, and the
findings themselves (shared schema from
`${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`).

`/doctor` and `/warden:review-decisions` are optional. If a tool is not
installed, skip it silently — do not record it as FAIL. Only a real error in an
installed audit is FAIL (per the script-failure contract).

## Step 2: Dashboard

Print one markdown table (no box-drawing), sorted by registry order:

```
| Audit | Status | Findings | Critical |
|-------|--------|----------|----------|
| audit-config | WARN | 12 | 1 |
| ... | ... | ... | ... |
| OVERALL | WARN | 37 | 1 |
```

Overall status = worst status across audits (FAIL > WARN > INFO > PASS).

## Step 3: Remediation plan

Collect all findings, sort by severity (CRITICAL > HIGH > MEDIUM > LOW > INFO),
and group under markdown headers (`### CRITICAL (fix now)`, etc.; omit empty
groups). Render each finding:

```
- Issue: {title} ({file}:{line})
  Fix:   {fix}
```

The `fix` field is usually ready to apply. To make fixes exact, read the files a
finding points at rather than guessing. Do not propose deletions for INFO
"could not determine" findings.

## Step 4: Save the report

Write the dashboard + remediation plan to
`docs/dev/project-management/audit-results/{YYYY-MM-DD}.md`, ending with a summary line
(`{total} findings: {crit} critical, {high} high, {med} medium, {low} low`).
Saving the dated report is enough — do not try to diff against previous reports
(free-text findings have no stable IDs, so the diff is unreliable).

## Step 5: Next steps

Apply every line that matches. An absent field counts as empty (in `fast` mode
`audit-sessions` does not run).

- If CRITICAL findings exist: offer to fix them now.
- If any audit has a HIGH finding: say that HIGH findings remain.
- If `audit-config` `scanned.skipped` or `audit-context` `skipped` is not
  empty: say that these inputs were not read, and name each entry (with its
  reason when it has one).
- If `audit-sessions` `scanned.sessions_unparseable` is greater than 0: say
  that these sessions were not read, name the sampled paths (the evidence of
  the `unparseable_session` finding) and give the count of the rest.
- If `audit-spend` `scanned.unparseable_lines` or `scanned.invalid_usage_rows`
  is greater than 0, or `scanned.unreadable_files` is not empty: say that the
  spend totals are incomplete and give the counts.
- If `audit-frictions` `scanned.unparseable_lines` is greater than 0, or
  `scanned.unreadable_files` is not empty: say that the friction counts are
  incomplete and give the counts.
- If `audit-tombstones` reports a `tombstone check incomplete` finding: say
  that the tombstone check is incomplete and name each such finding.
- If `audit-context` `over_budget` is true or its `pct_of_window` is above 30:
  say that the context overhead is over its limit, and give
  `totals.loaded_overhead`, `budget` and `pct_of_window`.
- If any audit has status FAIL: say which audit failed and that its inputs
  were not read.
- Only if none of the lines above matches: "Setup is clean — consider scheduling periodic audits with `/schedule`."

Follow the consent boundary in `${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`:
ask before any change.
