---
prd: docs/dev/project-management/prds/wip/00016-add-audit-references-skill-v1.md
review: 1
date: 2026-12-26
head_sha: 874860a1bbffd19d6f14f699740062d376b34d5a
codex_thread_id: 01a2b036-28b4-77d1-9279-f46533ba9385
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 9e458537
  carl: a26d1238
---

# Review: 00016-add-audit-references-skill-v1

Diff range: `80d27330f7577a14483549b7af5d7ec71b3709e3..874860a1bbffd19d6f14f699740062d376b34d5a`

codex_rung_guard: not fired

## Review Summary

Full review of tasks 1, 2 and 3. No critical finding. The high findings are of three kinds: false dangling verdicts, pointers or bad inputs that are dropped silently, and two inputs that stop the audit (a NUL in an install path, a FIFO in place of a skill file).

- Alice, Blake and Bob (codex, inlined prompt) completed. Context pack: ok.
- Carl failed twice with exit 1: backend copilot, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- **Consolidation was corrected model-side.** The script merged four different launcher defects into one row. They are separate below, and Blake's compound-command finding is split in two, because one half agrees with the approved design and the other half does not. Three pairs that state the same defect were joined (tilde fences, relative directories, config default). 35 script rows became 36.
- The coordinator ran a probe for each high finding. All were reproduced, with a control case that gave the correct verdict.
- `validate_skill.py` ran on `audit-references` in this cycle and passed. This closes Bob's VERIFY item, so no check was queued.
- The fail-first replay could not collect the two new test files at the base, because the script is new in this PRD.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [2/3] | 🟠 | Relative CLI directories cause `${CLAUDE_SKILL_DIR}` dependencies to receive their base twice and valid `$CLAUDE_PROJECT_DIR` hooks to become unverified. Convert both input directories to absolute paths before extraction and resolution. | skills/audit-references/scripts/references.py:769 | 2 | ALICE, BOB |
| R2 | [1/3] | 🟠 | Exec-form hooks (`args` list present, which audit-tombstones treats as exec form) are parsed as shell lines. A script passed in `args` (command `node`, args `["/gone.mjs"]`) is never enumerated, not even as "could not verify". An existing command path with a space (`.../My Tools/run.sh`, `args: []`) is split and reported as HIGH `dangling hook-script: .../My`. Both probed. When `args` is a list, treat `command` as one unsplit path and check the script-like entries of `args`. | skills/audit-references/scripts/references.py:280 | 1 | ALICE |
| R3 | [1/3] | 🟠 | An explicit `"mcpServers": null` takes the absent-field branch and leaves the MCP inventory complete. Distinguish an absent key from null, report invalid values and mark the inventory incomplete. | skills/audit-references/scripts/references.py:642 | 2 | BOB |
| R4 | [1/3] | 🟠 | Malformed plugin server maps and non-object server records set `complete=False` without reporting the bad input. Report the source path even when no matcher exists, including install roots outside the plugin cache. | skills/audit-references/scripts/references.py:644 | 2 | BOB |
| R5 | [1/3] | 🟠 | A plugin manifest containing an embedded NUL in `installPath` reaches `root.stat()` and raises an uncaught `ValueError`. Reject invalid filesystem paths during manifest validation and return the standard input finding. | skills/audit-references/scripts/references.py:602 | 2 | BOB |
| R6 | [1/3] | 🟠 | A FIFO named `SKILL.md` can block the audit indefinitely before the byte limit applies. Check that the resolved input is a regular file before opening it and report other file types. | skills/audit-references/scripts/references.py:67 | 1 | BOB |
| R7 | [1/3] | 🟠 | A dangling `commands/gone.md` symlink counts as an installed command because a failed directory check falls through to the suffix check. Require a readable regular file before adding command names at both supported depths. | skills/audit-references/scripts/references.py:143 | 1 | BOB |
| R8 | [1/3] | 🟠 | A non-object `plugin.json` produces an input finding but `_declares_paths` returns false. This permits confirmed dangling skill permissions despite an unreadable declaration inventory. Treat invalid document shapes as unknown. | skills/audit-references/scripts/references.py:526 | 2 | BOB |
| R9 | [1/3] | 🟠 | A config override inside `~/.claude`, such as `~/.claude/work`, causes `$CLAUDE_CONFIG_DIR/h.sh` to resolve under `work/work`. Apply the home-config mapping only to references that originally use the home-config location. | skills/audit-references/scripts/references.py:459 | 2 | BOB |
| R10 | [1/3] | 🟠 | An extensionless program in a command with shell syntax (`/gone/bin/tool 2>/dev/null`, or the same program before an or-operator and `true`) yields no pointer at all, so it is dropped silently. Confirmed by probe. | skills/audit-references/scripts/references.py:216 | 1 | BLAKE |
| R11 | [1/3] | 🟠 | A missing hook script in a compound command is never checked on disk. `node /gone/heal.mjs 2>/dev/null` followed by an or-operator and `true` yields only INFO "could not verify", and a quoted pipe character in an argument does the same, so SKILL.md then prints "clean". | skills/audit-references/scripts/references.py:216 | 1 | BLAKE |
| R12 | [2/3] | 🟡 | Only the literal word `env` is skipped, so the common `/usr/bin/env python3 /gone/x.py` form yields just INFO "could not verify" for a missing script (probed), with the misleading reason "compound command or unrecognized launcher". Compare `posixpath.basename(words[start])` to `env`. | skills/audit-references/scripts/references.py:193 | 1 | ALICE, BLAKE |
| R13 | [2/3] | 🟡 | Tilde-fenced Markdown examples produce dependency findings because the section scanner recognizes only backtick fences. Track the opening delimiter and its length until a matching closing fence. | skills/audit-references/scripts/references.py:357 | 1 | ALICE, BOB |
| R14 | [1/3] | 🟡 | `_read_text` decodes bytes without newline translation, so `frontmatter.fields` (which needs `---\n`) reads nothing from a CRLF SKILL.md. An installed `Skill(<frontmatter name>)` is then reported `dangling skill-permission` (probed). Normalize `\r\n` to `\n` after decoding and add a CRLF test. | skills/audit-references/scripts/references.py:73 | 2 | ALICE |
| R15 | [1/3] | 🟡 | Wrong-typed nested nodes (hook group, hook entry, `command`, `matcher`, permission rule, a group's `hooks`) each add an input finding, but no test covers any of them. The wrong-type test only covers the top-level `hooks`, `permissions`, `allow` and `enabledPlugins` shapes. | skills/audit-references/scripts/test_references.py:309 | 1 | ALICE |
| R16 | [1/3] | 🟡 | If any one installed plugin declares `skills` or `commands` paths, every dead bare-name `Skill()` permission becomes "could not verify". This includes `Skill(superpowers:*)` for an uninstalled plugin, because `:*` is stripped before the namespace test. Both are the PRD's named dead permissions. No plugin on this machine triggers it today. | skills/audit-references/scripts/references.py:550 | general | BLAKE |
| R17 | [1/3] | 🟡 | A `## Dependencies` path is extracted only if it is a link or a backticked span with a listed prefix. Broken backticked paths such as `hooks/x.py`, `lib/x.py`, `rules/x.md` or `docs/x.md`, and any unticked path, are silently never checked. | skills/audit-references/scripts/references.py:343 | general | BLAKE |
| R18 | [1/3] | 🟡 | A missing `scripts/`, `references/` or `assets/` path is downgraded to INFO when the same list item has any other backticked word. For example "`scripts/run.py` needs `python3`" never reports dangling, even when the path is the skill's own. | skills/audit-references/scripts/references.py:393 | general | BLAKE |
| R19 | [1/3] | 🟡 | `$CLAUDE_PROJECT_DIR` in a global-settings hook is expanded to the current `--project-dir`. A valid per-project hook is then reported as HIGH dangling in any repo that lacks the file. The PRD says env interpolation that cannot be verified must be "could not verify". | skills/audit-references/scripts/references.py:453 | general | BLAKE |
| R20 | [1/3] | 🟡 | The "configured server" set includes servers of installed but disabled plugins, and servers scoped to unrelated projects in `.claude.json` `projects[...]`. A matcher for a server that is not live in this config therefore resolves ok. | skills/audit-references/scripts/references.py:664 | general | BLAKE |
| R21 | [1/3] | 🟡 | A plugin.json whose `mcpServers` is a string path is never followed and marks the MCP inventory incomplete. While such a plugin is installed, every absent-server matcher (the serena case) is only INFO. | skills/audit-references/scripts/references.py:645 | general | BLAKE |
| R22 | [1/3] | 🟡 | The hook resolver accepts a directory at a script path because any successful `os.stat` returns `ok`. Require a regular file for hook scripts while retaining directory support for dependencies. | skills/audit-references/scripts/references.py:482 | 2 | BOB |
| R23 | [1/3] | 🟡 | `walk_plugins` silently drops non-boolean values such as `"plug@mk": 1`. Validate each value with `typed` and extend the existing numeric-value test to assert the input finding. | skills/audit-references/scripts/references.py:313 | 1 | BOB |
| R24 | [1/3] | 🟡 | The fallback script parser reports both `old.py` and `new.py` for `--map=old.py=new.py`. Split shell segments first and retain only the text after each segment's last `=`. | skills/audit-references/scripts/references.py:222 | 1 | BOB |
| R25 | [1/3] | 🟡 | The Markdown link pattern truncates `[guide](docs/api(v2).md)` to `docs/api(v2`, producing a false dangling dependency. Preserve balanced parentheses or classify unsupported destinations as unverified. | skills/audit-references/scripts/references.py:346 | 1 | BOB |
| R26 | [1/3] | 🟡 | `resolve` ignores extraction reasons on skill permissions and enabled plugins. Move the non-dependency `unverified` guard into `resolve`, remove the duplicate hook and matcher guards, and test all five kinds. | skills/audit-references/scripts/references.py:563 | 2 | BOB |
| R27 | [1/3] | 🟡 | Extraction and inventory enumerate local directories independently and charge both walks against the shared budget. Collect local names and dependencies in one pass and avoid scanning the same config root twice when the project is home. | skills/audit-references/scripts/references.py:398 | 2 | BOB |
| R28 | [1/3] | 🟡 | Each unresolved bare permission scans plugin keys repeatedly and rereads plugin manifests. Collect custom-path declarations during inventory construction and reuse them throughout the run. | skills/audit-references/scripts/references.py:514 | 2 | BOB |
| R29 | [1/3] | 🟡 | The malformed-server test omits the installed-plugin manifest, so the matcher remains unverified even if malformed-source handling breaks. Add `tree.manifest({})` and demonstrate that a valid source permits a dangling verdict. | skills/audit-references/scripts/test_references_resolve.py:501 | 2 | BOB |
| R30 | [1/3] | 🟡 | `uv run /gone/a.py` and `python3 -u /gone/a.py` report a missing script only as INFO, not dangling. The `-u` form also emits a bogus `python3` hook-script pointer. | skills/audit-references/scripts/references.py:192 | 1 | BLAKE |
| R31 | [1/3] | 🟡 | Single-quote detection compares substrings across the entire command. `python3 "$HOME/gone.py" '$HOME'` incorrectly suppresses the missing script. Associate quote information with the actual launch word. | skills/audit-references/scripts/references.py:198 | 1 | BOB |
| R32 | [2/3] | ⚪ | A URL ending in a script suffix in a hook command (`curl https://user:TOKEN@host/i.sh piped to bash`) becomes a `hook-script` target, so URL credentials are printed in the report. Skip words that match `_URL`. | skills/audit-references/scripts/references.py:222 | 1 | ALICE, BLAKE |
| R33 | [2/3] | ⚪ | The documented config default omits `CLAUDE_CONFIG_DIR`. State its precedence over `~/.claude` to match the CLI and its existing test. | skills/audit-references/SKILL.md:24 | 3 | ALICE, BOB |
| R34 | [1/3] | ⚪ | The `_deps` helper is duplicated verbatim in both new test files. Move it to conftest.py. | skills/audit-references/scripts/test_references_resolve.py:57 | 2 | ALICE |
| R35 | [1/3] | ⚪ | Cannot statically verify: create-skill validator acceptance. Run `python3 skills/audit-authoring/scripts/validate_skill.py --help`, then validate `skills/audit-references` with the documented folder argument and confirm zero errors. | skills/audit-references/SKILL.md:1 | 3 | BOB |
| R36 | [1/3] | ⚪ | The recorded live audit flags the `capture-experiment` output directory as dangling. Distinguishing future outputs from required inputs needs dependency semantics outside the approved path-only design. | docs/dev/project-management/meta/assumptions.md:26 | 2 | BOB |

## Alice

[ALICE] 🟠 Exec-form hooks (`args` list present, which audit-tombstones treats as exec form) are parsed as shell lines. A script passed in `args` (command `node`, args `["/gone.mjs"]`) is never enumerated, not even as "could not verify". An existing command path with a space (`.../My Tools/run.sh`, `args: []`) is split and reported as HIGH `dangling hook-script: .../My`. Both probed. When `args` is a list, treat `command` as one unsplit path and check the script-like entries of `args`. | File: skills/audit-references/scripts/references.py:280 | Task: 1
[ALICE] 🟡 `_read_text` decodes bytes without newline translation, so `frontmatter.fields` (which needs `---\n`) reads nothing from a CRLF SKILL.md. An installed `Skill(<frontmatter name>)` is then reported `dangling skill-permission` (probed). Normalize `\r\n` to `\n` after decoding and add a CRLF test. | File: skills/audit-references/scripts/references.py:73 | Task: 2
[ALICE] 🟡 Only the literal word `env` is skipped, so the common `/usr/bin/env python3 /gone/x.py` form yields just INFO "could not verify" for a missing script (probed), with the misleading reason "compound command or unrecognized launcher". Compare `posixpath.basename(words[start])` to `env`. | File: skills/audit-references/scripts/references.py:193 | Task: 1
[ALICE] 🟡 Wrong-typed nested nodes (hook group, hook entry, `command`, `matcher`, permission rule, a group's `hooks`) each add an input finding, but no test covers any of them. The wrong-type test only covers the top-level `hooks`, `permissions`, `allow` and `enabledPlugins` shapes. | File: skills/audit-references/scripts/test_references.py:309 | Task: 1
[ALICE] ⚪ Only backtick fences are skipped. A link inside a `~~~` fenced example under `## Dependencies` is reported as MEDIUM `dangling skill-dependency` (probed). | File: skills/audit-references/scripts/references.py:357 | Task: 1
[ALICE] ⚪ A relative `--project-dir` or `--config-dir` is never made absolute, so `$CLAUDE_PROJECT_DIR/...` hooks expand to relative paths and a missing script drops from HIGH to INFO "a relative path cannot be checked". Call `.absolute()` on both in `main`. | File: skills/audit-references/scripts/references.py:770 | Task: 2
[ALICE] ⚪ A URL ending in a script suffix in a hook command (`curl https://user:TOKEN@host/i.sh | bash`) becomes a `hook-script` target, so URL credentials are printed in the report. Skip words that match `_URL`. | File: skills/audit-references/scripts/references.py:222 | Task: 1
[ALICE] ⚪ SKILL.md says the `--config-dir` default is `~/.claude`, but the script honors `CLAUDE_CONFIG_DIR` first. | File: skills/audit-references/SKILL.md:21 | Task: 3
[ALICE] ⚪ The `_deps` helper is duplicated verbatim in both new test files. Move it to conftest.py. | File: skills/audit-references/scripts/test_references_resolve.py:57 | Task: 2
R1: fail
R2: pass
R3: pass
R4: pass
R6: pass
R7: pass
R8: pass
R9: fail
R10: pass
R11: pass
R12: pass
R13: pass

## Blake

[BLAKE] 🟠 A missing hook script in a compound command is never checked on disk. `node /gone/heal.mjs 2>/dev/null || true` yields only INFO "could not verify", and a quoted `|` in an argument does the same, so SKILL.md then prints "clean". An extensionless program (`/gone/bin/tool 2>/dev/null` or `|| true`) yields no pointer at all, so it is dropped silently. Both confirmed by probe. | File: skills/audit-references/scripts/references.py:216 | Task: general
[BLAKE] 🟡 `uv run /gone/a.py`, `/usr/bin/env python3 /gone/a.py` and `python3 -u /gone/a.py` report a missing script only as INFO, not dangling. The `-u` form also emits a bogus `python3` hook-script pointer. Confirmed by probe. | File: skills/audit-references/scripts/references.py:192 | Task: general
[BLAKE] 🟡 If any one installed plugin declares `skills` or `commands` paths, every dead bare-name `Skill()` permission becomes "could not verify". This includes `Skill(superpowers:*)` for an uninstalled plugin, because `:*` is stripped before the namespace test. Both are the PRD's named dead permissions. No plugin on this machine triggers it today. | File: skills/audit-references/scripts/references.py:550 | Task: general
[BLAKE] 🟡 A `## Dependencies` path is extracted only if it is a link or a backticked span with a listed prefix. Broken backticked paths such as `hooks/x.py`, `lib/x.py`, `rules/x.md` or `docs/x.md`, and any unticked path, are silently never checked. | File: skills/audit-references/scripts/references.py:343 | Task: general
[BLAKE] 🟡 A missing `scripts/`, `references/` or `assets/` path is downgraded to INFO when the same list item has any other backticked word. For example "`scripts/run.py` needs `python3`" never reports dangling, even when the path is the skill's own. | File: skills/audit-references/scripts/references.py:393 | Task: general
[BLAKE] 🟡 `$CLAUDE_PROJECT_DIR` in a global-settings hook is expanded to the current `--project-dir`. A valid per-project hook is then reported as HIGH dangling in any repo that lacks the file. The PRD says env interpolation that cannot be verified must be "could not verify". | File: skills/audit-references/scripts/references.py:453 | Task: general
[BLAKE] 🟡 The "configured server" set includes servers of installed but disabled plugins, and servers scoped to unrelated projects in `.claude.json` `projects[...]`. A matcher for a server that is not live in this config therefore resolves ok. | File: skills/audit-references/scripts/references.py:664 | Task: general
[BLAKE] 🟡 A plugin.json whose `mcpServers` is a string path is never followed and marks the MCP inventory incomplete. While such a plugin is installed, every absent-server matcher (the serena case) is only INFO. | File: skills/audit-references/scripts/references.py:645 | Task: general
[BLAKE] ⚪ A credential embedded in a hook command URL ending in a script suffix is printed in the finding title. `curl https://u:TOKEN@host/x.sh | bash` yields the full URL with the token as the target. Confirmed by probe. | File: skills/audit-references/scripts/references.py:224 | Task: general

B1: fail
B2: pass
B3: pass
B4: pass
B5: fail
B6: pass
B7: pass
B8: pass
B9: pass
B10: pass
B11: pass
B12: pass
B13: pass
B14: pass
B15: pass
B16: pass
B17: pass
B18: pass
B19: pass

## Bob

FIX:
[BOB] 🟠 An explicit `"mcpServers": null` takes the absent-field branch and leaves the MCP inventory complete. Distinguish an absent key from null, report invalid values and mark the inventory incomplete. | File: skills/audit-references/scripts/references.py:642 | Task: 2
[BOB] 🟠 Malformed plugin server maps and non-object server records set `complete=False` without reporting the bad input. Report the source path even when no matcher exists, including install roots outside the plugin cache. | File: skills/audit-references/scripts/references.py:644 | Task: 2
[BOB] 🟠 A plugin manifest containing an embedded NUL in `installPath` reaches `root.stat()` and raises an uncaught `ValueError`. Reject invalid filesystem paths during manifest validation and return the standard input finding. | File: skills/audit-references/scripts/references.py:602 | Task: 2
[BOB] 🟠 A FIFO named `SKILL.md` can block the audit indefinitely before the byte limit applies. Check that the resolved input is a regular file before opening it and report other file types. | File: skills/audit-references/scripts/references.py:67 | Task: 1
[BOB] 🟠 A dangling `commands/gone.md` symlink counts as an installed command because a failed directory check falls through to the suffix check. Require a readable regular file before adding command names at both supported depths. | File: skills/audit-references/scripts/references.py:143 | Task: 1
[BOB] 🟠 A non-object `plugin.json` produces an input finding but `_declares_paths` returns false. This permits confirmed dangling skill permissions despite an unreadable declaration inventory. Treat invalid document shapes as unknown. | File: skills/audit-references/scripts/references.py:526 | Task: 2
[BOB] 🟠 Relative CLI directories cause `${CLAUDE_SKILL_DIR}` dependencies to receive their base twice and valid `$CLAUDE_PROJECT_DIR` hooks to become unverified. Convert both input directories to absolute paths before extraction and resolution. | File: skills/audit-references/scripts/references.py:769 | Task: 2
[BOB] 🟠 A config override inside `~/.claude`, such as `~/.claude/work`, causes `$CLAUDE_CONFIG_DIR/h.sh` to resolve under `work/work`. Apply the home-config mapping only to references that originally use the home-config location. | File: skills/audit-references/scripts/references.py:459 | Task: 2
[BOB] 🟡 The hook resolver accepts a directory at a script path because any successful `os.stat` returns `ok`. Require a regular file for hook scripts while retaining directory support for dependencies. | File: skills/audit-references/scripts/references.py:482 | Task: 2
[BOB] 🟡 `walk_plugins` silently drops non-boolean values such as `"plug@mk": 1`. Validate each value with `typed` and extend the existing numeric-value test to assert the input finding. | File: skills/audit-references/scripts/references.py:313 | Task: 1
[BOB] 🟡 The fallback script parser reports both `old.py` and `new.py` for `--map=old.py=new.py`. Split shell segments first and retain only the text after each segment's last `=`. | File: skills/audit-references/scripts/references.py:222 | Task: 1
[BOB] 🟡 Single-quote detection compares substrings across the entire command. `python3 "$HOME/gone.py" '$HOME'` incorrectly suppresses the missing script. Associate quote information with the actual launch word. | File: skills/audit-references/scripts/references.py:198 | Task: 1
[BOB] 🟡 The Markdown link pattern truncates `[guide](docs/api(v2).md)` to `docs/api(v2`, producing a false dangling dependency. Preserve balanced parentheses or classify unsupported destinations as unverified. | File: skills/audit-references/scripts/references.py:346 | Task: 1
[BOB] 🟡 Tilde-fenced Markdown examples produce dependency findings because the section scanner recognizes only backtick fences. Track the opening delimiter and its length until a matching closing fence. | File: skills/audit-references/scripts/references.py:357 | Task: 1
[BOB] 🟡 `resolve` ignores extraction reasons on skill permissions and enabled plugins. Move the non-dependency `unverified` guard into `resolve`, remove the duplicate hook and matcher guards, and test all five kinds. | File: skills/audit-references/scripts/references.py:563 | Task: 2
[BOB] 🟡 Extraction and inventory enumerate local directories independently and charge both walks against the shared budget. Collect local names and dependencies in one pass and avoid scanning the same config root twice when the project is home. | File: skills/audit-references/scripts/references.py:398 | Task: 2
[BOB] 🟡 Each unresolved bare permission scans plugin keys repeatedly and rereads plugin manifests. Collect custom-path declarations during inventory construction and reuse them throughout the run. | File: skills/audit-references/scripts/references.py:514 | Task: 2
[BOB] 🟡 The malformed-server test omits the installed-plugin manifest, so the matcher remains unverified even if malformed-source handling breaks. Add `tree.manifest({})` and demonstrate that a valid source permits a dangling verdict. | File: skills/audit-references/scripts/test_references_resolve.py:501 | Task: 2
[BOB] ⚪ The documented config default omits `CLAUDE_CONFIG_DIR`. State its precedence over `~/.claude` to match the CLI and its existing test. | File: skills/audit-references/SKILL.md:24 | Task: 3

VERIFY:
[BOB] ⚪ Cannot statically verify: create-skill validator acceptance. Run `python3 skills/audit-authoring/scripts/validate_skill.py --help`, then validate `skills/audit-references` with the documented folder argument and confirm zero errors. | File: skills/audit-references/SKILL.md:1 | Task: 3

KNOWN:
[BOB] ⚪ The recorded live audit flags the `capture-experiment` output directory as dangling. Distinguishing future outputs from required inputs needs dependency semantics outside the approved path-only design. | File: docs/dev/project-management/meta/assumptions.md:26 | Task: 2

R1: fail
R2: fail
R3: pass
R4: pass
R6: pass
R7: fail
R8: pass
R9: fail
R10: fail
R11: pass
R12: pass
R13: pass
D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

## Verification-check queue

No queue file.

Verdict: 36 findings
Tests: 2360 passed, 0 failed, 0 skipped (reused from last-verification.json at 6bd2de0)
