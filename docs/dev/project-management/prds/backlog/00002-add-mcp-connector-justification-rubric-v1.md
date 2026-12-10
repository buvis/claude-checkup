# Add An MCP Connector-Justification Rubric To audit-mcp-health

> Source: ECC catchup 2026-06-19. Adapts ECC's `docs/MCP-CONNECTOR-POLICY.md`.
> Target repo: **claude-checkup** plugin (`audit-mcp-health` skill).
> **Priority: LOW** - see the caveat below; the per-session token tax this targets is already largely mitigated by this harness's deferred MCP schemas.

## Overview

### Problem Statement
`audit-mcp-health` flags MCP servers that are disconnected or unused. ECC's connector policy adds a sharper test: a connector earns its slot only if **both** hold - (1) it is **universal** to the user's work, and (2) **MCP genuinely beats a CLI/API-wrapped-in-a-skill** (it needs session state, streaming, an auth handshake, or structured browsing). By that rubric ECC dropped even *actively used* servers - `github`→`gh`, `context7`→a doc-lookup skill, `exa`→native web search, `memory`/`sequential-thinking`→native - keeping only `chrome-devtools`.

The rubric catches waste that "unused" misses: a server that **is** used but that a CLI would serve with less overhead and a smaller auth surface.

### Caveat (why LOW priority)
ECC's headline rationale is that "tool schemas load into every session and tax the context window." This harness already **defers** MCP tool schemas (they load on demand via ToolSearch), so that per-session tax is largely mitigated here. The remaining wins - startup cost, auth surface, config clutter - are real but minor (see `feedback_context_cap_for_cost`). Weight accordingly.

### Target Users
The maintainer doing periodic MCP hygiene who wants a keep/replace/drop recommendation per server, not just a stale-server flag.

### Success Metrics
- `audit-mcp-health` emits, per configured server, a rubric verdict - `keep` / `replace` / `drop` - with the failing prong named.
- For `replace` verdicts it names the CLI/skill substitute (e.g., a server wrapping `gh` → use `gh` directly).
- The deferral caveat is stated in the report so the user weights recommendations correctly.

### Non-Goals
- Auto-removing servers. This recommends; the actual edit is manual or via the separate remediation skill (`00001`).
- Re-implementing connectivity/last-used detection (already in `audit-mcp-health`).

## Functional Decomposition

### Capability: Connector justification
Score each server against the two-prong rubric.

#### Feature: Per-server rubric
- **Description**: Evaluate universal? + needs-MCP-not-CLI? for each configured server.
- **Inputs**: the server list (`~/.claude.json`, project `.mcp.json`) + the existing connectivity/last-used data.
- **Outputs**: `{ server, verdict, failingProng, reason }`.
- **Behavior**: both prongs must hold for `keep`; a stale/unused server still reports `drop` as today, now with a reason.

#### Feature: Substitute suggestion
- **Description**: Map common servers to their CLI/skill equivalent.
- **Inputs**: server name/identity.
- **Outputs**: a named substitute (e.g. `github`→`gh`, doc servers→a doc-lookup skill).
- **Behavior**: a small, dated lookup; unknown servers get a generic "wrap the API in a skill if stateless" note.

#### Feature: Deferral-aware framing
- **Description**: State that schemas are deferred in this harness.
- **Inputs**: none.
- **Outputs**: a one-line caveat in the report header.
- **Behavior**: rank impact by startup/auth/clutter, not per-session tokens.

## Structural Decomposition

### Repository Structure (claude-checkup repo)

```
skills/
└── audit-mcp-health/
    └── SKILL.md              # extend the report with a rubric section + substitute map
```

No new skill - this sharpens the existing report.

### Module: audit-mcp-health skill
- **Maps to capability**: Connector justification.
- **Responsibility**: Add the two-prong rubric, the substitute map, and the deferral caveat to its output.
- **Exports**: skill behavior (no code module).
- New symbols: `keep`, `replace`, `drop`

## Dependency Graph

### Foundation Layer (Phase 0)
- **rubric + map**: No dependencies. Encode the two-prong test and the substitute lookup in the skill.

### Core Layer (Phase 1)
- **worked example**: Depends on [rubric]. Apply to the user's current servers as the reference run.

## Implementation Phases

### Phase 0: Foundation
**Goal**: The rubric lives in the skill.

**Tasks**:
- [ ] Add the two-prong rubric, substitute map, and deferral caveat to `audit-mcp-health/SKILL.md` (no deps) - Acceptance: the skill describes how to assign `keep`/`replace`/`drop` and names the failing prong.

**Exit Criteria**: Rubric documented; verdict definitions unambiguous.

### Phase 1: Core
**Goal**: Prove it on the real config.

**Tasks**:
- [ ] Run the rubric against the user's current servers (e.g. `context7`, `context-mode`, `cloudflare`, `excalidraw`, `mermaid`, …) (depends on: Phase 0) - Acceptance: each gets a verdict + reason; a stateful one (chrome-devtools-style) → `keep`; a stateless API wrapper → `replace` with a named substitute.

**Exit Criteria**: A worked example report exists for the current setup.

## Test Strategy

### Critical Scenarios (skill examples)
- **Stateful keep**: an interactive/session server (live browser/debug) → `keep` (passes both prongs).
- **Stateless replace**: a server wrapping a one-shot REST/CLI call → `replace`, substitute named.
- **Unused drop**: a never-connecting server → `drop` (as today) with a reason.
- **Caveat present**: the report header states schemas are deferred in this harness.

## Risks

- **Over-aggressive `drop` advice**: removing a server the user values for a non-obvious reason. Mitigation: recommend only; never auto-remove; pair with `00001` for the actual change.
- **Rubric staleness**: "native covers it" shifts as the harness evolves. Mitigation: keep the substitute map small and dated.
- **Low ROI**: schema deferral already blunts the main benefit here. Mitigation: the LOW-priority label and the explicit caveat - do this only after higher-value work.
