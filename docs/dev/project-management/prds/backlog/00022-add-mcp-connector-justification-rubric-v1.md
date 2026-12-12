# Add An MCP Connector-Justification Rubric To audit-mcp-health

> Source: ECC catchup 2026-06-19. Adapts ECC's `docs/MCP-CONNECTOR-POLICY.md`.
> Target repo: **claude-checkup** plugin (`audit-mcp-health` skill).
> **Priority: LOW** - see the caveat below; the per-session token tax this targets is already largely mitigated by this harness's deferred MCP schemas.
> Renumbered 2026-12-10 (was 00002) so it runs after PRD 00005, which corrects Step 1 and Step 3 of the same SKILL.md.

## Overview

### Problem Statement
`audit-mcp-health` flags MCP servers that are disconnected or unused. ECC's connector policy adds a sharper test: a connector earns its slot only if **both** hold - (1) it is **universal** to the user's work, and (2) **MCP genuinely beats a CLI/API-wrapped-in-a-skill** (it needs session state, streaming, an auth handshake, or structured browsing). By that rubric ECC dropped even *actively used* servers - `github`→`gh`, context7→a doc-lookup skill, exa→native web search, `memory`/`sequential-thinking`→native - keeping only `chrome-devtools`.

The rubric catches waste that "unused" misses: a server that **is** used but that a CLI would serve with less overhead and a smaller auth surface.

### Caveat (why LOW priority)
ECC's headline rationale is that "tool schemas load into every session and tax the context window." This harness already **defers** MCP tool schemas (they load on demand via ToolSearch), so that per-session tax is largely mitigated here. The remaining wins - startup cost, auth surface, config clutter - are real but minor (see the home-repo memory feedback_context_cap_for_cost). Weight accordingly.

### Target Users
The maintainer doing periodic MCP hygiene who wants a keep/replace/drop recommendation per server, not just a stale-server flag.

### Success Metrics
- `audit-mcp-health` emits, per configured server, a rubric verdict - `keep` / `replace` / `drop` - with the failing prong named.
- For `replace` verdicts it names the CLI/skill substitute (e.g., a server wrapping `gh` → use `gh` directly).
- The deferral caveat is stated in the report so the user weights recommendations correctly.
- `skills/audit-mcp-health/SKILL.md` holds a worked example table with one row per verdict.

### Non-Goals
- Auto-removing servers. This recommends; the actual edit is manual or via the separate remediation skill (`00001`).
- Re-implementing connectivity/last-used detection (already in `audit-mcp-health`).

## Functional Decomposition

### Capability: Connector justification
Score each server against the two-prong rubric.

#### Feature: Per-server rubric
- **Description**: Evaluate universal? + needs-MCP-not-CLI? for each configured server.
- **Inputs**: the server list of Step 1 of `skills/audit-mcp-health/SKILL.md` as PRD 00005 leaves it (settings files, `~/.claude.json` top-level and per-project, project `.mcp.json`, active plugin manifests) + the existing connectivity/last-used data.
- **Outputs**: `{ server, verdict, failingProng, reason }`.
- **Behavior**: both prongs must hold for `keep`; a stale/unused server reports `drop` as today, even when both prongs hold; its failing prong reads "unused" and its reason names the staleness.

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

#### Feature: Worked example table
- **Description**: A table in the SKILL.md that shows the rubric applied to three example servers.
- **Inputs**: none (static examples, not the user's live servers).
- **Outputs**: a markdown table with columns Server, Universal?, MCP beats CLI?, Verdict, Failing prong, Substitute, and exactly three rows: a live-browser debug server (`keep`, both prongs hold), a server that wraps one-shot REST calls of a CLI such as `gh` (`replace`, substitute named), a server that never connects (`drop`).
- **Behavior**: the Verdict cell holds the bare enum value, so the rows are checkable with `rg`.

## Structural Decomposition

### Repository Structure (claude-checkup repo)

```
skills/
└── audit-mcp-health/
    └── SKILL.md              # extend the report with a rubric section + substitute map + worked example table
```

No new skill - this sharpens the existing report.

### Module: audit-mcp-health skill
- **Maps to capability**: Connector justification.
- **Responsibility**: Add the two-prong rubric, the substitute map, and the deferral caveat to its output.
- **Exports**: skill behavior (no code module).
- New symbols: `keep`, `replace`, `drop`

## Dependency Graph

### Foundation Layer (Phase 0)
- **rubric + map + worked example**: No code dependencies. Encode the two-prong test, the substitute lookup and the worked example table in the skill. Runs after PRD 00005 (same SKILL.md).

## Implementation Phases

### Phase 0: Foundation
**Goal**: The rubric and its worked example live in the skill.

**Tasks**:
- [ ] Add the two-prong rubric, substitute map, deferral caveat and the worked example table of "Feature: Worked example table" to `skills/audit-mcp-health/SKILL.md` (no deps) - Acceptance: `rg -n "\| (keep|replace|drop) \|" skills/audit-mcp-health/SKILL.md` prints exactly three lines, one per verdict; `rg -n "failing prong" -i skills/audit-mcp-health/SKILL.md` prints at least one line.

**Exit Criteria**: The Phase 0 Acceptance commands pass.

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
