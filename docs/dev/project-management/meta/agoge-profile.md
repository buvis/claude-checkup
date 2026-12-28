# Agoge strategy profile: claude-checkup

Claude Code plugin (version still 0.2.2, much unreleased work): 12 audit skills, 1 orchestrator and 1 apply skill (`fix-findings`), stdlib Python helpers (`skills/*/scripts/`, `lib/`), and a committed release payload (`dist/claude-checkup/`, built by `dev/bin/build-payload`).

`<T>` is the repository path in your dispatch prompt. `<S>` is your own scratch root. Write both out as literal paths. `F#n` is finding n of `docs/dev/project-management/audit-results/agoge-2026-12-27.md`. "Recon ran" means: run at `fe076c0` on 2026-12-28.

**Scope of this run: the delta `46c4565..fe076c0`.** In order of weight:

1. New skill `fix-findings` (`skills/fix-findings/`, 756-line script). It is the first script that changes the user's config: it moves hook files and skills to `<config>/_checkup_trash/<date>/`, writes `<config>/checkup-undo-log.md`, and undoes a run.
2. `audit-tombstones`: new `--manifest` flag (the input of fix-findings), and `read_limited` (regular file, at most 5 MiB) for register and settings.
3. `audit-config`: a settings or MCP file that is a special file is reported unreadable.
4. `audit-references` `hook_commands.py`: an exec-form shell command string is split into script paths.
5. `reference/fix-manifest-schema.md`, `README.md`, 8 new `CHANGELOG.md` lines.

**Do not report known things as new.** Sources:

- In the tree: `audit-results/agoge-2026-12-25..27*.md` (under `docs/dev/project-management/`).
- Only on `master` (`4de5645`, ahead of this branch with PRDs 00018, 00020, 00033, 00038, 00039, part of 00041): read with `git -C <T> show master:docs/dev/project-management/audit-results/<file>` for `agoge-2026-12-27-4.md`, `-5.md`, `agoge-2026-12-28.md`. Its `prds/{backlog,hold}/` 00040 to 00058 own many audit faults. A fault in code that the delta did not touch is master's business: name the report or PRD in one line and move on.
- `reviews/00017-add-fix-findings-apply-layer-v1-review-{1,2}.md`, rows seen and mostly not fixed: URL, slash word or `[ -f x ]` in a live hook blocks every move (r1 R16, r2 R6); wildcard or unknown variable in `apiKeyHelper` and other settings commands does not block a move (r1 R14, r2 R9); quoted string over 255 bytes blocks moves (r1 R17); a permission action with `file` in another spelling blocks moves (r1 R15); `NaN` accepted (r1 R18); reasons dropped for an unusable journal or manifest (r1 R11); rename can replace a file that appears late (r1 R28); interrupt between rename and journal line (r1 R29); manifest over 5 MiB (r1 R31); config-dir prefix dropped in the journal match, fragment blocks undo (r2 R3, R4); exit-code table omits "missing project dir" (r2 R8). Report one only with new evidence, such as lost data, and say that the review knows it.
- `designs/00017-add-fix-findings-apply-layer-v1-design.md`: another program writing in the config dir during a run is an accepted risk; the search for the target's name stem as a substring is by design (line 199).
- `prds/hold/00051-remove-allow-entries-with-fix-findings-v1.md`: settings-entry removal is not built. Its absence is not a finding.

## Surfaces

### Lane setup

```
git clone <T> <S>/clone
mkdir -p <S>/home/.claude <S>/proj <S>/tmp <S>/old
git -C <T> archive 46c4565 | tar -x -C <S>/old
```

Do not clone `/Users/bob/git/src/github.com/buvis/claude-checkup`: its `master` does not hold fix-findings. **Run SOURCE scripts** from `<S>/clone/skills/`. The committed `dist/` has no fix-findings at all.

Scripts that read config: `env -u CLAUDE_CONFIG_DIR -u CLAUDE_CODE_SESSION_ID HOME=<S>/home PYTHONDONTWRITEBYTECODE=1 python3 <script> ...`, run with `<S>/proj` as the current folder. Check `--config-dir` points under `<S>` before any `--apply` or `--undo`: the default is the user's real config.

**Seed trap.** fix-findings blocks a move when the target's name stem occurs anywhere in a live hook command. macOS scratch paths hold `var`, `folders`, `private`, so a seed named `old.sh` is "needed" by any absolute-path hook ("old" in "folders"; recon hit this). Use stems such as `zzgone`.

### fix-findings end to end (recon ran it: 2 moved, 2 restored, rc 0)

Save as inline `python3 -I - <<'EOF'`; extend the seeds.

```
import json, os, subprocess
from pathlib import Path
S = Path("<S>").resolve(); C = S/"clone"; base = S/"e2e"; home = base/"home"; cfg = home/".claude"; proj = base/"proj"
(cfg/"hooks").mkdir(parents=True); (cfg/"skills/zzskill").mkdir(parents=True); (proj/".claude").mkdir(parents=True)
(cfg/"hooks/zzgone.sh").write_text("#!/bin/sh\n")
(cfg/"skills/zzskill/SKILL.md").write_text("---\nname: zzskill\ndescription: retired\n---\nbody\n")
(cfg/"settings.json").write_text("{}")
reg = base/"register.json"
reg.write_text(json.dumps([{"name": n, "decided_on": "2026-12-01", "successor": "x", "artifacts": [str(cfg/p)]} for n, p in (("a", "hooks/zzgone.sh"), ("b", "skills/zzskill"))]))
env = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_CONFIG_DIR", "CLAUDE_CODE_SESSION_ID")}
env.update(HOME=str(home), PYTHONDONTWRITEBYTECODE="1")
def run(*a):
    r = subprocess.run(["python3", *a], cwd=proj, env=env, capture_output=True, text=True, timeout=60)
    print(r.returncode, r.stdout + r.stderr)
    return r.stdout
F = str(C/"skills/fix-findings/scripts/fix_findings.py")
(base/"m.json").write_text(run(str(C/"skills/audit-tombstones/scripts/tombstones.py"), "--register", str(reg), "--manifest"))
run(F, "--plan", str(base/"m.json"))
out = run(F, "--apply", str(base/"m.json"))
run(F, "--undo", out.splitlines()[0].split("run id: ")[1])
```

Also seen: with a Stop hook on `hooks/wired.sh` in the register, `--manifest` gives a widening `remove-settings-entry` plus the move; plan and apply list both under `apply by hand` ("a command needs it"). A second `--undo` of the same run says "nothing to do", rc 0.

CLI: `fix_findings.py (--plan M | --apply M | --undo RUN_ID) [--config-dir] [--project-dir]`. Exit 0 ran, 1 blocked or undo incomplete, 2 bad manifest, dir or usage. Flow and consent step: `skills/fix-findings/SKILL.md`.

### Test suite (green)

```
env HOME=<S>/home TMPDIR=<S>/tmp UV_CACHE_DIR=<S>/uvcache UV_PYTHON_INSTALL_DIR=/Users/bob/.local/share/uv/python uv run --no-project --python 3.14 --with pytest python -m pytest . -q -p no:cacheprovider
```

From `<S>/clone`. Recon ran: 3.14 and 3.10: 4016 passed, 1 skipped; 3.9: 4010 passed, 1 skipped. The skip seen in `skills/fix-findings`: `test_fix_findings_needed.py:389`, "the disk ignores case".

CI: last runs green on `b6515ff` (`origin/master`). HEAD is 89 commits ahead of it: no CI run covers the delta. **Linux is not reachable**: `docker` was refused by warden (final, do not try another route). The deferred 00017 item (non-ASCII undo test fails on Linux with an ASCII filesystem encoding) stays `unverified`; it is in `reviews/00017-...-audit.md`.

### Merge with master (recon ran)

`git merge-tree` in the clone, `HEAD` with `origin/master` (= local `master` `4de5645`): conflicts only in `CHANGELOG.md`, `README.md` and `docs/`. The merged tree passes on 3.14 (5376 passed plus the 4 `dev/tests` that failed only because an archive has no `.git`; with a repo, `dev/tests` gave 60 passed). `master`'s plan notes that PRD number 00051 is used twice.

### Other CLI entry points (recon ran on an empty config)

`tombstones.py`, `audit_config.py`, `audit_filesystem.py`, `audit_context.py`, `references.py`: rc 0. `analyze.py`, `audit_prefix.py --skip-probe`, `audit_frictions.py --json-only`, `audit_spend.py --json-only`: rc 1 with a "no transcripts" message. `parity_report.py --help`: rc 0. `validate_skill.py <S>/clone/skills/fix-findings`: rc 0, valid. All under `skills/<skill>/scripts/`. `audit-mcp-health`, `audit-claude-config` and `fix-findings` consent are SKILL text.

### Release payload

- `python3 -I <S>/clone/dev/bin/build-payload --out <S>/payload`: rc 0, holds `skills/fix-findings/{SKILL.md,scripts/fix_findings.py}` and `reference/fix-manifest-schema.md`.
- The committed `dist/` is stale (no fix-findings, old tombstones, config, references). PRD 00021 accepts that until release; not a finding on its own.
- `claude plugin validate <S>/payload` (2.1.358): rc 1, reserved name (`F#41`, known).
- Never run `dev/bin/release`.

### Not available

- Browser, dev server, database: none. No HTML or JS is tracked (only `.herdr/icon.svg`); `import playwright` fails.
- A live model session for SKILL.md behavior: an earlier recon got "Not logged in" under a scratch config; not retried.
- Linux (above).

### Externals

| External | Used by | Reachable |
|---|---|---|
| Anthropic API (`claude -p`) | every skill's model steps, prefix probe | no |
| GitHub | install, CI status | read only |
| schemastore.org | `parity_report.py` default run | not needed for the delta |
| warden log | `audit-config` | fake file only; do not read the real one |

### Guards seen (a refusal is final)

- `grep` refused by aegis (use `rg`). `docker` refused by warden.
- The write fence refuses a redirect to a `$VAR` path: write literal paths.
- A commit in a scratch repo needs a conventional message (`test(recon): ...`).
- Earlier runs: `cat`, `find`, file `head`/`tail`, heredoc to file, recursive `rm`, `mkfifo` refused.
- Worked: inline `python3 - <<'EOF'`, pipe into `tail`, `git clone`, `git archive | tar -x`, `diff -rq`. Free disk 99 GB. Recon scratch was 572 MB (mostly uv cache). Leave scratch in place.

## Per-specialist strategy

| Specialist | Verdict | Tactics or reason |
|---|---|---|
| walter | armed | Journeys through `fix-findings/SKILL.md`, command for command, on seeded config. (1) Retire a hook that is still registered: manifest, plan, remove the entry by hand as `reference/conventions.md` says, new manifest, apply, undo. (2) Retire a skill and a hook on an ordinary config (several unrelated real-world hooks: `curl` URL, `echo a/b`, `npx` formatter, `$CLAUDE_PROJECT_DIR` script): how often is anything movable at all? (known rows above; report the whole-journey effect only, once). (3) Run steps from another folder, with `--config-dir` given to one step only, after a day change (trash path date). (4) Short stems (`log`, `test`, `run`): does the "needed by" reason tell the user why? Design rule; judge the message. (5) Lose the run id: can the user find it from the journal and docs? |
| heidi | armed | Integration. (1) `tombstones --manifest` to `fix_findings`: register paths with `~`, `$HOME`, globs, trailing slash, folder of a skill vs its `SKILL.md`, symlinked config dir, `/var` vs `/private/var`, `CLAUDE_CONFIG_DIR` set, project-level hooks. Each manifest target must be accepted or listed with a true reason. (2) Run the journal's printed `undo:` command in a real shell (spaces, `&`, `'`, `!`, `#` in paths) and compare with `--undo`. (3) Two applies, a hand-written journal line per `conventions.md` from another audit, then undo in both orders; a blocked step midway (read-only `skills/`), then undo. (4) Liveness checks against every place that can need a file: `statusLine`, `settings.local.json` of project, agents and commands text, links. A file moved while something live uses it is the worst outcome. (5) `audit_references` exec form, old against new, same commands. (6) `audit_config` with a `/dev/null` link as settings. |
| judy | unarmed | No browser surface: no HTML, JS or server is tracked and Playwright is not installed. Output is CLI text and JSON. |
| wendy | armed | (1) Each of the 8 new `CHANGELOG.md` lines: run it, old (`<S>/old`) against new where the script existed. `v0.2.2` shipped no tombstones, references or fix-findings, so check "Fixed" lines on those (known class `F#64`; 2026-12-28 finding 18). (2) `README.md`: "`fix-findings` is the only skill with a script that changes your Claude Code config", the skill table, the Python list, against what each script writes. (3) Build the payload and run the end-to-end script from `<S>/payload` (its `lib/` and sibling imports must resolve). (4) `fix-manifest-schema.md` against `parse_manifest`: each rejection rule and action row. (5) `SKILL.md` steps and exit-code table against real exits; "The script deletes nothing and edits no settings file". (6) Merge readiness: the `[Unreleased]` conflict with `master`, by reading only. |
| peggy | armed | New code only; `time.perf_counter` and `resource.getrusage(RUSAGE_CHILDREN)`, timeout 120 s. By reading, each `trash-path` action re-reads all settings and re-walks and re-reads `hooks`, `agents`, `commands`, `skills` (cost: actions x files). Measure `--plan` with 1, 10, 100 actions against a realistic config (about 200 skills, 100 agents and commands), then few large files near 5 MiB and near `MAX_ENTRIES` 5000. Also `--manifest` with many tombstones times many hooks (r1 R20), and `--undo` with a journal near 5 MiB (each restore scans all lines). At most three sizes per shape; report only what a real user config could reach. |
| trudy | armed | Seeded scratch and fake secrets only; every `--config-dir` under `<S>`. (1) Escape: can a manifest, a link in `hooks/` or `skills/`, a linked trash root or journal, or a hostile project `.claude` make `--apply` move something outside `<config>/{hooks,skills}`, or move a file a guard hook still uses (a move that turns a safety hook off is widening)? (2) `--undo` with hostile journal lines (journal is in the config dir): can it move a file to or from an arbitrary place? (3) The printed `undo:` command: shell injection through a path that `_is_unsafe` lets pass. (4) Terminal control codes and fake lines from file names, `source_finding`, event names, settings paths in plan, apply, undo and `--manifest` stderr output (tombstones event-name case is known: finding 2 of `-27-3`). (5) Secrets: no command text in manifest, output or journal; `hook_commands` exec form with inline fake tokens; trash folders are 0700. (6) Confirm `read_limited` closes finding 12 of 2026-12-28 on a `/dev/zero` link: use a timeout of 5 s and run it only after a 1-entry check that the old code path is gone, because the old tree took 17 GB. Do not run it on `<S>/old`. |

## Mocking strategy

Everything probed this way reports `mocked`, never `verified`.

- The delta needs no mock: fix-findings, `--manifest` and the changed audits run on seeded files. Seeded registers, settings, manifests and journals are inputs, not mocks.
- The model (SKILL.md consent and hand-run steps): not mocked. A lane that follows the SKILL text by hand reports the script result as `verified` and the model behavior as `unverified`.
- `claude -p` or `claude --version`, if a lane needs it: a stub executable named `claude` first on `PATH`, under `<S>`.
- warden log: fake `<S>/home/.claude/warden-audit.jsonl`.
- Linux: no substitute; `unverified`.

## Authoring assignments

Lanes read and run only; they author nothing. Durable tests are worth it for the Python surface, under pytest (command above), first `skills/fix-findings/scripts/` for any confirmed fault that loses or wrongly moves a file, then `skills/audit-tombstones/scripts/test_tombstones_manifest.py` for manifest faults. Tests must pass on Python 3.9, 3.10 and 3.14, stdlib only. Name helper modules `test_*_fixtures.py`, or the payload ships them.

## Pins and vetoes

Human-owned. A veto means that specialist never runs.

Authorization: not asserted

## Freshness stamp

- Recon date: 2026-12-28
- Target HEAD: fe076c064519dd5bb4f3338b309142a10db2ed6c
