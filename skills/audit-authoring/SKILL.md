---
name: audit-authoring
description: >-
  Use when checking authored skills and rule files: skill structure/frontmatter,
  duplicate or confusable skills, rule conflicts, redundancy, shadowing, staleness.
  Triggers on "audit authoring", "audit skills", "audit rules".
---

# Audit Authoring

Review the quality of authored config content: skills and rule files. Structural
skill validation is deterministic and runs in `scripts/validate_skill.py` and
`scripts/check_authoring.py`;
everything else here is a judgment call and is done by you, the model, because no
rubric captures "do these two rules contradict" or "is this description
confusable".

Present every finding using the shared schema and the severity report block in
`${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`.

## Part 1: Skills

### Discover

```bash
rg --files --no-ignore --hidden -L -g 'SKILL.md' ~/.claude/skills          # personal
rg --files --no-ignore --hidden -g 'SKILL.md' ~/.claude/plugins/cache      # plugin
```

Native Glob is an alternative when the build registers it. When
`$CLAUDE_CONFIG_DIR` is set, use it in place of `~/.claude`.

For plugins with several cached versions, use only the active one (the version
in `~/.claude/plugins/installed_plugins.json`); skip the rest.

### Validate structure (deterministic)

For each personal skill, run the validator and record its `[ERROR]`/`[WARN]` lines:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/validate_skill.py" <skill-dir>
```

Per the script-failure contract in
`${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`, surface stderr and stop if it
errors. Skip plugin skills (they follow their own conventions).

### Judge quality (model)

- **Description**: should be trigger-led ("Use when…", lists triggers), not a
  procedural summary. Flag descriptions that read as workflow steps.
- **Duplicate names**: error if two skills share a name across personal + plugin.
- **Confusable descriptions**: flag only pairs so similar the router could not
  choose between them. Shared domain words ("audit") are fine; near-identical
  trigger sets are not.

Do not re-flag skill-authoring quality that the dedicated `create-skill` validator
owns (paragraph duplication, keyword guardrail heuristics) -- those produced more
noise than signal and were removed.

### Structural hygiene

Run the check script once for the whole audit. It covers every personal and
active plugin skill. Report its findings once:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/check_authoring.py"
```

The script reads only paths that start with `scripts/`, `references/`,
`reference/`, `assets/` or a placeholder, and only the first word of each command
in a code line. No finding does not mean that other forms are correct.

The script-failure contract in `${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`
applies to this script: surface stderr and stop if it errors.

Judge each dead-path hit on its whole paragraph. Drop a hit when that paragraph
names another skill's file, a path in the user's own repo, or an example. Never
drop a hit whose path starts with the plugin-root placeholder. For a finding
under the plugin cache, report it for the plugin's source repo and do not edit
the cache.

For each skill directory, also flag this quick check:

- `@`-path force-load references in the body (e.g. `@~/.claude/...`,
  `@./references/...`) that pull files into context -- recommend referencing
  skills by name instead.

## Part 2: Rules

Read global rules (`~/.claude/rules/**/*.md`), `~/.claude/CLAUDE.md`, and any
project `CLAUDE.md`/`rules/`. Then judge, in this order:

1. **Contradictions** -- opposing guidance on one topic (HIGH if directly opposed).
2. **Redundancy** -- the same guidance copied across files (extension is fine;
   verbatim repetition is not).
3. **Shadowing** -- a project rule that silently overrides a global rule without
   saying so.
4. **Staleness** -- references to tools, paths, or APIs that no longer exist
   (verify paths before flagging).
5. **CLAUDE.md overlap** -- CLAUDE.md repeating what a rule file already covers
   (both are always-loaded, so this wastes context).

Severity (per the scale in `${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`):
Contradictions HIGH, Shadowing MEDIUM, Staleness MEDIUM, Redundancy LOW,
CLAUDE.md overlap LOW.

For each, name the files, explain the conflict, and suggest which file should own
the guidance (prefer consolidation over deletion).

## Token cost

Report a one-line estimate of always-loaded overhead (skill name+description
snippets + rule files). Use the heuristic words x 1.3; label it an estimate.

## Offer remediation

Follow the consent boundary in `${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`:
offer `chmod +x` for non-executable scripts of personal skills and concrete
rewrites/consolidations for the rest. Ask before editing any file.
