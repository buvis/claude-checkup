# Decision Audit Log: 00021-exclude-dev-files-from-plugin-payload-v1

PRD: `00021-exclude-dev-files-from-plugin-payload-v1.md`
Started: 2026-12-27T17:33:07Z
Completed: 2026-12-27T17:33:07Z
Autonomous: 12  |  Deferred: 1  |  Doubts: 0

### [autonomous] 2026-12-27T17:33:07Z

**Decision**: The only open task is a git merge with no hand-written file

**Choice**: Ran the PRD merge command in the main session, with no implementor, test author or deslop dispatch; reviewed the diff without the generated dist tree

**Rationale**: The merge had no conflict, and a fresh payload build is identical to the committed dist/claude-checkup

### [autonomous] 2026-12-27T17:33:07Z

**Decision**: R1: The payload ships two test-only helper modules, `frictions_fixtures.py` (153 lines) and `spend_fixtures.py` (99 lines, skills/audit-spend/scripts/spend_fixtures.py:1). Only their `conftest.py` and `test_*.py` files import them. This misses the PRD success metric "a payload with no test, conftest, cache or dev file" and makes the CHANGELOG line "no longer carry tests and dev files" (CHANGELOG.md:31) only partly true. The builder follows the PRD's skip list, so the gap comes from the file names. Simplest fix: rename them to `test_frictions_fixtures.py` and `test_spend_fixtures.py`, which the builder and the completeness test already exclude, then update the imports and rebuild `dist/`.

**Choice**: fix

**Rationale**: three reviewers agree; only conftest.py and test_*.py files import the two modules (checked with rg)

### [autonomous] 2026-12-27T17:33:07Z

**Decision**: R2: The committed payload test duplicates only part of the exclusion check at line 183. It accepts standalone `.pyc` files and files under `dev/`, `docs/` and `lib/tests/`. Extract the existing exclusion check and apply it to both payloads using relative paths.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-27T17:33:07Z

**Decision**: R3: "Delete the out dir first" is conditional. A non-empty `--out` dir without an exact `.build-payload` marker, or one holding a `.git` entry, exits 2 and keeps its stale files. Any dir the builder made is rebuilt as specified. The guard is protective, so record it in the PRD rather than remove it

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-27T17:33:07Z

**Decision**: R4: Unspecified additions: a `.build-payload` marker is generated and shipped to users, extra skip patterns (`.*`, `*.pyo`/`*.pyd`, `*.egg-info`, `htmlcov`) are applied, and source symlink/missing checks abort the build. `.*` would silently drop any hidden file a skill needs later (none is tracked now)

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-27T17:33:07Z

**Decision**: The payload ships two test-only helper modules, `frictions_fixtures.py` (153 lines) and `spend_fixtures.py` (99 lines, skills/audit-spend/scripts/spend_fixtures.py:1). Only their `conftest.py` and `test_*.py` files import them. This misses the PRD success metric "a payload with no test, conftest, cache or dev file" and makes the CHANGELOG line "no longer carry tests and dev files" (CHANGELOG.md:31) only partly true. The builder follows the PRD's skip list, so the gap comes from the file names. Simplest fix: rename them to `test_frictions_fixtures.py` and `test_spend_fixtures.py`, which the builder and the completeness test already exclude, then update the imports and rebuild `dist/`.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-27T17:33:07Z

**Decision**: The diff deletes three unrelated backlog PRDs required by the active batch. List `docs/dev/project-management/prds/` at f15e88c with `git ls-tree` to confirm that 00029, 00031 and 00033 survive elsewhere. Restore any missing PRD from `cd7aaaf`.

**Choice**: discard

**Rationale**: refuted: the PRDs are committed at HEAD; the deletions are uncommitted and each PRD is in prds/wip of its worktree

### [autonomous] 2026-12-27T17:33:07Z

**Decision**: The rework adds `is_test_side()` but the same test-file predicate (`conftest.py` or `test_*.py`) stays written inline twice in the same file, at lines 160-161 and 190-191. Use `not is_test_side(name)` in `tracked_sources` and `is_test_side(path)` in the banned-path check. Behavior is unchanged.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-27T17:33:07Z

**Decision**: The fixture rename resolves cycle 1 R1, but the new regression test passes against `cd7aaaf`. Updated test imports leave the old helpers without importers, so the comprehension excludes them. Assert directly that both original fixture paths are absent from the built payload.

**Choice**: discard

**Rationale**: refuted: the test fails at c4d159e, before the rename; the replay overlay removes the importers

### [autonomous] 2026-12-27T17:33:07Z

**Decision**: `repo_importers` parses every tracked and untracked Python file outside `dist/`. An unrelated unfinished Python file can break release checks. Limit the scan to tracked Python sources and tests relevant to the payload.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-27T17:33:07Z

**Decision**: The builder skips more than the PRD lists (`.*`, `*.egg-info`, `htmlcov`, `*.pyo`/`*.pyd`). A hidden file that a skill later needs under `lib/`, `reference/` or `skills/` would be dropped with no message. No tracked file is affected today

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-27T17:33:07Z

**Decision**: `claude plugin validate` fails on the self-ref marketplace and on the built payload because the name `claude-checkup` is reserved. The name looks older than this work. No test or check of mine performed a real install, so the success metric "self-ref marketplace installs from the payload dir" is unverified

**Choice**: discard

**Rationale**: single-voice

### [deferred] 2026-12-27T17:33:07Z

**Decision**: PRD hand-off steps 3-4 will fail the central repo's CI. `validate-versions.mjs` rejects any claude-checkup source other than `url` (line 56) and any `path` pin (line 59), and `.github/workflows/validate-versions.yml` runs it. The `git-subdir` object with `path: dist/claude-checkup` turns it red. The validator must accept `git-subdir` before that commit, or the hand-off must say so

**Choice**: deferred

**Rationale**: rework cap reached with this finding unresolved
