## 1: Bound the tombstones file reads and expose its settings scan helpers

- `is_unclear`: `$HOMEDIR` is unclear, because only the exact known variable names are removed first.
- A settings file that is a pipe keeps exit 0 and gives the INFO line "tombstone check incomplete".
- An unusable register keeps the text "cannot use register" in its stderr line.
- `known_dirs` returns the paths that the caller gives. It ignores a `CLAUDE_PROJECT_DIR` value in the environment.
- `resolved_registrations` keeps the order of its input. No test pins the type of its findings.
- The implementor used the existing test file as the specification, and put the changelog line first under Fixed.
