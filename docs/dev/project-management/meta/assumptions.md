# Assumptions (PRD 00014-add-audit-native-parity-skill-v1)

## 1: parity register and parity_report.py

- Orchestrator: the Workflow twin is probed through `disableWorkflows`. The PRD names `enableWorkflows`, which the live schema does not have; the design doc wins.
- Orchestrator: hook tokens are shell tokens, so a script next to `;`, `)`, `&&` or `>` is found (PRD: "each token of a hook `command`"). A `;` inside quotes is part of the file name.
- Orchestrator: unknown register fields are register errors.
- Tess: `decided_on` is the literal `<date of fold>`; `min_version` must be exactly X.Y.Z; non-string fields are register errors; `[]` is a valid register.
- Tess: the "not found" INFO finding has `file` null. A directory named `*.workflow.js` and nested workflow files are not enumerated.
- Tess: a component may contain a newline; the Markdown output flattens it to whitespace. The unreadable-settings message only has to contain the path.
- Ivan: a `none` entry with an empty-string twin is an error; a probe key with a null value is an error.
- Ivan: every fetch failure becomes a `ValueError` that starts with SCHEMA_URL. The order in `main` is register, settings, version, schema.
- Ivan: a `--config` directory that does not exist counts as empty, not as an error.
- Ivan: the artifact hint is on its own line after its tombstone.
- Ivan (one real run, 2026-12-26, Claude Code 2.1.358, exit 0): `notify.py` and `track_cost.py` report "registered component not found in the config surface", and `dispatch.py` is unclassified. The cause is probably that `hooks/dispatch.py` launches them; nobody checked this.
- Review: Pat read the diff without test_parity_report.py and conftest.py, which were left out for the prompt size limit. Four LOW items, none fixed: the version error does not name `claude --version`, `has_twin` is a loose name, `load_schema` tests `path is None` twice, `"native-parity"` is a repeated literal.
- Orchestrator (not run): in text mode `print` is outside the error handling, so a lone surrogate in a hook path may raise UnicodeEncodeError.

## 2: SKILL.md and the full-audit wiring

- Ivan: the SKILL.md also covers script details that the task did not list: `--config`, `--json-only`, the `claude --version` call, the meaning of `available: no` and `live: -`, and the finding severities.
- Orchestrator (not run): a live `audit-claude-config` run. "Includes a native-parity section" is checked only by the registry entry, which the dashboard loops over.

## 3-4: review cycle 1 rework

- Tess: the encoding error line pins only the `audit-native-parity: ` prefix and a non-empty message; an in-process strict UTF-8 wrapper counts as a real stdout.
