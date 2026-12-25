# Assumptions (PRD 00012-add-audit-frictions-skill-v1)

## 1: audit_frictions.py - mine error events from transcripts

- Orchestrator: the blocked binary is X in "Blocked bash `X`". In aegis 0.5.0 messages the first backtick token is a usage example, so the PRD's "backtick token" is not the first one. Blocks without that phrase keep `command: null`, stand in the metrics and make no finding.
- Orchestrator: `[warden]` and `[Fact-Forcing Gate]` blocks name no script, so they go to `raw_blocks`.
- Orchestrator: the two edit error classes count only for edit tools or an unknown tool. A Bash error that quotes the phrase is string presence, not an event of that class.
- Orchestrator: the short transcript walk is a local copy of the one in audit_spend.py. A move to `lib/` adds modules that the PRD tree does not name.
- Orchestrator: JSON on stdout holds every message whole. On the real config it is 25 MB (6,719 files, 18,456 events, 2026-12-25), so SKILL.md must redirect stdout to a file.
- Tess: a `raw_blocks` message is the whole error text with its prefix. File values are the full path as given. The project filter is a substring match on the directory name.
- Ivan: an unmatched tool_use_id counts every time; only an id with a tool_use in the same file is counted once over the scan.
- Ivan: the script is the first token with a script extension; a hook command without one goes to `raw_blocks`. A "?" event with the modified phrase counts in the class but has no file entry.
- Ivan: a scanned project without errors still stands in `metrics.projects`. The report replaces lone surrogates (no test covers this).
- Review: the external reviewer runner could not authenticate (Keychain, sandbox); the native Pat agent did the review with the same prompt and model. The largest test file was left out of the diff for size, and the reviewer could read it on disk. Open LOW items: finding titles are not newline-collapsed in the Markdown list (audit_frictions.py:358), `counted` is tested twice in `_add_use`, `Sandbox.report` repeats the lookup of `reports`.
- Gate: split hygiene reports six unused constants in frictions_fixtures.py. They are false positives: both test modules import them.

## 2: audit-frictions skill prose and full-audit wiring

- Tess: "give the counts" is pinned literally in the Step 5 test; a paraphrase fails the case.
- Ivan: display limits in the jq commands are 10 rows per list (5 for `raw_blocks`), 200 characters per message or command, and the 10 projects with the most errors.
- Orchestrator: SKILL.md writes the JSON to an owner-only `mktemp` file and deletes it at the end, because the messages can hold private data. The task text named only a file below `${TMPDIR:-/tmp}`.
- Review: the native Pat agent did the review (the external runner has no login in the sandbox). One MEDIUM and one LOW, both fixed; the re-review had no findings.

## 3: rework of review cycle 1

- Tess: the replacement for a lone surrogate is not pinned; a lone low surrogate is removed too; `walk_transcripts` returns paths under `root` and skips `*.jsonl` directly in it.
- Ivan: a surrogate becomes `?`. A transcript that opens and then fails to decode still counts in `scanned.files`.
- Orchestrator: the presentation query keeps the first and last 500 characters of a message over 1000.
- Review: native reviewer for both tasks. One LOW left: no test puts a lone surrogate in a tool name or file path.
