# Assumptions (PRD 00016-add-audit-references-skill-v1)

## 1: extract config pointers (references.py)

- Orchestrator: a word that is not a plain pointer is split into parts; one unverified pointer per part that ends in a script suffix. A quoted path with a space outside the launch position is therefore shown truncated, as "could not verify" (review finding rejected: keeping it whole could put a raw segment or a secret into `target`).
- Orchestrator: `MAX_ENTRIES` and `MAX_FILE_BYTES` are module constants, read at call time.
- Tess: a file of exactly `MAX_FILE_BYTES` is read. The limit also applies to settings files. A non-UTF-8 settings file is an input finding.
- Tess: `bash -c '<excluded path>'` still gives the one unverified `bash` pointer. `/opt/bin/bash -e /a/e.sh` gives three pointers.
- Ivan: the `## Dependencies` section ends at the next `#` or `##` heading outside a fence. Fenced lines give no pointer.
- Ivan: a link target with a URL scheme or a leading `//` counts as a URL. A repeated target on one line or in one command gives one pointer.
- Ivan: a wrongly typed `command`, `matcher`, permission rule, hook group or hook entry is an input finding. A missing `command` is silent.
- Ivan: the line search for permission strings starts after `"permissions"`, not after `allow`, `deny` or `ask`.
- Ivan: each `commands/*/*/` subfolder gives its own input finding.
- For task 2: `_Scan` holds no names; collect them from `_markdown_files(scan, root, synced)`, which also works for plugin roots. A yielded skill path may not exist.
- For task 2: when the project folder is the home folder, `<project>/.claude` is `<config>` and every pointer is extracted twice. `run` must drop duplicates.
- Backend: the local model stopped at its output limit with no edit; Claude Sonnet did the task.

## 2: resolve pointers and report (references.py)

- Orchestrator: a missing plugin root is an input finding and makes the MCP and skill inventories incomplete. A missing manifest is silent.
- Orchestrator: the "another backticked bare word" reason is decided at extraction. An existing dependency path is ok before any reason counts. For the other kinds an extraction reason always means "could not verify".
- Orchestrator: a broken symlink is a missing path. A missing dependency link that holds `%` is "could not verify"; a missing hook script that holds `%` is dangling.
- Tess: an unparseable settings file is an unread MCP source, so no matcher is called dangling. It does not make the skill inventory incomplete.
- Tess: an oversized `.mcp.json` or `plugin.json` gives one input finding for that path. A plugin skill resolves by folder name and by frontmatter name, plain and with the plugin prefix.
- Ivan: a Markdown link wrapped across two lines gives no pointer. `resolve` reads `plugin.json` again for each unresolved skill permission.
- Backend: the local model wrote the first version (about 25 minutes); Claude Sonnet fixed 8 medium review findings and one more that the orchestrator found.
- Real config run, read-only, 2026-12-26: 96 pointers, no input findings, 1 MEDIUM dangling (the `capture-experiment` output folder under `~/bim`, a folder that the skill may create itself), 6 INFO could not verify (all skill-dependency).

## 3: SKILL.md, cross-link and docs

- Ivan: the trigger phrases are "audit references" and "find dangling references".
- Ivan: SKILL.md gives `~/.claude` as the default of `--config-dir` and does not mention that the script also honors `CLAUDE_CONFIG_DIR`.
- Ivan: report lines use a plain hyphen, not the dash that `audit-config` uses. Steps of `## How to proceed` that do not apply are left out.
- Orchestrator: README keeps the reason why `audit-prefix` runs on its own (its probe costs an API call); Ivan had dropped it.
- An input finding can be INFO (for example `mcpServers` that is not an inline object). The report can then say "clean", but it still lists that finding first and says that the results are incomplete.

## 4: cycle 1 rework

- Tess: URL credential fixtures were refused by the secret scanner; the URL tests use a marker in the path or query instead.
- Ivan: in exec form any `~` in a target makes it unverified, and `${HOME}` counts like `$HOME`.
- Ivan: a command link through a non-directory is silent, like a dangling link. A closing fence may have text after it.
- Orchestrator: the shared audit-config JSON reader now refuses non-regular files, which replaced Ivan's skip of the shared MCP walk.
- Orchestrator: one older test case in `test_references.py` changed because contract rule 10 adds a pointer for it.
