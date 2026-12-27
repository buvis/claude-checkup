# Agoge strategy profile: claude-checkup

Claude Code plugin (version still 0.2.2, much unreleased work): 12 audit skills plus 1 orchestrator (`skills/*/SKILL.md`), stdlib Python helpers (`skills/*/scripts/`, `lib/`), and a committed release payload (`dist/claude-checkup/`, built by `dev/bin/build-payload`).

`<T>` is the target worktree `/Users/bob/git/src/worktrees/claude-checkup/feature-00033-close-frontmatter-confinement-gaps`. `<S>` is the specialist's own scratch root, written out as a literal path (use the `/private/var/...` form). Findings of earlier reports in `docs/dev/project-management/audit-results/`, all still unwalked:

- `F#n`: `agoge-2026-12-27.md`, 78 findings at `3e368a2`.
- `B#n`: `agoge-2026-12-27-2.md`, 3 findings (PRD 00031, references and config audit).
- `C#n`: `agoge-2026-12-27-3.md`, 2 findings (PRD 00029, tombstones).
- `D#n`: `agoge-2026-12-27-4.md`, 27 findings at `b063557` (context audit, skill validator).

**Scope rule for this run.** No lane reports an F, B, C or D finding as new. If you meet one, name its number and move on. Spend the effort in this order:

1. **What changed since `b063557`** (`git -C <T> diff b0635578 HEAD -- . ":(exclude)docs/dev"`):
   - `skills/audit-authoring/scripts/check_authoring.py`: new, 515 lines, never seen by a lane. The main subject.
   - `skills/audit-authoring/SKILL.md`: new discovery commands, new "Structural hygiene" step.
   - `hook_commands.py` (references) and `tombstones.py`: PRDs 00031 and 00029. Only recon probed them (reports B and C); no lane did.
   - `audit_config.py`: refuses a settings or MCP file that is not a regular file.
   - 11 other SKILL.md files: text only (conventions path; rule-addition advice in `audit-sessions`).
   - `CHANGELOG.md`: 11 new lines.
2. **Re-checks of earlier findings that this change touches**, and only these: F#16 (config and authoring rows), F#23, F#24, F#32 and D#3 (does the new script repeat them?), F#57, F#64 and D#25 (the class, on the new entries), F#77. Report each as still there, fixed, or partly fixed, with command and output.
3. **Journeys, integrations and limits that no F, B, C or D finding covers.**

`audit_context.py`, `validate_skill.py`, `lib/`, `analyze.py`, `parser.py` and all other scripts are unchanged since `b063557`: their findings stand and are not run again. `hook_commands.py` and `audit_config.py` equal the revision of report B, `tombstones.py` equals that of report C. Recon ran B#2, B#3 and C#1 again: all still there.

**Settled points** of `docs/dev/project-management/reviews/00018-*` (R = review 1, RR = review 2). Report one only with a measured effect that the review does not have:

- Accepted by design: R21 (only blanket deny rules such as `Bash(curl:*)` count), R26 (quoted `|` and `;`, heredocs), R27 (`cmd | head`), R23, R24, R25, RR6 (differences to the PRD text).
- Discarded, but the audit file calls them real: R6 (a test file on a continued `python3 -m pytest \` line is flagged), R7 (the "never drop" rule in SKILL.md), RR2 (budget check skipped when settings are malformed), RR3 (an unreadable SKILL.md is only a count, without its name).
- Discarded as single-voice: R3, R4, R8 to R20, R22, RR4, RR5, RR7 (`$HOME/...` command words), RR8, RR9. R8 is a relative `--config`, R10 a quoted path with a space, R11 a `#` in a continued quote, R12 a deny list with a non-string, R13 a manifest without usable records, R15 repeated reads.

## Surfaces

### Lane setup (every lane reads this first)

The committed `<T>/dist/claude-checkup/` is **stale**: 20 files differ from a fresh build of HEAD, and `check_authoring.py` is missing in it. Never test it as if it were HEAD. Build the payload:

```
git clone <T> <S>/clone
python3 -I <S>/clone/dev/bin/build-payload --out <S>/payload
mkdir -p <S>/home/.claude <S>/proj
```

Check that `git --git-dir=<S>/clone/.git rev-parse HEAD` prints the sha of the freshness stamp. Then, with `<S>/proj` as the current directory:

```
env -u CLAUDE_CONFIG_DIR -u CLAUDE_CODE_SESSION_ID HOME=<S>/home PYTHONDONTWRITEBYTECODE=1 python3 <S>/payload/skills/<skill>/scripts/<script>.py <flags>
```

- Always unset `CLAUDE_CODE_SESSION_ID`: with an inherited id, `audit_spend.py` stops with rc 1. Do not use the home folder as current directory unless that is the probe: it changes results (see leads).
- Versions for comparison: before this change `mkdir -p <S>/prev`, then `git -C <T> archive b0635578 | tar -x -C <S>/prev`; the last release, the same with `v0.2.2` into `<S>/old`. Neither has `check_authoring.py`.
- To install from the clone, first run `python3 -I <S>/clone/dev/bin/build-payload` (no `--out`: it rebuilds `dist/` in the clone, which then equals `<S>/payload`).

Seed shapes (all accepted by the scripts in this recon):

- Personal skill: `<config>/skills/<name>/SKILL.md`, header `---`, `name:`, `description:`, `---`.
- Plugin: `<config>/plugins/installed_plugins.json` = `{"version":2,"plugins":{"pl@mk":[{"scope":"user","version":"1.0.0","installPath":".."}]}}`, files in `<config>/plugins/cache/mk/pl/1.0.0/skills/<name>/SKILL.md`. This is enough for the audits. The real client loads only a plugin that it installed itself, or one given with `--plugin-dir`.
- Deny rules: `settings.json` = `{"permissions":{"deny":["Bash(curl:*)"]},"skillListingBudgetFraction":0.01}`; a plugin named `aegis` with `hooks/prefer_tools.py` that holds `DENY = {"cat": "..", "head": ".."}`. The real aegis source has the same shape: a flat literal dict with `grep`, `find`, `cat`, `head` among its keys.
- Exec-form hook: `{"type":"command","command":"bash","args":["-c","/opt/a.sh ; /opt/b.sh"]}` under `hooks.Stop[].hooks`.
- Tombstone register: `<home>/.local/state/claude-checkup/tombstones.json` = `[{"name":"x","decided_on":"2026-01-01","successor":"y","artifacts":["/gone/x"]}]` (a list).
- Transcripts: `<config>/projects/<P>/<session>.jsonl`; `<P>` is the resolved project path with every non-alphanumeric character replaced by `-`. Rows: `{"type":"user","cwd":..,"sessionId":..,"timestamp":"2026-12-27T10:00:00.000Z","message":{"role":"user","content":"text"}}`, and `"type":"assistant"` with `"message":{"id":..,"role":"assistant","model":"claude-sonnet-4-5","usage":{"input_tokens":..,"output_tokens":..,"cache_read_input_tokens":..,"cache_creation_input_tokens":..},"content":[{"type":"tool_use","id":"t1","name":"Bash","input":{"command":".."}}]}`. Tool error: a user row with content `[{"type":"tool_result","tool_use_id":"t1","is_error":true,"content":".."}]`.

Machine guards, as observed on 2026-12-27. A refusal is final: report the probe `unverified` with the refusal text, do not retry it through another tool.

- Refused today: `tail` on a file (the message points to the Read tool). Refused in earlier runs: `cat`, `grep`, `find`, file `head`/`tail`, `cat > file <<EOF`, `tee` into `/var/folders`, `env ... /usr/bin/time -l`, recursive `rm`, `env ... bash <script>`, `python3.14 <script>`, a shell `for` loop around test runs.
- Worked: `mkdir -p`, `git clone`, `git archive | tar -x`, `sed -n`, `rg`, `jq`, `diff -rq`, `df | tail`, `env ... python3 <script>`, `env ... claude ...`, `uv run`, and **inline `python3 - <<'EOF'`**, also to write seed files into `<S>` and to run many cases with a timeout each.
- Free disk: 70 GB. Recon's scratch root was 531 MB, mostly Python builds.

### The real client, without a login (verified in this recon)

Claude Code 2.1.358 answers with a scratch config, a dummy key and a dead address. The API address is dead, so no prompt can reach a server; other traffic is switched off by a variable, not measured. Run it with `<S>/proj` as the current directory:

```
env -u CLAUDE_CODE_SESSION_ID -u CLAUDE_CODE_OAUTH_TOKEN -u CLAUDECODE HOME=<S>/home CLAUDE_CONFIG_DIR=<S>/home/.claude ANTHROPIC_API_KEY=dummy ANTHROPIC_BASE_URL=http://127.0.0.1:9 CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 CLAUDE_CODE_MAX_RETRIES=0 claude -p "/context" --no-session-persistence
```

With the same prefix:

- **`claude -p "/context"`**, rc 0: model, window (`400k` for the default model), and a table of each memory file, agent and skill that is loaded, with tokens. A skill whose description was dropped shows `< 20`.
- **Keep `--no-session-persistence` for `/context`.** Without it the client writes a transcript into the seeded home, and `audit_prefix.py` then fails on it ("no usable usage", F#42).
- **Load the payload:** add `--plugin-dir <S>/payload`. All 13 skills are listed.
- **See the text that the model gets:** `claude --plugin-dir <S>/payload -p "/claude-checkup:<skill>"` **without** `--no-session-persistence` ends with rc 1 (`ECONNREFUSED`), but the transcript under `<config>/projects/` holds the full skill text with all placeholders filled in (the second `user` row), and an attachment `skill_listing` with the descriptions that the model sees.
- **SessionStart hooks run** in such a call, and the real record is `{"type":"attachment","attachment":{"type":"hook_success","hookEvent":"SessionStart","content":"..","stdout":"..",...}}`. The shape that the context audit reads is right.
- **`claude plugin validate <dir>`**, rc 1 on the payload (reserved name, F#41). `claude plugin marketplace add <S>/clone`, `install claude-checkup@claude-checkup`, `disable ...`, `list --json`: rc 0.

Still not possible: any model answer. So model judgment, dashboard, consent and cleanup steps stay `unverified`.

### Test suite (red on one Python)

From `<S>/clone`, after `mkdir -p <S>/tmp`:

```
env HOME=<S>/home TMPDIR=<S>/tmp UV_CACHE_DIR=<S>/uvcache UV_PYTHON_INSTALL_DIR=<S>/uvpy uv run --no-project --python 3.14 --with pytest python -m pytest . -q -p no:cacheprovider
```

Add `--managed-python` for the uv builds, `--python /usr/bin/python3` for 3.9.6. Results at HEAD (macOS):

| Python | Result |
|---|---|
| 3.14.10, Homebrew (the one that this command picks) | **1 failed, 3330 passed** |
| 3.14.11, uv-managed | 3331 passed |
| 3.15 | 3331 passed |
| 3.10.22, uv-managed | 3331 passed |
| `/usr/bin/python3` 3.9.6 | 3325 passed |

- The failure is D#24, unchanged: `test_deeply_nested_transcript_line_is_passed_over`, "DID NOT RAISE RecursionError". A fault of the test, not of the product.
- `dev/bin/release-checks` was not run by recon. By reading it is `uv run --with pytest python -m pytest . -q`; `uv python find` in the clone gives a uv-managed 3.15, which is green. The review of PRD 00018 records it with exit 0.
- CI (`.github/workflows/test.yml`): 3.10 and 3.14 on ubuntu-latest, 3.9 on ubuntu-24.04. The branch has no upstream, so CI has not run on it.

### CLI entry points (run)

All 12 ran from the fresh payload without a traceback: on an empty config with 3.9.6, and on a seeded config (3 skills, 2 plugins, hooks, deny rules, 2 sessions) with 3.15.3.

| Script | Flags | Empty config | Seeded |
|---|---|---|---|
| `audit-authoring/scripts/check_authoring.py` **(new)** | `--config` (the other scripts say `--config-dir`) | rc 0, JSON, 1 INFO | rc 0, 11 findings, all planted |
| `audit-authoring/scripts/validate_skill.py <skill-dir>` | none | rc 0 on `audit-config` | rc 0 |
| `audit-config/scripts/audit_config.py` | `--config-dir --project-dir` | rc 0, JSON | rc 0 |
| `audit-references/scripts/references.py` | `--config-dir --project-dir` | rc 0, JSON | rc 0 |
| `audit-tombstones/scripts/tombstones.py` | `--register --config-dir --project-dir` | rc 0 | rc 0, "green, 1 tracked" |
| `audit-filesystem/scripts/audit_filesystem.py` | `--config-dir` | rc 0, JSON | rc 0 |
| `audit-context/scripts/audit_context.py` | `--config-dir --mcp-tools --context-window` | rc 0, JSON | rc 0 |
| `audit-sessions/scripts/analyze.py` | `--days --claude-dir --projects-dir` | rc 1, "projects dir not found" | rc 0 |
| `audit-prefix/scripts/audit_prefix.py` | `--project --budget --history --skip-probe --json-only` | rc 1, "no transcript found" | rc 0 with `--skip-probe --project <S>/proj` |
| `audit-native-parity/scripts/parity_report.py` | `--config --register --schema --json-only` | rc 0 (real schema download) | rc 0 |
| `audit-frictions/scripts/audit_frictions.py` | `--days --project --json-only` | rc 1, "no transcript scanned" | rc 0 |
| `audit-spend/scripts/audit_spend.py` | `--days --budget-prefix --json-only` | rc 1, "no projects scanned" | rc 0 |

`audit-mcp-health` and `audit-claude-config` have no script. Writes: `audit_prefix.py` appends to `~/.local/state/claude-checkup/prefix-history.jsonl`; without `--json-only`, frictions and spend write `docs/dev/project-management/audit-results/audit-{frictions,spend}-<date>.md` under the current directory.

### Leads from this recon (measured once each; a lane must confirm and judge them)

`check_authoring.py`:

- **L1 Listing budget against the real client.** The audit takes fraction x 200,000 tokens. With 40 skills, 9,280 characters of plain English and fraction 0.01 it warns (`3172 tokens, budget 2000`), while the client lists all 40. With 40 longer descriptions the client drops some at 0.01 **and also when the key is not set**; the audit then says only INFO `listing budget not set`.
- **L2 Skills that the client never lists count too.** 40 skills with `disable-model-invocation: true`: the client lists 0, the audit warns `3224 tokens, budget 2000`.
- **L3 A disabled plugin is still checked as "active".** After `claude plugin disable` the client lists 0 of its skills, the audit still scans 13.
- **L4 Plugin folder.** Version `1.0.0+build.5` (D#3): 0 skills, nothing said. Two scopes (F#24): only the first record. Absolute path as version: the audit scans a skill folder outside the cache.
- **L5 One odd `prefer_tools.py` ends the whole audit.** `DENY = ` plus 200,000 minus signs: `MemoryError` traceback, rc 1, empty stdout on 3.10, 3.14 and 3.15. `a.b.b...` or `1+1+...` with 200,000 parts: crash, rc -11, on 3.10. Any marketplace can ship a plugin named `aegis`.
- **L6 Slow line.** One line of code spans of growing length: 80 KB 0.55 s, 321 KB 4.1 s, 1.28 MB 32.7 s. Six other shapes up to 320 KB stayed under 0.2 s.
- **L7 Silent cases.** A `--config` that does not exist: rc 0, clean (F#23 class). `sudo curl`, `X=1 curl`, `$(curl ..)`, `if curl`, `/usr/bin/curl` and fences marked `shell`, `zsh`, `console` or nothing: no finding. The PRD asks only for the first word in `bash` and `sh` fences, so judge the text of the report, not the scope.
- **L8 Fix text.** For a plugin skill the fix is `chmod +x <path in the plugin cache>`; SKILL.md says not to edit the cache.

Elsewhere:

- **L9 "Never drop" rule (R7), now measured.** The model reads "Never drop a hit whose path starts with `/private/.../payload`", but the finding title holds the literal `${CLAUDE_PLUGIN_ROOT}/...`.
- **L10 Discovery commands.** `rg --files` obeys ignore files: with `~/.claude` as a git repository and `.gitignore` = `*` plus `!skills/`, the plugin command prints nothing (with `plugins/` alone it still works). `rg -L` lists `skills/group/inner/SKILL.md`; the client and the script do not count such a skill.
- **L11 Config audit in the home folder.** With the home folder as current directory, each permission finding comes twice, and each settings key gets LOW `project key '...' duplicates the global value`: it compares `settings.json` with itself.
- **L12 Changelog.** "a named pipe ... no longer hangs the check script" is under Fixed, but the script is new in this release (class of F#64 and D#25).
- **F#77 looks fixed:** the client expanded all 13 skills, no placeholder was left, and every absolute path in the text exists.

### Release payload and install

- `build-payload --out <S>/payload` is rc 0. That the committed `dist/` lags is by design until the release (PRD 00021), and no test compares the two. `dev/bin/release-build` only calls `build-payload` in its own repo: run it only in a clone.
- Install into a scratch config from the clone with a rebuilt `dist/`: rc 0, and `check_authoring.py` on that install gives 13 skills and no finding but the INFO.
- Local `master` is an ancestor of HEAD (0 behind, 26 ahead). No merge probe is needed.
- `dev/bin/release` was **not run** and must not be: it pulls `../claude-plugins` and starts the shared release script. No push, no network writes.

### Browser, dev server, database

- No browser surface: no tracked HTML, JS, TS, CSS or `package.json` (the only web asset is `.herdr/icon.svg`), no web server. `python3` has no `playwright` module. Browser builds exist in the user's Playwright cache, but the project has nothing to open in them.
- No dev server, no port, no database. Persisted state: prefix history, tombstone register, Markdown reports, and an undo journal and trash root that the model writes, not a script.

### External services

| External | Used by | Reachable |
|---|---|---|
| Anthropic API | `audit_prefix.py` probe, model steps of every skill | no; the client itself works, see above |
| `https://www.schemastore.org/claude-code-settings.json` | `parity_report.py` default run | yes (rc 0); `--schema <file>` works offline |
| `claude --version` | `parity_report.py` | yes |
| Live MCP tool list | `audit-mcp-health`, `audit-context --mcp-tools` | no |
| warden log `<config>/warden-audit.jsonl` | `audit-config` | file can be faked |
| `rg`, `jq` | authoring skill; MCP and frictions skills | yes |
| PyYAML (reference parser for a lane) | - | yes, in `python3` |
| `../claude-plugins`, GitHub, CI | release | not used |

### Defects that PRDs own

- **On hold:** 00037 (central marketplace source, F#78), 00017 (apply layer), 00010 (routing skill). Name the PRD and move on.
- **Done, so no owner for what is left:** 00018, 00020, 00029, 00031, 00033.

## Per-specialist strategy

Each lane follows "Lane setup" and "Scope rule" and runs the scripts of `<S>/payload`.

| Specialist | Verdict | Tactics or reason |
|---|---|---|
| walter | armed | (1) The authoring audit as a user journey with `check_authoring.py`: seed 10 to 15 realistic skills (tables of contents, examples in code, paths of the user's own repo, paths of another skill, links with `:12` and `#part`, `./scripts/x.sh`, script names with a space, numbered lists with indented fences, a script without a shebang). Count true and false findings per check. Then follow each `fix` and run again: does the finding go away, and does the skill work? (2) L1 and L2 against the real client: 10, 40 and 150 skills; fraction unset, 0.005, 0.01, 0.02; models with a 200k and a 400k window; descriptions in English and in Japanese; the key in `settings.local.json` and in project settings. State when the warning is right, false or missing. (3) L3 with a disabled plugin, and with a plugin that is enabled only in one project. (4) L11: run all scripts from the home folder and from a project; which results change, and would the advice harm the settings? (5) References audit after PRD 00031 as a journey: one hook written in shell form and in exec form, with quotes, `&&`, `env`, a `.py` argument and a plain path that holds a space: same scripts listed? B#2 is known. |
| heidi | armed | Integration only, no db. (1) Bad-input matrix for `check_authoring.py`: `settings.json`, `installed_plugins.json`, `SKILL.md`, a file in `scripts/`, `prefer_tools.py`, and the folders `skills/`, one skill, `scripts/`, `plugins/cache/`; each unreadable, not UTF-8, FIFO, folder in place of a file, dead link, link loop, empty. Set a timeout; restore modes after `chmod 000`. Which cases give no note at all? RR2 and RR3 are known. (2) F#16 again: config audit with a pipe as `settings.json`, `settings.local.json`, `.claude.json`, `.mcp.json`, `CLAUDE.md` and warden log; check script with a pipe as `CHANGELOG.md` and as a script. (3) F#24 and D#3 in the new caller (L4), with real installs by `claude plugin install`; plugins whose skills are in another folder (`skills` key in `plugin.json`). (4) One skill, two scripts and the client: where do `validate_skill.py`, `check_authoring.py` and `/context` disagree on what exists, loads or is described? (5) Text against output: the SKILL.md step, L8, L9 and L10; F#57 with `CLAUDE_CONFIG_DIR` set; the orchestrator's use of the new JSON (INFO findings only: does its status rule say PASS or INFO?). (6) Deny words against the real rule: which instructions does the seeded aegis-shaped hook name but the script miss, and the reverse, within `bash` and `sh` fences? (7) Tombstones after PRD 00029: false survivors (URLs, `sed` expressions, JSON in arguments) on 20 to 30 realistic hooks, `<S>/prev` against `<S>/payload`. |
| judy | unarmed | No browser surface: the tracked files hold no HTML, JS or server, and nothing listens on a port. Output is CLI text or JSON and model-written text. |
| wendy | armed | (1) The 11 new `[Unreleased]` lines (`git -C <T> diff b0635578 HEAD -- CHANGELOG.md`), each run on `<S>/old`, `<S>/prev` and `<S>/payload`: is it true now, and did 0.2.2 have the problem that "Fixed" describes? L12; F#64 and D#25 are known for older lines. (2) F#77: all 13 skills in the client (method above), and the same from an installed copy; also a skill opened by reading the file, where placeholders stay literal. (3) Docs: README row of `audit-authoring` (R20 is known: report only a wrong statement), `--help` and docstring of the new script, `--config` against `--config-dir`, `reference/conventions.md` against the new output (severity scale, `fix` empty on INFO). (4) Release rehearsal in a clone: rebuild `dist/`, raise the version in all manifests, upgrade an installed 0.2.2; the cache must hold `check_authoring.py`, and the skill must find it. (5) Python support: the new script on 3.9.6 and 3.10 with the seeds of the other lanes. Do not repeat F#25, F#40, F#41, F#58 to F#61, F#63, D#20, D#24, D#27. Never run `dev/bin/release`. |
| peggy | armed | Synthetic data in `<S>`, at least three sizes per probe, wall time and peak memory measured inside a Python script (`time.perf_counter`, `resource.getrusage(RUSAGE_CHILDREN)`), a timeout on every run. (1) `check_authoring.py`: 100, 1,000 and 5,000 skills; one skill with 1,000, 10,000 and 50,000 files in `scripts/` (nested, not executable); 100, 1,000 and 10,000 path words; thousands of cached plugins; SKILL.md of 1, 10 and 50 MB; output bytes with many findings. (2) L6: growth order, and the smallest file that takes 10 s. Try the other patterns as well (`_COMMENT`, `_FENCE`, `_path_word`, `_BLANKET` on a long deny rule). (3) `tombstones.py` after PRD 00029, `<S>/prev` against `<S>/payload`: nested quotes and long hook commands up to the 4,096-character limit (`MAX_COMMAND`), 100 to 2,000 hooks, 1 to 200 register entries. (4) `hook_commands.py`: many exec-form hooks with long arguments; B#3 is known. (5) Share of the new script in a full audit on one realistic home (50 skills, 20 plugins). Do not repeat F#35, F#36, F#65, F#70 to F#76, D#7. |
| trudy | armed | Seeded scratch config only, fake secrets only. (1) `check_authoring.py` on untrusted plugins: L5 (smallest input, each Python; can a plugin hide other findings by ending the audit?), a second plugin named `aegis` that adds or replaces deny words, L4 with `..` and absolute versions, links that leave the skill folder (`scripts/` as a link to `/`, link loops), dead-path words with `..` that show whether a file exists elsewhere. (2) What the output carries: control characters, very long words, fake finding text and instructions to the model in path words, script names and plugin names; `shlex.quote` in the `chmod` fix with odd names (run it in scratch only); is a token in a path word printed? (3) `hook_commands.py` after PRD 00031: which argument shapes still print a secret in a pointer title (the changelog says that inline values are gone)? `--out=VALUE/b.sh` is known. (4) `tombstones.py`: does the wider candidate set print more of a hook command than before? C#2 is known. (5) `audit_config.py`: device files, links to `/dev/zero`, sockets and links to pipes as settings and MCP files. Do not repeat F#1 to F#8, F#26 to F#31, F#65 to F#69, D#3, D#8 to D#10. |

## Mocking strategy

Everything probed this way reports `mocked`, never `verified`.

- Model answers: not mocked. Use the real client for what it loads and expands; what the model then does stays `unverified`.
- `claude -p` probe of the prefix audit: a Python executable named `claude` in `<S>/bin/stub`, first on `PATH`, that writes one JSONL row `{"type":"assistant","message":{"role":"assistant","usage":{..}}}` to `<config>/projects/<P of the cwd>/probe.jsonl`. Needed only for a new prefix journey.
- Settings schema: `--schema <S>/schema.json` with a small `{"properties": {...}}`. A run without `--schema` uses the real network and is not mocked.
- aegis: a seeded plugin with a `DENY` dict. The script reads it as a file, so it counts as input. A claim about the installed aegis needs its real source; the real `~/.claude` is off limits.
- warden log: `<S>/home/.claude/warden-audit.jsonl`, rows `{"ts": .., "cmd": .., "decision": "allow"}`.
- MCP servers: fake `.claude.json`, `.mcp.json` and plugin manifests with inert commands; `--mcp-tools N` for the context audit.
- Seeded config, skills and transcripts are inputs, not mocks.
- `/warden:review-decisions`, GitHub, CI, release script: not mocked; out of scope.

## Authoring assignments

Durable tests are worth it for the Python surface only, under pytest (command above): `skills/*/scripts/` beside the existing `test_*.py` files, `lib/tests/`, and `dev/tests/` for the payload. First candidates, all for `check_authoring.py` (in `test_authoring_checks.py` or `test_authoring_run.py`): a `prefer_tools.py` that the parser cannot take (L5: rc 0 and one INFO), a time limit for one long line of code spans (L6), a disabled plugin and a version with `+` (L3, L4). Open from the last run: the control line of `test_deeply_nested_transcript_line_is_passed_over` (D#24). Tests must pass on Python 3.9, 3.10, 3.14 and 3.15 with stdlib only. Name helper modules `test_*_fixtures.py`, or the payload ships them. No test that the committed `dist/` equals a fresh build (PRD 00021). No durable tests that need the real client: CI does not have it. The master authors, on a branch, after the lanes report.

## Pins and vetoes

Human-owned. A veto means that specialist never runs.

Authorization: not asserted

## Freshness stamp

- Recon date: 2026-12-27
- Target HEAD: 9c1eb7728c44ab6a2ac0c430a7d49a4945491218
