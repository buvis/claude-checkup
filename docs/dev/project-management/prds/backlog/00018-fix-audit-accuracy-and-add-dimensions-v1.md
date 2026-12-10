# 00018 - Fix checkup audit accuracy and add the missing dimensions

> **Renumbered 2026-08-18, was `00001`.** This file collided with
> `00001-add-safe-delete-remediation-to-claude-checkup-v1.md` (created 2026-06-19, the original
> holder of the number); this one was written on 2026-07-19 by the authoring audit and took a
> number that was already taken. Historical artifacts that cite the old number keep it —
> `~/.claude/docs/dev/project-management/audit-results/2026-08-02.md` is the one reference and was deliberately
> not rewritten.

## Problem

The 2026-07-19 authoring audit (run WITH this plugin) hit five self-defects in the first minutes: a reference path that 404s in every skill, an instruction naming a tool the build doesn't register, a hygiene heuristic with ~60 false positives and ~0 true ones, a rule that fights the owner's own convention, and a vendored validator that had drifted behind its upstream and produced a false-positive WARN in the same run. It also identified audit dimensions the plugin lacks - including the exact defect class the session surfaced.

## Goal

claude-checkup's own audits run clean on their first step and detect the defect classes this audit had to find by hand.

## Requirements

- R1 Reference path: every skill's `reference/conventions.md` citation resolves (use `../../reference/conventions.md` relative to the skill dir, or move the file under each skill; CLAUDE_PLUGIN_ROOT does not resolve in skill bodies). Affected: audit-authoring:18,40,82,95; audit-claude-config:10,36; audit-config:24,29,52; audit-context:28; audit-filesystem:23,52.
- R2 Dead tools: audit-authoring:25-26 discovery names `rg --files -g 'SKILL.md'` (with native Glob as an if-registered alternative); audit-mcp-health:46 names `rg` instead of the native Grep tool. Amended 2026-09-06: that same line also reads `~/.claude/instincts/projects`, a directory retired 2026-08-26 that never delivered; the usage lookup reads `~/.claude/warden-audit.jsonl` instead (PRD 00009 defect 2, amended the same day) or the step is dropped and the skill says usage is not tracked for MCP tools.
- R3 audit-mcp-health:12: read user-level `mcpServers` from `~/.claude.json` in addition to settings files (today step 1 under-reports to zero on standard setups).
- R4 Heuristics: the non-executable-scripts check flags only scripts a SKILL.md invokes by bare path (pytest files and imported modules are exempt); README.md in a skill dir is exempt (the buvis convention keeps human workflow docs there) while CHANGELOG.md stays flagged.
- R6 Vendored validator: re-vendor validate_skill.py from the canonical create-skill copy (the drift shipped a naive TODO check that false-positives on legitimate template text); add a vendor-sync check to dev/bin/release-checks that fails the release when the vendored copy differs from upstream.
- R7 audit-sessions:133: remediation stops advising edits to `~/.claude/CLAUDE.md` (a pointer file in the buvis convention); advise "the user-global instructions file (AGENTS.md) or a rules file".
- R8 New dimensions: (a) audit-authoring verifies that every file path referenced inside a skill body exists on disk (would have caught R1 and dead cross-plugin pointers); (b) audit-authoring adds a hook-vs-skill contradiction sweep (commands a configured hook profile denies - read deny patterns from installed aegis/warden when present); (c) audit-context counts SessionStart hook injections and the MEMORY.md index in always-loaded overhead; (d) audit-authoring warns when summed skill descriptions exceed the skillListingBudgetFraction budget for a 200K window.
- R9 Packaging: exclude __pycache__/, *.pyc, dev/, conftest.py, and test suites from the shipped plugin payload (build-step exclusion in the release flow).

## Acceptance

- Running audit-authoring end-to-end on the buvis home setup produces zero failed Reads and zero false-positive validator WARNs.
- The R8a check catches a planted dead reference in a fixture skill; R8b catches a planted `foo | head` instruction.
- Release-checks fail on a deliberately drifted vendored validator.

## Out of scope

- New audit skills; personal-side authoring gates (buvis home PRD 00083).

## Notes

Full evidence: `~/.claude/docs/dev/project-management/audit-results/2026-07-19-authoring-efficiency-audit.md` (F4 section).
