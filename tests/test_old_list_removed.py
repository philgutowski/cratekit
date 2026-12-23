"""R-2998: sync removed offers no track still on its playlist from an old list.

The list from before a change is as long as the count, served by a stand in for the
provider. D1 applies.
"""

from __future__ import annotations

from cratekit.core.exit_codes import ExitCode
from cratekit.intake import cli as intake_cli
from cratekit.sync import removed, removed_cli, removed_kept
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
