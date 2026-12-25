"""Tests for the settings loader's error channel and the report's scanned.skipped list."""

import builtins
import json
import sys
from pathlib import Path

import pytest

import audit_config
from test_audit_config import SETTINGS_FILES, UNPARSEABLE

pytestmark = pytest.mark.usefixtures("home")

NOT_OBJECT = "not a JSON object"
CUT_OFF = "invalid JSON: Expecting ',' delimiter: line 1 column 8 (char 7)"
BAD_START = "unreadable: 'utf-8' codec can't decode byte 0xff in position 0: invalid start byte"
BROKEN = [
    pytest.param(b'{"a": 1', CUT_OFF, id="cut-off"),
    pytest.param(b"", "invalid JSON: Expecting value: line 1 column 1 (char 0)", id="empty-file"),
    pytest.param(b"[]", NOT_OBJECT, id="empty-list"),
    pytest.param(b'[{"env": {}}]', NOT_OBJECT, id="list-of-objects"),
    pytest.param(b"null", NOT_OBJECT, id="null"),
    pytest.param(b'"{}"', NOT_OBJECT, id="string"),
    pytest.param(b'\xff\xfe{"env": {}}', BAD_START, id="bad-first-byte"),
    pytest.param(
        b'{"a": "\xe9"}',
        "unreadable: 'utf-8' codec can't decode byte 0xe9 in position 7: invalid continuation byte",
        id="bad-inner-byte",
    ),
]
# Checked through _load alone: a BROKEN row also runs once per settings file.
BROKEN_FOR_LOAD = [
    pytest.param(b"0", NOT_OBJECT, id="zero"),
    pytest.param(b"1.5", NOT_OBJECT, id="float"),
    pytest.param(b"true", NOT_OBJECT, id="true"),
    pytest.param(b"false", NOT_OBJECT, id="false"),
    pytest.param(b"{} x", "invalid JSON: Extra data: line 1 column 4 (char 3)", id="extra-data"),
    pytest.param(
        b'{\n  "a": 1,\n  "b" 2\n}',
        "invalid JSON: Expecting ':' delimiter: line 3 column 7 (char 18)",
        id="error-on-line-3",
    ),
]
DEEP = b"[" * 200000


@pytest.fixture
def config(tmp_path):
    return tmp_path / "claude"


@pytest.fixture
def project(tmp_path):
    return tmp_path / "repo"


@pytest.fixture
def refuse_read(monkeypatch):
    """Make every read of one path raise the given error; other paths read normally."""

    def _refuse_read(path, error):
        def refuse(real):
            def _open(target, *args, **kwargs):
                if str(target) == str(path):
                    raise error
                return real(target, *args, **kwargs)

            return _open

        # Refuse the read whichever file API is used; chmod would not stop root.
        for owner, name in ((Path, "read_text"), (Path, "read_bytes"), (Path, "open"), (builtins, "open")):
            monkeypatch.setattr(owner, name, refuse(getattr(owner, name)))

    return _refuse_read


def _unparseable(result):
    """Every unparseable-input finding, without the line, duplicates kept."""
    fields = ("severity", "title", "fix", "file", "audit")
    return [tuple(f[name] for name in fields) for f in result["findings"] if f["title"] == UNPARSEABLE]


def _finding(path):
    return ("HIGH", UNPARSEABLE, "Repair the file, then re-run the audit", str(path), "config")


def _skipped(result):
    return sorted(result["scanned"]["skipped"], key=lambda entry: entry["file"])


@pytest.mark.parametrize(
    ("raw", "data"),
    [
        ("{}", {}),
        ('{ "env": {"A": "1"},\n  "model": "caf\u00e9" }\n', {"env": {"A": "1"}, "model": "caf\u00e9"}),
    ],
)
def test_load_returns_data_and_exact_text_of_a_json_object(tmp_path, write, raw, data):
    path = tmp_path / "settings.json"
    write(path, raw.encode())

    assert audit_config._load(path) == (data, raw, None)


@pytest.mark.parametrize(("payload", "error"), BROKEN + BROKEN_FOR_LOAD)
def test_load_names_what_is_wrong_with_a_broken_file(tmp_path, write, payload, error):
    path = tmp_path / "settings.json"
    write(path, payload)

    assert audit_config._load(path) == ({}, "", error)


def test_load_reports_a_byte_order_mark_as_invalid_json(tmp_path, write):
    path = tmp_path / "settings.json"
    write(path, b"\xef\xbb\xbf{}")

    data, raw, error = audit_config._load(path)

    assert (data, raw) == ({}, "")
    assert error.startswith("invalid JSON: ")
    assert len(error) > len("invalid JSON: ")


@pytest.mark.parametrize(
    "payload",
    # Only an interpreter with the integer-string limit refuses the huge integer.
    (
        [pytest.param(b'{"n": ' + b"1" * 4301 + b"}", id="huge-integer")]
        if hasattr(sys, "get_int_max_str_digits")
        else []
    )
    + [pytest.param(DEEP, id="deep-nesting")],
)
def test_load_reports_json_beyond_parser_limits_as_invalid(tmp_path, write, payload):
    path = tmp_path / "settings.json"
    write(path, payload)

    data, raw, error = audit_config._load(path)

    assert (data, raw) == ({}, "")
    assert error.startswith("invalid JSON: ")
    assert len(error) > len("invalid JSON: ")


def test_load_stays_silent_when_the_file_is_missing(tmp_path, write):
    write(tmp_path / "settings.json.bak", b"{broken")
    write(tmp_path / "plain", b"{broken")

    assert audit_config._load(tmp_path / "settings.json") == ({}, "", None)
    assert audit_config._load(tmp_path / "plain" / "settings.json") == ({}, "", None)


def test_load_reports_a_directory_in_place_of_the_file(tmp_path):
    path = tmp_path / "settings.json"
    path.mkdir()

    data, raw, error = audit_config._load(path)

    assert (data, raw) == ({}, "")
    assert error.startswith("unreadable: ")
    assert str(path) in error


def test_load_reports_a_permission_error(tmp_path, write, refuse_read):
    denied, allowed = tmp_path / "denied.json", tmp_path / "allowed.json"
    write(denied, {"a": 1})
    write(allowed, {"b": 2})
    refuse_read(denied, PermissionError(13, "Permission denied", str(denied)))

    expected = f"unreadable: [Errno 13] Permission denied: '{denied}'"
    assert audit_config._load(denied) == ({}, "", expected)
    assert audit_config._load(allowed) == ({"b": 2}, '{"b": 2}', None)


def test_load_reports_a_disk_read_error(tmp_path, write, refuse_read):
    path = tmp_path / "settings.json"
    write(path, {"a": 1})
    refuse_read(path, OSError(5, "Input/output error", str(path)))

    assert audit_config._load(path) == ({}, "", f"unreadable: [Errno 5] Input/output error: '{path}'")


@pytest.mark.parametrize("relative", SETTINGS_FILES)
@pytest.mark.parametrize(("payload", "error"), BROKEN)
def test_run_lists_a_broken_settings_file_once_with_its_reason(
    config, project, tmp_path, relative, payload, error, write
):
    broken = tmp_path / relative
    write(broken, payload)

    result = audit_config.run(config, project)

    assert result["scanned"]["skipped"] == [{"file": str(broken), "reason": error}]
    assert _unparseable(result) == [_finding(broken)]


@pytest.mark.parametrize("relative", SETTINGS_FILES)
def test_run_lists_a_directory_in_place_of_a_settings_file(config, project, tmp_path, relative):
    broken = tmp_path / relative
    broken.mkdir(parents=True)

    result = audit_config.run(config, project)

    [entry] = result["scanned"]["skipped"]
    assert entry["file"] == str(broken)
    assert entry["reason"].startswith("unreadable: ")
    assert _unparseable(result) == [_finding(broken)]


def test_run_lists_a_settings_file_it_has_no_permission_to_read(config, project, write, refuse_read):
    denied = config / "settings.json"
    write(denied, {"env": {}})
    refuse_read(denied, PermissionError(13, "Permission denied", str(denied)))

    result = audit_config.run(config, project)

    reason = f"unreadable: [Errno 13] Permission denied: '{denied}'"
    assert result["scanned"]["skipped"] == [{"file": str(denied), "reason": reason}]
    assert _unparseable(result) == [_finding(denied)]


@pytest.mark.parametrize("relative", SETTINGS_FILES)
def test_run_lists_deeply_nested_settings_and_audits_the_healthy_sibling(config, project, tmp_path, relative, write):
    broken = tmp_path / relative
    write(broken, DEEP)
    good = next(name for name in SETTINGS_FILES if name != relative)
    write(tmp_path / good, {"env": {"GH": "ghp_" + "b" * 36}})

    result = audit_config.run(config, project)

    [entry] = result["scanned"]["skipped"]
    assert entry["file"] == str(broken)
    assert entry["reason"].startswith("invalid JSON: ")
    assert _unparseable(result) == [_finding(broken)]
    titles = [f["title"] for f in result["findings"]]
    assert titles.count("hardcoded GitHub personal access token in env.GH") == 1


def test_run_pairs_each_broken_settings_file_with_its_own_reason(config, project, write):
    cut_off = config / "settings.json"
    not_object = config / "settings.local.json"
    bad_bytes = project / ".claude" / "settings.local.json"
    write(cut_off, b'{"a": 1')
    write(not_object, b"[]")
    write(bad_bytes, b"\xff\xfe{}")
    write(project / ".claude" / "settings.json", {"env": {}})

    result = audit_config.run(config, project)

    expected = [(cut_off, CUT_OFF), (not_object, NOT_OBJECT), (bad_bytes, BAD_START)]
    assert _skipped(result) == sorted(
        ({"file": str(path), "reason": reason} for path, reason in expected),
        key=lambda entry: entry["file"],
    )
    assert sorted(_unparseable(result)) == sorted(_finding(path) for path, _ in expected)


def test_run_lists_every_settings_file_when_all_are_broken_the_same_way(config, project, tmp_path, write):
    paths = [tmp_path / name for name in SETTINGS_FILES]
    for path in paths:
        write(path, b"[]")

    result = audit_config.run(config, project)

    assert _skipped(result) == [{"file": name, "reason": NOT_OBJECT} for name in sorted(map(str, paths))]
    assert sorted(_unparseable(result)) == sorted(_finding(path) for path in paths)


def test_run_lists_a_settings_file_shared_by_config_and_project_once(project, write):
    shared = project / ".claude"
    write(shared / "settings.json", b'{"a": 1')
    write(shared / "settings.local.json", b"null")

    result = audit_config.run(shared, project)

    assert _skipped(result) == [
        {"file": str(shared / "settings.json"), "reason": CUT_OFF},
        {"file": str(shared / "settings.local.json"), "reason": NOT_OBJECT},
    ]
    assert sorted(_unparseable(result)) == sorted(
        [_finding(shared / "settings.json"), _finding(shared / "settings.local.json")]
    )


def test_run_skips_nothing_when_settings_files_are_missing(config, project, tmp_path, write, monkeypatch):
    # Broken files outside the audited paths, even in the cwd, must not count.
    write(config / "settings.json.bak", b"{broken")
    write(project / "settings.json", b"{broken")
    write(tmp_path / "other" / ".claude" / "settings.json", b"{broken")
    monkeypatch.chdir(tmp_path / "other")

    result = audit_config.run(config, project)

    assert result["scanned"] == {"config_dir": str(config), "project_dir": str(project), "skipped": []}
    assert _unparseable(result) == []


def test_run_skips_nothing_when_a_parent_of_the_settings_file_is_a_plain_file(config, project, write):
    write(project / ".claude", b"{broken")

    result = audit_config.run(config, project)

    assert result["scanned"]["skipped"] == []
    assert _unparseable(result) == []


def test_run_skips_nothing_when_every_settings_file_is_healthy(config, project, tmp_path, write):
    for name in SETTINGS_FILES:
        write(tmp_path / name, {})

    result = audit_config.run(config, project)

    assert result["scanned"]["skipped"] == []
    assert _unparseable(result) == []


def test_run_keeps_other_broken_inputs_out_of_the_skipped_list(config, project, write, plugin_manifest, install):
    install(config, {"alpha@market-a": "2.0.0"})
    others = [
        config / ".claude.json",
        project / ".mcp.json",
        plugin_manifest(config, "alpha@market-a", "2.0.0"),
    ]
    settings = config / "settings.json"
    for path in (*others, settings):
        write(path, b'{"a": 1')

    result = audit_config.run(config, project)

    assert result["scanned"]["skipped"] == [{"file": str(settings), "reason": CUT_OFF}]
    assert sorted(_unparseable(result)) == sorted(_finding(path) for path in (*others, settings))


def test_printed_report_lists_a_broken_settings_file(config, project, write, monkeypatch, capsys):
    broken = config / "settings.json"
    write(broken, b"[]")
    monkeypatch.setattr(
        sys, "argv", ["audit_config.py", "--config-dir", str(config), "--project-dir", str(project)]
    )

    audit_config.main()

    report = json.loads(capsys.readouterr().out)
    assert report["scanned"]["skipped"] == [{"file": str(broken), "reason": NOT_OBJECT}]
