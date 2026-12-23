"""R-2986: an add the mirror could not say had landed is the product's, never a person's. D1 applies."""

from __future__ import annotations

import dataclasses
import json
from datetime import datetime, timedelta, timezone

import pytest

from cratekit.core import config, tags
from cratekit.modules.outbound import ledger, mirror
from cratekit.modules.outbound import mirror_edits as edits
from cratekit.modules.outbound.service import PlaylistListing
from cratekit.organize import mirror_frozen
from cratekit.organize.steps import NOTHING
from tests.test_organize_mirror_edits import GENRES, Machine
from tests.test_organize_mirror_edits import _field_policies as _field_policies  # noqa: PLC0414
from tests.test_organize_mirror_edits import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_organize_mirror_edits import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_organize_mirror_edits import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_organize_mirror_edits import configured as configured  # noqa: PLC0414
from tests.test_organize_mirror_edits import installed as installed  # noqa: PLC0414
from tests.test_organize_mirror_edits import library as library  # noqa: PLC0414
from tests.test_organize_mirror_edits import machine as machine  # noqa: PLC0414

TO = "Tech House Med"
ASKED = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
MOVED = "2026-11-05 10:00:00.000 +00:00"


def at(**after) -> str:
    return (ASKED + timedelta(**after)).isoformat()


def entry(machine, title: str = TO) -> ledger.MirrorPlaylist:
    folder = title.rsplit(" ", 1)[0]
    return ledger.mirror_folders(machine.cfg)[folder].playlists[title]


def asked_at(machine, when: str, title: str = TO) -> None:
    """Date the playlist's unconfirmed adds, as a run at ``when`` would have."""
    path = config.state_path("outbound_writes", machine.cfg)
    document = json.loads(path.read_text(encoding="utf-8"))
    held = document["mirrors"][title.rsplit(" ", 1)[0]]["playlists"][title]
    held["unconfirmed"] = dict.fromkeys(held["unconfirmed"], when)
    path.write_text(json.dumps(document), encoding="utf-8")


def unfile(machine) -> None:
    machine.sql("UPDATE djmdSongPlaylist SET rb_local_deleted = 1 WHERE ContentID = '1'")


@pytest.fixture
def unsure(machine: Machine) -> Machine:
    """Track 1 moved in rekordbox to Tech House Med, whose add landed and nothing said so."""
    machine.move_in_rekordbox("1", ("Tech House", "Med"), MOVED)
    machine.account.unsaid.add("r1")
    machine.run()
    machine.account.unsaid.clear()
    assert machine.held(TO) == ["r1"] and machine.held("Deep House Low") == []
    return machine


def unchanged(machine, step) -> None:
    """The library as the test left it: no edit taken, no tag, genre or place written."""
    assert step.state == NOTHING and step.items == []
    assert tags.read_genre_from_file(machine.files["1"]) == "Deep House"
    assert machine.genre_row("1") == GENRES["Deep House"]


def test_the_mirror_records_an_unconfirmed_add_apart_from_what_it_agreed(unsure):
    held = entry(unsure)
    assert held.agreed == frozenset() and held.refused == frozenset()
    assert set(held.unconfirmed) == {"r1"}
    assert edits.moment(held.unconfirmed["r1"]) is not None


def test_a_row_unfiled_after_its_add_was_left_unconfirmed_is_not_filed_back(unsure):
    unfile(unsure)
    _area, step, shared = unsure.plan()
    assert shared.reading().decided.decisions == (), "the mirror's own add read as a person's"
    _area, step = unsure.run()
    unchanged(unsure, step)
    assert unsure.places("1") == set()
    assert unsure.held(TO) == [], "rekordbox no longer files it, so the mirror takes it off"
    unsure.plans_nothing()


def test_a_row_filed_elsewhere_after_it_is_rekordboxs_and_no_step_names_a_person(unsure):
    unsure.sql(
        "UPDATE djmdSongPlaylist SET PlaylistID = ? WHERE ID = 'moved-1'", unsure.playlists[("Tech House", "High")]
    )
    area, step, shared = unsure.plan()
    assert shared.reading().decided.decisions == ()
    assert "put in" not in json.dumps([one.items for one in (*area.steps, step)])
    _area, step = unsure.run()
    unchanged(unsure, step)
    assert unsure.places("1") == {("Tech House", "High")}
    assert (unsure.held(TO), unsure.held("Tech House High")) == ([], ["r1"])
    unsure.plans_nothing()


def test_an_unconfirmed_add_found_on_the_account_is_agreed_and_the_word_dropped(unsure):
    _area, step = unsure.run()
    unchanged(unsure, step)
    assert entry(unsure).agreed == {"r1"} and entry(unsure).unconfirmed == {}
    unsure.plans_nothing()
    # And a person's removal of it from then on is read as one.
    unsure.take_off(TO, "r1")
    _area, _step, shared = unsure.plan()
    assert [one.outcome for one in shared.reading().decided.decisions] == [edits.UNFILE]


def test_an_add_that_never_landed_is_asked_for_again_and_is_no_refusal_or_removal(unsure):
    unsure.take_off(TO, "r1")
    area, step, shared = unsure.plan()
    assert shared.reading().decided.decisions == ()
    (line,) = [one for made in area.steps for one in made.items if one.get("playlist") == TO]
    assert line["add"] == 1 and "refused before" not in line
    _area, step = unsure.run()
    unchanged(unsure, step)
    assert unsure.held(TO) == ["r1"]
    assert (entry(unsure).agreed, entry(unsure).refused, entry(unsure).unconfirmed) == ({"r1"}, frozenset(), {})


def test_an_add_asked_again_and_refused_is_refused_and_no_longer_unconfirmed(unsure):
    unsure.take_off(TO, "r1")
    unsure.account.unaddable.add("r1")
    unsure.run()
    assert entry(unsure).refused == {"r1"} and entry(unsure).unconfirmed == {}


def test_a_track_a_person_adds_beside_one_left_unconfirmed_is_still_filed(unsure):
    unsure.take_off("Deep House Med", "r2")
    unsure.put_in(TO, "r2")
    unsure.run()
    assert unsure.places("2") == {("Tech House", "Med")}
    assert unsure.places("1") == {("Tech House", "Med")}


def test_a_track_a_person_puts_there_long_after_the_ask_is_filed_as_theirs(unsure):
    """It never landed, rekordbox let it go, and a person put it there on the account a day on."""
    unfile(unsure)
    asked_at(unsure, at())
    unsure.account.added_at[(unsure.remote(TO), "r1")] = at(days=1)
    unsure.run()
    assert unsure.places("1") == {("Tech House", "Med")}
    assert unsure.held(TO) == ["r1"]
    unsure.run()
    assert entry(unsure).unconfirmed == {} and entry(unsure).agreed == {"r1"}


def test_one_the_account_lacks_long_after_the_ask_is_forgotten_and_one_just_asked_is_kept(unsure):
    unfile(unsure)
    unsure.take_off(TO, "r1")
    unsure.run()
    assert set(entry(unsure).unconfirmed) == {"r1"}, "a listing from before the add would lack it too"
    asked_at(unsure, at())
    unsure.run()
    assert entry(unsure).unconfirmed == {}


def test_one_a_short_listing_leaves_out_keeps_its_word(unsure):
    """Hidden from the listing and counted, then listed again once rekordbox let it go (R-2986)."""
    asked_at(unsure, at())
    unfile(unsure)
    unsure.account.hidden[unsure.remote(TO)] = {"r1"}
    unsure.run()
    assert set(entry(unsure).unconfirmed) == {"r1"}
    unsure.account.hidden.clear()
    _area, step = unsure.run()
    unchanged(unsure, step)
    assert unsure.places("1") == set() and unsure.held(TO) == []


def _high(machine) -> None:
    machine.sql(
        "UPDATE djmdSongPlaylist SET PlaylistID = ? WHERE ID = 'moved-1'", machine.playlists[("Tech House", "High")]
    )


@pytest.mark.parametrize("dated", [True, False], ids=["dated", "undated"])
@pytest.mark.parametrize("away", [unfile, _high], ids=["unfiled", "elsewhere"])
def test_a_track_a_person_puts_back_after_the_mirror_took_it_off_is_theirs(unsure, away, dated):
    """The mirror listed its own add and took it off, so one there again within the hour is an edit.

    Asked five minutes before now, inside the window that would keep the word otherwise.
    """
    just = datetime.now(timezone.utc) - timedelta(minutes=5)
    asked_at(unsure, just.isoformat())
    away(unsure)
    unsure.run()
    assert unsure.held(TO) == [] and entry(unsure).unconfirmed == {}
    if "r1" in unsure.held("Tech House High"):
        unsure.take_off("Tech House High", "r1")
    unsure.put_in(TO, "r1", at=(just + timedelta(minutes=10)).isoformat() if dated else "")
    _area, step = unsure.run()
    assert step.items, "the edit was not taken"
    assert unsure.places("1") == {("Tech House", "Med")} and unsure.held(TO) == ["r1"]


def test_only_what_was_taken_off_loses_its_word(installed):
    ledger.reserve_mirror_folder(installed, "INBOX", lambda: "f1")
    ledger.reserve_mirror_playlist(installed, "INBOX", "INBOX A", lambda: "p1")
    ledger.record_mirror_unconfirmed(installed, "INBOX", "INBOX A", ["r1", "r2"])
    ledger.settle_mirror_removal(installed, "INBOX", "INBOX A", ["r1", "r9"], ["r1", "r9"])
    assert set(ledger.mirror_folders(installed)["INBOX"].playlists["INBOX A"].unconfirmed) == {"r2"}


def test_one_asked_again_and_landed_on_a_short_playlist_is_agreed_and_a_removal_is_a_persons(unsure):
    """Known to have landed, whatever the short listing before it left out."""
    remote = unsure.remote(TO)
    unsure.take_off(TO, "r1")
    unsure.account.playlists[remote].append("r9")
    unsure.account.hidden[remote] = {"r9"}
    unsure.run()
    assert entry(unsure).agreed == {"r1"} and entry(unsure).unconfirmed == {}
    unsure.take_off(TO, "r1")
    unsure.take_off(TO, "r9")
    _area, _step, shared = unsure.plan()
    assert [one.outcome for one in shared.reading().decided.decisions] == [edits.UNFILE]


def test_a_playlist_never_agreed_and_listed_short_plans(unsure):
    unsure.forget_snapshots()
    unsure.account.hidden[unsure.remote(TO)] = {"r1"}
    unsure.run()
    assert set(entry(unsure).unconfirmed) <= {"r1"} and entry(unsure).agreed is not None


def test_a_removal_the_account_refused_keeps_the_word(unsure, monkeypatch):
    from cratekit.core.cause import Scope, refuse

    def refusing(*_args):
        raise refuse("outbound-remove-refused", "not now", scope=Scope.SOURCE, origin=("test",))

    unfile(unsure)
    with monkeypatch.context() as patched:
        patched.setattr(unsure.account, "remove_tracks", refusing)
        unsure.run()
    _area, step = unsure.run()
    unchanged(unsure, step)
    assert unsure.places("1") == set() and unsure.held(TO) == []


def test_a_stop_after_the_add_leaves_it_recorded(machine, monkeypatch):
    """The snapshot is written last, so a stop before it must not lose whose the track is."""
    machine.move_in_rekordbox("1", ("Tech House", "Med"), MOVED)
    machine.account.unsaid.add("r1")

    real = ledger.record_mirror_agreed

    def stopped(cfg, folder, agreed):
        if folder == "Tech House" and machine.held(TO):
            raise KeyboardInterrupt
        real(cfg, folder, agreed)

    with monkeypatch.context() as patched:
        patched.setattr(ledger, "record_mirror_agreed", stopped)
        with pytest.raises(KeyboardInterrupt):
            machine.run()
    machine.account.unsaid.clear()
    assert machine.held(TO) == ["r1"] and set(entry(machine).unconfirmed) == {"r1"}
    unfile(machine)
    _area, step = machine.run()
    unchanged(machine, step)
    assert machine.places("1") == set()


def test_the_frozen_plan_reads_the_unconfirmed_adds_its_gate_read(unsure):
    """The gate's own plan can settle the word; the apply still rebuilds what the gate showed."""
    recorded = ledger.mirror_folders(unsure.cfg)
    before = dict(recorded["Tech House"].playlists[TO].unconfirmed)
    settled = dataclasses.replace(recorded["Tech House"].playlists[TO], unconfirmed={}, agreed=frozenset({"r1"}))
    now = {"Tech House": dataclasses.replace(recorded["Tech House"], playlists={TO: settled})}
    frozen = mirror_frozen.Frozen(
        library=None, matches={}, agreed={"Tech House": {TO: (settled.remote_id, frozenset())}},
        unconfirmed={"Tech House": {TO: before}},
    )
    read = mirror_frozen.overlay(now, frozen)["Tech House"].playlists[TO]
    assert (read.agreed, read.unconfirmed) == (frozenset(), before)


def test_the_snapshot_takes_an_unconfirmed_add_only_as_the_account_lists_it():
    asked = {"a": at(), "b": at(), "c": at(), "d": "unread"}
    added = {"a": at(minutes=60), "b": at(minutes=61), "d": at(days=9)}
    assert edits.agreed_with(frozenset({"x"}), asked, {"a", "b", "d", "y"}, added) == {"x", "a", "d"}
    assert edits.agreed_with(frozenset(), asked, {"c"}, {}) == {"c"}
    assert edits.agreed_with(None, asked, {"a"}, added) is None


def test_the_word_is_kept_while_the_account_may_not_show_the_add_yet():
    asked = {"on": at(), "off": at(), "held": at(), "unread": "never"}
    kept = {"off": at(), "held": at()}
    assert edits.unconfirmed_after(asked, {"on", "held"}, {"held"}, ASKED + timedelta(hours=6)) == kept
    late = ASKED + timedelta(hours=6, seconds=1)
    assert edits.unconfirmed_after(asked, {"on", "held"}, {"held"}, late) == {"held": at()}


def test_a_retired_playlist_whose_own_add_was_unconfirmed_holds_no_edit():
    held = ledger.MirrorPlaylist("INBOX A", "p1", agreed=frozenset({"a"}), unconfirmed={"b": at()})
    listing = PlaylistListing(
        names={"a": ("Ann", "One"), "b": ("Bo", "Two")}, listed=2, declared=2, added={"b": at(minutes=1)}
    )
    assert mirror.untaken(held, listing) == ""
    theirs = dataclasses.replace(listing, added={"b": at(days=1)})
    assert "1 track(s) were put in it on the account (Bo - Two)" in mirror.untaken(held, theirs)


def test_a_ledger_written_before_this_loads_and_an_unreadable_word_is_none(installed):
    ledger.reserve_mirror_folder(installed, "Deep House", lambda: "f1")
    ledger.reserve_mirror_playlist(installed, "Deep House", "Deep House Low", lambda: "p1")
    ledger.record_mirror_agreed(installed, "Deep House", {"Deep House Low": ("p1", {"r1"}, set())})
    path = config.state_path("outbound_writes", installed)
    document = json.loads(path.read_text(encoding="utf-8"))
    held = document["mirrors"]["Deep House"]["playlists"]["Deep House Low"]
    assert "unconfirmed" not in held, "a playlist with none is written as it always was"
    assert ledger.mirror_folders(installed)["Deep House"].playlists["Deep House Low"].unconfirmed == {}
    held["unconfirmed"] = ["r2"]
    path.write_text(json.dumps(document), encoding="utf-8")
    read = ledger.mirror_folders(installed)["Deep House"].playlists["Deep House Low"]
    assert read.unconfirmed == {} and read.agreed == {"r1"}


def test_each_chunks_unconfirmed_adds_are_kept_beside_the_others(installed):
    ledger.reserve_mirror_folder(installed, "Deep House", lambda: "f1")
    ledger.reserve_mirror_playlist(installed, "Deep House", "Deep House Low", lambda: "p1")
    for one in ("r1", "r2"):
        ledger.record_mirror_unconfirmed(installed, "Deep House", "Deep House Low", [one])
    held = ledger.mirror_folders(installed)["Deep House"].playlists["Deep House Low"]
    assert set(held.unconfirmed) == {"r1", "r2"}


def test_a_track_the_library_took_an_edit_for_loses_its_word(installed):
    ledger.reserve_mirror_folder(installed, "Deep House", lambda: "f1")
    ledger.reserve_mirror_playlist(installed, "Deep House", "Deep House Low", lambda: "p1")
    ledger.record_mirror_unconfirmed(installed, "Deep House", "Deep House Low", ["r1", "r2"])
    ledger.record_mirror_agreed(installed, "Deep House", {"Deep House Low": ("p1", set(), set())})
    ledger.settle_mirror_tracks(
        installed, [("Deep House", "Deep House Low", "r1", True), ("Deep House", "Deep House Low", "r2", False)]
    )
    held = ledger.mirror_folders(installed)["Deep House"].playlists["Deep House Low"]
    # r2 was not seen there, which a listing from before the add would say too.
    assert held.agreed == {"r1"} and set(held.unconfirmed) == {"r2"}


def _stopped(machine, monkeypatch, how: str) -> None:
    """A run whose add of track 1 to Tech House Med lands before the folder's writes stop.

    ``later``: track 2's add to Tech House Unsorted, the folder's next playlist, raised.
    ``own``: the add's own call raised once its request had landed.
    """
    if machine.places("1") != {("Tech House", "Med")}:
        machine.move_in_rekordbox("1", ("Tech House", "Med"), MOVED)
    with monkeypatch.context() as patched:
        if how == "later":
            machine.move_in_rekordbox("2", ("Tech House", "Unsorted"), MOVED)
            patched.setattr(machine.account, "fail_on", frozenset({"r2"}))
        else:
            real = machine.account.add_tracks

            def landing(playlist_id, remote_ids):
                real(playlist_id, remote_ids)
                raise RuntimeError("the connection went once the add had landed")

            patched.setattr(machine.account, "add_tracks", landing)
        with pytest.raises(RuntimeError):
            machine.run()
    assert machine.held(TO) == ["r1"] and entry(machine).agreed == frozenset()


STOPS = pytest.mark.parametrize("how", ["later", "own"])


@STOPS
def test_an_add_that_landed_before_a_stop_is_the_mirrors_own(machine, monkeypatch, how):
    _stopped(machine, monkeypatch, how)
    unfile(machine)
    _area, step, shared = machine.plan()
    assert shared.reading().decided.decisions == (), "the mirror's own add read as a person's"
    _area, step = machine.run()
    unchanged(machine, step)
    assert machine.places("1") == set() and machine.held(TO) == []
    assert entry(machine).unconfirmed == {}
    machine.plans_nothing()


@STOPS
def test_a_track_asked_for_hours_ago_and_asked_again_before_a_stop_is_the_mirrors_own(
    unsure, monkeypatch, how
):
    """The first ask was lost; the second landed, and is judged by its own time."""
    unsure.take_off(TO, "r1")
    old = datetime.now(timezone.utc) - timedelta(hours=5)
    asked_at(unsure, old.isoformat())
    before = datetime.now(timezone.utc)
    _stopped(unsure, monkeypatch, how)
    assert edits.moment(entry(unsure).unconfirmed["r1"]) >= before
    unsure.account.added_at[(unsure.remote(TO), "r1")] = datetime.now(timezone.utc).isoformat()
    unfile(unsure)
    _area, step = unsure.run()
    unchanged(unsure, step)
    assert unsure.places("1") == set() and unsure.held(TO) == []


@STOPS
def test_a_stopped_folder_run_again_agrees_what_landed_and_keeps_no_word(machine, monkeypatch, how):
    _stopped(machine, monkeypatch, how)
    machine.run()
    folders = ledger.mirror_folders(machine.cfg)
    assert {t: e.unconfirmed for f in folders.values() for t, e in f.playlists.items() if e.unconfirmed} == {}
    assert entry(machine).agreed == {"r1"}
    machine.plans_nothing()


@STOPS
def test_a_track_a_person_adds_after_a_stop_is_still_filed(machine, monkeypatch, how):
    """One the mirror never asked for there, beside the one it did."""
    _stopped(machine, monkeypatch, how)
    for title in ("Deep House Med", "Tech House Unsorted"):
        if "r2" in machine.held(title):
            machine.take_off(title, "r2")
    machine.put_in(TO, "r2", at=datetime.now(timezone.utc).isoformat())
    machine.run()
    assert machine.places("2") == {("Tech House", "Med")}
    assert tags.read_genre_from_file(machine.files["2"]) == "Tech House"
    assert machine.places("1") == {("Tech House", "Med")}


def test_each_track_is_recorded_before_its_add_is_sent_and_a_clean_run_keeps_no_word(machine, monkeypatch):
    """Read off the ledger as the account is asked, one chunk at a time."""
    machine.move_in_rekordbox("1", ("Tech House", "Med"), MOVED)
    machine.move_in_rekordbox("2", ("Tech House", "Med"), MOVED.replace("10:", "11:", 1))
    monkeypatch.setattr(mirror, "CHUNK", 1)
    real, seen = machine.account.add_tracks, []

    def reading(playlist_id, remote_ids):
        seen.append((tuple(remote_ids), set(entry(machine).unconfirmed)))
        return real(playlist_id, remote_ids)

    with monkeypatch.context() as patched:
        patched.setattr(machine.account, "add_tracks", reading)
        machine.run()
    first, second = seen
    assert first[1] == set(first[0]) and second[1] == {*first[0], *second[0]} == {"r1", "r2"}
    assert (entry(machine).agreed, entry(machine).unconfirmed) == ({"r1", "r2"}, {})
    text = config.state_path("outbound_writes", machine.cfg).read_text(encoding="utf-8")
    assert '"unconfirmed"' not in text


def test_an_add_whose_ask_cannot_be_recorded_is_not_sent(machine, monkeypatch):
    machine.move_in_rekordbox("1", ("Tech House", "Med"), MOVED)

    def refusing(*_args):
        raise OSError("the ledger could not be written")

    monkeypatch.setattr(ledger, "record_mirror_unconfirmed", refusing)
    with pytest.raises(OSError):
        machine.run()
    assert machine.held(TO) == []
