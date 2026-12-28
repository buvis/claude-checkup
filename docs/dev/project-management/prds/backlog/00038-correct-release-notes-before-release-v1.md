---
design: skip
eligibility: test -f docs/dev/project-management/prds/done/00018-fix-audit-accuracy-and-add-dimensions-v1.md
default_model: sonnet
model_tier_rationale: transcription only - every edit gives its exact final text, and each check is an rg or a named test
---
# The release notes and four audits say things that are not true, and one new test is red on Homebrew Python

Source: agoge runs of 2026-12-27: findings 40 (medium, verified, wendy), 50 (low, verified, walter and wendy), 58 (low, verified, wendy), 60 (low, verified, wendy and olivia), 62 (low, verified, wendy), 63 (low, verified, wendy), 64 (low, verified, wendy), 21 (medium, verified, heidi and wendy and walter) of 78 in `docs/dev/project-management/audit-results/agoge-2026-12-27.md`; finding 2 (low, verified, olivia) of 3 in `docs/dev/project-management/audit-results/agoge-2026-12-27-2.md`; finding 1 (low, verified, olivia) of 2 in `docs/dev/project-management/audit-results/agoge-2026-12-27-3.md`; findings 20 (low, verified, walter and wendy), 24 (low, verified, wendy and olivia), 25 (low, verified, wendy) of 27 in `docs/dev/project-management/audit-results/agoge-2026-12-27-4.md`; findings 7 (low, verified, wendy and heidi and walter), 10 (low, verified, heidi), 11 (low, verified, heidi), 12 (low, verified, wendy) of 12 in `docs/dev/project-management/audit-results/agoge-2026-12-27-5.md`.

## Problem

The `[Unreleased]` section of the changelog is the text that users read when they update. Some of its lines describe faults that version 0.2.2 never had, some promise more than the code does, and one hides that saved reports moved to another folder. The README does not name two requirements. The plugin listing says that there are 6 audits. Two audits point the user to private notes of the author. The tombstones skill does not name two hook shapes that it cannot see, so its green line says too much. The new check script of the authoring audit reads only the plain ways to write a path or a command, and no text says so; its advice for a plugin skill contradicts the skill text; and its search commands find no skill when `~/.claude` is a git folder that ignores most files. One new test fails on Homebrew Python 3.14, which stops a release check.

If nothing changes, the next release ships wrong notes, and the release check can stop on a machine with that Python.

## Solution

Correct the texts with the exact lines below, and make the red test independent of the Python build. The fix text of plugin skills changes; no other audit logic does.

## Requirements

### Must have
- The changelog names the old and the new report folder, and the audits that save a report.
- The changelog holds no entry for a fault that 0.2.2 did not have (findings 25 and 64 of the older reports, finding 12 of the newest).
- The README names `jq` and the network need of `audit-native-parity`.
- The plugin listing holds no number of audits.
- No file under `skills/`, `lib/` or `reference/` holds `PRD 00081`, `statectl precedent` or `dispatch-prologue precedent`. `dist/` is built at the release: do not touch it.
- The authoring skill and its changelog lines name the forms that the check script reads.
- A finding of `check_authoring.py` for a plugin skill has the fix `report it to the source repo of the plugin`.
- The two search commands of the authoring skill find skills that git ignores.
- `test_deeply_nested_transcript_line_is_passed_over` does not depend on the nesting limit of the Python build.

### Nice to have
- None.

## Implementation

### Module: release texts
- **Location**: `CHANGELOG.md`, `README.md`, `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`
- **Responsibility**: say only what the code does
- **Exports**: none
- **Risk**: another PRD can change a neighbouring changelog line first; match the old text, never a line number

### Module: report texts
- **Location**: `skills/audit-references/scripts/references.py`, `skills/audit-references/scripts/test_references.py`, `skills/audit-frictions/scripts/audit_frictions.py`, `skills/audit-frictions/scripts/test_audit_frictions_findings.py`, `skills/audit-frictions/SKILL.md`, `skills/audit-tombstones/SKILL.md`
- **Responsibility**: advice that each user can follow
- **Exports**: `HEADER` keeps its name and gets a new value
- **Risk**: three tests compare these texts and change with them

### Module: authoring texts
- **Location**: `skills/audit-authoring/SKILL.md`, `skills/audit-authoring/scripts/check_authoring.py`, `skills/audit-authoring/scripts/test_authoring_run.py`
- **Responsibility**: say what the check script reads, and give one advice for plugin skills
- **Exports**: none
- New symbols: `test_plugin_skill_findings_go_to_the_source_repo`
- **Risk**: Claude Code replaces `${CLAUDE_PLUGIN_ROOT}` in a skill text before the model reads it; write "the plugin-root placeholder" where the rule means the placeholder itself

### Module: nesting test
- **Location**: `skills/audit-context/scripts/test_audit_context_components.py`
- **Responsibility**: test that a line which the JSON parser refuses is passed over
- **Exports**: none
- **Risk**: the test no longer proves that a real deep line is refused; that is a property of Python, not of the audit

### Dependencies
- release texts: No dependencies (foundation)
- report texts: No dependencies (foundation)
- authoring texts: No dependencies (foundation)
- nesting test: No dependencies (foundation)

## Test Strategy

Run a test file with `uv run --with pytest python -m pytest <file> -q`. The new body of the nesting test was tried on 2026-12-27 in a scratch clone: the whole `skills/audit-context` suite passed.

Evidence of the findings, as the runs recorded it:

```text
Report agoge-2026-12-27.md, finding 40 (link-ok: run-time output). **Evidence** (verified, confirmed). `report written to <proj>/docs/dev/project-management/audit-results/audit-frictions-2026-12-27.md`; spend does the same. `docs/dev/tmp`, which the entry names, is in no shipped file. The path of the full audit's own report was only read.

Report agoge-2026-12-27.md, finding 50. **Evidence** (verified, confirmed). References header: `... see home PRD 00081.` Frictions fixes: `(statectl precedent)` and `(dispatch-prologue precedent)`.

Report agoge-2026-12-27.md, finding 58. **Evidence** (verified, confirmed). With a dead proxy: rc 1, `<urlopen error [Errno 61] Connection refused>`. Only the skill's own text names the download.

Report agoge-2026-12-27.md, finding 60. **Evidence** (verified, confirmed). `claude plugin list --available --json`: `"6 audit skills + orchestrator ..."`. README: "Twelve focused audit skills". The `plugin.json` text was only read.

Report agoge-2026-12-27.md, finding 62. **Evidence** (verified, confirmed). `name:x` plus `effort: huge` gave only `[ERROR] Frontmatter must be a YAML dictionary`. Without the stray line the bad `effort` was reported.

Report agoge-2026-12-27.md, finding 63. **Evidence** (verified, confirmed). The command of the MCP health skill without `jq`: rc 127, `jq: command not found`. The skills were not run live.

Report agoge-2026-12-27.md, finding 64. **Evidence** (verified, confirmed). 0.2.2 on Python 3.9.6 with a plugin and servers: rc 0. 0.2.2 with four damaged plugin lists: rc 0.

Report agoge-2026-12-27.md, finding 21. **Evidence** (verified, confirmed). `"pl@mk": "oops"` with an unsafe server: rc 0, `findings: []`, `skipped: []`. The same files with a valid record gave 1 CRITICAL and 1 HIGH.

Report agoge-2026-12-27-2.md, finding 2. **Evidence** (verified, confirmed). `bash` with `-c` and `/opt/a.sh && echo done` gave only `INFO could not verify hook-script: bash`. `/opt/a.sh --password=EXAMPLEVALUE` gave the same. In shell form, `/opt/a.sh --password=EXAMPLEVALUE && echo done` gave `could not verify hook-script: /opt/a.sh`.

Report agoge-2026-12-27-3.md, finding 1. **Evidence** (verified, confirmed). With `/gone/pidash` on the list, each of these hooks gave `tombstones: green, 1 tracked, no survivors`, before and after PRD 00029:
- `PATH=/gone/pidash:/usr/bin tool run`
- `PATH=/usr/bin:/gone/pidash tool run`
- `grep -f/gone/pidash input`
- `grep -f"/gone/pidash" input; true`

The skill lists what it does not scan, and these two shapes are not in that list. The review of PRD 00029 knows the option shape and put it out of scope. No open PRD in this tree was found that covers it.

Report agoge-2026-12-27-4.md, finding 20. **Evidence** (verified, confirmed). Both `    TODO: sample` and an open fence gave `[WARN] SKILL.md body still contains TODO placeholders`, rc 0. The master repeated both. A sample link in the same places gives `[ERROR] Broken reference`, rc 1.

Report agoge-2026-12-27-4.md, finding 24. **Evidence** (verified, confirmed). `1 failed, 3140 passed`, `DID NOT RAISE RecursionError`, in `test_deeply_nested_transcript_line_is_passed_over`. Homebrew 3.14.10 refuses 150,000. Green: 3.15.3, 3.10.22 and the uv build of 3.14 (3,141 each), and 3.9.6 (3,135).

Report agoge-2026-12-27-4.md, finding 25. **Evidence** (verified, confirmed). Stray `-1`: 0.2.2 gave rc 1 with `Invalid YAML in frontmatter ... line 3`. A locked link: 0.2.2 gave rc 1 with `Broken reference ... file not found`, not silence. Only the version of this morning had the faults. The other four new entries name problems that 0.2.2 had, one of them in part.

Report agoge-2026-12-27-5.md, finding 7. **Evidence** (verified, confirmed). All repeated by the master:

- Missing file: `scripts/nope.sh` is reported. `./scripts/nope.sh`, `$CLAUDE_SKILL_DIR/scripts/nope.sh` and `~/.claude/skills/s/scripts/nope.sh` are not. (link-ok: example path)
- Script without execute bit: `./scripts/run.sh` is reported. `cd x && ./scripts/run.sh` and `MODE=1 ./scripts/run.sh` are not.
- Denied `cat` and `grep`: `cat x` is reported. `for f in *.md; do cat "$f"; done`, `if grep -q x f; then ...` and `X=$(cat VERSION)` are not. The real aegis hook blocks these forms (heidi, scratch copy).

Report agoge-2026-12-27-5.md, finding 10. **Evidence** (verified for the commands, confirmed). `~/.claude` as a repository with `.gitignore` = `*` and `!skills/`: both commands end with rc 1 and print nothing, although three skills exist. With `plugins/**` only the plugin command is empty. The new script sees all skills in each case. What a model then does was not observed.

Report agoge-2026-12-27-5.md, finding 11. **Evidence** (verified for text and output, confirmed). The fix is `chmod +x <config>/plugins/cache/mk/tool/1.0.0/skills/tool/scripts/bad.sh`; the text says "do not edit the cache". The title is `skill references missing path ${CLAUDE_PLUGIN_ROOT}/reference/missing.md`. The model reads the rule with the placeholder already replaced by a full path, so the two never match. Review point R7 saw the second part by reading.

Report agoge-2026-12-27-5.md, finding 12. **Evidence** (verified, confirmed). The three entries are lines 40 (named pipe in the check script), 44 (tombstones, quoted option value) and 45 (references, hook in exec form). The tag `v0.2.2` holds none of these scripts: `skills/` there has 7 audits, without tombstones and references, and `audit-authoring/scripts/` has only `validate_skill.py`. The hang on a pipe that 0.2.2 does have, in `validate_skill.py`, is still there (F#16).
```

## Tasks

### Phase 0: Texts
- [ ] Correct the changelog. In the `[Unreleased]` section of `CHANGELOG.md`, make the ten edits below. Premise: each old line is found by its quoted start; when one is not there, skip that edit and report it. Acceptance: `rg -c "recognize .docs/dev/project-management|no longer crashes on Python 3.9|a malformed or non-UTF-8 .installed_plugins.json|a stray line such as .-1. or" CHANGELOG.md` finds nothing; `rg "inside a quoted option value|whose argument is a whole shell command|a named pipe in place of a settings" CHANGELOG.md` finds nothing; `rg -c "instead of .dev/local/audit-results/" CHANGELOG.md` prints 1; and `rg -c "so it needs a network connection|inside a plugin install record|is now the stated minimum\.$|checked after you correct it|or .<. is now an error|closed code fence of|broken reference; it is now a warning|other ways to write a path are not checked|only the first word of each command" CHANGELOG.md` prints 9.
  1. Replace the entry that starts with "**audits**: recognize `docs/dev/project-management/`" (it has two lines) with: "- **audits**: the full audit now saves its report to `docs/dev/project-management/audit-results/` in the current project instead of `dev/local/audit-results/`, and audit-spend and audit-frictions save a report there too. A report can hold private text: read it before you commit it."
  2. In the Added entry of `audit-native-parity`, replace "and nothing is changed." with "and nothing is changed. It downloads the public settings list, so it needs a network connection."
  3. Remove these three entries under Fixed, because no released version had the script: "**audit-authoring**: a named pipe in place of a settings, skill, hook or manifest file", "**audit-tombstones**: a retired path inside a quoted option value" and "**audit-references**: a hook in exec form whose argument is a whole shell command".
  4. In the entry "a wrongly typed MCP server field or plugin install record is now reported", replace " or plugin install record is" (with the space before it) with ", or a wrong value inside a plugin install record, is".
  5. Remove the entry "the audit no longer crashes on Python 3.9". Add under Changed: "- **audits**: Python 3.9, the stock macOS `python3`, is now the stated minimum."
  6. Remove the `audit-sessions` entry "a malformed or non-UTF-8 `installed_plugins.json` no longer crashes the analyzer."
  7. In the entry "a frontmatter line such as `name:x`", replace the text from "is now reported" to the end with "is now an error; the other fields are checked after you correct it." In the entry "a closing bracket or quote at the start of a line", replace ", a comment after a tab, or stray text starting with a character such as `.` or `<` no longer makes the skill validator skip every field check." with ", or a comment after a tab no longer makes the skill validator skip every field check, and stray text starting with a character such as `.` or `<` is now an error."
  8. In the entry about the TODO placeholder, replace "when the TODO is quoted as code in `SKILL.md`" with "when the TODO is in inline code or in a closed code fence of `SKILL.md`".
  9. Remove the entry "a stray line such as `-1` or `--flag`". Remove the entry "a link in a skill whose target cannot be checked", and end the entry above it ("a link into a directory the skill validator may not read") with "no longer crashes it or counts as a broken reference; it is now a warning."
  10. In the Added entry "a new check script reports paths", add at the end: " It reads paths that start with `scripts/`, `references/`, `reference/`, `assets/` or a placeholder; other ways to write a path are not checked." In the Added entry about a `bash` or `sh` instruction, add at the end: " It looks at only the first word of each command, not inside loops, conditions or `$(...)`."
- [ ] Complete the requirements in `README.md`. Below the `python3` item add "- `jq` on PATH (used by `audit-frictions` and `audit-mcp-health`)" and "- A network connection for `audit-native-parity`: it downloads the public list of Claude Code settings". Acceptance: `rg -c "^- .jq. on PATH|^- A network connection for" README.md` prints 2.
- [ ] Describe the plugin without a number. Set the plugin `description` in `.claude-plugin/marketplace.json` and the `description` in `.claude-plugin/plugin.json` to "Health-check and audit skills for Claude Code: settings, hooks, secrets and MCP risk, dangling references, retired components, disk hygiene, skills and rules, context and token spend, tool errors, native twins and sessions, plus an orchestrator that builds one remediation plan". Acceptance: `python3 -m json.tool .claude-plugin/marketplace.json` and `python3 -m json.tool .claude-plugin/plugin.json` exit 0, and `rg "6 audit skills" .claude-plugin` finds nothing.
- [ ] Remove the private pointers. Set `HEADER` in `skills/audit-references/scripts/references.py` to "Config surface only. Paths cited in rule text and claims in project memory are not checked here." In `skills/audit-frictions/scripts/audit_frictions.py` set the fix of the hook-blocked finding to "tell the agent in its instructions not to run this command" and the fix of the modified-since-read finding to "several writers edit this file; let one of them own it". Update the header text in `test_references.py` and `HOOK_FIX` and `SHARED_FIX` in `test_audit_frictions_findings.py`. In `skills/audit-frictions/SKILL.md` replace "A `fix` names the precedent mechanism, not a command." (wrapped over two lines) with "A `fix` is advice, not a command." Acceptance: `rg "PRD 00081|precedent" skills` finds nothing, and `uv run --with pytest python -m pytest skills/audit-references/scripts/test_references.py skills/audit-frictions/scripts/test_audit_frictions_findings.py -q` passes.
- [ ] Name the two unseen shapes. In `skills/audit-tombstones/SKILL.md`, add two items at the end of the list below "These are not scanned:": "- a path inside a list, such as `PATH=/gone/tool:/usr/bin`" and "- a path joined to a short option, such as `-f/gone/tool`". Acceptance: `rg -c "a path inside a list|a path joined to a short option" skills/audit-tombstones/SKILL.md` prints 2.

- [ ] Correct `skills/audit-authoring/SKILL.md`. (a) Both `rg --files` commands get `--no-ignore --hidden` after `--files`. (b) After the sentence "Report its findings once:" and its command, add: "The script reads only paths that start with `scripts/`, `references/`, `reference/`, `assets/` or a placeholder, and only the first word of each command in a code line. No finding does not mean that other forms are correct." (c) Replace "Never drop a hit whose path starts with `${CLAUDE_PLUGIN_ROOT}`." (wrapped over two lines) with "Never drop a hit whose path starts with the plugin-root placeholder." (d) In the last section, replace "offer `chmod +x` for non-executable scripts" with "offer `chmod +x` for non-executable scripts of personal skills". Acceptance: `rg -c -e "--files --no-ignore --hidden" skills/audit-authoring/SKILL.md` prints 2, and `rg -c "No finding does not mean|the plugin-root placeholder|scripts of personal skills" skills/audit-authoring/SKILL.md` prints 3.
- [ ] Add `test_plugin_skill_findings_go_to_the_source_repo` (one plugin skill with a dead path and a script without execute bit), watch it fail, then set the fix of each finding of a skill with a plugin root in `run` with `dataclasses.replace`. The functions for one skill do not change. Acceptance: `uv run --with pytest python -m pytest skills/audit-authoring -q` passes.

### Phase 1: Red test
- [ ] Simulate the refused line. In `test_deeply_nested_transcript_line_is_passed_over`, take `monkeypatch` as a second fixture, set `line = _attachment("DEEP")`, and replace the `pytest.raises` control with a `json.loads` that raises `RecursionError` when "DEEP" is in its text and calls the real function for each other text. Keep the transcript and both assertions. Acceptance: `uv run --with pytest python -m pytest skills/audit-context/scripts/test_audit_context_components.py -q -k deeply_nested` passes, and `rg -F '"[" * 100_000' skills/audit-context/scripts/test_audit_context_components.py` finds nothing.

## Success Criteria

- The checks of all tasks pass, and `dev/bin/release-checks` passes.
