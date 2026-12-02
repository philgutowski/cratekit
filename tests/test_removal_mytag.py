"""U1051: a removed track's live My Tag links leave with it, deleted outright as rekordbox deletes them.

A252 at sitting 115 measured rekordbox 7.2.20's Remove from Collection on a
throwaway carrying one ``vox`` link: the link deleted outright, the ``vox``
value row untouched in every column, a membership already marked removed left
in place. Driven through ``crate sync removed`` and the writer's own removal on
``tests/test_sync_removed.py``'s disposable landed library, never the live one.
D1 applies.
"""

from __future__ import annotations

import pytest

from cratekit.core import rb_removal, rb_writer
from cratekit.sync import removed
from tests._sync_builders import exited
from tests.cli_drive import drive
from tests.test_sync_removed import (
    VERB,
    _apply,
    _by_title,
    _every_table,
    _opened,
    _package_calls,
    _query,
    _removal_record,
    _row,
    _sql,
)
from tests.test_sync_removed import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_sync_removed import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_sync_removed import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_sync_removed import fresh_cache as fresh_cache  # noqa: PLC0414
from tests.test_sync_removed import library as library  # noqa: PLC0414
from tests.test_sync_removed import machine as machine  # noqa: PLC0414
from tests.test_sync_removed import native_library as native_library  # noqa: PLC0414
from tests.test_sync_removed import offline as offline  # noqa: PLC0414
from tests.test_sync_removed import one_offered as one_offered  # noqa: PLC0414
from tests.test_sync_removed import pinned_day as pinned_day  # noqa: PLC0414
from tests.test_sync_removed import silence as silence  # noqa: PLC0414

LINK = rb_writer.MYTAG_LINK_TABLE
VOX, DYN = "u1051-vox", "u1051-dyn"


def _values(cfg) -> None:
    """The ``vox`` and ``dyn`` value rows, live, as A249's landing left them."""
    for key, name in ((VOX, "vox"), (DYN, "dyn")):
        _sql(
            cfg,
            'INSERT INTO "djmdMyTag" (ID, Seq, Name, Attribute, ParentID, rb_local_deleted, '
            "rb_local_usn, updated_at) VALUES (?, 1, ?, 0, 'root', 0, 7, '2026-12-01 10:00:00')",
            key,
            name,
        )


def _link(cfg, key: str, content_id: str, tag: str, *, marked: int | None = 0) -> None:
    _sql(
        cfg,
        f'INSERT INTO "{LINK}" (ID, MyTagID, ContentID, TrackNo, rb_local_deleted) '
        "VALUES (?, ?, ?, 0, ?)",
        key,
        tag,
        content_id,
        marked,
    )


def _table(cfg, table: str) -> list[tuple]:
    return _query(cfg, f'SELECT * FROM "{table}" ORDER BY ID')


def _tagged(cfg, *links: tuple[str, str, int | None]) -> str:
    """New1, the offered row, carrying ``links`` as (link id, value id, marker)."""
    _values(cfg)
    offered = _row(cfg, "New1")
    for key, tag, marked in links:
        _link(cfg, key, offered, tag, marked=marked)
    return offered


# The scenarios the brief names


def test_a_track_with_one_live_vox_link_leaves_and_the_link_with_it(one_offered):
    cfg = one_offered
    offered = _tagged(cfg, ("l-vox", VOX, 0))
    values = _table(cfg, "djmdMyTag")

    acted, _refused = _apply()

    assert _by_title(acted)["New1"]["action"] == removed.OFFERED
    assert _query(cfg, "SELECT COUNT(*) FROM djmdContent WHERE ID = ?", offered) == [(0,)]
    assert _query(cfg, f'SELECT COUNT(*) FROM "{LINK}" WHERE ContentID = ?', offered) == [(0,)]
    # The value row untouched in every column, its count and time included.
    assert _table(cfg, "djmdMyTag") == values
    recorded = _removal_record(cfg).detail[rb_writer.RECORDED_REMOVALS_KEY]
    (row,) = recorded["rows"]
    assert row["my_tag_links"] == [{"id": "l-vox", "my_tag_id": VOX}]
    assert recorded["deleted"][LINK] == 1


def test_a_track_with_a_vox_and_a_dyn_link_loses_both_and_neither_value_moves(one_offered):
    cfg = one_offered
    offered = _tagged(cfg, ("l-vox", VOX, 0), ("l-dyn", DYN, 0))
    values = _table(cfg, "djmdMyTag")

    _apply()

    assert _query(cfg, f'SELECT COUNT(*) FROM "{LINK}" WHERE ContentID = ?', offered) == [(0,)]
    assert _table(cfg, "djmdMyTag") == values
    (row,) = _removal_record(cfg).detail[rb_writer.RECORDED_REMOVALS_KEY]["rows"]
    assert row["my_tag_links"] == [
        {"id": "l-dyn", "my_tag_id": DYN},
        {"id": "l-vox", "my_tag_id": VOX},
    ]


def test_a_link_already_marked_removed_is_left_unchanged_and_the_removal_goes_ahead(one_offered):
    cfg = one_offered
    offered = _tagged(cfg, ("l-marked", VOX, 1), ("l-dyn", DYN, 0))
    (marked,) = _query(cfg, f'SELECT * FROM "{LINK}" WHERE ID = ?', "l-marked")

    acted, _refused = _apply()

    assert _by_title(acted)["New1"]["action"] == removed.OFFERED
    assert _query(cfg, "SELECT COUNT(*) FROM djmdContent WHERE ID = ?", offered) == [(0,)]
    assert _query(cfg, f'SELECT * FROM "{LINK}" WHERE ContentID = ?', offered) == [marked]
    (row,) = _removal_record(cfg).detail[rb_writer.RECORDED_REMOVALS_KEY]["rows"]
    assert row["my_tag_links"] == [{"id": "l-dyn", "my_tag_id": DYN}]


def test_a_link_beside_another_unmeasured_table_is_still_kept_with_that_table_named(one_offered):
    cfg = one_offered
    offered = _tagged(cfg, ("l-vox", VOX, 0))
    _sql(cfg, 'INSERT INTO "djmdSongSampler" (ID, ContentID) VALUES (?, ?)', "s-1", offered)
    links = _table(cfg, LINK)

    # Nothing offered, so no gate is asked and the drive exits at once.
    acted = exited(drive(VERB))

    kept = _by_title(acted)["New1"]
    assert (kept["action"], kept["why"]) == (removed.KEPT, removed.UNMEASURED)
    assert kept["kept_by"] == ["djmdSongSampler"]
    assert _query(cfg, "SELECT COUNT(*) FROM djmdContent WHERE ID = ?", offered) == [(1,)]
    assert _table(cfg, LINK) == links


def test_a_link_whose_marker_cannot_be_read_keeps_the_track_and_the_writer_refuses_it(one_offered):
    """Whether it is live is not known, so whether rekordbox would delete it is not either."""
    cfg = one_offered
    offered = _tagged(cfg, ("l-null", VOX, None))
    before = _every_table(cfg)
    with _opened(cfg) as handle:
        assert rb_writer.CollectionRemoval.held(handle, [offered]) == {offered: {LINK: 1}}
        with pytest.raises(rb_writer.RekordboxUnavailable, match="never measured"):
            rb_writer.CollectionRemoval.prepare(handle, [offered])
        with pytest.raises(rb_writer.RekordboxUnavailable, match="never measured"):
            rb_writer.remove_from_collection(handle, offered)
    assert _every_table(cfg) == before


# The confinement, from SQL before the commit


def test_the_confinement_refuses_a_my_tag_value_changed_or_deleted_beside_the_removal(one_offered):
    cfg = one_offered
    offered = _tagged(cfg, ("l-vox", VOX, 0))
    before = _every_table(cfg)
    for touch in ("change", "delete"):
        with _opened(cfg) as handle:
            reading = rb_writer.database_reading(handle)
            rb_writer.remove_from_collection(handle, offered)
            (value,) = [one for one in handle.get_my_tag() if str(one.ID) == VOX]
            if touch == "change":
                value.Name = "male vox"
            else:
                handle.delete(value)
            with pytest.raises(rb_writer.RekordboxUnavailable, match="djmdMyTag row"):
                rb_writer.assert_collection_removal_confined(handle, reading, removed=[offered])
    assert _every_table(cfg) == before


def test_the_confinement_refuses_a_link_marked_rather_than_deleted(one_offered, monkeypatch):
    cfg = one_offered
    offered = _tagged(cfg, ("l-vox", VOX, 0))
    before = _every_table(cfg)
    monkeypatch.setattr(rb_removal, "REMOVAL_LINK_TABLES", ())
    with _opened(cfg) as handle:
        reading = rb_writer.database_reading(handle)
        rb_writer.remove_from_collection(handle, offered)
        (link,) = list(handle.get_my_tag_songs(ContentID=offered))
        link.rb_local_deleted = 1
        with pytest.raises(rb_writer.RekordboxUnavailable, match="still names the removed"):
            rb_writer.assert_collection_removal_confined(handle, reading, removed=[offered])
    assert _every_table(cfg) == before


def test_the_confinement_refuses_a_marked_link_deleted_with_its_track(one_offered):
    cfg = one_offered
    offered = _tagged(cfg, ("l-marked", VOX, 1))
    before = _every_table(cfg)
    with _opened(cfg) as handle:
        reading = rb_writer.database_reading(handle)
        rb_writer.remove_from_collection(handle, offered)
        (link,) = list(handle.get_my_tag_songs(ContentID=offered))
        handle.delete(link)
        with pytest.raises(rb_writer.RekordboxUnavailable, match="marked removed"):
            rb_writer.assert_collection_removal_confined(handle, reading, removed=[offered])
    assert _every_table(cfg) == before


# The whitelist's own admission


def test_an_unlinking_admits_a_hard_delete_in_the_link_table_and_nothing_else():
    W = rb_writer
    assert W.guard_violations([], [], [LINK], unlinks={LINK}) == []
    # Unnamed, refused, as every delete outside its admission is.
    assert any("additive-only" in one for one in W.guard_violations([], [], [LINK]))
    # It admits no soft delete marker: a removal cannot untag a link.
    marked = W.guard_violations(
        [], [(LINK, {W.SOFT_DELETE_COLUMN})], [], deletions=W.DELETABLE_TABLES, unlinks={LINK}
    )
    assert any("soft delete marker" in one for one in marked), marked
    # And it names the link table alone.
    for table in ("djmdMyTag", W.MEMBERSHIP_TABLE, W.CONTENT_TABLE, W.PLAYLIST_TABLE):
        refused = W.guard_violations([], [], [table], unlinks={table})
        assert any("asks to unlink" in one for one in refused), table
    assert W.UNLINKABLE_TABLES == frozenset({LINK})
    assert W.REMOVAL_REACH == W.DELETABLE_TABLES | {LINK}


def test_only_the_collection_removal_asks_a_commit_to_admit_an_unlinking():
    """A source guard, read as syntax: who passes ``unlinks``."""
    askers = sorted(
        {f"{module}::{name}" for module, name, keywords in _package_calls() if "unlinks" in keywords}
    )
    assert askers == [
        "core/rb_writer.py::assert_session_whitelisted",
        "core/rb_writer.py::commit_guarded",
        "core/rb_writer.py::guard_violations",
    ], askers
