## 1: Read Bash permission usage from the warden audit log

- Every logged row with a string `cmd` clears a grant, including `ask`, `deny` and rows with no decision.
- The telemetry-absent count includes non-Bash entries; with no live log only that one INFO appears.
- A single allow date renders as "between X and X".
- A grant matches when the logged word equals the grant word or matches it with `fnmatchcase`.
- A line raising `RecursionError` is skipped; no test covers it.

## 2: Merge deny lists across settings levels for the no-deny-list check

- A deny list inside an unparseable settings file does not count as defined.
- The project-versus-global "which global denies" CRITICAL is a separate finding and stays unchanged.
