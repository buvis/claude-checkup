# Split note: 00003-make-audits-fail-loud-on-unreadable-inputs-v1.md
planned=7 prd_tasks=6 expansion=1.17 reasons=module_drift

## . (UNLISTED)

- 2 Report broken settings files in the config audit: CHANGELOG.md
- 3 Report unreadable hook scripts: CHANGELOG.md
- 4 Report unreadable CLAUDE.md in the secrets scan: CHANGELOG.md
- 5 Count and report unparseable sessions: CHANGELOG.md
- 6 List unreadable context components as skipped: CHANGELOG.md
- 7 Stop the orchestrator calling a setup clean over unread input: CHANGELOG.md

## skills/audit-claude-config (UNLISTED)

- 7 Stop the orchestrator calling a setup clean over unread input: skills/audit-claude-config/SKILL.md

## skills/audit-config (UNLISTED)

- 2 Report broken settings files in the config audit: skills/audit-config/SKILL.md

## skills/audit-sessions (UNLISTED)

- 5 Count and report unparseable sessions: skills/audit-sessions/SKILL.md

## reference (listed)

- 1 State the skipped-input contract in conventions.md: reference/conventions.md

## skills/audit-config/scripts (listed)

- 2 Report broken settings files in the config audit: skills/audit-config/scripts/audit_config.py
- 3 Report unreadable hook scripts: skills/audit-config/scripts/checks_hooks.py, skills/audit-config/scripts/audit_config.py
- 4 Report unreadable CLAUDE.md in the secrets scan: skills/audit-config/scripts/checks_security.py, skills/audit-config/scripts/audit_config.py

## skills/audit-context (listed)

- 6 List unreadable context components as skipped: skills/audit-context/SKILL.md

## skills/audit-context/scripts (listed)

- 6 List unreadable context components as skipped: skills/audit-context/scripts/audit_context.py

## skills/audit-sessions/scripts (listed)

- 5 Count and report unparseable sessions: skills/audit-sessions/scripts/analyze.py
