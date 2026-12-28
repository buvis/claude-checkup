# Backlog review - claude-checkup - 2026-12-28

Verdict: GO (0 Blocking open). All 13 new PRDs (00038 to 00050) are READY.

Scope: the 13 PRDs written from the product checks of 2026-12-27. PRD 00018 is also in `prds/backlog/` on master, but it is finished on its branch and was not reviewed or edited. PRD 00017 (`prds/hold/`, repaired in another worktree) was not edited; it shares no file with the 13 PRDs.

How the review ran: lens D (grounding) went to separate reviewers, who read the code and tried the riskier edits in scratch copies. Lenses A, B, C, E, F, G and H ran in the main session. No lens was skipped. PRD 00050 was written after those reviewers ended, so only the main session checked it; its rules come from a measured run of the client.

## Map

Each PRD uses the minimal template. Each waits for 00018 and for each earlier new PRD that changes one of its files, by its `eligibility:` line. A shared `CHANGELOG.md` alone makes no wait, because each PRD finds its lines by their text.

| # | PRD | template | lines | subsystems | depends on | verdict |
|---|---|---|---|---|---|---|
| 00038 | correct-release-notes-before-release | minimal | 149 | changelog, README, listing, four audit texts, one test | 00018 | READY |
| 00039 | use-real-window-and-one-budget | minimal | 156 | context window, listing budget, shared budget | 00018, 00038 | READY |
| 00040 | count-files-claude-code-loads | minimal | 133 | context audit, `lib/plugins.py`, `lib/tokens.py` | 00018, 00038, 00039 | READY |
| 00041 | share-one-hook-command-reader | minimal | 124 | hook reader, config audit, references audit | 00018, 00038 | READY |
| 00042 | mask-secrets-in-audit-output | minimal | 121 | token shapes, seven audits | 00018, 00038, 00039, 00041 | READY |
| 00043 | offer-safe-plugin-cleanup | minimal | 107 | plugin reader, filesystem audit, five callers | 00018, 00038 to 00042 | READY |
| 00044 | scan-more-places-for-secrets | minimal | 75 | config audit | 00018, 00041 to 00043 | READY |
| 00045 | grade-open-permissions | minimal | 79 | config audit | 00018, 00041 to 00044 | READY |
| 00046 | fix-session-audit-counts-and-size | minimal | 71 | session audit | 00018, 00042, 00043 | READY |
| 00047 | fix-skill-validator-links-and-errors | minimal | 110 | skill validator, header reader | 00018, 00038, 00040 | READY |
| 00048 | write-report-files-safely | minimal | 79 | spend and frictions audits | 00018, 00038, 00039, 00042 | READY |
| 00049 | remove-advice-false-on-ordinary-setups | minimal | 128 | spend, native-parity and config audits | 00018, 00039, 00041 to 00045, 00048 | READY |
| 00050 | count-only-offered-plugin-skills | minimal | 101 | plugin reader, authoring, context and session audits | 00018, 00038 to 00040, 00042, 00043, 00046, 00047 | READY |

## Findings

All are closed by an edit of the PRD, apart from the last Non-blocking one, which needs none. None was waived.

### Blocking
- [00039] D: the listing check of PRD 00018 uses other rules than the client -> fails as: wrong-TDD lock-in. Fix: the measured rule, with a table of eight measured cases.
- [00039] D: the order of the model sources read two ways -> fails as: wrong-TDD lock-in. Fix: one exact order.
- [00040] D: labels, kinds and order of the components were open -> fails as: wrong-TDD lock-in. Fix: a table, an exact import rule and an exact function contract.
- [00041] D: "sure" and "not sure" about a script had no rule, and unknown launchers were not named -> fails as: wrong-TDD lock-in. Fix: the reader is sure when it gives no reason.
- [00041] D: the shared reader would skip hooks in `dev/local` for the config audit too -> fails as: wrong-TDD lock-in. Fix: the parameter `skip_excluded`.
- [00041] D: the shared reader takes text behind a path into the path, so a second audit would print a password of a hook -> fails as: goal reversal. Fix: an exact cut pattern, tried against the 349 tests of the references audit.
- [00043] D: a plugin whose folder name the client cleaned would be called orphaned and offered for cleanup -> fails as: wrong-TDD lock-in. Fix: compare cleaned names, and offer nothing when a record has no folder.
- [00043] D: the references audit would report each unreadable plugin file twice -> fails as: rework thrash. Fix: it ignores problems with a `plugin:` label.
- [00045] D: the rule for `/**` was wrong: in a permission rule one leading `/` is relative to the settings file -> fails as: wrong-TDD lock-in. Fix: only `//**` is the whole disk.
- [00045] D: the splitter lost line breaks and text after `#` -> fails as: wrong-TDD lock-in. Fix: exact splitter settings and more cases.
- [00049] D: with a limit of 20 sessions the spend rule still fires on ordinary windows of 20 to 25 -> fails as: goal reversal. Fix: 40.
- [00041, 00043, 00044, 00045, 00046, 00047, 00048, 00049] D: existing tests that must change were not named, or their files were not in `Location` -> fails as: stall. Fix: each test and file is named.
- [00038, 00040, 00048] D: acceptance commands gave another count, or a check that is red for a while was not announced -> fails as: rework thrash. Fix: counts taken from a scratch copy, and a note at the check.
- [00050] D: one symbol was not declared -> fails as: stall. Fix: declared.

### Non-blocking
- [00042] D: GitHub `ghs_` tokens in the new form, GitLab tokens with a dot and Bearer tokens were matched in part. Fix: patterns.
- [00044] D: `url` and `headers` had no type rule. Fix: malformed, as the other fields.
- [00046] D: a rejected command lost its text. Fix: keep it.
- [00047] D: which line is reported when several are faulty was open. Fix: the first in the file.
- [00047] D: a whole number as `effort` would stay an error, but the client accepts it. Fix: accepted.
- [00048] D: a pipe at the report path would block the audit. Fix: refused.
- [00038] C: `dist/` holds the same private notes. Fix: out of scope and said so, because the release builds it.
- [00038 to 00050] A: the paths in `prds/done/` of the `eligibility:` lines, and `audit-results/agoge-2026-12-27-5.md`, do not resolve on master today. No fix: the first are the wait itself; the second arrives with the merge of PRD 00018, which each PRD waits for.

### Questions
- None open.

## Reshapes
- New PRD 00050: findings 3 and 6 of `agoge-2026-12-27-5.md` share one root (which plugin skills count) and fit no open PRD without mixing concerns.
- No merge and no split: the longest PRD has 156 lines, and each has one subject.

## Gaps
- The marketplace switch of PRD 00021 needs a change in the repository `buvis/claude-plugins`. It is a step of `plans/next-master.md`, because a PRD here cannot change that repository.
- Rejected findings have no PRD. They are in the Minutes of the reports, each with a reason.

## End state after this batch

One reader for hook commands, one for plugins, one list of token shapes, one budget and one writer for reports, all in `lib/`. The context number follows the client instead of a guess. The filesystem audit offers no delete, and known token shapes are masked. The changelog describes what a user of 0.2.2 meets. Still open: rare spellings that the texts now name as not checked, and rules of the client that can change (the modules name the client version that was checked).

## Frontmatter tuning

| PRD | suggestion | why |
|---|---|---|
| 00040, 00041, 00043 | keep `design: run` | new contracts that later PRDs use |
| the others | keep `design: skip` | the PRD holds the exact contract |

## Decisions applied

All choices were made by the reviewer; the user delegated them. The other options are in brackets.

- [00038] Limit the text checks to `skills/`, `lib/` and `reference/`, because the release builds `dist/`. [Build `dist/` in the PRD; leave the old notes]
- [00038] State the limits of the check script in its texts, because the unread forms are rare. [Read more path forms; drop the finding]
- [00039] Use the measured listing rule, in characters, because all measured cases matched it. [Keep the word rule and set the default; remove the check]
- [00040] The first settings file that names a plugin decides, and a plugin that no file names is off, as measured. [Count every installed plugin]
- [00041] Cut the text behind a path in the reader, because two audits print it. [Mask only in the output; accept the leak]
- [00041] A missing script behind a command that was not fully read is INFO, because the reader can be wrong. [CRITICAL as today; no finding]
- [00042] Mask when a text is read, so that a cut or lowercased token cannot pass. [Mask only at the output]
- [00043] Offer nothing for a plugin when one of its records has no folder, because the live folder is then not known. [Offer the folders that no record names]
- [00043] A link gives one INFO line and no offer, because real work can be behind it. [Say nothing; follow the link]
- [00044] Scan a file once when two names reach it, so that no finding is double. [Scan it for each name]
- [00045] Leave `/**` at its grade of today and raise only `//**`, as the documentation defines them. [Raise both; raise neither]
- [00045] Drop only the wrong items of a list, so that the rest is audited. [Drop the whole list; stop the audit]
- [00046] Print counts and at most five examples, because 1.1 of 1.6 MB is ids. [Print all; print none]
- [00047] An unknown header field is a warning, because the client ignores it. [Keep the error with a longer list; ask the client]
- [00048] A failed write gives a note and exit code 0, because the result is good. [Exit code 1 after the output]
- [00049] The share rule starts at 40 sessions, so that 5% is twice the average. [20; another percentage; remove the rule]
- [00049] In the home folder the settings are read once, because the advice empties the file. [Name the file in the finding; warn only]
- [00050] Follow the offered skills of the install record, because the client does. [Read the marketplace files; keep the folder rule]
- [all] Name each test that changes, and list its file, because a missing file stalled PRD 00018. [Leave it to the planner]
- [all] A shared `CHANGELOG.md` alone makes no wait, because the lines are found by text. [Run all PRDs in one chain]

Checks after the edits: `ground_prd.py` against the PRD 00018 branch gives 0 blocking rows for all 13 PRDs. In these PRDs, `check_links.py` gives only the rows named under Non-blocking. The ten changelog edits of PRD 00038 were applied to a scratch copy of the changelog, and the counts of the PRD matched. Not run by this review: the whole test suite. No product file changed.
