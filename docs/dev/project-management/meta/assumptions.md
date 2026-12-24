## 1: Close the permission classifier's fail-open default

- `check_permissions` sets `Finding.line` to the allow entry's line, for bare names too; each graded entry yields one finding, each LOW entry none.
- With an empty allow list and a non-empty deny list, `check_permissions` returns `[]`.
- INFO reason and fix are checked on `classify_permission` only.
- `Bash(rmdir:*)`, `Bash(ddrescue:*)`, `Bash(shredder:*)` are not destructive.
- A trailing-newline entry only has to be not LOW.

## 2: Refresh KNOWN_KEYS and grade unknown settings keys INFO

- For an overlay, `{label}` is the first element of its tuple.
- A finding exposes the fix text as `Finding.fix`.
- `fastModes`, `statusline`, `autoMod`, `typo_key`, `bogus_*` are not real settings keys; key matching is exact and case-sensitive.
- The CHANGELOG bullet wording is the implementor's.
