# Design: audit-references skill (PRD 00016)

## Architecture fit

A read-only audit skill: deterministic work in one script, rendering in
`SKILL.md`. It reuses `lib/` and `audit-config`'s MCP source reader. It is not
added to the orchestrator.

One rule governs everything: **`dangling` is reported only for a plain shape
whose whole search space was read. Every other case is `unverified`.** The
audit does not try to understand shell, regex or prose.

## Module placement

New: `skills/audit-references/SKILL.md`,
`skills/audit-references/scripts/references.py`,
`skills/audit-references/scripts/test_references.py`.
Edited: `skills/audit-config/SKILL.md` (cross-link), `README.md` (table row and
the two stand-alone-audit sentences), `CHANGELOG.md` (`Added` line).

## Interfaces & contracts

CLI: `python3 references.py [--config-dir PATH] [--project-dir PATH]`
(defaults `claude_paths.config_dir()`, `Path.cwd()`); JSON on stdout, exit 0.
Bootstrap as `audit_config.py`: `lib/` and `skills/audit-config/scripts` on
`sys.path`, exit with a message if missing.

```python
KINDS = ("hook-script", "mcp-matcher", "skill-permission", "enabled-plugin", "skill-dependency")

@dataclass(frozen=True)
class Pointer:
    kind: str
    source: str
    line: int | None
    target: str                      # a single extracted name or path, never a raw command or segment
    unverified: str | None = None    # reason decided at extraction
    base: Path | None = None         # skill folder, for skill-dependency
    prefix: bool = False             # mcp-matcher only: target came from a bare `mcp__<ns>` part

@dataclass(frozen=True)
class Env:
    config: Path
    project_dir: Path
    mcp_names: frozenset[str]        # normalized namespaces
    mcp_complete: bool
    plugins: dict[str, tuple[Path, ...]] | None  # "name@market" -> every install root; None = manifest missing or invalid
    skills: frozenset[str]           # every local and plugin skill/command name, plain and "ns:name"
    skills_complete: bool

def extract_pointers(config: Path, project_dir: Path, problems: list[Finding]) -> list[Pointer]
def resolve(pointer: Pointer, env: Env) -> tuple[str, str]   # ("ok" | "dangling" | "unverified", reason)
def run(config: Path, project_dir: Path) -> dict
```

`run` returns `{"audit": "references", "header": HEADER, "scanned":
{"config_dir", "project_dir", "pointers"}, "findings", "summary"}`.
`HEADER = "Config surface only. dev/local citations and project-memory claims are not checked here: see home PRD 00081."`

### Bounded reading

No recursive walk. Only these fixed-depth locations are listed (symlinks are
followed, depth is fixed so no cycle can recur):
`skills/*/SKILL.md`, `skills/synced/*/*/SKILL.md`, `commands/*.md`,
`commands/*/*.md`, under `<config>`, `<project>/.claude` and each plugin root
(`synced` only under `<config>`). One shared budget per run: 20000 directory
entries, 5 MiB per file read by `references.py`. A budget or size hit, an
unreadable entry, or a `commands/*/*/` subfolder that exists sets
`skills_complete = False` and adds one input finding. The same enumerator feeds
both the permission inventory and dependency extraction (dependencies: local
skills only, not plugin roots).

### Manifest

Read once, never through `read_installed_plugins`. Valid means: object,
`plugins` object, each value a non-empty list of objects (or one object), every
record of which has a non-empty string `installPath`, or a string `version` (root
`plugins/cache/<market>/<name>/<version>`). Any violation: `plugins = None` and
one HIGH input finding. A missing file: `plugins = None`, no finding.
Every record of a plugin (one per install scope) is kept: MCP names and skills
are the union over all its roots, and an unreadable or missing root marks both
inventories incomplete.

### Extraction

- Walk `hooks`, `permissions.allow|deny|ask`, `enabledPlugins` of the four
  `checks_security.settings_files`. A wrongly typed node adds one input finding
  and is skipped.
- `hook-script`, plain shape only: the command contains none of
  ``; & | < > ( ) ` \n \`` and `shlex.split` succeeds. Then, after leading
  `VAR=x` words and an optional `env`: word 0 containing `/` is a pointer. If
  word 0's basename is `python`, `python3`, `node`, `bun`, `bash`, `sh` or
  `zsh` and word 1 exists, does not start with `-` and contains `/`, word 1 is
  a pointer too. If word 1 starts with `-`, no script pointer is guessed:
  one `unverified` pointer with target = the interpreter basename. In every
  command, plain or not, each other word ending in
  `.sh .bash .py .mjs .js .cjs .ts` (quotes stripped; only the text after the
  last `=`) that is not already a pointer yields an `unverified` pointer ("compound command or unrecognized
  launcher"). After `env`, assignments are skipped again. A bare program name is not a pointer. A `$` word
  inside single quotes in the raw command is `unverified`.
- `mcp-matcher`: the matcher is split on `|`. A part equal to `mcp__<ns>`,
  `mcp__<ns>__.*` or `mcp__<ns>__<tool>` (`<ns>` =
  `(?:[A-Za-z0-9-]|_(?!_))+`, `<tool>` = `[A-Za-z0-9_-]+`) gives a pointer
  `<ns>`. A bare `mcp__<ns>` part is an unanchored prefix, so its pointer has
  `prefix=True`; `mcp__<ns>__.*` and `mcp__<ns>__<tool>` name one namespace and
  keep `prefix=False`. `mcp__.*` gives none. Any other part containing `mcp__` gives an
  `unverified` pointer with target = the part.
- `skill-permission`: `Skill(X)`; target `X`. `Skill(*)` gives none.
- `enabled-plugin`: keys with value `true`.
- `skill-dependency`: in the `## Dependencies` section, (a) each backticked
  span that is a single word starting `~/`, `/`, `$`, `./`, `../`, `scripts/`,
  `references/`, `reference/` or `assets/`, and containing a second `/` if it
  starts with `/`; (b) each Markdown link target that is not a URL or `#`
  anchor (anchor suffix removed), slash or not. Other prose is not a pointer.
  `base` is the skill folder.

### Exclusion

Applied to every extracted path or name, before a Pointer is made. The test is
on whole path components, never on a substring. Split the raw word or matcher
part that the candidate came from on whitespace, `=`, `"` and `'` into parts
(so a path inside a quoted argument is a part of its own). Each part is
`~`/`$HOME`-expanded and `posixpath.normpath`-ed. A part is excluded when its
components hold `dev` directly followed by `local`; or `projects`, any one
component, then `memory`; or its last component is `MEMORY.md`; or, for
skill-dependency, it is a relative path whose first component is `memory`. The
candidate is dropped when any of its parts is excluded.

So `--script=dev/local/x.mjs` and the word `node dev/./local/x.mjs` of
`bash -c 'node dev/./local/x.mjs'` are never enumerated, and
`/opt/dev/local-tools/x.mjs` is still checked (`local-tools` is not `local`).

### Resolution

- Paths: expand `~`, `$HOME`, `${HOME}`, `$CLAUDE_CONFIG_DIR`,
  `$CLAUDE_PROJECT_DIR`, and `${CLAUDE_SKILL_DIR}` (= `base`); then `~/.claude/`
  maps to `config`. Remaining `$ * ? [ < {`, a `~user` prefix, a relative hook path, or `OSError`
  other than not-found: `unverified`. Relative dependency paths resolve against
  `base`. A missing bare `scripts/ references/ reference/ assets/` backtick
  path is `unverified` when the enclosing list item (bullet plus continuation
  lines) or, outside a list, paragraph has another backticked bare word (it may
  name the owning skill). Otherwise missing is `dangling`.
- `mcp-matcher`: `mcp_names` = server names from `iter_mcp_sources` plus, per
  plugin root, `.mcp.json` (`mcpServers` or top-level map) and inline
  `plugin.json` `mcpServers` (as `plugin_<plugin>_<server>`); characters
  outside `[A-Za-z0-9_-]` become `_`. Raw names skip `iter_mcp_sources` labels
  starting `plugin:`. A plugin file that does not exist is not incompleteness.
  `mcp_complete` is False if the manifest is
  None, any plugin root or file is unreadable, any `mcpServers` value (in a
  plugin file, or reported by `iter_mcp_sources` as not an object) is not an
  object, or any source did not parse. A pointer with `prefix=True` is `ok`
  when any name in `mcp_names` starts with `<ns>`; one with `prefix=False` is
  `ok` only if `<ns>` itself is in `mcp_names` (so with only `foobar`
  configured, bare `mcp__foo` is `ok` and `mcp__foo__.*` is not). Not `ok`:
  `unverified` if not `mcp_complete`, or `<ns>` starts `claude_ai_`, or is `ide`
  or `claude-in-chrome`; else `dangling`.
- `skill-permission`: name = `X` up to the first space, one trailing `:*`
  removed. `ok` if in `env.skills`, or it had `:*` and equals a plugin name.
  Else `unverified` if: the name still contains `*`, it is in `BUILTIN_SKILLS`
  (`init review security-review code-review simplify update-config
  keybindings-help loop schedule claude-api dataviz fewer-permission-prompts
  run`), `skills_complete` is False, `plugins` is None, or the name's `ns:` is
  an installed plugin whose `plugin.json` declares `skills` or `commands`
  paths (or, for a bare name, any plugin does). Else `dangling`. This one rule
  covers bare, `plugin:skill`, local `folder:command` and `name:*` alike.
- `enabled-plugin`: `plugins` None gives `unverified`; key present `ok`; else
  `dangling`.

### Findings and lines

`dangling`: hook-script HIGH; mcp-matcher, enabled-plugin, skill-dependency
MEDIUM; skill-permission LOW; title `dangling <kind>: <target>`. `unverified`:
INFO, title `could not verify <kind>: <target>`, `fix` = reason. Input findings
(HIGH, `audit input unparseable; results incomplete`, including reused
`problems` relabelled `audit="references"`, deduplicated) come first, then
kinds in `KINDS` order. A missing optional file is silent.

Line = 1 + newlines before the next occurrence of the JSON-quoted string,
searched after its owning key; several strings may share a line. Skill files:
the line in the section. None when not found.

`SKILL.md`: `name: audit-references`; description "Use when ...", at most 250
characters; run `python3 "${CLAUDE_SKILL_DIR}/scripts/references.py"`; print
`header` first; group as above; "References audit: clean." when nothing is
above INFO; end with `## How to proceed` (repair or remove each dangling
pointer at `file:line`, check "could not verify" entries by hand, re-run).
Never edits. Has `## Dependencies`.

### Cycle 1 review amendments

These rules win over the text above.

1. Module split. `references.py` has 776 lines and the limit is 800. Move the hook-command code (`_PART_BREAK`, `_SCRIPT_BREAK`, `_ASSIGNMENT`, `_QUOTED`, `_SHELL_SYNTAX`, `_INTERPRETERS`, `_SCRIPT_SUFFIXES`, the reason strings it uses, `_is_excluded`, `_split_command`, `_skip_assignments`, `_launch_targets`, `_command_targets`) to the new file `hook_commands.py` beside it. `references.py` imports what it needs from there. `MAX_ENTRIES`, `MAX_FILE_BYTES`, `_read_text` and `_Scan` stay in `references.py`, because the tests patch them there.
2. Exec form. A hook entry whose `args` is a list, also an empty one, runs without a shell. `command` is one literal word and is never split. `[command, *args]` then follows the launch rules of a plain command (program word with `/`; interpreter plus a first argument; `env`), and characters such as `;`, `|` and spaces are literal. Each other `args` element that ends in a script suffix gives one `unverified` pointer: the whole element when it starts with `/`, `~/` or `$`, else the script parts as in the shell form. No shell expands `~` or `$HOME` here, so a target that holds one of them is `unverified`. A non-list `args` gives an input finding and the command is read as shell form. A non-string element gives an input finding and is skipped. All pointers of the entry use the line of its `command`.
3. `mcpServers` in `plugin.json`. Key absent: nothing to read. Object: its server names. String or list: a legal form that this audit does not follow, so the inventory is incomplete and there is no input finding. Any other value, `null` included: input finding on that file, incomplete. In `.mcp.json` only an object is legal; any other value of `mcpServers` gives an input finding, incomplete. A server record that is not an object gives an input finding on that file, incomplete, and the other records still count.
4. Manifest. An install root (from `installPath` or from `version`) that holds a NUL character is invalid: one input finding, `plugins = None`.
5. Reads. `_read_text` reads regular files only (links are followed). Any other file type raises `ValueError` before the file is opened, so the caller reports it. A missing file stays silent.
6. Commands. `commands/*.md` and `commands/*/*.md` count only when they resolve to a regular file. A dangling link is silent and is not an installed name. An `OSError` other than not-found is reported and sets `skills_complete = False`.
7. `_declares_paths` returns True for a `plugin.json` whose top level is not an object.
8. `run` makes `config` and `project_dir` absolute (`Path.absolute()`) before anything else, so `scanned` shows absolute paths.
9. The `~/.claude` to `config` mapping does not apply to a target that contains `CLAUDE_CONFIG_DIR`, `CLAUDE_PROJECT_DIR` or `CLAUDE_SKILL_DIR`. All other targets keep the mapping.
10. Shell syntax. When a shell-form command is not plain, its first program word (after assignments and `env`), cut at the first of ``; & | < > ( ) ` `` and without quotes, gives one `unverified` pointer when it contains `/`, is not excluded and is not already a pointer. Nothing is taken from a word that starts with `<` or `>`. Only the first program of the command is covered. Compound commands are still never confirmed dangling.
11. `env` is recognized by its basename, so `/usr/bin/env python3 /gone/x.py` checks `/gone/x.py`. `/usr/bin/env` stays a pointer of its own, as a program word with `/`.
12. Fences. A fence opens with three or more backticks or tildes and closes with the same character, at least as many.
13. URLs. Before a word is split into script parts, every `scheme://...` run up to whitespace, a quote or one of ``; | < > ( ) ` `` is removed. A URL is never a target, so its credentials are never printed.

## Data flow

settings and skill files -> `extract_pointers` (exclusion) -> `resolve` against
`Env` -> `Finding` list -> JSON -> `SKILL.md`.

## Reuse inventory

- `lib/claude_paths.py:config_dir`.
- `lib/findings.py:Finding, SEVERITIES, severity_rank, to_dict`.
- `lib/frontmatter.py:fields` for skill `name`.
- `checks_security.py:settings_files, iter_mcp_sources`.
- Not reused: `lib/plugins.py` readers (they hide invalid records),
  `checks_hooks.py:flatten_hooks` (crashes on malformed shapes),
  `resolve_executable` (three suffixes only). Greps `def .*inventory`,
  `plugin.*skills` found only session-analysis code.

## Alternatives considered

1. Smallest diff: two checks inside `audit-config`. Rejected: the PRD asks for
   its own skill and covers skill files.
2. Chosen: plain shapes only, everything else `unverified`.
3. Full shell and regex interpretation. Rejected: the first draft tried it and
   each rule opened new false positives.

## Risks & edge cases

- Coverage trade: compound hook commands are never confirmed dangling.
- `iter_mcp_sources` reads its own files without the size limit; they are the
  operator's config and `audit-config` already reads them.
- Pending custody on PRD 00005 covers commits that added `iter_mcp_sources`; a
  revert breaks the import and the tests show it.
- `iter_mcp_sources` needs Python 3.10 until PRD 00023 (the Python 3.9 fix) lands.
- `audit-config` also reports missing `.sh/.py` hooks; the cross-link says so.
- A built-in skill newer than `BUILTIN_SKILLS` shows as LOW dangling; the `fix`
  text says it may be a built-in.
- Next changes: PRD 00017 needs `kind` (in the title only); `mcp__` permission
  entries; orchestrator wiring.

## Test strategy outline

`tmp_path` config, `HOME` monkeypatched: missing `.mjs` hook script at the right
line; compound, quoted-operator, `$`-quoted and `node -c` commands give no
`dangling`; absent and plugin-provided MCP server; `Skill()` missing,
`superpowers:*`, local `folder:command`; plugin skill resolves; invalid manifest
record gives no dangling; unreadable skill file or budget hit gives no
`skill-permission` dangling; broken backtick and link dependency; synced skill;
malformed hooks and `mcpServers`; excluded spellings (`dev/./local`, also
inside `bash -c 'node dev/./local/x.mjs'`) never enumerated; `/opt/memory/x.py`
and `/opt/dev/local-tools/x.mjs` enumerated; with only server `foobar`
configured, matcher `mcp__foo` is `ok` and `mcp__foo__.*` is `dangling`; header;
clean control. Manual
read-only run against the real config, counts recorded.

## Review log

- dispatch 1 non-blockers: `commands/a/b/` gives HIGH input finding; output-only
  folder in Dependencies reads as dangling; `iter_mcp_sources` can raise
  OSError; missing manifest disables matcher and Skill verdicts; stale
  `BUILTIN_SKILLS`; README line 5 and requirements list also need the skill.
- dispatch 1 question: do servers of every `.claude.json` project count?
dispatch 1 (claude): cardinal-sin 0, blocker 2, non-blocker 9, question 1

- dispatch 2 non-blockers: stale manifest entry hides a removed plugin; URL
  encoded Markdown links; "clean" wording when entries are unverified; define
  the real-config acceptance threshold (zero dangling, zero input errors).
dispatch 2 (codex): cardinal-sin 0, blocker 4, non-blocker 4, question 0
- dispatch 3 open, with the fix for each: (1) `Pointer` needs a `prefix: bool`
  so a bare `mcp__foo` and `mcp__foo__.*` resolve differently; (2) exclusion
  must test path candidates inside a quoted argument
  (`bash -c 'node dev/./local/x.mjs'`); (3) raw exclusion must match whole path
  components, so `/opt/dev/local-tools/x.mjs` is still checked.
dispatch 3 (codex): cardinal-sin 0, blocker 3, non-blocker 0, question 0

Run 2 result: failed with the 3 blockers of dispatch 3 open. Run 1 is kept as
`00016-add-audit-references-skill-v1-design-failed-1.md`.

Attended repair, 2026-12-25: the three blockers closed by hand with the fixes
that dispatch 3 named (`Pointer.prefix` and its resolution rule; "Exclusion"
rewritten to a component test on the parts of the raw word; two new test
cases). No review dispatch ran on this repair. The implementation review of
the PRD is the next check.
