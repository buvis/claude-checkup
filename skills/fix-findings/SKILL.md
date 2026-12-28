---
name: fix-findings
description: Use when applying the safe fixes of an audit from a fix manifest, or undoing such a run. Triggers on "fix findings", "apply audit fixes", "undo checkup fixes".
---

# Fix Findings

Apply the clear fixes of a fix manifest, or undo one run. The script is
`scripts/fix_findings.py`. It moves clear hook files and skills to the dated
trash folder and logs each move. It lists every other action under
`apply by hand` with the reason. It deletes nothing and edits no settings file.

Run every step from the root of the main checkout, or give that folder as
`--project-dir`: from another folder the script does not see the project's
hooks. If the config dir or the project dir is not the default, pass the same
`--config-dir` and `--project-dir` to every step.

## Step 1: Get a manifest

Write the manifest of the retired components to a new file in a temporary
folder. Make the folder first, then use the path that `mktemp` prints.

```bash
mktemp -d
python3 "${CLAUDE_PLUGIN_ROOT}/skills/audit-tombstones/scripts/tombstones.py" --manifest > "<folder>/manifest.json"
```

Exit 1 means that the register could not be read: show stderr and stop. A
`tombstone check incomplete` line on stderr comes with exit 0. The manifest is
then partial, so show these lines to the user.

You can also write a manifest by hand, per
`${CLAUDE_PLUGIN_ROOT}/reference/fix-manifest-schema.md`.

## Step 2: Show the plan

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/fix_findings.py" --plan "<folder>/manifest.json"
```

`--plan` changes nothing. Show the whole output: one line per action, the
`apply by hand` items with their reasons, the `not checked:` line and the
`would apply <a>, nothing to do <n>, by hand <h>` summary.

## Step 3: Ask for consent

Apply only after the user agrees to the shown plan. The plan is not binding:
`--apply` checks everything again.

## Step 4: Apply

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/fix_findings.py" --apply "<folder>/manifest.json"
```

The first line is `run id: <run id>`, a UTC time stamp. Give it to the user. The
last line is `applied <a>, nothing to do <n>, by hand <h>`.

A blocked step exits 1. stderr names the step. stdout lists the later actions
under `not run:`, and can print a journal line that a person must add. Show all
of it. Earlier moves stay done, and the run id undoes them.

## Step 5: Leave the rest to the person

The person handles the `apply by hand` items and edits settings per
`${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`. A retired hook needs its
settings entry removed first. A new manifest then moves its file.

## Step 6: Undo on request

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/fix_findings.py" --undo "<run id>"
```

Undo the newest run first. Each item is `restored`, `nothing to do` or
`not restored` with the reason. The last line is
`restored <r>, nothing to do <n>, not restored <x>`.

Nothing here empties the trash root. Emptying it ends the recovery window. A
trashed item can still hold a secret.

## Exit codes

| Code | Meaning |
|------|---------|
| 0 | The run finished. `apply by hand` items do not change this. |
| 1 | A step was blocked, the journal is not usable, a settings file leads into a folder that the script changes, or an undo was not complete. |
| 2 | Invalid manifest, missing config dir, or wrong usage. |

Per the script-failure contract in
`${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`, surface stderr and stop on a
non-zero exit. Show stdout too: it says what did and did not happen. If the
journal is too large for an undo, the message says to use its `undo:` commands
by hand.
