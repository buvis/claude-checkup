"""Tests for the reversible-cleanup and undo-journal contract in the audit docs."""

import re
from pathlib import Path

import pytest

CONVENTIONS = Path(__file__).resolve().parents[2] / "reference" / "conventions.md"
SECTION_HEADING = "## Consent and safety boundary"
DOCUMENT_HEADINGS = [
    "## Finding schema",
    "## Severity meaning",
    "## Severity report block",
    "## Script-failure contract",
    SECTION_HEADING,
]

TRASH_ROOT = "~/.claude/_checkup_trash/<YYYY-MM-DD>/"
SETTINGS_BACKUP = TRASH_ROOT + "settings-backup/<HHMMSS>-<level>-<file name>"
JOURNAL_NAME = "checkup-undo-log.md"
JOURNAL_LINE = (
    "- <ISO-8601 UTC> | <kind> | <source> -> <destination> | undo: <command>"
)

KINDS_HEADER = ["kind", "source", "destination", "undo command"]
KINDS_ROWS = [
    [
        "`disable`",
        "original path",
        "`.disabled` path",
        '`test ! -e "<source>" && mv -n "<destination>" "<source>"`',
    ],
    [
        "`trash`",
        "original path",
        "path in the trash root (or `projects-archive/`)",
        '`test ! -e "<source>" && mkdir -p "<source parent>" '
        '&& mv -n "<destination>" "<source>"`',
    ],
    [
        "`settings-edit`",
        "settings file",
        "backup path",
        '`cp -p "<destination>" "<source>"`',
    ],
    ["`delete`", "deleted path", "`-`", "`none (regenerable)`"],
]

# Terms each rule cannot lose, however much its prose is tightened. One bullet
# must hold all terms of a rule, so each entry is a rule that cannot be split.
RULE_TERMS = {
    "soft_delete_first": ("soft delete first", "`rm -rf`", "explicit user request"),
    "regenerable_cache_holds_nothing_user_authored": (
        "regenerable cache",
        "no user action",
        "nothing user-authored",
    ),
    "plugin_caches_are_not_regenerable": (
        "stale plugin versions",
        "orphaned plugin caches",
        " not ",
    ),
    "rm_rf_fix_is_replaced_by_the_move": (
        "`rm -rf`",
        "`fix`",
        "never",
        "restorable",
        "the move",
    ),
    "rm_rf_fix_rule_binds_audit_claude_config": ("audit-claude-config",),
    "move_is_verified_not_assumed": (
        "exit 0 proves nothing",
        "destination exists",
        "source is gone",
    ),
    "occupied_original_is_restored_by_hand": ("non-zero", "occupied", "by hand"),
    "skill_file_is_renamed": ("`SKILL.md` to `SKILL.md.disabled`",),
    "rule_or_hook_file_is_renamed": ("rule", "hook", "`<file>.disabled`"),
    "trash_keeps_relative_path": ("`projects/x`", "`<trash root>/projects/x`"),
    "external_target_keeps_absolute_path": (
        "outside the config dir",
        "`<trash root>/external/<absolute path without the leading slash>`",
    ),
    "never_overwrites": ("never overwrite", "`mv -n`", "`-<HHMMSS>`"),
    "taken_backup_name_uses_the_next_second": ("settings backup", "next second"),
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
    "settings_edit_needs_a_backup": ("no backup, no edit",),
    "journal_line_follows_success": ("one line per action", "only after", "succeeded"),
    "journal_failure_stops_actions": ("append fails", "stop", "unwritten line"),
    "undo_runs_newest_first": ("undo", "newest first"),
    "secrets_are_rotated": ("secret", "rotate"),
    "trash_root_is_never_committed": ("never commit the trash root",),
    "paths_are_created_on_first_use": ("created", "first use"),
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


def section_blocks():
    """Each bullet or paragraph of the section, lowercased, without table rows."""
    blocks = [[]]
    for line in section_lines():
        text = line.strip()
        if text.startswith("- "):
            blocks.append([text])
        elif not text or text.startswith("|"):
            blocks.append([])
        else:
            blocks[-1].append(text)
    return [normalize(" ".join(block)).lower() for block in blocks if block]


def blocks_with(*terms):
    return [
        block
        for block in section_blocks()
        if all(term.lower() in block for term in terms)
    ]


def table_rows():
    return [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in section_lines()
        if line.lstrip().startswith("|")
    ]


def test_shared_contract_sections_are_kept_in_order():
    lines = CONVENTIONS.read_text(encoding="utf-8").splitlines()
    assert [line for line in lines if line.startswith("## ")] == DOCUMENT_HEADINGS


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


def test_trash_root_is_named_by_the_utc_date():
    assert blocks_with("`" + TRASH_ROOT + "`", "UTC date")


def test_settings_backup_level_is_global_or_project():
    assert blocks_with("`<level>`", "`global` or `project`")


def test_kinds_table_holds_exactly_the_four_contract_rows():
    rows = table_rows()
    assert rows[:1] == [KINDS_HEADER]
    assert set("".join(rows[1])) <= set("-:")
    assert rows[2:] == KINDS_ROWS


@pytest.mark.parametrize("terms", list(RULE_TERMS.values()), ids=list(RULE_TERMS))
def test_one_bullet_states_the_whole_rule(terms):
    assert blocks_with(*terms)


def test_rules_are_not_a_word_list_in_one_bullet():
    matches = [blocks_with(*terms) for terms in RULE_TERMS.values()]
    for block in section_blocks():
        assert sum(block in found for found in matches) <= len(RULE_TERMS) // 2


def test_hook_settings_entry_is_removed_first():
    sentences = [
        sentence
        for block in blocks_with("hook", "`settings-edit`")
        for sentence in re.split(r"(?<=[.;]) ", block)
    ]
    entry_first = r"\bremove\b.*\bentry\b.*\bfirst\b|\bfirst,? remove\b.*\bentry\b"
    assert [s for s in sentences if re.search(entry_first, s)]


def test_settings_file_is_backed_up_before_the_edit():
    copy_first = (
        r"`cp -p`.*\bbackup\b.*\bthen edit"
        r"|\bbefore\b.*\bedit.*`cp -p`.*\bbackup\b"
    )
    assert [b for b in blocks_with("confirm") if re.search(copy_first, b)]


def test_destructive_commands_still_need_confirmation():
    assert blocks_with("destructive commands", "only after explicit confirmation")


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


FILESYSTEM_SKILL = (
    Path(__file__).resolve().parents[2] / "skills" / "audit-filesystem" / "SKILL.md"
)
PLUGIN_CONVENTIONS = "${CLAUDE_PLUGIN_ROOT}/reference/conventions.md"
NEGATION = r"\b(no|not|never|neither|nor)\b|n't\b"
REPLACES = NEGATION + r"|\binstead\b|\bin place of\b|\breplac"


def step_lines(number):
    lines = FILESYSTEM_SKILL.read_text(encoding="utf-8").splitlines()
    heading = f"## Step {number}:"
    starts = [i for i, line in enumerate(lines) if line.startswith(heading)]
    assert len(starts) == 1
    body = lines[starts[0] + 1 :]
    end = next((i for i, line in enumerate(body) if line.startswith("## ")), len(body))
    return body[:end]


def step_prose(number):
    return normalize(" ".join(step_lines(number))).lower()


def step_blocks(number):
    """Each list item or paragraph of the step, lowercased."""
    blocks = [[]]
    for line in step_lines(number):
        text = line.strip()
        if re.match(r"([-*]|\d+\.) ", text):
            blocks.append([text])
        elif not text:
            blocks.append([])
        else:
            blocks[-1].append(text)
    return [normalize(" ".join(block)).lower() for block in blocks if block]


def step_blocks_with(number, *terms):
    return [b for b in step_blocks(number) if all(term in b for term in terms)]


def sentences(text):
    return re.split(r"(?<=[.;]) ", text)


def has_all(sentence, *patterns):
    return all(re.search(pattern, sentence) for pattern in patterns)


def test_filesystem_step_4_cites_the_contract_from_the_plugin_root():
    prose = normalize(" ".join(step_lines(4)))
    assert PLUGIN_CONVENTIONS in prose
    assert prose.count("reference/conventions.md") == prose.count(PLUGIN_CONVENTIONS)


def test_filesystem_step_4_names_the_undo_journal():
    assert JOURNAL_NAME in step_prose(4)


def test_filesystem_skill_drops_the_rm_rf_copy_paste_offer():
    prose = normalize(FILESYSTEM_SKILL.read_text(encoding="utf-8"))
    assert "`rm -rf` commands for stale plugin versions" not in prose


def test_filesystem_step_4_never_offers_a_bare_rm_rf():
    offers = [
        s
        for s in sentences(step_prose(4))
        if "rm -rf" in s and not re.search(REPLACES, s)
    ]
    assert offers == []


def test_filesystem_plugin_cleanup_is_offered_as_grouped_trash_moves():
    blocks = step_blocks_with(
        4, "stale plugin version", "orphaned plugin cache", "rm -rf", "group", "trash"
    )
    assert [b for b in blocks if re.search(r"\bmov", b)]


def test_filesystem_rm_rf_fix_is_neither_run_nor_offered_as_written():
    blocks = step_blocks_with(4, "stale plugin version", "orphaned plugin cache")
    refusal = (NEGATION, "rm -rf", r"\brun", r"\boffer", "as written")
    assert [s for b in blocks for s in sentences(b) if has_all(s, *refusal)]


def test_filesystem_step_2_report_shows_the_move_not_the_rm_rf():
    found = [
        s
        for s in sentences(step_prose(2))
        if has_all(s, "rm -rf", r"\bmov", REPLACES)
    ]
    assert found


def test_filesystem_orphan_configs_are_trash_moves_with_no_deletion_offer():
    blocks = step_blocks_with(
        4, "orphan project config", "projects-archive/", "trash root", "`trash`"
    )
    kind = r"\bkind\b[^.]*`trash`|`trash`[^.]*\bkind\b"
    assert [
        b
        for b in blocks
        if re.search(kind, b)
        and any(has_all(s, NEGATION, r"\bdelet") for s in sentences(b))
    ]
    assert "either deletion or archiving" not in step_prose(4)


def test_filesystem_stale_memory_trash_move_also_drops_the_index_line():
    blocks = step_blocks_with(4, "stale memor", "trash", "memory.md", "index line")
    assert [
        b
        for b in blocks
        if re.search(r"\bmov", b)
        and any(has_all(s, r"\bremov", "index line") for s in sentences(b))
        and any(has_all(s, r"re-?add", r"\bundo") for s in sentences(b))
    ]
    assert "review and remove" not in step_prose(4)


def test_filesystem_unresolved_info_findings_are_neither_deleted_nor_moved():
    unresolved = "source path could not be resolved"
    blocks = step_blocks_with(2, unresolved) + step_blocks_with(4, unresolved)
    refusal = (NEGATION, r"\bdelet", r"\bmov")
    assert [s for b in blocks for s in sentences(b) if has_all(s, *refusal)]


def test_filesystem_cleanup_still_needs_confirmation():
    gate = (r"\bconfirm", r"\bwithout\b|\bonly after\b|\bbefore\b")
    assert [s for s in sentences(step_prose(4)) if has_all(s, *gate)]


@pytest.mark.parametrize(
    "restated",
    ["| kind |", "mv -n", "cp -p", "test ! -e", "_checkup_trash", "settings-backup"],
)
def test_filesystem_step_4_points_at_the_contract_without_restating_it(restated):
    assert restated not in step_prose(4)
