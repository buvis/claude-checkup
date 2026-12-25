# Decision Audit Log: 00001-add-safe-delete-remediation-to-claude-checkup-v1

PRD: `00001-add-safe-delete-remediation-to-claude-checkup-v1.md`
Started: 2026-12-25T19:28:54Z
Completed: 2026-12-25T19:28:54Z
Autonomous: 9  |  Deferred: 3  |  Doubts: 0

### [autonomous] 2026-12-25T19:28:54Z

**Decision**: The removed `MEMORY.md` index line is not recorded anywhere, so "re-add that line" after an undo cannot be done exactly. Tell the agent to quote the removed line verbatim to the user

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T19:28:54Z

**Decision**: The orphan-project bullet hardcodes `~/.claude/projects-archive/`. With `CLAUDE_CONFIG_DIR` set, the project config moves into the wrong tree, because the substitution in conventions.md covers only the paths listed there. Write it relative to the config dir

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T19:28:54Z

**Decision**: Step 3 says "For each approved change", so the settings backup, edit and `settings-edit` procedure also covers fixes that edit no settings.json (`chmod +x` on a hook script, secret removal from CLAUDE.md). The agent would back up and journal an unrelated settings file, or report a backup that holds the CLAUDE.md secret when none exists. Scope it to settings-file edits and say whether `.mcp.json` and `.claude.json` count, because MCP secret fixes edit them. The same goes for the warden.yaml fix

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T19:28:54Z

**Decision**: The test file implements the same logic twice: `section_lines`/`step_lines` slice the body under a heading, and `section_blocks`/`step_blocks` split it into bullets and paragraphs. Use one heading-slice helper that takes the path and heading prefix, plus one block splitter, with table rows blanked first for the conventions case

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T19:28:54Z

**Decision**: `test_shared_contract_sections_are_kept_in_order` pins the whole `##` heading list of conventions.md, which the contract does not require. A later PRD that adds a section would fail it, so assert only that the consent section exists. The half-the-rules threshold in `test_rules_are_not_a_word_list_in_one_bullet` is arbitrary too

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T19:28:54Z

**Decision**: Step 4 never says that a move frees no disk space until the trash root is emptied, and no script sweeps the trash root. The skill still advertises "Reclaim disk" and the findings carry "reclaims N" sizes, so add one sentence to Step 4

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T19:28:54Z

**Decision**: A failed `cp -p` can leave a partial backup that passes the existence check. Require a successful copy and an existing backup before editing. Apply the same gate in audit-config Step 3 and test it.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T19:28:54Z

**Decision**: A timestamped destination can itself be an existing directory. `mv -n` can then move the source inside it while both success checks pass, producing an incorrect undo path. Require an unused final destination before moving.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T19:28:54Z

**Decision**: The new sentence says a move frees no disk space until the trash root is emptied. This is wrong for an orphan project moved to `projects-archive/`, where emptying the trash root frees nothing. Say "until the trash root or `projects-archive/` copy is deleted"

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [deferred] 2026-12-25T19:28:54Z

**Decision**: The Step 3 template still renders `Fix: {fix}`, so the saved merged report can carry the `rm -rf` strings that conventions.md says are never shown for restorable items. The design doc noted this and limited the edit to the citation line, so it is a follow-up

**Choice**: deferred

**Rationale**: deferred by review-close

### [deferred] 2026-12-25T19:28:54Z

**Decision**: Removing an index line from `MEMORY.md` is an executed destructive edit, but it gets no backup and no journal line. Its only restore record is the text shown in chat, so after the session the journal's undo brings back the memory file without its index entry. The same gap covers the script's "Remove the stale pointer from MEMORY.md" fix. The spec requires one journal line with an undo command for every executed destructive action

**Choice**: deferred

**Rationale**: deferred by review-close

### [deferred] 2026-12-25T19:28:54Z

**Decision**: The backup and journal procedure is limited to `settings*.json`, `.claude.json`, `.mcp.json` and `warden.yaml`, and explicitly excludes `CLAUDE.md`. The audit emits CRITICAL "Remove the secret" fixes for `CLAUDE.md`, so an approved removal is irreversible and unlogged. MCP findings sourced from plugin `plugin.json` manifests (checks_security.py:132-135) also fall outside the list

**Choice**: deferred

**Rationale**: deferred by review-close
