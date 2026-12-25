# Design: audit-native-parity skill

## Architecture fit

A new scripted audit skill beside the existing ones: deterministic work in
`scripts/`, presentation in `SKILL.md`, shared helpers from `lib/`, findings per
`reference/conventions.md`. The orchestrator `audit-claude-config` runs it.

## Module placement

New:
- `skills/audit-native-parity/SKILL.md`
- `skills/audit-native-parity/references/parity-register.json`
- `skills/audit-native-parity/scripts/parity_report.py`
- `skills/audit-native-parity/scripts/conftest.py` (same content pattern as `skills/audit-prefix/scripts/conftest.py`)
- `skills/audit-native-parity/scripts/test_parity_report.py`

Edited:
- `skills/audit-claude-config/SKILL.md`: registry line 8 `audit-native-parity` — bespoke components with a native twin; `audit-sessions` moves to 9.
- `README.md`: skill table row, the focused-audit count (Seven -> Eight), the `python3` requirement list.
- `CHANGELOG.md`: `[Unreleased]` / `Added` entry prefixed `**audit-native-parity**:`.

## Interfaces & contracts

CLI: `parity_report.py [--config DIR] [--register FILE] [--schema FILE] [--json-only]`.
Defaults: `--config` = `claude_paths.config_dir()`; `--register` =
`Path(__file__).resolve().parents[1] / "references" / "parity-register.json"`;
`--schema` absent = fetch `SCHEMA_URL = "https://www.schemastore.org/claude-code-settings.json"`
in a `threading.Thread(daemon=True)`. The thread does
`_OPENER.open(SCHEMA_URL, timeout=20)` and one
`response.read(SCHEMA_MAX_BYTES + 1)`. `_OPENER = urllib.request.build_opener(_NoRedirect)`,
where `_NoRedirect(urllib.request.HTTPRedirectHandler).redirect_request` returns
`None`: a redirect then raises `HTTPError` before its body is read (the default
handler reads it unbounded). Wherever this doc or its tests say "patch
`urlopen`", patch `_OPENER.open`; add a test that a 301 from a local server
exits 1. The thread is set up with `SCHEMA_MAX_BYTES = 2_000_000`, and
hands the bytes or the raised exception back to the caller. The caller does
`thread.join(SCHEMA_DEADLINE_S)`, `SCHEMA_DEADLINE_S = 30`; a thread still alive
raises `ValueError` (the daemon thread dies with the process), which bounds DNS,
connect, headers and body together. A body over `SCHEMA_MAX_BYTES`, fetched or
from `--schema FILE`, raises `ValueError`. An `http.client.HTTPException` from
the thread is re-raised as `ValueError`. Tests patch `urlopen` for success,
failure, oversized, and a blocking call with `SCHEMA_DEADLINE_S` patched small.

Register: JSON list. Each object:
- `component` (str, required): file base name, or a free label (`autoclaude loop`, `warden ask surface`)
- `twin` (required key): human name of the native twin; `null` allowed only when `verdict` is `none`
- `verdict` (required): `none` | `partial` | `full`
- `setting` (str, optional): top-level key of the schema's `properties`
- `env` (str, optional): key of the schema's `properties.env.properties`
- `min_version` (str, optional): `X.Y.Z`

A `partial` or `full` object needs at least one of `setting`, `env`, `min_version`
and a non-empty `twin`. A `none` object may declare no probe: that is how a
component with no twin is registered and leaves `unclassified`. A non-list,
non-object entry, missing field, bad verdict, bad `min_version`, or duplicate
`component` is a register error.

Seed entries, exactly five:

| component | twin | verdict | probe |
|---|---|---|---|
| `notify.py` | `agentPushNotifEnabled setting` | `partial` | `setting: agentPushNotifEnabled`, `min_version: 2.1.119` |
| `review-fanout.workflow.js` | `native Workflow tool` | `partial` | `setting: disableWorkflows` |
| `track_cost.py` | `native telemetry` | `partial` | `env: CLAUDE_CODE_ENABLE_TELEMETRY` |
| `autoclaude loop` | `native cron/scheduled agents` | `partial` | `env: CLAUDE_CODE_DISABLE_CRON` |
| `warden ask surface` | `autoMode classifier` | `partial` | `setting: autoMode` |

The PRD names `enableWorkflows`; the published schema has no such key, so the
Workflow twin is probed through `disableWorkflows`, whose presence shows the
feature exists. `notify.py` is `partial`: the setting covers only notifications over Remote
Control. No seed is `full`; the PRD happy path is proven with a fixture register.

Functions:
- `parse_version(text: str) -> tuple[int, int, int]`: first `(\d+)\.(\d+)\.(\d+)` match; `ValueError` if none. Fixture: `"2.1.357 (Claude Code)"` -> `(2, 1, 357)`.
- `claude_version() -> tuple[int, int, int]`: `subprocess.run(["claude", "--version"], capture_output=True, text=True, timeout=30, check=True)`.
- `load_register(path: Path) -> list[dict]`
- `load_schema(path: Path | None) -> dict`: `ValueError` unless it has an object `properties`.
- `live_components(config: Path) -> dict[str, list[str]]`: base name -> sorted unique source strings. (a) for `settings.json` and `settings.local.json` in `config`: every token (`shlex.split`, falling back to `str.split` on `ValueError`) of every `hooks.<event>[].hooks[].command` (and of an entry's own `command`) ending in `.py`, `.js`, `.mjs`, `.sh`; the source string is the token as written. Missing settings file: skipped. Invalid JSON or non-object root: `ValueError`. Wrongly shaped hook nodes are skipped. (b) every file `config / "workflows" / "*.workflow.js"`; source string is the path.
- `is_available(entry: dict, schema: dict, version: tuple) -> bool`: the entry declares at least one probe and every declared probe passes.
- `build_report(register, live, schema, version) -> dict`

Verdict and recommendation: `verdict` = register verdict if available, else
`none`.

Liveness: a `component` ending in `.py`, `.js`, `.mjs` or `.sh` (this includes
`.workflow.js`) is file-named and `live` is `component in live_components(...)`.
Any other component is a free label that cannot be detected: `live` is `null`.

`RECOMMENDATION = {"none": "keep", "partial": "stop-extending", "full": "fold"}`.

Report JSON:
`{"audit": "native-parity", "claude_version": "X.Y.Z", "components": [...], "unclassified": [...], "findings": [...]}`
- `components[]`: `{component, twin, available: bool, live: bool|null, verdict, recommendation, tombstone}`, in register order. `tombstone` is `null` unless recommendation is `fold`; every `fold`, live or not, has `{"name": component, "decided_on": "<date of fold>", "successor": twin, "artifacts": live.get(component, [])}` (the PRD 00015 register entry shape).
- `unclassified[]`: `{component, sources}` for live names with no register `component`, sorted by name.
- `findings[]`: `Finding` via `to_dict`, `audit="native-parity"`, sorted by `sort_findings`. `fold` -> `LOW`, title `fold candidate: {component} -> {twin}`. `stop-extending` -> `LOW`, title `stop extending: {component} has a partial twin in {twin}`. Unclassified -> `INFO`, title `unclassified bespoke component: {component}`, fix `Add it to the parity register.`, `file` = first source. `keep` -> no finding. When `live` is `false`, no `LOW` finding: a `fold` or `stop-extending` row instead emits `INFO`, title `registered component not found in the config surface: {component}`, and the fix carries the recommendation (changed at the cycle 1 review gate, was empty): `If it still runs, for example from a dispatcher: ` followed by `add no new features; use {twin} for new needs.` or `fold it into {twin}; record the tombstone.`

Text output: header with the version; a markdown table `component | twin | live | available | verdict | recommendation` (`live` is `yes`, `no` or `-`; a null twin is `-`; unclassified rows show `unclassified` as verdict, `-` elsewhere); one tombstone line (`json.dumps`) per non-null tombstone, followed for empty `artifacts` by `add artifact globs before tracking this tombstone`; finding lines `- [SEVERITY] {title} ({file}) — {fix}`; summary counts.

Exit codes: `0` report produced (findings or not); `1` any `ValueError`,
`OSError` or `subprocess.SubprocessError` (register, settings, schema, version),
one stderr line `audit-native-parity: {error}` naming the file, nothing on stdout.

SKILL.md: frontmatter `name: audit-native-parity`, description starting
`Use when`, <= 250 chars, triggers "audit native parity", "native twin",
"fold bespoke code"; runs `python3 "${CLAUDE_SKILL_DIR}/scripts/parity_report.py"`;
links `reference/conventions.md`; states that it is read-only, that the default
run fetches the schema over the network, that plugin hooks and wrappers outside
the config dir are not enumerated; ends with a how-to-proceed block: fold
candidates are folded by the user (nothing is applied), stop-extending means no
new features, unclassified ones get a register entry; ask before any change.

## Data flow

register + settings hooks + workflows dir -> `live_components`; `claude --version`
+ schema -> `is_available`; `build_report` -> text or JSON -> SKILL.md presents
it -> the orchestrator merges `findings`.

## Reuse inventory

- `lib/claude_paths.py` `config_dir()`: config dir, honours `CLAUDE_CONFIG_DIR`.
- `lib/findings.py` `Finding`, `to_dict`, `sort_findings`: finding schema.
- `skills/audit-prefix/scripts/audit_prefix.py`: the `_LIB` bootstrap, `--json-only`, stderr-and-exit-1 pattern.
- `skills/audit-config/scripts/checks_hooks.py` `flatten_hooks`: same traversal, but it lives in another skill's `scripts/` and raises on a non-dict hook; not imported. The few-line tolerant walk is local.
- Version parsing: nothing found, greps tried: `--version`.
- Workflow dir enumeration: nothing found, greps tried: `workflows`.

## Alternatives considered

1. Smallest diff: SKILL.md only, the model reads the register and settings. Rejected: deterministic work belongs in code and the PRD demands tests.
2. Version-only gate (`min_version` per entry, no schema). No network, but it needs a release number for each twin that we cannot verify, and the PRD names the schema as ground truth.
3. Chosen: script with key-presence probes in the published schema, plus `min_version` where known. The extra size buys detection that follows real keys.

## Risks & edge cases

- The published schema tracks the latest release, not the installed one; `min_version` covers that only where known (only `notify.py`). Other entries can read available on an old install; their verdict is `partial`, so no fold follows.
- Offline: the run fails loud (exit 1); `--schema FILE` works offline.
- A key removed from the schema makes its entry `none`/`keep`, the safe direction.
- Same base name in two dirs collapses into one component with both sources.
- Likely next changes: PRD 00015 reads tombstones (shape already matches); PRD 00017 may consume a fix manifest (the JSON report is enough to derive one); more register entries (data only). Boxed in: twins with no settings key or env var can only be gated by version.

## Test strategy outline

pytest, `--schema` fixture and a patched `claude_version` (no network, no real
CLI): registered, live, available `full` twin from a fixture register (fold + tombstone); registered `full` but not live (INFO instead of LOW, tombstone with empty `artifacts` and the warning line); a twinless `none` entry removes its component from `unclassified`; registered absent twin
(`none`/`keep`); unclassified hook script; unclassified `*.workflow.js`; hook in
a plugin's `hooks.json` under `config/plugins/` never listed; shipped register
parses, holds five entries, passes `load_register`; version parse fixture; invalid
register JSON -> exit 1, stderr, empty stdout; `min_version` above installed ->
unavailable. `validate_skill.py` on the new skill.

## Review log

- dispatch 1 non-blocker: the default register lives in the plugin cache, user edits are lost on update; SKILL.md should mention `--register` with an own copy.
- dispatch 1 non-blocker: exec-form hook `args` are not scanned.
- dispatch 1 non-blocker: an offline run makes the umbrella report FAIL and drops the unclassified list.
- dispatch 1 non-blocker: `stop-extending` as LOW keeps the audit at WARN.
- dispatch 1 non-blocker: `fix` and `file` are not specified for fold and stop-extending findings.
- dispatch 1 non-blocker: tombstone artifacts keep raw `~` / `$HOME` tokens.
- dispatch 1 non-blocker: the `urlopen` path is untested and `http.client.HTTPException` escapes the error contract.
- dispatch 1 question: `none` does not distinguish "no twin" from "probe key not found"; `properties.env.properties` is not validated.
- dispatch 1 question: a `disable*` key in the latest published schema says little about the installed version.
- dispatch 1 question: script names followed by `;` in compound commands are missed.
dispatch 1 (claude): cardinal-sin 0, blocker 3, non-blocker 7, question 3
- dispatch 2 non-blocker: unknown register fields (a misspelled `min_version`) are not rejected.
- dispatch 2 non-blocker: `Path.glob` can hide an unreadable workflows dir.
- dispatch 2 non-blocker: pipes and newlines in names are not escaped in the text report.
- dispatch 2 non-blocker: tests do not assert the five seed mappings.
- dispatch 2 question: a twinless `none` entry with probes would read `available`.
dispatch 2 (codex): cardinal-sin 1, blocker 1, non-blocker 4, question 1
dispatch 3 (codex): cardinal-sin 1, blocker 0, non-blocker 0, question 0
- round 1 ended failed (deadline not enforceable); fixed, then re-reviewed once (loop-mode sub-skill retry).
- round 2 non-blocker: a script launched by another hook script (a dispatcher) is not enumerated; SKILL.md should say `live: no` means "not named in settings", not unused.
- round 2 non-blocker: "Test strategy outline" must also carry the fetch tests from "Interfaces & contracts" (success, failure incl. `HTTPException`, oversized fetch and `--schema` file, blocking).
- round 2 non-blocker: finding lines omit `({file})` when null and ` — {fix}` when empty.
- round 2 non-blocker: parse errors name their file (`ValueError(f"{path}: {error}")`), fetch errors name `SCHEMA_URL`.
- round 2 question: `decided_on` is the literal placeholder; the warning should say to set it.
dispatch 1 (claude): cardinal-sin 0, blocker 0, non-blocker 4, question 1
- dispatch 2 non-blocker: two unrelated scripts with one base name share a verdict and both enter the tombstone.
- dispatch 2 non-blocker: literal filenames with glob characters become tombstone globs unescaped.
- dispatch 2 question: Windows hook paths lose backslashes under `shlex.split`.
dispatch 2 (codex): cardinal-sin 1, blocker 0, non-blocker 2, question 1
dispatch 3 (codex): cardinal-sin 0, blocker 0, non-blocker 0, question 0
