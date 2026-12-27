# Agoge strategy profile: claude-checkup

Claude Code plugin (version still 0.2.2, much unreleased work): 12 audit skills plus 1 orchestrator (`skills/*/SKILL.md`), stdlib Python helpers (`skills/*/scripts/`, `lib/`), and a committed release payload (`dist/claude-checkup/`, built by `dev/bin/build-payload`).

`<S>` is the specialist's own scratch root, written out as a literal path. `D#n` is finding n of `docs/dev/project-management/audit-results/agoge-2026-12-25.md` (mostly verified at `b48e3a1`). `E#n` is finding n of `agoge-2026-12-26.md` (almost all unverified: the disk was full). Between the last stamp and this one, no product script under `skills/` or `lib/` changed, only tests and release wiring.

## Surfaces

### Lane setup (every lane reads this first)

```
git clone /Users/bob/git/src/github.com/buvis/claude-checkup <S>/clone
mkdir -p <S>/home/.claude <S>/proj
```

Then, with `<S>/proj` as the current directory:

```
env -u CLAUDE_CONFIG_DIR -u CLAUDE_CODE_SESSION_ID HOME=<S>/home PYTHONDONTWRITEBYTECODE=1 python3 <S>/clone/dist/claude-checkup/skills/<skill>/scripts/<script>.py <flags>
```

- Always unset `CLAUDE_CODE_SESSION_ID`: a lane inherits it, and `audit_spend.py` then stops with rc 1 ("running session ... not found").
- Old version for comparison: `mkdir -p <S>/old`, then `git -C <target> archive v0.2.2 | tar -x -C <S>/old`. Its config audit ran on the same seeded home.
- Transcripts go to `<S>/home/.claude/projects/<P>/<session>.jsonl`. `<P>` is the resolved project path (on macOS it starts with `/private`) with every non-alphanumeric character replaced by `-`.
- Rows that all transcript scripts accepted: `{"type":"user","cwd":..,"sessionId":..,"timestamp":"2026-12-27T10:00:00.000Z","message":{"role":"user","content":"text"}}`, and `"type":"assistant"` with `"message":{"id":..,"role":"assistant","model":"claude-sonnet-4-5","usage":{"input_tokens":..,"output_tokens":..,"cache_read_input_tokens":..,"cache_creation_input_tokens":..},"content":[{"type":"tool_use","id":"t1","name":"Bash","input":{"command":".."}}]}`. A tool error is a user row whose content is `[{"type":"tool_result","tool_use_id":"t1","is_error":true,"content":".."}]`. Timestamps must be recent.
- Installed plugin: `plugins/installed_plugins.json` = `{"version":2,"plugins":{"pl@mk":[{"scope":"user","version":"1.0.0","installPath":".."}]}}`, files in `plugins/cache/mk/pl/1.0.0/`.

Machine guards, as observed on 2026-12-27. A refusal is final: report the probe `unverified` with the refusal text, do not retry it through another tool.

- Refused: `cat`, `grep`, `find`, file `head`/`tail`, also `cat > file <<EOF` (the hook says to use the Write tool); `tee` into `/var/folders`; `env ... /usr/bin/time -l ...`; recursive `rm`.
- Worked: `mkdir -p`, `git clone`, `git archive | tar -x`, `sed -n` to read, `rg`, `env ... python3 <script>`, `bash <script>`, `python3 <script>`. Not tested: inline `python3 - <<'EOF'` and plain `>` redirects.
- Lanes have no Write tool. The master should put seed and timing scripts into scratch before the dispatch.
- Free disk: 92 GB. Check `df -h` first; ENOSPC spoiled the previous run. Recon's scratch root was 492 MB.

### Test suite (green)

```
env HOME=<S>/home TMPDIR=<S>/tmp UV_CACHE_DIR=<S>/uvcache UV_PYTHON_INSTALL_DIR=<S>/uvpy uv run --no-project --python 3.14 --with pytest python -m pytest . -q -p no:cacheprovider
```

Run from `<S>/clone`, after `mkdir -p <S>/tmp`. Results on 2026-12-27 (macOS):

| Python | Result |
|---|---|
| 3.14.10 | 2832 passed |
| 3.10.22 | 2832 passed (E#5 is fixed) |
| `/usr/bin/python3` 3.9.6 | 2826 passed; the 6 missing cases are the huge-integer parameters, not collected on 3.9.6 |

- `dev/bin/release-checks` in the clone: 2832 passed.
- CI (`.github/workflows/test.yml`): 3.10 and 3.14 on ubuntu-latest, 3.9 on ubuntu-24.04. The worktree plan records a green run at `aca16ad`; recon did not query GitHub. HEAD is 19 commits ahead of `origin/master`.

### CLI entry points (run)

All 11 ran from the payload without a traceback: on an empty config with 3.9.6, and on a seeded config (two sessions, one hook, two grants) with 3.15.3.

| Script | Flags | Empty config |
|---|---|---|
| `audit-config/scripts/audit_config.py` | `--config-dir --project-dir` | rc 0, JSON |
| `audit-filesystem/scripts/audit_filesystem.py` | `--config-dir` | rc 0, JSON |
| `audit-context/scripts/audit_context.py` | `--config-dir --mcp-tools --context-window` | rc 0, JSON |
| `audit-sessions/scripts/analyze.py` | `--days --claude-dir --projects-dir` | rc 1, "projects dir not found" |
| `audit-prefix/scripts/audit_prefix.py` | `--project --budget --history --skip-probe --json-only` | rc 1, "no transcript found"; seeded with `--project <S>/proj`: rc 0 (the default project is the config dir) |
| `audit-authoring/scripts/validate_skill.py <skill-dir>` | none | rc 0 on `audit-config` |
| `audit-references/scripts/references.py` | `--config-dir --project-dir` | rc 0, JSON |
| `audit-tombstones/scripts/tombstones.py` | `--register --config-dir --project-dir` | rc 0 |
| `audit-native-parity/scripts/parity_report.py` | `--config --register --schema --json-only` | rc 0 |
| `audit-frictions/scripts/audit_frictions.py` | `--days --project --json-only` | rc 1, "no transcript scanned" |
| `audit-spend/scripts/audit_spend.py` | `--days --budget-prefix --json-only` | rc 1, "no projects scanned" |

`audit-mcp-health` and `audit-claude-config` have no script. The first `jq` command of the frictions skill worked on real output.

Writes: `audit_prefix.py` appends to `~/.local/state/claude-checkup/prefix-history.jsonl`; `tombstones.py` reads `~/.local/state/claude-checkup/tombstones.json`; without `--json-only`, frictions and spend write `docs/dev/project-management/audit-results/audit-{frictions,spend}-<date>.md` under the current directory (seen).

### Release payload (works)

- `python3 -I <S>/clone/dev/bin/build-payload --out <S>/payload` is rc 0. The committed `dist/claude-checkup/` equals the fresh build: 47 files, same bytes and modes, no test, conftest or fixture file (E#19 is fixed).
- `dev/bin/release-build` in the clone is rc 0 and leaves `git status` empty. Run it only in a clone: it rebuilds `dist/` in its own repo.
- Guards seen: a non-payload folder and `skills/` as `--out` are refused with rc 2, and the content stays.
- By reading: no test compares the committed `dist/` with the sources, so an edit to `skills/` without a rebuild would pass the suite.

### Plugin install (works locally; validator fails)

With `HOME=<S>/home CLAUDE_CONFIG_DIR=<S>/home/.claude`, Claude Code 2.1.358:

- `claude plugin marketplace add <S>/clone`, then `claude plugin install claude-checkup@claude-checkup`: rc 0. The marketplace `source` is now `./dist/claude-checkup`; `claude plugin list --json` shows `readFromFolder` = `<S>/clone/dist/claude-checkup`. The cached copy equals the payload.
- Upgrade in a scratch marketplace from tag `v0.2.2` to HEAD: `marketplace update` and `plugin update` are rc 0 and `readFromFolder` becomes `dist/claude-checkup`; the cache folder keeps the old 0.2.2 files (with `dev/` and `conftest.py`), because the version did not change.
- The main install route of the README is different: `../claude-plugins/.claude-plugin/marketplace.json` has a `url` source to the repo root, not to `dist/`. Hold stub PRD 00037 owns that change.
- **Still failing (D#27):** `claude plugin validate` is rc 1 (reserved name) for `<S>/clone` and for the payload.

### Skills in a live session (not established)

`claude --plugin-dir <S>/clone/dist/claude-checkup -p "reply ok"` under a scratch config: "Not logged in", rc 1. The real login was not used. So no SKILL.md behavior (model judgment, dashboard, consent and cleanup steps, MCP rubric) can be verified here.

### Release tooling

`dev/bin/release` was **not run** and must not be: it pulls `../claude-plugins` and starts the shared release script. By reading, that script runs `release-checks` before the version bump and `release-build` after it.

### Browser, dev server, database

- No browser surface: no tracked HTML, JS or web server (only `.herdr/icon.svg`). Playwright browsers are cached on this machine, but `python3` has no `playwright` module.
- No dev server, no listening port, no database. Persisted state: prefix history, tombstone register, Markdown reports, and an undo journal and trash root that the model writes, not a script.

### External services

| External | Used by | Reachable |
|---|---|---|
| `claude -p` / Anthropic API | `audit_prefix.py` probe, every skill | no (not logged in under scratch) |
| `https://www.schemastore.org/claude-code-settings.json` | `parity_report.py` default run | default run was rc 0; `--schema <file>` works offline |
| `claude --version` | `parity_report.py` | yes |
| Live MCP tool list | `audit-mcp-health`, `audit-context --mcp-tools` | no |
| warden: `<config>/warden-audit.jsonl`, `/warden:review-decisions` | `audit-config`, orchestrator | file can be faked; the command was not tried |
| `jq` | `audit-mcp-health`, `audit-frictions` SKILL.md | yes (1.7.1) |
| `../claude-plugins`, GitHub | release | read the file only |

### Defects that open PRDs already own

00029 (tombstone candidates in nested commands), 00031 (shell commands in reference pointers), 00033 (frontmatter confinement gaps), 00037 (central marketplace source). If you meet one, name the PRD and move on.

## Per-specialist strategy

Each lane follows "Lane setup" above and runs the payload scripts. Report each D/E re-check as still there, fixed, or not reproduced, with command and output.

| Specialist | Verdict | Tactics or reason |
|---|---|---|
| walter | armed | (1) Re-check by running: D#1 (delete the first recorded `cwd` of a live project that has `memory/`, run `audit_filesystem.py`: still called orphaned? the fix is now a move), D#4 (two install records, two versions in cache), D#5 and D#17 (`audit_context.py` with `rules/`, an `@AGENTS.md` import, a plugin set to `false`, memory topic files), D#6 (recon saw it again on 2026-12-27: `CRITICAL hook script not found: $HOME/.claude/hooks/ok.sh` for an existing script; also test `$CLAUDE_PROJECT_DIR`), D#15 (slash-command record), D#21 (missing `--config-dir`, all scripts), D#34 (nested rules; aborted newest transcript), E#14 (`parity_report.py` on an empty config). (2) Install journey from `<S>/clone`, then check that every command and relative path in each installed SKILL.md exists in the payload. (3) Seeded, empty and malformed runs of all 11 CLIs as each SKILL.md invokes them; frictions with its `mktemp` and three `jq` commands exactly as written; tombstones from `references/tombstones.example.json`; prefix baseline then growth. (4) Run the move, journal and undo commands of `reference/conventions.md` in scratch, then undo them. |
| heidi | armed | Integration only, no db. (1) Re-check by running: D#12 (warden rows `cd /tmp/p && npm test`, `timeout 5 pytest -q`; mocked), D#14 (plugin `.mcp.json`), D#19 (`{"permissions": []}` in a project), D#20 = E#10 (`"pl@mk": "oops"`), D#22 (relative and symlinked config dir), D#23 (byte `0xff` in a transcript), D#24 (invalid skill: exit code and streams), D#31 (`{"type":"user","message":"x"}`), D#35 and D#36 (prefix history; mocked), E#3 (`0xff` transcript with `audit_filesystem.py`), E#4 (FIFO as `settings.json`; set a timeout), E#7 (corrupt `installed_plugins.json` with `audit_context.py`), E#8 (`chmod 000` project folder with `analyze.py`), E#9 (unreadable memory file, and a folder named `x.md`). (2) The same bad inputs (unreadable, non-UTF-8, FIFO, wrong type, dangling link) against every script: reported, dropped or crashed? (3) SKILL.md to script contracts: flags, JSON fields, exit codes, and each `scanned.*`/`skipped` field that orchestrator Step 5 names. (4) `CLAUDE_CONFIG_DIR` against `--config-dir`/`--config`/`--claude-dir`; the `CLAUDE_CODE_SESSION_ID` stop, which only spend has. Restore modes after `chmod 000`. |
| judy | unarmed | No browser surface: the tracked files contain no HTML, JS or server. Output is CLI text or JSON and model-written text. |
| wendy | armed | (1) Re-check by running: D#13 (3.9.6 `audit_config.py` with a plugin and an MCP server configured, old against new), D#20 = E#10 (against its changelog line), D#27 (validator, still fails), D#33 = E#16 (`sandbox`, `theme`, `language` in settings), D#28 = E#11 (the frictions and spend reports show the new path; compare old and new orchestrator text), D#32 = E#17 (`claude plugin list --available --json`; the file still says "6 audit skills"), E#18 (`plugin.json` description). Close E#5 and E#19: recon verified both fixed. (2) Each `[Unreleased]` entry of `CHANGELOG.md`, old (`<S>/old`) against new, above all skipped inputs, FIFO settings, frontmatter and cleanup entries. (3) Payload: edit a file under `skills/` in the clone without a rebuild and run `dev/tests`: does anything notice a stale `dist/`? Does "installs from this repo's own marketplace no longer carry tests" hold after an upgrade from 0.2.2? (4) README claims: skill table, counts, Python 3.9, report path, and the main install route against its `url` source (00037 owns the fix). (5) Version agreement across `plugin.json`, both marketplaces and `dist/`. `release-checks` and `release-build` only in the clone; never `dev/bin/release`. |
| peggy | armed | Synthetic data under `<S>/home/.claude`, at least three sizes per probe, wall time and peak memory measured inside a Python timing script (`time.perf_counter`, `resource.getrusage(RUSAGE_CHILDREN)`), because `env ... /usr/bin/time -l` is refused. (1) Re-check by running: D#16 (four 243-character `grep` commands against four short ones), D#29 (unbroken `a-a-a` string of 20, 80, 160 KB in a prompt), D#30 (output bytes at 500 and 8,000 sessions), D#37 (old files outside `--days`), D#38 (1,000 and 20,000 grants), E#12 (`references.py` with 1,000 and 16,000 permission rules), E#13 (unresolved `Skill()` rules times 10 and 100 plugins), E#20 (`tombstones.py`, many wildcard entries on one large folder), E#21 (`audit_frictions.py` output size with 1 MB error messages), E#22 (`validate_skill.py` on 20 and 160 KB of unclosed links). (2) New: `audit_spend.py` and `audit_frictions.py` over thousands of transcripts and one very large file. Set a timeout on every run; delete large data sets if the guards allow it, else report their size. |
| trudy | armed | Seeded scratch config only, fake secrets only. (1) Re-check by running: D#2 (plugin cache entry that links to a work folder), D#3 (folder names with a space, `;` and a quote; read the new move commands, run them only on scratch copies), D#7 (inline `curl` pipe hooks), D#8 (`bypassPermissions`, `additionalDirectories: ["/"]`, `Read(//**)`), D#9 (tokens in transcripts, `analyze.py`), D#10 (tokens in grants), D#11 (token shapes and places), D#18 (quoted hook path), D#25 (probe stderr through a stub; mocked), E#1 (link at `docs/dev/project-management/audit-results/audit-spend-<date>.md` and at a parent folder, target file in `<S>`), E#2 (token in a tool error: frictions JSON and Markdown), E#6 (token on a memory line that cites a missing path), E#15 (`references.py` on a long run of `[`, with a timeout). (2) Untrusted input to new scripts: tombstone register globs, pointer targets that are FIFOs, links or huge files, hostile `--register` and `--schema` files, `claude` resolved from `PATH`. (3) `build-payload --out` guards inside `<S>`: links, marker forgery, `..`. (4) D#26 is text review only: report it `unverified`. |

## Mocking strategy

Everything probed this way reports `mocked`, never `verified`.

- `claude -p`: a Python executable named `claude` in `<S>/bin/stub`, put first on `PATH`. It writes one JSONL row `{"type":"assistant","message":{"role":"assistant","usage":{..}}}` to `<config>/projects/<P of the cwd>/probe.jsonl`. Recon ran this with 20,010 then 30,010 tokens: baseline, then "prefix creep +50%". Add failing (stderr text), timeout and no-transcript variants.
- `claude --version` (parity): the same stub, for old-version and failure cases.
- Settings schema: `--schema <S>/schema.json` with a small `{"properties": {...}}`. A run without `--schema` uses the real network and is not mocked.
- warden log: `<S>/home/.claude/warden-audit.jsonl`, rows `{"ts": .., "cmd": .., "decision": "allow"}` (shape from `skills/audit-config/scripts/test_checks.py`).
- MCP servers: fake `.claude.json`, `.mcp.json` and plugin manifests with inert commands. `--mcp-tools N` for `audit_context.py`. Live tool matching cannot be mocked.
- Seeded config and transcript files are inputs, not mocks, but claims about real record shapes rest on the test fixtures (`test_frictions_fixtures.py`, `test_spend_fixtures.py`).
- `/warden:review-decisions`, GitHub, release script: not mocked; out of scope.

## Authoring assignments

Durable tests are worth it for the Python surface only, under pytest (command above): `skills/*/scripts/` beside the existing `test_*.py` files, `lib/tests/`, and `dev/tests/` for the payload (first candidate: the committed `dist/` equals a fresh build). They must pass on Python 3.9, 3.10 and 3.14 with stdlib only. Name helper modules `test_*_fixtures.py`, or the payload ships them. No durable tests for SKILL.md behavior beyond the text-contract tests in `lib/tests/`: there is no runner for model behavior. The master authors, on a branch, after the lanes report.

## Pins and vetoes

Human-owned. A veto means that specialist never runs.

Authorization: not asserted

## Freshness stamp

- Recon date: 2026-12-27
- Target HEAD: 3e368a2ec4a4327b034df5e76006af59be9a9227
