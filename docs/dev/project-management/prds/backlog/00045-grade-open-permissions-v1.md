---
design: skip
eligibility: test -f docs/dev/project-management/prds/done/00018-fix-audit-accuracy-and-add-dimensions-v1.md && test -f docs/dev/project-management/prds/done/00041-share-one-hook-command-reader-v1.md && test -f docs/dev/project-management/prds/done/00042-mask-secrets-in-audit-output-v1.md && test -f docs/dev/project-management/prds/done/00043-offer-safe-plugin-cleanup-v1.md && test -f docs/dev/project-management/prds/done/00044-scan-more-places-for-secrets-v1.md
default_model: opus
model_tier_rationale: security grades and a command splitter whose misreads are silent
---
# Wide-open permissions get a calm grade, used grants are called unused, and one wrong type stops the audit

Source: agoge runs of 2026-12-27: findings 7 (high, verified, trudy), 14 (high, mocked, heidi and wendy), 19 (medium, verified, heidi and walter and wendy) of 78 in `docs/dev/project-management/audit-results/agoge-2026-12-27.md`.

## Problem

The permission part of the config audit has three faults:

- A grant that allows any program, such as `Bash(python3:*)`, is "broad but bounded" (MEDIUM). `Read(//**)` is "unrecognized" (INFO). `defaultMode: bypassPermissions`, `/` as an additional directory, and the automatic start of all project MCP servers are not mentioned.
- A grant counts as used only when its command stands first in a logged command. On the author's log, 4 of 17 "unused" grants were used in a longer command (`timeout`, `touch`, `tree`, `xxd`). The changelog says that used grants are no longer reported.
- `{"permissions": []}` in the settings of an untrusted project ends the audit with a traceback, so the findings of all other files are lost.

## Solution

Grade these grants and settings by the rules below. Take each command of a logged line, not only the first. Check the type of the settings parts that the audit reads when the file is loaded.

## Requirements

### Must have
- `Bash(<word>:*)` and `Bash(<word> *)` give `HIGH <grant> can run any program` when the word is one of: `bash`, `sh`, `zsh`, `dash`, `fish`, `python`, `python3`, `node`, `bun`, `deno`, `ruby`, `perl`, `php`, `osascript`, `eval`, `exec`, `env`, `xargs`, `npx`. The fix is "Allow the exact script or command instead". A grant with more text after the word, such as `Bash(python3 tool.py:*)`, keeps its grade.
- `<Tool>(//**)` is graded HIGH like `<Tool>(/*)`, for `Read`, `Write` and `Edit`. In a permission rule `//path` is an absolute path, and `/path` is relative to the settings file, so a path with one leading `/` keeps its grade of today.
- Before such a grant is graded, `//` plus the home folder (up to a `/` or the end), `$HOME` and `${HOME}` become `~`. The title shows the grant as it is written.
- `permissions.defaultMode` with the value `bypassPermissions` gives `HIGH defaultMode bypassPermissions skips every permission question`.
- `permissions.additionalDirectories` with `/`, `//`, `~`, `$HOME`, `${HOME}` or the home folder, each also with a `/` at the end, gives `HIGH additionalDirectories opens <entry>`.
- `enableAllProjectMcpServers` with the value `true` gives `HIGH enableAllProjectMcpServers starts each MCP server that a project declares`.
- A command counts as used when it is the program of any simple command in a logged line. Split at `;`, `&`, `|`, `(`, `)`, `<`, `>`, a backtick and line breaks outside quotes. The word after `<` or `>` is a file, not a program. Skip variable assignments and the words `if`, `then`, `elif`, `else`, `while`, `until`, `do`, `!` and `{`. After `sudo`, `env`, `time`, `timeout`, `nohup`, `nice`, `command`, `exec`, `xargs` and `stdbuf`, the next word that is not an option, not an assignment and does not start with a digit counts too. When the quotes of a line are not balanced, split it at the same characters without regard to quotes.
- A settings file whose `permissions`, `hooks` or `env` is not an object, or whose `allow`, `deny`, `ask` or `additionalDirectories` is not a list of texts, gives the existing finding `audit input unparseable; results incomplete`, and one entry in `scanned.skipped` for each wrong key, with the reason `<key> has the wrong type`, for example `permissions.allow has the wrong type`. `null` counts as absent. From a list, only the items that are not texts are dropped; any other wrong value is dropped whole. The rest is audited.
- Inside `hooks`, an event or an inner `hooks` that is not a list, an entry that is not an object, and a `command` that is not a text are skipped in the same way, with the reason `hooks.<event> has the wrong type`.
- The secret scan of PRD 00044 reads the settings before anything is dropped.

### Nice to have
- None.

## Implementation

### Module: permission checks
- **Location**: `skills/audit-config/scripts/checks_permissions.py`, `skills/audit-config/scripts/checks_settings.py`, `skills/audit-config/scripts/audit_config.py`, `skills/audit-config/scripts/test_checks.py`, `skills/audit-config/scripts/test_audit_config_skipped.py`, `skills/audit-config/scripts/test_open_permissions.py`, `CHANGELOG.md`
- **Responsibility**: grade grants and open settings, read used commands from the log, and load only well-typed parts
- **Exports**: `classify_permission` keeps its signature; `check_open_settings(settings, source)` is new, in `checks_settings.py`
- New symbols: `check_open_settings`, `permissions.defaultMode`, `bypassPermissions`, `permissions.additionalDirectories`, `additionalDirectories`, `fish`, `deno`, `ruby`, `perl`, `php`, `osascript`, `eval`, `touch`, `xxd`, `nohup`, `nice`, `stdbuf`, `test_interpreter_grant_can_run_any_program`, `test_scoped_interpreter_grant_keeps_its_grade`, `test_absolute_and_home_paths_are_normalized`, `test_open_settings_are_high`, `test_command_inside_a_longer_line_counts_as_used`, `test_wrongly_typed_part_is_skipped_and_the_rest_is_audited`
- **Risk**: users who accept such grants on purpose see more HIGH lines. `skipDangerousModePermissionPrompt` gets no finding: without the bypass mode it opens nothing. Limits of the splitter: a command inside double quotes (`echo "$(git status)"`) is not seen, `sudo -u <user>` gives the user name, and first words of heredoc lines count as used.

### Dependencies
- permission checks: No dependencies (foundation)

## Test Strategy

Run a test file with `uv run --with pytest python -m pytest <file> -q`. The splitter was tried on 2026-12-27 on 30,011 real rows of a warden log in 0.9 s. Its cases for the test: `cd /tmp/p && npm test` uses `cd` and `npm`; `timeout 5 pytest -q` uses `timeout` and `pytest`; `A=1 B=2 make x | tee y` uses `make` and `tee`; `echo 'a && b'` uses `echo` only; `git commit -m "x; y"` uses `git` only; `cd /tmp/p`, a line break and `npm test` uses `cd` and `npm`; `curl http://h/#frag && npm test` uses `curl` and `npm`; `env FOO=1 npm test` uses `env` and `npm`; `echo hi > node` uses `echo` only; `g++ -c a.cc` uses `g++`; `echo` with `git status` in backticks uses `echo` and `git`.

The lanes wrote the log rows of finding 14 themselves, so that evidence is mocked; the real log confirmed it afterwards. Evidence of the findings, as the runs recorded it:

```text
Report agoge-2026-12-27.md, finding 7. **Evidence** (verified, confirmed). One file held `Bash(bash:*)`, `Bash(python3:*)`, `Read(//**)`, `defaultMode: bypassPermissions` and `additionalDirectories: ["/"]`. The summary was 0 CRITICAL, 0 HIGH, 7 MEDIUM, 4 INFO.

Report agoge-2026-12-27.md, finding 14. **Evidence** (mocked, suspected). Log rows `cd /tmp/p && npm test` and `timeout 5 pytest -q` gave `permission Bash(npm:*) has no usage in the warden audit log`, and the same for `pytest`. The lanes wrote the log; it did not come from warden.

Report agoge-2026-12-27.md, finding 19. **Evidence** (verified, confirmed). Project `{"permissions": []}`: rc 1, empty stdout, `AttributeError: 'list' object has no attribute 'get'`. A planted key in the global file was then not reported. `allow: "Bash"` is graded letter by letter.
```

## Tasks

### Phase 0: Loading
- [ ] Add `test_wrongly_typed_part_is_skipped_and_the_rest_is_audited` with one case for each key, watch it fail, then check the types in `_load_settings`. Acceptance: `uv run --with pytest python -m pytest skills/audit-config -q -k wrongly_typed_part` passes.

### Phase 1: Grades and usage
- [ ] Add the three grade tests, watch the first and the third fail, then change `classify_permission` (depends on: Phase 0). In `UNRECOGNIZED` of `test_checks.py`, replace `Edit(//Users/bob/**)` with `Edit(//srv/team/**)`, because the home folder is now known. Acceptance: `uv run --with pytest python -m pytest skills/audit-config -q` passes.
- [ ] Add `test_open_settings_are_high`, watch it fail, then add `check_open_settings` and call it for each settings file (depends on: Phase 0). Acceptance: `uv run --with pytest python -m pytest skills/audit-config -q -k open_settings` passes.
- [ ] Add `test_command_inside_a_longer_line_counts_as_used`, watch it fail, then split the logged lines in `_logged_commands` (depends on: Phase 0). First replace a backslash before a line break with a space. Then use `shlex.shlex(line, posix=True, punctuation_chars="();<>|&`\n")` with `whitespace = " \t\r"`, `whitespace_split = True` and `commenters = ""`. Acceptance: `uv run --with pytest python -m pytest skills/audit-config -q` passes.
- [ ] Add to `CHANGELOG.md` under Fixed: "- **audit-config**: a grant for a shell or an interpreter, a grant for the whole disk (`//**`), `bypassPermissions`, an additional directory `/` or home, and `enableAllProjectMcpServers` are now HIGH." and "- **audit-config**: a Bash grant that was used inside a longer command is no longer called unused, and a wrongly typed `permissions`, `hooks` or `env` value no longer stops the audit." (depends on: previous tasks). Acceptance: `rg -c "a grant for a shell or an interpreter|used inside a longer command is no longer called unused" CHANGELOG.md` prints 2.

## Success Criteria

- The checks of all tasks pass, and `dev/bin/release-checks` passes.
