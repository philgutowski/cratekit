"""R-2998: a debris copy goes on no downloaded playlist's old list, and the shared reader tells one.

The list from before a change is as long as the count, served by a stand in for the
provider. D1 applies.
"""

from __future__ import annotations

import pytest

from cratekit.acquire import listing
from cratekit.core.cause import CratekitError
from cratekit.intake import cli as intake_cli
from cratekit.organize import root
from tests import test_organize_root as root_of
from tests.label_fakes import FakeCatalogue, OldList
from tests.test_label_workers import installed as installed  # noqa: PLC0414 - fixture
from tests.test_organize_root import world as world  # noqa: PLC0414 - fixture
from tests.test_prune_stale_start import _behind
from tests.test_sync_removed import track

READ = ("playlist_listing", "playlist_tracks", "track_names", "remembers")


# ── organize's debris step ──────────────────────────────────────────────────

#: The year with t2 taken off it and one put on since, as many as before.
YEAR_NOW = ["t1", "t3", "t4", "t5", "new-1"]


def _year(installed, world, monkeypatch, now, old=None, *copies: tuple[str, ...]):
    world.label_folder()
    for number, tracks in enumerate(copies or (("t1", "t2"),), start=1):
        world.playlist(f"debris-{number}", root_of.DEBRIS, tracks)
    return _behind(installed, monkeypatch, world.account, "year-1", list(now), old, READ)


def test_a_debris_copy_holding_a_track_the_year_lost_stays_on_the_years_old_list(
    installed, world, monkeypatch
):
    provider = _year(installed, world, monkeypatch, YEAR_NOW, list(root_of.CATALOGUE))
    planned = world.kept(installed)
    row = root_of._rows(planned)["debris-1"]
    assert row.action == root.LEFT
    assert f"DOWNLOADED {root_of.LABEL}" in row.why and "was served stale" in row.why
    assert "it declares 5 track(s) and served 5" in row.why
    assert "then run crate organize again" in row.why
    root.apply(installed, world.account, planned)
    assert world.account.root_removed == []
    # Caught up, the track is in no downloaded playlist.
    provider.old = None
    row = root_of._rows(world.kept(installed))["debris-1"]
    assert row.action == root.LEFT and "1 of its tracks are in no downloaded playlist" in row.why


def test_a_year_that_caught_up_between_its_two_reads_vouches_for_what_the_second_said(
    installed, world, monkeypatch
):
    provider = _year(installed, world, monkeypatch, YEAR_NOW, list(root_of.CATALOGUE))
    real = world.account.playlist_listing

    def listing_of(one, **asked):
        if one == "year-1" and asked:
            provider.old = None
        return real(one, **asked)

    monkeypatch.setattr(world.account, "playlist_listing", listing_of)
    row = root_of._rows(world.kept(installed))["debris-1"]
    assert row.action == root.LEFT and "1 of its tracks are in no downloaded playlist" in row.why


def test_a_right_year_is_asked_once_more_a_plan_however_many_copies_it_vouches_for(
    installed, world, monkeypatch
):
    copies = (("t1", "t2"), ("t3",), ("t1",))
    provider = _year(installed, world, monkeypatch, root_of.CATALOGUE, None, *copies)
    rows = root_of._rows(world.kept(installed))
    assert {rows[f"debris-{n}"].action for n in (1, 2, 3)} == {root.REMOVE}
    assert (provider.opened, provider.reads) == (2, 3), "the first read, then one asked past its start"


def test_a_year_that_vouches_for_no_copy_to_go_is_asked_what_it_was_asked(
    installed, world, monkeypatch
):
    provider = _year(installed, world, monkeypatch, root_of.CATALOGUE, None, ("t1", "elsewhere"))
    assert root_of._rows(world.kept(installed))["debris-1"].action == root.LEFT
    assert (provider.opened, provider.reads) == (1, 1)


def test_a_downloaded_playlist_that_holds_none_of_the_copys_tracks_is_not_asked(
    installed, world, monkeypatch
):
    folder_id = world.label_folder()
    world.playlist("year-2", f"DOWNLOADED {root_of.LABEL} 2025", ["u1", "u2"], folder=folder_id)
    world.playlist("debris-1", root_of.DEBRIS, ("t1", "t2"))
    provider = _behind(installed, monkeypatch, world.account, "year-2", ["u1", "u2"], None, READ)
    assert root_of._rows(world.kept(installed))["debris-1"].action == root.REMOVE
    assert (provider.opened, provider.reads) == (1, 1)


# ── the shared reader ───────────────────────────────────────────────────────


def _tracks(*titles: str) -> list:
    return [track(title) for title in titles]


def _read(served, doubt, **asked):
    return intake_cli.list_playlist_readable(
        FakeCatalogue(playlists={"pl": served}), "pl", doubt=doubt, again="run it again", **asked
    )


@pytest.mark.parametrize("dropped", [40, 180, 240], ids=["first", "second", "third"])
def test_an_old_list_over_a_hundred_long_is_told_wherever_it_differs(dropped):
    """Only the hundred the change fell in tells it: one track taken off and one put in its place."""
    now = _tracks(*(f"T{n}" for n in range(250)))
    old = list(now)
    old[dropped] = track("Gone")
    doubt = listing.lacking([f"tid-T{dropped}"])
    with pytest.raises(CratekitError) as refused:
        _read(OldList(now, old), doubt)
    assert refused.value.cause.detail == {
        "playlist": "pl", "problem": listing.READ_STALE, "declared": 250, "listed": 250,
    }
    right = OldList(now)
    assert len(_read(right, doubt).order) == 250
    assert right.asked == [0, 100, 200], "nothing missing, so nothing more"
    assert len(_read(right, listing.lacking(["gone"])).order) == 250
    assert right.asked[3:] == [0, 100, 200, 1, 101, 201]


def test_a_list_short_of_its_count_is_judged_as_before_where_it_is_doubted():
    served = OldList(_tracks("A", "B"))
    served.num_tracks = 3
    readable = _read(served, listing.lacking(["tid-C"]))
    assert readable.short is not None and readable.short.withheld == 1
    assert served.asked == [0, 2], "past its end alone"


def test_an_empty_playlist_that_lacks_a_track_is_asked_once():
    served = OldList([])
    assert _read(served, listing.lacking(["tid-A"])).order == ()
    assert served.asked == [0, 1]
