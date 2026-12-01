"""The guard's one untagging admission, a My Tag link's soft delete (R-2277).

A No vocals answer takes the vocal My Tags off a track. The guard suite pins
the removal and delete sets, so the link table has an admission of its own,
``untags``, held here: to its one table, to the soft delete marker, and to its
one asker, the vocal My Tag write.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from cratekit.core import rb_writer as W
from cratekit.core.cause import CratekitError
from cratekit.write import metadata_cli

LINK = "djmdSongMyTag"
MARKED = {W.SOFT_DELETE_COLUMN, "updated_at", "rb_local_usn"}


def test_the_untaggable_tables_are_exactly_the_my_tag_link_table():
    assert W.MYTAG_LINK_TABLE == LINK
    assert W.UNTAGGABLE_TABLES == frozenset({LINK})
    # Its own admission: neither pinned set moves.
    assert LINK not in W.REMOVABLE_TABLES and LINK not in W.DELETABLE_TABLES


def test_an_untagging_admits_the_marker_in_the_link_table_and_nowhere_else():
    assert W.guard_violations([], [(LINK, MARKED)], [], untags={LINK}) == []
    refused = W.guard_violations([], [(LINK, MARKED)], [])
    assert len(refused) == 1 and "soft delete marker" in refused[0], refused
    for table in (W.MEMBERSHIP_TABLE, W.PLAYLIST_TABLE, W.CONTENT_TABLE, "djmdMyTag"):
        violations = W.guard_violations([], [(table, MARKED)], [], untags={LINK})
        assert any("soft delete marker" in line for line in violations), (table, violations)


@pytest.mark.parametrize("table", ["djmdMyTag", "djmdSongPlaylist", "djmdContent", "djmdCue"])
def test_asking_for_an_untagging_in_any_other_table_is_itself_refused(table):
    violations = W.guard_violations([], [(table, {W.SOFT_DELETE_COLUMN})], [], untags={table})
    assert any("asks to untag" in line for line in violations), violations
    assert W.guard_violations([], [], [], untags={table}) != []


def test_an_untagging_admits_no_hard_delete_and_no_other_removal():
    refused = W.guard_violations([], [], [LINK], untags={LINK})
    assert len(refused) == 1 and "additive-only" in refused[0], refused
    # The removal admission does not reach the link table, nor the untagging a playlist.
    assert W.guard_violations([], [(LINK, MARKED)], [], removals={W.MEMBERSHIP_TABLE})
    assert W.guard_violations([], [(W.MEMBERSHIP_TABLE, MARKED)], [], untags={LINK})


def _src() -> Path:
    return Path(W.__file__).resolve().parents[1]


def _calls(name: str, keyword: str | None = None) -> dict[str, list[str]]:
    """Every call of ``name`` in ``src``, by module, with the ``keyword``'s value when asked."""
    found: dict[str, list[str]] = {}
    for path in sorted(_src().rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        if "_vendor" in path.parts or name not in text:
            continue
        for node in ast.walk(ast.parse(text)):
            if not isinstance(node, ast.Call):
                continue
            called = node.func
            if (called.attr if isinstance(called, ast.Attribute) else getattr(called, "id", "")) != name:
                continue
            words = [word for word in node.keywords if keyword is None or word.arg in (keyword, None)]
            if keyword is None or words:
                held = found.setdefault(path.relative_to(_src()).as_posix(), [])
                held.extend(ast.unparse(word.value) for word in words) if keyword else held.append(name)
    return found


def test_only_the_vocal_my_tag_write_asks_a_commit_to_admit_an_untagging():
    """A source guard, read as syntax: who passes ``untags`` (or a ``**`` mapping) to a judge."""
    asked = {
        module: values
        for judge in ("commit_guarded", "assert_session_whitelisted", "guard_violations")
        for module, values in _calls(judge, "untags").items()
    }
    assert asked == {
        "core/rb_writer.py": ["untags"],
        "write/metadata_cli.py": ["UNTAGS if counts['removed'] else ()"],
    }, asked
    assert metadata_cli.UNTAGS == (LINK,)


def test_only_the_vocal_my_tag_write_takes_a_tag_off():
    assert sorted(_calls("remove_my_tags")) == ["write/metadata_cli.py"]
    assert sorted(_calls("remove_mytags")) == ["write/metadata_cli.py"]


def test_a_removal_naming_any_but_the_three_vocal_values_refuses_before_a_row_is_read():
    class Untouchable:
        def __getattr__(self, name):
            raise AssertionError(f"the database was read: {name}")

    plan = {"items": [{"content_id": "1", "values": [], "removes": ["vox", "Deep"]}]}
    with pytest.raises(CratekitError) as caught:
        metadata_cli.remove_mytags(Untouchable(), plan)
    assert caught.value.cause.reason == "internal-error"
    assert "Deep" in caught.value.cause.message
    assert metadata_cli.remove_mytags(Untouchable(), {"items": [{"content_id": "1", "values": []}]}) == 0
