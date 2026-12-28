---
design: skip
eligibility: test -f docs/dev/project-management/prds/done/00018-fix-audit-accuracy-and-add-dimensions-v1.md && test -f docs/dev/project-management/prds/done/00038-correct-release-notes-before-release-v1.md
default_model: opus
model_tier_rationale: a changed output contract that the full audit reads, and one listing rule measured from the client
---
# The context audit measures against the wrong window, and it is quiet where two other audits warn

Source: agoge runs of 2026-12-27: findings 1 (high, verified, wendy and walter), 6 (medium, verified, walter), 18 (low, unverified, heidi) of 27 in `docs/dev/project-management/audit-results/agoge-2026-12-27-4.md`; finding 34 (medium, verified, peggy) of 78 in `docs/dev/project-management/audit-results/agoge-2026-12-27.md`; finding 1 (medium, verified, walter and heidi) of 12 in `docs/dev/project-management/audit-results/agoge-2026-12-27-5.md`.

## Problem

The context audit shows how much of the context window is full before the user starts. It takes 200K, or 1M for a model name with `[1m]`. Current models have a window of 400K, so the percentage is twice too high for most users and far too low for `opus[1m]`. A model that is set in the project or in `ANTHROPIC_MODEL` is ignored. This code is not released yet, and the changelog calls it fixed.

The prefix and spend audits warn above 50,000 tokens. The context audit warns only above 30% of the window, so the full audit can show "fine" and "too large" side by side, or even "Setup is clean". The totals stand at the end of a long output, where a reader can lose them: on the author's setup the output has 114 KB.

The listing budget check that PRD 00018 adds to `skills/audit-authoring/scripts/check_authoring.py` uses other rules than the client. It is silent when `skillListingBudgetFraction` is not set, although the client then uses 0.01 and drops descriptions. It multiplies by a fixed 200,000 tokens, counts words, and counts skills that the model never sees. This check is not released yet either.

## Solution

Take the window from the model that the client uses, by the table below, in one shared module. Use it in the context audit. Give the listing check the measured rule of the client, in characters. Say in the output of the context audit where the number came from. Give the three audits one budget constant. Print the totals first.

The table was measured on 2026-12-27 and 2026-12-28 with Claude Code 2.1.358 (`claude -p /context`). "Listing base" is the number of characters that `skillListingBudgetFraction` is a share of:

| Model text | Window | Listing base |
|---|---|---|
| none, `opus`, `sonnet`, `haiku`, `fable`, `opusplan`, `best`, each with or without `[1m]` | 400,000 | 3,000,000 |
| `claude-opus-4-5`, `claude-opus-4-6`, `claude-sonnet-4-5`, `claude-sonnet-4-6`, `claude-haiku-4-5`, also with a date suffix such as `-20251001` | 200,000 | 800,000 |
| the same older ids with `[1m]` | 1,000,000 | 4,000,000 |
| each other `claude-` id, with or without `[1m]` | 400,000 | 3,000,000 |
| any other text (a custom model name) | 1,000,000 | 3,000,000 |

## Requirements

### Must have
- The window follows the table. `opusplan[1m]`, `haiku[1m]`, `fable[1m]`, `best[1m]` and the `[1m]` form of the older ids other than `claude-opus-4-6` and `claude-sonnet-4-6` were not measured and follow their row.
- The model is the first non-empty text of: `ANTHROPIC_MODEL` in the environment; then `env.ANTHROPIC_MODEL` over all settings files in order; then `model` over all settings files in order. The order of the files is `<project>/.claude/settings.local.json`, `<project>/.claude/settings.json`, `<config>/settings.json`. So `env.ANTHROPIC_MODEL` of the last file wins over `model` of the first.
- Without `--context-window`, each of the three files is read, also when an earlier one decides. A file that exists and cannot be used is in `skipped`. With `--context-window`, no settings file is read, as today.
- `--context-window` still wins over all of them.
- The output has these keys in this order: `audit`, `totals`, `window`, `window_source`, `pct_of_window`, `budget`, `over_budget`, `note`, `skipped`, `components`.
- `window_source` is `--context-window`; or `ANTHROPIC_MODEL (<model>)` for the environment; or `<settings path> (<model>)` for `env` and for `model` of a settings file; or `default (no model set)`.
- `budget` is 50,000, and `over_budget` is true when `totals.loaded_overhead` is larger than `budget`.
- One constant holds the 50,000 of the context, prefix and spend audits. The flags `--budget` and `--budget-prefix` keep their behavior.
- The listing limit is `round(fraction x listing base)`. The fraction is `skillListingBudgetFraction` of the global settings file, or 0.01 when the key is not there. The model is that of `ANTHROPIC_MODEL` or the global settings file.
- The listing size is 6,300 characters for the built-in skills, plus for each listed skill the length of its name plus 3, plus the length of its text plus 2 when it has a text. The name is the folder name, for a plugin skill `<plugin>:<folder>`. The text is `description`, then ` - ` and `when_to_use` when both are texts, cut at 1,536 characters.
- A skill is not listed when its header has `disable-model-invocation` with a true value (`true`, `yes`, `on` or `1` in any case) or a `paths` key.
- When at least one skill is listed and the size is larger than the limit, there is one finding: `MEDIUM the skill listing needs <size> characters, its budget is <limit> (estimate)`, with the fix `shorten descriptions, hide a skill with disable-model-invocation: true, or raise skillListingBudgetFraction; /doctor shows the estimate of Claude Code`. The INFO `listing budget not set` is removed.
- The full audit does not say "Setup is clean" when `over_budget` is true or `pct_of_window` is above 30.
- `CHANGELOG.md`: the `[Unreleased]` entry that starts with "**audit-context**: the percentage now uses the window of the model in `settings.json`" is replaced, because it describes the unreleased rule.

### Nice to have
- None.

## Implementation

### Module: window rule
- **Location**: `lib/context_window.py`, `lib/tests/test_context_window.py`
- **Responsibility**: pick the model from the settings in order, and map it to its window
- **Exports**: `model_window(model: str | None) -> int`; `listing_base(model: str | None) -> int`; `configured_model(settings: list[tuple[str, dict]]) -> tuple[str | None, str]`, which reads `ANTHROPIC_MODEL` from `os.environ` itself, takes the settings objects with their paths in reading order, and returns the model and the full text of `window_source`
- New symbols: `model_window`, `listing_base`, `configured_model`, `ANTHROPIC_MODEL`, `env.ANTHROPIC_MODEL`, `opusplan`, `best`, `test_model_window_matches_the_client`, `test_model_is_taken_from_the_first_source_that_sets_it`
- **Risk**: the list of older models gets old; `window_source` shows the reader which rule applied, and the skill lets the session correct it

### Module: context window
- **Location**: `skills/audit-context/scripts/audit_context.py`, `skills/audit-context/scripts/test_audit_context.py`, `skills/audit-context/scripts/test_audit_context_skipped.py`, `skills/audit-context/scripts/conftest.py`, `skills/audit-context/SKILL.md`
- **Responsibility**: read the settings files, print the window with its source, and compare the total with the budget
- **Exports**: `run` gets `project_dir: Path | None = None` as its last parameter (`None` reads no project settings); `main` gets `--project-dir`, default the current folder
- New symbols: `window_source`, `over_budget`, `project_dir`, `test_output_starts_with_the_totals`, `test_over_budget_above_the_shared_limit`
- **Risk**: a reader of the old key order; the keys are read by name

### Module: listing budget
- **Location**: `lib/skill_listing.py`, `lib/tests/test_skill_listing.py`, `skills/audit-authoring/scripts/check_authoring.py`, `skills/audit-authoring/scripts/test_authoring_run.py`
- **Responsibility**: know which skills the client lists, with which text, and how long the list is
- **Exports**: `listed_text(values: dict, too_complex: list[str]) -> str | None` takes the two results of `typed_fields` and returns `None` for a skill that is not listed, and an empty text for a listed skill without a description; `listing_size(skills: list[tuple[str, str]]) -> int` takes names and texts. In `check_authoring.py`, `listing_budget(skills, fraction, model)` replaces the function of PRD 00018 with the same name
- New symbols: `listed_text`, `listing_size`, `skillOverrides`, `SLASH_COMMAND_TOOL_CHAR_BUDGET`, `listing_budget`, `when_to_use`, `test_hidden_skill_has_no_listed_text`, `test_when_to_use_is_part_of_the_text_and_the_text_is_cut`, `test_listing_warning_matches_the_client`
- **Risk**: the client can change its rule or its built-in skills; the finding says "estimate" and names `/doctor`. `skillOverrides`, `SLASH_COMMAND_TOOL_CHAR_BUDGET` and a fraction in a project file are not read

### Module: shared budget
- **Location**: `lib/tokens.py`, `lib/tests/test_tokens.py`, `skills/audit-prefix/scripts/audit_prefix.py`, `skills/audit-spend/scripts/audit_spend.py`
- **Responsibility**: own the one boot budget
- **Exports**: `BOOT_PREFIX_BUDGET`
- New symbols: `BOOT_PREFIX_BUDGET`, `test_prefix_and_spend_use_the_shared_boot_budget`
- **Risk**: none known; the value does not change

### Module: full audit verdict
- **Location**: `skills/audit-claude-config/SKILL.md`, `lib/tests/test_skipped_input_contract.py`, `CHANGELOG.md`
- **Responsibility**: name an overfull context before the clean verdict
- **Exports**: none
- New symbols: `test_step_5_names_an_overfull_context`
- **Risk**: more users see a warning; that is the purpose

### Dependencies
- shared budget: No dependencies (foundation)
- window rule: No dependencies (foundation)
- context window: Depends on [shared budget, window rule]
- listing budget: Depends on [window rule]
- full audit verdict: Depends on [context window]

## Test Strategy

Run a test file with `uv run --with pytest python -m pytest <file> -q`. The tests need no client: the table above is the contract. Existing tests that pin 200,000 or 1,000,000 for a setting change to the value of the table, because the rule changed. Of the tests in `test_authoring_run.py`, those that pin words, tokens or `listing budget not set` are rewritten for the new rule, each for the same case; no other test is removed.

The cases of `test_listing_warning_matches_the_client`, each measured with the client: names of 4 characters, descriptions of 175.

| Skills | Fraction | Model | Size | Limit | Client dropped | Finding |
|---|---|---|---|---|---|---|
| 40 | not set | none | 13,660 | 30,000 | 0 | none |
| 150 | not set | none | 33,900 | 30,000 | 23 | MEDIUM |
| 150 | 0.02 | none | 33,900 | 60,000 | 0 | none |
| 40 | 0.005 | none | 13,660 | 15,000 | 0 | none |
| 40 | not set | `claude-opus-4-5` | 13,660 | 8,000 | 33 | MEDIUM |
| 150 | 0.03 | `claude-opus-4-5` | 33,900 | 24,000 | 57 | MEDIUM |
| 150 | 0.005 | `claude-opus-4-6[1m]` | 33,900 | 20,000 | 79 | MEDIUM |
| 40, all hidden | 0.005 | none | - | 15,000 | none listed | none |

Evidence of the findings, as the runs recorded it:

```text
Report agoge-2026-12-27-4.md, finding 1. **Evidence** (verified, confirmed). One 60,000-word `CLAUDE.md`. No `model` set: Claude Code 2.1.358 shows `95.2k / 400k (24%)`, the audit `200000`, `39.0%`. `opus` and `sonnet`: the same. `opus[1m]`: the client shows 400k (24%), the audit `1000000`, `7.8%`. Only older models agree (`claude-opus-4-6`: 200k in both). `claude-opus-4-6[1m]` in project settings or in `ANTHROPIC_MODEL`: client 1m, audit `200000`. The master repeated all of these except `sonnet` in the client.

Report agoge-2026-12-27-4.md, finding 6. **Evidence** (verified, confirmed). One setup with `opus[1m]` and a start of 120,000 tokens. Context: `loaded_overhead 74758`, `pct_of_window 7.5`, no warning. Prefix and spend: `MEDIUM boot prefix 120000 exceeds budget 50000`.

Report agoge-2026-12-27-4.md, finding 18. **Evidence** (unverified, suspected). Text read, no model session. The script part was run: 80,000 words of rules gave `pct_of_window 52.0`, `skipped []`, rc 0.

Report agoge-2026-12-27.md, finding 34. **Evidence** (verified, confirmed). 500 sessions gave 282,104 bytes, 8,000 gave 4,242,122. Of the latter, 83% is lists of ids. No budget is stated. That a model gets cut text is an inference.

Report agoge-2026-12-27-5.md, finding 1. **Evidence** (verified, confirmed). Skills with a description of 175 characters, the audit against Claude Code 2.1.358 (repeat by the master):

| Skills, budget key | Audit says | Dropped, 200K model | Dropped, 400K model (default) |
|---|---|---|---|
| 40, not set | INFO `listing budget not set` | 33 of 40 | 0 |
| 150, not set | INFO `listing budget not set` | 148 of 150 | 23 of 150 |
| 40, 0.005 | MEDIUM `1716 tokens, budget 1000` | 40 of 40 | 0 |
| 40 hidden from the model, 0.005 | MEDIUM `1716 tokens, budget 1000` | none listed | none listed |

In 48 combinations of walter the warning was missing 20 times and false 2 times. Japanese text counts as almost nothing (the class of D#5). The header field `when_to_use` is part of the client's list, but the check does not count it.
```

## Tasks

### Phase 0: One budget
- [ ] Add `BOOT_PREFIX_BUDGET = 50_000` to `lib/tokens.py`. Set `DEFAULT_BUDGET` in `audit_prefix.py` and `DEFAULT_BUDGET_PREFIX` in `audit_spend.py` from it. Acceptance: `rg "50_000" lib/tokens.py skills/audit-prefix/scripts/audit_prefix.py skills/audit-spend/scripts/audit_spend.py` finds one line, in `lib/tokens.py`; `test_prefix_and_spend_use_the_shared_boot_budget` loads both scripts by file path, so that it also passes alone; and `uv run --with pytest python -m pytest lib/tests/test_tokens.py skills/audit-prefix skills/audit-spend -q` passes.

### Phase 1: Window
- [ ] Add `lib/context_window.py` with `model_window`, `listing_base` and `configured_model`, and one test for each row of the table and each step of the order (depends on: Phase 0). Match an older id on the whole name or on the name followed by `-` and a date. `configured_model` ignores a value that is not a non-empty text. Until the audit imports the module in the next task, `test_payload_ships_no_module_that_only_tests_and_conftest_import` is red; this is expected. Acceptance: `uv run --with pytest python -m pytest lib/tests/test_context_window.py -q` passes.
- [ ] Use both functions in the context audit (depends on: previous task). Read each settings file with `_read_bounded`. Correct the help text of `--context-window`, which names 1000000 and 200000. Delete `ANTHROPIC_MODEL` from the environment in a fixture of `conftest.py` that each test uses. Acceptance: `uv run --with pytest python -m pytest skills/audit-context/scripts/test_audit_context.py -q` passes, and `rg "200_000\b|1_000_000" skills/audit-context/scripts/audit_context.py` finds nothing.
- [ ] Print the keys in the new order, with `window_source`, `budget` and `over_budget` (depends on: previous task). Acceptance: `uv run --with pytest python -m pytest skills/audit-context -q` passes.
- [ ] Add `lib/skill_listing.py` with its two tests, and use it in `check_authoring.py` (depends on: the first task of this phase). `_descriptions` returns name and text of each listed skill, and still counts the headers that it cannot read. In `test_authoring_run.py`, delete `ANTHROPIC_MODEL` from the environment in a fixture that each test uses, add `test_listing_warning_matches_the_client`, and rewrite the budget tests as said above. A case that wants a finding uses a fraction so small that the limit is below 6,300, such as 0.0001. Acceptance: `uv run --with pytest python -m pytest skills/audit-authoring lib/tests/test_skill_listing.py -q` passes, and `rg "200000|prose_tokens|listing budget not set" skills/audit-authoring` finds nothing.

### Phase 2: Texts
- [ ] Update `skills/audit-context/SKILL.md` (depends on: Phase 1). Step 2: replace the text from "The window follows" to "do not pass it by default."; say that the window follows the model that the client uses, and "If this session states its own context window, pass it with `--context-window <tokens>`". List the new keys. Step 3: name `window_source`, and warn when `pct_of_window` is above 30 or `over_budget` is true. A skipped settings file means that the window can be wrong; say that instead of "an assumed 200000". Acceptance: `rg "200000|1000000" skills/audit-context/SKILL.md` finds nothing, and `rg -c "window_source|over_budget" skills/audit-context/SKILL.md` prints 2 or more.
- [ ] Add to Step 5 of `skills/audit-claude-config/SKILL.md`, above the FAIL line: "If `audit-context` `over_budget` is true or its `pct_of_window` is above 30: say that the context overhead is over its limit, and give `totals.loaded_overhead`, `budget` and `pct_of_window`." (depends on: Phase 1). Acceptance: `uv run --with pytest python -m pytest lib/tests/test_skipped_input_contract.py -q` passes with `test_step_5_names_an_overfull_context`.
- [ ] Replace the changelog entry with: "- **audit-context**: the percentage now uses the window of the model that you use (400K for current models, 200K or 1M for older ones), taken from `ANTHROPIC_MODEL`, the project settings or your settings, instead of always 200K; the report says where the window came from, and `--context-window` still overrides it." Add under Fixed: "- **audit-context**: a start above 50,000 tokens is now a warning, as in audit-prefix and audit-spend, and the full audit no longer says "Setup is clean" then." In the Added entry of audit-authoring that names `skillListingBudgetFraction`, replace "including skill descriptions that exceed your `skillListingBudgetFraction`" with "including a skill listing that is longer than its budget in Claude Code (`skillListingBudgetFraction`, 1% of the context window when it is not set)". Acceptance: `rg -c "400K for current models|a start above 50,000 tokens|a skill listing that is longer than its budget" CHANGELOG.md` prints 3, and `rg "else 200K\)" CHANGELOG.md` finds nothing.

## Success Criteria

- The checks of all tasks pass, and `dev/bin/release-checks` passes.
