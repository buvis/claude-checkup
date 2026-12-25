# Assumptions (PRD 00011-add-audit-spend-skill-v1)

## 1: audit_spend.py - transcript flow mining, threshold findings and dated report

- Orchestrator: one turn is one unique `message.id`. Claude Code repeats `usage` on every content-block row (139,537 of 239,531 real assistant rows were repeats).
- Orchestrator: the canary uses `CLAUDE_CODE_SESSION_ID` when it is set. No scanned project or no usable turn is always an error exit.
- Orchestrator: the single-session finding (>5%) fires in any window with fewer than 20 sessions, because one session must then hold more than 5%. The PRD threshold is kept as written.
- Orchestrator: `--json-only` writes no report file.
- Tess: the median of an even count is the mean of the two middle values. The report date equals `scanned.as_of` (UTC). A missing `projects/` directory is the same error as an empty one.
- Tess: `weighted_cost` has no pinned unit, so only ratios and shares are asserted.
- Ivan: `median` is floored to a whole number, and the budget check uses that value.
- Ivan: a resumed copy whose first main turn is already counted in another file adds no first-turn context.
- Ivan: `scanned.sessions` counts sessions with a counted turn; `projects`, `files` and the canary use every file that passes the mtime filter.
- Ivan: turns read before a decode error stay counted, and the file is also listed as unreadable. A missing model is reported as `unknown`.
- Review: the external reviewer runner could not authenticate (Keychain, sandbox); the native reviewer did the review with the same prompt and model. One MEDIUM fixed (`--days` overflow). Open LOW items: noun function names, the duplicated `box` fixture and test weight literals, no test for the `n/a` table cell.

## 2: audit-spend SKILL.md and wiring into the orchestrator and README

- Orchestrator: `audit-spend` also runs in the `fast` mode of `audit-claude-config`; only `audit-sessions` is skipped there.
- Ivan: new lines use " - " and existing neighbours keep their em dashes.
- Ivan: the wording of the description, the README row and the CHANGELOG bullet was free to choose.
