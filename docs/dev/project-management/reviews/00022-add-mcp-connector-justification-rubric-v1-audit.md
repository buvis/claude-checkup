# Decision Audit Log: 00022-add-mcp-connector-justification-rubric-v1

PRD: `00022-add-mcp-connector-justification-rubric-v1.md`
Started: 2026-12-25T03:32:22Z
Completed: 2026-12-25T03:32:22Z
Autonomous: 16  |  Deferred: 0  |  Doubts: 0

### [autonomous] 2026-12-25T03:32:22Z

**Decision**: Design attempt 1 for 00022 ended with an open blocker

**Choice**: Kept the draft as -design-failed.md and re-ran design once; attempt 2 passed

**Rationale**: Loop-mode rule allows one re-invocation; remaining non-blockers are in the Review log. Chosen approach: new Step 6 rubric section with its own verdict table

### [autonomous] 2026-12-25T03:32:22Z

**Decision**: The duplicate-name rule is broader than its reason. Plugin tools have their own prefix, and another project's config cannot supply live tools, yet those rows are still judged from the name alone. Limit the rule to a name configured in both global and working-directory sources

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T03:32:22Z

**Decision**: The `unused` rule counts every plugin server as loadable here. A plugin installed at project or local scope for another project (this machine's installed_plugins.json has such records) shows 0 tools, so a working server gets `drop` and advice to disable its plugin. Narrow "plugin" to plugins installed and enabled for this session, and judge the others on the two prongs

**Choice**: discarded

**Rationale**: single-voice; the design review logged this as a non-blocker

### [autonomous] 2026-12-25T03:32:22Z

**Decision**: The report header says not to weigh per-session tokens, but the unchanged "High tool count" finding in the same report still claims "~{count * 50} always-loaded tokens in deferred list". The user gets two opposite instructions, against the PRD's deferral-aware framing.

**Choice**: discarded

**Rationale**: single-voice; the Step 5 token estimate is a follow-up outside this PRD per the design doc

### [autonomous] 2026-12-25T03:32:22Z

**Decision**: A server configured only for another project has no visible tools, so Step 2 marks it Disconnected and Step 5 says "not connected ... check server command/config or remove". Step 6 (line 126) says this session cannot see it, never calls it unused, and can give it `keep`. One report then advises both removing and keeping the same server.

**Choice**: discarded

**Rationale**: single-voice; Step 5 is unchanged by this PRD; follow-up per the design doc

### [autonomous] 2026-12-25T03:32:22Z

**Decision**: The plugin instruction applies even to a `keep` verdict. Limit disabling advice to `drop` and `replace`. Retain the plugin if any sibling server earns `keep`.

**Choice**: discarded

**Rationale**: single-voice; the design review logged plugin retention as a non-blocker

### [autonomous] 2026-12-25T03:32:22Z

**Decision**: Both acceptance checks still pass if the verdict rules and deferral caveat disappear. Add regression checks for the caveat, unused precedence, other-project exemption and substitute fallback.

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T03:32:22Z

**Decision**: `unused` rests on Step 2's Disconnected status, which counts only deferred tool entries. A server whose `mcp__*` tools are loaded directly would get `drop`. Also require that no directly loaded tool matches its prefix

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T03:32:22Z

**Decision**: The README skill row still describes only live-tool and disconnected-server checks, not the new keep, replace or drop verdicts

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T03:32:22Z

**Decision**: One observation of zero tools yields `drop`, sorted first. An expired token, a network outage, an unapproved or disabled server, or a name-normalization miss all look the same, and there is no re-check before the verdict. The reason text names some of these causes, and nothing is removed automatically.

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T03:32:22Z

**Decision**: Prongs hold when there is no evidence, so an unrecognized server ends as `keep` with substitute `-`. It never gets the PRD's generic "wrap the API in a skill if stateless" note, which appears only on `replace` (line 144). The `keep` rests on an assumption, not on both prongs being shown to hold.

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T03:32:22Z

**Decision**: The `universal` prong is redefined as "recurs in the scope that configures it". A project server then fails only if it serves a one-off task, which is weaker than the PRD's "universal to the user's work".

**Choice**: discarded

**Rationale**: single-voice; deliberate design choice, to avoid over-aggressive drop advice

### [autonomous] 2026-12-25T03:32:22Z

**Decision**: Step 6 says "Never read configuration values", but Step 1 prescribes names-only extraction only for `~/.claude.json`. Settings files, `.mcp.json` and plugin manifests can hold secrets in `env` or headers and have no such extraction, so the rule is not enforceable as written.

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T03:32:22Z

**Decision**: Verdicts are declared "not findings" (line 131), while the `audit-claude-config` orchestrator records and saves only status, counts and findings. In a full audit, the saved report can drop every keep/replace/drop verdict and the deferral caveat.

**Choice**: discarded

**Rationale**: single-voice; out of PRD scope per the design review log

### [autonomous] 2026-12-25T03:32:22Z

**Decision**: Server names and project paths can contain pipes or line breaks that break the fixed-width output contract. Escape these characters in displayed fields.

**Choice**: discarded

**Rationale**: single-voice

### [autonomous] 2026-12-25T03:32:22Z

**Decision**: The substitute map can override an available alternative with an unavailable one. The approved contract explicitly gives mapped substitutes precedence.

**Choice**: discarded

**Rationale**: single-voice; the design doc sets this precedence
