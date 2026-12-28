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
