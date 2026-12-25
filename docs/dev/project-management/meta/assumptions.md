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
