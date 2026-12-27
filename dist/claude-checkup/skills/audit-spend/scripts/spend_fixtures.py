"""Transcript builders and a sandboxed runner shared by the audit_spend tests."""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import audit_spend

OPUS = "claude-opus-4-1"
FABLE = "claude-fable-1"
SONNET = "claude-sonnet-4-5"
HAIKU = "claude-haiku-4-5"


def stamp(age: timedelta, naive: bool = False) -> str:
    """ISO timestamp `age` before the real current time, in UTC."""
    moment = datetime.now(timezone.utc) - age
    text = moment.strftime("%Y-%m-%dT%H:%M:%S.000")
    return text if naive else text + "Z"


def usage(inp: int = 0, out: int = 0, read: int = 0, write: int = 0) -> dict:
    return {
        "input_tokens": inp,
        "output_tokens": out,
        "cache_read_input_tokens": read,
        "cache_creation_input_tokens": write,
    }


def row(
    msg_id: str | None,
    tokens: object,
    model: str = SONNET,
    age: timedelta = timedelta(hours=1),
    sidechain: bool = False,
) -> dict:
    message = {"role": "assistant", "model": model, "usage": tokens}
    if msg_id is not None:
        message["id"] = msg_id
    return {
        "type": "assistant",
        "isSidechain": sidechain,
        "timestamp": stamp(age),
        "message": message,
    }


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

    def spread(self, count: int) -> None:
        """`count` one-turn sessions of equal cost in one project."""
        for n in range(count):
            turn = row(f"spread-{n}", usage(inp=1_000))
            self.write("-spread", f"even-{n:02d}.jsonl", [turn])

    def run(self, *args: str) -> tuple:
        code = audit_spend.main(list(args))
        captured = self.capsys.readouterr()
        return code, captured.out, captured.err

    def scan(self, *args: str) -> dict:
        code, out, err = self.run(*args)
        assert code == 0, err
        return json.loads(out)

    def reports(self) -> list:
        return sorted(self.work.rglob("*.md"))


def make_sandbox(tmp_path: Path, monkeypatch, capsys) -> Sandbox:
    box = Sandbox(tmp_path, capsys)
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(box.config))
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    monkeypatch.chdir(box.work)
    return box
