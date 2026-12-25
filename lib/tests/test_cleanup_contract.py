"""Tests for the reversible-cleanup and undo-journal contract in the audit docs."""

import re
from pathlib import Path

import pytest

CONVENTIONS = Path(__file__).resolve().parents[2] / "reference" / "conventions.md"
SECTION_HEADING = "## Consent and safety boundary"

TRASH_ROOT = "~/.claude/_checkup_trash/<YYYY-MM-DD>/"
SETTINGS_BACKUP = TRASH_ROOT + "settings-backup/<HHMMSS>-<level>-<file name>"
JOURNAL_NAME = "checkup-undo-log.md"
JOURNAL_LINE = (
    "- <ISO-8601 UTC> | <kind> | <source> -> <destination> | undo: <command>"
)

UNDO_COMMANDS = {
    "disable": 'test ! -e "<source>" && mv -n "<destination>" "<source>"',
    "trash": (
        'test ! -e "<source>" && mkdir -p "<source parent>" '
        '&& mv -n "<destination>" "<source>"'
    ),
    "settings-edit": 'cp -p "<destination>" "<source>"',
    "delete": "none (regenerable)",
}

# Terms each rule cannot lose, however much its prose is tightened.
RULE_TERMS = {
    "soft_delete_first": ("soft delete first", "regenerable cache", "user-authored"),
    "plugin_caches_are_not_regenerable": (
        "stale plugin versions",
        "orphaned plugin caches",
    ),
    "rm_rf_fix_is_replaced_by_the_move": ("`fix`", "restorable", "audit-claude-config"),
    "move_is_verified_not_assumed": ("exit 0", "destination exists", "source is gone"),
    "occupied_original_is_restored_by_hand": ("non-zero", "occupied", "by hand"),
    "skill_file_is_renamed": ("`SKILL.md.disabled`",),
    "rule_or_hook_file_is_renamed": ("`<file>.disabled`",),
    "hook_entry_is_removed_first": ("`settings-edit`",),
    "trash_keeps_relative_path": ("`<trash root>/projects/x`",),
    "external_target_keeps_absolute_path": (
        "`<trash root>/external/<absolute path without the leading slash>`",
    ),
    "never_overwrites": ("`mv -n`", "`-<HHMMSS>`", "next second"),
    "paths_are_quoted": ("absolute", "double-quoted"),
    "unsafe_path_characters_are_refused": (
        "newline",
        "`|`",
        '`"`',
        "`$`",
        "backtick",
        "backslash",
        "manual",
    ),
    "settings_edit_needs_a_backup": ("`cp -p`", "no backup, no edit"),
    "journal_failure_stops_actions": ("only after", "append fails", "unwritten line"),
    "undo_runs_newest_first": ("newest first",),
    "secrets_are_rotated": ("rotate", "never commit the trash root"),
    "paths_are_created_on_first_use": ("first use",),
}


def normalize(text):
    return re.sub(r"\s+", " ", text)


def section_lines():
    lines = CONVENTIONS.read_text(encoding="utf-8").splitlines()
    assert lines.count(SECTION_HEADING) == 1
    body = lines[lines.index(SECTION_HEADING) + 1 :]
    end = next((i for i, line in enumerate(body) if line.startswith("## ")), len(body))
    return body[:end]


def section_prose():
    """Section text without table rows, so a table cell cannot satisfy a rule."""
    kept = [line for line in section_lines() if not line.lstrip().startswith("|")]
    return normalize("\n".join(kept))


def table_rows():
    return [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in section_lines()
        if line.lstrip().startswith("|")
    ]


@pytest.mark.parametrize(
    "once",
    [SETTINGS_BACKUP, JOURNAL_NAME, JOURNAL_LINE],
    ids=["settings_backup", "journal_name", "journal_line"],
)
def test_contract_string_is_stated_on_exactly_one_line(once):
    raw_lines = CONVENTIONS.read_text(encoding="utf-8").splitlines()
    assert len([line for line in raw_lines if once in line]) == 1
    assert len([line for line in section_lines() if once in line]) == 1


def test_journal_lives_in_the_config_dir():
    prose = section_prose()
    assert "`~/.claude/" + JOURNAL_NAME + "`" in prose
    assert "CLAUDE_CONFIG_DIR" in prose


def test_trash_root_is_defined_apart_from_the_settings_backup_path():
    prose = section_prose().replace(SETTINGS_BACKUP, "").replace(JOURNAL_LINE, "")
    assert "`" + TRASH_ROOT + "`" in prose
    assert "UTC" in prose


def test_settings_backup_level_is_global_or_project():
    prose = section_prose()
    assert "`<level>`" in prose
    assert "`global`" in prose
    assert "`project`" in prose


def test_kinds_table_pairs_each_kind_with_its_undo_command():
    rows = table_rows()
    assert ["kind", "source", "destination", "undo command"] in rows
    kinds = [row for row in rows if row[0].startswith("`")]
    assert [(row[0], row[-1]) for row in kinds] == [
        ("`" + kind + "`", "`" + command + "`")
        for kind, command in UNDO_COMMANDS.items()
    ]
    assert [row[0] for row in kinds if row[2] == "`-`"] == ["`delete`"]


@pytest.mark.parametrize("terms", list(RULE_TERMS.values()), ids=list(RULE_TERMS))
def test_section_states_rule(terms):
    prose = section_prose().lower()
    assert [term for term in terms if term.lower() not in prose] == []


@pytest.mark.parametrize(
    "bullet",
    [
        "- Ask before editing settings, rules, memories, or deleting files.",
        "- Group related fixes so the user can approve them together.",
        '- Never delete or remove based on an INFO "could not determine" finding.',
    ],
    ids=["ask_first", "grouped_approval", "no_action_on_info"],
)
def test_existing_consent_bullet_is_kept(bullet):
    assert bullet in section_prose()
