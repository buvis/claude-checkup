---
design: skip
eligibility: test -f docs/dev/project-management/prds/done/00018-fix-audit-accuracy-and-add-dimensions-v1.md && test -f docs/dev/project-management/prds/done/00038-correct-release-notes-before-release-v1.md && test -f docs/dev/project-management/prds/done/00040-count-files-claude-code-loads-v1.md
default_model: opus
model_tier_rationale: the header reader already had two rework rounds that each added a regression; the floor covers the tasks that touch it
---
# The skill validator fails good links and current header fields, passes a broken header, and does not say which line is wrong

Source: agoge runs of 2026-12-27: findings 36 (medium, verified, peggy), 37 (medium, verified, wendy), 38 (medium, unverified, walter and heidi) of 78 in `docs/dev/project-management/audit-results/agoge-2026-12-27.md`; findings 4 (medium, verified, walter), 11 (low, verified, heidi), 26 (low, verified, wendy) of 27 in `docs/dev/project-management/audit-results/agoge-2026-12-27-4.md`; finding 2 (medium, verified, heidi) of 12 in `docs/dev/project-management/audit-results/agoge-2026-12-27-5.md`.

## Problem

- A link to a section (`#setup`, `api.md#errors`), a mail link, a link with a title or a link in angle brackets is called a broken reference. Of 291 skills on the author's disk, 6 hold a section link.
- The link pattern needs 20 seconds for 8 KB of unclosed links, and never ends on 20 KB.
- A header value with a quote that never closes gives only a warning, although Claude Code then loads the skill with empty metadata. Version 0.2.2 gave an error.
- A skill that uses a header field that Claude Code learned later, such as `when_to_use`, fails with an error, although it works.
- For a broken header the message is always "Frontmatter must be a YAML dictionary", with no line. Version 0.2.2 named the line.
- The skill text tells the model to stop on a non-zero exit code. The validator ends with code 1 when it finds an error in a skill, so the audit can stop at the first bad skill with nothing to show.

## Solution

Know the current header fields, and only warn about an unknown one. Read links with one bounded pattern, let the header reader say which line is wrong and why, and tell the skill that code 1 with `[ERROR]` lines is a result.

## Requirements

### Must have
- `when_to_use`, `arguments`, `disallowed-tools` and `background` are allowed fields, and `effort` also takes `xhigh` and a whole number (Claude Code 2.1.358 says: "Either a named level or an integer"); `true`, `1.5` and other texts stay errors. These fields and those of today are the full table of the Claude Code documentation on 2026-12-28.
- An unknown field gives `[WARN] Unknown frontmatter field(s): <names>. Claude Code ignores them` and no longer changes the exit code.
- A link target is read with exactly this pattern on the text without code:

```python
_LINK = re.compile(
    r"""\]\([ \t]*(<[^<>\n]*>|[^()\[\]\s<>]+)(?:[ \t]+(?:"[^"\n]*"|'[^'\n]*'))?[ \t]*\)"""
)
_ADDRESS = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*:|//")
```

- Angle brackets around the target and a section from the first `#` on are removed before the file check. A target that is only a section, or that starts with an address scheme or `//`, is not checked. The message of a broken reference names the path without the section.
- 80 KB of `[a](` is read in less than one second.
- `lib/frontmatter.py` has `invalid_line(text) -> tuple[int, str] | None`: the line number in the file and a reason. The results of `typed_fields` and `fields` do not change.
- The reasons are: `is not a "key: value" line`; `holds ": " or ends with ":" in an unquoted value; put the value in quotes`; `opens a quote that never closes`.
- The first faulty line in the file is reported. For a wrapped value it is the line that holds the `: `.
- For the first two reasons the error is `Frontmatter must be a YAML dictionary: line <n> <reason>`. When no single line is at fault (an empty block, a list, a text), the error stays as it is today.
- For an open quote the error is `Frontmatter is not valid YAML: line <n> opens a quote that never closes`, and the exit code is 1. A value that starts with `"` or `'` has an open quote when neither its own line nor the lines that belong to it hold the closing quote. An escaped `\"` and a doubled `''` do not close it. This rule covers only a top-level value that starts with a quote; a nested, list, flow or tagged value keeps the warning of today. The warning `frontmatter too complex for the built-in parser` for that key stays beside the error. The other fields are still checked, unless the block is also no mapping.
- `skills/audit-authoring/SKILL.md` says that exit code 1 with `[ERROR]` lines on stdout is a result to record, and that the audit goes on with the next skill.

### Nice to have
- None.

## Implementation

### Module: header reader
- **Location**: `lib/frontmatter.py`, `lib/tests/test_frontmatter.py`, `lib/tests/test_frontmatter_confinement.py`
- **Responsibility**: say which header line is invalid, and why
- **Exports**: `invalid_line`
- New symbols: `invalid_line`, `test_invalid_line_names_the_line_and_the_reason`, `test_invalid_line_is_none_for_a_readable_header`, `test_closed_quotes_are_not_open`
- **Risk**: a wrong "open quote" fails a good skill; the rule therefore looks for the closing quote in all lines that belong to the value, after `_skip_closers` has run. Known limit: a quote that closes on a later line at column 0 that looks like a key (`license: x"`) is called open

### Module: validator
- **Location**: `skills/audit-authoring/scripts/validate_skill.py`, `skills/audit-authoring/scripts/test_validate_skill.py`, `skills/audit-authoring/scripts/test_validate_skill_unchecked_links.py`, `skills/audit-authoring/SKILL.md`, `CHANGELOG.md`
- **Responsibility**: check links and report header errors
- **Exports**: none new
- New symbols: `_LINK`, `_ADDRESS`, `when_to_use`, `arguments`, `background`, `xhigh`, `test_current_header_fields_are_allowed`, `test_unknown_field_is_a_warning`, `test_section_address_title_and_bracket_links_are_not_broken`, `test_missing_file_with_a_section_is_broken`, `test_unclosed_links_are_read_fast`, `test_open_quote_is_an_error_and_other_fields_are_checked`, `test_header_error_names_the_line`
- **Risk**: a path with a bare space or a parenthesis is no longer read as a link; Markdown does not read it as one either (a space) or needs angle brackets

### Dependencies
- header reader: No dependencies (foundation)
- validator: Depends on [header reader]

## Test Strategy

Run a test file with `uv run --with pytest python -m pytest <file> -q`. The two patterns were tried on 2026-12-27 in a scratch clone: the suites of `audit-authoring` and `audit-context` passed (296 tests), and 80 KB of each of seven hostile texts took less than 2 ms. Tests that compare the old header message for one bad line get the line and the reason: `stray_text_line_after_keys`, `unquoted_colon_in_description`, `unquoted_colon_in_name` and `glued_colon_is_not_a_key` in `test_validate_skill.py`. Tests that expect an error for an unknown field expect the warning. `test_closed_quotes_are_not_open` holds a closing quote alone at column 0, a value that ends with an escaped backslash before its quote, and a wrapped line that starts with `#`.

The evidence of finding 38 is in part inferred: the exit code and the streams were observed, the effect on a model was not. Evidence of the findings, as the runs recorded it:

```text
Report agoge-2026-12-27.md, finding 36. **Evidence** (verified, confirmed). `[a](` repeated on one line: 2 KB 0.35 s, 4 KB 2.5 s, 8 KB 20 s, 20 KB stopped after 90 s. The master repeated 2 KB and 4 KB.

Report agoge-2026-12-27.md, finding 37. **Evidence** (verified, confirmed). `description: "Use when abc` with no closing quote. Old: `[ERROR] Invalid YAML in frontmatter`, rc 1. New: `[OK] Valid with 1 warning(s)`, rc 0. `claude plugin validate` says that this skill "loads with empty metadata". Eight broken shapes changed this way.

Report agoge-2026-12-27.md, finding 38. **Evidence** (unverified, suspected). Observed: rc 1, stdout `[ERROR] No YAML frontmatter found`, stderr empty. A missing folder gives the same code. What a model does with it was not run.

**Downgraded:** heidi claimed verified for exit code and streams only; the effect on the audit, which the title states, was inferred by both lanes.

Report agoge-2026-12-27-4.md, finding 4. **Evidence** (verified, confirmed). A valid skill with `[Setup](#setup)` and `[Errors](references/api.md#errors)`: `[ERROR] Broken reference: [#setup] - file not found`, `[ERROR] Broken reference: [references/api.md#errors] - file not found`, rc 1. The master repeated it.

Report agoge-2026-12-27-4.md, finding 11. **Evidence** (verified, confirmed). `description: Use for X. Examples: a, b, c. Note: never delete` gave only `[ERROR] Frontmatter must be a YAML dictionary`, rc 1. The real client lists the skill. The master repeated both. No other field is checked in that run.

Report agoge-2026-12-27-4.md, finding 26. **Evidence** (verified, confirmed). A header with a stray `--flag` line. 0.2.2: `while scanning a simple key ... line 3, column 1: --flag`. Now: `[ERROR] Frontmatter must be a YAML dictionary`.

Report agoge-2026-12-27-5.md, finding 2. **Evidence** (verified, confirmed). Each gives rc 1: `[ERROR] Unknown frontmatter field(s): when_to_use`, `[ERROR] Unknown frontmatter field(s): arguments`, `[ERROR] effort must be one of ['high', 'low', 'max', 'medium'], got 'xhigh'`. The client puts the `when_to_use` text in its skill list and expands `/fixbug 123 main` to `Fix 123 on main.` (both repeated by the master). Its debug log names `xhigh` and whole numbers as valid (seen by heidi only).
```

## Tasks

### Phase 0: Links and fields
- [ ] Add the three link tests, watch them fail, then read links with `_LINK` in `_check_references`. Acceptance: `uv run --with pytest python -m pytest skills/audit-authoring -q` passes with `test_section_address_title_and_bracket_links_are_not_broken`, `test_missing_file_with_a_section_is_broken` and `test_unclosed_links_are_read_fast`.
- [ ] Add the two field tests, watch them fail, then extend `ALLOWED_FIELDS` and `EFFORT_VALUES`, accept a whole number as `effort`, and make an unknown field a warning. Acceptance: `uv run --with pytest python -m pytest skills/audit-authoring -q` passes.

### Phase 1: Header
- [ ] Add `invalid_line` with its three tests (depends on: Phase 0). Keep one parse for both functions: move the body of `typed_fields` into a helper that also returns the line and the reason. Acceptance: `uv run --with pytest python -m pytest lib/tests/test_frontmatter.py lib/tests/test_frontmatter_confinement.py -q` passes, and no expected value of an existing `typed_fields` test changes.
- [ ] Add `test_header_error_names_the_line` and `test_open_quote_is_an_error_and_other_fields_are_checked`, watch them fail, then use `invalid_line` in `_parse_frontmatter` (depends on: previous task). Acceptance: `uv run --with pytest python -m pytest skills/audit-authoring -q` passes.

### Phase 2: Texts
- [ ] In `skills/audit-authoring/SKILL.md`, replace the sentence below the `validate_skill.py` command that starts with "Per the script-failure contract" with: "Exit code 1 with `[ERROR]` lines on stdout is a result: record the lines and go on with the next skill. Any other non-zero exit code, a traceback on stderr, or a run without the line `Validating skill:` is a failure; then follow the script-failure contract in `${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`." Acceptance: `rg -c "is a result: record the lines" skills/audit-authoring/SKILL.md` prints 1.
- [ ] Add to `CHANGELOG.md` under Fixed: "- **audit-authoring**: links to a section, mail links, links with a title and links in angle brackets are no longer called broken references, and many unclosed links no longer hang the skill validator." and "- **audit-authoring**: the skill validator knows the header fields `when_to_use`, `arguments`, `disallowed-tools` and `background`, the effort `xhigh` and a number as effort, and only warns about an unknown field." The header messages need no entry while the frontmatter entries of PRDs 00026 and 00033 are under `[Unreleased]`, because 0.2.2 named the line; when they are in a released section, add: "- **audit-authoring**: a header value with a quote that never closes is an error again, and header errors name the line and the reason." (depends on: Phase 1). Acceptance: `rg -c "links to a section, mail links|knows the header fields .when_to_use." CHANGELOG.md` prints 2.

## Success Criteria

- The checks of all tasks pass, and `dev/bin/release-checks` passes.
