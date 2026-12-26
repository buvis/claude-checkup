# Assumptions (PRD 00021-exclude-dev-files-from-plugin-payload-v1)

## 1: payload builder (dev/bin/build-payload)

- Orchestrator: the design's marker-guarded clean replaces the PRD's "delete the out dir first": only an empty dir or an earlier build is ever deleted.
- Tess: `<path>` in a `bad source` message is repo-relative. For an unreadable source subtree the `<why>` text is free (the OS error).
- Tess: a build that fails part way exits non-zero; no exact code is pinned.
- Ivan: `--out ""` means the current directory and goes through the normal delete guard. No test covers it.
- Task 2 (release wiring) is not on master: see the resume note in the PRD.
- Backend: the local model wrote the first version; Claude Sonnet fixed the one medium review finding (unreadable out dir or marker) and four low ones.
