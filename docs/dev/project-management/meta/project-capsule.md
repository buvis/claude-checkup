# Project Capsule: claude-checkup

Generated: 2026-06-09

## Key Invariants

- Deterministic audit work lives in helper Python scripts under each skill's `scripts/`; judgment calls stay with the model in `SKILL.md`. Don't move deterministic logic into the model layer.
- Shared helpers live in `lib/` and are imported as top-level names. `conftest.py` (root and per-skill) bootstraps `sys.path` to include `lib/`, mirroring each script's runtime bootstrap. Tests rely on this — run `pytest` from the repo root.
- Findings carry a severity (CRITICAL/HIGH/MEDIUM/LOW/INFO). INFO never implies a deletion.

## Architecture Decisions

- Six focused audit skills + one orchestrator (`audit-claude-config`). v0.2 restructure merged former granular skills (security/permissions/hooks/settings → `audit-config`; plugins/project-orphans/memory → `audit-filesystem`; skills+rules → `audit-authoring`).

## Component Boundaries

- `audit-sessions` parses session JSONL transcripts (`scripts/parser.py`) and emits workflow-improvement findings + a skill-usage summary (`scripts/analyze.py`). `test_analyze.py` covers analyze.

## Active Work

### Batch 202606091341 (complete)
- [x] 00001-audit-sessions-analyze-reliability-v1 (2 cycles) — 3 analyze.py defects fixed; doubt-review added 3 more fixes (escape-aware quote masking, evidence schema conformance, de-slop)
- [x] 00002-audit-accuracy-output-polish-v1 (2 cycles) — four LOW-severity accuracy/output fixes: R4 rule-audit severity scale (audit-authoring/SKILL.md), R5 path-boundary-aware SENSITIVE_PATHS (audit-config/checks_permissions.py, TDD), R6 restored secondary trigger phrases (audit-filesystem/SKILL.md, 235 chars), R7 unclosed-fence over-count (audit-context/audit_context.py, TDD). Doubt-review: 0 FIX/VERIFY, 2 KNOWN (R5 mid-path `/etc` over-flag + tilde/colon scope gaps, both by-design). Full suite 106 passed.

Observations: codex was usage-limited at Phase 8 (exit 4) for PRD 00002 — doubt-review fell back to Claude per the documented fallback path; rubric R1-R5 all pass, coverage gate green. R5's whole-entry boundary scan trades a rare mid-path `/etc` false-positive (over-flag, safe for a security audit) for the required Bash-grant embedding case (`Bash(cat ~/.ssh/id_rsa:*)`); this is by-design and surfaced as KNOWN. Pre-existing ruff debt (S101/SLF001/COM812 etc.) across the audit-sessions scripts remains untouched per surgical-changes; project does not gate on ruff.

## GitHub State

- 0 open issues, 0 open PRs. No releases published (v0.2.0 tagged locally via `chore: release` commit). master CI green / no workflow runs recorded.

## Project Health

- Clean tree, green. Small focused codebase. Test coverage ~93% per PRD success criteria.
