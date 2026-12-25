#!/usr/bin/env python3
"""Compare your own Claude Code hooks, wrappers and workflows with native twins."""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import threading
import urllib.request
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

# Bootstrap shared lib; fail loud if missing.
_LIB = Path(__file__).resolve().parents[3] / "lib"
if not _LIB.is_dir():
    sys.exit(f"claude-checkup: shared lib not found at {_LIB}")
if str(_LIB) not in sys.path:
    sys.path.insert(0, str(_LIB))

from claude_paths import config_dir
from findings import SEVERITIES, Finding, sort_findings, to_dict

DEFAULT_REGISTER = Path(__file__).resolve().parents[1] / "references" / "parity-register.json"
SCHEMA_URL = "https://www.schemastore.org/claude-code-settings.json"
SCHEMA_MAX_BYTES = 2_000_000
SCHEMA_DEADLINE_S = 30
SCRIPT_SUFFIXES = (".py", ".js", ".mjs", ".sh")
REQUIRED = ("component", "twin", "verdict")
PROBES = ("setting", "env", "min_version")
RECOMMENDATION = {"none": "keep", "partial": "stop-extending", "full": "fold"}
COLUMNS = ("component", "twin", "live", "available", "verdict", "recommendation")
YES_NO = {True: "yes", False: "no", None: "-"}
ARTIFACT_HINT = "add artifact globs before tracking this tombstone"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse redirects: the default handler reads their body without a limit."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def parse_version(text: str) -> tuple[int, int, int]:
    """First X.Y.Z in `text`."""
    match = re.search(r"(\d+)\.(\d+)\.(\d+)", text)
    if match is None:
        raise ValueError(f"no X.Y.Z version in {text!r}")
    major, minor, patch = match.groups()
    return int(major), int(minor), int(patch)


def claude_version() -> tuple[int, int, int]:
    result = subprocess.run(
        ["claude", "--version"], capture_output=True, text=True, timeout=30, check=True)
    return parse_version(result.stdout)


def _parse_json(content: bytes, source: object) -> object:
    try:
        return json.loads(content.decode("utf-8"))
    except (ValueError, RecursionError) as error:
        raise ValueError(f"{source}: {error}") from error


def _entry_error(entry: object) -> str | None:
    """What is wrong with one register entry; None when it is valid."""
    if not isinstance(entry, dict):
        return "not an object"
    unknown = sorted(set(entry) - {*REQUIRED, *PROBES})
    if unknown:
        return f"unknown fields {unknown}"
    missing = [key for key in REQUIRED if key not in entry]
    if missing:
        return f"missing fields {missing}"
    if entry["verdict"] not in tuple(RECOMMENDATION):
        return f"verdict {entry['verdict']!r} is not one of {list(RECOMMENDATION)}"
    has_twin = entry["verdict"] != "none"
    texts = [key for key in ("component", "twin", *PROBES) if key in entry]
    if entry["twin"] is None and not has_twin:
        texts.remove("twin")
    for key in texts:
        if not isinstance(entry[key], str) or not entry[key]:
            return f"{key} is not a non-empty string"
    if "min_version" in entry and not re.fullmatch(r"\d+\.\d+\.\d+", entry["min_version"]):
        return f"min_version {entry['min_version']!r} is not X.Y.Z"
    if has_twin and not any(key in entry for key in PROBES):
        return f"verdict {entry['verdict']} needs one of {list(PROBES)}"
    return None


def load_register(path: Path) -> list[dict]:
    entries = _parse_json(path.read_bytes(), path)
    if not isinstance(entries, list):
        raise ValueError(f"{path}: not a JSON list")
    seen = set()
    for number, entry in enumerate(entries, start=1):
        problem = _entry_error(entry)
        if problem is None and entry["component"] in seen:
            problem = f"duplicate component {entry['component']!r}"
        if problem is not None:
            raise ValueError(f"{path}: entry {number}: {problem}")
        seen.add(entry["component"])
    return entries


def _fetch_schema() -> bytes:
    """Schema bytes from SCHEMA_URL; the deadline bounds DNS, connect and body together."""
    outcome = {}

    def work() -> None:
        try:
            with _OPENER.open(SCHEMA_URL, timeout=20) as response:
                outcome["content"] = response.read(SCHEMA_MAX_BYTES + 1)
        except Exception as error:  # handed to the caller, which raises it
            outcome["error"] = error

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    thread.join(SCHEMA_DEADLINE_S)
    if thread.is_alive():
        raise ValueError(f"{SCHEMA_URL}: no complete answer in {SCHEMA_DEADLINE_S} s")
    if "error" in outcome:
        raise ValueError(f"{SCHEMA_URL}: {outcome['error']}") from outcome["error"]
    return outcome["content"]


def load_schema(path: Path | None) -> dict:
    """Settings schema from `path`, or from SCHEMA_URL when `path` is None."""
    if path is None:
        source, content = SCHEMA_URL, _fetch_schema()
    else:
        source = path
        with path.open("rb") as handle:
            content = handle.read(SCHEMA_MAX_BYTES + 1)
    if len(content) > SCHEMA_MAX_BYTES:
        raise ValueError(f"{source}: larger than {SCHEMA_MAX_BYTES} bytes")
    schema = _parse_json(content, source)
    if not isinstance(schema, dict) or not isinstance(schema.get("properties"), dict):
        raise ValueError(f"{source}: no object 'properties'")
    return schema


def _hook_commands(settings: dict) -> Iterator[str]:
    """Every hook command string; wrongly shaped nodes are skipped."""
    events = settings.get("hooks")
    for entries in events.values() if isinstance(events, dict) else ():
        for entry in entries if isinstance(entries, list) else ():
            if not isinstance(entry, dict):
                continue
            nested = entry.get("hooks")
            for node in [entry, *(nested if isinstance(nested, list) else ())]:
                command = node.get("command") if isinstance(node, dict) else None
                if isinstance(command, str):
                    yield command


def _tokens(command: str) -> list[str]:
    lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        return list(lexer)
    except ValueError:
        return command.split()


def live_components(config: Path) -> dict[str, list[str]]:
    """Hook scripts and workflows in `config`: base name -> sorted sources."""
    sources = []
    for name in ("settings.json", "settings.local.json"):
        path = config / name
        try:
            content = path.read_bytes()
        except FileNotFoundError:
            continue
        settings = _parse_json(content, path)
        if not isinstance(settings, dict):
            raise ValueError(f"{path}: not a JSON object")
        sources += [token for command in _hook_commands(settings)
                    for token in _tokens(command) if token.endswith(SCRIPT_SUFFIXES)]
    try:
        with os.scandir(config / "workflows") as items:
            sources += [item.path for item in items
                        if item.name.endswith(".workflow.js") and item.is_file()]
    except FileNotFoundError:
        pass  # no workflows dir, no workflows
    live = {}
    for source in sorted(set(sources)):
        live.setdefault(source.rsplit("/", 1)[-1], []).append(source)
    return live


def is_available(entry: dict, schema: dict, version: tuple) -> bool:
    """True when the entry declares a probe and every declared probe passes."""
    properties = schema["properties"]
    checks = []
    if "setting" in entry:
        checks.append(entry["setting"] in properties)
    if "env" in entry:
        block = properties.get("env")
        names = block.get("properties") if isinstance(block, dict) else None
        checks.append(isinstance(names, dict) and entry["env"] in names)
    if "min_version" in entry:
        checks.append(version >= parse_version(entry["min_version"]))
    return bool(checks) and all(checks)


def _row(entry: dict, live: dict, schema: dict, version: tuple) -> dict:
    component, twin = entry["component"], entry["twin"]
    available = is_available(entry, schema, version)
    verdict = entry["verdict"] if available else "none"
    tombstone = None
    if verdict == "full":
        tombstone = {"name": component, "decided_on": "<date of fold>", "successor": twin,
                     "artifacts": live.get(component, [])}
    return {
        "component": component,
        "twin": twin,
        "available": available,
        # A free label has no file to look for, so its live state is unknown.
        "live": component in live if component.endswith(SCRIPT_SUFFIXES) else None,
        "verdict": verdict,
        "recommendation": RECOMMENDATION[verdict],
        "tombstone": tombstone,
    }


def _row_finding(row: dict) -> Finding | None:
    component, twin = row["component"], row["twin"]
    if row["recommendation"] == "keep":
        return None
    if row["recommendation"] == "fold":
        title = f"fold candidate: {component} -> {twin}"
        fix = f"Fold it into {twin}; record the tombstone."
    else:
        title = f"stop extending: {component} has a partial twin in {twin}"
        fix = f"Add no new features; use {twin} for new needs."
    if row["live"] is False:
        return Finding(
            "INFO", f"registered component not found in the config surface: {component}",
            f"If it still runs, for example from a dispatcher: {fix[0].lower()}{fix[1:]}",
            audit="native-parity")
    return Finding("LOW", title, fix, audit="native-parity")


def build_report(register: list[dict], live: dict, schema: dict, version: tuple) -> dict:
    rows = [_row(entry, live, schema, version) for entry in register]
    registered = {entry["component"] for entry in register}
    unclassified = [{"component": name, "sources": live[name]}
                    for name in sorted(set(live) - registered)]
    findings = [finding for finding in map(_row_finding, rows) if finding is not None]
    findings += [
        Finding("INFO", f"unclassified bespoke component: {item['component']}",
                "Add it to the parity register.", file=item["sources"][0],
                audit="native-parity")
        for item in unclassified]
    return {
        "audit": "native-parity",
        "claude_version": ".".join(map(str, version)),
        "components": rows,
        "unclassified": unclassified,
        "findings": [to_dict(finding) for finding in sort_findings(findings)],
    }


def _one_line(value: object) -> str:
    return " ".join(str(value).splitlines())


def _table_line(cells: tuple) -> str:
    return "| " + " | ".join(_one_line(cell).replace("|", "\\|") for cell in cells) + " |"


def _finding_line(finding: dict) -> str:
    file = f" ({finding['file']})" if finding["file"] else ""
    fix = f" — {finding['fix']}" if finding["fix"] else ""
    return _one_line(f"- [{finding['severity']}] {finding['title']}{file}{fix}")


def _render(report: dict) -> str:
    rows, unclassified = report["components"], report["unclassified"]
    lines = [f"Native parity: Claude Code {report['claude_version']}", "",
             _table_line(COLUMNS), "|" + " --- |" * len(COLUMNS)]
    lines += [_table_line((row["component"], "-" if row["twin"] is None else row["twin"],
                           YES_NO[row["live"]], YES_NO[row["available"]],
                           row["verdict"], row["recommendation"])) for row in rows]
    lines += [_table_line((item["component"], "-", "-", "-", "unclassified", "-"))
              for item in unclassified]
    lines.append("")
    for tombstone in (row["tombstone"] for row in rows if row["tombstone"]):
        lines.append(json.dumps(tombstone))
        if not tombstone["artifacts"]:
            lines.append(ARTIFACT_HINT)
    lines += [_finding_line(finding) for finding in report["findings"]]
    counts = Counter(finding["severity"] for finding in report["findings"])
    severities = ", ".join(f"{counts[name]} {name.lower()}" for name in SEVERITIES)
    lines.append(f"Summary: {severities}; "
                 f"{len(rows)} components, {len(unclassified)} unclassified")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, help="default: the config dir")
    parser.add_argument("--register", type=Path, default=DEFAULT_REGISTER)
    parser.add_argument("--schema", type=Path, help="default: fetch the published schema")
    parser.add_argument("--json-only", action="store_true")
    args = parser.parse_args(argv)

    try:
        register = load_register(args.register)
        live = live_components(args.config or config_dir())
        version = claude_version()
        report = build_report(register, live, load_schema(args.schema), version)
        # Inside the try: stdout may be unable to encode a label (UnicodeEncodeError).
        print(json.dumps(report) if args.json_only else _render(report))
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"audit-native-parity: {_one_line(error)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
