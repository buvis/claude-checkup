"""Transcript builders and a sandboxed runner shared by the audit_frictions tests."""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import audit_frictions

NOT_READ = (
    "<tool_use_error>File has not been read yet. "
    "Read it first before writing to it.</tool_use_error>"
)
MODIFIED = (
    "<tool_use_error>File has been modified since read, either by the user or by a linter. "
    "Read it again before attempting to write it.</tool_use_error>"
)
CACHE = "/Users/x/.claude/plugins/cache/buvis-plugins"


def hook(command: str, message: str, tool: str = "Bash") -> str:
    return f"PreToolUse:{tool} hook error: [{command}]: {message}"


HEAD_BLOCK = hook(
    f"python3 {CACHE}/aegis/0.4.1/hooks/prefer_tools.py",
    "Blocked bash `head`. On a file, use the Read tool with offset/limit.",
)
CAT_BLOCK = hook(
    f"python3 {CACHE}/aegis/0.5.0/hooks/dispatch.py",
    "Use the Read tool, or pass the filename straight to the next tool "
    "(e.g. `jq '...' file`).\nBlocked bash `cat`. This applies inside pipes.",
)
COMMIT_BLOCK = hook(
    f"python3 {CACHE}/aegis/0.4.1/hooks/validate_commit_msg.py",
    "BLOCKED: commit message contains forbidden boilerplate",
)
WARDEN_BLOCK = "PreToolUse:Bash hook error: [warden] blocked rm: Recursive delete"


def stamp(age: timedelta) -> str:
    """ISO timestamp `age` before the real current time, in UTC."""
    moment = datetime.now(timezone.utc) - age
    return moment.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def use(
    tool_id: str,
    name: str,
    path: str | None = None,
    age: timedelta = timedelta(hours=1),
) -> dict:
    """An assistant row that holds one tool_use block."""
    key = "notebook_path" if name == "NotebookEdit" else "file_path"
    block = {"type": "tool_use", "id": tool_id, "name": name, "input": {}}
    if path is not None:
        block["input"] = {key: path}
    return {
        "type": "assistant",
        "timestamp": stamp(age),
        "message": {"role": "assistant", "content": [block]},
    }


def result(
    tool_id: str | None,
    content: object,
    is_error: object = True,
    age: timedelta = timedelta(hours=1),
) -> dict:
    """A user row that holds one tool_result block."""
    block = {"type": "tool_result", "content": content, "is_error": is_error}
    if tool_id is not None:
        block["tool_use_id"] = tool_id
    return {
        "type": "user",
        "timestamp": stamp(age),
        "message": {"role": "user", "content": [block]},
    }


def failed(tool_id: str, name: str, error: object, path: str | None = None) -> list:
    """A tool call and its error result."""
    return [use(tool_id, name, path), result(tool_id, error)]


def repeat(
    prefix: str, count: int, name: str, error: str, path: str | None = None
) -> list:
    """`count` failed calls with ids unique under `prefix`."""
    rows = []
    for n in range(count):
        rows.extend(failed(f"{prefix}-{n}", name, error, path))
    return rows


class Sandbox:
    """A throwaway Claude config dir and working directory."""

    def __init__(self, root: Path, capsys) -> None:
        self.config = root / "cfg"
        self.work = root / "work"
        self.capsys = capsys
        (self.config / "projects").mkdir(parents=True)
        self.work.mkdir()

    def write(self, project: str, relpath: str, rows: list, age_days: float = 0) -> Path:
        """Write a transcript; str rows go in verbatim, dict rows as JSON."""
        path = self.config / "projects" / project / relpath
        path.parent.mkdir(parents=True, exist_ok=True)
        lines = [r if isinstance(r, str) else json.dumps(r) for r in rows]
        path.write_text("".join(line + "\n" for line in lines), encoding="utf-8")
        if age_days:
            then = time.time() - age_days * 86400
            os.utime(path, (then, then))
        return path

    def run(self, *args: str) -> tuple:
        try:
            code = audit_frictions.main(list(args))
        except SystemExit as stop:
            code = stop.code
        captured = self.capsys.readouterr()
        return code, captured.out, captured.err

    def scan(self, *args: str) -> dict:
        code, out, err = self.run(*args)
        assert code == 0, err
        return json.loads(out)

    def metrics(self, *args: str) -> dict:
        return self.scan("--json-only", *args)["metrics"]

    def report(self) -> str:
        """Run without --json-only and return the text of the written report."""
        code, _, err = self.run()
        assert code == 0, err
        (path,) = self.work.rglob("*.md")
        return path.read_text(encoding="utf-8")

    def reports(self) -> list:
        return sorted(self.work.rglob("*.md"))


def make_sandbox(tmp_path: Path, monkeypatch, capsys) -> Sandbox:
    box = Sandbox(tmp_path, capsys)
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(box.config))
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    monkeypatch.chdir(box.work)
    return box
