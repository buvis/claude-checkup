# Agoge strategy profile: claude-checkup

Claude Code plugin (version still 0.2.2, much unreleased work): 12 audit skills plus 1 orchestrator (`skills/*/SKILL.md`), stdlib Python helpers (`skills/*/scripts/`, `lib/`), and a committed release payload (`dist/claude-checkup/`, built by `dev/bin/build-payload`).

`<S>` is the specialist's own scratch root, written out as a literal path. `F#n` is finding n of `docs/dev/project-management/audit-results/agoge-2026-12-27.md` (78 findings at `3e368a2`; its table "Earlier findings" maps the older D and E numbers). "Recon ran" means: run at HEAD on 2026-12-27 for this profile.

**Scope of this run: the delta, not a second full pass.** Since `3e368a2` one product script changed: `skills/audit-tombstones/scripts/tombstones.py` (commit 4249d5a, PRD 00029), with two test cases and one `CHANGELOG.md` line. All other scripts have the same bytes, so the 78 findings still apply and another session triages them. Do not report an unchanged `F#n` again as a new finding: name it in one line, "still there" or "fixed".

## Surfaces

### Lane setup (every lane reads this first)

```
git clone <target> <S>/clone
mkdir -p <S>/home/.claude <S>/proj <S>/tmp <S>/old
git -C <target> archive 3e368a2 | tar -x -C <S>/old
```

`<target>` is the repository path in your dispatch prompt. Do not clone `/Users/bob/git/src/github.com/buvis/claude-checkup`: its `master` does not hold the change.

**Tombstones: run the SOURCE script**, `<S>/clone/skills/audit-tombstones/scripts/tombstones.py`. The committed `dist/claude-checkup/` was not rebuilt after 4249d5a, so its copy still has the old behavior (recon ran both: payload misses the changelog case, source reports it). For all other scripts, source and payload are equal: run them from `<S>/clone/dist/claude-checkup/skills/<skill>/scripts/`.

```
env -u CLAUDE_CONFIG_DIR -u CLAUDE_CODE_SESSION_ID HOME=<S>/home PYTHONDONTWRITEBYTECODE=1 python3 <S>/clone/skills/audit-tombstones/scripts/tombstones.py --register <S>/register.json --config-dir <S>/home/.claude --project-dir <S>/proj
```

Old against new in one call. Recon ran this text; the result is `old 0 []` and `clone 0 ['Shell', 'Exec']`. Add your own seeds to `seeds`; each key becomes the event name in the report.

```
python3 - <<'EOF'
import json, os, subprocess
from pathlib import Path
S = Path("<S>"); P = "/gone/pidash"
cfg, proj, reg = S/"home/.claude", S/"proj", S/"register.json"
reg.write_text(json.dumps([{"name": "pidash", "decided_on": "2026-12-01", "successor": "new", "artifacts": [P]}]))
seeds = {"Shell": {"command": f"bash -c 'grep -f\"{P}\" input; true'"},
         "Exec": {"command": "bash", "args": ["-c", f"grep -f\"{P}\" i; true"]}}
(cfg/"settings.json").write_text(json.dumps({"hooks": {k: [{"hooks": [{"type": "command", **v}]}] for k, v in seeds.items()}}))
env = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_CONFIG_DIR", "CLAUDE_CODE_SESSION_ID")}
env.update(HOME=str(S/"home"), PYTHONDONTWRITEBYTECODE="1")
for root in (S/"old", S/"clone"):
    r = subprocess.run(["python3", str(root/"skills/audit-tombstones/scripts/tombstones.py"), "--register", str(reg), "--config-dir", str(cfg), "--project-dir", str(proj)], cwd=proj, env=env, capture_output=True, text=True, timeout=60)
    print(root.name, r.returncode, [k for k in seeds if f" {k} hook" in r.stdout])
EOF
```

- Always unset `CLAUDE_CODE_SESSION_ID`: a lane inherits it, and `audit_spend.py` then stops with rc 1.
- `v0.2.2` has no tombstones skill (recon unpacked it: 7 skills), so it is no comparison for the delta. It serves only for changelog questions: `git -C <target> archive v0.2.2 | tar -x -C <S>/v022`.
- Transcripts go to `<S>/home/.claude/projects/<P>/<session>.jsonl`. `<P>` is the resolved project path (on macOS it starts with `/private`) with every non-alphanumeric character replaced by `-`.
- Rows that the transcript scripts accept: `{"type":"user","cwd":..,"sessionId":..,"timestamp":"2026-12-27T10:00:00.000Z","message":{"role":"user","content":"text"}}`, and `"type":"assistant"` with `"message":{"id":..,"role":"assistant","model":"claude-sonnet-4-5","usage":{"input_tokens":..,"output_tokens":..,"cache_read_input_tokens":..,"cache_creation_input_tokens":..},"content":[{"type":"tool_use","id":"t1","name":"Bash","input":{"command":".."}}]}`. A tool error is a user row whose content is `[{"type":"tool_result","tool_use_id":"t1","is_error":true,"content":".."}]`. Timestamps must be recent.
- Installed plugin: `plugins/installed_plugins.json` = `{"version":2,"plugins":{"pl@mk":[{"scope":"user","version":"1.0.0","installPath":".."}]}}`, files in `plugins/cache/mk/pl/1.0.0/`.

Machine guards on 2026-12-27. A refusal is final: report the probe `unverified` with the refusal text, do not retry it through another tool.

- Refused: `cat`, `grep`, `find`, file `head`/`tail`, `cat > file <<EOF`, recursive `rm`; earlier also `tee` into `/var/folders` and `env ... /usr/bin/time -l`.
- Recon ran: inline `python3 - <<'EOF'` that writes seeds under `<S>` (this is how a lane without a Write tool makes files), plain `>` redirects under `<S>`, `sed -n`, `rg`, `mkdir -p`, `cp`, `git clone`, `git archive | tar -x`, `diff -rq`, `bash -c '...'`.
- Free disk: 86 GB. Recon's scratch root was 129 MB. Leave scratch in place.

### What the change does (recon ran old against new, 14 hook shapes)

`_word_candidates` now always adds the split pieces of a word. Before, it dropped them when the nested command held an operator. The retired path is `/gone/pidash`.

| Hook command | `3e368a2` | HEAD |
|---|---|---|
| `bash -c 'grep -f"/gone/pidash" input; true'` (the changelog case) | missed | HIGH |
| exec form, `bash` with `args: ["-c", "grep -f\"/gone/pidash\" i; true"]` | missed | HIGH |
| same without an operator; unbalanced quote; four nested `bash -c` | HIGH | HIGH |
| `grep -f"/gone/pidash" input; true` with no wrapper | missed | missed |
| `bash -c 'grep -f/gone/pidash input; true'` (no quotes); `args: ["-f/gone/pidash"]` | missed | missed |
| `bash -c 'PATH=/a:/gone/pidash; x'` | missed | missed |
| `bash -c '"$CLAUDE_PROJECT_DIR"/gone/pidash; true'` (another, live path) | green | false HIGH |
| same without an operator; `/x\ /gone/pidash`; a path inside `echo "see ... for info"` | HIGH | HIGH |

Known from `docs/dev/project-management/reviews/00029-fix-tombstone-candidates-in-nested-commands-v1-review-1.md`, with no PRD and no `F#n`: the unwrapped joined option stays green; a quoted value with spaces joined to a short option is missed; the false HIGH for a quoted prefix (accepted under the PRD's Risks); no test pins the exec form. A lane may report one of these only with new evidence, such as a common real hook that hits it or a promise in `SKILL.md` that it breaks, and must say that the review knows it. By reading: `skills/audit-tombstones/SKILL.md` lists what is not scanned, and joined options and `:` lists are not in that list.

### Test suite (green)

```
env HOME=<S>/home TMPDIR=<S>/tmp UV_CACHE_DIR=<S>/uvcache UV_PYTHON_INSTALL_DIR=<S>/uvpy uv run --no-project --python 3.14 --with pytest python -m pytest . -q -p no:cacheprovider
```

Run from `<S>/clone`. Recon ran it at HEAD: 2834 passed in 18 s, none skipped. Not repeated at HEAD: 3.10 (2832 passed at `3e368a2`) and 3.9.6 (2826 passed there). The changed script itself ran on `/usr/bin/python3` (3.9) at HEAD, rc 0.

CI (`gh run list -R buvis/claude-checkup --limit 4 --json headSha,conclusion,workflowName`): green for `b6515ff`, the published `master`. HEAD is 28 commits ahead of `origin/master`, so no CI run covers the change.

### CLI entry points

Recon ran tombstones, config, filesystem, sessions, spend and frictions at HEAD. The other rows are from the recon at `3e368a2`, same bytes.

| Script | Flags | Empty config |
|---|---|---|
| `audit-tombstones/scripts/tombstones.py` | `--register --config-dir --project-dir` | rc 0, "no tombstones tracked"; with the shipped example register: "green, 1 tracked" |
| `audit-config/scripts/audit_config.py` | `--config-dir --project-dir` | rc 0, JSON |
| `audit-filesystem/scripts/audit_filesystem.py` | `--config-dir` | rc 0, JSON |
| `audit-context/scripts/audit_context.py` | `--config-dir --mcp-tools --context-window` | rc 0, JSON |
| `audit-sessions/scripts/analyze.py` | `--days --claude-dir --projects-dir` | rc 1, "projects dir not found" |
| `audit-prefix/scripts/audit_prefix.py` | `--project --budget --history --skip-probe --json-only` | rc 1, "no transcript found" |
| `audit-authoring/scripts/validate_skill.py <skill-dir>` | none | rc 0 on `audit-config` |
| `audit-references/scripts/references.py` | `--config-dir --project-dir` | rc 0, JSON |
| `audit-native-parity/scripts/parity_report.py` | `--config --register --schema --json-only` | rc 0 |
| `audit-frictions/scripts/audit_frictions.py` | `--days --project --json-only` | rc 1, "no transcript scanned" |
| `audit-spend/scripts/audit_spend.py` | `--days --budget-prefix --json-only` | rc 1, "no projects scanned" |

`audit-mcp-health` and `audit-claude-config` have no script. Writes: `audit_prefix.py` appends to `~/.local/state/claude-checkup/prefix-history.jsonl`; `tombstones.py` only reads `~/.local/state/claude-checkup/tombstones.json`; without `--json-only`, frictions and spend write `docs/dev/project-management/audit-results/audit-{frictions,spend}-<date>.md` under the current directory.

### Release payload (stale in the tree, builds correctly)

- `python3 -I <S>/clone/dev/bin/build-payload --out <S>/payload`: rc 0. The fresh payload differs from the committed `dist/claude-checkup/` in exactly two files, `CHANGELOG.md` and `skills/audit-tombstones/scripts/tombstones.py`, and holds the fix.
- `<S>/clone/dev/bin/release-build` in the clone: rc 0, and `git status` then shows those two files. Run it only in a clone.
- PRD 00021 accepts that `dist/` changes only at release. The stale copy alone is not a finding.

### Plugin install

- From GitHub, as the README's alternative route says (first time that this ran): with `HOME=<S>/ghhome CLAUDE_CONFIG_DIR=<S>/ghhome/.claude`, `claude plugin marketplace add buvis/claude-checkup`, then `claude plugin install claude-checkup@claude-checkup`. Both rc 0 with Claude Code 2.1.358, over SSH. It delivers `b6515ff`, not HEAD: version 0.2.2 with the tombstones skill, without the fix, no `dist/`, and with `dev/`, `docs/`, `conftest.py` and 40 `test_*.py` files.
- The README's main route (`/plugin marketplace add buvis/claude-plugins`) was not run. Hold stub PRD 00037 and `F#78` own its content.
- From the clone: worked at `3e368a2`, not repeated.
- `claude plugin validate <S>/clone/dist/claude-checkup`: rc 1, reserved name (`F#41`, still there).

### Skills in a live session (not reachable)

At `3e368a2`, `claude --plugin-dir ... -p` under a scratch config gave "Not logged in", rc 1; not repeated. So no SKILL.md behavior and no full `/audit-claude-config` run can be verified here.

### Browser, dev server, database

- No browser surface: the only tracked web file is `.herdr/icon.svg`; there is no HTML, JS, CSS or `package.json`, and `python3` has no `playwright` module.
- No dev server, no listening port, no database.

### External services

| External | Used by | Reachable |
|---|---|---|
| `claude -p` / Anthropic API | `audit_prefix.py` probe, every skill | no (no login under scratch) |
| GitHub | plugin install, CI status | yes, read only |
| `https://www.schemastore.org/claude-code-settings.json` | `parity_report.py` default run | yes at `3e368a2`; `--schema <file>` works offline |
| Live MCP tool list | `audit-mcp-health`, `audit-context --mcp-tools` | no |
| warden log `<config>/warden-audit.jsonl` | `audit-config` | file can be faked; the real log is the user's data, do not read it |
| `dev/bin/release`, `../claude-plugins` | release | must not be run |

### Not run last time: what a lane can reach now

- Reachable: the GitHub install and the CI status (see above); warden rows in the shape that warden documents (see "Mocking strategy"), still `mocked`; the 14 changelog entries that were not run or only in part (the report does not name them).
- Not reachable: live skills, the full audit as a whole, a real `claude -p` probe, real warden rows, `dev/bin/release`. A planted link delivered through `git clone` was refused by a guard: do not try it again.

### Regression sample (recon ran these once at HEAD, all still there)

`F#1` (spend overwrote a linked file), `F#2` (token in frictions stdout and Markdown), `F#4` (token in a grant printed), `F#9` (live project called an orphan), `F#10` (`$HOME` hook called missing), `F#13` (plugin `.mcp.json` server not seen), `F#15` (four 246-character `grep` commands not counted).

### Defects that open PRDs already own

- 00031 (shell commands in reference pointers) and 00033 (frontmatter confinement gaps): sibling worktrees build them now. Their fixes are not in this tree, and their files are not in `prds/` on this branch.
- `prds/backlog/`: 00018 (audit accuracy and new dimensions, with `F#77`), 00020 (false sessions, context and authoring signals, with part of `F#11` and `F#32`).
- `prds/hold/`: 00037 (central marketplace source, `F#78`), 00017 (fix-findings apply layer, design failed), 00008, 00010, 00015, 00016, 00026.
- 00029 is done: it is the change under test, so a defect in it is reportable.

If you meet a defect that one of these owns, name the PRD and move on.

## Per-specialist strategy

Each lane follows "Lane setup". Order of work: the delta first, then the "not run" items, then the sample. Stop when the listed work is done.

| Specialist | Verdict | Tactics or reason |
|---|---|---|
| walter | armed | (1) Journey of a user who retires a hook: no register, then the shipped `references/tombstones.example.json` copied to `<S>/home/.local/state/claude-checkup/tombstones.json` and edited, then the source script with no flags from `<S>/proj` (recon ran both starts), then follow "How to proceed": remove the registration, run again, expect green. Use wrapped hooks as people write them: `bash -c`, `sh -c`, `bash -lc`, `cd ... && ...`, pipes, `$CLAUDE_PROJECT_DIR`, `${HOME}`, `~`. (2) Judge the missed and false rows of "What the change does" as a user: does green mislead, given what `SKILL.md` says is not scanned? Does "remove it" name a live hook? (3) Sample: `F#9`, `F#10`, one run each. |
| heidi | armed | Integration only, no database. (1) Settings to candidates, old against new with the inline script: the same nested command in `settings.json`, `settings.local.json`, project `.claude/` (also as a link), `statusLine` and the flat hook form; exec form with `args` empty, with a non-string item, with `bash -c` and an operator, and with a nested wrapper; nesting of 1 to 6 levels (the limit is 3); a command cut at 4,096 characters inside a quote (expect an INFO line, never a silent green). (2) Agreement between `command_candidates` and a real shell: for harmless commands, compare the words that `bash` passes to a stub script in `<S>` with the candidates. (3) `audit_config.py` with warden rows in the documented shape, also with only `deny` and `ask` rows (warden's default); mocked. (4) Sample: `F#13`, `F#14` (mocked), one run each. |
| judy | unarmed | No browser surface: the tracked files contain no HTML, JS or server (only `.herdr/icon.svg`). Output is CLI text or JSON and model-written text. |
| wendy | armed | (1) The new `CHANGELOG.md` line: true for `bash -c` old against new? Also for `sh -c`, exec form, and each operator (`;`, `&&`, a pipe, `&`, a newline)? It sits under Fixed, but `v0.2.2` has no tombstones skill: compare with `F#64`, which holds two such entries, and weigh that GitHub `master` already ships the skill as 0.2.2. (2) Payload at release: `release-build` in the clone, then prove that the rebuilt `dist/` script reports the changelog case and that the two changelog copies agree. (3) The GitHub install (commands above): what a user gets today against the README and the "no longer carry tests" line; then whether `claude plugin update` can deliver the fix while the version stays 0.2.2. (4) Changelog entries about script behavior with no `F#n`: run those that you can, old (`<S>/v022`) against new, and name each entry that you ran, so that the open rest is known. (5) Sample: `F#41`, one run. Never `dev/bin/release`. |
| peggy | armed | Narrow: only the changed function. Wall time by `time.perf_counter`, memory by `resource.getrusage(RUSAGE_CHILDREN)` in inline Python, timeout 120 s, old against new. Recon's baseline, old and new equal: normal hooks 0.04 s at 40 hooks; 4 KB of words and `;` 0.1 s at 40; 100 hooks with 130 `-e K=V` options 0.3 s; `args` with 100 long items 0.15 s; 4 KB of `=;` inside a quoted nested word 0.05, 0.46 and 4.9 s at 1, 10 and 40 hooks and artifacts, with a peak of 428 MB. (1) Find what drives the last case (each `=` adds the whole rest of the word) and the smallest realistic command that reaches 1 s. (2) Nested wrappers of 1 to 4 levels at 4 KB, and many patterns with `*` against many candidates. (3) Sample: `F#15`, one run. No full pass over `F#34` to `F#36` or `F#70` to `F#76`. |
| trudy | armed | Seeded scratch config and fake secrets only. (1) The tombstones report reads `<project>/.claude/settings.json`, which an untrusted project controls. Recon ran a hostile event name that holds ESC codes and a fake `[CRITICAL]` text: the raw ESC reached stdout, on one line. `F#68` covers only the user's own register, so this is another route; judge how far it goes, given that the hook must match a tombstone. (2) Token leak: commands with fake tokens in each shape of the table, exec form included; the report must print no part of a command (one shape ran: no token). (3) Hiding: which spellings keep a retired hook green on purpose (joined option, `:` list, escapes, `$'..'`, variables), and is each covered by "not scanned" in `SKILL.md`? (4) Stall: many hooks with `=`-heavy 4 KB commands in a project file (40 hooks took 4.9 s with 40 artifacts); use a timeout and at most three sizes. (5) Sample: `F#1`, `F#2`, one run each. Keep tombstone patterns inside `<S>`: broad ones list files outside it. |

## Mocking strategy

Everything probed this way reports `mocked`, never `verified`.

- warden log: `<S>/home/.claude/warden-audit.jsonl`. Row shape from the documentation of warden 0.14.3 (`docs/guide/notifications-audit.md`): `{"ts": "..", "sid": "..", "cmd": "npm run build", "decision": "allow", "reason": "ok", "details": [], "yolo": false, ..}`. Its default logs only `deny` and `ask` (`auditAllowDecisions: false`).
- `claude -p`: a Python executable named `claude` in `<S>/bin/stub`, put first on `PATH`, that writes one JSONL row `{"type":"assistant","message":{"role":"assistant","usage":{..}}}` to `<config>/projects/<P of the cwd>/probe.jsonl`. Worked at `3e368a2`; the delta does not need it.
- `claude --version` (parity): the same stub.
- Settings schema: `--schema <S>/schema.json` with a small `{"properties": {...}}`. A run without `--schema` uses the real network and is not mocked.
- MCP servers: fake `.claude.json`, `.mcp.json` and plugin manifests with inert commands. Live tool matching cannot be mocked.
- Seeded registers, settings and transcripts are inputs to the real script, not mocks.
- GitHub, release script: not mocked.

## Authoring assignments

Durable tests are worth it for the Python surface only, under pytest (command above). First candidate: `skills/audit-tombstones/scripts/test_tombstones.py`, one case for the exec form (`bash` with `args` `["-c", "grep -f\"/gone/pidash\" i; true"]`), which changed from green to HIGH and has no test (known from the review). Next: a case for each new defect in candidate extraction that a lane confirms. Tests must pass on Python 3.9, 3.10 and 3.14 with stdlib only. Name helper modules `test_*_fixtures.py`, or the payload ships them. No test that `dist/` equals a fresh build: PRD 00021 accepts the difference between releases. No durable tests for SKILL.md behavior beyond the text-contract tests in `lib/tests/`. The master authors, on a branch, after the lanes report.

## Pins and vetoes

Human-owned. A veto means that specialist never runs.

Authorization: not asserted

## Freshness stamp

- Recon date: 2026-12-27
- Target HEAD: 46c45653b2fb82a4e9c6cb37ea7769e6cc4dcae5
