# Route audit-sessions Through The Shared lib

> Source: evolution assessment 2026-07-08, findings C2 (HIGH) + C9 (MED); layout and imports re-verified 2026-07-09 (`~/.claude/plugins` holds `cache/`, no `installed/`).
> Target repo: **claude-checkup** plugin (`audit-sessions` skill).

## Overview

### Problem Statement
audit-sessions is the only scripted skill not built on `lib/` (its imports are pure stdlib: `skills/audit-sessions/scripts/parser.py:8-15`, `skills/audit-sessions/scripts/analyze.py:10-24`; no sys.path bootstrap). Being an island has concrete costs:

1. **C2 - the skill inventory misses every plugin skill.** `load_skill_inventory` globs `plugins/installed/*/skills/*/SKILL.md` (`skills/audit-sessions/scripts/parser.py:332-333`), but the real layout is `plugins/cache/<marketplace>/<plugin>/<version>/skills/` (`lib/plugins.py:3-6`; verified live - the glob returns 0 on the reference machine). About 45 of 77 installed skills are invisible, so the `skill_usage` output (`invoked`, `never_invoked`; `skills/audit-sessions/scripts/analyze.py:586-589`) and every skill-effectiveness finding are computed against a fraction of reality. `audit_context._scan_plugins` (`skills/audit-context/scripts/audit_context.py:92-107`) already enumerates correctly via `lib.plugins`; audit-sessions never adopted it.
2. **Ignores `CLAUDE_CONFIG_DIR`.** `skills/audit-sessions/scripts/analyze.py:596` defaults `--claude-dir` to `.claude` under `Path.home`, hardcoding what `lib/claude_paths.config_dir()` (`:29-32`) exists to prevent.
3. **C9 - reimplemented helpers.** `_parse_ts` (`skills/audit-sessions/scripts/parser.py:162-170`) duplicates `_parse_iso` (`lib/claude_paths.py:63-67`); the inline JSONL loop (`json.loads` per line, `skills/audit-sessions/scripts/parser.py:303-315`) duplicates `iter_jsonl` (`lib/claude_paths.py:70-85`) except it tracks line numbers; `_FRONTMATTER_RE` + `_yaml_field` (`skills/audit-sessions/scripts/parser.py:325` on) is the repo's third frontmatter parser.

### Target Users
The maintainer running session intelligence who needs "never invoked" verdicts computed over the full skill inventory, and future maintainers who should fix path logic in one place.

### Success Metrics
- The inventory includes plugin skills from the real cache layout (active version only) plus personal skills; on the reference machine the count rises from ~32 to ~77.
- `analyze.py` honors `CLAUDE_CONFIG_DIR` via `claude_paths.config_dir()`.
- `_parse_ts`, the inline JSONL loop, and the frontmatter regex pair are gone from `parser.py`, replaced by shared `lib` helpers.
- A cache-layout fixture test fails against the old glob and passes after.

### Non-Goals
- Changing any detection heuristic (C6 correction-token and C7 rejection false positives are separate findings, untouched).
- Migrating `audit_context` or `validate_skill.py` onto the new frontmatter helper (PRD 00008's territory; this PRD only creates the helper and moves parser.py onto it).
- Reporting per-line JSONL parse errors (PRD 00003).

## Functional Decomposition

### Capability: Correct skill inventory
Count skills where they are installed.

#### Feature: Cache-layout enumeration
- **Description**: Build the inventory from `lib.plugins.read_installed_plugins` + `enumerate_plugins`, mirroring `audit_context._scan_plugins`.
- **Inputs**: the config dir.
- **Outputs**: `SkillMeta` per personal skill (`skills/*/SKILL.md`, unchanged) and per plugin skill in each plugin's **active** cached version.
- **Behavior**: stale cached versions are ignored; a plugin without an active version contributes nothing (orphan caches are audit-filesystem's business).

#### Feature: Config-dir resolution
- **Description**: Default `--claude-dir` from `claude_paths.config_dir()`.
- **Inputs**: environment (`CLAUDE_CONFIG_DIR`) or home fallback.
- **Outputs**: identical CLI surface, correct default.
- **Behavior**: explicit `--claude-dir` still wins.

### Capability: One implementation per helper
Shared logic lives in `lib/`, once.

#### Feature: Public ISO parser
- **Description**: Promote `claude_paths._parse_iso` to public `parse_iso` (keep a private alias for existing callers) and use it in `parser.py`.
- **Inputs**: ISO-8601 strings, `Z`-suffixed included.
- **Outputs**: `datetime | None` - byte-for-byte the old `_parse_ts` contract.
- **Behavior**: pure rename + reuse; equivalence pinned by test.

#### Feature: Numbered JSONL iteration
- **Description**: Add `iter_jsonl_numbered(path) -> Iterator[tuple[int, dict]]` beside `iter_jsonl` and route `parse_session`'s loop through it.
- **Inputs**: a session .jsonl path.
- **Outputs**: `(line_no, obj)` pairs; malformed lines skipped as today.
- **Behavior**: whole-file `OSError`/`UnicodeDecodeError` must remain distinguishable so `parse_session` can keep returning `None` (and PRD 00003 can count it) - `iter_jsonl_numbered` raises `OSError`/`UnicodeDecodeError` to the caller; `parse_session` catches both and returns `None`.

#### Feature: Shared frontmatter fields
- **Description**: Extract the minimal frontmatter-field parser into `lib/frontmatter.py`.
- **Inputs**: SKILL.md text.
- **Outputs**: `fields(text) -> dict[str, str]` covering the `name`/`description` extraction `parser.py` performs today.
- **Behavior**: stdlib only; parser.py's `_FRONTMATTER_RE`/`_yaml_field` are deleted in favor of it.

## Structural Decomposition

### Repository Structure (claude-checkup repo)

```
lib/
├── claude_paths.py            # parse_iso public; iter_jsonl_numbered added
├── frontmatter.py             # NEW - minimal frontmatter-field extraction
└── tests/
    ├── test_claude_paths.py   # numbered-iteration + parse_iso equivalence
    └── test_frontmatter.py    # NEW
skills/
└── audit-sessions/scripts/
    ├── analyze.py             # lib bootstrap (audit_config.py:18-24 pattern); config_dir default
    ├── parser.py              # inventory via lib.plugins; helpers replaced by lib imports
    ├── conftest.py            # ensure lib on sys.path for tests
    └── test_analyze.py        # cache-layout fixture regression test
```

### Module: parser (audit-sessions)
- **Maps to capability**: both - consumes lib instead of restating it.
- **Responsibility**: Transcript parsing and inventory loading only; zero path/format logic of its own.
- **Exports**: unchanged (`parse_session`, `load_skill_inventory`, dataclasses).

### Module: lib/claude_paths
- **Maps to capability**: One implementation per helper.
- **Responsibility**: The one ISO-8601 parser and the one JSONL iterator for every audit.
- **Exports**: `parse_iso(s)` (with the private `_parse_iso` alias kept), `iter_jsonl_numbered(path)` beside `iter_jsonl`.
- New symbols: `parse_iso`, `iter_jsonl_numbered`

### Module: lib/frontmatter
- **Maps to capability**: One implementation per helper.
- **Responsibility**: Frontmatter field extraction for every audit that reads SKILL.md files.
- **Exports**: `fields(text)`.

## Dependency Graph

### Foundation Layer (Phase 0)
- **lib additions**: `parse_iso` promotion, `iter_jsonl_numbered`, `lib/frontmatter.py`. No dependencies.

### Core Layer (Phase 1)
- **audit-sessions migration**: Depends on [lib additions]. Bootstrap, inventory swap, helper deletion.

## Implementation Phases

### Phase 0: Grow lib
**Goal**: Every helper audit-sessions needs exists in `lib/`, tested.

**Tasks**:
- [ ] Promote `_parse_iso` to `parse_iso` in `lib/claude_paths.py` (alias kept) with an equivalence test against `_parse_ts`'s documented cases (`Z` suffix, invalid, None) (no deps). Acceptance: test enumerates the cases; lib suite green.
- [ ] Add `iter_jsonl_numbered` with file-level failure distinguishable from per-line skips (no deps). Acceptance: tests cover valid lines, malformed line skipped with correct numbering, unreadable file signaled.
- [ ] Create `lib/frontmatter.py` with `fields(text)` covering fenced frontmatter + single-line `key: value` extraction as parser.py does today (no deps). Acceptance: table-driven tests incl. no-frontmatter, unclosed fence, quoted values.

**Exit Criteria**: New lib helpers merged with tests; no consumer changed yet; full suite green.

### Phase 1: Migrate audit-sessions
**Goal**: The island joins the mainland; plugin skills become visible.

**Tasks**:
- [ ] Bootstrap `lib` onto sys.path in `analyze.py`'s entry (pattern: `skills/audit-config/scripts/audit_config.py:18-24`) and in the scripts' `conftest.py` for tests (depends on: Phase 0). Acceptance: `python3 analyze.py --help` works from any cwd; suite green.
- [ ] Replace the `plugins/installed` glob in `load_skill_inventory` with `read_installed_plugins` + `enumerate_plugins`, active version only (depends on: Phase 0). Acceptance: cache-layout fixture test - `plugins/cache/<mkt>/<plugin>/<ver>/skills/x/SKILL.md` + `installed_plugins.json` -> skill in inventory; a stale version's skill absent; test observed red against the old glob.
- [ ] Default `--claude-dir` from `claude_paths.config_dir()` (depends on: bootstrap task). Acceptance: test with `CLAUDE_CONFIG_DIR` set (monkeypatch) resolves to it.
- [ ] Delete `_parse_ts`, the inline JSONL loop, and `_FRONTMATTER_RE`/`_yaml_field` from `parser.py`; import the lib helpers (depends on: Phase 0). Acceptance: `rg "fromisoformat|_FRONTMATTER_RE|_yaml_field" parser.py` empty; behavior pinned by existing test_analyze suite staying green.

**Exit Criteria**: Inventory on the reference machine includes plugin skills (~77 total); no duplicated helper remains; 107+ tests green.

## Test Strategy

### Critical Scenarios (pytest)
- **Cache-layout regression** (the C2 test): fixture cache + manifest -> plugin skill visible; red on old code.
- **Active-version selection**: skill present only in a stale version -> not inventoried.
- **CLAUDE_CONFIG_DIR honored**: env set -> analyze targets it.
- **parse_iso equivalence**: `2026-01-01T00:00:00Z`, offset forms, garbage, `None` all match old `_parse_ts` outputs.
- **Numbered iteration**: line numbers survive blank/malformed lines; whole-file failure distinguishable.
- **Frontmatter fields**: name/description extraction matches old `_yaml_field` on the repo's own SKILL.md files.

## Risks

- **Denominator jump changes reports**: `never_invoked` will grow sharply once 45 hidden skills appear. That is the fix, but flag it in the CHANGELOG entry so the first post-fix report is not read as a regression.
- **Import bootstrap fragility**: `parser.py` is imported by `analyze.py`; only the entry point and conftest may touch sys.path, or test collection breaks. Mitigation: copy the proven `skills/audit-config/scripts/audit_config.py:18-24` pattern and keep `parser.py` bootstrap-free.
- **Collision with 00003**: 00003 touches `analyze.py` (counter). Mitigation: diffs are disjoint.
