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
- The spill gap recorded here (a tag value, or quotes/brackets hidden in a nested block) is closed by task 6.

## 3: Replace PyYAML in validate_skill with typed_fields

- A `-` directly followed by a letter is plain text (PyYAML agrees), so `name: -demo` keeps its hyphen error. One lib test expectation changed to match.
- One `sys.path.insert` without a `noqa` marker replaces the contract's `_LIB` form (suppression markers are blocked).

## 6: Rework cycle 1, per-key handling of unreadable values

- A value made only of tags or anchors owns the column-0 `- ` lines below it, as in PyYAML.
- A closing bracket without an opening one in a nested block gives DOCUMENT (conservative; PyYAML reads it as text).
- Text of a nested block scalar counts as closed. `{b:'x'}`, a quote after `?`, `!x,y` and `[}` give DOCUMENT because the start of a string is not certain.
- Some invalid YAML gives the too-complex warning, not an error, for example `"a" b` or a second line below a closed quoted value.
