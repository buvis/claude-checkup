---
eligibility: test -f docs/dev/project-management/prds/done/00017-add-fix-findings-apply-layer-v1.md
---

# Remove permission entries with fix-findings

> Second part of PRD 00017, split off on 2026-12-28. On hold: start it when an
> audit emits an action for a `permissions.allow` entry. Until then no audit
> produces such an action, and the human removes the entries that `fix-findings`
> lists.

## Problem

`fix-findings` (PRD 00017) moves files into the trash root and back. It lists each
settings entry for the human. A loose `permissions.allow` entry is a finding that
code can fix safely, because its removal only takes access away. The undo is the
hard part: it gives access back, so it must give back exactly what the apply took.

## Requirements

- `remove-settings-entry` with `{"file": str, "allow": str}` removes that string
  from `permissions.allow` of one active settings file, after a backup per
  `reference/conventions.md` (journal kind `settings-edit`).
- Each other settings entry stays with the human: `deny`, `ask`, `statusLine` and
  every hook. A hook of any event can be a guard.
- Undo restores the file only when it did not change after the apply, and only once.

## Review findings to close in the design

The design of PRD 00017 had this part until its third review. These blockers were
open. Each line has the fix that the review proposed.

1. Undo inferred the removed entry from the difference between backup and live
   file. The human can put A back and remove B; undo then restores B. Record the
   entry or a digest of the written file.
2. A damaged backup (`[C,B]` in place of `[A,B]`) passed the same test and granted C.
   Record a digest of the backup and check it before the restore.
3. The marker of a finished undo was written after the restore. When that write
   fails, a second undo grants the entry again. Claim the backup first, then
   restore, and define what follows when the restore fails.
4. JSON with a duplicate key (`permissions` twice) loses the first object in a
   rewrite, a `deny` rule included. Leave such a file to the human.
5. The new file can get another group or access list than the old one. Keep owner,
   group and access list, or leave the file to the human.

Closed before that review, keep them: a check of the result size before the write; a
fresh read of the live file just before the replace; a refusal of a linked file and
of a file of another user.

## Tasks

- [ ] Design this part with `/autopilot:design-solution` and close the five
  findings. Acceptance: an independent review finds no blocker.
- [ ] Add the `permissions.allow` removal and its undo to `fix_findings.py`, with
  one test per finding above. Acceptance: apply and undo give the same bytes back,
  and a second undo changes nothing.
