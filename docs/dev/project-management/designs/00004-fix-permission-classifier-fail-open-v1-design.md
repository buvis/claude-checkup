# Design: Fix The Permission Classifier's Fail-Open Default

## Architecture fit

All work lands in the `audit-config` skill's deterministic scripts (`skills/audit-config/scripts/`). The model layer (`SKILL.md`) does not change. Severities come from `lib/findings.py` `SEVERITIES`; INFO means "could not determine" and never implies deletion.

## Module placement

Edits only, no new files:

- `skills/audit-config/scripts/checks_permissions.py`
- `skills/audit-config/scripts/checks_settings.py`
- `skills/audit-config/scripts/test_checks.py`
- `skills/audit-config/scripts/test_audit_config.py`
- `CHANGELOG.md` (`[Unreleased]` / Fixed, `**audit-config**:`), in the same commit as each user-visible fix

## Interfaces & contracts

`classify_permission(entry: str) -> tuple[str, str, str]` and `check_permissions` keep their signatures. `check_permissions` is not edited: it keeps dropping `"LOW"` only.

Constants in `checks_permissions.py`:

```python
DESTRUCTIVE_BASH = frozenset({"docker", "kubectl", "git", "rm", "dd", "shred"})
_BARE_GRADED = frozenset({"Bash", "Write", "Edit", "Read", "WebFetch"})
```

Bare-tool normalization is the first statement of `classify_permission`:

```python
if entry in _BARE_GRADED:
    return classify_permission(f"{entry}(*)")
```

It is limited to `_BARE_GRADED`. Appending `(*)` to every parenless entry would break the `$`-anchored `_MCP_WILDCARD` (`mcp__serena__*`). `Grep`/`Glob`/`WebSearch` already match `_NARROW` bare.

`Bash(*)`, `Write(*)`, `Edit(*)`, `Read(*)` -> CRITICAL (`_UNRESTRICTED`); `WebFetch(*)` -> MEDIUM.

Rules 1-7 of the existing chain (sensitive path, unrestricted, root wildcard, sudo, destructive, broad write / MCP wildcard, bounded) and `_NARROW` keep their order and text. After `_NARROW`, the old fallback is replaced by two steps:

1. Positive LOW for scoped writes: `if _SCOPED_WRITE.match(entry): return ("LOW", f"{entry} is a scoped write", "")`. No helper function. The accepted grammar is closed; any other syntax falls to INFO:

   ```python
   _SCOPED_WRITE = re.compile(
       r"^(?:Write|Edit)\((?:\./|~/)"   # relative or home anchor
       r"[\w-]+"                        # first segment is a literal directory name
       r"(?:/\*\*)?"                    # optional one-time gap: ~/git/**/...
       r"(?:/[\w-]+)+"                  # at least one more literal directory name
       r"/\*\*\)$"                      # grants a directory tree, never a single file
   )
   ```

   A segment is `[\w-]+`, so empty, `.`, `..`, dotted names (dotfiles, `x.json`), braces, `?`, `[` and single `*` never match.

   Decision: a tree under two literal directory names is low risk. This is the existing documented rule in `_is_broad_write` and is pinned by the existing LOW tests for `./docs/dev/project-management/**` and `~/git/**/docs/dev/project-management/**`; this PRD does not regrade it.
2. Fallback: `("INFO", f"unrecognized grant shape: {entry} - classifier cannot grade it", "Review manually; report the shape upstream if legitimate")`.

INFO means the classifier could not determine the risk: manual review is optional and no removal is ever recommended from it.

No `Bash`, `Read` or `mcp__` entry is ever LOW. An exact command such as `Bash(find . -delete)`, `Bash(command rm -rf build)` or `Bash(cp -R ~/.ssh backup)` reaches the report as INFO unless an earlier rule grades it higher (a wildcard command such as `Bash(command rm:*)` matches the bounded rule and grades MEDIUM). `_bash_tool` is unchanged.

Consequences the test table pins. INFO: `Read(/**)`, `Bash(npm*)`, `Bash(npm test)`, `Bash(find . -delete)`, `SomeNewTool(x y)`, `Bash()`, `Edit(~/)`, `Edit(//Users/bob/**)`, `mcp__context7__query-docs`, and one case per `_SCOPED_WRITE` condition with every other condition met: `Write(docs/dev/**)` (anchor), `Write(.//docs/dev/**)` and `Write(././docs/dev/**)` (first segment), `Write(./config/credentials.json)` (not a tree), `Write(./config/.ssh/**)` (dotted segment), `Write(./docs/{a,b}/dev/**)` (unknown syntax). LOW: `Write(./docs/dev/project-management/**)`, `Write(~/git/**/docs/dev/project-management/**)`, `Edit(~/git/docs/**)`.

`checks_settings.py`:

- `KNOWN_KEYS` gains exactly: `agentPushNotifEnabled`, `autoMode`, `skillListingBudgetFraction`, `skipAutoPermissionPrompt`, `statusLine`, `outputStyle`, `modelSettings`, `feedbackDrafts`, `skipWorkflowUsageWarning`, `fastMode`.
- `_unknown_keys` emits `Finding("INFO", f"unknown settings key '{key}' in {label} (typo, or newer than this audit?)", "Check the spelling; no action if Claude Code recognizes the key", audit="config")`.

Decision: bare `Read` stays CRITICAL, same as `Read(**)`.

## Data flow

`permissions.allow` entry -> `classify_permission` -> `check_permissions` drops LOW -> `Finding` list -> audit report sorted by severity. `_find_line` still searches the original (bare) entry, so line numbers stay correct; only the title shows the `Tool(*)` form.

## Reuse inventory

- `_is_broad_write` (same file): already grades broad writes HIGH before `_SCOPED_WRITE` is consulted.
- `_bash_tool` + `DESTRUCTIVE_BASH`: extending the set is enough; the destructive rule runs before `_BOUNDED_BASH`.
- `Finding` / `SEVERITIES` (`lib/findings.py`): INFO already supported.
- Scoped-grant predicate: nothing found, greps tried: `rg -n "classify_permission|split_permission|_NARROW|INFO" skills lib`.

## Alternatives considered

1. Smallest diff: change only the fallback string from LOW to INFO. Rejected: scoped writes, which existing tests require to be LOW, would surface as "unrecognized".
2. **Chosen:** INFO fallback plus one positive-LOW predicate for scoped writes. This is the PRD's literal rule: what no rule matched is INFO.
3. Positive LOW also for exact commands, read paths and named MCP tools. Rejected: review showed each such predicate hides dangerous grants; a few extra INFO lines cost less (PRD "INFO flood" risk).

## Risks & edge cases

- Legitimate grants (exact commands, read paths, named MCP tools, `Skill(x)`) now show as INFO. Accepted by the PRD: INFO implies no action.
- `Bash(git status)` grades HIGH because the destructive rule looks only at the command word. Existing behaviour; `rm`/`dd`/`shred` now follow it.
- `_MCP_WILDCARD` misses server names containing `_`; those move from silently dropped to INFO.
- Likely next changes: more destructive tools (extend the set), more known shapes (add a positive rule beside `_SCOPED_WRITE`), more settings keys (extend `KNOWN_KEYS`). Nothing here boxes them in.

## Test strategy outline

Table-driven pytest in `test_checks.py`.

Changed behaviour, each seen red on the old code:

- CRITICAL: `Bash`, `Write`, `Edit`, `Read` (and present in `check_permissions` output).
- HIGH: `Bash(rm:*)`, `Bash(rm -rf:*)`, `Bash(dd:*)`, `Bash(shred:*)`, with the "destructive tool" reason.
- MEDIUM: bare `WebFetch`.
- INFO and reported: the INFO list in Interfaces.
- Settings: the ten keys yield zero findings; a bogus key yields exactly one INFO.

Regression guards, already green: `Bash(*)`, `Write(**)` CRITICAL; `Bash(docker:*)`, `Bash(git:*)` HIGH; `Bash(npm:*)` MEDIUM; `Grep`, `WebSearch`, `Write(./docs/dev/project-management/**)` LOW and dropped.

Existing tests that change on purpose: `test_checks.py` `test_settings_unknown_key_and_dup_mcp_and_deny_override` (MEDIUM -> INFO). `test_audit_config.py` telemetry assertion must match the telemetry title, because its `typo_key` fixture now also yields INFO.

## Review log

- non-blocker: `mcp__server`, `mcp__my_server__*` and `Read(//**)` grade INFO although broad.
- non-blocker: bare `PowerShell` and `NotebookEdit` grade INFO; not in PRD scope.
- non-blocker: a bare tool's title shows the `Tool(*)` form, per the PRD "classification of the Tool(*) form".
- question (answered in Test strategy): which rows must be red first.
dispatch 1 (claude): cardinal-sin 0, blocker 1, non-blocker 3, question 1
- non-blocker: a sensitive dir followed by a space or quote (`Bash(cp -R ~/.ssh backup)`) grades INFO, not HIGH (`_grants_sensitive_path` boundary).
- non-blocker: `/bin/rm`, `rm*`, `/usr/bin/sudo` and prefixed commands grade INFO, not HIGH.
- non-blocker: the "all args to a destructive tool" reason also fires for exact destructive commands.
- non-blocker: `_find_line` returns the first quoted occurrence, which may be in `deny`.
- non-blocker (moot): the named-MCP predicate was removed.
dispatch 2 (codex): cardinal-sin 0, blocker 3, non-blocker 3, question 0
dispatch 3 (codex): cardinal-sin 0, blocker 3, non-blocker 3, question 1
- run 1 ended failed on the dispatch 3 blockers; the lines below are run 2.
- non-blocker: two-name home trees (`~/Library/LaunchAgents/**`, `~/git/src/**`) stay LOW, as in the old code.
- non-blocker: add INFO cases `Write(~/a/**/**/b/**)` and `Write(~/git/**/docs/**/x/**)` to pin the one-time gap.
- non-blocker: the Test strategy guard list should include every LOW case in Interfaces.
- non-blocker: `$` accepts a trailing newline; use `\Z` when implementing.
dispatch 1 (claude): cardinal-sin 0, blocker 0, non-blocker 4, question 0
- non-blocker: executable trees such as `~/go/bin/**` stay LOW.
- non-blocker: allow/deny conflict matching compares raw strings (bare `WebFetch` vs deny `WebFetch(*)` is missed; pre-existing).
- non-blocker: add INFO cases `Write(./config/credentials)`, `Write(./config/credentials/*)`, `Write(./docs/../dev/**)`.
- question: "never LOW" is about `classify_permission` risk findings only; `check_unused_permissions` is a PRD non-goal and unchanged.
dispatch 2 (codex): cardinal-sin 0, blocker 0, non-blocker 3, question 1

