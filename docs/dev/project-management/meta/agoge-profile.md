# Agoge strategy profile: claude-checkup

Claude Code plugin (v0.2.2): 7 audit skills plus 1 orchestrator (`skills/*/SKILL.md`), stdlib Python helpers (`skills/*/scripts/`, `lib/`).

In all commands below, `<S>` is the specialist's own scratch root, written out as a literal path. First run `git clone /Users/bob/git/src/github.com/buvis/claude-checkup <S>/clone` and `mkdir -p <S>/home/.claude <S>/proj`.

## Surfaces

### Test suite (works)

From `<S>/clone`:

```
env HOME=<S>/home UV_CACHE_DIR=<S>/uvcache UV_PYTHON_INSTALL_DIR=<S>/uvpy uv run --no-project --python 3.14 --with pytest python -m pytest . -q -p no:cacheprovider
```

- Result on 2026-12-25 (macOS): 1216 passed on 3.10 and 1216 passed on 3.14.
- The first run downloads pytest (and Python 3.10) from the network.
- CI (`.github/workflows/test.yml`) runs `pip install pytest; pytest` on ubuntu, 3.10 and 3.14. CI results were not checked.
- System `python3` (3.15.3) has no pytest module. Use `uv run --with pytest`.

### CLI entry points (work)

Run with `env -u CLAUDE_CONFIG_DIR HOME=<S>/home PYTHONDONTWRITEBYTECODE=1 python3 <S>/clone/skills/...`.

| Script | Flags | Result on an empty scratch config |
|---|---|---|
| `audit-config/scripts/audit_config.py` | `--config-dir --project-dir` (default cwd) | rc 0, JSON, no findings |
| `audit-filesystem/scripts/audit_filesystem.py` | `--config-dir` | rc 0, JSON, no findings |
| `audit-context/scripts/audit_context.py` | `--config-dir --mcp-tools --context-window` | rc 0, JSON |
| `audit-sessions/scripts/analyze.py` | `--days --claude-dir --projects-dir` | rc 1, "projects dir not found" |
| `audit-prefix/scripts/audit_prefix.py` | `--project --budget --history --skip-probe --json-only` | `--help` ok; `--skip-probe` rc 1, "no transcript found" |
| `audit-authoring/scripts/validate_skill.py <skill-dir>` | none | rc 0 on `skills/audit-config` |

`audit_prefix.py` appends to `~/.local/state/claude-checkup/prefix-history.jsonl` by default. Always set `HOME` or `--history`.

### Plugin install (works locally; validator fails)

Run with `HOME=<S>/home CLAUDE_CONFIG_DIR=<S>/home/.claude`.

- `claude plugin marketplace add <S>/clone` then `claude plugin install claude-checkup@claude-checkup`: both rc 0, and `claude plugin list` shows 0.2.2 enabled.
- **Alarming:** `claude plugin validate <S>/clone` (Claude Code 2.1.357) is rc 1 for both manifests: the plugin name `claude-checkup` is reserved because third-party names cannot start with `claude-`. It also warns ICON_MISSING. Whether a remote install, an update or a directory submission is refused was not established.

### Skills in a live session (not established)

- `claude --plugin-dir <S>/clone -p "reply ok"` under a scratch config returns "Not logged in" (rc 1). No `CLAUDE_CODE_OAUTH_TOKEN` or `ANTHROPIC_API_KEY` is in the environment.
- A run with the real login was not tried: it costs API calls and writes transcripts into the real `~/.claude`.
- So no SKILL.md behavior (model judgment, orchestrator dashboard, MCP rubric) can be verified here.

### Release tooling

- `dev/bin/release-checks` is `uv run --with pytest python -m pytest . -q` (covered above).
- `dev/bin/release` was **not run** and must not be: it runs `git pull` in `../claude-plugins` and then the shared release script. That repo is present beside the target, and its marketplace lists claude-checkup 0.2.2.

### Browser, dev server, database

- No browser surface: the tracked tree has no HTML, JS or web server (only `.herdr/icon.svg`). Playwright browser binaries are cached on this machine, but system Python has no `playwright` module.
- No dev server or listening port.
- No database. Persisted state is the prefix history JSONL; the orchestrator writes a Markdown report.

### External services

| External | Used by | Reachable |
|---|---|---|
| `claude -p` / Anthropic API | `audit_prefix.py` probe, every skill | no (not logged in under scratch) |
| Live MCP tool list (session only) | `audit-mcp-health`, `audit-context --mcp-tools` | no |
| warden: `<config>/warden-audit.jsonl`, `/warden:review-decisions` | `audit-config`, orchestrator | file can be faked; the command was not tried |
| `jq` | `audit-mcp-health` SKILL.md snippets | yes (`/usr/bin/jq`) |
| `../claude-plugins`, GitHub | release | do not touch |

### Tooling hooks on this machine

These stopped recon commands; plan around them.

- The write-scope fence rejects shell variables in write targets and `env HOME="$X"`. Use literal paths.
- A hook blocks `cat` and `head` on files.
- The PRD-location hook can read a shell loop's `done` as a `done/` directory. Put loops in a script file under `<S>`.

## Per-specialist strategy

| Specialist | Verdict | Tactics or reason |
|---|---|---|
| walter | armed | (1) Local install journey: the marketplace add, install and list commands above. (2) Seed a realistic `<S>/home/.claude` (settings.json with allow/deny, hooks, plugins, projects, memory, transcripts) and run all six CLIs as each SKILL.md invokes them, including first-run, empty and malformed states; `audit_prefix.py --skip-probe --history <S>/h.jsonl`, run twice for the baseline-then-growth path (needs a seeded transcript). (3) Check that each SKILL.md's commands and paths exist in the installed layout. Live skill runs are not possible. |
| heidi | armed | Integration only, no db. (1) SKILL.md to script contracts: flags and JSON fields each skill names against real script output. (2) `lib/` shared by all scripts: `CLAUDE_CONFIG_DIR` vs `--config-dir` consistency (note `checks_security.py:104` and `checks_hooks.py:59` use `Path.home()`). (3) Claude config layout inputs: `.claude.json`, `.mcp.json`, plugin manifests, `installed_plugins.json`, `warden-audit.jsonl` and `.1` rotation. (4) Prefix history JSONL: append, corrupt line, concurrent runs. (5) Mocked probe, see below. Test command as above. |
| judy | unarmed | No browser surface: the tracked files contain no HTML, JS or server. Output is CLI JSON and model-written text. |
| wendy | armed | (1) Compare `CHANGELOG.md` `[Unreleased]` with `git log v0.2.2..HEAD` and verify each claim by running old (`git -C <target> archive v0.2.2` into `<S>/old`) against new. (2) Version and description agreement across `plugin.json`, `.claude-plugin/marketplace.json`, `../claude-plugins/.claude-plugin/marketplace.json` (read only); lead: the local marketplace says "6 audit skills" while there are 7 plus the orchestrator. (3) README claims (skill table, install commands, requirements, report path). (4) `claude plugin validate` failure above. (5) Run `dev/bin/release-checks` in the clone with the scratch env; never `dev/bin/release`. |
| peggy | armed | Generate synthetic data under `<S>/home/.claude` and time the scripts with `/usr/bin/time -l`: `analyze.py --days 30` over thousands of transcripts and some very large ones; `audit_filesystem.py` over many projects, plugin caches and memory files; `audit_config.py` with a large `warden-audit.jsonl` and many grants; `audit_context.py` with many skills and rules. Report growth across sizes, not single timings. |
| trudy | armed | Scripts read untrusted config and transcripts. Against seeded scratch config only: (1) planted fake secrets must not appear in full in any output (`checks_security.py`); probe missed secret shapes. (2) Hook-injection and permission-grading bypasses (`checks_hooks.py`, `checks_permissions.py`). (3) Symlinks, traversal and hostile manifest paths, especially where a finding suggests deletion (`audit_filesystem.py`, `checks_plugins.py`). (4) `claude -p` probe: cwd-controlled project settings and hooks would load in the probed project; stderr tail echoed on failure (`audit_prefix.py:39-59`). (5) SKILL.md instructions that could lead a model to read secret values or act on hostile content (static review). |

## Mocking strategy

Everything probed this way reports `mocked`, never `verified`.

- `claude -p`: put a Python executable named `claude` in `<S>/bin` and prepend it to `PATH`. It writes a JSONL transcript with usage fields into `$CLAUDE_CONFIG_DIR/projects/<cwd with every non-alphanumeric replaced by ->/`. Copy the record shape from `skills/audit-prefix/scripts/test_probe.py`. Add failing, timeout and no-transcript variants.
- warden log: write `<S>/home/.claude/warden-audit.jsonl`, record shape from `skills/audit-config/scripts/test_checks.py`.
- MCP servers: fake `.claude.json`, `.mcp.json` and plugin manifests with inert commands. Pass `--mcp-tools N` to `audit_context.py`. Live tool matching cannot be mocked.
- `/warden:review-decisions`, GitHub, release script: not mocked; out of scope.

## Authoring assignments

Durable tests are worth it for the Python surface only: `skills/*/scripts/` and `lib/`, under pytest (`uv run --with pytest python -m pytest . -q`). Put them beside the existing `test_*.py` files or in `lib/tests/`. They must pass on Python 3.10 and 3.14 with stdlib only. No durable tests for SKILL.md behavior: there is no runner for it.

## Pins and vetoes

Human-owned. A veto means that specialist never runs.

Authorization: not asserted

## Freshness stamp

- Recon date: 2026-12-25
- Target HEAD: b48e3a17500c24cdf39b8c49cce87aac2a3dc559
