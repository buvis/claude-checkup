## 1: shared JSONL helpers (PRD 00006)

- "Physical line" means newline-delimited (U+2028 does not split).
- Junk around a timestamp gives None; input without a time zone is unspecified.
- `_parse_iso` is the same object as `parse_iso`.
- The platform honours the C locale as non-UTF-8.

## 2: shared frontmatter field parser

- `from frontmatter import fields` resolves like the `plugins` import.
- A block marker with no indented lines gives ""; a blank or one-space indent ends the block.
- A value that only starts with the marker is literal; a line without a colon is ignored.
- An empty value is kept and counts as first.

## 3: parser uses the lib helpers

- `message_count` stays the last usable 1-based physical line number.
- `earliest`/`latest` are time-zone aware or None; a numeric timestamp is ignored.
- A row with a bad timestamp is still usable; a valid row then invalid UTF-8 gives None.
- CLI JSON keys are on stdout; `--help` contains `--claude-dir`.

## 4: plugin inventory from the cache and CLAUDE_CONFIG_DIR

- `main()` prints the report to stdout and returns normally.
- A blank `name:` counts as empty; a `{}` manifest means no plugins.
- The lib signatures are as given to the implementor.
