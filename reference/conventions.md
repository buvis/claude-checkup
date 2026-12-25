# Audit conventions

Shared contracts for every claude-checkup audit. Each skill points here instead
of restating these, so the rules live in one place.

## Finding schema

Scripted audits emit findings with this shape (defined in `lib/findings.py`):

```
{ "severity", "title", "fix", "file", "line", "audit" }
```

- `severity`: one of `CRITICAL`, `HIGH`, `MEDIUM`, `LOW`, `INFO`.
- `fix`: a ready-to-apply command or edit (may be empty).
- `file` / `line`: source location, both optional. Render as `file:line`, or
  just `file`, or nothing -- never `file:None`.
- `audit`: which audit produced it (lets the orchestrator group findings).

## Severity meaning

| Severity | Meaning | When to act |
|----------|---------|-------------|
| CRITICAL | Data loss or secret exposure risk | Now |
| HIGH     | Real bug or significant risk | This week |
| MEDIUM   | Maintainability / cleanup | When convenient |
| LOW      | Minor / style / reclaimable | Backlog |
| INFO     | Could not determine, or context only | No action implied |

INFO never implies a fix. In particular, an INFO "could not determine usage" or
"could not resolve path" must never be turned into a deletion suggestion.

## Severity report block

Group findings by severity, most urgent first, and omit any group with zero
findings. Render each finding on one line:

```
- [SEVERITY] {title} ({file}:{line}) — {fix}
```

Drop the `({file}:{line})` part when there is no location. End with the summary
counts. If there are no findings at all, say so plainly (e.g. "Config audit: clean.").

## Script-failure contract

When a skill runs a helper script: capture stdout. If the script exits non-zero,
surface its stderr and stop. Report the audit as FAIL. Never fabricate findings
when the script did not produce them.

## Skipped-input contract

An input that exists but cannot be read or parsed is reported, never silently
dropped: as a Finding where the script emits findings, and as a `skipped` entry
(or count) in the report. Missing files are not findings.

## Consent and safety boundary

Audits report and suggest; they do not change anything on their own.

- Ask before editing settings, rules, memories, or deleting files.
- Present destructive commands (`rm -rf`, settings edits) for the user to review;
  run them only after explicit confirmation.
- Group related fixes so the user can approve them together.
- Never delete or remove based on an INFO "could not determine" finding.

### Reversible cleanup

- Soft delete first: disable or move an item instead of deleting it. Use a hard
  `rm -rf` only for a regenerable cache or on an explicit user request.
- A regenerable cache is rebuilt with no user action and holds nothing
  user-authored. Stale plugin versions and orphaned plugin caches do not count.
- When a finding's `fix` is an `rm -rf` and the item is restorable, never show or
  run that command as written. Show and run the move instead. This also binds
  `audit-claude-config`, which follows this file.
- To disable a skill, rename its `SKILL.md` to `SKILL.md.disabled`. Renaming only
  the folder can leave the skill loaded.
- To disable a rule or a hook, rename the file to `<file>.disabled`. If a settings
  file still names the hook, remove that entry first (a `settings-edit`),
  otherwise the hook fails on every event.
- Move everything else into the trash root and keep its path relative to the
  config dir: `projects/x` goes to `<trash root>/projects/x`.
- Move a target outside the config dir to
  `<trash root>/external/<absolute path without the leading slash>`.
- Never overwrite: move with `mv -n`. If the destination exists, append
  `-<HHMMSS>` to its name. If a settings backup name is taken, use the next second.
  The final destination must be unused before you move, a suffixed one too.
- Check every move: it succeeded only when the source is gone and the destination
  exists. `mv -n` exit 0 proves nothing.
- Before a settings edit, copy the whole file with `cp -p` to the backup path,
  confirm the copy succeeded and the backup exists, then edit. No backup, no edit.
- Use absolute, double-quoted paths in commands and journal lines.
- Do not act on a path that holds a newline, `|`, `"`, `$`, a backtick or a
  backslash. Report it for manual handling.
- A backup or a trashed item can still hold a secret. When an edit removes a
  secret, say so and tell the user to rotate it.
- Never commit the trash root.

### Undo journal

`~/.claude` in the paths below means `$CLAUDE_CONFIG_DIR` when that is set. This
is the config dir. The paths are created on first use.

- Trash root: `~/.claude/_checkup_trash/<YYYY-MM-DD>/`, named by the UTC date of
  the action.
- Settings backup, where `<level>` is `global` or `project`:
  `~/.claude/_checkup_trash/<YYYY-MM-DD>/settings-backup/<HHMMSS>-<level>-<file name>`
- Journal: `~/.claude/checkup-undo-log.md`

Each journal line has this format:

```
- <ISO-8601 UTC> | <kind> | <source> -> <destination> | undo: <command>
```

Take the kind and its undo command from this table, and fill in the real paths:

| kind | source | destination | undo command |
|------|--------|-------------|--------------|
| `disable` | original path | `.disabled` path | `test ! -e "<source>" && mv -n "<destination>" "<source>"` |
| `trash` | original path | path in the trash root (or `projects-archive/`) | `test ! -e "<source>" && mkdir -p "<source parent>" && mv -n "<destination>" "<source>"` |
| `settings-edit` | settings file | backup path | `cp -p "<destination>" "<source>"` |
| `delete` | deleted path | `-` | `none (regenerable)` |

- Write one line per action, only after the action succeeded.
- If the journal append fails, stop all further actions and show the user the
  unwritten line.
- Undo newest first. Restoring a settings backup also reverts every later edit of
  that file.
- If a guarded undo (`test ! -e`) exits non-zero, the original path is occupied.
  Restore the item by hand.
