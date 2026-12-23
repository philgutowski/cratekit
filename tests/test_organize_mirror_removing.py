"""R-3004: a track the mirror itself took off is never read as a person's removal. D1 applies."""

from __future__ import annotations

import dataclasses
import json

import pytest

from cratekit.core import config, tags
from cratekit.core.cause import Scope, refuse
from cratekit.modules.outbound import ledger, mirror
from cratekit.modules.outbound import mirror_edits as edits
from cratekit.modules.outbound.service import PlaylistListing
from cratekit.organize import mirror_frozen
from cratekit.organize.steps import NOTHING
from tests.test_organize_mirror_edits import Machine
from tests.test_organize_mirror_edits import _field_policies as _field_policies  # noqa: PLC0414
from tests.test_organize_mirror_edits import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_organize_mirror_edits import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_organize_mirror_edits import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_organize_mirror_edits import configured as configured  # noqa: PLC0414
from tests.test_organize_mirror_edits import installed as installed  # noqa: PLC0414
from tests.test_organize_mirror_edits import library as library  # noqa: PLC0414
from tests.test_organize_mirror_edits import machine as machine  # noqa: PLC0414

LOW, MED, HIGH = "Deep House Low", "Deep House Med", "Deep House High"
MOVED = "2026-11-05 10:00:00.000 +00:00"
STOPS = pytest.mark.parametrize("how", ["later", "own"])


def entry(machine: Machine, title: str = LOW) -> ledger.MirrorPlaylist:
    return ledger.mirror_folders(machine.cfg)["Deep House"].playlists[title]


def unfile(machine: Machine, content_id: str = "1") -> None:
    machine.sql("UPDATE djmdSongPlaylist SET rb_local_deleted = 1 WHERE ContentID = ?", content_id)


def file_back(machine: Machine) -> None:
    """Track 1 filed in Deep House Low again, by a membership of its own."""
    machine.move_in_rekordbox("1", ("Deep House", "Low"), MOVED)


def stop(machine: Machine, monkeypatch, how: str, *, lands: bool = True) -> None:
    """A run whose removal of track 1 from Deep House Low lands before the folder's writes stop.

    ``later``: the removal from the folder's next playlist raised, nothing taken off it.
    ``own``: the removal's own call raised, once it had landed unless ``lands`` is false.
    """
    real, low = machine.account.remove_tracks, machine.remote(LOW)
    if how == "later":
        unfile(machine, "2")

    def failing(playlist_id, remote_ids):
        if how == "later" and playlist_id != low:
            raise RuntimeError("the connection went before the removal")
        gone = real(playlist_id, remote_ids) if lands else ()
        if how == "own":
            raise RuntimeError("the connection went and nothing said what landed")
        return gone

    with monkeypatch.context() as patched:
        patched.setattr(machine.account, "remove_tracks", failing)
        with pytest.raises(RuntimeError):
            machine.run()
    assert machine.held(LOW) == ([] if lands else ["r1"])


def decided(machine: Machine) -> list[tuple[str, str]]:
    _area, _step, shared = machine.plan()
    return [(one.track, one.outcome) for one in shared.reading().decided.decisions]


@STOPS
def test_a_row_filed_back_after_a_stop_is_left_where_it_was_filed(machine, monkeypatch, how):
    unfile(machine)
    stop(machine, monkeypatch, how)
    file_back(machine)
    _area, step = machine.run()
    assert step.state == NOTHING and step.items == [], "the mirror's own removal read as a person's"
    assert machine.places("1") == {("Deep House", "Low")}
    assert machine.held(LOW) == ["r1"] and entry(machine).agreed == {"r1"}
    assert entry(machine).removing == frozenset()
    machine.plans_nothing()


@STOPS
def test_a_row_moved_between_bands_before_a_stop_and_then_unfiled_is_not_filed_back(
    machine, monkeypatch, how
):
    machine.move_in_rekordbox("1", ("Deep House", "High"), MOVED)
    stop(machine, monkeypatch, how)
    assert machine.held(HIGH) == ["r1"]
    unfile(machine)
    _area, step = machine.run()
    assert step.state == NOTHING and step.items == []
    assert machine.places("1") == set() and machine.held(HIGH) == []
    assert tags.read_genre_from_file(machine.files["1"]) == "Deep House"
    machine.plans_nothing()


@STOPS
def test_a_track_a_person_takes_off_after_a_stop_is_still_their_edit(machine, monkeypatch, how):
    """One the mirror did not take off, and the one it did once it is mirrored there again."""
    unfile(machine)
    stop(machine, monkeypatch, how)
    if how == "own":
        machine.take_off(MED, "r2")
        assert decided(machine) == [("r2", edits.UNFILE)]
        machine.put_in(MED, "r2")
    file_back(machine)
    machine.run()
    machine.take_off(LOW, "r1")
    assert decided(machine) == [("r1", edits.UNFILE)]


def test_a_track_taken_off_by_a_person_where_the_mirrors_own_removal_raised_is_put_back(
    machine, monkeypatch
):
    """The removal never landed, and nothing on the account says so: read as the mirror's, once."""
    unfile(machine)
    stop(machine, monkeypatch, "own", lands=False)
    file_back(machine)
    machine.take_off(LOW, "r1")
    machine.run()
    assert machine.places("1") == {("Deep House", "Low")} and machine.held(LOW) == ["r1"]
    machine.take_off(LOW, "r1")
    assert decided(machine) == [("r1", edits.UNFILE)]


def test_a_track_a_person_puts_back_after_the_removal_landed_is_theirs(machine, monkeypatch):
    unfile(machine)
    stop(machine, monkeypatch, "later")
    assert (entry(machine).agreed, entry(machine).removing) == (frozenset(), frozenset())
    machine.put_in(LOW, "r1")
    machine.run()
    assert machine.places("1") == {("Deep House", "Low")} and machine.held(LOW) == ["r1"]


def test_a_second_removal_that_raises_on_the_playlist_keeps_the_first_ones_word(machine, monkeypatch):
    machine.move_in_rekordbox("2", ("Deep House", "Low"), MOVED)
    machine.run()
    for content_id, left in (("1", ["r2"]), ("2", [])):
        unfile(machine, content_id)
        real = machine.account.remove_tracks

        def landing(playlist_id, remote_ids, real=real):
            real(playlist_id, remote_ids)
            raise RuntimeError("the connection went once the removal had landed")

        with monkeypatch.context() as patched:
            patched.setattr(machine.account, "remove_tracks", landing)
            with pytest.raises(RuntimeError):
                machine.run()
        assert machine.held(LOW) == left
    assert entry(machine).removing == {"r1", "r2"}
    file_back(machine)
    _area, step = machine.run()
    assert step.state == NOTHING and machine.places("1") == {("Deep House", "Low")}


def test_a_removal_that_raised_and_never_landed_changes_nothing_agreed(machine, monkeypatch):
    unfile(machine)
    stop(machine, monkeypatch, "own", lands=False)
    assert (entry(machine).agreed, entry(machine).removing) == ({"r1"}, {"r1"})
    file_back(machine)
    machine.plans_nothing()
    # That plan agreed the playlist as it stands, so the word is gone and an edit is one.
    assert (entry(machine).agreed, entry(machine).removing) == ({"r1"}, frozenset())
    machine.take_off(LOW, "r1")
    assert decided(machine) == [("r1", edits.UNFILE)]


@pytest.mark.parametrize("stopped", [False, True], ids=["finished", "then stopped"])
def test_a_removal_refused_with_nothing_sent_keeps_the_snapshot(machine, monkeypatch, stopped):
    low = machine.remote(LOW)
    unfile(machine)
    unfile(machine, "2")

    def refusing(playlist_id, _remote_ids):
        if stopped and playlist_id != low:
            raise RuntimeError("the connection went before the removal")
        raise refuse("outbound-remove-refused", "not now", scope=Scope.SOURCE, origin=("test",))

    with monkeypatch.context() as patched:
        patched.setattr(machine.account, "remove_tracks", refusing)
        if stopped:
            with pytest.raises(RuntimeError):
                machine.run()
        else:
            machine.run()
    assert (entry(machine).agreed, entry(machine).removing) == ({"r1"}, frozenset())
    file_back(machine)
    machine.take_off(LOW, "r1")
    assert ("r1", edits.UNFILE) in decided(machine)


def test_a_run_with_no_failure_names_each_removal_before_it_is_sent_and_keeps_no_word(
    machine, monkeypatch
):
    real, seen = machine.account.remove_tracks, []

    def reading(playlist_id, remote_ids):
        seen.append((tuple(remote_ids), entry(machine).agreed, entry(machine).removing))
        return real(playlist_id, remote_ids)

    before = {t: e.agreed for t, e in ledger.mirror_folders(machine.cfg)["Deep House"].playlists.items()}
    unfile(machine)
    with monkeypatch.context() as patched:
        patched.setattr(machine.account, "remove_tracks", reading)
        machine.run()
    assert seen == [(("r1",), {"r1"}, {"r1"})]
    after = {t: e.agreed for t, e in ledger.mirror_folders(machine.cfg)["Deep House"].playlists.items()}
    assert after == {**before, LOW: frozenset()}
    assert '"removing"' not in config.state_path("outbound_writes", machine.cfg).read_text(encoding="utf-8")


def test_a_removal_that_cannot_be_recorded_is_not_sent(machine, monkeypatch):
    unfile(machine)

    def refusing(*_args):
        raise OSError("the ledger could not be written")

    monkeypatch.setattr(ledger, "record_mirror_removing", refusing)
    with pytest.raises(OSError):
        machine.run()
    assert machine.held(LOW) == ["r1"]


def test_a_short_listing_keeps_the_word_and_the_snapshot_until_a_whole_one(machine, monkeypatch):
    unfile(machine)
    stop(machine, monkeypatch, "own")
    remote = machine.remote(LOW)
    machine.account.playlists[remote].append("r9")
    machine.account.hidden[remote] = {"r9"}
    file_back(machine)
    machine.run()
    assert machine.places("1") == {("Deep House", "Low")}
    assert (entry(machine).agreed, entry(machine).removing) == ({"r1"}, {"r1"})
    machine.account.hidden.clear()
    machine.take_off(LOW, "r9")
    machine.run()
    assert machine.places("1") == {("Deep House", "Low")} and machine.held(LOW) == ["r1"]


def test_the_snapshot_drops_a_removal_only_where_a_whole_listing_lacks_it():
    held = frozenset({"off", "on", "other"})
    read = edits.agreed_with(held, {}, {"on"}, {}, removing={"off", "on", "never"})
    assert read == {"on", "other"}
    assert edits.agreed_with(held, {}, {"on"}, {}, removing={"off"}, short=True) == held
    assert edits.agreed_with(None, {}, {"on"}, {}, removing={"off"}) is None


def test_the_frozen_plan_reads_the_removals_its_gate_read(machine, monkeypatch):
    """The gate's own plan can settle the word; the apply still rebuilds what the gate showed."""
    unfile(machine)
    stop(machine, monkeypatch, "own")
    recorded = ledger.mirror_folders(machine.cfg)
    mirror_frozen.freeze(
        machine.cfg, "gate", mirror_library(machine), {}, recorded=recorded
    )
    frozen, why = mirror_frozen.load(machine.cfg, "gate")
    assert frozen is not None, why
    settled = dataclasses.replace(entry(machine), agreed=frozenset(), removing=frozenset())
    now = {"Deep House": dataclasses.replace(recorded["Deep House"], playlists={LOW: settled})}
    read = mirror_frozen.overlay(now, frozen)["Deep House"].playlists[LOW]
    assert (read.agreed, read.removing) == ({"r1"}, {"r1"})


def mirror_library(machine: Machine):
    from cratekit.organize import account_mirror

    return account_mirror.read_library(machine.cfg)


def test_a_retired_playlist_the_mirror_took_a_track_off_holds_no_edit():
    held = ledger.MirrorPlaylist("INBOX A", "p1", agreed=frozenset({"a", "b"}), removing=frozenset({"b"}))
    listing = PlaylistListing(names={"a": ("Ann", "One")}, listed=1, declared=1, added={})
    assert mirror.untaken(held, listing) == ""
    theirs = dataclasses.replace(held, removing=frozenset())
    assert "1 track(s) were taken off it" in mirror.untaken(theirs, listing)
    # AND IT NEVER EXPLAINS A TRACK THE ACCOUNT COUNTS AND DOES NOT LIST.
    unlisted = dataclasses.replace(listing, declared=2)
    assert "does not list every track" in mirror.untaken(held, unlisted)


@pytest.fixture
def one(installed):
    ledger.reserve_mirror_folder(installed, "Deep House", lambda: "f1")
    ledger.reserve_mirror_playlist(installed, "Deep House", LOW, lambda: "p1")
    ledger.record_mirror_agreed(installed, "Deep House", {LOW: ("p1", {"r1", "r2", "r3"}, set())})
    return installed


def recorded(cfg) -> ledger.MirrorPlaylist:
    return ledger.mirror_folders(cfg)["Deep House"].playlists[LOW]


def test_what_came_off_leaves_the_snapshot_and_what_did_not_stays(one):
    ledger.record_mirror_unconfirmed(one, "Deep House", LOW, ["r1", "r4"])
    ledger.record_mirror_removing(one, "Deep House", LOW, ["r1", "r2"])
    ledger.settle_mirror_removal(one, "Deep House", LOW, ["r1", "r2"], ["r1"])
    held = recorded(one)
    assert (held.agreed, held.removing, set(held.unconfirmed)) == ({"r2", "r3"}, frozenset(), {"r4"})


def test_a_playlist_never_agreed_stays_so_when_a_removal_lands(installed):
    ledger.reserve_mirror_folder(installed, "Deep House", lambda: "f1")
    ledger.reserve_mirror_playlist(installed, "Deep House", LOW, lambda: "p1")
    ledger.record_mirror_removing(installed, "Deep House", LOW, ["r1"])
    ledger.settle_mirror_removal(installed, "Deep House", LOW, ["r1"], ["r1"])
    assert recorded(installed).agreed is None


@pytest.mark.parametrize("on", [True, False])
def test_an_edit_the_library_took_drops_the_word_on_its_track_alone(one, on):
    ledger.record_mirror_removing(one, "Deep House", LOW, ["r1", "r2"])
    ledger.settle_mirror_tracks(one, [("Deep House", LOW, "r1", on)])
    assert recorded(one).removing == {"r2"}


def test_a_ledger_written_before_this_loads_and_an_unreadable_word_is_none(one):
    path = config.state_path("outbound_writes", one)
    document = json.loads(path.read_text(encoding="utf-8"))
    held = document["mirrors"]["Deep House"]["playlists"][LOW]
    assert "removing" not in held, "a playlist with none is written as it always was"
    assert recorded(one).removing == frozenset()
    held["removing"] = "r1"
    path.write_text(json.dumps(document), encoding="utf-8")
    assert (recorded(one).agreed, recorded(one).removing) == ({"r1", "r2", "r3"}, frozenset())
