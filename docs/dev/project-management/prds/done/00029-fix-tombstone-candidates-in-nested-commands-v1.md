---
design: skip
default_model: sonnet
model_tier_rationale: transcription - the final text of the four functions is given, and a named test case fails loudly on a wrong edit
ledger: deferred/202612251821-deferred.json
ledger_key: 89850a0f8eb3 b48d2e0de5c3
source_prd: 00015-add-audit-tombstones-skill-v1.md
severity: high
---

# Fix Tombstone Candidates In Nested Commands

Source: `docs/dev/project-management/reviews/00015-add-audit-tombstones-skill-v1-review-2.md` (R1), deferred at the rework cap of PRD 00015 in batch 202612251821 (stall site cap_regression). This PRD is the promoted form of triage stubs 00029 and 00030 and owns their ledger keys. PRD 00015 stays in `hold/` until this PRD is done. PRD 00017 waits for this PRD through its eligibility line.

## Overview

### Problem Statement
`audit-tombstones` can report green for a retired path that a hook still names. `_word_candidates` in `skills/audit-tombstones/scripts/tombstones.py:228-233` drops the split pieces of a word when the nested parse of that word holds a shell operator. For the hook command "bash -c 'grep -f"/gone/pidash" input; true'" the nested parse joins the option and its quoted value into "-f/gone/pidash". The candidate "/gone/pidash" is lost, and the dangling registration is not reported. Without "; true" the same command is reported. Reproduced on master on 2026-12-27; the pre-rework commit 66f1ba9 gives the same false green.

### Target Users
Anyone who runs `audit-tombstones` on a config whose hooks wrap a command in a shell (`bash -c`).

### Success Metrics
- A retired path inside a quoted option value of a nested shell command is reported, with and without a shell operator in that command.
- No test of `skills/audit-tombstones/scripts` changes its expected result.

## Functional Decomposition

### Capability: Complete command candidates
Every word of a hook command gives its split pieces as candidates.

#### Feature: Split pieces are always candidates
- **Description**: `_word_candidates` always adds the pieces of the word; the operator flag that switched them off is removed.
- **Inputs**: one word of a hook command, or one args element.
- **Outputs**: the word, its pieces, its values after each "=", and the candidates of its nested parse.
- **Behavior**: The four functions get exactly this text. A spike on 2026-12-27 ran the whole suite with it: every existing test of `skills/audit-tombstones/scripts` passed unchanged.

```python
def _split_words(text: str) -> list[str]:
    """Shell words of `text`, without its unquoted operators."""
    lexer = shlex.shlex(text, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        tokens = list(lexer)
    except ValueError:  # unbalanced quote
        return _UNBALANCED_SPLIT.split(text)
    return [token for token in tokens if not _OPERATOR.fullmatch(token)]


def _text_candidates(text: str, depth: int) -> set[str]:
    return set().union(*(_word_candidates(word, text, depth) for word in _split_words(text)))


def _word_candidates(word: str, source: str | None, depth: int) -> set[str]:
    """Candidates of one word of `source`; an args element has no source."""
    nested = set()
    if depth < MAX_NESTING and word != source and _MAYBE_SHELL.search(word):
        nested = _text_candidates(word, depth + 1)
    pieces = _PIECE_SPLIT.split(word)
    values = {word[match.end():] for match in re.finditer("=", word)}
    return ({word, *pieces} | values | nested) - {""}


def command_candidates(command: str) -> set[str]:
    """Every string in a shell command that may be a path or a program name."""
    return _text_candidates(command, 0)
```

#### Feature: Regression cases
- **Description**: The existing parametrized test `test_shell_syntax_does_not_hide_a_survivor` gets two cases.
- **Inputs**: `skills/audit-tombstones/scripts/test_tombstones.py`.
- **Outputs**: the case with the operator fails before the fix and passes after it; the case without the operator passes before and after.
- **Behavior**: Append these two tuples to the parametrize list of that test, after the "true&&{path}|tee /x" tuple:

```python
    ("/gone/pidash", "bash -c 'grep -f\"{path}\" input; true'"),
    ("/gone/pidash", "bash -c 'grep -f\"{path}\" input'"),
```

## Structural Decomposition

### Repository Structure

```
skills/
└── audit-tombstones/scripts/
    ├── tombstones.py        # the four candidate functions
    └── test_tombstones.py   # two regression cases
CHANGELOG.md                 # [Unreleased] / Fixed, in the same commit as the fix
```

### Module: tombstones
- **Maps to capability**: Complete command candidates
- **Responsibility**: list every string of a hook command that may be a path or a program name
- **Exports**: `command_candidates` (same signature)

## Dependency Graph

### Foundation Layer (Phase 0)
No dependencies - built first.

- **tombstones**: the candidate fix and its two test cases.

### Core Layer (Phase 1)
No module: Phase 0 holds the whole change.

### Integration Layer (Phase 2)
No module: Phase 0 holds the whole change.

## Implementation Phases

### Phase 0: Foundation
**Goal**: A nested shell command no longer hides a retired path.

**Tasks**:
- [ ] Add the two cases of "Regression cases" to `skills/audit-tombstones/scripts/test_tombstones.py`, replace the four functions in `skills/audit-tombstones/scripts/tombstones.py` with the text of "Split pieces are always candidates", and add this line under `[Unreleased]` / Fixed in `CHANGELOG.md`: "- **audit-tombstones**: a retired path inside a quoted option value of a wrapped shell command (`bash -c`) is now reported when the command also holds an operator such as `;`." (no deps). Acceptance: `uv run --no-project --with pytest python -m pytest skills/audit-tombstones/scripts -q -k test_shell_syntax_does_not_hide_a_survivor` exits 0 (observed red before the change on 2026-12-27: the case with "; true" fails); `rg -c "is_command_line|has_operator" skills/audit-tombstones/scripts/tombstones.py` prints nothing; `uv run --no-project --with pytest python -m pytest skills/audit-tombstones/scripts -q` exits 0.

**Exit Criteria**: the Acceptance commands hold.

### Phase 1: Core
**Goal**: None. Phase 0 holds the whole change.

**Tasks**:
No tasks.

**Exit Criteria**: none.

### Phase 2: Integration
**Goal**: None. Phase 0 holds the whole change.

**Tasks**:
No tasks.

**Exit Criteria**: `uv run --no-project --python 3.9 --with pytest python -m pytest . -q` exits 0 with no skipped test, and the same command without `--python 3.9` exits 0.

## Test Strategy

### Critical Scenarios
- **Happy path**: the hook "bash -c 'grep -f"/gone/pidash" input; true'" with the tombstone "/gone/pidash" → Expected: one HIGH "still registered" line.
- **Edge case**: the same hook with the path "/gone/pidashx" → Expected: green (the existing test body checks this for each case).
- **Error case**: a hook with an unbalanced quote → Expected: unchanged, the existing case 'python3 "{path}' still passes.

## Risks

- **More candidates**: every word now gives its pieces, also when its nested parse holds an operator. A piece is a candidate, not a finding: a finding still needs a tombstone pattern that matches it. The existing test `test_only_a_path_and_never_a_command_line_matches_a_glob` passes unchanged with this text.
