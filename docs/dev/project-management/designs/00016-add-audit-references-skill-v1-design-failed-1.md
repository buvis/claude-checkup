# Design: audit-references skill (PRD 00016)

## Architecture fit

A new focused audit skill beside the existing ones: deterministic work in one
script, judgment and rendering in `SKILL.md`. It reuses `lib/` (config dir,
`Finding`, plugin manifest, frontmatter) and `audit-config`'s MCP source
enumeration. It is read-only. It is not added to the `audit-claude-config`
orchestrator (the PRD does not ask for it).

## Module placement

New:
- `skills/audit-references/SKILL.md`
- `skills/audit-references/scripts/references.py`
- `skills/audit-references/scripts/test_references.py` (imports `references`
  through pytest's rootdir insertion; no new conftest)

Edited:
- `skills/audit-config/SKILL.md`: one cross-link paragraph
- `README.md`: one table row; the "runs them all except" sentences also name
  `audit-references` as a stand-alone audit
- `CHANGELOG.md`: one `Added` line under `[Unreleased]`

## Interfaces & contracts

CLI: `python3 references.py [--config-dir PATH] [--project-dir PATH]`
(defaults `claude_paths.config_dir()`, `Path.cwd()`), JSON on stdout, exit 0.

Bootstrap: the `audit_config.py` pattern, putting `lib/` and
`skills/audit-config/scripts` on `sys.path`; exit with a message if either is
missing.

```python
KINDS = ("hook-script", "mcp-matcher", "skill-permission", "enabled-plugin", "skill-dependency")

@dataclass(frozen=True)
class Pointer:
    kind: str          # one of KINDS
    source: str        # file path of the config file
    line: int | None
    target: str
    unverified: str | None = None   # reason fixed at extraction; resolve returns it
    skill_dir: Path | None = None   # skill-dependency: owning skill folder
    other_skill_dir: Path | None = None  # skill named on the same bullet

def extract_pointers(config: Path, project_dir: Path, problems: list[Finding]) -> list[Pointer]
def resolve(pointer: Pointer, env: Env) -> tuple[str, str]   # (status, reason)
def run(config: Path, project_dir: Path) -> dict
```

`status` is exactly `"ok"`, `"dangling"` or `"unverified"`. `Env` is a frozen
dataclass built once: `config`, `project_dir`, `mcp_namespaces: set[str]`,
`mcp_complete: bool`, `installed_plugins: dict | None` (None = manifest
unreadable), `mcp_unknown_plugins: set[str]`, `skills: set[str]`,
`skills_complete: bool`, `plugin_skills: dict[str, set[str] | None]`
(None = that plugin's inventory cannot be enumerated).

`run` returns
`{"audit": "references", "header": HEADER, "scanned": {"config_dir", "project_dir", "pointers": int}, "findings": [...], "summary": {severity: count}}`;
findings are `to_dict(Finding)` with `audit="references"`, grouped by kind in
`KINDS` order, then by severity.
`HEADER = "Config surface only. dev/local citations and project-memory claims are not checked here: see home PRD 00081."`

Sources: the four files of `checks_security.settings_files`; and one skill
enumerator, used for both dependency extraction and the permission inventory:
`<config>/skills/*/SKILL.md`, `<config>/skills/synced/*/*/SKILL.md`,
`<project>/.claude/skills/*/SKILL.md`.

Limits: a file over 5 MiB that `references.py` would read is not parsed, and
each inventory walk (skills, commands) stops at 5000 files and does not follow
symlinked directories below its first level. Either case adds the input HIGH
finding and marks the affected inventory incomplete.

Exclusion: applied by `extract_pointers` to the expanded,
`posixpath.normpath`-ed path by components: `dev` followed by `local`;
`projects/<any>/memory`; basename exactly `MEMORY.md`; and, for
skill-dependency only, a relative path whose first component is `memory`.

Manifest: `references.py` reads `installed_plugins.json` once and validates it
(object with a `plugins` object; records are an object or a list of objects).
Missing, unreadable or invalid gives `installed_plugins = None`. An invalid
single record makes that plugin's inventories unknown.

Extraction:
- `hooks` is walked in `references.py` itself (not `flatten_hooks`): one
  matcher pointer set per entry, one command per hook. A wrongly typed level in
  `hooks`, `permissions`, its lists or `enabledPlugins` appends the unparseable
  finding for that file and skips only that node.
- `hook-script`: split the command with `shlex.shlex(posix=True,
  punctuation_chars=True)` with `whitespace_split = True` (keeps unquoted
  `$VAR`, `@`, `+` whole) into
  segments (a `ValueError` yields an `unverified` hook-script pointer) at `&& || ; | &`. In each segment skip `VAR=x` words, `env` and shell keywords (`then do else`).
  Interpreters match by basename. A
  first word containing `/` is a target. If it is an interpreter (`python`,
  `python3`, `node`, `bun`, `bash`, `sh`, `zsh`, `uv run`), the first
  non-option word is a target when it has a `/` or a script suffix
  (`.sh .bash .py .mjs .js .cjs .ts`); `-c`, `-m`, `-e` mean no script. Any
  other option before the script makes an `unverified` pointer (target = the
  segment), because the entry script cannot be identified. When the raw command
  has a `$` inside single quotes or an escaped `\$`, its `$` targets are
  `unverified`. A bare
  program name is not a pointer (PATH lookup).
- `mcp-matcher`: each `mcp__<ns>` in a hook matcher, `<ns>` =
  `(?:[A-Za-z0-9-]|_(?!_))+`. No name (`mcp__.*`) gives no pointer.
- `skill-permission`: `Skill(X...)` in `permissions.allow|deny|ask`; target is
  the text inside the parentheses. `Skill(*)` gives no pointer.
- `enabled-plugin`: each `enabledPlugins` key whose value is `true`.
- `skill-dependency`: inside the `## Dependencies` section, each backticked
  span and each Markdown link target, split on whitespace; a word is a target
  when it starts with `~/`, `/`, `./`, `../`, `$`, `scripts/`, `references/`,
  `reference/` or `assets/`, or is any other relative word with a `/` and a file
  extension. URLs are skipped. A missing path of that last "other relative" form
  is `unverified` (its base folder is not certain).
  A lone `/name` with no second slash is a slash command, not a path.

Resolution:
- A bare `scripts/`, `references/`, `reference/` or `assets/` dependency path
  missing in its own skill folder, on a bullet that names another skill in
  backticks, resolves against that skill; still missing is `unverified`.
- Paths expand `~`, `$HOME`, `${HOME}`; `~/.claude/` maps to `config`;
  `$CLAUDE_CONFIG_DIR` = config; `$CLAUDE_PROJECT_DIR` = project_dir; in skill
  files `${CLAUDE_SKILL_DIR}` = that skill's folder. Relative dependency paths
  resolve against the skill folder. Any remaining `$`, `*`, `?`, `<`, `{`, a
  relative hook path, or a permission error gives `unverified`. A missing hook
  script in a command that uses `[`, `test` or `||` is `unverified` (guarded).
- `mcp-matcher`: configured namespaces = server names from `iter_mcp_sources`,
  plus, for each plugin in the manifest, the names in its root's `.mcp.json`
  (`mcpServers` object or top-level server map) and in an inline `mcpServers`
  object of its `.claude-plugin/plugin.json`; characters outside
  `[A-Za-z0-9_-]` become `_`; plugin servers as `plugin_<plugin>_<server>`.
  A plugin whose root is missing, whose files do not parse, or whose
  `mcpServers` is not an object goes into `mcp_unknown_plugins`; only its
  `plugin_<plugin>_*` namespaces become `unverified`. Match is exact. Otherwise
  `unverified` when: the namespace is followed by a regex metacharacter other
  than `|` or `)`; it starts with `claude_ai_`; it is `ide` or
  `claude-in-chrome`; the manifest is None and it starts with `plugin_`; or
  `mcp_complete` is false (a settings, `.claude.json` or `.mcp.json` source
  did not parse; malformed-field problems do not count). Else `dangling`.
- `skill-permission`: name = target up to the first space, trailing `:*`
  removed (only the trailing `:*`; any other trailing `*` is a prefix match:
  `ok` if some installed skill matches, else `unverified`). `ok` if in `skills` (dir names and frontmatter `name` of personal
  and project skills, including `skills/synced/*/*/SKILL.md`, plus
  `commands/**/*.md` names with `:` for subfolders), or in any enumerated plugin
  inventory. A bare name found nowhere is `unverified` when any plugin
  inventory is None, the manifest is unreadable, or `skills_complete` is false
  (any skill or command file unreadable or over a limit).
  `plugin:skill`: plugin not installed gives `dangling`; skill present in that
  plugin's `skills/` or `commands/` gives `ok`; inventory None gives
  `unverified`; else `dangling`. A name equal to an installed plugin name with
  `:*` is `ok`; `name:*` for a name that is neither gives `dangling`. A name in `BUILTIN_SKILLS` (`init, review,
  security-review, code-review, simplify, update-config, keybindings-help,
  loop, schedule, claude-api, dataviz`) is `unverified`. Any `*` not handled above
  gives `unverified`. Else `dangling`.
- `enabled-plugin` and every plugin-dependent check: manifest missing or
  unreadable gives `unverified` ("could not verify"), never `dangling`.
  Plugin root = record `installPath`, else
  `cache/<marketplace>/<plugin>/<version>`. A `plugin.json` that declares
  `skills` or `commands` paths makes that plugin's inventory None.

Findings: `dangling` severities: hook-script HIGH; mcp-matcher, enabled-plugin,
skill-dependency MEDIUM; skill-permission LOW. Title
`dangling <kind>: <target>`. `unverified` is INFO, title
`could not verify <kind>: <target>`, `fix` = the reason. A source that exists
but cannot be read or parsed is a HIGH finding
`audit input unparseable; results incomplete`; a missing optional file or block
is silent. These source findings (including reused `problems`, relabelled
`audit="references"`, deduplicated on file and title) form a first group,
"input errors", before `KINDS`. An unreadable or invalid manifest is one HIGH
input finding plus one INFO per plugin pointer (not green); a missing manifest
is INFO only. Green means no finding above INFO.

Line numbers: the search is anchored after the owning key (`"hooks"`,
`"allow"`, `"deny"`, `"ask"`, `"enabledPlugins"`). Each config string consumes
the next occurrence of its JSON-quoted form by character offset (several may
share a line); all pointers from that string share it. For skills, the line in
the section. None when not found.

`SKILL.md`: frontmatter `name: audit-references`, description at most 250
characters starting "Use when". Steps: run
`python3 "${CLAUDE_SKILL_DIR}/scripts/references.py"`; print `header` first;
group findings by kind; "References audit: clean." when nothing is above INFO
(INFO still listed); end with a `## How to proceed` block: remove or repair
each dangling pointer at its `file:line`, check each "could not verify" entry by
hand, re-run. It never edits files. It has a `## Dependencies` section.

## Data flow

settings files and skill files -> `extract_pointers` (exclusion applied) ->
`resolve` against `Env` -> `Finding` list -> JSON -> `SKILL.md` renders.

## Reuse inventory

- `lib/claude_paths.py:config_dir` - config dir.
- `lib/findings.py:Finding, SEVERITIES, severity_rank, to_dict` - report model.
- `lib/plugins.py:read_installed_plugins` - manifest records. It returns `{}`
  on a bad manifest, so readability is checked separately with `json.loads`.
- `lib/frontmatter.py:fields` - skill `name`.
- `skills/audit-config/scripts/checks_security.py:settings_files,
  iter_mcp_sources` - settings paths and all MCP definition sources.
- `skills/audit-config/scripts/checks_hooks.py`: `flatten_hooks` is not reused
  (repeats matchers per hook, drops empty ones, crashes on malformed shapes).
  `resolve_executable` is not reused: it sees only `.sh/.bash/.py`, splits on
  whitespace and would miss the PRD's `.mjs` case.
- Plugin skill inventory: greps tried `def .*inventory`, `plugin.*skills` in
  `skills/audit-sessions/scripts`; that code is tied to session analysis, so a
  small directory listing is written here.

## Alternatives considered

1. Smallest diff: extend `audit-config` with a matcher and permission check.
   Rejected: the PRD asks for its own skill, and dependency paths are not
   settings.
2. Chosen: new skill, one script, reusing `lib/` and `audit-config` readers.
3. Move the MCP and hook readers into `lib/` first. Rejected: a refactor of
   working code outside this PRD's tree.

## Risks & edge cases

- Pending custody on PRD 00005 covers commits that added `iter_mcp_sources`. A
  revert of that range breaks this import; the tests would show it.
- `audit-config` already reports missing `.sh/.py` hook scripts, so a full
  config review can list one file twice. Accepted; the cross-link says so.
- Likely next changes: PRD 00017 (apply fixes) needs `kind`, `file`, `line`
  from findings; adding this audit to the orchestrator; `mcp__` permission
  entries as a sixth kind. `kind` lives in the title only, which 00017 would
  have to parse.
- `BUILTIN_SKILLS` goes stale as the harness adds skills; a new one shows as a
  LOW dangling entry.

## Test strategy outline

Fixtures in `tmp_path` with a fake config dir and `HOME` monkeypatched. Cases:
missing hook script at the right line; guarded and env-interpolated commands
are unverified; matcher for an absent server is dangling; server from a plugin
`.mcp.json` resolves; missing `Skill()` permission; `plugin:*` for an absent
plugin; unreadable `installed_plugins.json` gives only INFO for plugin checks;
broken dependency path; clean control with no finding above INFO; dev/local and
memory targets never enumerated; header names 00081.

## Review log

- dispatch 1 non-blockers: `||` guard hides danglers; env/basename interpreters,
  `uv run --with`, `if` segments lose scripts; `mcp__(a|b)` dropped; one odd MCP
  source disables matcher check; exclusion regex `memory/` too broad; inherited
  Python 3.9 crash (PRDs 00023/00024); manifest servers of uncached plugins
  missed; stale `BUILTIN_SKILLS` confirms danglers; tests lack `.mjs`,
  malformed-hooks, wildcard and `$VAR` cases.
- dispatch 1 questions: severity mix for unreadable manifest; labelling and order
  of reused problems; missing manifest vs `plugin_*` matchers; `~/.claude/`
  mapping under `CLAUDE_CONFIG_DIR`.
dispatch 1 (claude): cardinal-sin 0, blocker 6, non-blocker 9, question 4
- dispatch 2 non-blockers: per-scope completeness; `mcp__(a|b)` alternation;
  minified-JSON lines; add a read-only acceptance run on the real config.
- dispatch 2 question: manifest severity versus green (answered in Findings).
dispatch 2 (codex): cardinal-sin 1, blocker 9, non-blocker 5, question 1
- dispatch 3 open: unbounded traversal; manifest field validation; local inventory completeness for `plugin:skill` and `name:*`; malformed MCP fields; Markdown relative links; symlinked synced skills; exclusion leak in raw-segment targets; quoted shell operators; per-interpreter flags.
dispatch 3 (codex): cardinal-sin 1, blocker 8, non-blocker 1, question 0
