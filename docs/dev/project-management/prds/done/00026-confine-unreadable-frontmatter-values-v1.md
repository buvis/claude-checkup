---
design: skip
lane: full
default_model: opus
model_tier_rationale: a rule change inside a regex grammar - a wrong turn degrades silently on rare YAML shapes
ledger: deferred/202612241520-deferred.json
ledger_key: 8e4f1e215b9d edb3f8c80f48 3cc373ddaac4 118b81afbc23 6c682a68e3af
source_prd: 00008-test-and-slim-validate-skill-v1.md
severity: high
---

# Confine An Unreadable Frontmatter Value To Its Own Key

> Closed 2026-12-27: the code is on master, and PRD 00033 closed the open review findings.

Source: `docs/dev/project-management/reviews/00008-test-and-slim-validate-skill-v1-review-2.md` (R1 to R5), deferred at the rework cap of PRD 00008 in batch 202612241520 (stall site cap_regression). This PRD is the promoted form of triage stubs 00026 to 00030 and owns their ledger keys. PRD 00008 stays in `hold/` until this PRD is done. The frontmatter sets the full lane: this parser failed two rework rounds, so it gets the whole review loop, not the one-rework fast track that the classifier would pick.

## Overview

### Problem Statement
`typed_fields` in `lib/frontmatter.py` gives up on the whole frontmatter block when one value looks open. It then returns an empty dict and the `DOCUMENT` marker. `skills/audit-authoring/scripts/validate_skill.py` prints one warning, runs none of its field checks and exits 0, so real errors in the same file are hidden. Four cases, all reproduced on master on 2026-12-25:

1. A nested value with an odd quote: a `metadata` map that holds "the users' guide" or a 5" disk.
2. A tab inside a quoted string.
3. A top-level line "name:x". YAML reads it as plain text, so the block is not a mapping, and the validator must fail with "Frontmatter must be a YAML dictionary".
4. A closed flow list: "allowed-tools: [Bash(git:*), Read]". This one is a regression from the cycle 1 rework of PRD 00008.

Root cause: the parser copies a leniency of PyYAML. PyYAML lets a quoted scalar or a flow collection of a top-level key continue on a line at column 0. A value that "may be open" can then run into the next keys, so the parser discards everything. Two rework rounds narrowed "may be open" with more patterns, and each round left or added cases. PRD 00008 specified something simpler: the too-complex list names top-level keys, and those keys stay out of the dict. It has no whole-block marker for a value.

Fifth finding (2 of 3 reviewers): an unreadable `scripts/`, `references/` or `assets/` directory ends the validator in a PermissionError traceback (`skills/audit-authoring/scripts/validate_skill.py:243`).

### Target Users
Skill authors who run the validator, and PRDs 00018 and 00020, which build new checks on `typed_fields`.

### Success Metrics
- An unreadable value lists its own key, and every other key is still read and checked. The four cases above give the results of the "Value confinement" table.
- `DOCUMENT` is returned only when the block cannot be delimited or a top-level key cannot be read.
- The validator reports an unreadable resource directory in one warning line, with no traceback.

## Functional Decomposition

### Capability: Value confinement
A column-0 key line always starts a new key. YAML 1.2 requires the continuation lines of a top-level value to be indented, so the rule holds for every valid block.

#### Feature: An unreadable value lists only its key
- **Description**: `typed_fields` never returns `DOCUMENT` because of a value.
- **Inputs**: frontmatter text.
- **Outputs**: the typed fields and the list of too-complex keys, as PRD 00008 specified.
- **Behavior**: The lines of a key are its own line and the indented lines below it. When the value cannot be read (open or odd quote, open bracket, flow collection, nested map, tag, anchor, unreadable block scalar), the key goes into the too-complex list and reading continues at the next column-0 line. Expected results (block lines are separated by " / "):

| Block | Result |
|---|---|
| name: x / metadata: / (2 spaces)title: the users' guide / context: thread | name and context read; too complex: metadata |
| name: x / allowed-tools: [Bash(git:*), Read] / context: thread | name and context read; too complex: allowed-tools |
| first: [a, b / last: end | last read; too complex: first |
| name: demo / description: "first / context: thread" | name read, context reads as the text thread"; too complex: description |

  The last row is the one difference from PyYAML, which reads both lines as one description. It is a documented limit: the block is invalid in YAML 1.2, and the validator then reports the context value, which points the author at the broken quote.

#### Feature: A tab inside a value
- **Description**: A tab no longer discards the block.
- **Inputs**: a block with a tab character.
- **Outputs**: the value, or its key in the too-complex list.
- **Behavior**: A tab inside a one-line single-quoted or double-quoted value is content: the block "description: (double quote)first(tab)second(double quote) / context: thread" reads both keys. A tab anywhere else in the lines of a key lists that key as too complex. The other forbidden control characters keep the `DOCUMENT` result.

#### Feature: Plain text between keys is not a mapping
- **Description**: `_is_stray` treats a column-0 line as plain text when it has no value sign.
- **Inputs**: a column-0 line that is not a key line.
- **Outputs**: `(None, [])` for plain text; `DOCUMENT` for a line that may be a key the parser cannot read.
- **Behavior**: A line that starts as plain text and holds no colon-space and no final colon is stray, also when it holds a colon inside ("name:x", "just http://x"). The result is `(None, [])` wherever the line stands, after an open value too. A column-0 line outside the key grammar that can still be a YAML key (quoted key, explicit key, flow mapping, a key with a space before the colon) keeps the `DOCUMENT` result, because no key name can be listed for it.

### Capability: Validator robustness

#### Feature: Unreadable resource directory
- **Description**: `_check_resource_dirs` survives a directory it cannot list.
- **Inputs**: a skill whose `scripts/`, `references/` or `assets/` directory raises OSError on listing.
- **Outputs**: one warning "(directory)/ could not be read: (reason)"; exit code unchanged by it.
- **Behavior**: catch OSError around the listing, append the warning, and continue with the next directory.

## Structural Decomposition

### Repository Structure

```
lib/
├── frontmatter.py                    # value confinement, tab rule, stray rule
└── tests/
    ├── test_frontmatter.py           # rewritten whole-block cases, new table cases
    └── test_frontmatter_limits.py    # timing cases follow the new reading path
skills/
└── audit-authoring/scripts/
    ├── validate_skill.py             # unreadable resource directory warning
    └── test_validate_skill.py        # end-to-end cases: real errors survive an unreadable value
CHANGELOG.md                          # [Unreleased] / Fixed, in the same commit as each fix
```

### Module: frontmatter (lib)
- **Maps to capability**: Value confinement
- **Responsibility**: read the typed top-level fields of a frontmatter block
- **Exports**: `typed_fields`, `fields`, `DOCUMENT` (same signatures; `fields` unchanged)

### Module: validate_skill (audit-authoring)
- **Maps to capability**: Validator robustness
- **Responsibility**: validate one skill directory and report errors and warnings
- **Exports**: `validate_skill` (same signature)

## Dependency Graph

### Foundation Layer (Phase 0)
No dependencies - built first.

- **frontmatter (lib)**: value confinement and the stray rule.

### Core Layer (Phase 1)
- **frontmatter (lib)**: the tab rule. Depends on [Phase 0] (it reuses the per-key confinement).
- **validate_skill (audit-authoring)**: Depends on [frontmatter (lib)] for the end-to-end cases.

### Integration Layer (Phase 2)
- **validate_skill (audit-authoring)**: the resource directory warning. No dependency on the parser.

## Implementation Phases

### Phase 0: Foundation
**Goal**: An unreadable value costs one key, never the block.

**Tasks**:
- [ ] Confine unreadable values in `lib/frontmatter.py` and delete the code that only served the whole-block fallback for values (no deps). Premise: `rg -c "\[DOCUMENT\]\)" lib/tests/test_frontmatter.py` prints 14 before the change; these assertions pin the old verdict and are rewritten to the new result, not deleted. If it prints another number, re-read the file and report before editing. Acceptance: the four rows of the "Value confinement" table pass as new parametrized cases in `lib/tests/test_frontmatter.py` (observed red before the change: each returns the `DOCUMENT` result); `rg -c "may_spill|_is_closed" lib/frontmatter.py` prints nothing; the Fixed entry is in `CHANGELOG.md`.
- [ ] Apply the stray rule in `_is_stray` of `lib/frontmatter.py` (depends on: the task above). Acceptance: new cases in `lib/tests/test_frontmatter.py` assert `(None, [])` for "name:x" alone, for "name:x" after two valid keys, for "just http://x" after two valid keys, and for a plain-text line after an open value (observed red before the change); the quoted-key, explicit-key and space-before-colon cases still assert the `DOCUMENT` result.

**Exit Criteria**: `uv run --no-project --with pytest python -m pytest lib/tests/test_frontmatter.py lib/tests/test_frontmatter_limits.py -q` exits 0.

### Phase 1: Core
**Goal**: Tabs follow the same per-key rule, and the validator shows the gain end to end.

**Tasks**:
- [ ] Apply the tab rule in `lib/frontmatter.py` (depends on: Phase 0). Acceptance: new cases in `lib/tests/test_frontmatter.py` assert that a tab inside a double-quoted and a single-quoted one-line value is read as content with the next key intact, and that a tab in a plain value, in a comment and in a block scalar lists only that key (observed red before the change); the other control characters still assert the `DOCUMENT` result.
- [ ] Add end-to-end cases to `skills/audit-authoring/scripts/test_validate_skill.py` (depends on: Phase 0). Acceptance: a skill whose frontmatter holds "context: thread" beside each of the first three table rows yields the context error and exit 1 (observed red before the change: exit 0); a skill with "name:x" yields "Frontmatter must be a YAML dictionary" and exit 1.

**Exit Criteria**: the tests named in this phase pass.

### Phase 2: Integration
**Goal**: The validator survives an unreadable resource directory.

**Tasks**:
- [ ] Guard the directory listing in `_check_resource_dirs` of `skills/audit-authoring/scripts/validate_skill.py`, with the Fixed entry in `CHANGELOG.md` (no deps). Acceptance: a test in `skills/audit-authoring/scripts/test_validate_skill.py` makes the listing of `assets/` raise PermissionError (monkeypatch, so it also runs as root) and asserts one "could not be read" warning and no exception (observed red before the change: PermissionError).

**Exit Criteria**: `uv run --no-project --with pytest python -m pytest . -q` exits 0 with no skipped test; `python3 skills/audit-authoring/scripts/validate_skill.py skills/audit-authoring` exits 0.

## Test Strategy

### Critical Scenarios
- **Happy path**: frontmatter with a closed flow list for allowed-tools and an invalid context → Expected: the context error, exit 1, one too-complex warning that names allowed-tools.
- **Edge case**: an unterminated quote whose next line is a key line → Expected: the documented limit of the table, never a traceback, never a silent pass.
- **Error case**: "name:x" as the only line → Expected: "Frontmatter must be a YAML dictionary", exit 1.

### Hand-off after the batch
1. Run `git mv docs/dev/project-management/prds/hold/00008-test-and-slim-validate-skill-v1.md docs/dev/project-management/prds/done/` and commit. PRDs 00018 and 00020 wait for this PRD only, so this step is bookkeeping.

## Risks

- **Difference from PyYAML**: a top-level quoted value or flow collection that continues at column 0 reads differently (last table row). YAML 1.2 rejects such a block, and no skill in this repo holds one: the Exit Criteria run the validator over a repo skill, and the suite's repo-skills fixture test covers the rest.
- **Rewritten tests weaken coverage**: the premise pins the count of whole-block assertions, and each one is rewritten to a concrete new result, so a deleted case shows in review as a lower count.
- **Timing tests**: `lib/tests/test_frontmatter_limits.py` measures the patterns that this PRD deletes. Keep a timing case for the new reading path (a long closed flow value and a long quoted value) so that a quadratic pattern cannot return unseen.
