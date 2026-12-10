# Exclude Dev Files From The Plugin Payload

> Source: PRD 00018 requirement R9, split out 2026-12-10 (backlog review decision walk). Evidence: the installed cache of version 0.2.2 holds `dev/`, `conftest.py` and every test suite (verified 2026-12-10).
> Target repo: **claude-checkup** plugin; one hand-off step in buvis/claude-plugins.

## Overview

### Problem Statement

The central buvis marketplace installs claude-checkup as a url source: a clone of the whole repo. Every install therefore carries `dev/`, the root and per-skill `conftest.py` files, `lib/tests/`, every `test_*.py` and any `__pycache__/` left in a working tree. None of it runs for the user, and test files beside the scripts make the skill dirs noisy for the audits that read them. The shared release flow (`claude-plugins/scripts/release-plugin`) already runs an optional `dev/bin/release-build` after the version bump and before its `git add -A` commit; this repo does not use it.

### Target Users

Everyone who installs the plugin; the maintainer cutting releases.

### Success Metrics

- The release commit holds `dist/claude-checkup/`, a payload with no test, conftest, cache or dev file.
- Every SKILL.md, script, `lib/` module and `reference/` file the skills use is in the payload, and a shipped script runs from it.
- The self-ref marketplace installs from the payload dir.

### Non-Goals

- Changing how tests run in the repo (`dev/bin/release-checks` is unchanged).
- Editing the central marketplace from this repo (hand-off step below).

## Functional Decomposition

### Capability: Payload build

#### Feature: Payload builder
- **Description**: `dev/bin/build-payload` (stdlib Python) copies the shipped files into a clean dir.
- **Inputs**: the repo root; `--out DIR` (default `dist/claude-checkup`).
- **Outputs**: the out dir, holding `.claude-plugin/plugin.json`, `lib/`, `reference/`, `skills/`, `README.md`, `LICENSE`, `CHANGELOG.md`.
- **Behavior**: delete the out dir first, so hand edits never survive; skip `__pycache__/`, `*.pyc`, every `conftest.py`, every `test_*.py` and `lib/tests/`; copy nothing else from the root (no `dev/`, `docs/`, `.herdr/`, `.gitignore`, self-ref `marketplace.json`); keep file modes.

#### Feature: Release hook
- **Description**: `dev/bin/release-build` runs the builder, so `release-plugin` puts the fresh payload into the release commit.
- **Inputs**: none (CWD is the repo root, as `release-plugin` sets it).
- **Outputs**: an updated `dist/claude-checkup/` after the version bump, so the payload's `plugin.json` carries the new version.

#### Feature: Install from the payload
- **Description**: the self-ref `.claude-plugin/marketplace.json` source becomes `./dist/claude-checkup`.
- **Behavior**: the central marketplace switches in the hand-off below.

## Structural Decomposition

### Repository Structure

```
.claude-plugin/
└── marketplace.json          # source: ./dist/claude-checkup
dev/
├── bin/
│   ├── build-payload         # NEW: stdlib payload builder
│   └── release-build         # NEW: runs build-payload
└── tests/
    └── test_build_payload.py # NEW
```

### Module: build-payload
- **Maps to capability**: Payload build
- **Responsibility**: produce the payload dir from the repo
- **Exports**: CLI `--out DIR`

## Dependency Graph

### Foundation Layer (Phase 0)
No dependencies.

- **build-payload** and its test.

### Core Layer (Phase 1)
- **release hook and self-ref source**: Depends on [build-payload].

## Implementation Phases

### Phase 0: Builder
**Goal**: A clean payload can be built and run.

**Tasks**:
- [ ] Payload builder `dev/bin/build-payload` with `dev/tests/test_build_payload.py` (no deps). Acceptance: the test runs the builder with `--out` in a tmp dir and asserts that no path in the output is named `conftest.py`, matches `test_*.py` or `*.pyc`, or sits under `__pycache__/`, `dev/`, `docs/` or `lib/tests/`; that every `SKILL.md`, every non-test `.py` under `skills/` and `lib/`, and `reference/conventions.md` of the repo are present; that a second run over a dir holding a stray file removes it; and that `python3 <out>/skills/audit-context/scripts/audit_context.py --help` exits 0.

**Exit Criteria**: pytest for `test_build_payload.py` green.

### Phase 1: Release wiring
**Goal**: Each release commits a fresh payload, and the self-ref marketplace installs it.

**Tasks**:
- [ ] Add executable `dev/bin/release-build` that runs `dev/bin/build-payload` with no arguments; set the self-ref marketplace source to `./dist/claude-checkup`; run the builder once and commit `dist/claude-checkup/` (depends on: Phase 0). Acceptance: `test -x dev/bin/release-build` exits 0; `jq -r '.plugins[0].source' .claude-plugin/marketplace.json` prints `./dist/claude-checkup`; `git ls-files dist/claude-checkup` lists `dist/claude-checkup/.claude-plugin/plugin.json` and no `test_*.py` file.

**Exit Criteria**: the Phase 1 Acceptance commands pass.

## Test Strategy

### Critical Scenarios
- **Happy path**: build into a tmp dir → Expected: payload complete, no dev or test files.
- **Edge case**: a working tree with `__pycache__/` dirs → Expected: none copied.
- **Error case**: `--out` pointing at an existing dir with stale files → Expected: stale files gone after the build.

**Hand-off after the batch** (steps for the user, not tasks; they change another repo and publish):

1. Release the plugin from this repo: `dev/bin/release`. Expected: the release commit holds `dist/claude-checkup/`.
2. Open `.claude-plugin/marketplace.json` in buvis/claude-plugins.
3. Replace the claude-checkup `source` object with `{"source": "git-subdir", "url": "https://github.com/buvis/claude-checkup.git", "path": "dist/claude-checkup"}`.
4. Commit and push that change.
5. Run `/plugin update claude-checkup@buvis-plugins` in Claude Code.
6. Check the new cache dir. Expected: it holds no `conftest.py` and no `test_*.py`.

## Risks

- **Payload lags master**: `dist/` changes only at release, so an install between releases gets the last release. Mitigation: that is the intended release behavior; the builder deletes and rebuilds, so it never drifts by hand.
- **A script imports a test helper**: the payload would break at run time. Mitigation: the `--help` run in the Phase 0 test, and the test asserts every non-test script is present.
- **Repo size**: `dist/` doubles the shipped files in git history. Mitigation: the payload is a few hundred KB of text.
