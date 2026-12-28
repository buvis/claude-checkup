## 1: Add shared BOOT_PREFIX_BUDGET and use it in prefix and spend audits
- The scripts read `BOOT_PREFIX_BUDGET` from `tokens` at import time (`from tokens import ...`, because both use `tokens` as a local name).
- The context audit gets the constant in task 4, not here.
- `DEFAULT_BUDGET` and `DEFAULT_BUDGET_PREFIX` stay as aliases of the shared value.
- A first-turn median of budget + 1 counts as above the budget.

## 2: Add lib/context_window.py window rule
- An older id with date and `[1m]` follows the older `[1m]` row; a non-date suffix makes it an "other claude- id".
- Only the exact lowercase `[1m]` suffix is recognized; the date is any eight digits.
- A whitespace-only model text counts as set; an `env` that is not a dict is ignored.
- `settings` contents are dicts (the caller passes only readable JSON objects).

## 5: Use the client rule in the listing budget check
- A skill with an unreadable header or description is left out of the listing size.
- The listed name is the folder name, not the frontmatter `name`.
- A `when_to_use` or `disable-model-invocation` value that is too complex to read is treated as absent.
- The limit is rounded with `round()`; an exact .5 is not tested.

## 4: Print totals first with window_source, budget and over_budget
- `run(window=...)` from Python reports `window_source` as `--context-window`, also for window 0.
- User commands need no budget case: the context audit does not scan them.

## 3: Use the window rule in the context audit
- The "no 200_000 / 1_000_000" criterion means window sizes; the byte limit `MAX_TRANSCRIPT_BYTES = 200_000_000` stays.
- Run from the parent of the config folder, the same settings.json is read twice; its bytes count twice toward the read budget (no special case).
