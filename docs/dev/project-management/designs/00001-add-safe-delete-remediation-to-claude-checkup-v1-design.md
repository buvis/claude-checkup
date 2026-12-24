# Design: Reversible cleanup and undo journal

## Architecture fit

Prose contract only. `reference/conventions.md` is the shared layer both audits
already obey; the two SKILL.md remediation steps point at it. Deterministic audit
scripts stay unchanged (capsule invariant: judgment and remediation live in SKILL.md).

## Module placement

- Edit `reference/conventions.md`: "Consent and safety boundary" section.
- Edit `skills/audit-filesystem/SKILL.md`: Step 2 safety paragraph and Step 4.
- Edit `skills/audit-config/SKILL.md`: Step 3.
- Edit `skills/audit-claude-config/SKILL.md`: the consent-boundary citation line only.
- Edit `CHANGELOG.md`: `[Unreleased]` / Added.
- New `lib/tests/test_cleanup_contract.py`: pins the contract strings.

## Interfaces & contracts

`<config dir>` is `$CLAUDE_CONFIG_DIR` when set, else `~/.claude`. Each of the
three strings marked (once) appears on exactly one line of `conventions.md`.

- trash root: `~/.claude/_checkup_trash/<YYYY-MM-DD>/` (UTC date of the action)
- settings backup (once): `~/.claude/_checkup_trash/<YYYY-MM-DD>/settings-backup/<HHMMSS>-<level>-<file name>`, `<level>` is `global` or `project`
- journal (once, the only mention of the file name): `~/.claude/checkup-undo-log.md`
- journal line (once): `- <ISO-8601 UTC> | <kind> | <source> -> <destination> | undo: <command>`
- paths are created on first use.

Kinds:

| kind | source | destination | undo command |
|------|--------|-------------|--------------|
| `disable` | original path | `.disabled` path | `test ! -e "<source>" && mv -n "<destination>" "<source>"` |
| `trash` | original path | path in the trash root (or `projects-archive/`) | `test ! -e "<source>" && mkdir -p "<source parent>" && mv -n "<destination>" "<source>"` |
| `settings-edit` | settings file | backup path | `cp -p "<destination>" "<source>"` |
| `delete` | deleted path | `-` | `none (regenerable)` |

Rules:

- Soft delete first. Hard `rm -rf` only for regenerable caches or an explicit user request. A regenerable cache is one that is rebuilt with no user action and holds nothing user-authored; stale plugin versions and orphaned plugin caches do not count.
- An `rm -rf` in a finding's `fix` field is never shown or run as written for a restorable item; show and run the move instead. This lives in `conventions.md`, which `audit-claude-config` follows.
- A move succeeded only when the source is gone and the destination exists; `mv -n` exit 0 proves nothing. A guarded undo that exits non-zero means the original path is occupied: restore by hand.
- Skills, hooks, rules become `.disabled`. A skill: rename its `SKILL.md` to `SKILL.md.disabled` (renaming only the folder can leave it loaded). A rule or hook: rename the file to `<file>.disabled`. A hook still named in a settings file: remove that entry first (a `settings-edit`), else it fails on every event.
- Everything else moves into the trash root, keeping its path relative to the config dir (`projects/x` goes to `<trash root>/projects/x`). A target outside the config dir goes to `<trash root>/external/<absolute path without the leading slash>`.
- Never overwrite: use `mv -n`; when the destination exists, append `-<HHMMSS>` to its name. A settings backup whose name exists takes the next second.
- Commands and journal lines use absolute, double-quoted paths. A path holding a newline, `|`, `"`, `$`, a backtick or a backslash is not acted on; report it for manual handling.
- Settings edit: copy the whole file (`cp -p`) to the backup path, confirm the copy exists, then edit. No backup, no edit.
- Write one line per action, only after the action succeeded. If the journal append fails, stop all further actions and show the user the unwritten line.
- Undo newest first: restoring a settings backup also reverts every later edit of that file.
- A backup or trashed item can still hold a secret. When the edit removes a secret, say so and tell the user to rotate it. Never commit the trash root.

`audit-filesystem` Step 4: the script's `rm -rf` fix strings for stale plugin
versions and orphaned plugin caches are not run or offered as written; offer the
grouped trash moves instead (Step 2 report shows the move, not the `rm -rf`).
Orphan project configs: move to `projects-archive/` or the trash root, no
deletion offer; kind `trash`. Stale memories: trash move; remove its `MEMORY.md`
index line, and tell the user to re-add the line if they undo. Keep confirmation
and grouping.

`audit-config` Step 3: name the settings-backup path and
`checkup-undo-log.md`; back up, edit, journal as `settings-edit`.

Citation path: a bare `reference/conventions.md` resolves against the working
directory and fails for an installed plugin. In `audit-filesystem` Step 4,
`audit-config` Step 3 and the consent-boundary line of
`skills/audit-claude-config/SKILL.md` (about line 84), write
`${CLAUDE_PLUGIN_ROOT}/reference/conventions.md` (the spelling PRD 00018 chose;
its other citations stay PRD 00018's work). So `audit-claude-config` gets that
one-line edit, superseding "with no edit" above and the Module placement list.
The contract test asserts this spelling in all three files.

## Data flow

Finding -> grouped proposal -> user confirms -> soft delete (or backup then edit)
-> journal line -> report the lines written. Undo: user runs the `undo:` command.

## Reuse inventory

- `reference/conventions.md` "Consent and safety boundary": extend; both skills already point at it.
- `lib/claude_paths.py:29` `config_dir()`: the same `CLAUDE_CONFIG_DIR` rule the prose states; no code calls needed.
- Trash/journal/backup code: nothing found, greps tried: `trash|journal|undo|disabled|backup|archive|soft.?delete|rm -rf` over the repo outside `docs/`.

## Alternatives considered

1. Smallest diff: add one "prefer moving over deleting" bullet. Rejected: PRDs 00009 and 00017 need exact paths and line format.
2. Chosen: full contract in `conventions.md`, two skills point at it. The extra size buys one shared, testable format.
3. A helper script doing moves and journaling. Rejected: that is PRD 00017.

## Risks & edge cases

- Trash grows; nothing empties it. Accepted here (no new scanning).
- `checks_plugins.py` still emits `rm -rf` fix strings; the skill text overrides them. PRD 00009 covers only orphan project configs.
- Next changes: PRD 00009 (fix text to archive-or-trash, matches this contract), PRD 00017 (scripts this contract).
- Single maintainer owns operation; the journal and the report are the observability.

## Test strategy outline

`lib/tests/test_cleanup_contract.py`: each (once) string occurs on exactly one
line of `conventions.md`; `audit-config` SKILL.md names `settings-backup` and
`checkup-undo-log.md`; `audit-filesystem` SKILL.md names the journal and no
longer says "`rm -rf` commands for stale plugin versions". Text is
whitespace-normalized before substring checks (the SKILL.md wraps lines); the
(once) counts use raw lines. Watch each assertion fail on its own first.

## Review log

- non-blocker: edits to non-settings files (CLAUDE.md, hook scripts, `chmod`, `MEMORY.md` line) have no backup or journal kind.
- non-blocker: a move to trash frees no disk space; the audit text still says reclaim, and the PRD's "already sweeps caches" mitigation is not true.
- non-blocker: an explicitly requested hard delete is journaled `none (regenerable)` (value fixed by the PRD).
- non-blocker: PRD 00009's fix text lacks quoting, `-n` and the collision suffix, so it does not fully match this contract.
- non-blocker: disabling a symlinked skill renames a file in the link target.
- question: who runs confirmed moves (the agent, so they get journaled) versus user copy-paste?
- question: `projects-archive/` versus trash root default (PRD 00009: archive when it exists).
dispatch 1 (claude): cardinal-sin 0, blocker 3, non-blocker 5, question 2
- non-blocker: render templates (audit-filesystem Step 2, the report block, audit-claude-config) still print `{fix}`.
- non-blocker: tests do not pin the kinds table or undo templates, and no restore is exercised.
- non-blocker: no directory mode stated for the trash root, which can hold secrets.
- non-blocker: a removed `MEMORY.md` index line is not backed up.
- question: is "relative to the config dir" lexical or symlink-resolved?
dispatch 2: codex unavailable, Claude fallback
dispatch 2 (claude-fallback): cardinal-sin 0, blocker 1, non-blocker 4, question 3
- non-blocker: `audit-authoring/SKILL.md` consent-boundary citation stays bare until PRD 00018.
- non-blocker: the "superseding" sentence in the citation-path paragraph is stale wording.
dispatch 3: codex unavailable, Claude fallback
dispatch 3 (claude-fallback): cardinal-sin 0, blocker 0, non-blocker 2, question 0
