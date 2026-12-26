## 1: Confine an unreadable frontmatter value to its own key

- `metadata:` followed by a column-0 `-x: 1` stays DOCUMENT, as a key line outside the grammar.
- All stray lines after an open value give `(None, [])`, including the dash items.
- In the `open-item` row the column-0 item `- 'open` still belongs to `tags: !!seq`.
- The changelog scope is `**audit-authoring**`, matching the existing validator entries.
- Pat LOW, left open: `test_typed_returns_none_for_a_stray_line_after_an_open_value` duplicates the closed-value test.

## 2: Apply the stray rule in _is_stray

- "name :x" (space before the colon, none after) is stray plain text.
- The comment is removed before the colon check.
- "#" without a space before it does not start a comment.
- Pat LOW, left open: `test_typed_returns_none_for_a_stray_first_line_before_a_key` partly repeats a parametrized case.

## 3: Apply the tab rule

- A column-0 comment with a tab belongs to no key and is skipped (the PRD says "in a comment").
- A tab in a quoted list item lists the key as too complex.
- The tab rule wins over the invalid-plain-value rule: `a: b: c<TAB>d` lists `a`.
- A stray column-0 text line with a tab still gives `(None, [])`.
- A line that starts with a tab, outside a key's lines, gives DOCUMENT.
- Tab also counts as a separator after `-`, `&x` and `:` (no tests).
- Pat LOW, left open: the `_has_unquoted_tab` docstring does not say why the exemption is safe.

## 4: Cover unreadable values end to end

- The `name:` row uses `demo` instead of `x`, so that no other name error appears.
- The unclosed-list case also reports the unknown field `first`.
- The old tagged-quote case now expects the documented limit (PRD table row 4), not a whole-block warning.

## 5: Survive an unlistable resource directory

- "(reason)" is `OSError.strerror`, not `str(exc)`.
- The order of the warnings between directories is not part of the contract.
- An OSError from `is_dir()` gives the same "could not be read" warning (no test).
- Pat LOW (4, test style only), left open.

## 6: Close five confinement gaps (rework cycle 1)

- A closer line is any line of `]`, `}`, quotes, spaces and commas, with an optional comment; it need not match the opener.
- A key that is too complex only because of a tab also takes a following closer line (no test).
- `...` at column 0 still rejects the document.

## 7: Link into an unreadable directory (rework cycle 1)

- Outside `scripts/`, `references/` and `assets/`, a target that cannot be checked is silent (Pat LOW).
- Also repaired task 5's listing test, which failed on Python 3.9 and 3.10 (CI versions).

## 8: Tab test placement (rework cycle 1)

- Block scalar tests moved to `lib/tests/test_frontmatter_block_scalars.py`.
