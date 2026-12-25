"""Tests for the transcript mining and metrics of audit_spend."""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from spend_fixtures import (
    HAIKU,
    OPUS,
    SONNET,
    Sandbox,
    make_sandbox,
    row,
    stamp,
    usage,
)

WEIGHTS = {"input": 15, "output": 75, "cache_read": 1.5, "cache_write": 18.75}
CLASSES = ("input", "output", "cache_read", "cache_write")


@pytest.fixture
def box(tmp_path: Path, monkeypatch, capsys) -> Sandbox:
    return make_sandbox(tmp_path, monkeypatch, capsys)


def _cost(inp: int, out: int, read: int, write: int) -> float:
    return inp * 15 + out * 75 + read * 1.5 + write * 18.75


M1 = (1000, 200, 4000, 800)
M2 = (100, 100, 100, 100)
M3 = (500, 50, 2000, 400)
M4 = (3000, 1000, 10000, 2000)
M5 = (10, 20, 30, 40)
ALL = sum(_cost(*t) for t in (M1, M2, M3, M4, M5))


def _known(box: Sandbox) -> dict:
    box.write(
        "-proj-alpha",
        "s1.jsonl",
        [row("m1", usage(*M1), OPUS), row("m2", usage(*M2), SONNET)],
    )
    box.write(
        "-proj-alpha",
        "s1/subagents/deep/agent-1.jsonl",
        [row("m3", usage(*M3), HAIKU, sidechain=True)],
    )
    box.write("-proj-beta", "s2.jsonl", [row("m4", usage(*M4), SONNET)])
    box.write("-proj-beta", "s3.jsonl", [row("m5", usage(*M5), SONNET)])
    return box.scan("--json-only")


def test_output_reports_audit_name_scan_counts_and_utc_date(box: Sandbox) -> None:
    before = datetime.now(timezone.utc).date().isoformat()
    result = _known(box)
    after = datetime.now(timezone.utc).date().isoformat()

    assert result["audit"] == "spend"
    assert set(result) == {"audit", "scanned", "findings", "summary", "metrics"}
    scanned = result["scanned"]
    assert Path(scanned.pop("config_dir")).resolve() == box.config.resolve()
    assert scanned.pop("as_of") in (before, after)
    assert scanned == {
        "days": 14,
        "projects": 2,
        "files": 4,
        "sessions": 3,
        "turns": 5,
        "unparseable_lines": 0,
        "invalid_usage_rows": 0,
        "unreadable_files": [],
    }
    assert box.scan("--json-only", "--days", "30")["scanned"]["days"] == 30


def test_totals_and_weighted_shares_per_token_class(box: Sandbox) -> None:
    metrics = _known(box)["metrics"]

    assert metrics["totals"] == {
        "input": 4610,
        "output": 1370,
        "cache_read": 16130,
        "cache_write": 3340,
    }
    expected = {name: metrics["totals"][name] * WEIGHTS[name] / ALL for name in CLASSES}
    assert metrics["weighted_shares"] == pytest.approx(expected)


def test_model_mix_and_sidechain_split(box: Sandbox) -> None:
    metrics = _known(box)["metrics"]

    mix = metrics["model_mix"]
    assert set(mix) == {OPUS, SONNET, HAIKU}
    assert {m: v["turns"] for m, v in mix.items()} == {OPUS: 1, SONNET: 3, HAIKU: 1}
    assert [mix[m]["share"] for m in (OPUS, SONNET, HAIKU)] == pytest.approx([0.2, 0.6, 0.2])
    assert metrics["sidechain"]["turns"] == 1
    assert metrics["sidechain"]["turn_share"] == pytest.approx(0.2)
    assert metrics["sidechain"]["weighted_share"] == pytest.approx(_cost(*M3) / ALL)


def test_sessions_and_projects_are_ranked_and_subagents_join_parent(box: Sandbox) -> None:
    metrics = _known(box)["metrics"]

    top = metrics["top_sessions"]
    assert [(s["session"], s["project"], s["turns"]) for s in top] == [
        ("s2", "-proj-beta", 1),
        ("s1", "-proj-alpha", 3),
        ("s3", "-proj-beta", 1),
    ]
    s1 = _cost(*M1) + _cost(*M2) + _cost(*M3)
    assert [s["share"] for s in top] == pytest.approx(
        [_cost(*M4) / ALL, s1 / ALL, _cost(*M5) / ALL]
    )
    assert top[0]["weighted_cost"] / top[1]["weighted_cost"] == pytest.approx(_cost(*M4) / s1)
    projects = metrics["projects"]
    assert [(p["project"], p["sessions"], p["turns"]) for p in projects] == [
        ("-proj-beta", 2, 2),
        ("-proj-alpha", 1, 3),
    ]
    assert [p["share"] for p in projects] == pytest.approx(
        [(_cost(*M4) + _cost(*M5)) / ALL, s1 / ALL]
    )


def test_top_sessions_keeps_only_the_five_largest(box: Sandbox) -> None:
    for n, size in enumerate([3, 7, 1, 6, 2, 5, 4]):
        box.write("-p", f"s{n}.jsonl", [row(f"m{n}", usage(inp=size * 100))])

    top = box.scan("--json-only")["metrics"]["top_sessions"]

    assert [s["session"] for s in top] == ["s1", "s3", "s5", "s6", "s0"]


@pytest.mark.parametrize(("count", "median", "p90"), [(11, 600, 1000), (10, 550, 900)])
def test_first_turn_median_and_nearest_rank_p90(
    box: Sandbox, count: int, median: int, p90: int
) -> None:
    for n in range(count, 0, -1):
        first = row(f"first-{n}", usage(inp=n * 50, read=n * 30, write=n * 20, out=9999))
        later = row(f"later-{n}", usage(inp=999_999))
        box.write("-p", f"s{n:02d}.jsonl", [first, later])

    context = box.scan("--json-only")["metrics"]["first_turn_context"]

    assert context == {"count": count, "median": median, "p90": p90}


def test_sidechain_only_session_is_split_out_but_has_no_first_turn(box: Sandbox) -> None:
    box.write("-p", "main.jsonl", [row("m1", usage(inp=700))])
    box.write("-p", "side.jsonl", [row("m2", usage(inp=90_000), sidechain=True)])
    box.write("-p", "orphan/subagents/a.jsonl", [row("m3", usage(inp=80_000))])

    metrics = box.scan("--json-only")["metrics"]

    assert metrics["sidechain"]["turns"] == 1
    assert metrics["first_turn_context"] == {"count": 1, "median": 700, "p90": 700}


def test_first_turn_skips_leading_sidechain_and_synthetic_rows(box: Sandbox) -> None:
    box.write(
        "-p",
        "s.jsonl",
        [
            row("x1", usage(inp=5), "<synthetic>"),
            row("x2", usage(inp=40_000), sidechain=True),
            row("x3", usage(inp=300)),
        ],
    )

    result = box.scan("--json-only")

    assert result["metrics"]["first_turn_context"]["median"] == 300
    assert result["scanned"]["turns"] == 2
    assert "<synthetic>" not in result["metrics"]["model_mix"]
    assert result["scanned"]["invalid_usage_rows"] == 0


def test_no_first_turn_when_session_booted_before_the_window(box: Sandbox) -> None:
    old = row("old", usage(inp=111), age=timedelta(days=20))
    box.write("-p", "s.jsonl", [old, row("new", usage(inp=222))])

    result = box.scan("--json-only")

    assert result["metrics"]["totals"]["input"] == 222
    assert result["metrics"]["first_turn_context"] == {"count": 0, "median": None, "p90": None}


def test_repeated_message_id_counts_once_and_last_row_wins(box: Sandbox) -> None:
    box.write(
        "-p",
        "s.jsonl",
        [
            row("same", usage(inp=10, out=1)),
            row("same", usage(inp=10, out=50)),
            row(None, usage(inp=7)),
            row(None, usage(inp=7)),
        ],
    )

    result = box.scan("--json-only")

    assert result["scanned"]["turns"] == 3
    assert result["metrics"]["totals"]["input"] == 24
    assert result["metrics"]["totals"]["output"] == 50


def test_resumed_copy_is_not_counted_again_and_first_sorted_file_owns_it(box: Sandbox) -> None:
    box.write("-p", "b.jsonl", [row("shared", usage(inp=900)), row("own", usage(inp=5))])
    box.write("-p", "a.jsonl", [row("shared", usage(inp=100))])

    result = box.scan("--json-only")

    assert result["scanned"]["turns"] == 2
    assert result["metrics"]["totals"]["input"] == 105


@pytest.mark.parametrize(
    ("args", "expected"), [((), 101), (("--days", "30"), 111), (("--days", "1"), 100)]
)
def test_window_keeps_turns_by_their_own_timestamp(
    box: Sandbox, args: tuple, expected: int
) -> None:
    turns = [
        row("a", usage(inp=10), age=timedelta(days=20)),
        row("b", usage(inp=1), age=timedelta(days=13)),
    ]
    box.write("-p", "s.jsonl", turns)
    box.write("-p", "today.jsonl", [row("c", usage(inp=100))])

    assert box.scan("--json-only", *args)["metrics"]["totals"]["input"] == expected


def test_files_last_modified_before_the_window_are_not_read(box: Sandbox) -> None:
    box.write("-old", "s.jsonl", [row("a", usage(inp=10))], age_days=20)
    box.write("-new", "s2.jsonl", [row("b", usage(inp=3))])

    result = box.scan("--json-only")

    assert result["metrics"]["totals"]["input"] == 3
    assert result["scanned"]["files"] == 1
    assert result["scanned"]["projects"] == 1
    assert box.scan("--json-only", "--days", "30")["metrics"]["totals"]["input"] == 13


@pytest.fixture
def far_from_utc(monkeypatch):
    monkeypatch.setenv("TZ", "Etc/GMT+12")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


def test_naive_timestamps_count_as_utc(box: Sandbox, far_from_utc) -> None:
    inside = row("in", usage(inp=4))
    inside["timestamp"] = stamp(timedelta(hours=23), naive=True)
    outside = row("out", usage(inp=900))
    outside["timestamp"] = stamp(timedelta(hours=25), naive=True)
    box.write("-p", "s.jsonl", [inside, outside])

    assert box.scan("--json-only", "--days", "1")["metrics"]["totals"]["input"] == 4


def test_scan_of_a_large_window_completes_in_under_60_seconds(box: Sandbox) -> None:
    for f in range(100):
        rows = [row(f"m{f}-{n}", usage(1, 2, 3, 4)) for n in range(1000)]
        box.write(f"-p{f % 5}", f"s{f}.jsonl", rows)

    started = time.monotonic()
    result = box.scan("--json-only")

    assert time.monotonic() - started < 60
    assert result["scanned"]["turns"] == 100_000
    assert result["metrics"]["totals"]["cache_write"] == 400_000
