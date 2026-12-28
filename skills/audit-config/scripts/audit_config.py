#!/usr/bin/env python3
"""Audit Claude settings: permissions, hooks, cross-level consistency, secrets, MCP risk.

Parses the global and project settings.json/.local.json once, scans MCP servers
from every definition source (settings files, .claude.json, .mcp.json, plugin
manifests) and emits a single JSON report of Findings. Replaces the old
audit-security/permissions/hooks/settings skills. Deterministic: same input ->
same output.
"""

from __future__ import annotations

import argparse
import errno
import json
import stat
import sys
from pathlib import Path

# Bootstrap the shared lib + sibling check modules onto sys.path before they are
# imported (inside the functions below). Fail loud if the shared lib is missing.
_SCRIPTS = Path(__file__).resolve().parent
_LIB = _SCRIPTS.parents[2] / "lib"
if not _LIB.is_dir():
    sys.exit(f"claude-checkup: shared lib not found at {_LIB}")
for _entry in (str(_LIB), str(_SCRIPTS)):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)


def _load(path: Path) -> tuple[dict, str, str | None]:
    """Return (data, raw, error); a missing file is not an error."""
    try:
        if not stat.S_ISREG(path.stat().st_mode):
            raise OSError(errno.EINVAL, "not a regular file", str(path))
        raw = path.read_text(encoding="utf-8")
    except (FileNotFoundError, NotADirectoryError):
        return {}, "", None
    except (OSError, UnicodeDecodeError) as exc:
        return {}, "", f"unreadable: {exc}"
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError) as exc:
        return {}, "", f"invalid JSON: {exc}"
    if not isinstance(data, dict):
        return {}, "", "not a JSON object"
    return data, raw, None


def _merge(base: dict, overlay: dict) -> dict:
    merged = dict(base)
    merged.update(overlay)
    return merged


def _load_settings(config: Path, project_dir: Path) -> tuple[list, list, list]:
    """Return (per_file, problems, skipped) for every settings file."""
    from checks_security import _report_unparseable, settings_files
    from findings import Finding

    per_file = []
    problems: list[Finding] = []
    skipped = []
    for label, path in settings_files(config, project_dir):
        settings, raw, error = _load(path)
        per_file.append((label, settings, raw))
        if error is None:
            continue
        _report_unparseable(path, problems)
        if not any(entry["file"] == str(path) for entry in skipped):
            skipped.append({"file": str(path), "reason": error})
    return per_file, problems, skipped


def run(config: Path, project_dir: Path) -> dict:
    from checks_hooks import check_hooks
    from checks_permissions import check_permissions, check_unused_permissions
    from checks_security import check_mcp, check_secrets, check_settings_env, iter_mcp_sources
    from checks_settings import check_settings
    from findings import SEVERITIES, sort_findings, to_dict

    config, project_dir = config.absolute(), project_dir.absolute()
    per_file, problems, skipped = _load_settings(config, project_dir)
    g_settings, g_local, p_settings, p_local = (settings for _, settings, _ in per_file)

    deny_elsewhere = any((s.get("permissions") or {}).get("deny") for _, s, _ in per_file)

    findings = []
    for label, settings, raw in per_file:
        if not settings:
            continue
        findings += check_permissions(settings, label, raw, deny_elsewhere=deny_elsewhere)
        findings += check_hooks(settings, label, config, skipped, project_dir)
        findings += check_settings_env(settings, label)

    for label, servers in iter_mcp_sources(config, project_dir, problems):
        findings += check_mcp({"mcpServers": servers}, label)
    findings += problems

    findings += check_secrets(config, skipped)

    global_eff = _merge(g_settings, g_local)
    project_eff = _merge(p_settings, p_local)
    overlays = [("project", project_eff)] if project_eff else []
    findings += check_settings(global_eff, overlays)

    global_allow = (global_eff.get("permissions") or {}).get("allow", []) or []
    findings += check_unused_permissions(global_allow, config)

    ordered = sort_findings(findings)
    summary = {sev: sum(1 for f in ordered if f.severity == sev) for sev in SEVERITIES}
    return {
        "audit": "config",
        "scanned": {"config_dir": str(config), "project_dir": str(project_dir), "skipped": skipped},
        "findings": [to_dict(f) for f in ordered],
        "summary": summary,
    }


def main() -> int:
    from claude_paths import config_dir

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config-dir", type=Path, default=config_dir(),
                        help="Claude config dir (default: $CLAUDE_CONFIG_DIR or ~/.claude)")
    parser.add_argument("--project-dir", type=Path, default=Path.cwd(),
                        help="repo whose .claude/ holds project settings (default: cwd)")
    args = parser.parse_args()
    json.dump(run(args.config_dir, args.project_dir), sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
