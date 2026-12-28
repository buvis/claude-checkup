## 1: Bound the tombstones file reads and expose its settings scan helpers

- `is_unclear`: `$HOMEDIR` is unclear, because only the exact known variable names are removed first.
- A settings file that is a pipe keeps exit 0 and gives the INFO line "tombstone check incomplete".
- An unusable register keeps the text "cannot use register" in its stderr line.
- `known_dirs` returns the paths that the caller gives. It ignores a `CLAUDE_PROJECT_DIR` value in the environment.
- `resolved_registrations` keeps the order of its input. No test pins the type of its findings.
- The implementor used the existing test file as the specification, and put the changelog line first under Fixed.

## 2: Add the fix manifest parser, the classifier and the schema document

- A string target for `remove-settings-entry` is accepted by the parser and classified widening.
- `classify("trash-path", ...)` is narrowing for any target: the parser is the guard for the target type.
- An empty `file` or `allow` string still counts as a string, so the entry classifies narrowing. It is by hand in any case.
- `ManifestError` messages name the position and the broken rule, never the text of the manifest.
- The full suite has one expected failure until task 4: `test_build_payload.py` wants a `__main__` block in `fix_findings.py`.
