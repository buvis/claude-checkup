# Agoge strategy profile: claude-checkup

Claude Code plugin (version still 0.2.2, much unreleased work): 12 audit skills plus 1 orchestrator (`skills/*/SKILL.md`), stdlib Python helpers (`skills/*/scripts/`, `lib/`), release payload (`dist/claude-checkup/`, built by `dev/bin/build-payload`).

`<T>` is `/Users/bob/git/src/github.com/buvis/claude-checkup` (branch `master`). `<S>` is the specialist's own scratch root, written out as a literal path (the `/private/var/...` form).

## Scope rule

No lane reports a known item as new. If you meet one, name it and move on. Known items:

- Findings in `docs/dev/project-management/audit-results/`: `F#n` = `agoge-2026-12-27.md` (78), `B#n` = `-2.md` (3), `C#n` = `-3.md` (2), `D#n` = `-4.md` (27), `E#n` = `-5.md` (12). Also `agoge-2026-12-25.md` and `-26.md`.
- Held triage stubs `prds/hold/00051` to `00058` (hook reader defects, see Surfaces).
- All rows of `reviews/00041-*-review-2.md` (open) and discarded entries in `reviews/0003{8,9}-*-ledger.json` and `00041-*-ledger.json`. Read them before you report on those files.

Owners of earlier findings:

| PRD | State | Owns |
|---|---|---|
| 00038 | done | F#21,40,50,58,60,62,63,64; B#2; C#1; D#20,24,25; E#7,10,11,12 |
| 00039 | done | F#34; D#1,6,18; E#1 |
| 00040 | hold, not built | F#11,32; D#2,5 |
| 00041 | hold, commits on master | F#6,10,27,28; B#1; E#9 |
| 00042-00050 | backlog | F#1-5,7,8,12-15,19,24-26,29-31,34,36-38,48,49,56,59; D#3,4,11,26; E#2,3,4,6 |

E#5 and E#8 have no owner.

Effort order:

1. **Changed since `9c1eb77`** (`git -C <T> diff 9c1eb77 HEAD -- . ":(exclude)docs/dev"`):
   - `lib/hook_commands.py` (moved from audit-references, much larger), `skills/audit-config/scripts/checks_hooks.py`, `references.py`. **Main subject**, never seen by a lane. Its review stopped at the cap.
   - `lib/context_window.py` (new), `lib/tokens.py`, `audit_context.py`, its SKILL.md, and one-line budget changes in `audit_prefix.py`, `audit_spend.py`, `audit_frictions.py`. Never seen.
   - `lib/skill_listing.py` (new) and `check_authoring.py` listing check.
   - `CHANGELOG.md`, `README.md`, manifest descriptions, SKILL.md of authoring, claude-config, config, context, frictions, references, tombstones.
2. **Re-checks that the change touches:** E#1 and the 00038 rows (claimed fixed), D#1, D#6, E#9, F#6, F#10, F#27, F#28, B#1, F#16 (config). Report each as still there, fixed, or partly fixed, with command and output.
3. Journeys and limits that no known item covers.

Unchanged since `9c1eb77` (findings stand, do not run again): `validate_skill.py`, `lib/plugins.py`, `tombstones.py`, filesystem, sessions and native-parity scripts.

## Surfaces

### Lane setup

The committed `<T>/dist/` is stale (PRD 00021 accepts this until release). Never test it as HEAD. Build:

```
git clone <T> <S>/clone
python3 -I <S>/clone/dev/bin/build-payload --out <S>/payload
mkdir -p <S>/home/.claude <S>/proj <S>/tmp
```

With `<S>/proj` as current directory:

```
env -u CLAUDE_CONFIG_DIR -u CLAUDE_CODE_SESSION_ID -u ANTHROPIC_MODEL HOME=<S>/home PYTHONDONTWRITEBYTECODE=1 python3 <S>/payload/skills/<skill>/scripts/<script>.py <flags>
```

- Unset `CLAUDE_CODE_SESSION_ID` (else `audit_spend.py` stops rc 1). `ANTHROPIC_MODEL` now changes the context window.
- Comparison trees: `mkdir -p <S>/prev`, `git -C <T> archive 9c1eb77 | tar -x -C <S>/prev`; the last release, `v0.2.2` into `<S>/old`.

Seed shapes:

- Skill: `<config>/skills/<name>/SKILL.md` with `name:`, `description:` header.
- Plugin: `<config>/plugins/installed_plugins.json` = `{"version":2,"plugins":{"pl@mk":[{"scope":"user","version":"1.0.0","installPath":".."}]}}`, files in `<config>/plugins/cache/mk/pl/1.0.0/`.
- Settings: `{"model":"sonnet","permissions":{"deny":["Bash(curl:*)"]},"hooks":{"Stop":[{"hooks":[{"type":"command","command":"bash","args":["-c","/opt/a.sh ; /opt/b.sh"]}]}]}}`. aegis: plugin `aegis` with `hooks/prefer_tools.py` holding `DENY = {"cat": ".."}`.
- Tombstones: `<home>/.local/state/claude-checkup/tombstones.json` = `[{"name":"x","decided_on":"2026-01-01","successor":"y","artifacts":["/gone/x"]}]`.
- Transcripts: `<config>/projects/<P>/<session>.jsonl`, `<P>` = project path with non-alphanumerics as `-`. Rows: `{"type":"user"|"assistant","cwd","sessionId","timestamp","message":{..}}`; assistant message has `id`, `model`, `usage`, `content` with `tool_use`.

Machine guards: a refusal is final, report `unverified` with its text. `cat`, `grep`, `find`, file `head`/`tail` and recursive `rm` are refused. `rg`, `sed -n`, `git clone`, `git archive | tar -x`, `env .. python3 <script>`, `env .. claude`, `uv run` and inline `python3 - <<'EOF'` (also for seed files and timeouts) work.

### Test suite (red on Python 3.9)

From `<S>/clone`:

```
env HOME=<S>/home TMPDIR=<S>/tmp UV_CACHE_DIR=<S>/uvcache UV_PYTHON_INSTALL_DIR=<S>/uvpy uv run --no-project --python 3.14 --with pytest python -m pytest . -q -p no:cacheprovider
```

For 3.10 add `--managed-python` and use `--python 3.10`; for 3.9 use `--python /usr/bin/python3`.

| Python | Result at HEAD |
|---|---|
| 3.14.10 Homebrew | 4206 passed |
| 3.15 | 4206 passed |
| 3.10 uv-managed | 4206 passed |
| 3.9.6 | **3 collection errors**, rc 2; with `--continue-on-collection-errors` 3962 passed, 3 errors |

The 3.9 cause: `skills/audit-context/scripts/test_audit_context.py:631` uses `dict | None` in a signature; `test_audit_context_output.py` and `_window.py` import that module. The scripts themselves run on 3.9. `.github/workflows/test.yml` has a 3.9 job; `master` is 214 commits ahead of `origin/master`, so CI has not run it. **No PRD or report owns this.** D#24 no longer fails.

`dev/bin/release-checks` not run.

### CLI entry points (run)

All run from the payload without traceback on 3.9.6 and 3.15.3, empty and seeded: `check_authoring.py` (`--config`), `audit_config.py`, `references.py`, `tombstones.py`, `audit_filesystem.py` (`--config-dir`, `--project-dir` where it applies), `audit_context.py` (`--context-window --mcp-tools`), `analyze.py`, `audit_prefix.py` (`--skip-probe --project <dir> --json-only`), `parity_report.py` (`--schema <file> --json-only`), `audit_frictions.py` and `audit_spend.py` (`--json-only`), `validate_skill.py <skill-dir>`. On an empty config, analyze, prefix, frictions and spend give rc 1 with a message. `audit-mcp-health` and `audit-claude-config` have no script.

Writes: `audit_prefix.py` appends to `~/.local/state/claude-checkup/prefix-history.jsonl`; frictions and spend without `--json-only` write reports under the current directory.

### Real client without login

Claude Code 2.1.358. Config scratch, dummy key, dead API address:

```
env -u CLAUDE_CODE_SESSION_ID -u CLAUDE_CODE_OAUTH_TOKEN -u CLAUDECODE -u ANTHROPIC_MODEL HOME=<S>/home CLAUDE_CONFIG_DIR=<S>/home/.claude ANTHROPIC_API_KEY=dummy ANTHROPIC_BASE_URL=http://127.0.0.1:9 CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 CLAUDE_CODE_MAX_RETRIES=0 claude --plugin-dir <S>/payload -p "/context" --no-session-persistence < /dev/null
```

- Shows model, window, loaded memory files, agents and skills with tokens (all 13 skills of the payload listed). Very short or dropped descriptions both show `< 20`: use descriptions of 100+ characters.
- `-p "/claude-checkup:<skill>"` without `--no-session-persistence` ends rc 1, but the transcript under `<config>/projects/` holds the expanded skill text (no placeholder left for audit-context).
- `claude plugin marketplace add <S>/clone` (after `python3 -I <S>/clone/dev/bin/build-payload`) and `plugin install claude-checkup@claude-checkup` work. `plugin validate` fails on the reserved name (F#41).
- No model answer is possible: judgment, consent and cleanup steps stay `unverified`.

### Seen in recon (known, for orientation)

With hooks `eval "/usr/bin/nice -n 10 /x/risky.sh"`, `bash -c "bash '$HOME/hooks/a.sh'"` and `ssh host "/usr/bin/login FAKEPW deploy.sh"`: the references audit shows `/usr/bin/nice` (00052), says `single-quoted variable is not expanded` (00054), and both audits print `FAKEPW` (00053).

### No browser, dev server, database

No tracked HTML, JS, TS, CSS or `package.json`, no server, no port, no database. `python3` has no `playwright` module.

### External services

| External | Used by | Reachable |
|---|---|---|
| Anthropic API | prefix probe, model steps | no |
| schemastore settings schema | `parity_report.py` without `--schema` | yes at last recon; `--schema` works offline |
| `claude --version`, `rg`, `jq`, PyYAML | parity, skills, lane checks | yes |
| Live MCP tool list | mcp-health, `audit-context --mcp-tools` | no |
| warden log `<config>/warden-audit.jsonl` | audit-config | fake file |
| `../claude-plugins`, GitHub, CI | release | not used |

`dev/bin/release` must **not** run (pulls a sibling repo, starts the release script). No push, no network writes.

## Per-specialist strategy

Each lane follows "Lane setup" and "Scope rule".

| Specialist | Verdict | Tactics or reason |
|---|---|---|
| walter | armed | (1) Hook journey: 15 to 20 realistic hooks, shell and exec form (`$HOME`, `$CLAUDE_PROJECT_DIR`, quotes, spaces in paths, `env`, `uv run`, `bash -c`, pipes, `curl \| bash`), with real and missing and non-executable scripts. Run config and references audits: true and false findings, do the two agree, does following each `fix` clear it and leave the hook working? `<S>/prev` against `<S>/payload` for regressions. (2) Context audit journey against `/context`: model unset, alias, full id, `[1m]`, `ANTHROPIC_MODEL`, project and local settings; window, `window_source`, `over_budget` and the 30% warning; do context, prefix, spend and the orchestrator text agree on the 50,000 budget? Totals that count the wrong files are 00040. (3) E#1 re-check: 10, 40, 150 skills, fraction unset and set, 200K and 400K model. |
| heidi | armed | Integration only, no db. (1) `lib/hook_commands.py` through both callers: odd and hostile hook entries (wrong types at each level, huge `args`, NUL, unbalanced quotes, link loops, pipe, folder, unreadable script); any traceback, hang or silent skip? 00058 is known. (2) `context_window.py` against the client for model ids of each family, and odd values (not a string, empty, unknown, NaN, pipe or unreadable settings files): is the source named right and is a skipped file listed? (3) `skill_listing.py` against `/context`: `when_to_use`, hidden skills, Japanese, block scalars, partly unreadable skill, huge or negative fraction. (4) F#16 (config) again with pipes made from Python. (5) SKILL.md text against the JSON keys that the changed scripts now print, including the orchestrator's new context line. |
| judy | unarmed | No browser surface: no tracked HTML, JS or server, nothing listens on a port. Output is CLI text, JSON and model-written text. |
| wendy | armed | (1) The Python 3.9 collection failure above: confirm, find the commit, report it. (2) Each `CHANGELOG.md` line changed since `9c1eb77`, checked on `<S>/old`, `<S>/prev`, `<S>/payload`: true now, and did 0.2.2 have the fault that "Fixed" describes? Lines named by the plan step on the skill validator (R3, R6 of `reviews/00038-*`) are known. (3) Re-check the 00038 rows of the owner table. (4) README and manifest descriptions against the payload. (5) Release rehearsal in a clone: rebuild `dist/`, raise the version in all manifests, upgrade an installed 0.2.2; `lib/` new modules must be in the cache and every changed script must run from there. |
| peggy | armed | Synthetic data, three sizes per probe, wall time and peak memory inside Python (`time.perf_counter`, `resource.getrusage(RUSAGE_CHILDREN)`), timeout on each run. (1) `lib/hook_commands.py`: long commands, long single words, deep nested quotes and `bash -c`, many `args`, 100 to 2,000 hooks; `<S>/prev` against `<S>/payload`. (2) `checks_hooks.py` with large hook scripts. (3) `skill_listing` and the listing check with 100 to 5,000 skills and large headers. (4) `audit_context.py` with large settings files. B#3, F#35,36,65,70-76, D#7 are known. |
| trudy | armed | Seeded scratch config, fake secrets only. (1) Secret values in output of config and references audits beyond the shapes of 00053, 00056, 00057: which forms still print them? (2) Can a hook hide a risky or download-and-run script from the config audit (wrappers, quoting, shell options, encodings)? 00052, 00054, 00055 and review R10, R11 are known. (3) The `chmod` advice for hook paths with hostile names (run in scratch only). (4) Control characters and instructions to the model in printed targets and in `window_source`. (5) A hostile project folder: can its settings silence the context warning, or make a script read a device or a pipe? F#1-8,26-31,65-69, D#3,8-10 are known. |

## Mocking strategy

Everything probed this way reports `mocked`, never `verified`.

- Model answers: not mocked; they stay `unverified`.
- Prefix probe: a Python executable `claude` in `<S>/bin/stub`, first on `PATH`, that writes one assistant row with `usage` to `<config>/projects/<P>/probe.jsonl`.
- Settings schema: `--schema <S>/schema.json` with `{"properties":{..}}`.
- warden log: rows `{"ts":..,"cmd":..,"decision":"allow"}`.
- MCP servers: fake `.claude.json`, `.mcp.json`, plugin manifests with inert commands; `--mcp-tools N`.
- aegis, skills, transcripts, settings: inputs, not mocks. The real `~/.claude` is off limits.
- GitHub, CI, release script: out of scope.

## Authoring assignments

Python surface only, under pytest (command above): `skills/*/scripts/test_*.py`, `lib/tests/`, `dev/tests/`. First: make the three audit-context test modules collect on 3.9; then hook reader cases for confirmed findings (`lib/tests/test_hook_commands*.py`). Tests pass on 3.9, 3.10, 3.14, 3.15 with stdlib only. Helper modules are named `test_*_fixtures.py`, else the payload ships them. No test that `dist/` equals a fresh build, none that needs the real client. The master authors, on a branch, after the lanes report.

## Pins and vetoes

Human-owned. A veto means that specialist never runs.

Authorization: not asserted

## Freshness stamp

- Recon date: 2026-12-28
- Target HEAD: 5d6a5533e1068836f8773dec20c2acad206a4ee7
