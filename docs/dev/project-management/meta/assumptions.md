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

## 3: Add the path, frontmatter and journal-line helpers of fix_findings

- `trail` and `settings_lead_inside` need absolute paths; `main` makes both dirs absolute (task 4).
- `trail` adds no step for `..`. A path that ends in `.` or `..` gets the real folder as its last element.
- An error at `hooks`, `skills`, the trash root or the journal also makes `settings_lead_inside` true.
- `journal_line` does not escape or refuse characters: check 1 rejects unsafe paths before the move and in the undo.
- `names_trash_path` is true for a quoted destination anywhere in the line, also as a source.

## 4: Add fix_findings --plan with every by-hand check

- `skills` as a link to the config dir stops the run with exit 1 (settings lead inside), not a by-hand line.
- Check 2: an absent `<config>/hooks` or `<config>/skills` folder makes the target by hand, not "nothing to do".
- Check 5: a `file` value that is not a string counts as another project's file. Its value is not printed.
- Check 6 is literal: a relative word with a `/` that the project does not have (`TOKEN=/x/y`, a URL) is unclear.
- Check 7: a relative candidate also hits when its trail ends in a folder above the target.
- Check 8: the first path that cannot be searched gives the reason, also when other files name the target.
- Check 8: `agents`, `commands` or the project's `.claude/hooks` that is itself a link is searched through the link.
- A missing read permission gives `PermissionError` and its system text, without the path.
- The journal room counts every `trash-path` action of the right form, repeats and absent targets included.
- A repeat of an earlier move is found with `casefold()`.

## 5: Add fix_findings --apply with the trash move and the locked journal

- After a failed step the by-hand list, the `not checked` line and the counts are still printed. The blocked action is not counted as applied.
- `not run:` lists every later action, also those that would be by hand.
- A journal line that failed to write or sync is printed raw as "can be missing": after a failed sync it can be in the file.
- A failure to create the trash folder is a blocked step, as a failed rename.
- An error of the presence check after the rename blocks the step without a journal line, although the item can be in the trash.
- A journal that gets another name between open and lock is not noticed (replaced or deleted ones are).
- The missing last newline is written together with the first new line, so a run without a move keeps the journal bytes.
- An apply that moves nothing can leave a new empty journal.

## 6: Add fix_findings --undo

- Undo output: one line for each journal line (`restored`, `nothing to do`, `not restored`), then a line with the counts.
- An exact second copy of a journal line counts as "another line" that names the trash path: neither copy is restored.
- A link or a file in place of `<config>/hooks` or `<config>/skills` makes the line `not restored`, with its own reason text.
- The journal is decoded as UTF-8 in every locale; other bytes make a line "not a line of this tool" and stop nothing else.
- Undo does not count a missing last newline against the size limit, because it writes nothing.

## 7: Emit a fix manifest from audit-tombstones with --manifest

- The manifest does not hold incomplete checks and malformed register entries; `--manifest` names them on stderr and exits 0.
- With an empty or missing register stderr stays empty, also when a settings file is unreadable: the report shows no finding there.
- One registration that matches several artifacts names the first one; two hooks of one event that match different artifacts give two entries.
- A matching `statusLine` command gives a settings entry with the event `statusLine`, as in the report.
- The order of the stderr lines is not the sorted order of the report.

## 8: Document the fix-findings skill

- README says "the only skill with a script that changes your Claude Code config", not "the only one that changes files": an audit can apply a fix that the user approves, and `audit-prefix` records a baseline.
- The README row sits in the audit table, marked "Not an audit"; the count of audit skills does not change.

## 9: Rework, five review findings in fix_findings (cycle 1)

- Only a failed `os.write` is cut back; a failed `os.fsync` after a whole line keeps the line.
- The project dir check runs after the config dir checks (`no project dir at "<path>"`, exit 2).
- Hand-written journal lines match on the path below the config dir, after any spelling of that dir.
- Task 5's note on a presence check after the rename is replaced: the step now prints the journal line.
