# Design: Fix audit-authoring accuracy and add its missing checks

## Architecture fit

Same layering as the other scripted audits: a skill-local script under
`skills/audit-authoring/scripts/` does the deterministic work and imports the
shared, stdlib-only `lib/`; `SKILL.md` runs it and keeps the judgment calls.
PRD 00023 sets the floor to Python 3.9 and adds it to CI, so no syntax or API
newer than 3.9; each new module starts with `from __future__ import annotations`.

## Module placement

New:
- `skills/audit-authoring/scripts/check_authoring.py`
- `skills/audit-authoring/scripts/test_authoring_checks.py`

Edits:
- Citation text: `skills/{audit-authoring,audit-claude-config,audit-config,audit-context,audit-filesystem,audit-prefix}/SKILL.md`
  (`audit-prefix` is newer than the PRD; its acceptance command covers every hit).
- `skills/audit-authoring/SKILL.md`: Discover block; Structural hygiene.
- `skills/audit-sessions/SKILL.md`: the "Rule addition" line.
- `CHANGELOG.md` `[Unreleased]`: required by the project changelog rule for
  `feat`/`fix` commits, in the same commit.

No change to `lib/`.

## Interfaces & contracts

SKILL.md text:
- Every `reference/conventions.md` citation becomes `${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`.
- Discover block: `rg --files -L -g 'SKILL.md' ~/.claude/skills` (personal) and
  `rg --files -g 'SKILL.md' ~/.claude/plugins/cache` (plugin), plus one sentence
  that keeps native Glob as the alternative when the build registers it. No line
  starts with `Glob `. The two commands sit in a `bash` fence, so the deny check
  covers them.
- audit-sessions: "Rule addition: edit the user-global instructions file
  (AGENTS.md when CLAUDE.md imports it) or an appropriate rules file."
- Structural hygiene: the two bullets (non-executable files; stray
  README/CHANGELOG) are removed. The section first says to run
  `python3 "${CLAUDE_SKILL_DIR}/scripts/check_authoring.py"` **once for the whole
  audit** (it covers every personal and active plugin skill) and to report its
  findings once. Only the `@`-path bullet stays under "For each skill directory".
  The word `stray` appears nowhere in the file. The "Offer remediation"
  `chmod +x` sentence stays.
- The same section adds: the script-failure contract applies to this script;
  drop a dead-path hit whose line names another skill's file or an example; for
  a finding under the plugin cache, report it for the plugin's source repo and
  do not edit the cache. The heading loses `(model)`, and the intro sentence on
  deterministic work names both scripts.
- Audit-authoring Discover: a sentence says to use `$CLAUDE_CONFIG_DIR` in place
  of `~/.claude` when it is set.

`check_authoring.py`, all findings are `findings.Finding` with `audit="authoring"`,
`file=str(<SKILL.md or offending file>)`, `line` set when the hit is in SKILL.md:

```python
def discover_skills(config: Path) -> list[tuple[Path, Path | None]]
def dead_references(skill_dir: Path, plugin_root: Path | None) -> list[Finding]
def non_executable_scripts(skill_dir: Path, plugin_root: Path | None = None) -> list[Finding]
def deny_words(config: Path) -> tuple[dict[str, str], list[Finding]]
def denied_instructions(skill_dir: Path, deny_words: dict[str, str]) -> list[Finding]
def listing_budget(descriptions: list[str], fraction: float | None) -> list[Finding]
def run(config: Path) -> dict
def main() -> int
```

Shared body parsing (one private line-based scanner used by the three body
checks): a fence opens on a line whose stripped form starts with three or more
backticks or tildes and closes on a line of the same character, at least as
long, with nothing else; an unclosed fence runs to end of file. It yields
(line number, fence language, line) for fenced lines and (line number, text) for
inline code spans outside fences. Frontmatter is skipped. A missing or
unreadable SKILL.md yields nothing. Read with `encoding="utf-8", errors="replace"`.

`discover_skills`: personal `config/"skills"/*/SKILL.md` with `plugin_root=None`;
plugin: for each `enumerate_plugins(config/"plugins"/"cache", read_installed_plugins(config))`
with an `active_version`, `(info.cache_dir/active_version).glob("skills/*/SKILL.md")`
with `plugin_root=info.cache_dir/active_version`. Sorted, stable order.

`dead_references`: candidates are whitespace-split words of inline spans and
fenced lines. Strip leading quotes and brackets, then strip from the end any run
of the characters `" ' . , ; : ) ] }` as one set, then a trailing `:<digits>` or
`#<anchor>`. Keep words starting with
`${CLAUDE_SKILL_DIR}/`, `${CLAUDE_PLUGIN_ROOT}/`, `scripts/`, `references/`,
`reference/` or `assets/`. Skip if the part after the placeholder holds `<`,
`*` or `{`. `${CLAUDE_SKILL_DIR}/` and bare segments resolve against
`skill_dir`; `${CLAUDE_PLUGIN_ROOT}/` against `plugin_root`, skipped when it is
`None`. Missing target: `HIGH`, title `skill references missing path <p>`
(`<p>` is the word as written), one per (path, line).

`non_executable_scripts`: for each file under `skill_dir/"scripts"` (recursive),
`rel` = its path relative to `skill_dir`. It is run by path when the first word
of any fenced line, quotes stripped, names this very file. Two forms are
relative: `rel` and `./rel`. Every other word must resolve to the file: replace
`${CLAUDE_SKILL_DIR}` with `skill_dir` and `${CLAUDE_PLUGIN_ROOT}` with
`plugin_root` (no match when `plugin_root` is `None`), expand a leading `~` with
`os.path.expanduser`; a word that still holds `$` or is not absolute is no
match; otherwise it matches only when `Path(word).resolve() == file.resolve()`
(`OSError` or `RuntimeError`: no match). There is no suffix match of any kind:
`${CLAUDE_PLUGIN_ROOT}/scripts/run.sh` must not flag the skill's own
`scripts/run.sh`, and `~/.claude/skills/<same name>/scripts/run.sh` must not
flag a same-named skill under another root (test both).
Run by path and `st_mode & 0o111 == 0`: `LOW`, title
`script <rel> is run by path but is not executable`, fix
`chmod +x <shlex.quote(file)>`.

Fix strings for the other findings: dead path `create the file or correct the
path`; CHANGELOG `move the history to the repo CHANGELOG and delete this file`;
denied `use a form the rule allows; newer aegis allows head/tail after a pipe
with no file operand`; over budget `shorten skill descriptions or raise
skillListingBudgetFraction`.
`skill_dir/"CHANGELOG.md"` exists: `LOW`, title `skill dir holds CHANGELOG.md`.
README.md is never flagged.

`deny_words`: returns word -> source label (`settings`, `aegis`, or
`settings and aegis`) plus notes.
- settings: `config/"settings.json"` `permissions.deny`, only blanket entries,
  matching `^Bash\(([^\s:()*]+)(?::\*| \*)\)$` (an exact rule such as
  `Bash(curl)` blocks only that command and is ignored). `settings.local.json`
  is out of scope (PRD: global settings). An argument-scoped rule such as
  `Bash(git push --force:*)` or `Bash(mkdir *dev/local*)` does not block the
  bare word and is ignored. Missing file: no words. Unparseable or wrong shape:
  no words and one `INFO` `settings.json unreadable; its deny rules are not checked`.
- aegis: every `enumerate_plugins` entry named `aegis` with an active version;
  `hooks/prefer_tools.py` under it, `ast.parse` only, never imported. Words are
  the string constant keys of a module-level `DENY = {...}` (`Assign` or
  `AnnAssign`, value `ast.Dict`). Missing, unparseable (`SyntaxError`,
  `ValueError`, `RecursionError`, `OSError`) or no such dict: one `INFO`
  `aegis deny table unreadable; only settings deny rules are checked`.
  A dict with a `**` unpacking or a non-string-constant key yields the literal
  keys plus the same `INFO`. No aegis install: silent.

`denied_instructions`: fenced lines of `bash`/`sh` fences only. First cut each
line at its comment (`#` at line start or after whitespace, outside quotes), so a
comment's trailing `\` joins nothing; then join lines ending in `\`, split on
`\|\||&&|\||;`, take the first word of each segment. Hit: `MEDIUM`, title
`instruction runs <word>, denied by <source>`, one per segment.

`listing_budget`: `fraction is None` -> one `INFO` `listing budget not set`.
Otherwise `n = prose_tokens(total whitespace words of descriptions)`,
`b = fraction * 200000` (not rounded); `n > b` -> `MEDIUM`
`skill descriptions use <n> tokens, budget <b>` `(estimate)`, with `<b>` printed
as `repr(int(b))` when `b.is_integer()` else `repr(b)`, so the text never
contradicts the comparison. `settings.json` is read once; when it exists but is
unreadable, only the unreadable `INFO` is emitted and the budget check is
skipped (neither `not set` nor `invalid`).

`run`: `fraction` = settings `skillListingBudgetFraction` when it is a finite
int or float above 0 and not a bool, else `None`. A present but invalid value
gives one `INFO` `listing budget setting is invalid` in place of `not set`.
`words, notes = deny_words(config)` runs once before the skill loop and `notes`
are added once. A description counts only when it is a `str`; an absent one is
ignored. When the plugin cache holds plugins but `read_installed_plugins`
returns `{}`, one `INFO` `plugin manifest unreadable; plugin skills and aegis
rules are not checked`. Descriptions come from `typed_fields` for
every discovered skill, none excluded (PRD R8d). A SKILL.md whose description `typed_fields` cannot
read adds to one `INFO` `<k> skill descriptions unreadable, not counted`.
Returns `{"audit": "authoring", "scanned": {"config_dir": str, "skills": int},
"findings": [to_dict(f) for f in sort_findings(...)], "summary": {sev: count}}`,
the shape of `audit_config.py`.

CLI: `--config DIR`, default `claude_paths.config_dir()`; prints `run()` as
indented JSON, exit 0. `lib/` bootstrap as in `audit_config.py`
(`parents[2] / "lib"` from the script dir, exit loudly if absent).

## Data flow

config dir -> `words, notes = deny_words(config)` once -> `discover_skills` ->
per skill: `dead_references`, `non_executable_scripts(skill_dir, plugin_root)`,
`denied_instructions(skill_dir, words)`,
description collection -> `listing_budget` once -> sort -> JSON on stdout ->
the model merges it into the severity report.

## Reuse inventory

- `lib/findings.py` `Finding`, `SEVERITIES`, `sort_findings`, `to_dict`.
- `lib/plugins.py` `read_installed_plugins(config)`, `enumerate_plugins(cache_dir, installed)`.
- `lib/frontmatter.py` `typed_fields(text)`, `DOCUMENT`.
- `lib/tokens.py` `prose_tokens(word_count)`.
- `lib/claude_paths.py` `config_dir()`.
- `validate_skill.py` `_check_references` checks markdown links only and
  deliberately removes code spans; it does not overlap with `dead_references`
  and stays unchanged (stdlib-only, owned by PRD 00008).
- Fence scanning: nothing found in `lib/`; `audit_context.py` counts fences for
  tokens but exposes no line iterator.

## Alternatives considered

1. Smallest diff: fix the SKILL.md text and reword the model bullets. Rejected:
   the PRD's defects were noisy or missed model judgments; only code gives a
   repeatable result and tests.
2. Extend `validate_skill.py`. Rejected: it runs per personal skill and prints
   text lines; these checks span all skills, plugins, settings and hooks and
   need the findings schema.
3. Chosen: one new script. The extra size buys fixture tests and a self-test
   over this repo's skills.

## Risks & edge cases

- aegis 0.5.0 lets a fileless stream trim (`cmd | head`) through, but the check
  reads only the `DENY` keys, so it reports it. The PRD asks for this; the
  finding is MEDIUM and the user judges it.
- A bare `scripts/...` mention that names a path in the user's repo, not the
  skill, yields a false HIGH. Accepted by the PRD's token rule.
- Splitting on `|` ignores quoting; a denied word directly after a quoted `|`
  would be reported.
- Heredoc bodies inside a shell fence are read as commands.
- Likely next changes: warden rules (non-goal; `deny_words` takes another source
  without signature change), more body checks (reuse the scanner), a
  configurable context window for the budget (today fixed at 200000).
- aegis layout drift: one INFO, never a crash.

## Test strategy outline

pytest in `test_authoring_checks.py`, `tmp_path` fixtures, import via the script
dir on `sys.path`. One test per rule:
- dead refs: missing `scripts/missing.py` and bare `reference/conventions.md`
  give two HIGH; existing, `<`, `*`, and `plugin_root=None` give none; every dir
  in this repo's `skills/` gives zero with the repo root as `plugin_root`; a
  missing `${CLAUDE_PLUGIN_ROOT}/reference/missing.md` with a plugin root is HIGH.
- scripts: fenced first-token non-executable `run.sh` LOW; interpreter-run
  `x.py`, `test_x.py`, README.md nothing; CHANGELOG.md LOW; two skills with the
  same directory name under different roots, each with a non-executable
  `scripts/run.sh`, and a fence that runs the absolute path of the first: only
  the first is flagged.
- denied: aegis `head` MEDIUM; settings `curl` MEDIUM; no aegis leaves settings
  only; prose ignored; argument-scoped deny ignored; unparseable hook gives one
  INFO and exit 0 through the CLI.
- budget: 0.0001 with two 20-word block-scalar descriptions MEDIUM; absent key
  INFO only.

Fail-first for the bare reference, `foo | head` and over-budget fixtures.

The PRD's R1 command (`rg -n "conventions\.md" skills`) also searches the test
and script files, so neither file may hold that filename literally on any line:
build it as `"reference/" + "conventions" + ".md"`.

## Review log
- dispatch 1 non-blockers: false HIGHs for paths of another skill or examples
  (21 hits in 12 live skills, risk text understates it); strip set omits `}`;
  disabled plugins counted; non-finite budget fraction crashes `round`;
  `Bash(curl)` exact rule treated as blanket; audit-authoring intro, heading and
  script-failure text become stale; no "do not edit the plugin cache" sentence.
- dispatch 1 questions: `fix` text per finding; `settings.local.json` scope;
  does an absent description count as unreadable; `deny_words` must be called
  once, its notes added once.
dispatch 1 (claude): cardinal-sin 0, blocker 1, non-blocker 7, question 4
- dispatch 2 non-blockers: a missing or malformed plugin manifest drops plugin
  skills and aegis words silently; no fixture requires a HIGH for a missing
  `${CLAUDE_PLUGIN_ROOT}` target; Discover commands hardcode `~/.claude` while
  the script honors `CLAUDE_CONFIG_DIR`; repeated denied command on one line
  yields one finding; token count in the budget title is not labelled estimate.
dispatch 2 (codex): cardinal-sin 0, blocker 2, non-blocker 5, question 0
dispatch 3 (codex): cardinal-sin 0, blocker 1, non-blocker 4, question 1
- run 1 ended failed (dispatch 3 blocker: script run once per skill). Blocker and
  the listed non-blockers are folded into the text above; disabled plugins stay
  counted (accepted limit: the installed manifest is the source). Run 2 follows.
- run 2 dispatch 1 non-blockers: dead-path drop rule should read the paragraph
  and cover user-repo paths; "Data flow" still shows `deny_words` per skill (the
  `run` paragraph governs); `OSError` on existence/stat must yield no finding,
  with a test; `Bash(curl*)` should also count as blanket; aegis clause of the
  deny fix text only for `head`/`tail` from aegis; test outline lacks cases for
  the newer contracts.
- run 2 dispatch 1 questions: `typed_fields` returning `None` counts as
  unreadable (never call `.get` on it); backtick fence with a backtick in its
  info string does not open; language is the first info word, lowercased.
dispatch 1 (claude): cardinal-sin 0, blocker 0, non-blocker 6, question 2
- run 2 dispatch 2: blocker (suffix match flags the wrong script) fixed above.
  Non-blockers: the model's recursive `rg` discovery and the script's fixed-depth
  glob can list different skills (accepted); unreadable settings vs `not set`
  and `:g` formatting fixed above. Question (Discover fence language): `bash`.
dispatch 2 (codex): cardinal-sin 0, blocker 1, non-blocker 3, question 1
dispatch 3 (codex): cardinal-sin 0, blocker 1, non-blocker 4, question 0
- Run 2 failed with one blocker open: the `"/" + skill_dir.name + "/" + rel`
  suffix form flagged a same-named skill's script under another root. Proposed
  fix: expand `~` and the two placeholders, resolve the word to a real path and
  require it to equal `file.resolve()`; only `rel` and `./rel` stay relative
  forms. Test two same-named skills under different roots.
- Attended repair, 2026-12-25: that blocker closed by hand with the proposed fix
  (`non_executable_scripts` text and one new test case). No review dispatch ran
  on this repair. The implementation review of the PRD is the next check. The
  non-blockers below stay open for the implementer.
- Open non-blockers with fixes: read settings once in `run` and pass the parsed
  dict to `deny_words`; the dead-path drop rule keeps explicit
  `${CLAUDE_PLUGIN_ROOT}` hits; a valid empty manifest must not report
  unreadable; an integer budget fraction must not call `int.is_integer()` on 3.10.
