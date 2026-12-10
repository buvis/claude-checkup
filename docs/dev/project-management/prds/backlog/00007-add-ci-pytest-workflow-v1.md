# Add A CI pytest Workflow

> Source: evolution assessment 2026-07-08, finding C10 (LOW, ops); re-verified 2026-07-09: no `.github/` in the repo, `python3 -m pytest -q` passed in under a second.
> Target repo: **claude-checkup** plugin. Sized at half a session.

## Overview

### Problem Statement
The repo has no CI at all - no `.github/` directory exists. The test suite runs in under a second but executes only when the dev remembers or at release time via `dev/bin/release`. Every post-release commit lands untested until the next release. The portfolio assessment names this the cheapest reliability win, and the sibling plugins carry the same gap (checkup, strunk, aegis); this PRD closes it for checkup.

### Target Users
The maintainer (and the autopilot pipeline) pushing commits between releases; a red X on the commit replaces silent breakage discovered weeks later.

### Success Metrics
- Every push and pull request to the repo runs the full pytest suite on GitHub Actions.
- The suite runs against the supported Python floor and the newest release (matrix), so a version-specific break is caught where it happens.
- A deliberately broken test on a branch produces a red check (verified once by the user in the hand-off after the batch, see Test Strategy).
- No test is skipped or filtered: the job runs plain `pytest` from the repo root, same as local.

### Non-Goals
- Fixing the shallow `_merge` bug also filed under C10 (`skills/audit-config/scripts/audit_config.py:36-39`, `dict.update` drops global `permissions` when local defines any) - that is a code defect, not CI; it is named here so it is not lost, and belongs in its own fix commit or a follow-up PRD.
- Release automation changes (`dev/bin/release` untouched).
- Coverage gates, badges, linters, or multi-OS matrices - one job kind, kept minimal per the simplicity rule; extend later if a real failure motivates it.
- CI for the sibling plugins (each repo files its own).

## Functional Decomposition

### Capability: Test-on-push
The suite runs without anyone remembering.

#### Feature: pytest workflow
- **Description**: One GitHub Actions workflow running the suite.
- **Inputs**: push and pull_request events on all branches.
- **Outputs**: a green/red check per commit.
- **Behavior**: checkout -> setup-python (matrix: 3.10 and 3.14) -> `pip install pytest` -> `pytest`. The suite is stdlib-only (PyYAML is imported only by the untested `validate_skill.py`, so it is not needed until PRD 00008 adds its tests - that PRD updates the install line if it keeps the dependency).

## Structural Decomposition

### Repository Structure (claude-checkup repo)

```
.github/
└── workflows/
    └── test.yml    # NEW - checkout, setup-python {3.10, 3.14}, pip install pytest, pytest
```

### Module: test workflow
- **Maps to capability**: Test-on-push.
- **Responsibility**: Run the whole suite exactly as a developer would, on every push/PR.
- **Exports**: commit status checks.

## Dependency Graph

### Foundation Layer (Phase 0)
- **workflow file**: No dependencies.

## Implementation Phases

### Phase 0: Author the workflow
**Goal**: The workflow exists and is correct by inspection.

**Tasks**:
- [ ] Write `.github/workflows/test.yml`: `on: [push, pull_request]`, matrix `python-version: ["3.10", "3.14"]`, steps checkout -> setup-python -> `pip install pytest` -> `pytest` (no deps). Acceptance: the workflow YAML parses and its steps contain `pytest`: `uv run --with pyyaml python -c "import yaml,sys; w=yaml.safe_load(open('.github/workflows/test.yml')); sys.exit(0 if any('pytest' in s.get('run', '') for j in w['jobs'].values() for s in j['steps']) else 1)"` exits 0; action majors are pinned (`actions/checkout@v6`, `actions/setup-python@v6`) to match the portfolio convention.

**Exit Criteria**: The Phase 0 Acceptance command exits 0.

## Test Strategy

### Critical Scenarios (the workflow is the test)
- **Green path**: current master -> both matrix jobs pass: all tests pass, none skipped.
- **Red path**: a branch with one failing assertion -> both jobs fail, check is red.
- **Version drift**: a 3.14-only or floor-only breakage fails exactly one matrix leg, proving the matrix earns its keep.

**Hand-off after the batch** (steps for the user, not tasks; the batch cannot push or watch GitHub Actions):

1. Push master: `git push origin master`.
2. Watch the run: `gh run watch` and select the newest `test.yml` run. Expected: both matrix jobs pass, and no test is skipped in either log.
3. If the 3.10 job fails on a language-floor issue, raise the matrix floor in `.github/workflows/test.yml`, add a CHANGELOG note, and push again.
4. Create a branch: `git switch -c feature/ci-red-check`.
5. Break one assertion in any test file, commit it, and push: `git push -u origin feature/ci-red-check`.
6. Watch that run: `gh run watch`. Expected: both matrix jobs fail and the check is red.
7. Go back to master: `git switch master`.
8. Delete the branch on the remote: `git push origin --delete feature/ci-red-check`.
9. Delete the local branch: `git branch -D feature/ci-red-check`.

## Risks

- **Floor guess wrong**: the repo has no declared Python floor; 3.10 is the portfolio convention but unproven for this code. Mitigation: the hand-off step 3 allows raising the floor in the workflow and mandates reporting it loud, not silently.
- **Dependency drift**: PRD 00008 may add or remove PyYAML for `validate_skill.py` tests. Mitigation: the install line lives in one place; 00008's scope includes updating it.
- **Untracked-dir surprise**: `.github/` is currently absent entirely; releases zip the repo. Mitigation: confirm `dev/bin/release` packaging ignores `.github/` or tolerates it (read-only check during Phase 0).
