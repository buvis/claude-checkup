---
design: skip
eligibility: test -f docs/dev/project-management/prds/done/00018-fix-audit-accuracy-and-add-dimensions-v1.md && test -f docs/dev/project-management/prds/done/00039-use-real-window-and-one-budget-v1.md && test -f docs/dev/project-management/prds/done/00041-share-one-hook-command-reader-v1.md && test -f docs/dev/project-management/prds/done/00042-mask-secrets-in-audit-output-v1.md && test -f docs/dev/project-management/prds/done/00043-offer-safe-plugin-cleanup-v1.md && test -f docs/dev/project-management/prds/done/00044-scan-more-places-for-secrets-v1.md && test -f docs/dev/project-management/prds/done/00045-grade-open-permissions-v1.md && test -f docs/dev/project-management/prds/done/00048-write-report-files-safely-v1.md
default_model: sonnet
model_tier_rationale: four small rules with exact values, each held by a named test
---
# Three audits give advice that is wrong on an ordinary setup

Source: agoge runs of 2026-12-27: findings 48 (low, verified, walter), 49 (low, verified, walter and wendy), 59 (low, verified, wendy) of 78 in `docs/dev/project-management/audit-results/agoge-2026-12-27.md`; finding 4 (medium, verified, walter) of 12 in `docs/dev/project-management/audit-results/agoge-2026-12-27-5.md`.

## Problem

- The spend audit warns when one session holds more than 5% of the spend. With fewer than 20 equal sessions each one does, and with 20 to 25 ordinary ones the largest does, so a light user can never pass.
- The native-parity audit ships the author's own list of home-made tools. It tells each user to stop extending tools that they do not have.
- Started in the home folder, the config audit reads `~/.claude/settings.json` as the user's file and again as the project's. It counts each problem twice, and advises to remove `permissions`, `hooks` and `model` as needless copies. The user who follows it empties the only settings file.
- The config audit keeps a list of known settings keys by hand. Of 142 keys in the published schema it knows 18, so a normal setting such as `theme` or `sandbox` is called unknown.

False lines lower the trust in the true ones.

## Solution

Ask for at least 40 sessions before the share rule applies, so that a session above 5% is at least twice the average. Read a settings file once. Give no finding for a tool of the shipped list that is not found. Add the published keys to the list.

## Requirements

### Must have
- The finding `single session holds ...` is given only when the window holds 40 sessions or more. The metrics do not change.
- When `<project>/.claude` and the config folder are the same folder (`os.path.samefile`), `settings_files` gives only the two global files. The findings and counts are then those of a run from a folder without settings. The project `.mcp.json` is still read.
- With the shipped register, a row gives a finding only when its `live` value is true. The row stays in the table and in `components`. With `--register` and another file, the findings are as today.
- Each key below is known to the config audit. A key that is in neither list still gives the INFO finding.

### Nice to have
- None.

## Implementation

### Module: spend rule
- **Location**: `skills/audit-spend/scripts/audit_spend.py`, `skills/audit-spend/scripts/test_audit_spend_findings.py`
- **Responsibility**: apply the share rule to a window that is large enough
- **Exports**: none
- New symbols: `MIN_SESSIONS_FOR_SHARE`, `test_small_window_gives_no_session_share_finding`
- **Risk**: one very large session among few is not flagged; it is still first in the table of top sessions

### Module: parity rule
- **Location**: `skills/audit-native-parity/scripts/parity_report.py`, `skills/audit-native-parity/scripts/test_parity_report_output.py`, `skills/audit-native-parity/SKILL.md`
- **Responsibility**: give advice only for tools that the user has
- **Exports**: `build_report` gets `shipped: bool = False` as its last parameter
- New symbols: `shipped`, `test_shipped_register_gives_no_finding_for_a_tool_that_is_not_found`
- **Risk**: a label such as `autoclaude loop` cannot be found by the script, so it no longer gives a finding with the shipped list; its row still shows the recommendation

### Module: one settings file
- **Location**: `skills/audit-config/scripts/checks_security.py`, `skills/audit-config/scripts/audit_config.py`, `skills/audit-config/scripts/test_audit_config.py`
- **Responsibility**: never compare a settings file with itself
- **Exports**: `settings_files(config, project_dir)` returns two or four entries; `run` takes a missing project entry as empty settings
- New symbols: `test_run_from_the_home_folder_equals_a_run_from_an_empty_project`
- **Risk**: the references audit uses the same function and already removes double paths, so its result stays

### Module: known keys
- **Location**: `skills/audit-config/scripts/checks_settings.py`, `skills/audit-config/scripts/test_checks.py`, `CHANGELOG.md`
- **Responsibility**: know the published settings keys
- **Exports**: `KNOWN_KEYS`
- New symbols: `theme`, `sandbox`, `test_published_settings_keys_are_known`
- **Risk**: the list gets old; an unknown key is only INFO, and its text says so

### Dependencies
- spend rule: No dependencies (foundation)
- parity rule: No dependencies (foundation)
- one settings file: No dependencies (foundation)
- known keys: No dependencies (foundation)

## Test Strategy

Run a test file with `uv run --with pytest python -m pytest <file> -q`. No test uses the network. These are the keys of `https://www.schemastore.org/claude-code-settings.json` on 2026-12-27 that `KNOWN_KEYS` does not hold:

```text
advisorModel agent allowAllClaudeAiMcps allowManagedHooksOnly allowManagedMcpServersOnly
allowManagedPermissionRulesOnly allowedChannelPlugins allowedHttpHookUrls allowedMcpServers
alwaysThinkingEnabled askUserQuestionTimeout attribution autoCompactEnabled autoConnectIde
autoInstallIdeExtension autoMemoryDirectory autoMemoryEnabled autoScrollEnabled autoUpdatesChannel
availableModels awaySummaryEnabled awsAuthRefresh awsCredentialExport axScreenReader
blockedMarketplaces browserExternalPageTools channelsEnabled claudeMd claudeMdExcludes
cleanupPeriodDays companyAnnouncements defaultShell deniedMcpServers diffTool disableAgentView
disableAllHooks disableArtifact disableAutoMode disableBrowserExternalNavigation
disableBundledSkills disableClaudeAiConnectors disableDeepLinkRegistration
disableMobileSimulatorTools disableRemoteControl disableSideloadFlags disableSkillShellExecution
disableWorkflows disabledMcpjsonServers editorMode emojiCompletionEnabled enableArtifact
enabledMcpjsonServers enforceAvailableModels externalEditorContext fallbackModel
fastModePerSessionOptIn feedbackSurveyRate fileCheckpointingEnabled fileSuggestion
footerLinksRegexes forceLoginGatewayUrl forceLoginMethod forceLoginOrgUUID
forceRemoteSettingsRefresh gcpAuthRefresh httpHookAllowedEnvVars includeCoAuthoredBy
includeGitInstructions inputNeededNotifEnabled language managedMcpServers minimumVersion
modelOverrides otelHeadersHelper parentSettingsBehavior permissionExplainerEnabled plansDirectory
pluginConfigs pluginSuggestionMarketplaces pluginTrustMessage policyHelper prUrlTemplate
prefersReducedMotion processWrapper remoteControlAtStartup requireCoworkFullVmSandbox
requiredMaximumVersion requiredMinimumVersion respectGitignore respondToBashCommands sandbox
showClearContextOnPlanAccept showThinkingSummaries showTurnDuration skillListingMaxDescChars
skillOverrides skipWebFetchPreflight skippedMarketplaces skippedPlugins spinnerTipsEnabled
spinnerTipsOverride spinnerVerbs sshConfigs sshHostAllowlist strictKnownMarketplaces
strictPluginOnlyCustomization subagentStatusLine syntaxHighlightingDisabled teammateDefaultModel
teammateMode terminalProgressBarEnabled theme tui useAutoModeDuringPlan verbose viewMode
vimInsertModeRemaps voice voiceEnabled wheelScrollAccelerationEnabled
workflowKeywordTriggerEnabled workflowSizeGuideline worktree wslInheritsWindowsSettings
```

Evidence of the findings, as the runs recorded it (the schema had 139 keys that day at the time of the run, and 142 when this PRD was written):

```text
Report agoge-2026-12-27.md, finding 48. **Evidence** (verified, confirmed). 12 equal sessions: `single session holds 8.3% (>5%) of window spend`. 19 sessions: 5.3%. At 20 one lane saw no warning, and the master saw 5.0%.

Report agoge-2026-12-27.md, finding 49. **Evidence** (verified, confirmed). Empty config, real schema: `[LOW] stop extending: autoclaude loop ...` and `[LOW] stop extending: warden ask surface ...`, plus three INFO lines.

Report agoge-2026-12-27.md, finding 59. **Evidence** (verified, confirmed). Of 139 keys in the published list, 124 gave `unknown settings key`, among them `sandbox`, `theme` and `language`.

Report agoge-2026-12-27-5.md, finding 4. **Evidence** (verified, confirmed). The same setup, from a project folder: 2 CRITICAL, 0 LOW. From the home folder: 4 CRITICAL, 3 LOW. The new lines read `project key 'permissions' duplicates the global value | Remove the redundant override`, and the same for `hooks` and `model`. No file is named. When walter followed the advice on a copy, `~/.claude/settings.json` was `{}`.
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_small_window_gives_no_session_share_finding` with 39 sessions, one of them above 5%, watch it fail, then add `MIN_SESSIONS_FOR_SHARE = 40` to the condition at `SESSION_SHARE_LIMIT`. In the existing parameter list `(20, None), (19, "5.3")`, 19 sessions now give no finding; add a case that fires with 40 sessions of unequal size. Three more tests in `test_audit_spend_findings.py` build fewer sessions and change with the rule: `test_single_session_finding_names_only_the_largest_session` gets 40 sessions and a new percentage; `test_findings_are_sorted_shaped_and_summarised_by_severity` loses the session line and its count; `test_report_is_written_under_the_working_directory_and_named_on_stderr` loses the session line. Acceptance: `uv run --with pytest python -m pytest skills/audit-spend -q` passes.
- [ ] Add `test_shipped_register_gives_no_finding_for_a_tool_that_is_not_found`, watch it fail, then add `shipped` to `build_report` and `_row_finding`, and pass `args.register == DEFAULT_REGISTER` from `main`. In `skills/audit-native-parity/SKILL.md`, add after the item for `live: -`: "- With the shipped register, a row with `live: no` or `live: -` gives no finding." Acceptance: `uv run --with pytest python -m pytest skills/audit-native-parity -q` passes, and `rg -c "gives no finding" skills/audit-native-parity/SKILL.md` prints 1.
- [ ] Add `test_run_from_the_home_folder_equals_a_run_from_an_empty_project` (the config folder is `<tmp>/.claude`, the project folder is `<tmp>`), watch it fail, then return only the global files from `settings_files`. Acceptance: `uv run --with pytest python -m pytest skills/audit-config skills/audit-references -q` passes.
- [ ] Add `test_published_settings_keys_are_known` with the keys above, watch it fail, then add the keys to `KNOWN_KEYS`. Acceptance: `uv run --with pytest python -m pytest skills/audit-config -q -k settings_keys` passes.
- [ ] In `CHANGELOG.md`, replace the `[Unreleased]` entry that starts with "**audit-config**: current Claude Code settings keys such as" with: "- **audit-config**: the keys of the published Claude Code settings schema are no longer reported as unknown, and unknown keys are now INFO instead of MEDIUM." When that entry is already in a released section, add under Fixed: "- **audit-config**: the keys of the published Claude Code settings schema are no longer reported as unknown." Add under Fixed: "- **audit-config**: started in the home folder, the audit no longer reads your settings a second time as project settings, so it no longer counts problems twice or advises to remove `permissions` and `hooks`." The spend and parity changes need no entry while the Added entries of both audits are under `[Unreleased]`; otherwise add one line for each under Fixed (depends on: previous tasks). Acceptance: `rg -c "the keys of the published Claude Code settings schema|no longer reads your settings a second time" CHANGELOG.md` prints 2.

## Success Criteria

- The checks of all tasks pass, and `dev/bin/release-checks` passes.
