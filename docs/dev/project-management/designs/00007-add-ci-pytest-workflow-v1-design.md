# Design: Add A CI pytest Workflow

## Architecture fit

Repo infrastructure only. No runtime code, `lib/` or skill changes. The workflow
runs the suite from the repo root, which is what the root `conftest.py` and the
per-skill `conftest.py` files need to put `lib/` on `sys.path`.

## Module placement

- New: `.github/workflows/test.yml` (the only file).
- No edits. `CHANGELOG.md` is untouched: an `ops` commit needs no entry.

## Interfaces & contracts

`.github/workflows/test.yml`, complete content:

```yaml
name: test
on: [push, pull_request]
permissions:
  contents: read
jobs:
  pytest:
    runs-on: ubuntu-latest
    strategy:
      fail-fast: false
      matrix:
        python-version: ["3.10", "3.14"]
    steps:
      - uses: actions/checkout@v6
      - uses: actions/setup-python@v6
        with:
          python-version: ${{ matrix.python-version }}
      - run: pip install pytest
      - run: pytest
```

- Version strings are quoted: unquoted `3.10` parses as the number 3.1.
- `fail-fast: false` is required. The default cancels the other leg on the first
  failure, so a version-specific break could not be told from a general one.
- `permissions: contents: read`: the job only reads the checkout.
- Plain `pytest`, no `-k`, `-m`, `--ignore` or `--deselect`.
- Commit type: `ops`.

## Data flow

push or pull_request -> two matrix jobs -> checkout, Python setup, install
pytest, run pytest -> pytest exit code -> green or red check on the commit.

## Reuse inventory

- `dev/bin/release-checks` already runs `uv run --with pytest python -m pytest . -q`.
  CI does not call it: the PRD requires plain `pip install pytest` and `pytest`,
  and the script would add a `uv` install step. Same suite, same root.
- Existing CI: nothing found, searched with `rg --files --hidden` (no `.github/`).
- Packaging: `dev/bin/release` execs `../claude-plugins/scripts/release-plugin`,
  which has no zip or archive step and no `.github` reference. A tracked
  `.github/` does not affect releases. `.gitignore` does not exclude it.

## Alternatives considered

1. Smallest diff: one job, one Python version, no matrix. Rejected: the PRD
   requires floor plus newest.
2. Chosen: one matrix job, two versions. The extra lines buy detection of
   version-specific breaks.
3. Call `dev/bin/release-checks` through `astral-sh/setup-uv`. Rejected: adds a
   third-party action for a stdlib-only suite, against the PRD behavior.

## Risks & edge cases

- Linux is not proven. Local runs (macOS): 435 passed, 0 skipped on Python 3.10
  and 3.14. The first GitHub run (PRD hand-off step 2) is the Linux proof.
- `pytest` is unpinned, so a new pytest major can turn the check red without a
  code change. Accepted: the failure is loud and local runs are unpinned too.
- `on: [push, pull_request]` runs a same-repo PR branch twice. Accepted: the PRD
  names both events and the suite takes about a second.
- Likely next changes: PRD 00008 extends the install line if it keeps PyYAML;
  later PRDs add tests, which need no workflow change; the floor may be raised by
  editing the matrix. Nothing here boxes these in.
- Rollback: revert or delete the one file.
- Owner: the repo maintainer. Observability: the commit check status.

## Test strategy outline

- The PRD Phase 0 acceptance command (YAML parses, a step runs `pytest`) exits 0.
- `uv run --no-project --python 3.10 --with pytest pytest` and the same for 3.14
  pass from the repo root with no skips.
- No unit test for the workflow file: the workflow is the test.
- Green path, red path and Linux behavior need a push; they stay in the PRD's
  after-batch hand-off.

## Review log

- non-blocker (d1): no `timeout-minutes` on the job; the GitHub default cap applies.
- non-blocker (d1): tag pushes also run the workflow; harmless, matches "push".
- non-blocker (d1, d2): the PRD acceptance command also matches `pip install pytest`, so it passes without a test step. Verify too that one step has `run` exactly `pytest`.
- non-blocker (d2): the after-batch hand-off does not prove that a version-specific failure fails only one leg.
- non-blocker (d2): zero skips is proven on macOS only; check both Linux run summaries.
dispatch 1 (claude): cardinal-sin 0, blocker 0, non-blocker 3, question 0
dispatch 2 (codex): cardinal-sin 0, blocker 0, non-blocker 3, question 0
