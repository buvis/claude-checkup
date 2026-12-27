## 2: Count against the real context window and bound input reads

- Tess: the report key `window`, the JSON output on stdout and `main()` returning 0 were taken from running the current CLI.
- Ivan: ran only the named test file, not the contract's whole-directory command.

## 3: Count rules, imports and SessionStart output

- The rule label keeps the extension (`rules/x.md`), like the existing memory labels.
- The 20 MB budget is a module-level counter (`_input_bytes`) that `run` resets; it is not thread-safe.
- Project memory listing goes through `_list_dir`, so the entry limit applies there.
- An unresolvable import is recorded as the joined unresolved path, not the raw text.
- `os.O_NONBLOCK` does not exist on Windows (the contract mandates it).

## 5: Ignore quoted TODO markers in the skill validator

- Tess: TODO cases are one-liners in `CASES`, to keep the test file under 800 lines.
- Tess: unclosed fences, unmatched backticks, indented blocks and multi-line spans are unspecified and not tested.
