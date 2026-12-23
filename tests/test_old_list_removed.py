"""R-2998, R-3008: sync removed offers no track still on a synced playlist from an old list.

The list from before a change is as long as the count, served by a stand in for the
provider. D1 applies.
"""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

from cratekit.acquire import match
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import cli as intake_cli
from cratekit.sync import playlists, removed, removed_cli, removed_kept
from tests import test_sync_removed as removed_of
from tests import test_sync_removed_kept as kept_of
from tests.cli_drive import drive
from tests.label_fakes import OldList
from tests.test_sync_removed import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_sync_removed import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_sync_removed import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_sync_removed import fresh_cache as fresh_cache  # noqa: PLC0414
from tests.test_sync_removed import land as land  # noqa: PLC0414
from tests.test_sync_removed import library as library  # noqa: PLC0414
from tests.test_sync_removed import machine as machine  # noqa: PLC0414
from tests.test_sync_removed import native_library as native_library  # noqa: PLC0414
from tests.test_sync_removed import offline as offline  # noqa: PLC0414
from tests.test_sync_removed import pinned_day as pinned_day  # noqa: PLC0414
from tests.test_sync_removed import silence as silence  # noqa: PLC0414

BACK_ON = ("Held1", "Held2", "New2", "Held3", "New1")
#: From before New1 was put back and the other taken off.
BEFORE = ("Gone", "Held1", "Held2", "New2", "Held3")


def _tracks(*titles: str) -> list:
    return [removed_of.track(title) for title in titles]


def _sunset(monkeypatch, now, old=None) -> tuple[removed_of.Account, OldList]:
    account = removed_of.sunset(monkeypatch, *now)
    served = OldList(_tracks(*now), _tracks(*old) if old else None)
    account.fake.playlists["pl-a"] = served
    return account, served


def test_sync_removed_offers_no_track_still_on_its_playlist_from_an_old_list(
    land, monkeypatch
):
    land()
    _account, served = _sunset(monkeypatch, BACK_ON, BEFORE)
    out = removed_of._run()
    assert out["data"]["totals"][removed.OFFERED] == 0
    assert "New1" not in removed_of._by_title(out)
    stopped = removed_of._stopped(out)
    assert stopped["state"] == removed.UNREADABLE
    (warned,) = [one for one in out["warnings"] if one["code"] == removed_cli.PARTIAL]
    assert "declares 5 track(s) and served 5" in warned["message"]
    assert "run crate sync removed again" in warned["message"]
    # Nothing missing asks what it asked.
    served.old, served.asked = None, []
    assert removed_of._by_title(removed_of._run()) == {}
    assert served.asked == [0]


def test_a_track_a_person_did_take_off_is_offered_for_one_more_request(land, monkeypatch):
    land()
    _account, served = _sunset(monkeypatch, ("Held1", "New2", "Held2", "Held3"))
    code, out = drive(removed_of.VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), out
    assert served.asked == [0, 1]


def _held_undoubted(cfg, account, playlist_id: str) -> None:
    """The read ``swipe unlist`` keeps in the store: whole, and doubted by nobody."""
    readable = intake_cli.list_playlist_readable(account.fake, playlist_id)
    shown = {one.playlist_id: one for one in account.fake.account}[playlist_id]
    store = removed_kept.SyncedReads(cfg)
    store.keep(playlist_id, shown, removed.whole_listing(playlist_id, shown.name, readable))
    store.flush()


def test_a_held_read_nobody_doubted_offers_no_track_still_on_the_playlist(land, monkeypatch):
    cfg = land()
    kept_of.Clock(monkeypatch)
    account = kept_of.Counted(monkeypatch)
    account.stamped("pl-a", removed_of.SUNSET, _tracks(*BACK_ON))
    served = account.fake.playlists["pl-a"] = OldList(_tracks(*BACK_ON), _tracks(*BEFORE))
    _held_undoubted(cfg, account, "pl-a")
    served.asked = []
    out = removed_of._run()
    assert "New1" not in removed_of._by_title(out)
    assert served.asked == [0, 1]
    served.old = None
    assert removed_of._by_title(removed_of._run()) == {}


def test_a_held_read_asked_about_its_missing_track_is_used_again(land, monkeypatch):
    land()
    kept_of.Clock(monkeypatch)
    account = kept_of.Counted(monkeypatch)
    now = _tracks("Held1", "New2", "Held2", "Held3")
    account.stamped("pl-a", removed_of.SUNSET, now)
    served = account.fake.playlists["pl-a"] = OldList(now)
    for _run in range(2):
        code, out = drive(removed_of.VERB)
        assert code == int(ExitCode.DECISION_REQUIRED), out
        assert served.asked == [0, 1], "one read asked past its start, held for the next run"


def test_a_playlist_two_passes_downloaded_is_expected_to_hold_what_either_recorded():
    def by(pass_name: str, *refs: str) -> removed.Downloaded:
        rows = tuple(
            SimpleNamespace(wanted=match.Wanted(artist="Probe", title="A", ref=ref)) for ref in refs
        )
        return removed.Downloaded("pl-a", "A List", pass_name, f"job-{pass_name}", rows)

    found = [by("one", "a", "b"), by("two", "b", "c"), replace(by("one", "z"), account="pl-b")]
    assert removed.recorded_refs(found) == {"pl-a": {"a", "b", "c"}, "pl-b": {"z"}}


def test_a_held_read_answers_for_a_missing_track_only_where_it_was_asked(native_library, monkeypatch):
    """And another verb's later read, doubted by nobody, answers for none."""
    cfg, _root = native_library
    kept_of.Clock(monkeypatch)
    store = removed_kept.SyncedReads(cfg)
    listing, shown = kept_of._listing(), kept_of._shown()
    store.keep("acc-x", shown, replace(listing, asked=True))
    assert store.get("acc-x", shown, {"off-1", "off-2"}).asked is True
    store.keep("acc-x", shown, listing)
    assert store.get("acc-x", shown).asked is False
    assert store.get("acc-x", shown, {"off-1"}) is None


# R-3008: another synced playlist's old list lacks a track put on it since, and nothing recorded says so.

DEEP = f"{playlists.SWEPT_PREFIX}Deep Cuts"
#: Deep Cuts with New1 put on it, one track taken off in the same while, and the list from before.
DEEP_NOW, DEEP_BEFORE = ("Deep1", "Deep2", "New1"), ("Deep0", "Deep1", "Deep2")


def _moved_to_deep_cuts(monkeypatch, old=DEEP_BEFORE):
    """New1 taken off its own playlist and put on another synced one, whose old list is served."""
    kept_of.Clock(monkeypatch)
    account = kept_of.Counted(monkeypatch)
    account.stamped("pl-a", removed_of.SUNSET, _tracks("Held1", "New2", "Held2", "Held3"))
    account.stamped("pl-deep", DEEP, _tracks(*DEEP_NOW))
    served = OldList(_tracks(*DEEP_NOW), _tracks(*old) if old else None)
    account.fake.playlists["pl-deep"] = served
    return account, served


def test_a_track_put_on_another_synced_playlist_is_not_offered_from_its_old_list(land, monkeypatch):
    land()
    _account, served = _moved_to_deep_cuts(monkeypatch)
    out = removed_of._run()
    assert out["data"]["totals"][removed.OFFERED] == 0
    assert removed_of._by_title(out)["New1"]["why"] == removed.PARTIAL_READ
    stopped = removed_of._stopped(out)
    assert (stopped["name"], stopped["state"]) == (DEEP, removed.UNREADABLE)
    assert "served stale" in stopped["why"]
    # ONCE IT CATCHES UP it is what keeps the track, and nothing is asked past a start.
    served.old, served.asked = None, []
    caught_up = removed_of._by_title(removed_of._run())["New1"]
    assert (caught_up["why"], caught_up["kept_by"]) == (removed.ON_ANOTHER, [DEEP])
    assert served.asked == [0]


def test_a_right_list_the_second_read_finds_the_track_on_keeps_it(land, monkeypatch):
    """The first read is old and the read made to ask is right from its start: it is believed."""
    land()
    account, served = _moved_to_deep_cuts(monkeypatch)
    reader = account.fake.playlist_for

    def caught_up_at_the_second(reference: str):
        if reference == "pl-deep" and served.asked:
            served.old = None
        return reader(reference)

    monkeypatch.setattr(account.fake, "playlist_for", caught_up_at_the_second)
    out = removed_of._run()
    kept = removed_of._by_title(out)["New1"]
    assert (kept["action"], kept["why"]) == (removed.KEPT, removed.ON_ANOTHER)
    assert served.asked == [0, 0, 1]


def test_an_offered_row_asks_each_synced_playlist_once_and_holds_that_it_did(land, monkeypatch):
    land()
    account, served = _moved_to_deep_cuts(monkeypatch, None)
    account.written("pl-deep", _tracks(*DEEP_BEFORE), updated=kept_of.STAMP)
    served = account.fake.playlists["pl-deep"] = OldList(_tracks(*DEEP_BEFORE))
    own = account.fake.playlists["pl-a"] = OldList(_tracks("Held1", "New2", "Held2", "Held3"))
    for _run in range(2):
        code, out = drive(removed_of.VERB)
        assert code == int(ExitCode.DECISION_REQUIRED), out
        assert served.asked == [0, 0, 1], "read, then read again and asked, then held"
        assert own.asked == [0, 1], "asked about New1 as it was first read, so not again"


def test_a_read_another_verb_held_undoubted_is_asked_before_a_row_is_offered(land, monkeypatch):
    cfg = land()
    account, served = _moved_to_deep_cuts(monkeypatch)
    _held_undoubted(cfg, account, "pl-deep")
    out = removed_of._run()
    assert out["data"]["totals"][removed.OFFERED] == 0
    assert served.asked == [0, 0, 1]


def test_a_run_that_offers_nothing_asks_no_other_playlist_past_its_start(land, monkeypatch):
    """New1 is off its playlist and the hearts keep it, so the others are read once as before."""
    land()
    account, served = _moved_to_deep_cuts(monkeypatch)
    account.fake.hearts.append(removed_of.track("New1"))
    out = removed_of._run()
    assert out["data"]["totals"][removed.OFFERED] == 0
    assert served.asked == [0]


def test_asking_stops_at_the_first_playlist_served_old(land, monkeypatch):
    land()
    account, _served = _moved_to_deep_cuts(monkeypatch)
    account.stamped("pl-later", f"{playlists.SWEPT_PREFIX}Later", _tracks("Later1"))
    later = account.fake.playlists["pl-later"] = OldList(_tracks("Later1"))
    removed_of._run()
    assert later.asked == [0]


def test_the_second_hundred_of_another_playlist_is_asked_too(land, monkeypatch):
    land()
    account, _served = _moved_to_deep_cuts(monkeypatch)
    many = [f"Deep{n}" for n in range(150)]
    now, before = (*many, "New1"), (*many, "Deep-off")
    account.written("pl-deep", _tracks(*now), updated=kept_of.STAMP)
    served = account.fake.playlists["pl-deep"] = OldList(_tracks(*now), _tracks(*before))
    out = removed_of._run()
    assert out["data"]["totals"][removed.OFFERED] == 0
    assert served.asked[-1] == 101


def test_an_earlier_build_s_list_of_tracks_asked_about_reads_as_not_asked(
    native_library, monkeypatch
):
    cfg, _root = native_library
    kept_of.Clock(monkeypatch)
    store = removed_kept.SyncedReads(cfg)
    listing, shown = kept_of._listing(), kept_of._shown()
    store.keep("acc-x", shown, replace(listing, asked=True))
    store.entries["acc-x"][removed_kept.ASKED] = ["off-1"]
    assert store.get("acc-x", shown, {"off-1"}) is None
    assert store.get("acc-x", shown).asked is False


def test_a_gone_playlist_is_not_opened_again_to_ask(land, monkeypatch):
    """Read as what its pass recorded, it has no list to ask about."""
    land(also={"pl-b": ("Deep Cuts", ("New3", "New4"))})
    account = removed_of.sunset(monkeypatch, "Held1", "Held2", "Held3", "New2")
    opened: list[str] = []
    reader = account.fake.playlist_for
    monkeypatch.setattr(
        account.fake, "playlist_for", lambda one: (opened.append(one), reader(one))[1]
    )
    code, out = drive(removed_of.VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), out
    assert opened.count("pl-b") == 1


def test_a_playlist_taken_from_the_store_then_asked_is_not_said_to_be_from_it(land, monkeypatch):
    cfg = land()
    account, _served = _moved_to_deep_cuts(monkeypatch, None)
    account.written("pl-deep", _tracks(*DEEP_BEFORE), updated=kept_of.STAMP)
    _held_undoubted(cfg, account, "pl-deep")
    code, out = drive(removed_of.VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), out
    assert "were taken from a read made whole" not in str(out)


def test_a_read_that_finds_other_tracks_under_the_same_mark_drops_the_other_verbs_fields(
    native_library, monkeypatch
):
    cfg, _root = native_library
    kept_of.Clock(monkeypatch)
    store = removed_kept.SyncedReads(cfg)
    listing, shown = kept_of._listing(), kept_of._shown()
    store.keep("acc-x", shown, listing, extra={"pair": "in the old order"})
    store.keep("acc-x", shown, listing)
    assert store.held("acc-x", shown, "pair") == "in the old order"
    swapped = frozenset({"put-on", *sorted(listing.refs)[1:]})
    store.keep("acc-x", shown, replace(listing, refs=swapped, asked=True))
    assert store.held("acc-x", shown, "pair") is None
