---
head_sha: 4249d5ab1ba037415ac5dab7689fa5b72eb3ac89
reviewers: fanout, blake, eve, bob
---

## Fanout

**00029-fix-tombstone-candidates-in-nested-commands-v1-c1**
No issues found. Rules R1-R13 pass (no R5 in this rubric).

## Blake

**00029-fix-tombstone-candidates-in-nested-commands-v1-c1**
LOW: a path with spaces glued to a short option is still not a candidate (pre-existing, outside this fix). B1-B19 pass.

## Eve

**00029-fix-tombstone-candidates-in-nested-commands-v1-c1**
MEDIUM: the exec form (`bash` with args) changed from green to HIGH and no test pins it.
KNOWN, out of scope: unwrapped `grep -f"/gone/pidash"` still reports green; quoted values with spaces glued to a short option are missed; `"/gone/pidash"-v2/run.sh` inside `bash -c` with an operator now gives a false HIGH (accepted under PRD Risks); the no-operator case passes on old code (PRD control case); dist/ is rebuilt at release; the 00015 design doc still names the removed flag.
D1-D5 pass.

## Bob

**00029-fix-tombstone-candidates-in-nested-commands-v1-c1**
MEDIUM (KNOWN): the case without `; true` passes before the fix; the PRD requires it.
Four LOW "cannot statically verify" notes. R2, R4, R6, R13 fail as static-only; the suite runs and the other lenses cover them.
The first run reviewed nothing (sandbox denied reads); this is the retry with the diff inlined.

Gemini did not report: copilot rejects model gemini-3.8-flash (retried once).

Verdict: converged
Tests: 2834 passed, 0 failed, 0 skipped (fast-track batch suite)
codex_rung_guard: not fired
