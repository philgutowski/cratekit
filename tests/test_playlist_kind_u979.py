"""U979: a playlist row whose ``Attribute`` is NULL, as the live library holds, read by the spellings moved onto the one reading.

The live library holds five such rows, all soft deleted, nameless, with no parent, no
``Seq`` and no members. ``tests.test_rb_writer_db``'s disposable database carries that
row (:data:`NULL_KIND_ID`), so every library test reads it; these tests drive the read
paths with it, and with a live row of the same kind, which no library is measured to hold.
D1 applies.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import date
from types import SimpleNamespace

import pytest

from cratekit.core import rb_writer
from cratekit.core.cause import CratekitError
from cratekit.intake import native_plan, rotate
from cratekit.organize import account_mirror
from tests.test_organize import ONLY_MIRROR, _account_steps, _answered, _ok, _query
from tests.test_organize import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_organize import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_organize import machine as machine  # noqa: PLC0414
from tests.test_organize import seams as seams  # noqa: PLC0414
from tests.test_organize import world as world  # noqa: PLC0414
from tests.test_rb_writer_db import NULL_KIND_ID


def _row(attribute=-1, *, missing: bool = False, **fields) -> SimpleNamespace:
    values = {"ID": "7", "Name": "a node", "ParentID": "root", "rb_local_deleted": 0, **fields}
    if not missing:
        values["Attribute"] = attribute
    return SimpleNamespace(**values)


# 1. The one reading of a row's kind


@pytest.mark.parametrize(
    ("attribute", "kind", "folder", "plain"),
    [
        (None, None, False, False),
        (0, 0, False, True),
        (1, 1, True, False),
        (4, 4, False, False),
        (-128, -128, False, False),
        ("1", 1, True, False),
        ("not a kind", None, False, False),
    ],
)
def test_a_rows_kind_is_read_once_and_a_null_kind_is_neither_a_folder_nor_a_playlist(attribute, kind, folder, plain):
    row = _row(attribute)
    assert rb_writer.playlist_kind(row) == kind
    assert rb_writer.is_folder(row) is folder
    assert rb_writer.is_plain_playlist(row) is plain


def test_a_row_with_no_attribute_at_all_reads_as_it_always_did():
    """-1, the default every caller read before: neither a folder nor a playlist."""
    row = _row(missing=True)
    assert rb_writer.playlist_kind(row) == -1
    assert rb_writer.is_folder(row) is False and rb_writer.is_plain_playlist(row) is False


# 2. Each path that writes or removes, driven with the row


def test_moving_or_removing_a_null_kind_row_is_refused_naming_it_never_a_type_error():
    with pytest.raises(CratekitError) as raised:
        rb_writer.move_playlist_node(object(), _row(None), _row(1, ID="8"))
    cause = raised.value.cause
    assert cause.reason == "whitelist-violation"
    assert "no recorded kind" in cause.message and "'7'" in cause.message
    # A folder is still refused in its own words.
    with pytest.raises(CratekitError) as folder:
        rb_writer.move_playlist_node(object(), _row(1), _row(1, ID="8"))
    assert "a folder or a smart playlist" in folder.value.cause.message
    with pytest.raises(CratekitError) as removed:
        rb_writer.remove_playlist_node(object(), _row(None))
    assert removed.value.cause.reason == "whitelist-violation"
    assert "no recorded kind" in removed.value.cause.message


def test_adding_tracks_to_a_null_kind_row_is_refused_by_name_before_any_read():
    """A find asking only "not a folder" may hand one over; the one add seam names it."""
    with pytest.raises(CratekitError) as raised:
        rb_writer.add_memberships(object(), _row(None), ["1"])
    assert raised.value.cause.reason == "whitelist-violation"
    assert "adding tracks" in raised.value.cause.message
    assert "no recorded kind" in raised.value.cause.message


def test_removing_tracks_from_a_null_kind_row_is_refused_by_name_before_any_read():
    """Round two drove a move that soft deleted a membership from one under a clean exit."""
    with pytest.raises(CratekitError) as raised:
        rb_writer.remove_memberships(object(), _row(None), ["1"])
    assert raised.value.cause.reason == "whitelist-violation"
    assert "removing tracks from" in raised.value.cause.message
    assert "nothing is removed from it" in raised.value.cause.message


class _Analyze:
    def __init__(self, *rows) -> None:
        self.rows = rows

    def get_playlist(self, **_by):
        return list(self.rows)


def test_the_analyze_find_passes_over_a_null_kind_row_and_takes_the_live_playlist():
    name = native_plan.ANALYZE
    unknown = _row(None, ID="5", Name=name)
    plain = _row(0, ID="6", Name=name)
    assert native_plan.analyze_playlist(_Analyze(unknown, plain), "root") is plain
    assert native_plan.analyze_playlist(_Analyze(unknown), "root") is None


def test_the_rotation_leaves_a_null_kind_row_in_inbox_with_its_own_reason():
    left = rotate._classify(None, None, _row(None), place="INBOX", found=None, today=date(2026, 11, 30),
        archives={})
    assert isinstance(left, rotate.Left)
    assert left.kind == rotate.LEFT_NO_KIND and left.tracks is None
    assert "no recorded kind" in left.reason and "never a batch" in left.reason
    assert rotate.LEFT_SHOWN[rotate.LEFT_NO_KIND] == "a playlist row of no recorded kind"
    # A smart playlist is still left as one.
    smart = rotate._classify(None, None, _row(4), place="INBOX", found=None, today=date(2026, 11, 30),
        archives={})
    assert smart.kind == rotate.LEFT_SMART


# 3. The whole verb on a disposable library holding the measured row


def _null_rows(cfg) -> list[tuple]:
    return _query(
        cfg,
        "SELECT ID, Name, ParentID, Seq, rb_local_deleted FROM djmdPlaylist WHERE Attribute IS NULL",
    )


def test_organize_report_only_mirror_plans_on_a_library_holding_the_measured_row(world, monkeypatch):
    cfg = world[0]
    # THE FIXTURE CARRIES THE SHAPE MEASURED: soft deleted, nameless, no parent, no Seq.
    assert _null_rows(cfg) == [(NULL_KIND_ID, None, None, None, 1)]
    assert _answered()[0] == 0
    steps = _account_steps(_ok([*ONLY_MIRROR, "--report"]))
    assert steps and all(step["step"].startswith("mirror:") for step in steps), steps
    assert any(step["state"] == "planned" for step in steps), steps
    assert not any(step["state"] == "refused" for step in steps), steps


def test_a_live_null_kind_row_under_wip_is_named_and_not_mirrored_by_the_whole_verb(world):
    cfg = world[0]
    assert _answered()[0] == 0
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.executemany(
            "INSERT INTO djmdPlaylist (ID, Name, ParentID, Attribute, Seq, rb_local_deleted, "
            "created_at, updated_at) VALUES (?, ?, ?, ?, 1, 0, '2026-11-30', '2026-11-30')",
            [("97901", "WIP", "root", 1), ("97902", "kindless", "97901", None)],
        )
        conn.commit()
    report = _ok([*ONLY_MIRROR, "--report"])
    wip = [step for step in _account_steps(report) if step["step"] == f"mirror:{account_mirror.WIP}"]
    assert wip, _account_steps(report)
    text = repr(wip[0])
    assert "kindless, a playlist row of no recorded kind" in text
    assert "WIP kindless" not in text
