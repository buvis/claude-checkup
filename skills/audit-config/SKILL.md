---
name: audit-config
description: >-
  Use when auditing Claude settings.json: loose permissions, hardcoded secrets,
  hook health/injection, risky MCP servers, cross-level conflicts. Triggers on
  "audit config", "audit security", "audit permissions", "audit hooks", "audit settings".
---

# Audit Config

Audit settings.json (global + project) for security and consistency: permission
risk, hook health, settings conflicts, hardcoded secrets, risky MCP. All
deterministic work runs in `scripts/audit_config.py`; this skill runs it and
turns its findings into a prioritized, actionable report.

`audit-references` follows every config pointer (hook scripts, MCP matchers,
Skill permissions, enabled plugins, skill dependencies). This audit also reports
missing `.sh`/`.py` hooks, so one missing script can appear in both.

## Step 1: Run the audit

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/audit_config.py"
```

Pass `--project-dir <repo>` to point at a specific repo's `.claude/` (default:
current working directory). Capture stdout JSON. Per the script-failure contract
in `${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`: if it exits non-zero,
surface stderr and stop -- do not fabricate findings.

The output is `{audit, scanned, findings, summary}`. Each finding is
`{severity, title, fix, file, line, audit}` (the shared schema -- see
`${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`). `scanned.skipped` lists
inputs that exist but were not scanned, each as `{file, reason}`.

## Step 2: Present findings

Group by severity, most urgent first (CRITICAL > HIGH > MEDIUM > LOW > INFO).
For each finding render one line:

```
- [SEVERITY] {title} ({file}:{line}) — {fix}
```

Omit the `(file:line)` when absent. Omit any severity group with no findings.
Print each `scanned.skipped` entry as `{file}: {reason}`. End with the `summary`
counts. Only when `findings` and `scanned.skipped` are both empty:
"Config audit: clean."

Bounded `Bash(<tool>:*)` grants are graded MEDIUM and are often numerous; group
them into one line ("N bounded Bash(tool:*) grants") rather than listing each.

INFO findings flag where a verdict could not be reached (e.g. usage telemetry
absent). Never recommend deleting a grant on the basis of an INFO "cannot
determine usage" finding.

## Step 3: Offer remediation

Follow the consent/safety boundary in
`${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`: for CRITICAL
and HIGH findings, offer the concrete fix (the `fix` field is ready to apply);
for MEDIUM/LOW, note they may be intentional. Ask before editing settings.json.

Use the steps below only for fixes that edit a config file (`settings*.json`,
`.claude.json`, `.mcp.json`, `warden.yaml`). Do not use them for `chmod` fixes or
`CLAUDE.md` edits.

For each approved config file change, in this order:

1. Copy the whole config file to the `settings-backup` path named there.
2. Confirm the copy succeeded and the backup exists. No backup, no edit.
3. Edit the config file.
4. Journal the change in `checkup-undo-log.md` as `settings-edit`.

If the change removes a secret, say that the backup still holds it. Tell the user
to rotate it.
