## 1: audit_prefix.py core

- Without --project, the project is the config dir; history key is the absolute path (abspath, symlinks not resolved).
- Missing usage keys count as 0 when at least one is present; missing settings.json means 0 plugins.
- Creep percent is rounded, so growth just over 10% can print "+10%".
- Hidden directories under skills/ count as skills; text output is default, --json-only prints JSON.

## 2: live probe

- The probe's transcript is the newest new .jsonl in the project dir; a concurrent session creating one there could be picked instead.
- Reviewer LOW, left open: ProbeError omits claude's stderr; the child inherits stdin.
