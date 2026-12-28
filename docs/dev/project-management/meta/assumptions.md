## 1: Move the hook command reader to lib
- The reader's names that other modules use are public; the change is a rename only.
- Exclusion rules match whole path parts.
- `references.py` imports the reader below its `sys.path` bootstrap (ruff E402; release checks not yet run).

## 2: Cut text behind a hook target path and add skip_excluded
- An exec-form `bash -c` command keeps a `bash` entry with an unrecognized reason.
- URL and shell-syntax checks in `exec_targets` read the cut head.
- A cut that leaves no slash marks the launch target as empty.
- A `-c` option anywhere after a shell word marks a command string.
- `is_excluded` reads the launched program before the cut.
- `/opt/run  --token=X` (two spaces) may keep a trailing space in the target (not run; no leak).

## 3: Add script_paths to the hook reader
- "Real path" means the expanded path under `<home>/.claude`, not a symlink-resolved one; `..` is checked on the text only.
- A longer variable name (`$HOMEBREW`) is a different variable and is not checked.
- The double quote is one of the unchecked characters.
- A path that leaves `.claude` through `..` and comes back gives one path.

## 4: Use script_paths in the references audit
- An absolute `<HOME>/.claude/...` target gets both candidates; skill dependencies are looked up only in the config dir.

## 5: Read config audit hooks through the shared reader
- A stat error other than "missing" ends the lookup and reports only the unreadable file.
- Behind an unknown launcher (`uv run`) a quoted path with a space is split and not checked (reader limit; the `uv run` test cases use paths without spaces).
