# Test And Slim validate_skill

> Closed 2026-12-27: the code is on master, and PRD 00033 closed the open review findings.

> Source: evolution assessment 2026-07-08, finding C8 (MED); re-verified 2026-07-09: PyYAML at `skills/audit-authoring/scripts/validate_skill.py:16,78` (`import yaml`, then `yaml.safe_load`), `validate_skill()` spans `:53-211` (159 lines), invoked via bare `python3` (`skills/audit-authoring/SKILL.md:37`), and no test file exists for it - the only untested script in an otherwise fully covered repo.
> Target repo: **claude-checkup** plugin (`audit-authoring` skill).
> Prerequisite: PRD 00006, which creates `lib/frontmatter.py` with `fields(text)`. This PRD extends that file.

## Overview

### Problem Statement
`validate_skill.py` is the authoring audit's engine and its weakest part:

1. **Undeclared third-party dependency.** `:16` imports PyYAML - the single non-stdlib import in the whole repo, declared nowhere (no requirements/pyproject exists), and the script runs via bare `python3` (`skills/audit-authoring/SKILL.md:37`). On a machine without PyYAML the authoring audit dies with a raw ModuleNotFoundError traceback instead of a result.
2. **159 lines, zero tests.** `validate_skill()` (`:53-211`) is one function four times the 50-line style budget, parsing hostile third-party SKILL.md content, and it is the only script the 107-test suite does not touch. Regressions here are invisible.
3. **Platform-dependent read.** `:63` calls `skill_md.read_text()` with no `encoding=` - the lone read in the repo without `encoding="utf-8"` - so validation results can differ by locale, and a non-UTF-8 file raises an unhandled exception on some platforms.

### Target Users
The maintainer running `audit authoring` on any machine (including fresh ones without pip installs), and skill authors relying on the validator's verdicts being stable and tested.

### Success Metrics
- The script imports and runs with only the standard library; `rg "import yaml"` over the repo returns nothing.
- `validate_skill()` is an orchestrator of per-concern helpers, each under 50 lines; the `(errors, warnings)` return, exit codes, and `[ERROR]`/`[WARN]`/`[OK]` output strings are unchanged.
- A table-driven `test_validate_skill.py` covers every rule branch; the suite grows by roughly 20+ cases, none skipped.
- `read_text(encoding="utf-8")` everywhere; an unreadable/undecodable SKILL.md yields a clear validation error, not a traceback.
- Frontmatter the built-in parser cannot handle produces a named warning ("frontmatter too complex for the built-in parser"), never a crash and never a silent pass.

### Non-Goals
- Changing any validation rule, threshold, or severity (constants at `:18-21` and the ALLOWED_FIELDS set stay as they are).
- Migrating `audit_context` or `audit-sessions` frontmatter handling (PRD 00006 owns the shared helper's other consumers).
- Declaring PyYAML as a real dependency - the direction is removal, not packaging.

## Functional Decomposition

### Capability: Stdlib-only frontmatter parsing
The validator runs anywhere Python runs.

#### Feature: Frontmatter parse via lib helper
- **Description**: Replace `yaml.safe_load` with `typed_fields(text)`, a second function this PRD adds to `lib/frontmatter.py` (created by PRD 00006, whose `fields(text)` stays unchanged).
- **Inputs**: SKILL.md text, the same input `fields(text)` takes.
- **Outputs**: `typed_fields(text) -> tuple[dict[str, str | bool | int | list[str]] | None, list[str]]`. The dict maps each top-level key to a string (plain, quoted, or block scalar `|`/`>` with chomping variants), a bool (`true`/`false`), an int (plain digits, so wrong-typed fields keep today's verdicts), or a one-level list of strings (`- item` lines, for `allowed-tools`/`paths`). The dict is `None` when the block holds a top-level line that is not `key:` form (not a mapping). The list is the "too complex" signal: the top-level keys whose value lies outside the subset (nested mapping such as `metadata`/`hooks`, anchor or alias, flow mapping or flow sequence); those keys are absent from the dict.
- **Behavior**: constructs beyond the subset never crash: the validator warns "frontmatter too complex for the built-in parser" naming each listed key, and runs the ALLOWED_FIELDS check on the dict keys plus the listed keys. Bootstrap `lib` onto sys.path with the proven `skills/audit-config/scripts/audit_config.py:18-24` pattern.

### Capability: Reviewable validator
Small functions, pinned behavior.

#### Feature: Per-concern split
- **Description**: Break `validate_skill()` into helpers: frontmatter shape, field allowlist, name rules, description rules, typed-field rules (booleans/effort/context/shell/allowed-tools/paths), body checks, reference checks, resource-dir checks.
- **Inputs**: skill path + parsed pieces.
- **Outputs**: each helper appends to `(errors, warnings)`; the orchestrator's public contract is untouched.
- **Behavior**: pure mechanical split; behavior pinned by the Phase 0 characterization tests before the split happens.

#### Feature: Explicit-encoding read
- **Description**: `read_text(encoding="utf-8")` with the failure path handled.
- **Inputs**: SKILL.md bytes.
- **Outputs**: on `OSError`/`UnicodeDecodeError`, one error "SKILL.md could not be read as UTF-8" and a clean exit-1, aligning with the fail-loud contract PRD 00003 establishes.
- **Behavior**: replaces the bare `read_text()` at `:63`.

## Structural Decomposition

### Repository Structure (claude-checkup repo)

```
lib/
├── frontmatter.py                     # created by PRD 00006; this PRD adds typed_fields()
└── tests/test_frontmatter.py          # block-scalar / list / boolean cases live at the lib level
skills/
└── audit-authoring/scripts/
    ├── validate_skill.py              # stdlib-only; split into per-concern helpers; utf-8 read
    └── test_validate_skill.py         # NEW - table-driven coverage of every rule
```

### Module: validate_skill
- **Maps to capability**: Reviewable validator.
- **Responsibility**: SKILL.md structural validation with a stable CLI contract.
- **Exports**: `validate_skill(path) -> (errors, warnings)`; CLI exit 0/1.

### Module: lib/frontmatter
- **Maps to capability**: Stdlib-only frontmatter parsing.
- **Responsibility**: The repo's one frontmatter parser (retires the PyYAML use; parser.py and audit_context migrate under 00006/later).
- **Exports**: `fields(text)` (PRD 00006, unchanged) and `typed_fields(text)` (this PRD, shape in "Feature: Frontmatter parse via lib helper").
- New symbols: `typed_fields`

## Dependency Graph

### Foundation Layer (Phase 0)
- **characterization tests**: No dependencies. Lock current behavior (with PyYAML installed locally) before touching the code.

### Core Layer (Phase 1)
- **stdlib swap + split**: Depends on [characterization tests] to prove the rewrite changes nothing it should not, and on PRD 00006 (prerequisite), which creates `lib/frontmatter.py`.

## Implementation Phases

### Phase 0: Pin current behavior
**Goal**: Every rule branch has a test before any refactor.

**Tasks**:
- [ ] Write `test_validate_skill.py` as a table of fixture skills covering: valid skill; missing SKILL.md; no frontmatter; unclosed fence; non-dict frontmatter; unknown field; bad names (uppercase, leading/trailing/double hyphen, over-length, dir mismatch); missing/overlong/TODO description; multiline `>-` description; wrong-typed booleans, effort, context, shell, allowed-tools, paths; empty body; TODO body; over-500-lines; broken relative reference; reference inside a code fence ignored; empty `scripts/` dir (no deps). Acceptance: all pass against the current PyYAML implementation; count reported with zero skips.

**Exit Criteria**: Characterization suite green on unmodified code; committed before Phase 1 starts.

### Phase 1: Swap, split, harden
**Goal**: Stdlib-only, small functions, same verdicts.

**Tasks**:
- [ ] Extend `lib/frontmatter.py` (created by PRD 00006) with `typed_fields(text) -> tuple[dict[str, str | bool | int | list[str]] | None, list[str]]`, leaving `fields(text)` unchanged (depends on: Phase 0). Acceptance: `lib/tests/test_frontmatter.py` gains table-driven cases for plain, quoted and block scalars (`|`, `>`, `>-`), `true`/`false`, plain digits, a one-level list, a non-mapping block (`None`), and each "too complex" construct (nested `metadata:` map, anchor, flow mapping, flow sequence) listed by key; the existing `fields` tests still pass.
- [ ] Replace `import yaml` with `typed_fields` + sys.path bootstrap; unsupported constructs downgrade to the named warning (depends on: helper). Acceptance: characterization suite still green; a test importing `validate_skill` with `sys.modules["yaml"] = None` (import blocked) passes - observed red against the old code.
- [ ] Split `validate_skill()` into per-concern helpers, each under 50 lines (depends on: swap, same commit series). Acceptance: characterization suite green; no function in the file exceeds 50 lines (checked in review).
- [ ] Add `encoding="utf-8"` and the unreadable-file error path (depends on: split). Acceptance: invalid-UTF-8 fixture yields the clear error and exit 1 - observed red (traceback) against the old code.
- [ ] Update the CI install line if PRD 00007's workflow landed with a PyYAML mention, and re-verify `skills/audit-authoring/SKILL.md:37`'s invocation needs no change (depends on: swap). Acceptance: `rg -n "yaml" ` over the repo shows no import; SKILL.md untouched or corrected.

**Exit Criteria**: Full suite green with the new tests; script runs on a PyYAML-free interpreter; every function within budget.

## Test Strategy

### Critical Scenarios (pytest)
- **No-PyYAML regression**: module imports and validates with `yaml` import blocked - the C8 crash test, red before the fix.
- **Verdict stability**: the full characterization table produces identical (errors, warnings) before and after the rewrite.
- **Block-scalar description**: a `description: >-` folded block parses to the joined string and length checks apply to it.
- **Too-complex frontmatter**: nested `metadata:` maps -> named warning, field-name check still runs, no crash.
- **Encoding**: invalid UTF-8 -> single clear error, exit 1.
- **Reference scanning**: relative link outside code fences flagged; the same text inside a fence ignored (regression guard for the `:194-197` stripping).

## Risks

- **Subset parser under-parses real YAML**: some third-party skill uses a construct the subset misreads silently (not just unsupported-loudly). Mitigation: the lib tests enumerate the subset's edges; anything outside it must route to the "too complex" warning, and the characterization table includes the repo's own eight-plus SKILL.md files as fixtures.
- **Helper collision with 00006**: PRD 00006 creates `lib/frontmatter.py` with `fields(text) -> dict[str, str]`. Mitigation: this PRD only adds `typed_fields` beside it and never changes `fields` or its tests.
- **Contract drift during the split**: a mechanical split can reorder warnings. Mitigation: characterization tests assert full lists, not membership, so ordering changes surface and get decided consciously.
