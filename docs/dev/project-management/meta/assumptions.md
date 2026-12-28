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
- (Changed by task 7: behind an unknown launcher a quoted path with a space is now kept whole and checked.)

## 7: [D1] Hook reader: words, command strings, addresses, quotes
- A quoted word that starts with a path is one path, unless it holds a script suffix with shell syntax, an operator beside a space, or a new path or `NAME=` behind a space. So prose such as `"/api rejected key, see run.sh"` stays one target.
- A folder name such as `My a=b` is split.
- Inside a command string a sure target becomes unsure; when a path is also an ordinary argument, the command string's reason wins.
- `X=$(pwd)/sub /opt/x` is a known miss: no target is reported, none is false.
- `--rcfile FILE` and `--init-file FILE` before `-c` are not read as options with a value.

## 8: [D1] Config audit: non-file targets, bad hook entries, chmod quoting
- A skipped malformed hook entry produces no finding.
- The non-script-suffix rule applies to any existing non-regular target, whichever launcher runs it.
