# Design: Test And Slim validate_skill (PRD 00008)

## Architecture fit

Deterministic audit logic stays in `skills/audit-authoring/scripts/`; the shared parser stays in `lib/`, imported as a top-level module after a sys.path bootstrap (capsule invariants). No new layer, no new dependency. CI (`.github/workflows/test.yml`) installs only pytest and names no PyYAML, so it needs no edit.

## Module placement

- Edit `lib/frontmatter.py`: add `typed_fields`, `DOCUMENT` and private helpers. `fields` and `_FENCE` unchanged.
- Edit `lib/tests/test_frontmatter.py`: add `typed_fields` cases.
- Edit `skills/audit-authoring/scripts/validate_skill.py`: drop `yaml`, bootstrap `lib`, split, UTF-8 read.
- New `skills/audit-authoring/scripts/test_validate_skill.py`. No conftest: pytest's default rootdir insertion puts the test's directory on `sys.path`, and the script bootstraps `lib` itself.
- `skills/audit-authoring/SKILL.md` unchanged (the CLI is the same).
- `CHANGELOG.md`: `Fixed` entry under `[Unreleased]`, in the same commit as each user-visible change.

## Interfaces & contracts

```python
# lib/frontmatter.py  (already has `from __future__ import annotations`)
DOCUMENT = ""  # marker in the second element: the whole block is too complex
def typed_fields(text: str) -> tuple[dict[str, str | bool | int | list[str] | None] | None, list[str]]: ...
```

Write the type inline; no module-level alias (a runtime `A | B` alias breaks Python 3.9 importers). A `None` value (empty, `~`, `null`) is a refinement of the PRD type: it must stay distinct from `""`, and the key stays in the dict for the unknown-field check.

**Principle: a strict positive grammar. Only the forms below are read. Nothing else is guessed, and nothing else is an error.**

Outcomes:
- `(dict, [keys])`: read; listed keys are too complex and absent from the dict.
- `({}, [DOCUMENT])`: some line is outside the grammar. Parsing stops; nothing else is reported.
- `(None, [])`: only input that PyYAML rejects or reads as a non-mapping: (a) no line other than blank and comment lines; (b) the first such line starts with `- `, or no line of the block contains `:`; (c) a one-line plain value (comment removed, no indented continuation) that contains `: ` or ends in `:`.

Block: `_FENCE.match(text)`. No match returns `({}, [])`. If the closing `---` is followed by anything other than spaces up to a newline or end of text, return `({}, [DOCUMENT])`. A tab, or a control character other than newline, anywhere in the block also returns `({}, [DOCUMENT])`.

Lines of the block:
1. blank, or comment (`^ *#`): skipped.
2. key line, column 0: `^([A-Za-z][A-Za-z0-9_-]*):(?: +(.*?))? *$`. The value part is classified below.
3. continuation: indented lines (and column-0 `- ` items) that follow a key line.
4. anything else -> DOCUMENT. This covers quoted, explicit `? `, `-x:` and `<<` keys, flow or indented root mappings, `---`/`...` lines, and `name : x`.

Scalar classification (inline value or list item), after quote handling:
- starts with `'`: must match `^'((?:[^']|'')*)'(?: +#.*)?$` -> str, `''` becomes `'`. No match -> DOCUMENT.
- starts with `"`: must match `^"([^"\\]*)"(?: +#.*)?$` -> str. No match (backslash, unterminated, trailing text) -> DOCUMENT.
- otherwise: a captured value starting with `#` is empty (the key regex has already consumed the spaces before it), and counts as empty for the block-scalar, continuation and multi-line rules too. Else remove a ` #...` comment and strip; then, in this order:
  - empty, `~`, `null|Null|NULL` -> `None`
  - `yes|Yes|YES|true|True|TRUE|on|On|ON` -> True; `no|No|NO|false|False|FALSE|off|Off|OFF` -> False
  - `^[-+]?(0|[1-9][0-9]{0,17})$` -> int
  - starts with `[` and ends with `]`, or `{` and `}`, or starts with `&` or `*` -> that key is too complex (one line only; an unclosed `[`/`{` -> DOCUMENT)
  - first character is not a letter (any script), `_`, `(`, `/` or `$` (digits that are not the int form, floats, dates, `.inf`, `=`, `<<`, `?`, `-`, `!` tags, `%`, `@`, ...) -> that key is too complex, whatever else the value contains
  - contains `: ` or ends in `:` -> outcome (c) for a key line; key too complex for a list item
  - otherwise -> str
  - amendment (work phase): `-` immediately followed by a letter also counts as a str start (PyYAML reads `-demo` as text), so the leading-hyphen name rule keeps firing

Block scalars: value part `^[|>][+-]?(?: +#.*)?$`. Any other value starting with `|` or `>` -> that key is too complex. Body = the following lines that are blank or indented; base = indent of the first non-blank one. A non-blank body line indented less than base -> DOCUMENT. In a `>` block a more-indented line, or in any block a spaces-only line longer than base, -> key too complex. Raw text = body lines minus base, each ending `\n` except a line that is the last line of the frontmatter; `>` joins adjacent non-blank lines with a space and each blank line becomes `\n`. Chomping: `-` strips trailing newlines; clip keeps one `\n` if raw ends with one; `+` keeps raw. No body -> `""`.

Empty value part with continuation (blank and comment lines ignored):
- every continuation line is `^( *)- +(.+)$` at one shared indent (0 allowed) and every item classifies as str -> `list[str]`;
- otherwise (nested map, non-str item, bare `-`, deeper nesting) -> key too complex; the indented lines are consumed. If a consumed line has an odd number of `"` or of `'`, or unbalanced `[]`/`{}`, -> DOCUMENT (a construct may spill into column 0). A column-0 bare `-` belongs to the key and makes it too complex.
- no continuation -> `None`.

A non-block, non-empty value followed by an indented non-comment line -> DOCUMENT (multi-line scalar). This check runs before classification, so it also overrides outcome (c).

A repeated key: last wins, but too complex is sticky (listed once, in file order, absent from the dict).

```python
# validate_skill.py  (add `from __future__ import annotations`)
_LIB = Path(__file__).resolve().parents[3] / "lib"   # as in audit_config.py
if str(_LIB) not in sys.path:
    sys.path.insert(0, str(_LIB))
from frontmatter import DOCUMENT, typed_fields  # noqa: E402
```

`validate_skill(skill_path: Path) -> tuple[list[str], list[str]]` keeps its contract. The validator keeps its own two fence checks and its regex (for the body offset). Helpers, each under 50 lines, appending to the lists, called in today's order:

- `_read_skill_md(skill_md: Path, errors) -> str | None`
- `_parse_frontmatter(content, errors, warnings) -> tuple[dict, list[str], int] | None` (frontmatter, complex_keys, body start); fence checks, too-complex warning, unknown-field check
- `_check_name(frontmatter, skill_path, errors, warnings)`
- `_check_description(frontmatter, complex_keys, errors, warnings)`
- `_check_typed_fields(frontmatter, errors)` (booleans, effort, context, shell, allowed-tools, paths)
- `_check_body(content, body_start, warnings)` (empty, TODO, line count)
- `_check_references(content, skill_path, errors)`
- `_check_resource_dirs(skill_path, warnings)`

Messages:
- `OSError`/`UnicodeDecodeError` from `read_text(encoding="utf-8")`: error `SKILL.md could not be read as UTF-8`, exit 1.
- `None` mapping: error `Frontmatter must be a YAML dictionary`; `Invalid YAML in frontmatter: ...` disappears.
- too complex: one warning `frontmatter too complex for the built-in parser: <k1>, <k2>`; for DOCUMENT the name shown is `<whole block>`.
- unknown-field check on `set(dict) | (set(complex_keys) - {DOCUMENT})`.
- no `Missing description` warning when `complex_keys` holds `description` or `DOCUMENT`.

All other strings, constants, `ALLOWED_FIELDS` and exit codes are unchanged.

## Rework amendment, review cycle 1 (R1 to R6)

This section wins over "Interfaces & contracts" where they differ. The PRD is the authority: a value the parser cannot read costs its own key, not the block.

"Closed" means that no quote or bracket can still be open at the end of the value's own lines. Quotes inside a plain value are ordinary characters; a bracket, a comma or a hash inside a closed quoted string is text; a ` #` outside quotes starts a comment. When it is not certain that the value is closed, the outcome stays DOCUMENT.

1. A filled, non-block value owns the indented lines below it (blank and comment lines between them too). A column-0 `- ` or bare `-` line does not belong to a filled value, except to a value made only of `&x`/`!x` words (comment removed), which owns those lines as an empty value does (`tags: !!seq` then `- a` is valid YAML).
   - Plain start (letter, `_`, `(`, `/`, `$`, or `-` plus a letter) with indented content lines: the key is too complex. If one of its lines, comment removed, contains `: ` or ends in `:`, the result is `(None, [])` (PyYAML rejects it).
   - Any other start with indented content lines: the key is too complex if raw value plus lines are closed, else DOCUMENT.
2. A one-line quoted value outside the readable forms (backslash escapes, text after the closing quote): the key is too complex if closed, else DOCUMENT. Same for a list item: the list's key.
3. A value that starts with `[`, `{`, `&`, `*` or `!`: the key is too complex if closed, else DOCUMENT. The check sees the text before comment removal.
4. A value that starts with `|` or `>` but is not a readable marker (`>2`, `|2-`, `> text`): the key is too complex, and the blank and indented lines below it are consumed, whatever they contain.
5. A nested block below an empty value: the key is too complex if the lines together are closed, else DOCUMENT. An apostrophe between two word characters (`it's`) opens nothing. A closing bracket without an opening one stays DOCUMENT (conservative).
6. A column-0 line that is not a key line, once every earlier value is closed: `(None, [])` when it is a `- ` item, a bare `-`, or a plain line (starts with a letter, digit, `_`, `(`, `/`, `$`, or `-` plus a letter) with no `:` outside its comment. PyYAML rejects all of these. Every other such line stays DOCUMENT (`...`, `? x`, `{}`, quoted or spaced keys, `<<:`, `name:x`): some of them are valid YAML.

Scan for "closed" (`_is_closed`): one left-to-right pass over the key's own lines that knows whether it is in plain text, a flow value, a quoted string or a nested block scalar (whose text opens nothing). A quoted string counts only where YAML starts a token. Quotes and brackets left in plain text must be even or balanced (apostrophes between word characters excluded). Removing strings by a token-position pattern alone was rejected: a quote after a comma in plain text would hide an open bracket. An uncertain position gives DOCUMENT: a quote glued to a `:` after an unquoted flow key, a quote after `?`, a tag with a quote, bracket or comma, mismatched bracket pairs.

## Data flow

`SKILL.md` bytes -> UTF-8 read (or one error) -> fence check -> `typed_fields` -> mapping/too-complex handling -> per-concern checks -> `(errors, warnings)` -> `main` prints and exits.

## Reuse inventory

- `lib/frontmatter.py` `_FENCE`: same regex the validator uses today; reuse for the block match. `fields()` returns strings only and must not change.
- `skills/audit-config/scripts/audit_config.py:18-24`: lib bootstrap pattern.
- `conftest.py` (root): puts `lib/` on the path for tests.
- A second typed or YAML-like parser: nothing found, greps tried: `rg -i "yaml|frontmatter|block scalar" -g "*.py"` (only `audit_context._split_frontmatter`, which counts words, and `parser.py`, which calls `fields`).

## Alternatives considered

1. Smallest diff: wrap `import yaml` in `try/except ImportError`. The audit still does not run without PyYAML; the PRD requires removal.
2. Vendor PyYAML: full fidelity, thousands of lines of third-party code to carry.
3. A permissive subset parser with a list of rejected constructs. Tried in this doc's first run: three review dispatches kept finding constructs that fell through.
4. **Chosen:** a strict positive grammar beside `fields`. Cost: more frontmatter is reported "too complex" than strictly necessary. Gain: a small contract that fails safe.

## Risks & edge cases

- Silent misread is the main risk. Before commit, run a throwaway differential check (a script in `docs/dev/tmp/`) of `typed_fields` against `yaml.safe_load` over the lib test inputs, synthetic first-character/comment/list/chomping values, and every SKILL.md under `~/.claude/plugins/cache`: `None` only when `safe_load` raises or returns a non-dict; otherwise each returned value equals PyYAML's, or the key or DOCUMENT is listed.
- Accepted verdict changes, all a former error or value now the warning: any YAML outside the grammar, including multi-line plain or quoted values and double-quoted backslashes (only that key's length and TODO checks are skipped), flow lists, values starting with a digit or punctuation, unknown keys inside a DOCUMENT block, and most YAML syntax errors.
- Skills with `metadata:`/`hooks:` maps get one warning. PRD-mandated.
- Likely next changes: `audit_context` and `parser.py` moving to `typed_fields`; new allowed fields. Neither is boxed in.
- No state, no migration; rollback is a revert.

## Test strategy outline

- Phase 0 first, on unmodified code: table of fixture skills asserting full `(errors, warnings)` lists for every branch in the PRD list, including multiline `>-`; for the unquoted `a: b` case assert only that errors are non-empty (the message changes). CLI tests for exit codes and `[ERROR]`/`[WARN]`/`[OK]`/`[FAIL]` lines. Push it together with the swap (CI has no PyYAML).
- Each `SKILL.md` under `skills/*/` yields no errors and no too-complex warning.
- `lib/tests`: table cases per contract bullet, each outcome, literal expected values.
- New, red against old code: import with `sys.modules["yaml"] = None`; invalid UTF-8 fixture gives the one error.
- `rg "import yaml"` returns nothing (tests do not import yaml either).

## Review log

First run (result: failed, 3 blockers open after dispatch 3; contract then rewritten as a strict grammar):
- run 1 dispatch 1 (claude): 0 cardinal sins, 2 blockers. run 1 dispatch 2 (codex): 0 cardinal sins, 6 blockers. run 1 dispatch 3 (codex): 0 cardinal sins, 3 blockers (fence prefix, marker collision, explicit-key mapping).

Second run:
- non-blocker R1: U+2028/U+2029/U+FFFE/U+FFFF pass through; return DOCUMENT, split on `\n` only.
- non-blocker R2: block scalar with only blank body lines: `""` for clip/strip, too complex for `+`.
- non-blocker R3: `{}` and `? x` first lines give `None` (send to DOCUMENT); keys `on`/`yes`/`true`/`null` stay strings, unlike PyYAML.
- non-blocker R4: column-0 `-` after a non-empty value part must be DOCUMENT; a comment-only value part is empty.
- non-blocker R5: key regex is quadratic on long space runs; rstrip first, match `(?: +(.*))?$`.
- non-blocker R6: scope the `rg "import yaml"` check to `-g "*.py"`.
- question R7: strip only spaces (`strip(" ")`).
dispatch 1 (claude): cardinal-sin 0, blocker 0, non-blocker 6, question 1
- non-blocker R8: `---\n---` misses the fence regex and returns `({}, [])`; PyYAML reads an empty document as `None`.
- non-blocker R9: an unterminated quote yields DOCUMENT, so other key errors are not reported (warning only).
- question R10: in folded blocks an interior run of N blank lines gives exactly N newlines; test leading, interior and trailing runs.
dispatch 2 (codex): cardinal-sin 0, blocker 2, non-blocker 2, question 1
dispatch 3 (codex): cardinal-sin 0, blocker 0, non-blocker 0, question 0
