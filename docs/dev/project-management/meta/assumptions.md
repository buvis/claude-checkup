# Assumption ledger: 00001-add-safe-delete-remediation-to-claude-checkup-v1

## 1: Add the reversible-cleanup and undo-journal contract to conventions.md

- Tess: the kinds table keeps the contract's exact cell wording, column order and row order.
- Tess: paths keep the literal `~/.claude/...` form from the contract.
- Tess: a bullet may satisfy at most half of the rules (own threshold, guards against a word list).
- Tess: the contract does not map a level to a settings file, so the test only requires "`global` or `project`".
- Ivan: the contract does not say whether `<HHMMSS>` is UTC, so the document does not say either.
- Ivan: `projects-archive/` appears only in the kinds table; no rule says when to use it instead of the trash root.
- Ivan: "show and run the move instead" is still subject to the existing rule to run only after explicit confirmation.
- Review lane: the `use-sonnet` CLI could not sign in (Keychain refresh blocked), so Pat ran as a native Sonnet agent. Its findings were LOW only and stay open: config-dir definition comes late in conventions.md, two tests are stricter than the contract (word-list guard, full heading list), and the changelog line omits the regenerable-cache exception.

## 2: Make audit-filesystem cleanup soft-delete first and journal every action

- Tess: the `## Step 2:` and `## Step 4:` headings keep their prefixes; the INFO rule may sit in either step.
- Tess: the contract gives no exact sentences, so the tests bind word sets per block or sentence.
- Tess: "do not restate the paths" does not cover `projects-archive/` or `MEMORY.md`, which the contract names for Step 4.
- Ivan: "trash move" for stale memories means the trash root of conventions.md.
- Ivan: the old Step 2 claim that only `LOW` orphan findings carry an `rm -rf` fix was wrong for plugin caches, so it now covers project dirs only.
- Review lane: Pat ran as a native Sonnet agent again. Two LOW findings stay open: the removed `MEMORY.md` index line is not recorded for a later undo, and the "no bare `rm -rf`" test accepts any sentence that holds a negation.

## 3: Make audit-config back up and journal settings edits, and fix the orchestrator citation

- Tess: the consent-boundary line is the last paragraph of the audit-claude-config SKILL.md.
- Tess: "does not restate the undo commands" also bars `cp -p` as the backup command in Step 3.
- Tess: "every other line of audit-claude-config stays" has no test; diff review covers it (the diff shows one changed line).
- Ivan: the back up, confirm, edit, journal order applies to each approved change.
- Review lane: Pat ran as a native Sonnet agent again. One LOW finding stays open: "the `settings-backup` path named there" in Step 3 points at the conventions file from a distance.

## 4: [D1] prose

- Tess: "config dir" or `CLAUDE_CONFIG_DIR` is how the archive destination is written relative to the config dir.
- Tess: the four config file names appear literally in one list item or paragraph.
- Ivan: `CLAUDE.md` edits and `chmod` fixes skip the Step 3 backup and journal steps; nothing says what they journal instead.
- Review lane: `use-sonnet` could not sign in again, so Pat ran as a native Sonnet agent. No findings.

## 5: [D1] lib/tests/test_cleanup_contract.py

- Micro lane: the orchestrator edited the file. One LOW stays open: the table-row filter is written twice (`section_prose`, `section_blocks`).
