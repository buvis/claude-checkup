"""Tests for validate_skill.py."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from validate_skill import validate_skill

SCRIPT = Path(__file__).resolve().parent / "validate_skill.py"
SKILLS_DIR = Path(__file__).resolve().parents[2]

ALLOWED = (
    "agent, allowed-tools, argument-hint, compatibility, context, description, "
    "disable-model-invocation, effort, hooks, license, metadata, model, name, "
    "paths, shell, user-invocable"
)
EFFORTS = "['high', 'low', 'max', 'medium']"
SHELLS = "['bash', 'powershell']"
NO_DESCRIPTION = "Missing description - this is the primary trigger mechanism"
TODO_LEFT = "SKILL.md body still contains TODO placeholders"


def skill_text(
    extra: str = "",
    body: str = "Do the thing.",
    name: str | None = "demo",
    description: str | None = "Does a thing.",
) -> str:
    """Build SKILL.md content; a None name or description omits the line."""
    lines = ["---"]
    if name is not None:
        lines.append(f"name: {name}")
    if description is not None:
        lines.append(f"description: {description}")
    if extra:
        lines.append(extra)
    lines += ["---", "", body, ""]
    return "\n".join(lines)


def make_skill(root: Path, content: str | None, dirname: str = "demo") -> Path:
    skill = root / dirname
    skill.mkdir()
    if content is not None:
        (skill / "SKILL.md").write_text(content)
    return skill


def hyphen_case(name: str) -> str:
    return f"name '{name}' must be hyphen-case (lowercase letters, digits, and hyphens only)"


def bad_hyphen(name: str) -> str:
    return f"name '{name}' cannot start/end with hyphen or contain consecutive hyphens"


def too_long_lines(count: int) -> str:
    return (
        f"SKILL.md is {count} lines (recommended max 500). "
        "Consider splitting content into references/"
    )


def visible_only(count: int) -> str:
    return f"description is {count} chars; only first 250 are visible in context listing"


def too_complex(keys: str) -> str:
    return f"frontmatter too complex for the built-in parser: {keys}"


def case(case_id, content, errors=(), warnings=(), dirname="demo"):
    return pytest.param(content, dirname, list(errors), list(warnings), id=case_id)


CASES = [
    case("valid", skill_text()),
    case(
        "valid_all_typed_fields",
        skill_text(
            "disable-model-invocation: true\n"
            "user-invocable: false\n"
            "effort: high\n"
            "context: fork\n"
            "shell: bash\n"
            "allowed-tools: Read\n"
            "paths:\n  - src"
        ),
    ),
    case("missing_skill_md", None, ["SKILL.md not found"]),
    case(
        "no_frontmatter",
        "# Demo\n",
        ["No YAML frontmatter found (must start with ---)"],
    ),
    case(
        "unclosed_fence",
        "---\nname: demo\ndescription: Does a thing.\n",
        ["Invalid frontmatter format (missing closing ---)"],
    ),
    case(
        "frontmatter_list",
        "---\n- one\n- two\n---\nBody\n",
        ["Frontmatter must be a YAML dictionary"],
    ),
    case(
        "frontmatter_scalar",
        "---\njust words\n---\nBody\n",
        ["Frontmatter must be a YAML dictionary"],
    ),
    case(
        "unknown_field",
        skill_text("colour: red"),
        [f"Unknown frontmatter field(s): colour. Allowed: {ALLOWED}"],
    ),
    case(
        "name_uppercase",
        skill_text(name="Demo"),
        [hyphen_case("Demo")],
        dirname="Demo",
    ),
    case(
        "name_leading_hyphen",
        skill_text(name="-demo"),
        [bad_hyphen("-demo")],
        dirname="-demo",
    ),
    case(
        "name_trailing_hyphen",
        skill_text(name="demo-"),
        [bad_hyphen("demo-")],
        dirname="demo-",
    ),
    case(
        "name_double_hyphen",
        skill_text(name="de--mo"),
        [bad_hyphen("de--mo")],
        dirname="de--mo",
    ),
    case(
        "name_over_length",
        skill_text(name="a" * 65),
        ["name is too long (65 chars, max 64)"],
        dirname="a" * 65,
    ),
    case(
        "name_dir_mismatch",
        skill_text(name="other"),
        warnings=["name 'other' does not match directory name 'demo'"],
    ),
    case("name_not_string", skill_text(name="123"), ["name must be a string, got int"]),
    case(
        "description_missing",
        skill_text(description=None),
        warnings=[NO_DESCRIPTION],
    ),
    case(
        "description_overlong",
        skill_text(description="d" * 1025),
        ["description is too long (1025 chars, max 1024)"],
    ),
    case(
        "description_over_recommended",
        skill_text(description="d" * 251),
        warnings=[visible_only(251)],
    ),
    case(
        "description_todo",
        skill_text(description="TODO write this"),
        ["description still contains TODO placeholder"],
    ),
    case(
        "description_not_string",
        skill_text(description="3"),
        ["description must be a string, got int"],
    ),
    case(
        "description_folded",
        skill_text(description=">-\n  Does a thing\n  across two lines."),
    ),
    case(
        "description_folded_is_joined",
        skill_text(description=f">-\n  {'a' * 200}\n  {'b' * 200}"),
        warnings=[visible_only(401)],
    ),
    case(
        "disable_model_invocation_word",
        skill_text("disable-model-invocation: maybe"),
        ["disable-model-invocation must be a boolean, got str"],
    ),
    case(
        "user_invocable_int",
        skill_text("user-invocable: 1"),
        ["user-invocable must be a boolean, got int"],
    ),
    case(
        "effort_int",
        skill_text("effort: 3"),
        [f"effort must be one of {EFFORTS}, got '3'"],
    ),
    case(
        "effort_unknown_word",
        skill_text("effort: extreme"),
        [f"effort must be one of {EFFORTS}, got 'extreme'"],
    ),
    case(
        "context_unknown_word",
        skill_text("context: thread"),
        ["context must be 'fork', got 'thread'"],
    ),
    case(
        "shell_unknown_word",
        skill_text("shell: zsh"),
        [f"shell must be one of {SHELLS}, got 'zsh'"],
    ),
    case(
        "shell_int",
        skill_text("shell: 3"),
        [f"shell must be one of {SHELLS}, got '3'"],
    ),
    case(
        "allowed_tools_int",
        skill_text("allowed-tools: 3"),
        ["allowed-tools must be a string or list, got int"],
    ),
    case(
        "paths_bool",
        skill_text("paths: true"),
        ["paths must be a string or list, got bool"],
    ),
    case(
        "body_empty",
        skill_text(body=""),
        warnings=["SKILL.md body is empty - add instructions"],
    ),
    case(
        "body_todo",
        skill_text(body="TODO: instructions"),
        warnings=["SKILL.md body still contains TODO placeholders"],
    ),
    # A TODO quoted as code is an example, not a placeholder.
    case("todo_in_span", skill_text(body="Remove each `TODO` marker.")),
    case("todo_in_double_span", skill_text(body="Type ``a TODO`` here.")),
    case("todo_in_backtick_fence", skill_text(body="```md\nTODO: x\n```")),
    case("todo_in_tilde_fence", skill_text(body="~~~\nTODO: y\n~~~")),
    case("todos_all_quoted", skill_text(body="`TODO` ``TODO``\n~~~\nTODO\n~~~")),
    case("todo_bare", skill_text(body="TODO: fill this in"), warnings=[TODO_LEFT]),
    case("todo_after_span", skill_text(body="`TODO`\nTODO: a"), warnings=[TODO_LEFT]),
    case("todo_between_spans", skill_text(body="`a` TODO `b`"), warnings=[TODO_LEFT]),
    case("todo_after_fence", skill_text(body="```\nx\n```\nTODO"), warnings=[TODO_LEFT]),
    case("between_ticks", skill_text(body="```\n```\nTODO\n```\n```"), [], [TODO_LEFT]),
    case("between_tildes", skill_text(body="~~~\n~~~\nTODO\n~~~\n~~~"), [], [TODO_LEFT]),
    case("todo_in_nested_fence", skill_text(body="````\n```\nTODO\n```\n````")),
    case("todo_between_marks", skill_text(body="`~~~`\nTODO\n`~~~`"), [], [TODO_LEFT]),
    case("todo_after_paren_list_fence", skill_text(body="1) ```\n   x\n   ```\nTODO\n```\n```"), [], [TODO_LEFT]),
    case("todo_in_unclosed_long_tilde", skill_text(body="~~~~\nTODO\n~~~"), [], [TODO_LEFT]),
    # skill_text puts 5 lines before the body and a final newline after it.
    case("at_500_lines", skill_text(body="\n".join(["x"] * 494))),
    case(
        "over_500_lines",
        skill_text(body="\n".join(["x"] * 495)),
        warnings=[too_long_lines(501)],
    ),
    case(
        "broken_reference",
        skill_text(body="See [guide](references/missing.md)."),
        ["Broken reference: [references/missing.md] - file not found"],
    ),
    case(
        "reference_in_code_fence",
        skill_text(body="```\n[guide](references/missing.md)\n```"),
    ),
    # One warning lists every complex key, in the order the file has them.
    case(
        "complex_keys_share_one_warning",
        skill_text(
            "metadata:\n  owner: me\n"
            "hooks:\n  PreToolUse:\n    - matcher: Bash"
        ),
        warnings=[too_complex("metadata, hooks")],
    ),
    case(
        "complex_other_key_keeps_missing_description",
        skill_text("metadata:\n  owner: me", description=None),
        warnings=[too_complex("metadata"), NO_DESCRIPTION],
    ),
    case(
        "complex_description_is_not_missing",
        skill_text(description="{a: 1}"),
        warnings=[too_complex("description")],
    ),
    case(
        "complex_description_keeps_other_checks",
        skill_text("context: thread", name="other", description="&d Does a thing."),
        ["context must be 'fork', got 'thread'"],
        [
            too_complex("description"),
            "name 'other' does not match directory name 'demo'",
        ],
    ),
    # A flow mapping as the whole block: no unknown field, no missing description.
    case(
        "complex_whole_block",
        "---\n{name: demo, colour: red}\n---\nBody\n",
        warnings=[too_complex("<whole block>")],
    ),
    # A value the parser cannot read costs its own key, not the other checks.
    case(
        "complex_wrapped_description_keeps_context_error",
        skill_text("context: thread", description="one\n  two"),
        ["context must be 'fork', got 'thread'"],
        [too_complex("description")],
    ),
    case(
        "complex_escaped_description_keeps_context_error",
        skill_text("context: thread", description=r'"one\ntwo"'),
        ["context must be 'fork', got 'thread'"],
        [too_complex("description")],
    ),
    case(
        "complex_block_marker_keeps_context_error",
        skill_text("context: thread", description=">2\n  text"),
        ["context must be 'fork', got 'thread'"],
        [too_complex("description")],
    ),
    case(
        "complex_quoted_hash_keeps_context_error",
        skill_text('metadata: {note: "Issue #123"}\ncontext: thread'),
        ["context must be 'fork', got 'thread'"],
        [too_complex("metadata")],
    ),
    case(
        "complex_quoted_apostrophe_keeps_context_error",
        skill_text('metadata: {author: "O\'Brien"}\ncontext: thread'),
        ["context must be 'fork', got 'thread'"],
        [too_complex("metadata")],
    ),
    # Documented limit: each line is read alone, so the closing line is a key.
    case(
        "complex_tagged_quote_keeps_context_error",
        skill_text('context: thread"', description='!!str "first'),
        ["context must be 'fork', got 'thread\"'"],
        [too_complex("description")],
    ),
    case(
        "stray_text_line_after_keys",
        skill_text("just text"),
        ["Frontmatter must be a YAML dictionary"],
    ),
    case(
        "complex_unknown_field",
        skill_text("zeta: 1\ncolour:\n  a: b"),
        [f"Unknown frontmatter field(s): colour, zeta. Allowed: {ALLOWED}"],
        [too_complex("colour")],
    ),
    case(
        "unquoted_colon_in_description",
        skill_text(description="a: b"),
        ["Frontmatter must be a YAML dictionary"],
    ),
    case(
        "unquoted_colon_in_name",
        skill_text(name="demo: x"),
        ["Frontmatter must be a YAML dictionary"],
    ),
    case(
        "empty_frontmatter",
        "---\n\n---\nBody\n",
        ["Frontmatter must be a YAML dictionary"],
    ),
]


@pytest.mark.parametrize(("content", "dirname", "errors", "warnings"), CASES)
def test_skill_yields_exact_findings(
    tmp_path: Path,
    content: str | None,
    dirname: str,
    errors: list[str],
    warnings: list[str],
) -> None:
    skill = make_skill(tmp_path, content, dirname)

    assert validate_skill(skill) == (errors, warnings)


def test_unquoted_colon_in_description_is_an_error(tmp_path: Path) -> None:
    skill = make_skill(tmp_path, skill_text(description="a: b"))

    errors, _ = validate_skill(skill)

    assert errors


def test_empty_scripts_dir_is_warned(tmp_path: Path) -> None:
    skill = make_skill(tmp_path, skill_text())
    (skill / "scripts").mkdir()

    assert validate_skill(skill) == (
        [],
        ["scripts/ is empty - add content or remove it"],
    )


DENIED = PermissionError(13, "Permission denied")


def fail_listing(monkeypatch: pytest.MonkeyPatch, failures: dict[str, OSError]) -> None:
    """Make listing a directory with a given name raise; list all others for real."""
    # Python 3.10 and older bind pathlib's listing early, so patch iterdir too.
    def iterdir(self: Path, real=Path.iterdir):
        if self.name in failures:
            raise failures[self.name]
        return real(self)

    monkeypatch.setattr(Path, "iterdir", iterdir)
    for function in ("listdir", "scandir"):

        def listing(path=".", *args, real=getattr(os, function)):
            if isinstance(path, (str, os.PathLike)) and Path(path).name in failures:
                raise failures[Path(path).name]
            return real(path, *args)

        monkeypatch.setattr(os, function, listing)


def test_unreadable_assets_dir_yields_one_warning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    skill = make_skill(tmp_path, skill_text())
    for dirname in ("assets", "assets-old"):
        (skill / dirname).mkdir()
        (skill / dirname / "logo.txt").write_text("x")
    # assets-old is no resource directory, so its failure is not reported.
    fail_listing(monkeypatch, {"assets": DENIED, "assets-old": DENIED})

    assert validate_skill(skill) == (
        [],
        ["assets/ could not be read: Permission denied"],
    )


def test_link_into_unreadable_references_dir_is_not_broken(tmp_path: Path) -> None:
    skill = make_skill(tmp_path, skill_text(body="See [a](references/a.md)."))
    references = skill / "references"
    references.mkdir()
    (references / "a.md").write_text("x")
    references.chmod(0)
    try:
        if os.access(references, os.R_OK):
            pytest.skip("this user can read a mode-000 directory")

        assert validate_skill(skill) == (
            [],
            [
                "Reference could not be checked: [references/a.md] - Permission denied",
                "references/ could not be read: Permission denied",
            ],
        )
    finally:
        references.chmod(0o700)


def test_link_into_an_unreadable_subdirectory_is_reported_as_unchecked(tmp_path: Path) -> None:
    skill = make_skill(tmp_path, skill_text(body="See [a](references/locked/a.md)."))
    locked = skill / "references" / "locked"
    locked.mkdir(parents=True)
    (locked / "a.md").write_text("x")
    locked.chmod(0)
    try:
        if os.access(locked, os.R_OK):
            pytest.skip("this user can read a mode-000 directory")

        assert validate_skill(skill) == (
            [],
            ["Reference could not be checked: [references/locked/a.md] - Permission denied"],
        )
    finally:
        locked.chmod(0o700)


def run_cli(path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(path)],
        capture_output=True,
        text=True,
        timeout=30,
    )


@pytest.mark.parametrize(
    ("content", "code", "report"),
    [
        pytest.param(skill_text(), 0, "[OK] Skill is valid!\n", id="valid"),
        pytest.param(
            skill_text(description=None),
            0,
            f"[WARN] {NO_DESCRIPTION}\n\n[OK] Valid with 1 warning(s)\n",
            id="warnings_only",
        ),
        pytest.param(
            skill_text("context: thread", description=None),
            1,
            f"[WARN] {NO_DESCRIPTION}\n"
            "[ERROR] context must be 'fork', got 'thread'\n"
            "\n[FAIL] 1 error(s), 1 warning(s)\n",
            id="errors",
        ),
        # A value the parser cannot read does not hide the context error.
        pytest.param(
            skill_text("metadata:\n  title: the users' guide\ncontext: thread"),
            1,
            f"[WARN] {too_complex('metadata')}\n"
            "[ERROR] context must be 'fork', got 'thread'\n"
            "\n[FAIL] 1 error(s), 1 warning(s)\n",
            id="nested_apostrophe_keeps_context_error",
        ),
        pytest.param(
            skill_text("allowed-tools: [Bash(git:*), Read]\ncontext: thread"),
            1,
            f"[WARN] {too_complex('allowed-tools')}\n"
            "[ERROR] context must be 'fork', got 'thread'\n"
            "\n[FAIL] 1 error(s), 1 warning(s)\n",
            id="closed_flow_list_keeps_context_error",
        ),
        pytest.param(
            skill_text("first: [a, b\ncontext: thread"),
            1,
            f"[WARN] {too_complex('first')}\n"
            f"[ERROR] Unknown frontmatter field(s): first. Allowed: {ALLOWED}\n"
            "[ERROR] context must be 'fork', got 'thread'\n"
            "\n[FAIL] 2 error(s), 1 warning(s)\n",
            id="unclosed_flow_list_keeps_context_error",
        ),
        pytest.param(
            skill_text("name:x", name=None),
            1,
            "[ERROR] Frontmatter must be a YAML dictionary\n"
            "\n[FAIL] 1 error(s), 0 warning(s)\n",
            id="glued_colon_is_not_a_key",
        ),
    ],
)
def test_cli_reports_findings_and_exit_code(
    tmp_path: Path, content: str, code: int, report: str
) -> None:
    skill = make_skill(tmp_path, content)

    result = run_cli(skill)

    assert (result.returncode, result.stdout) == (
        code,
        f"Validating skill: demo\n\n{report}",
    )


def test_cli_rejects_missing_path(tmp_path: Path) -> None:
    missing = tmp_path.resolve() / "nope"

    result = run_cli(missing)

    assert (result.returncode, result.stdout) == (
        1,
        f"[ERROR] Path not found: {missing}\n",
    )


def test_cli_rejects_file_path(tmp_path: Path) -> None:
    file_path = tmp_path.resolve() / "file.txt"
    file_path.write_text("x")

    result = run_cli(file_path)

    assert (result.returncode, result.stdout) == (
        1,
        f"[ERROR] Path is not a directory: {file_path}\n",
    )


BLOCKED_YAML_PROBE = """
import json
import sys
from pathlib import Path

sys.modules["yaml"] = None
sys.path.insert(0, sys.argv[1])
from validate_skill import validate_skill

print(json.dumps([validate_skill(Path(p)) for p in sys.argv[2:]]))
"""


def test_validates_skills_when_yaml_cannot_be_imported(tmp_path: Path) -> None:
    good = make_skill(tmp_path, skill_text())
    bad = make_skill(tmp_path, skill_text("context: thread", name="other"), "bad")

    # A fresh interpreter run from tmp_path: nothing has put lib on sys.path.
    result = subprocess.run(
        [
            sys.executable,
            "-E",
            "-c",
            BLOCKED_YAML_PROBE,
            str(SCRIPT.parent),
            str(good),
            str(bad),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == [
        [[], []],
        [
            ["context must be 'fork', got 'thread'"],
            ["name 'other' does not match directory name 'bad'"],
        ],
    ]


UNREADABLE = "SKILL.md could not be read as UTF-8"
NON_ASCII = skill_text(description="Žluťoučký kůň.", body="Déjà vu - 日本語 🎉")


def make_byte_skill(root: Path, data: bytes) -> Path:
    skill = make_skill(root, None)
    (skill / "SKILL.md").write_bytes(data)
    return skill


@pytest.mark.parametrize(
    "data",
    [
        pytest.param(b"\xff" + skill_text().encode(), id="bad_first_byte"),
        pytest.param(
            skill_text(description="Café.").encode("latin-1"), id="latin_1_description"
        ),
        pytest.param(skill_text().encode() + b"\xe2\x82", id="truncated_last_char"),
        pytest.param(skill_text().encode("utf-16"), id="utf_16"),
    ],
)
def test_non_utf8_skill_md_yields_only_the_read_error(
    tmp_path: Path, data: bytes
) -> None:
    skill = make_byte_skill(tmp_path, data)
    # An empty scripts/ warns on a readable skill; a read failure reports nothing else.
    (skill / "scripts").mkdir()

    assert validate_skill(skill) == ([UNREADABLE], [])


def test_skill_md_that_is_a_directory_yields_only_the_read_error(
    tmp_path: Path,
) -> None:
    skill = make_skill(tmp_path, None)
    (skill / "SKILL.md").mkdir()

    assert validate_skill(skill) == ([UNREADABLE], [])


def test_skill_md_without_read_permission_yields_only_the_read_error(
    tmp_path: Path,
) -> None:
    skill = make_skill(tmp_path, skill_text())
    skill_md = skill / "SKILL.md"
    skill_md.chmod(0)
    try:
        if os.access(skill_md, os.R_OK):
            pytest.skip("this user can read a mode-000 file")

        assert validate_skill(skill) == ([UNREADABLE], [])
    finally:
        skill_md.chmod(0o600)


def test_skill_dir_without_search_permission_yields_only_the_read_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def deny(*args: object, **kwargs: object) -> None:
        raise PermissionError(13, "Permission denied")

    skill = make_skill(tmp_path, skill_text())
    # Path.exists raises PermissionError here on Python 3.13 and older.
    monkeypatch.setattr(Path, "exists", deny)
    monkeypatch.setattr(Path, "read_text", deny)

    assert validate_skill(skill) == ([UNREADABLE], [])


def test_script_without_the_shared_lib_names_the_missing_path(tmp_path: Path) -> None:
    script = tmp_path.resolve() / "skills/audit-authoring/scripts" / SCRIPT.name
    script.parent.mkdir(parents=True)
    script.write_bytes(SCRIPT.read_bytes())

    result = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, timeout=30)

    message = f"claude-checkup: shared lib not found at {tmp_path.resolve() / 'lib'}\n"
    assert (result.returncode, result.stderr) == (1, message)


@pytest.mark.parametrize(
    ("data", "errors"),
    [
        pytest.param(NON_ASCII.encode(), [], id="non_ascii"),
        pytest.param(
            skill_text(body="A literal \ufffd is valid.").encode(),
            [],
            id="literal_replacement_char",
        ),
        pytest.param(
            b"",
            ["No YAML frontmatter found (must start with ---)"],
            id="empty_file",
        ),
    ],
)
def test_utf8_skill_md_is_not_reported_as_unreadable(
    tmp_path: Path, data: bytes, errors: list[str]
) -> None:
    skill = make_byte_skill(tmp_path, data)

    assert validate_skill(skill) == (errors, [])


@pytest.mark.parametrize(
    "data",
    [
        pytest.param(b"\xff\xfe\x00", id="binary"),
        pytest.param(skill_text().encode() + b"\x80", id="bad_byte_after_body"),
    ],
)
def test_cli_reports_non_utf8_skill_md_without_traceback(
    tmp_path: Path, data: bytes
) -> None:
    skill = make_byte_skill(tmp_path, data)

    result = run_cli(skill)

    assert result.returncode == 1, result.stderr
    assert f"[ERROR] {UNREADABLE}" in result.stdout.splitlines()
    assert "[WARN]" not in result.stdout
    assert "Traceback" not in result.stdout + result.stderr


def test_cli_decodes_skill_md_as_utf8_under_a_non_utf8_locale(tmp_path: Path) -> None:
    skill = make_byte_skill(tmp_path, NON_ASCII.encode())
    env = {
        **os.environ,
        "LC_ALL": "C",
        "PYTHONUTF8": "0",
        "PYTHONCOERCECLOCALE": "0",
    }
    # Guard against a vacuous pass: this environment must really not default to UTF-8.
    probe = subprocess.run(
        [
            sys.executable,
            "-c",
            "import codecs, locale;"
            "print(codecs.lookup(locale.getpreferredencoding(False)).name)",
        ],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert probe.stdout.strip() not in ("", "utf-8"), probe.stderr

    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(skill)],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert (result.returncode, result.stdout) == (
        0,
        "Validating skill: demo\n\n[OK] Skill is valid!\n",
    ), result.stderr


def test_repo_skills_have_no_errors_or_complexity_warnings() -> None:
    skill_mds = sorted(SKILLS_DIR.glob("*/SKILL.md"))
    assert len(skill_mds) > 0

    problems = {}
    for skill_md in skill_mds:
        errors, warnings = validate_skill(skill_md.parent)
        complex_warnings = [w for w in warnings if "too complex" in w]
        if errors or complex_warnings:
            problems[skill_md.parent.name] = errors + complex_warnings

    assert problems == {}
