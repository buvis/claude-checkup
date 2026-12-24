## 1: Characterization tests for validate_skill on unmodified code

- The multiline `>-` case is covered twice: a short valid one, and a long one whose "401 chars" warning shows that the lines are joined.
- A few boundary and valid cases were added beyond the listed table (all typed fields valid, exactly 500 lines, description over 250).
- "All of them are found" means every match of `skills/*/SKILL.md`, with at least one.
- The test imports `validate_skill` directly and relies on pytest's default import mode.

## 2: Add typed_fields strict-grammar parser to lib/frontmatter.py

- Unclosed flow values are judged by YAML rules (DOCUMENT), not by the last character.
- `&`/`*` values with odd quotes or unbalanced brackets give DOCUMENT; `[a] x` makes only the key too complex.
- A colon-free block containing `{` or a `?` line gives DOCUMENT, not `None`.
- A list item with a badly quoted value gives DOCUMENT.
- Known gap: contrived spills (a tag value, or quotes/brackets hidden in a nested block) can make the next column-0 key read wrongly. Needs a contract change.

## 3: Replace PyYAML in validate_skill with typed_fields

- A `-` directly followed by a letter is plain text (PyYAML agrees), so `name: -demo` keeps its hyphen error. One lib test expectation changed to match.
- One `sys.path.insert` without a `noqa` marker replaces the contract's `_LIB` form (suppression markers are blocked).
