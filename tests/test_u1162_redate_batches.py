"""U1162: ``crate playlist redate`` gives a date first batch playlist the month at the end.

Only where a batch is: directly under INBOX or in a year of its Archive. Renamed
by identifier in the same guarded commit as every redate, rehearsed first, when
a native landing's record names the playlist by id, since every reader of a
batch follows that id; held ``referenced`` directly under INBOX when only its
name and its batch folder make it a batch, since rotate finds it by that name.
A date first name that is no batch, and one outside those folders, is left.
"""

from __future__ import annotations

from datetime import date, datetime

from cratekit.core import session
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import batch_name, inbox_order, native, redate, rotate
from tests.test_inbox_rotate import DECLARED, INTAKE, _handle, _node
from tests.test_playlist_redate import _items, _names, _redate, _rehearsed
from tests.test_playlist_redate import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_playlist_redate import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_playlist_redate import library as library  # noqa: PLC0414
from tests.test_playlist_redate import machine as machine  # noqa: PLC0414

CRATE = "2026-12-18 Alex Twin crate"


def _landed(cfg, playlist_id: str, name: str, batch: str, landed: date, seq: int) -> None:
    """A native landing's committed record: its batch playlist by id and its filed folder."""
    started = datetime.combine(landed, datetime.min.time().replace(hour=12, minute=seq)).astimezone()
    ident, stamp = f"{started.strftime('%Y%m%dT%H%M%S')}-landing", started.isoformat()
    record = session.SessionRecord(ident, native.WORKFLOW, stamp, session.SessionState.CLOSED)
    record.sources, record.ended = {INTAKE: str(session.SourceState.COMMITTED)}, stamp
    record.detail = {
        native.BATCH_PLAYLIST_KEY: {"id": playlist_id, "name": name},
        native.FILED_BATCH_KEY: {"batch": batch, "folder": f"filed/{batch}"},
    }
    session.write_record(record, cfg)


def test_recorded_batches_take_the_month_at_the_end_and_rotate_and_a_landing_still_find_them(library):
    cfg, ids = library
    crate = _node(cfg, CRATE, under=ids.inbox)
    crate_two = _node(cfg, f"{CRATE} 2", under=ids.inbox)
    later = _node(cfg, "Alex Twin crate dec 26", under=ids.inbox)
    bridged = _node(cfg, "2026-12-01 Bridged", under=ids.inbox, batch_folder=True)
    mine = _node(cfg, "2026-10-03 Mine", under=ids.inbox)
    archive = _node(cfg, inbox_order.archive_display(DECLARED), under=ids.inbox, folder=True)
    year = _node(cfg, "2026", under=archive, folder=True)
    archived = _node(cfg, "2026-11-02 Downloads", under=year, batch_folder=True)
    unproved = _node(cfg, "2026-11-03 Unproved", under=year)
    away = _node(cfg, CRATE, under=ids.elsewhere)
    # A folder of a person's own under INBOX is no place a batch is, whatever records it.
    picks = _node(cfg, "Lisa picks", under=ids.inbox, folder=True)
    picked = _node(cfg, "2026-11-05 Picked", under=picks, batch_folder=True)
    _landed(cfg, picked, "2026-11-05 Picked", "2026-11-05 Picked", date(2026, 11, 5), 0)
    for seq, (key, name) in enumerate(((crate, CRATE), (crate_two, f"{CRATE} 2"))):
        _landed(cfg, key, name, name, date(2026, 12, 18), seq)
    _landed(cfg, later, "Alex Twin crate dec 26", "2026-12-19 Alex Twin crate", date(2026, 12, 19), 0)

    rehearsed = _rehearsed()
    assert rehearsed["data"]["totals"]["rehearsal"]["renamed"] == 3
    code, done = _redate()
    assert code == int(ExitCode.OK), done
    after = _names(cfg)
    # Numbered past the name INBOX already holds, the oldest first, never merged.
    assert after[crate] == "Alex Twin crate dec 26 2"
    assert after[crate_two] == "Alex Twin crate dec 26 3"
    assert after[later] == "Alex Twin crate dec 26"
    # In Archive's year nothing reads it by name, so its folder proves it enough.
    assert after[archived] == "Downloads nov 26"
    # Rotate finds an unrecorded batch by its name and its folder, so it is held.
    assert after[bridged] == "2026-12-01 Bridged"
    assert "rotate finds it" in {
        one["name"]: one["why"] for one in done["data"]["items"]
    }["2026-12-01 Bridged"]
    assert _items(done, redate.REFERENCED) == {"2026-12-01 Bridged": ""}
    # No record and no folder: a person's playlist, not listed; elsewhere, not read.
    assert (after[mine], after[unproved], after[away]) == ("2026-10-03 Mine", "2026-11-03 Unproved", CRATE)
    assert after[picked] == "2026-11-05 Picked"
    listed = {one["name"] for one in done["data"]["items"]}
    assert not {"2026-10-03 Mine", "2026-11-03 Unproved", "2026-11-05 Picked"} & listed
    assert [one["where"] for one in done["data"]["items"] if one["name"] == CRATE] == [redate.INBOX]

    # EVERY READER OF A BATCH FOLLOWS ITS ID: rotate's record, and a landing into it again.
    landings = rotate.landings(cfg)
    assert {crate, crate_two, later} <= set(landings.by_id)
    with _handle(cfg) as handle:
        assert native.recorded_batch_playlist(cfg, handle, CRATE, ids.inbox) == (
            crate, "Alex Twin crate dec 26 2",
        )
        assert native.batch_inbox_name(cfg, handle, CRATE, ids.inbox, base="Alex Twin crate dec 26") == (
            "Alex Twin crate dec 26 2", crate, False,
        )

    # A SECOND RUN PLANS NOTHING NEW.
    code, again = _redate()
    assert code == int(ExitCode.OK), again
    assert _items(again, redate.RENAME) == {}


def test_a_batch_whose_folder_cannot_be_read_is_held_and_one_with_no_folder_is_not_listed():
    seen = redate.Readers(
        inbox_names=frozenset(), batch_ids=frozenset({"9"}), frozen={}, computed={}, ledger_sets={}
    )

    def found(key: str, name: str, parent: str) -> redate._Found:
        form = batch_name.date_first_form(name, counted=lambda _head: False)
        assert form is not None
        return redate._Found(key, parent, redate.INBOX, name, form)

    rows = [
        found("1", "2026-12-01 Unread", "root"),
        found("2", "2026-12-02 Gone", "root"),
        found("9", "2026-12-03 Recorded", "root"),
    ]
    reads = {"2026-12-01 Unread": None, "2026-12-02 Gone": False, "2026-12-03 Recorded": None}
    decided = redate._inbox_items(rows, set(), seen, root_id="root", there=reads.__getitem__)
    by_name = {one.name: one for one in decided}
    assert set(by_name) == {"2026-12-01 Unread", "2026-12-03 Recorded"}
    assert by_name["2026-12-01 Unread"].action == redate.REFERENCED
    assert "could not be read" in by_name["2026-12-01 Unread"].why
    assert by_name["2026-12-03 Recorded"].action == redate.RENAME
    assert by_name["2026-12-03 Recorded"].to == "Recorded dec 26"
