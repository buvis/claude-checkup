# Agoge strategy profile: claude-checkup

Claude Code plugin (version still 0.2.2, much unreleased work): 12 audit skills plus 1 orchestrator (`skills/*/SKILL.md`), stdlib Python helpers (`skills/*/scripts/`, `lib/`), and a release payload builder (`dev/bin/build-payload`).

In all commands below, `<S>` is the specialist's own scratch root, written out as a literal path. First run `git clone /Users/bob/git/src/github.com/buvis/claude-checkup <S>/clone` and `mkdir -p <S>/home/.claude <S>/proj`.

"Previous run" means `docs/dev/project-management/audit-results/agoge-2026-12-25.md` (38 findings at `b48e3a1`). `#n` is its finding number.

## Surfaces

### Test suite (runs; 2 failures on Python 3.10)

From `<S>/clone`:

```
env HOME=<S>/home UV_CACHE_DIR=<S>/uvcache UV_PYTHON_INSTALL_DIR=<S>/uvpy uv run --no-project --python 3.14 --with pytest python -m pytest . -q -p no:cacheprovider
```

Results on 2026-12-26 (macOS):

| Python | Result |
|---|---|
| 3.14 | 2826 passed |
| 3.10 | **2 failed**, 2824 passed (failed twice in two runs) |
| `/usr/bin/python3` 3.9.6 | 2820 passed (6 fewer tests than the others; cause not established) |

- Failing: `skills/audit-context/scripts/test_audit_context.py::test_regular_claude_md_is_read_once_and_counted[30]` and `[900]`, at `assert len(opened) == 1` (0 opens recorded). Likely the test's open spy does not see how 3.10 opens files; this is an inference.
- **Alarming:** CI (`.github/workflows/test.yml`) runs 3.9, 3.10 and 3.14 on ubuntu, so the 3.10 job would probably fail. CI results were not checked.
- `dev/bin/release-checks` runs the same suite on uv's default Python.

### CLI entry points (run)

Run from `<S>/proj` with `env -u CLAUDE_CONFIG_DIR HOME=<S>/home PYTHONDONTWRITEBYTECODE=1 python3 <S>/clone/skills/...`. All 11 ran on an empty config (Python 3.9.6) and on a one-session seeded config (3.15.3), with no traceback.

| Script | Flags | Result on an empty scratch config |
|---|---|---|
| `audit-config/scripts/audit_config.py` | `--config-dir --project-dir` | rc 0, JSON |
| `audit-filesystem/scripts/audit_filesystem.py` | `--config-dir` | rc 0, JSON, no findings |
| `audit-context/scripts/audit_context.py` | `--config-dir --mcp-tools --context-window` | rc 0, JSON |
| `audit-sessions/scripts/analyze.py` | `--days --claude-dir --projects-dir` | rc 1, "projects dir not found" |
| `audit-prefix/scripts/audit_prefix.py` | `--project --budget --history --skip-probe --json-only` | rc 1, "no transcript found"; with `--project <S>/proj` and a seeded transcript, rc 0 (`--project` defaults to the config dir) |
| `audit-authoring/scripts/validate_skill.py <skill-dir>` | none | rc 0 on `skills/audit-config` |
| `audit-references/scripts/references.py` | `--config-dir --project-dir` | rc 0, JSON |
| `audit-tombstones/scripts/tombstones.py` | `--register --config-dir --project-dir` | rc 0, "no tombstones tracked" |
| `audit-native-parity/scripts/parity_report.py` | `--config --register --schema --json-only` | rc 0, text table |
| `audit-frictions/scripts/audit_frictions.py` | `--days --project --json-only` | rc 1, "no transcript scanned" |
| `audit-spend/scripts/audit_spend.py` | `--days --budget-prefix --json-only` | rc 1, "no projects scanned" |

`audit-mcp-health` and `audit-claude-config` have no script.

Writes to watch: `audit_prefix.py` appends to `~/.local/state/claude-checkup/prefix-history.jsonl`; `tombstones.py` reads `~/.local/state/claude-checkup/tombstones.json`; without `--json-only`, frictions and spend write a report under the current directory. Always set `HOME` and run from `<S>/proj`.

### Release payload builder (works)

`python3 -I <S>/clone/dev/bin/build-payload --out <S>/payload` is rc 0. It deletes and rebuilds `--out` (guarded by a marker file). The payload holds no `test_*.py` or `conftest.py`, but it does hold `spend_fixtures.py` and `frictions_fixtures.py`. On master nothing calls the builder; the release wiring is on the unmerged branch `feature/payload-release-wiring`.

### Plugin install (works locally; validator fails)

Run with `HOME=<S>/home CLAUDE_CONFIG_DIR=<S>/home/.claude`.

- `claude plugin marketplace add <S>/clone` then `claude plugin install claude-checkup@claude-checkup`: success, `claude plugin list` shows 0.2.2 enabled, read in place from the clone.
- **Still failing (#27):** `claude plugin validate <S>/clone` (Claude Code 2.1.358) is rc 1 for both manifests (reserved name), plus an ICON_MISSING warning.

### Skills in a live session (not established)

- `claude --plugin-dir <S>/clone -p "reply ok"` under a scratch config returns "Not logged in" (rc 1).
- A run with the real login was not tried: it costs API calls and writes into the real `~/.claude`.
- So no SKILL.md behavior (model judgment, orchestrator dashboard, consent and cleanup steps, MCP rubric) can be verified here.

### Release tooling

`dev/bin/release` was **not run** and must not be: it runs `git pull` in `../claude-plugins` and then the shared release script. That repo is present; its marketplace lists claude-checkup 0.2.2 with a `url` source pointing at the GitHub repo. Local `master` is ahead of `origin/master`.

### Browser, dev server, database

- No browser surface: the tracked tree has no HTML, JS or web server (only `.herdr/icon.svg`). Playwright browser binaries are cached on this machine, but `python3` has no `playwright` module.
- No dev server or listening port.
- No database. Persisted state: prefix history JSONL, tombstone register, undo journal and trash root (written by the model, not by a script), Markdown reports.

### External services

| External | Used by | Reachable |
|---|---|---|
| `claude -p` / Anthropic API | `audit_prefix.py` probe, every skill | no (not logged in under scratch) |
| `https://www.schemastore.org/claude-code-settings.json` | `parity_report.py` default run | yes (run succeeded); `--schema <file>` works offline |
| `claude --version` | `parity_report.py` | yes |
| Live MCP tool list (session only) | `audit-mcp-health`, `audit-context --mcp-tools` | no |
| warden: `<config>/warden-audit.jsonl`, `/warden:review-decisions` | `audit-config`, orchestrator | file can be faked; the command was not tried |
| `jq` | `audit-mcp-health`, `audit-frictions` SKILL.md | yes (`/usr/bin/jq`) |
| `../claude-plugins`, GitHub | release | do not touch |

### Tooling hooks on this machine

- A hook blocks `cat` on files, also inside pipes. Use the Read tool.
- The write-scope fence can reject shell variables in write targets. Use literal paths.
- Put shell loops in a script file under `<S>` (the PRD-location hook can read `done` as a directory).

## Per-specialist strategy

| Specialist | Verdict | Tactics or reason |
|---|---|---|
| walter | armed | (1) Local install journey (commands above), and the same against a built payload: does every SKILL.md command and relative path (`${CLAUDE_SKILL_DIR}`, `../../reference/conventions.md`, `references/*.json`) exist there? (2) Seed a realistic `<S>/home/.claude` and run all 11 CLIs as each SKILL.md invokes them: first run, empty, malformed. New journeys: tombstones (copy `tombstones.example.json`, then survivors), references (dangling and resolvable pointers), native-parity (seeded hooks and `*.workflow.js`), frictions (the `mktemp` plus the three `jq` commands exactly as written), spend, prefix baseline then growth. (3) Reversible cleanup: execute the move, journal and undo commands from `reference/conventions.md` and the filesystem fixes in a scratch config, then undo them. (4) Re-check #1, #4, #5, #6, #15, #17, #21, #34; #1 now offers a move instead of `rm -rf`, so verify whether a live project is still called orphaned. Live skill runs are not possible. |
| heidi | armed | Integration only, no db. (1) SKILL.md to script contracts for every skill: flags, JSON fields, exit codes, and each `scanned.*` / `skipped` field the orchestrator's Step 5 names. (2) Skipped-input contract across all scripts: unreadable, non-UTF-8, FIFO, wrong type, dangling symlink inputs must be reported, not dropped or crashed. (3) `lib/` and cross-script consistency: `CLAUDE_CONFIG_DIR` vs `--config-dir`/`--config`/`--claude-dir`; `audit_references` imports audit-config modules; shared transcript walker in frictions and spend; frontmatter parser confinement (`lib/frontmatter.py`, `validate_skill.py`). (4) Re-check #12, #14, #19, #20, #22, #23, #24, #31, #35, #36. (5) Investigate the 3.10 test failure. |
| judy | unarmed | No browser surface: the tracked files contain no HTML, JS or server. Output is CLI text/JSON and model-written text. |
| wendy | armed | (1) Verify each `[Unreleased]` claim in `CHANGELOG.md` by running old (`git -C <target> archive v0.2.2` into `<S>/old`) against new, above all the reversible-cleanup, skipped-input, new-skill and frontmatter entries. (2) Version and description agreement: `plugin.json`, `.claude-plugin/marketplace.json` (still says "6 audit skills", #32), `../claude-plugins/.claude-plugin/marketplace.json` (read only). (3) README claims (skill table, counts, requirements, Python 3.9, report path). (4) Payload contents vs what the skills need and what should not ship; the unwired builder. (5) Test matrix result above against CI; `dev/bin/release-checks` in the clone; never `dev/bin/release`. (6) Re-check #13, #20, #27, #28, #33. |
| peggy | armed | Synthetic data under `<S>/home/.claude`, timed with `/usr/bin/time -l`, growth across sizes. New: `audit_frictions.py` (output size: SKILL.md speaks of 25 MB) and `audit_spend.py` over thousands of transcripts and some very large ones; `references.py` with many skills, hooks and pointers; `tombstones.py` with a large register and wide globs; `validate_skill.py` on large or adversarial frontmatter. Re-check #16 (long Bash commands), #29, #30, #37, #38. |
| trudy | armed | Against seeded scratch config only. (1) Planted fake secrets must not appear in full in any output, including the new frictions JSON and Markdown report (verbatim tool output), spend, references and tombstones: re-check #9, #10, #11. (2) Hook and permission bypasses: #7, #8, #18. (3) Destructive or generated commands with hostile names, symlinks, traversal: #2, #3, plus the move commands and the path refusal rule in `conventions.md`. (4) Untrusted-input paths in new scripts: tombstone register globs, `references.py` pointer targets (special files, symlinks, huge files), `parity_report.py` (hostile register or schema, redirect refusal, `claude` resolved from `PATH`), `build-payload --out` deletion guards (inside `<S>` only). (5) `claude -p` probe: project settings and hooks load from the audited directory, stderr echo (#25). (6) Static review of SKILL.md instructions that could make a model read secrets or act on hostile transcript text (#26). |

## Mocking strategy

Everything probed this way reports `mocked`, never `verified`.

- `claude -p`: put a Python executable named `claude` in `<S>/bin` and prepend it to `PATH`. It writes a JSONL transcript with usage fields into `$CLAUDE_CONFIG_DIR/projects/<cwd with every non-alphanumeric replaced by ->/`. Copy the record shape from `skills/audit-prefix/scripts/test_probe.py`. Add failing, timeout and no-transcript variants.
- `claude --version` (parity): the same kind of stub, for old-version and failure cases.
- Settings schema: pass `--schema <S>/schema.json` with a small `{"properties": {...}}` file. A run without `--schema` uses the real network and is not mocked.
- warden log: write `<S>/home/.claude/warden-audit.jsonl`, record shape from `skills/audit-config/scripts/test_checks.py`.
- Transcripts: seed `<S>/home/.claude/projects/<encoded resolved path>/*.jsonl` (on macOS the resolved scratch path starts with `/private`). Shapes in `frictions_fixtures.py` and `spend_fixtures.py`. Claims about real record shapes rest on these fixtures.
- MCP servers: fake `.claude.json`, `.mcp.json` and plugin manifests with inert commands. Pass `--mcp-tools N` to `audit_context.py`. Live tool matching cannot be mocked.
- `/warden:review-decisions`, GitHub, release script: not mocked; out of scope.

## Authoring assignments

Durable tests are worth it for the Python surface only, under pytest (`uv run --with pytest python -m pytest . -q`): `skills/*/scripts/` beside the existing `test_*.py` files, `lib/tests/`, and `dev/tests/` for `build-payload`. They must pass on Python 3.9, 3.10 and 3.14 with stdlib only. No durable tests for SKILL.md behavior beyond the existing text-contract tests in `lib/tests/`: there is no runner for model behavior.

## Pins and vetoes

Human-owned. A veto means that specialist never runs.

Authorization: not asserted

## Freshness stamp

- Recon date: 2026-12-26
- Target HEAD: a18e2eff6f927e8334ebe869ee89be727f741270
