# Add A CI pytest Workflow

> Source: evolution assessment 2026-07-08, finding C10 (LOW, ops); re-verified 2026-07-09: no `.github/` in the repo, `python3 -m pytest -q` -> `107 passed in 0.08s`.
> Target repo: **claude-checkup** plugin. Sized at half a session.

## Overview

### Problem Statement
The repo has no CI at all - no `.github/` directory exists. The 107-test suite runs in 0.08s but executes only when the dev remembers or at release time via `dev/bin/release`. Every post-release commit lands untested until the next release. The portfolio assessment names this the cheapest reliability win, and the sibling plugins carry the same gap (checkup, strunk, aegis); this PRD closes it for checkup.

### Target Users
The maintainer (and the autopilot pipeline) pushing commits between releases; a red X on the commit replaces silent breakage discovered weeks later.

### Success Metrics
- Every push and pull request to the repo runs the full pytest suite on GitHub Actions.
- The suite runs against the supported Python floor and the newest release (matrix), so a version-specific break is caught where it happens.
- A deliberately broken test on a branch produces a red check (verified once during rollout).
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

### Core Layer (Phase 1)
- **proof of function**: Depends on [workflow file]; verify green and red behavior on the live repo.

## Implementation Phases

### Phase 0: Author the workflow
**Goal**: The workflow exists and is correct by inspection.

**Tasks**:
- [ ] Write `.github/workflows/test.yml`: `on: [push, pull_request]`, matrix `python-version: ["3.10", "3.14"]`, steps checkout -> setup-python -> `pip install pytest` -> `pytest` (no deps). Acceptance: YAML is valid (actionlint or `python -c "import yaml,sys;yaml.safe_load(open('.github/workflows/test.yml'))"` locally); pin action majors (`actions/checkout@v6`, `actions/setup-python@v6`) matching the portfolio convention.

**Exit Criteria**: Workflow file merged to master.

### Phase 1: Prove it
**Goal**: Green means green, red means red.

**Tasks**:
- [ ] Push and watch the first run complete green on both matrix legs (depends on: Phase 0). Acceptance: two green jobs on the master commit. If 3.10 fails on a legitimate language-floor issue, raise the matrix floor in the workflow with a CHANGELOG note rather than patching code in this PRD - and report the finding.
- [ ] On a throwaway branch, break one assertion, push, observe the red check, then delete the branch (depends on: first green run). Acceptance: the red run is linked in the PRD completion notes; branch cleaned up.

**Exit Criteria**: One green master run + one demonstrated red branch run; no skipped tests in either log.

## Test Strategy

### Critical Scenarios (the workflow is the test)
- **Green path**: current master -> both matrix jobs pass: all tests pass, none skipped.
- **Red path**: a branch with one failing assertion -> both jobs fail, check is red.
- **Version drift**: a 3.14-only or floor-only breakage fails exactly one matrix leg, proving the matrix earns its keep.

## Risks

- **Floor guess wrong**: the repo has no declared Python floor; 3.10 is the portfolio convention but unproven for this code. Mitigation: Phase 1 explicitly allows raising the floor in the workflow and mandates reporting it loud, not silently.
- **Dependency drift**: PRD 00008 may add or remove PyYAML for `validate_skill.py` tests. Mitigation: the install line lives in one place; 00008's scope includes updating it.
- **Untracked-dir surprise**: `.github/` is currently absent entirely; releases zip the repo. Mitigation: confirm `dev/bin/release` packaging ignores `.github/` or tolerates it (read-only check during Phase 0).
