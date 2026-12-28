---
name: audit-filesystem
description: >-
  Reclaim disk and find stale ~/.claude config: orphaned plugin caches, dormant
  project dirs, memory drift. Triggers on "audit filesystem", "audit plugins",
  "audit project orphans", "audit memory", "clean plugin cache", "memory cleanup".
---

# Audit Filesystem

Find reclaimable and stale state under the Claude config dir: plugin caches,
project-config orphans, and memory index/staleness. Deterministic work runs in
`scripts/audit_filesystem.py`; this skill runs it and turns findings into safe,
actionable cleanup.

## Step 1: Run the audit

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/audit_filesystem.py"
```

Capture stdout JSON `{audit, scanned, findings, summary}`; each finding is the
shared schema `{severity, title, fix, file, line, audit}` (see
`${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`). Per the script-failure
contract there: if it exits non-zero, surface stderr and stop.

## Step 2: Present findings

Group by severity, most urgent first. Render each as
`- [SEVERITY] {title} — {fix}`. Omit empty groups. End with `summary` counts.

Safety: `INFO` "source path could not be resolved" means the project dir name
could not be decoded to a verified path. **Never** offer to delete or move
these. The `fix` field tells the user to verify manually. A `LOW` "orphan
project config" finding (whose source path was checked and is gone) carries a
move (archive or trash), never a delete; whoever runs it follows
`${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`.

Only the stale plugin version and orphaned plugin cache findings still carry a
`rm -rf` fix. For these, show the move from Step 4 in the report instead of the
`rm -rf`.

## Step 3: Deeper memory review (model-led)

The script covers index consistency, type, missing cited paths (all memory
types), and age (informational only). Complete the picture by reading the
memory files yourself (this is part of the default audit, because deciding what
a missing path means is a judgment call):

- For each "memory cites missing path" finding, read the memory and judge the
  flagged path. A missing path means "verify", not "remove": the memory may
  document the removal itself.
- Flag cross-project near-duplicate memories (identical `name`, or descriptions
  that clearly overlap).

## Step 4: Offer cleanup

Follow the consent and safety boundary in
`${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`. Take the paths, commands and
journal format from that file. Record every action you execute in the undo
journal, `checkup-undo-log.md`.

- For each stale plugin version and orphaned plugin cache, do not run or offer
  the script's `rm -rf` fix as written. Offer to move these items to the trash
  root instead, as one group the user can approve together.
- For each confirmed orphan project config, offer to move it to
  `projects-archive/` in the config dir or to the trash root. Do not offer
  deletion. Journal the move as kind `trash`. Take the destination from the
  finding's `fix`: it may name the `projects-archive/` beside a symlinked
  `projects` target.
- For stale memories, offer to review each one and move it to the trash. A
  missing-path or age finding alone is no reason to remove a memory; review it
  first. After the move, remove its index line from `MEMORY.md`. Show the user
  that exact line, and tell them to re-add it if they undo the move.
- Never delete or move anything based on an `INFO` "source path could not be
  resolved" finding.

Tell the user that a move frees no disk space until the trash root is emptied or the `projects-archive/` copy is deleted.

Take no action without confirmation.
