---
design: skip
lane: full
rework_cap: 3
default_model: opus
model_tier_rationale: the edits are given as final text, but the rework rounds of PRD 00008 and PRD 00026 on this parser each added a regression; the floor covers the rework tasks
ledger: deferred/202612251821-deferred.json
ledger_key: ebf6db2e3e3e 61b766e6d39e fffd286788e2 b7a2c249b322
source_prd: 00026-confine-unreadable-frontmatter-values-v1.md
severity: high
---

# Close The Frontmatter Confinement Gaps

Source: `docs/dev/project-management/reviews/00026-confine-unreadable-frontmatter-values-v1-review-2.md` (F1, F2, F4), deferred at the rework cap of PRD 00026 in batch 202612251821 (stall site cap_regression, rework commits 879421d, 13f09ab, 2004096). This PRD is the promoted form of triage stubs 00033 to 00036 and owns their ledger keys. PRD 00026 and PRD 00008 stay in `hold/` until this PRD is done. PRD 00018 and PRD 00020 wait for this PRD through their eligibility lines. The frontmatter sets the full lane and three review cycles: this parser stalled at the cap twice.

## Overview

### Problem Statement
PRD 00026 is on master with three open HIGH review findings. All three are reproduced on master on 2026-12-27.

1. F2 (2 of 3 reviewers). A plain line that starts with a hyphen, a question mark or a colon ("-1", "--flag", "?query", ":text") between two keys gives the whole-block result `DOCUMENT`. YAML reads such a line as plain text and rejects the block, so the result must be `(None, [])`, as for every other stray text line. `_is_stray` in `lib/frontmatter.py:209-215` decides by the first character alone.
2. F1 (1 of 3, reproduced). The block "allowed-tools: [" / "  [Read" / "]" / "  ]" / "context: thread" gives `DOCUMENT`. `_skip_closers` in `lib/frontmatter.py:107-116` returns the index after the last column-0 closer line, so the indented closer below it is left for the key loop, which cannot read it. The bad `context` value is then not checked.
3. F4 (3 of 3). `_check_references` in `skills/audit-authoring/scripts/validate_skill.py:240-243` ignores every `OSError` outside `MISSING_ERRNOS`. A link into a subdirectory that cannot be entered is not checked, and the validator prints "[OK] Skill is valid!". The rework of PRD 00026 added this silent pass.

### Target Users
Anyone who runs the skill validator of `audit-authoring`, and every audit that reads skill frontmatter through `typed_fields`.

### Success Metrics
- The four stray lines of finding F2 give `(None, [])` after a closed value and after an open value.
- A value closed by a column-0 closer line owns the indented lines below that closer; the keys after it are read.
- A link whose target cannot be checked gives one warning that names the link.
- No other result of `typed_fields` changes: the only existing test whose expected value changes is `test_link_into_unreadable_references_dir_is_not_broken`.

## Functional Decomposition

### Capability: Stray text and closer lines
`typed_fields` reads the two block shapes of F2 and F1 by the YAML rules.

#### Feature: Plain text that starts with a hyphen, a question mark or a colon
- **Description**: `_is_stray` uses the YAML rule for the start of plain text: one of these three characters starts plain text when a character other than a space or a tab follows it.
- **Inputs**: a column-0 line between keys that is not a key line.
- **Outputs**: `(None, [])` for "-1", "--flag", "?query" and ":text"; `DOCUMENT` still for a key-shaped line ("-1: x", "?q: x") and for the document markers "---" and "...".
- **Behavior**: Rename `_DOCUMENT_END` to `_DOCUMENT_MARKER` (one definition, one use) and give the two places exactly this text. Without the marker change, the block of `test_typed_rejects_the_document_for_a_second_opening_fence` would turn into `(None, [])`.

```python
_DOCUMENT_MARKER = re.compile(r"(?:\.\.\.|---)(?:[ \t]|$)")
```

```python
def _is_stray(line: str) -> bool:
    """Tell whether YAML rejects this column-0 line between the keys of a mapping."""
    if line.startswith("- ") or line == "-":
        return True
    if _DOCUMENT_MARKER.match(line):
        return False
    plain = line[0] not in _INDICATORS or (line[0] in "-?:" and line[1:2] not in ("", " ", "\t"))
    return plain and not _has_value_sign(line)
```

#### Feature: Indented lines below a column-0 closer
- **Description**: When a column-0 closer line continues an unread value, the value also owns the indented, blank and comment lines after that closer, up to the next column-0 content line.
- **Inputs**: the lines after a value that was not read.
- **Outputs**: the index of the next column-0 content line that is not a closer line, or the unchanged index when no closer line follows.
- **Behavior**: `_skip_closers` gets exactly this text:

```python
def _skip_closers(lines: list[str], index: int) -> int:
    """Return the index after the lines that continue the value ending at `index`, if a column-0 closer line follows it."""
    end, found = index, False
    while end < len(lines):
        if _CLOSER_LINE.fullmatch(lines[end].rstrip(" \t")):
            found = True
        elif _INDENTED.match(lines[end]) is None and _CONTENT.match(lines[end]):
            break
        end += 1
    return end if found else index
```

#### Feature: Regression cases for the parser
- **Description**: Existing parametrized tests get new cases; no new test function.
- **Inputs**: `lib/tests/test_frontmatter.py`, `lib/tests/test_frontmatter_confinement.py`.
- **Outputs**: 34 new cases that fail before the fix (32 from the stray lines, 2 from the closer lines), and 2 key-shaped cases that pass before and after.
- **Behavior**: (a) In `lib/tests/test_frontmatter.py`, add the line `*("-1", "--flag", "?query", ":text"),` as the last entry of the `STRAY_LINES` list. (b) In `lib/tests/test_frontmatter_confinement.py`, add the two params below as the last entries of the list of `test_typed_lists_the_key_closed_at_column_zero_and_reads_on`. (c) In the same file, add the lines `"-1: x",` and `"?q: x",` after the line `"+1: agreed",` in the list of `test_typed_rejects_the_document_for_a_key_shaped_or_indicator_line`.

```python
        pytest.param(["first: [", "  [Read", "]", "  ]"], id="indented-closer-after-a-column-zero-closer"),
        pytest.param(["first: [", "  [a", "]", "  , b", "  ]"], id="indented-lines-after-the-last-column-zero-closer"),
```

### Capability: Links that cannot be checked
The validator names each link that it could not check.

#### Feature: A warning for an unchecked link
- **Description**: `_check_references` reports an `OSError` that does not mean "missing" as a warning.
- **Inputs**: a link in the skill body whose target gives a permission error or another error outside `MISSING_ERRNOS`.
- **Outputs**: the warning "Reference could not be checked: [(the link path)] - (the error text of the system)". Exit code 0, with the "[OK] Valid with 1 warning(s)" line in place of "[OK] Skill is valid!".
- **Behavior**: The signature becomes `def _check_references(content: str, skill_path: Path, errors: list[str], warnings: list[str]) -> None:` and the call in `validate_skill` passes `warnings` as the fourth argument. The `OSError` branch gets exactly this text:

```python
        except OSError as exc:
            # A target that cannot be checked is not known to be broken.
            if exc.errno in MISSING_ERRNOS:
                errors.append(f"Broken reference: [{ref_path}] - file not found")
            else:
                warnings.append(f"Reference could not be checked: [{ref_path}] - {exc.strerror}")
```

#### Feature: Regression tests for the validator
- **Description**: One new test, and one existing test with a longer expected list.
- **Inputs**: `skills/audit-authoring/scripts/test_validate_skill.py`.
- **Outputs**: both tests fail before the fix and pass after it.
- **Behavior**: In `test_link_into_unreadable_references_dir_is_not_broken` the expected warning list becomes the two strings below, in this order: the directory itself cannot be read, so its link is not checked either. Add the new test directly after that test.

```python
            [
                "Reference could not be checked: [references/a.md] - Permission denied",
                "references/ could not be read: Permission denied",
            ],
```

```python
def test_link_into_an_unreadable_subdirectory_is_reported_as_unchecked(tmp_path: Path) -> None:
    skill = make_skill(tmp_path, skill_text(body="See [a](references/locked/a.md)."))
    locked = skill / "references" / "locked"
    locked.mkdir(parents=True)
    (locked / "a.md").write_text("x")
    locked.chmod(0)
    try:
        if os.access(locked, os.R_OK):
            pytest.skip("this user can read a mode-000 directory")

        assert validate_skill(skill) == (
            [],
            ["Reference could not be checked: [references/locked/a.md] - Permission denied"],
        )
    finally:
        locked.chmod(0o700)
```

## Structural Decomposition

### Repository Structure

```
lib/
├── frontmatter.py                       # _DOCUMENT_MARKER, _is_stray, _skip_closers
└── tests/
    ├── test_frontmatter.py              # four entries in STRAY_LINES
    └── test_frontmatter_confinement.py  # two closer params, two key-shaped lines
skills/
└── audit-authoring/scripts/
    ├── validate_skill.py                # the warning of _check_references
    └── test_validate_skill.py           # one new test, one longer expected list
CHANGELOG.md                             # [Unreleased] / Fixed, in the same commit as each fix
```

### Module: frontmatter (lib)
- **Maps to capability**: Stray text and closer lines
- **Responsibility**: read a strict YAML subset and confine what it cannot read
- **Exports**: `typed_fields`, `fields`, `DOCUMENT` (same signatures; `fields` unchanged)
- New symbols: `_DOCUMENT_MARKER`

### Module: validate_skill (audit-authoring)
- **Maps to capability**: Links that cannot be checked
- **Responsibility**: validate one skill directory and report what it could not check
- **Exports**: `validate_skill` (same signature)
- New symbols: `test_link_into_an_unreadable_subdirectory_is_reported_as_unchecked`

## Dependency Graph

### Foundation Layer (Phase 0)
No dependencies - built first.

- **frontmatter (lib)**: the stray rule and the closer rule, with their test cases.

### Core Layer (Phase 1)
- **validate_skill (audit-authoring)**: No code dependency on Phase 0; it edits other files.

### Integration Layer (Phase 2)
No module: Phases 0 and 1 hold the whole change.

## Implementation Phases

### Phase 0: Foundation
**Goal**: The two block shapes of F2 and F1 give the results that YAML gives.

**Tasks**:
- [ ] Add the cases of "Regression cases for the parser" to `lib/tests/test_frontmatter.py` and `lib/tests/test_frontmatter_confinement.py`, give `_DOCUMENT_MARKER`, `_is_stray` and `_skip_closers` in `lib/frontmatter.py` the text of the two parser features, and add this line under `[Unreleased]` / Fixed in `CHANGELOG.md`: "- **audit-authoring**: a stray line such as `-1` or `--flag` between frontmatter fields is now reported as invalid frontmatter, and nested brackets that close over several lines no longer hide errors in the fields below them." (no deps). Premise: `rg -c "_DOCUMENT_END" lib/frontmatter.py` prints 2 before the change; if it prints another number, re-read the file and report before editing. Acceptance: `uv run --no-project --with pytest python -m pytest lib/tests -q` exits 0 (observed red before the change on 2026-12-27: 34 cases fail, 32 with the ids "-1", "--flag", "?query" and ":text" and 2 with the two new closer ids); `uv run --no-project --with pytest python -m pytest lib/tests -q -k "test_typed_rejects_the_document_for_a_second_opening_fence or test_typed_rejects_the_document_for_a_key_shaped_or_indicator_line"` exits 0; `rg -c "_DOCUMENT_END" lib/frontmatter.py` prints nothing.

**Exit Criteria**: the Acceptance commands hold.

### Phase 1: Core
**Goal**: A link that cannot be checked is named in a warning.

**Tasks**:
- [ ] Change `test_link_into_unreadable_references_dir_is_not_broken` and add `test_link_into_an_unreadable_subdirectory_is_reported_as_unchecked` in `skills/audit-authoring/scripts/test_validate_skill.py`, give `_check_references` in `skills/audit-authoring/scripts/validate_skill.py` the text of "A warning for an unchecked link", and add this line under `[Unreleased]` / Fixed in `CHANGELOG.md`: "- **audit-authoring**: a link in a skill whose target cannot be checked is now reported as a warning instead of being passed in silence." (no deps). Premise: `rg -c '"references/ could not be read: Permission denied"' skills/audit-authoring/scripts/test_validate_skill.py` prints 1 before the change; that expected list grows by one string and nothing is deleted. If it prints another number, re-read the file and report before editing. Acceptance: `uv run --no-project --with pytest python -m pytest skills/audit-authoring/scripts -q -k "test_link_into"` exits 0 (observed red before the change on 2026-12-27: both tests fail); `uv run --no-project --with pytest python -m pytest skills/audit-authoring/scripts -q` exits 0; `python3 skills/audit-authoring/scripts/validate_skill.py skills/audit-authoring` exits 0.

**Exit Criteria**: the Acceptance commands hold.

### Phase 2: Integration
**Goal**: None. Phases 0 and 1 hold the whole change.

**Tasks**:
No tasks.

**Exit Criteria**: `uv run --no-project --python 3.9 --with pytest python -m pytest . -q` exits 0 with no skipped test, and the same command without `--python 3.9` exits 0.

## Test Strategy

### Critical Scenarios
- **Happy path**: "name: a" / "-1" / "context: thread" → Expected: `(None, [])`, and the validator says "Frontmatter must be a YAML dictionary" with exit 1.
- **Edge case**: "allowed-tools: [" / "  [Read" / "]" / "  ]" / "context: thread" → Expected: the key allowed-tools is listed as too complex, and the context value is read and checked.
- **Error case**: a link into a directory of mode 000 → Expected: one "Reference could not be checked" warning, exit 0, never "[OK] Skill is valid!".

## Risks

- **Scope**: this PRD changes three functions and one constant. A result of `typed_fields` for a block shape that this PRD does not name is out of scope, also when it is the `DOCUMENT` result. That result is never silent: the validator prints "frontmatter too complex for the built-in parser" for it.
- **Accepted limit, a line that starts with a tab**: such a line still gives `DOCUMENT` (finding of review 2, MEDIUM). Three tests of PRD 00026 pin that result: `test_typed_rejects_the_document_for_a_tab_in_a_line_outside_the_grammar` (case leading-tab), `test_typed_reports_a_line_that_starts_with_a_tab_and_reads_no_key_from_it` and `test_typed_rejects_the_document_for_a_tab_indented_key_line`. Do not change them here.
- **Two warnings for one cause**: a link into a `references/` directory that cannot be read gives the new warning and the directory warning. Each names a different thing that was not checked, so both stay.
- **A plain line that starts with three hyphens**: the fence pattern ends the block at such a line before `_is_stray` sees it. No case of this PRD uses one.
