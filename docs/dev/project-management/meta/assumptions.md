# Assumptions (PRD 00015-add-audit-tombstones-skill-v1)

## 1: register, survivor check and report (tombstones.py)

- Orchestrator: open design questions were answered as follows. The settings walk continues after a wrong-typed node. Matches found before a limit are kept. `<pattern>` in titles is the raw register text. A future `decided_on` is valid and shows a negative age.
- Orchestrator: the example entry names `tracon` as the successor of pidash and 2026-07-13 as the date.
- Tess: a relative `~name/...` pattern is malformed. One bad artifact makes the whole entry malformed, so its other artifacts are not checked.
- Tess: the pidash fixture registers the six hooks but does not create the script files; existing files would add one MEDIUM each.
- Ivan: `malformed tombstone #<index>` counts from 1. `./x` counts as the bare name `x`.
- Ivan: `cannot read <path>` in the disk walk names the directory searched. Each settings file gives at most one `cannot read` finding.
- Ivan: `args` on a `statusLine` node are checked like those of a hook. With wrong-typed `args`, the valid strings of the entry are still checked.
- Ivan: a HIGH finding names the first matching pattern in register order.
- Ivan: a name that the filesystem encoding cannot express counts as absent on disk.
- Known limit, from the design contract: a quoted path with an operator character or an apostrophe (`"/Old Tools (x86)/pidash.py"`) is read as a command line, so the settings check can miss it. The disk check is not affected. Task 2 states this in SKILL.md.
- Review: Pat read the diff without the test files (prompt size limit). Four LOW items, none fixed: limit problems print the expanded pattern instead of the raw one, and three small repetitions in `_is_registered`, `_registrations` and `_finding_line`.

## 2: SKILL.md, full audit wiring, README, CHANGELOG

- Tess: the Step 5 line says "check is incomplete" in those words; the test pins them.
- Ivan: the trigger phrases are "audit tombstones", "retired components" and "leftover hooks".
- Ivan: the orchestrator registry line reads "retired components still on disk or registered".
- Review: one LOW item, not fixed: SKILL.md names `references/tombstones.example.json` without `${CLAUDE_SKILL_DIR}`. The sibling skill `audit-native-parity` names its register the same way.

## 3: [D1] review findings in tombstones.py

- Supersedes the "Known limit" line of task 1 and the raw-pattern note of its review: both are fixed.
- Tess: a `settings.json` link to `missing/../settings.local.json` produces no finding of its own.
- Ivan: a word that parses as a command line keeps the whole word, the `=` remainders and the nested candidates, not the split pieces.
- Ivan: a non-list `args` is treated as shell form and still gives the `cannot read` INFO.
- Review: one LOW item, not fixed: `shown or pattern` is repeated in two limit messages.
