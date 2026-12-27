"""Secret scanning and risky MCP-server configuration.

One secret-pattern list is shared by the CLAUDE.md scan and the mcpServers.env
scan, so a Bearer/Google key is flagged wherever it appears (the old scan.py
used a narrower pattern set for env than for CLAUDE.md).
"""

from __future__ import annotations

import json
import re
import stat
from collections.abc import Iterator
from pathlib import Path

from findings import Finding
from plugins import enumerate_plugins, read_installed_plugins

SECRET_PATTERNS = (
    (re.compile(r"sk-ant-[a-zA-Z0-9_-]{20,}"), "Anthropic API key"),
    (re.compile(r"ghp_[a-zA-Z0-9]{36}"), "GitHub personal access token"),
    (re.compile(r"github_pat_[a-zA-Z0-9_]{20,}"), "GitHub fine-grained PAT"),
    (re.compile(r"AKIA[A-Z0-9]{16}"), "AWS access key"),
    (re.compile(r"AIza[a-zA-Z0-9_-]{35}"), "Google API key"),
    (re.compile(r"Bearer\s+[a-zA-Z0-9_.-]{20,}"), "Bearer token"),
)
_URL_EXEC = re.compile(r"(curl|wget)\s+.*\|\s*(sh|bash)", re.IGNORECASE)


def find_secret(text: str) -> str | None:
    for pattern, label in SECRET_PATTERNS:
        if pattern.search(text):
            return label
    return None


def check_mcp(settings: dict, source: str) -> list[Finding]:
    findings: list[Finding] = []
    for name, config in (settings.get("mcpServers") or {}).items():
        if not isinstance(config, dict):
            continue
        cmd = config.get("command", "")
        args = config.get("args", []) or []
        if "npx" in cmd and "-y" in args:
            findings.append(Finding("HIGH", f"MCP server '{name}' uses npx -y (auto-installs unreviewed)",
                                    "Install the package explicitly, then drop -y", source, audit="config"))
        if any("0.0.0.0" in str(part) for part in [cmd, *args]):
            findings.append(Finding("HIGH", f"MCP server '{name}' binds to 0.0.0.0 (network-exposed)",
                                    "Bind to 127.0.0.1/localhost", source, audit="config"))
        for key, val in (config.get("env") or {}).items():
            label = find_secret(val) if isinstance(val, str) else None
            if label:
                findings.append(Finding("CRITICAL", f"MCP server '{name}' has a hardcoded {label} in env.{key}",
                                        "Reference an environment variable instead", source, audit="config"))
    return findings


def check_settings_env(settings: dict, source: str) -> list[Finding]:
    env = settings.get("env")
    if not isinstance(env, dict):
        return []
    findings: list[Finding] = []
    for key, val in env.items():
        label = find_secret(val) if isinstance(val, str) else None
        if label:
            findings.append(Finding("CRITICAL", f"hardcoded {label} in env.{key}",
                                    "Reference an environment variable instead", source, audit="config"))
    return findings


def _report_unparseable(path: Path, problems: list[Finding]) -> None:
    finding = Finding("HIGH", "audit input unparseable; results incomplete",
                      "Repair the file, then re-run the audit", str(path), audit="config")
    if finding not in problems:
        problems.append(finding)


def _read_object(path: Path, problems: list[Finding]) -> dict | None:
    try:
        if not stat.S_ISREG(path.stat().st_mode):
            raise ValueError("not a regular file")  # opening a FIFO would block
        data = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, NotADirectoryError):
        return None
    except (OSError, ValueError, RecursionError):
        data = None
    if not isinstance(data, dict):
        _report_unparseable(path, problems)
        return None
    return data


def settings_files(config: Path, project_dir: Path) -> list[tuple[str, Path]]:
    return [
        ("global settings.json", config / "settings.json"),
        ("global settings.local.json", config / "settings.local.json"),
        ("project .claude/settings.json", project_dir / ".claude" / "settings.json"),
        ("project .claude/settings.local.json", project_dir / ".claude" / "settings.local.json"),
    ]


def _mcp_containers(config: Path, project_dir: Path, problems: list[Finding]) -> Iterator[tuple[str, dict]]:
    """Yield (source_label, object that may hold mcpServers) for every definition source."""
    for label, path in settings_files(config, project_dir):
        yield label, _read_object(path, problems) or {}

    home = Path.home()
    claude_json = (home if config == home / ".claude" else config) / ".claude.json"
    data = _read_object(claude_json, problems) or {}
    yield ".claude.json", data
    projects = data.get("projects")
    if isinstance(projects, dict):
        for project_path, entry in sorted(projects.items()):
            if isinstance(entry, dict):
                yield f".claude.json projects[{project_path}]", entry

    yield "project .mcp.json", _read_object(project_dir / ".mcp.json", problems) or {}

    manifest = config / "plugins" / "installed_plugins.json"
    installed = _read_object(manifest, problems)
    if installed is None:
        return
    if not isinstance(installed.get("plugins", {}), dict):
        _report_unparseable(manifest, problems)
        return
    records = {}
    for key, record in read_installed_plugins(config).items():
        if isinstance(record, dict) and isinstance(record.get("version"), (str, type(None))):
            records[key] = record
        else:
            _report_unparseable(manifest, problems)
    for info in enumerate_plugins(config / "plugins" / "cache", records):
        if info.active_version is None:
            continue
        path = info.cache_dir / info.active_version / ".claude-plugin" / "plugin.json"
        # cache_dir is <cache>/<marketplace>/<name>
        label = f"plugin:{info.cache_dir.name}@{info.cache_dir.parent.name}"
        yield label, _read_object(path, problems) or {}


def _drop_malformed(servers: dict, label: str, problems: list[Finding]) -> dict:
    """Report wrongly typed server fields and drop them, so the rest is still checked."""
    cleaned = {}
    for name, entry in servers.items():
        if not isinstance(entry, dict):
            problems.append(Finding("HIGH", f"MCP server '{name}' is not an object; results incomplete",
                                    "Fix the server definition, then re-run the audit", label, audit="config"))
            continue
        bad = [field for field, kind in (("command", str), ("args", (list, type(None))), ("env", (dict, type(None))))
               if field in entry and not isinstance(entry[field], kind)]
        if bad:
            problems.append(Finding("HIGH", f"MCP server '{name}' has malformed {', '.join(bad)}; results incomplete",
                                    "Fix the server definition, then re-run the audit", label, audit="config"))
            entry = {key: val for key, val in entry.items() if key not in bad}
        cleaned[name] = entry
    return cleaned


def iter_mcp_sources(config: Path, project_dir: Path, problems: list[Finding]) -> Iterator[tuple[str, dict]]:
    """Yield (source_label, servers) per non-empty mcpServers; record bad inputs in problems."""
    for label, data in _mcp_containers(config, project_dir, problems):
        servers = data.get("mcpServers")
        if servers is None:
            continue
        if not isinstance(servers, dict):
            problems.append(Finding("INFO", "mcpServers is not an inline object; not scanned",
                                    "Check the referenced servers by hand", label, audit="config"))
        elif servers:
            yield label, _drop_malformed(servers, label, problems)


def check_secrets(config: Path, skipped: list[dict] | None = None) -> list[Finding]:
    findings: list[Finding] = []
    md_files = [config / "CLAUDE.md", *sorted(config.glob("projects/*/CLAUDE.md"))]
    for md in md_files:
        try:
            lines = md.read_text(encoding="utf-8").splitlines()
        except (FileNotFoundError, NotADirectoryError):
            continue
        except (OSError, UnicodeDecodeError) as exc:
            findings.append(Finding("INFO", "could not scan for secrets; scan incomplete",
                                    "", str(md), audit="config"))
            if skipped is not None:
                skipped.append({"file": str(md), "reason": f"unreadable: {exc}"})
            continue
        src = str(md)
        for i, line in enumerate(lines, 1):
            label = find_secret(line)
            if label:
                findings.append(Finding("CRITICAL", f"hardcoded {label} in CLAUDE.md",
                                        "Remove the secret; use an environment variable", src, i, "config"))
            if _URL_EXEC.search(line):
                findings.append(Finding("HIGH", "instruction pipes a downloaded script into a shell",
                                        "Download and review scripts before executing", src, i, "config"))
    return findings
