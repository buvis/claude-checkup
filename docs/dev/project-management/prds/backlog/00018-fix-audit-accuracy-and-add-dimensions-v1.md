---
eligibility: test -f docs/dev/project-management/prds/done/00033-close-frontmatter-confinement-gaps-v1.md
---

# Fix Audit-Authoring Accuracy And Add Its Missing Checks

> **Renumbered 2026-08-18, was `00001`.** This file collided with
> `00001-add-safe-delete-remediation-to-claude-checkup-v1.md` (created 2026-06-19, the original
> holder of the number); this one was written on 2026-07-19 by the authoring audit and took a
> number that was already taken. Historical artifacts that cite the old number keep it -
> `~/.claude/docs/dev/project-management/audit-results/2026-08-02.md` is the one reference and was deliberately
> not rewritten.
> Rewritten 2026-12-10 (backlog review decision walk) on the standard template. Kept: R1, R2 (audit-authoring
> Discover lines), R4, R7, R8a, R8b, R8d. Moved: R2's audit-mcp-health line 46 to PRD 00005; R8c to PRD 00020;
> R9 (packaging) to PRD 00021. Dropped: R3 (duplicates PRD 00005), R5 (reversed shipped work), R6 (PRD 00008
> owns `validate_skill.py` and keeps it stdlib-only; no re-vendor, no vendor-sync check).
> Evidence: `~/.claude/docs/dev/project-management/audit-results/2026-07-19-authoring-efficiency-audit.md` (F4 section).

## Overview

### Problem Statement

The 2026-07-19 authoring audit, run with this plugin, hit its own defects in the first minutes, and it had to find by hand defect classes the plugin should catch:

- **R1 Reference path**: 13 citations of `reference/conventions.md` in five SKILL.md files (audit-authoring, audit-claude-config, audit-config, audit-context, audit-filesystem) resolve against the working directory, so every Read of them fails. The file lives at the plugin root, outside each skill dir.
- **R2 Dead tool**: `skills/audit-authoring/SKILL.md:25-26` discovers skills with the native `Glob` tool, which this build does not register.
- **R4 Noisy heuristic**: the model-run structural hygiene check (lines 58-62) flags every non-executable file under `scripts/` (about 60 false positives, about 0 true ones: pytest files and imported modules never need the bit) and every README.md, which the buvis convention keeps in skill dirs for human workflow docs.
- **R7 Wrong remediation target**: `skills/audit-sessions/SKILL.md:133` advises editing `~/.claude/CLAUDE.md`, which in the buvis convention is a pointer file.
- **R8 Missing checks**: (a) no check that paths a skill body references exist on disk (would have caught R1); (b) no check for instructions that a configured deny rule or hook blocks (for example `foo | head` under aegis); (d) no warning when skill descriptions exceed the `skillListingBudgetFraction` budget.

### Target Users

The maintainer running `audit authoring`, and anyone who installs the plugin and trusts its first step.

### Success Metrics

- Every `conventions.md` citation in `skills/` resolves, proven by the R8a check running over this repo's own skills with zero findings.
- The non-executable check flags only scripts that a SKILL.md runs by path; README.md is exempt; CHANGELOG.md is still flagged.
- Fixture tests: a planted dead reference yields a HIGH; a planted `foo | head` under a fixture aegis DENY table yields a MEDIUM; descriptions over the listing budget yield a MEDIUM.

### Non-Goals

- Warden deny rules: warden's config is YAML and this plugin is stdlib-only. Only settings `permissions.deny` and aegis `prefer_tools.py` are read.
- New audit skills; personal-side authoring gates (buvis home PRD 00083; link-ok: home-repo PRD number).
- A live-machine end-to-end run as acceptance; fixtures replace it.

## Functional Decomposition

### Capability: Resolvable skill instructions

#### Feature: Plugin-root conventions path (R1)
- **Description**: every citation names the one shared file by the plugin-root placeholder.
- **Inputs**: each line of `skills/*/SKILL.md` that cites `reference/conventions.md`.
- **Outputs**: the citation reads `${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`.
- **Behavior**: design choice (R1 offered two): keep one shared file referenced from the skill, instead of a copy under each of five skills, because copies drift and the edit is text only. It is spelled with `${CLAUDE_PLUGIN_ROOT}` because that is the idiom for a path outside the skill dir, and both placeholders resolve in a SKILL.md body (measured 2026-08-25; R1's 2026-07-19 note that the plugin root does not resolve is out of date). It is the same file as `${CLAUDE_SKILL_DIR}/../../reference/conventions.md`.

#### Feature: Registered discovery tool (R2)
- **Description**: the Discover block names `rg`.
- **Inputs**: `skills/audit-authoring/SKILL.md:24-27`.
- **Outputs**: `rg --files -L -g 'SKILL.md' ~/.claude/skills` (personal; `-L` because personal skills are often symlinks) and `rg --files -g 'SKILL.md' ~/.claude/plugins/cache` (plugin); one sentence keeps native Glob as the alternative when the build registers it.
- **Behavior**: the active-version rule of lines 29-30 is unchanged.

#### Feature: Remediation target (R7)
- **Description**: the rule-addition advice names the right file.
- **Inputs**: `skills/audit-sessions/SKILL.md:133`.
- **Outputs**: "Rule addition: edit the user-global instructions file (AGENTS.md when CLAUDE.md imports it) or an appropriate rules file."

### Capability: Deterministic authoring checks

#### Feature: Dead reference check (R8a)
- **Description**: `dead_references(skill_dir, plugin_root)` reports paths in a SKILL.md body that do not exist.
- **Inputs**: inline-code and fenced tokens that start with `${CLAUDE_SKILL_DIR}/`, `${CLAUDE_PLUGIN_ROOT}/`, or a first segment `scripts/`, `references/`, `reference/` or `assets/`.
- **Outputs**: HIGH "skill references missing path <p>" per token whose target is missing.
- **Behavior**: `${CLAUDE_SKILL_DIR}` and bare first segments resolve against the skill dir; `${CLAUDE_PLUGIN_ROOT}` resolves against the `plugin_root` argument. The caller passes the skill dir's grandparent as `plugin_root` for a plugin skill (and for this repo's own `skills/`), and `None` for a personal skill; with `None`, `${CLAUDE_PLUGIN_ROOT}` tokens are skipped. Tokens holding `<`, `*` or `{` after the placeholder are skipped.

#### Feature: Non-executable script check (R4)
- **Description**: `non_executable_scripts(skill_dir)` replaces the model bullets of lines 60-62.
- **Inputs**: files under `scripts/`; fenced lines of the SKILL.md; `README.md` and `CHANGELOG.md` in the skill dir.
- **Outputs**: LOW per non-executable script whose path is the first token of a fenced line (quotes stripped, path ends in `scripts/<name>`); LOW per CHANGELOG.md.
- **Behavior**: scripts run through an interpreter (`python3 .../x.py`), test files and imported modules are never flagged; README.md is exempt.

#### Feature: Denied instruction check (R8b)
- **Description**: `denied_instructions(skill_dir, deny_words)` finds commands that a deny rule or hook will block.
- **Inputs**: fenced `bash`/`sh` blocks of the SKILL.md; deny words from the global settings `permissions.deny` (`Bash(<word>...)` entries) and from the `DENY` dict keys of the active aegis `hooks/prefer_tools.py` (found with `enumerate_plugins`, parsed with the stdlib ast module, never imported).
- **Outputs**: MEDIUM "instruction runs <word>, denied by <source>" per hit.
- **Behavior**: split each line on `|`, `&&`, `||` and `;`, and check the first word of each segment. No aegis install: settings is the only source. Unparseable `prefer_tools.py`: one INFO, then settings only.

#### Feature: Listing budget check (R8d)
- **Description**: `listing_budget(descriptions, fraction)` warns when skill descriptions crowd the listing.
- **Inputs**: descriptions of every discovered skill, parsed with `typed_fields` (PRD 00008); `skillListingBudgetFraction` from the global settings.
- **Outputs**: MEDIUM "skill descriptions use <n> tokens, budget <b>" when `prose_tokens` of the summed description words exceeds fraction x 200000; INFO "listing budget not set" when the key is absent.

## Structural Decomposition

### Repository Structure

```
skills/
├── audit-authoring/
│   ├── SKILL.md                       # R1, R2; runs check_authoring.py in Structural hygiene
│   └── scripts/
│       ├── check_authoring.py         # NEW: R8a, R4, R8b, R8d
│       └── test_authoring_checks.py   # NEW: fixture tests
├── audit-claude-config/SKILL.md       # R1
├── audit-config/SKILL.md              # R1
├── audit-context/SKILL.md             # R1
├── audit-filesystem/SKILL.md          # R1
├── audit-frictions/SKILL.md          # R1
├── audit-native-parity/SKILL.md      # R1
├── audit-prefix/SKILL.md             # R1
├── audit-references/SKILL.md         # R1
├── audit-spend/SKILL.md              # R1
├── audit-tombstones/SKILL.md         # R1
└── audit-sessions/SKILL.md            # R7
CHANGELOG.md                          # one entry per user-visible fix
```

### Module: check_authoring
- **Maps to capability**: Deterministic authoring checks
- **Responsibility**: discover personal and active plugin skills and run the four checks
- **Exports**: `dead_references`, `non_executable_scripts`, `denied_instructions`, `listing_budget`; CLI `--config DIR` (default: the config dir of `lib/claude_paths.py`) printing findings in the `lib/findings.py` schema
- New symbols: `dead_references`, `plugin_root`, `non_executable_scripts`, `denied_instructions`, `listing_budget`, `deny_words`, `skillListingBudgetFraction`, `DENY`

## Dependency Graph

### Foundation Layer (Phase 0)
No code dependencies.

- **SKILL.md text fixes**: R1, R2, R7.

### Core Layer (Phase 1)
- **check_authoring**: Depends on [SKILL.md text fixes] (its self-test reads the fixed citations) and on PRD 00008 (prerequisite: `typed_fields` in `lib/frontmatter.py`).

## Implementation Phases

### Phase 0: Text fixes
**Goal**: The plugin's own instructions resolve and name registered tools.

**Tasks**:
- [ ] Plugin-root conventions path in every `skills/*/SKILL.md` (no deps). Acceptance: every line printed by `rg -n "conventions\.md" skills` holds `${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`.
- [ ] Registered discovery tool in `skills/audit-authoring/SKILL.md` (no deps). Acceptance: `rg -n "^Glob " skills/audit-authoring/SKILL.md` prints nothing; `rg -n -F "rg --files" skills/audit-authoring/SKILL.md` prints two lines.
- [ ] Remediation target in `skills/audit-sessions/SKILL.md` (no deps). Acceptance: `rg -n -F "~/.claude/CLAUDE.md" skills/audit-sessions/SKILL.md` prints nothing; `rg -n "AGENTS.md" skills/audit-sessions/SKILL.md` prints the rule-addition line.

**Exit Criteria**: the Phase 0 Acceptance commands pass.

### Phase 1: Checks
**Goal**: The defect classes of the 2026-07-19 audit are caught by code.

**Tasks**:
- [ ] Dead reference check in `skills/audit-authoring/scripts/check_authoring.py` (depends on: Phase 0). Acceptance: in `test_authoring_checks.py`, a fixture body citing `scripts/missing.py` and a bare `reference/conventions.md` yields two HIGH; existing targets and tokens with `<` or `*` yield none; a test running `dead_references` over every skill dir of this repo's `skills/` yields zero findings.
- [ ] Non-executable script check (depends on: dead reference check, same file). Acceptance: fixture non-executable `scripts/run.sh` run as the first token of a fenced line yields LOW; non-executable `scripts/x.py` run as `python3 .../x.py`, `scripts/test_x.py` and a README.md yield nothing; a CHANGELOG.md yields LOW.
- [ ] Denied instruction check (depends on: dead reference check). Acceptance: a fixture config dir with an aegis install whose `hooks/prefer_tools.py` holds `DENY = {"head": "..."}` and a SKILL.md fence holding `foo | head` yields one MEDIUM naming `head` and aegis; settings deny `Bash(curl:*)` with `curl x` yields one MEDIUM naming settings; no aegis install yields only the settings hit; prose outside fences is not checked.
- [ ] Listing budget check (depends on: PRD 00008). Acceptance: fixture settings with `skillListingBudgetFraction` 0.0001 (budget 20 tokens) and two block-scalar descriptions of 20 words each yields one MEDIUM; the key absent yields one INFO and no MEDIUM.
- [ ] Wire `python3 "${CLAUDE_SKILL_DIR}/scripts/check_authoring.py"` into the Structural hygiene section of `skills/audit-authoring/SKILL.md` in place of the two model bullets of lines 60-62; the `@`-path bullet stays (depends on: the four checks). Acceptance: `rg -n "check_authoring.py" skills/audit-authoring/SKILL.md` prints the run line; `rg -n "stray" skills/audit-authoring/SKILL.md` prints nothing.

**Exit Criteria**: pytest for `test_authoring_checks.py` green.

## Test Strategy

### Critical Scenarios
- **Happy path**: this repo's skills after Phase 0 → Expected: zero dead references.
- **Edge case**: `python3 "${CLAUDE_SKILL_DIR}/scripts/x.py"` with a non-executable `x.py` → Expected: no finding.
- **Error case**: aegis `prefer_tools.py` that does not parse → Expected: one INFO, settings deny words still checked, exit 0.
- **Fail-first**: the bare `reference/conventions.md` fixture, the `foo | head` fixture and the over-budget fixture are each red before their check exists.

## Risks

- **aegis layout drift**: `DENY` may move or change shape. Mitigation: the reader takes the keys of a module-level dict literal named `DENY` and reports one INFO otherwise, so drift loses a source, not the audit.
- **SKILL.md churn**: PRDs 00001, 00005 and 00020 edit some of the same SKILL.md files. Mitigation: tasks address lines by `rg`, not by line number; run this PRD after them.
