# Decision Audit Log: 00014-add-audit-native-parity-skill-v1

PRD: `00014-add-audit-native-parity-skill-v1.md`
Started: 2026-12-26T00:10:15Z
Completed: 2026-12-26T00:10:15Z
Autonomous: 36  |  Deferred: 0  |  Doubts: 0

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R1: A recommendation other than keep on a script-named component with live=no is replaced by an INFO "not found in the config surface", so no fold or stop-extending finding is raised. The spec says entries for components that are not enumerated still get verdicts. A real default run here shows this for notify.py and track_cost.py. Both files exist, and track_cost.py is launched by a dispatcher (~/.claude/hooks/dispatch.py:129). The text table still says stop-extending, but the umbrella audit collects findings only, so the recommendation (and a full-verdict fold candidate) is lost there.

**Choice**: auto-fix

**Rationale**: high severity, confirmed on the real config in cycle 1 (track_cost.py runs from dispatch.py); small change of the finding text, replaces the empty fix of the design contract

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R2: SKILL.md says `available: no` means a check failed "on this machine". The `setting` and `env` probes read the latest published schema, not the installed Claude Code, and only `min_version` is local. So `available: yes` can be wrong on an old install, and the user is not told. A `none` entry without a probe also shows `no` although no check ran. Reword to state both.

**Choice**: auto-fix

**Rationale**: 3 of 3 reviewers; documentation fix, the design records the latest-schema limit as accepted

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R3: `load_schema` tests `path is None` twice. One `if/else` that sets both `source` and `content` is simpler.

**Choice**: auto-fix

**Rationale**: 2 of 3 reviewers; mechanical fix

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R4: F1 Text output can raise an uncaught UnicodeEncodeError. A register component containing an escaped lone surrogate reaches print outside the error handler and produces a traceback.

**Choice**: auto-fix

**Rationale**: 2 of 3 reviewers; mechanical fix

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R5: `source.rsplit("/", 1)[-1]` reimplements `os.path.basename`, which `skills/audit-frictions/scripts/audit_frictions.py:152` already uses. On Windows the `os.scandir` path ends in a backslash plus the file name, so a workflow's base name becomes its full path. A registered workflow then reads as not found and every workflow shows as unclassified (from reading the code, not run on Windows). Use `os.path.basename(source)`; `os` is already imported.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R6: The critical happy path (notify.py, flag present, gives a fold candidate with a named tombstone) does not happen with the shipped register. notify.py is seeded as partial, so the result is stop-extending with no tombstone. The tests reach the fold path only with a synthetic "full" entry.

**Choice**: discard

**Rationale**: single-voice; the design decided partial seeds and a fixture register for the fold path

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R7: The umbrella run does not carry the report over. audit-claude-config records only status, counts and findings. The component/twin/verdict/recommendation matrix and the tombstone JSON are not findings, keep rows produce nothing, and the fold finding says "record the tombstone" without naming its contents. The merged report therefore has no real native-parity section and does not meet the per-component success metric.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R8: The register cannot be maintained by a plugin user. The default register sits in the plugin cache and an update replaces it. The suggested workaround (--register with a private copy) is never passed by audit-claude-config and has no default user location. Components that the user classifies come back as unclassified in the full audit, or their entries are lost on update.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R9: F2 Python's JSON decoder accepts NaN and Infinity. A schema containing `{"properties":{"autoMode":NaN}}` passes validation and produces a false availability result despite invalid JSON.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R10: F3 The register accepts file paths as component names. Registering `/h/notify.py` produces a missing registered component and an unclassified `notify.py` for the same hook.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R11: F4 A dangling settings symlink raises FileNotFoundError and is silently skipped. The audit can report an empty config surface when a configured settings target is missing.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R12: F5 The redirect test serves an empty response body. It cannot detect a regression that reads an unbounded redirect body before refusing the redirect.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R13: F6 `has_twin` describes a verdict requirement incorrectly. A legal `none` entry can have a twin. The subsequent list construction and removal also obscure the null exception.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R14: The test file is 555 lines, but task 1 said to split it past 400. Moving the schema section (lines 166-349) to a `test_parity_schema.py`, with the shared `BAD_FILES` in conftest, brings it under 400.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R15: A mistyped `--config` directory counts as empty: the run exits 0, reports 0 unclassified and never says the directory is missing. Reproduced. Fail with exit 1 when an explicit `--config` is not a directory.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R16: Newline flattening of finding lines (line 285) and of the stderr line (line 324) has no test that pins it. `test_table_cells_escape_pipes_and_flatten_newlines` inspects only six-cell lines, so removing either `_one_line` call should leave the tests green (from reading, no mutation run).

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R17: A shell-wrapped hook is mis-enumerated (verified). `bash -c "python3 /h/x.py --quiet"` yields no component, so the script is silently missing and not reported as unclassified. `bash -c "python3 x.py"` yields a bogus component named "python3 x.py".

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R18: The spec says the report ends with the how-to-proceed block. The script output ends at the Summary line, and Step 2 of the skill never tells the model to append the "How to proceed" section to what it shows. Tombstones are also printed as bare JSON lines with no heading or label.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R19: Unspecified surface: the CLI adds --config, --register, --schema and --json-only, the register format adds setting, env and min_version fields beyond component/twin/verdict, and there is an extra "registered component not found" finding.

**Choice**: discard

**Rationale**: single-voice; flags, probe fields and the INFO finding are in the approved design contract

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R20: F9 Both conventions references are inline code instead of the requested Markdown links.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R21: Cannot statically verify: the new skill passes the create-skill validator.

**Choice**: discard

**Rationale**: single-voice; the validator ran in cycle 1 and passed

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R22: Cannot statically verify: the umbrella audit produces a native-parity dashboard section. The assumptions record confirms the live run was omitted.

**Choice**: discard

**Rationale**: single-voice; a live audit-claude-config run was not done, the registry line is present

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: A recommendation other than keep on a script-named component with live=no is replaced by an INFO "not found in the config surface", so no fold or stop-extending finding is raised. The spec says entries for components that are not enumerated still get verdicts. A real default run here shows this for notify.py and track_cost.py. Both files exist, and track_cost.py is launched by a dispatcher (~/.claude/hooks/dispatch.py:129). The text table still says stop-extending, but the umbrella audit collects findings only, so the recommendation (and a full-verdict fold candidate) is lost there.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: SKILL.md says `available: no` means a check failed "on this machine". The `setting` and `env` probes read the latest published schema, not the installed Claude Code, and only `min_version` is local. So `available: yes` can be wrong on an old install, and the user is not told. A `none` entry without a probe also shows `no` although no check ran. Reword to state both.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: `load_schema` tests `path is None` twice. One `if/else` that sets both `source` and `content` is simpler.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: F1 Text output can raise an uncaught UnicodeEncodeError. A register component containing an escaped lone surrogate reaches print outside the error handler and produces a traceback.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R1: `setting` and `env` probes test the latest published schema, not the installed Claude Code, and 4 of the 5 seed entries have no `min_version`. An old install still gets `available: yes` and stop-extending under a header naming its installed version, against the spec's "in the installed Claude Code". SKILL.md:46-49 discloses this, but the report output does not

**Choice**: discard

**Rationale**: single-voice; SKILL.md states the limit since cycle 1 and the design accepts the latest-release schema

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R2: F1 Both valid Unicode cases pass against the previous revision. They protect existing behavior but do not pin the new recommendation formatting.

**Choice**: discard

**Rationale**: single-voice plus the mechanical replay; the two cases guard output that already worked, so they pass at the base by design

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R3: F2 `run_utf8` duplicates the existing `run` fixture's CLI arguments, fixture files and fake Claude setup. Reuse `run` with a scoped strict UTF-8 stdout wrapper.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R4: F3 Two adjacent tests repeat the missing-component setup and expected recommendations for `notify.py` and `fanout.workflow.js`. Extend the first test with the additional twins and keep rows, then assert one complete findings list.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R5: The rework took this test file from about 374 to 447 lines, past the 400-line split point that task 1 set. Move the stdout-encoding and exit-code sections into their own `test_parity_*.py` file, with the shared fixtures and constants in `conftest.py`. This finding is new and separate from the settled one about `test_parity_report.py`.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R6: A not-live row becomes an INFO finding whose fix still says "fold it into ...; record the tombstone" or "add no new features". The house format says INFO never implies a fix (reference/conventions.md:30), and the umbrella remediation plan prints this as a Fix line

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R7: A mistyped or nonexistent `--config` dir (or `CLAUDE_CONFIG_DIR`) exits 0 with every script component `live: no` and nothing unclassified, because every missing input is silently skipped. The report does not show which dir was read

**Choice**: discard

**Rationale**: single-voice; re-raise of cycle 1 finding R15, already settled

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R8: The PRD names no flags or probe fields, but the implementation adds `--config`, `--register`, `--schema`, `--json-only` and the register fields `setting`, `env`, `min_version` (literal B7 breach; they are documented and serve detection and tests, so no change is needed unless the rule is meant strictly)

**Choice**: discard

**Rationale**: single-voice; re-raise of cycle 1 finding R19, the flags and fields are in the approved design contract

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R9: F4 The revised availability explanation says schema checks always use the latest release. `--schema` accepts any local snapshot, including an older one.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-26T00:10:15Z

**Decision**: R10: F5 Dispatch IDs `568e9fd0` and `19037c57` each have two completion records with conflicting elapsed times in both metrics files. This makes their recorded durations ambiguous.

**Choice**: discard

**Rationale**: single-voice; the autopilot metrics writer is out of scope for this PRD
