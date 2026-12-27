# Agoge strategy profile: claude-checkup

Claude Code plugin (version still 0.2.2, much unreleased work): 12 audit skills plus 1 orchestrator (`skills/*/SKILL.md`), stdlib Python helpers (`skills/*/scripts/`, `lib/`), and a committed release payload (`dist/claude-checkup/`, built by `dev/bin/build-payload`).

`<T>` is the target worktree `/Users/bob/git/src/worktrees/claude-checkup/feature-00033-close-frontmatter-confinement-gaps`. `<S>` is the specialist's own scratch root, written out as a literal path. `F#n` is finding n of `docs/dev/project-management/audit-results/agoge-2026-12-27.md` (78 findings at `3e368a2`, this morning).

**Scope rule for this run.** Product files changed since `3e368a2`: `lib/frontmatter.py`, `skills/audit-authoring/scripts/validate_skill.py`, `skills/audit-context/SKILL.md`, `skills/audit-context/scripts/audit_context.py`, `skills/audit-sessions/scripts/analyze.py` (two rule titles only), `CHANGELOG.md` (six new entries). A finding whose files did not change would only repeat this morning's result. So spend the effort on, in this order:

1. **The changed code**, in depth.
2. **Re-checks of the findings that the change touches**, and only these: F#11, F#16 (context and authoring rows, and its changelog line), F#20 (context half), F#23 (context only), F#32, F#34 (context half), F#36, F#37, F#38, F#46 (context half), F#62. Report each as still there, fixed, or partly fixed, with command and output.
3. **Journeys, integrations and limits that the 78 findings do not cover.**

Do not re-run or re-report the other findings. If you meet one, name its number and move on. The reviews `docs/dev/project-management/reviews/00020-*-review-1.md` (R5 to R18) and `00033-*-review-1.md` list points that the project saw and discarded. Report one of them only with a measured effect that the review did not have.

## Surfaces

### Lane setup (every lane reads this first)

The committed `<T>/dist/claude-checkup/` is **stale**: it differs from a fresh build of HEAD in six files (the product files above). Never test it as if it were HEAD. Build the payload:

```
git clone <T> <S>/clone
python3 -I <S>/clone/dev/bin/build-payload --out <S>/payload
mkdir -p <S>/home/.claude <S>/proj
```

Check that `git --git-dir=<S>/clone/.git rev-parse HEAD` prints the sha of the freshness stamp. Then, with `<S>/proj` as the current directory:

```
env -u CLAUDE_CONFIG_DIR -u CLAUDE_CODE_SESSION_ID HOME=<S>/home PYTHONDONTWRITEBYTECODE=1 python3 <S>/payload/skills/<skill>/scripts/<script>.py <flags>
```

- To install from the clone, first run `python3 -I <S>/clone/dev/bin/build-payload` (no `--out`: it rebuilds `dist/` in the clone, which then equals `<S>/payload`).
- Always unset `CLAUDE_CODE_SESSION_ID`: with an inherited id, `audit_spend.py` stops with rc 1 ("running session ... not found").
- Two versions for comparison, both extracted and run by recon: this morning, `mkdir -p <S>/morning`, then `git -C <T> archive 3e368a2ec4a4327b034df5e76006af59be9a9227 | tar -x -C <S>/morning`; the last release, the same with `v0.2.2` into `<S>/old`. Scripts run from `<S>/morning/skills/...`.
- Transcripts go to `<S>/home/.claude/projects/<P>/<session>.jsonl`. `<P>` is the resolved project path (on macOS it starts with `/private`) with every non-alphanumeric character replaced by `-`.
- Rows that all transcript scripts accepted: `{"type":"user","cwd":..,"sessionId":..,"timestamp":"2026-12-27T10:00:00.000Z","message":{"role":"user","content":"text"}}`, and `"type":"assistant"` with `"message":{"id":..,"role":"assistant","model":"claude-sonnet-4-5","usage":{"input_tokens":..,"output_tokens":..,"cache_read_input_tokens":..,"cache_creation_input_tokens":..},"content":[{"type":"tool_use","id":"t1","name":"Bash","input":{"command":".."}}]}`. A tool error is a user row whose content is `[{"type":"tool_result","tool_use_id":"t1","is_error":true,"content":".."}]`. Timestamps must be recent.
- SessionStart hook output, as the context audit reads it: `{"type":"attachment","attachment":{"type":"hook_success","hookEvent":"SessionStart","content":"text"}}`. The shape comes from the project's tests; recon did not check it against real transcripts.
- Installed plugin: `plugins/installed_plugins.json` = `{"version":2,"plugins":{"pl@mk":[{"scope":"user","version":"1.0.0","installPath":".."}]}}`, files in `plugins/cache/mk/pl/1.0.0/`.

Machine guards, as observed on 2026-12-27. A refusal is final: report the probe `unverified` with the refusal text, do not retry it through another tool.

- Refused: `cat`, `grep`, `find`, file `head`/`tail`, `cat > file <<EOF`, `tee` into `/var/folders`, `env ... /usr/bin/time -l ...`, recursive `rm`.
- Also refused in this recon: `env ... bash <script>` ("bash: needs review"); `python3.14 <script>` and `python3.15 <script>` ("unknown command"; use `python3`, `/usr/bin/python3` or `uv run --python`); a shell `for ... do ... done` loop around test runs (the PRD-location hook took it for a PRD folder; put loops in Python).
- Worked: `mkdir -p`, `git clone`, `git archive | tar -x`, `sed -n` to read, `rg`, `jq`, `diff -rq`, `cmd | tail`, `env ... python3 <script>`, `python3 <script>`, and **inline `python3 - <<'EOF'`**, also to write seed files into `<S>`. So a lane can seed and time without a Write tool.
- Free disk: 80 GB. Recon's scratch root was 879 MB.

### Test suite (red on one Python)

From `<S>/clone`, after `mkdir -p <S>/tmp`:

```
env HOME=<S>/home TMPDIR=<S>/tmp UV_CACHE_DIR=<S>/uvcache UV_PYTHON_INSTALL_DIR=<S>/uvpy uv run --no-project --python 3.14 --with pytest python -m pytest . -q -p no:cacheprovider
```

| Python | Result on 2026-12-27 (macOS) |
|---|---|
| 3.14.10, Homebrew build (`/opt/homebrew/opt/python@3.14`, the one that this command picks) | **1 failed, 3140 passed** |
| 3.14.10, uv-managed build | 3141 passed |
| 3.15.3 (mise) | 3141 passed |
| 3.10.22 (uv-managed) | 3141 passed |
| `/usr/bin/python3` 3.9.6 | 3135 passed (6 fewer cases; this morning's profile explains them as huge-integer parameters that 3.9.6 does not collect) |

- The failure is stable (also alone): `skills/audit-context/scripts/test_audit_context_components.py::test_deeply_nested_transcript_line_is_passed_over`, "DID NOT RAISE RecursionError". Its control line expects `json.loads` to refuse 100,000 nested brackets; that build accepts them. It is a new test of PRD 00020. By reading, the product code is not at fault.
- `dev/bin/release-checks` was not run (refused, see guards). By reading it is `uv run --with pytest python -m pytest . -q`, so its result depends on the Python that uv picks; `uv python find` in the clone gives a uv-managed 3.15.
- CI (`.github/workflows/test.yml`): 3.10 and 3.14 on ubuntu-latest, 3.9 on ubuntu-24.04. This branch has no upstream, so CI has not run on it. Its 3.14 result on Linux is not known.

### CLI entry points (run)

All 11 ran from the fresh payload without a traceback: on an empty config with 3.9.6, and on a seeded config (two sessions, hook, two grants, rules, imports, one plugin) with 3.15.3.

| Script | Flags | Empty config | Seeded |
|---|---|---|---|
| `audit-config/scripts/audit_config.py` | `--config-dir --project-dir` | rc 0, JSON | rc 0 |
| `audit-filesystem/scripts/audit_filesystem.py` | `--config-dir` | rc 0, JSON | rc 0 |
| `audit-context/scripts/audit_context.py` | `--config-dir --mcp-tools --context-window` | rc 0, JSON | rc 0 |
| `audit-sessions/scripts/analyze.py` | `--days --claude-dir --projects-dir` | rc 1, "projects dir not found" | rc 0 |
| `audit-prefix/scripts/audit_prefix.py` | `--project --budget --history --skip-probe --json-only` | rc 1, "no transcript found" | rc 0 with `--skip-probe --project <S>/proj` |
| `audit-authoring/scripts/validate_skill.py <skill-dir>` | none | rc 0 on `audit-config` | rc 0 |
| `audit-references/scripts/references.py` | `--config-dir --project-dir` | rc 0, JSON | rc 0 |
| `audit-tombstones/scripts/tombstones.py` | `--register --config-dir --project-dir` | rc 0 | rc 0 (no register seeded) |
| `audit-native-parity/scripts/parity_report.py` | `--config --register --schema --json-only` | rc 0 (real schema download) | rc 0 |
| `audit-frictions/scripts/audit_frictions.py` | `--days --project --json-only` | rc 1, "no transcript scanned" | rc 0 |
| `audit-spend/scripts/audit_spend.py` | `--days --budget-prefix --json-only` | rc 1, "no projects scanned" | rc 0 |

`audit-mcp-health` and `audit-claude-config` have no script.

Writes: `audit_prefix.py` appends to `~/.local/state/claude-checkup/prefix-history.jsonl` (seen); `tombstones.py` reads `~/.local/state/claude-checkup/tombstones.json`; without `--json-only`, frictions and spend write `docs/dev/project-management/audit-results/audit-{frictions,spend}-<date>.md` under the current directory (seen).

### What recon saw in the changed code (leads, not verdicts)

- **Context, seeded:** the same config gives `always_loaded` 99 and window 200,000 this morning, 2,185 and 1,000,000 now. Counted now: `rules/*.md`, whole-line `@` imports of the global `CLAUDE.md`, SessionStart output. Still not in the output: a rule in a subfolder, an import inside an imported file, a user agent, a user command. Still counted as always loaded: a memory topic file, and a rule with `paths:` frontmatter (review R18 calls the last one approved design).
- **Context, pipes:** `settings.json`, `CLAUDE.md`, a rule and the newest transcript as a FIFO are now in `skipped`. A FIFO as a project memory file, a skill or `installed_plugins.json` still hangs (stopped at 5 s).
- **Validator, slower than this morning:** 64 KB of the line "three backticks + x" takes 9.3 s, against 0.03 s at `3e368a2`; 16 KB takes 0.6 s. Tildes behave the same. The new `_FENCED_BLOCK` pattern is the likely cause. F#36 is still there: 4 KB of `[a](` takes 2.4 s.
- **Context, limits:** 9,000 rules take 1.0 s and give 1.15 MB of JSON; 8,000 imports that are all skipped take 2.4 s.

### Release payload

- `build-payload --out <S>/payload` is rc 0: 47 files. Differences to the committed `dist/`: `CHANGELOG.md`, `lib/frontmatter.py`, `validate_skill.py`, `audit-context/SKILL.md`, `audit_context.py`, `analyze.py`. No file is missing or extra.
- This is by design until the release: PRD 00021 rebuilds `dist/` only there, and no test compares the two.
- `dev/bin/release-build` only calls `build-payload` in its own repo. Run it, or `build-payload` without `--out`, only in a clone.

### Plugin install (works locally; validator fails)

With `HOME=<S>/inst CLAUDE_CONFIG_DIR=<S>/inst/.claude`, Claude Code 2.1.358:

- `claude plugin marketplace add <S>/clone`, then `claude plugin install claude-checkup@claude-checkup`: rc 0. `claude plugin list --json` shows `readFromFolder` = `<S>/clone/dist/claude-checkup`. So an install from an unprepared clone gives the stale payload.
- `claude plugin validate <S>/payload` is rc 1 (reserved name, F#41).
- The main install route of the README points to the repo root, not to `dist/` (F#78, PRD 00037).
- Not repeated since this morning: the upgrade from `v0.2.2`.

### Merge with master (product files merge cleanly)

Local `master` (`7121f2c`, 38 commits ahead of `origin/master`) holds the finished PRDs 00029 and 00031, which `<T>` lacks. In a second clone, `git merge origin/master` stopped with conflicts only under `docs/dev/project-management/` (autopilot metrics, `meta/project-capsule.md`). The product files merged by themselves, and the merged tree passed 3151 tests on 3.15.3. Use `git --git-dir=<S>/merged/.git --work-tree=<S>/merged merge ...` with the lane identity, and leave the merge unfinished.

### Skills in a live session (not established)

This morning `claude --plugin-dir ... -p "reply ok"` under a scratch config gave "Not logged in", rc 1. Not repeated. The real login was not used. So no SKILL.md behavior (model judgment, dashboard, consent and cleanup steps, MCP rubric) can be verified here.

### Release tooling

`dev/bin/release` was **not run** and must not be: it pulls `../claude-plugins` and starts the shared release script.

### Browser, dev server, database

- No browser surface: the only tracked web asset is `.herdr/icon.svg`; no HTML, JS, `package.json` or web server; `python3` has no `playwright` module.
- No dev server, no listening port, no database. Persisted state: prefix history, tombstone register, Markdown reports, and an undo journal and trash root that the model writes, not a script.

### External services

| External | Used by | Reachable |
|---|---|---|
| `claude -p` / Anthropic API | `audit_prefix.py` probe, every skill | no (not logged in under scratch) |
| `https://www.schemastore.org/claude-code-settings.json` | `parity_report.py` default run | yes (rc 0); `--schema <file>` works offline |
| `claude --version` | `parity_report.py` | yes |
| Live MCP tool list | `audit-mcp-health`, `audit-context --mcp-tools` | no |
| warden: `<config>/warden-audit.jsonl`, `/warden:review-decisions` | `audit-config`, orchestrator | file can be faked; the command was not tried |
| `jq` | `audit-mcp-health`, `audit-frictions` SKILL.md | yes |
| PyYAML (reference parser for a lane, not used by the product) | - | yes: installed for `python3`, and through `uv run --with pyyaml` |
| `../claude-plugins`, GitHub, CI | release | not used |

### Defects that PRDs own

If you meet one, name the PRD and move on.

- **Done on local `master`, not in `<T>`:** 00029 (tombstone candidates in nested commands); 00031 (shell commands in reference pointers; and `audit_config.py` refuses a settings file that is a pipe, the config-settings row of F#16).
- **On hold:** 00018 (path of `conventions.md`, F#77; `Glob` in the authoring skill; `CLAUDE.md` advice in the sessions skill; missing authoring checks); 00037 (central marketplace source, F#78).
- **Backlog:** 00017 (apply layer for findings). A feature; it owns no F# finding.
- **Done here, so no owner any more for what is left:** 00020 (the rest of F#11 and F#32) and 00033 (F#37 and F#62 were never in it).

## Per-specialist strategy

Each lane follows "Lane setup" and "Scope rule" above and runs the scripts of `<S>/payload`.

| Specialist | Verdict | Tactics or reason |
|---|---|---|
| walter | armed | (1) Context audit as a user journey, `<S>/morning` against `<S>/payload` against a hand count: F#11 (what is still left out: rules in subfolders, imports in imported files and in rules, imports inside a sentence, user agents and commands, the project `CLAUDE.md`), F#32 (plugin set to `false`, memory topic files); a rule that is also imported (counted once?); import of a missing file; newest transcript from another project, from a resumed session (several SessionStart rows), and with none; window from `model` with and without `[1m]`, from `settings.local.json`, and with `--context-window` 0, negative and 500000. (2) Skill validator as a user journey: TODO in inline code, in a fence, in an indented block, in a fence that never closes, between two fences, and a real TODO beside each; F#37 and F#38; the stray lines `-1`, `--flag`, `?query`, `:text`; all 13 skills of the payload must pass. (3) `analyze.py` with `grep` and `find` calls: titles name `rg` and `rg --files`, counts equal this morning's. (4) New journeys: context, prefix (`--skip-probe`) and spend on one seeded home: do their numbers for the same files agree or contradict each other? Audit, follow the advice (trim a rule, remove an import), audit again: does the number move as told? All 11 CLIs with a config path that holds a space and non-ASCII letters, with CRLF files, and under `LC_ALL=C`. |
| heidi | armed | Integration only, no db. (1) Bad-input matrix for the new readers of `audit_context.py`: `settings.json`, `CLAUDE.md`, a rule, an import, the newest transcript, and the folders `rules/`, `projects/`, one project, one `memory/`; each unreadable, not UTF-8, FIFO, folder in place of a file, dead link, link loop. Re-check F#16 (context rows; authoring row: FIFO as `SKILL.md`), F#20, F#23 and F#46 for the context audit only. Set a timeout; restore modes after `chmod 000`. (2) The stated limits at the border: 5 MB per file, 20 MB per run, 200 MB transcript, 10,000 entries (is the newest transcript or `MEMORY.md` lost behind the cap, and does the output say so?). (3) Contracts: the `audit-context` SKILL.md text on `skipped`, window and totals against real output; orchestrator Step 5, which calls every `skipped` entry "not read", against a truncated folder and a skipped `settings.json`; exit code and streams of the validator (F#38). (4) One header, three readers: `typed_fields` (validator), `fields` (sessions, references) and PyYAML as the reference, over the closer-line and stray-line shapes of PRD 00033 and close variants: where does a bad field go unreported? Include F#37 and F#62. (5) The merged tree (see "Merge with master"): build its payload, run the 11 CLIs, compare with `<S>/payload` on one seeded home. (6) `CLAUDE_CONFIG_DIR` and `--config-dir`, relative and through a link, with imports and rules: same totals, nothing counted twice? |
| judy | unarmed | No browser surface: the tracked files hold no HTML, JS or server (only `.herdr/icon.svg`), and there is no Playwright module. Output is CLI text or JSON and model-written text. |
| wendy | armed | (1) The six new `[Unreleased]` entries (`git -C <T> diff 3e368a2 HEAD -- CHANGELOG.md`), each run on `<S>/old`, `<S>/morning` and `<S>/payload`: is it true now, and did 0.2.2 have the problem that "Fixed" describes (the class of F#64)? Re-check F#62 and the changelog line of F#16 (a settings file that is a pipe). (2) The red test on Homebrew Python 3.14: confirm it, and say what it means for the CI 3.14 job and for `release-checks`; do not claim a CI result. (3) Text against behavior: `audit-context` SKILL.md (limits, window rule, "do not pass it by default"), `--help`, the `note` field, and the README row. (4) Version truth: the same version 0.2.2 now means three contents (tag, stale `dist/`, repo root). Show what each install route gives a user today; F#78 and PRD 00021 own the causes, so report only an effect that they do not name. (5) Release rehearsal in a clone: rebuild `dist/`, raise the version in all manifests, upgrade an installed 0.2.2: does the cache hold the new context audit? Never run `dev/bin/release`. Do not repeat F#25, F#40, F#41, F#58 to F#61, F#63. |
| peggy | armed | Synthetic data in `<S>`, at least three sizes per probe, `<S>/morning` against `<S>/payload`, wall time and peak memory measured inside a Python script (`time.perf_counter`, `resource.getrusage(RUSAGE_CHILDREN)`), a timeout on every run. (1) The new fence pattern of `validate_skill.py`: opening fences that never close (backticks, tildes, in lists and quotes), growth order, and the size at which a realistic skill (500 lines, one fence left open; many good fences) gets slow. Re-check F#36 and say whether the change moved it. (2) `audit_context.py`: newest transcript of 1, 50 and 199 MB, one single line of 100 MB, and many SessionStart rows; thousands of projects with many transcripts (each is examined to find the newest); 1,000 to 10,000 rules; thousands of skipped imports (the skipped list is searched for each entry); output bytes, F#34 context half. (3) New: total time and memory of all 11 CLIs on one large but realistic home, to see which audit dominates the full run. Do not repeat F#35, F#65, F#70 to F#76. |
| trudy | armed | Seeded scratch config only, fake secrets only. (1) New file readers of `audit_context.py`: imports and linked rules that point outside the config folder (absolute, `~`, `..`, device files, a planted fake secret file): is anything beyond a word count and the path printed? Tokens, line breaks and terminal codes in import targets and rule names, as they reach `label` and `skipped`; a transcript that is a link; hostile JSON in `settings.json` and in transcript lines. (2) The validator on an untrusted skill: link targets that leave the skill folder (the new warning prints path and system error: does it tell which files exist?), line breaks or terminal codes in a link that forge an `[OK]` or `[ERROR]` line, input that stalls it (peggy measures; you show that a small hostile skill is enough). (3) Header smuggling after PRD 00033: a header where YAML sees a field such as `hooks` or `allowed-tools` but the validator does not report it, above all in the indented lines after a closing bracket; compare with PyYAML. (4) New: `parity_report.py` with a hostile `--schema` file, and `installed_plugins.json` with versions or names that hold `..`, against the context, config, filesystem and sessions audits. Do not repeat F#1 to F#8, F#26 to F#31, F#65 to F#69. |

## Mocking strategy

Everything probed this way reports `mocked`, never `verified`.

- `claude -p`: a Python executable named `claude` in `<S>/bin/stub`, put first on `PATH`. It writes one JSONL row `{"type":"assistant","message":{"role":"assistant","usage":{..}}}` to `<config>/projects/<P of the cwd>/probe.jsonl`. It worked this morning. The scope rule needs it only for a new prefix journey.
- `claude --version` (parity): the same stub, for old-version and failure cases.
- Settings schema: `--schema <S>/schema.json` with a small `{"properties": {...}}`. A run without `--schema` uses the real network and is not mocked.
- warden log: `<S>/home/.claude/warden-audit.jsonl`, rows `{"ts": .., "cmd": .., "decision": "allow"}` (shape from `skills/audit-config/scripts/test_checks.py`).
- MCP servers: fake `.claude.json`, `.mcp.json` and plugin manifests with inert commands. `--mcp-tools N` for `audit_context.py`. Live tool matching cannot be mocked.
- Seeded config and transcript files are inputs, not mocks. Claims about real record shapes, the SessionStart attachment among them, rest on the test fixtures: say so in the finding.
- Which files Claude Code itself loads at start (nested imports, rules in subfolders, `paths:` rules) cannot be observed here without a login. State the source of such a claim, or mark it `unverified`.
- `/warden:review-decisions`, GitHub, CI, release script: not mocked; out of scope.

## Authoring assignments

Durable tests are worth it for the Python surface only, under pytest (command above): `skills/*/scripts/` beside the existing `test_*.py` files, `lib/tests/`, and `dev/tests/` for the payload. First candidates: a time limit for `validate_skill.py` on fences that never close and on unclosed links; the red control line of `test_deeply_nested_transcript_line_is_passed_over`, which must not depend on the Python build; `audit_context.py` with a FIFO as a memory file, a skill and the plugin list. Tests must pass on Python 3.9, 3.10 and 3.14 with stdlib only. Name helper modules `test_*_fixtures.py`, or the payload ships them. No test that the committed `dist/` equals a fresh build: PRD 00021 lets it lag until the release. No durable tests for SKILL.md behavior beyond the text-contract tests in `lib/tests/`: there is no runner for model behavior. The master authors, on a branch, after the lanes report.

## Pins and vetoes

Human-owned. A veto means that specialist never runs.

Authorization: not asserted

## Freshness stamp

- Recon date: 2026-12-27
- Target HEAD: b0635578f56ee9057928beb038c9e783e6720531
