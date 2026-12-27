## 1: Merge branch feature/payload-release-wiring into master

- The PRD's merge command ran in the main session. No implementor was dispatched, because the task writes no file by hand.
- The per-task review read the diff without `dist/claude-checkup/`. A fresh build of the payload is identical to the committed tree (`diff -r`).
- Pat LOW, left open: the new tests spell out `dist/claude-checkup` in five places instead of one constant.
