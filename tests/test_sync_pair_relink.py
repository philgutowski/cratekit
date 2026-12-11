"""U1112, a paired rekordbox playlist loses a track only when a person took it off the account.

The streaming service swaps a playlist entry for another release of the same
recording (a reissue under a new track id), or withdraws a track. Neither is
a person's removal, so neither takes a row out of the rekordbox twin: a
reissue is relinked to the row the twin holds, and a withdrawn track is kept
and asked about again on the next sync. A track a person took off, which the
catalogue still offers, is removed as before. Driven end to end through
``crate sync pair`` on the disposable database, with the catalogue faked.
"""

from __future__ import annotations

from cratekit.core.exit_codes import ExitCode
from cratekit.modules.outbound import pairs
from cratekit.sync import pair_cli, pair_screen
from cratekit.sync.pair_model import RELINKED, WITHDRAWN
from tests._sync_builders import exited
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import _codes, sync
from tests.test_sync_pair_back import pair_cli_gate_context
from tests.test_sync_pair_discover import LivePlaylist, _items, _said, isrc
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414


def _paired(world) -> tuple[str, str]:
    """GIG READY Opener, rows 1, 2 and 3 on both sides, synced whole."""
    opener = world.in_gig_ready("Opener", "1", "2", "3")
    assert sync()[0] == int(ExitCode.OK)
    made = world.titled("GIG READY Opener")
    assert sync()[0] == int(ExitCode.OK)
    assert world.account.playlists[made] == ["t1", "t2", "t3"]
    return opener, made


def _reissued(world, made: str, old: str, new: str, code: str) -> None:
    """The service swaps ``old`` for ``new`` in place, ``new`` carrying ``code``."""
    world.codes[new] = code
    listed = world.account.playlists[made]
    listed[listed.index(old)] = new


def _same_isrc(world, code: str, *content_ids: str) -> None:
    for content_id in content_ids:
        world.sql("UPDATE djmdContent SET ISRC = ? WHERE ID = ?", code, content_id)


# A reissue under a new id is the same track, relinked


def test_a_reissued_track_keeps_its_row_and_is_relinked(world, cfg):
    opener, made = _paired(world)
    _reissued(world, made, "t2", "t2r", isrc("2"))
    envelope = exited(sync())
    assert world.held(opener) == ["1", "2", "3"]
    assert world.account.playlists[made] == ["t1", "t2r", "t3"]
    (relinked,) = _items(envelope["data"], "rekordbox", "relinked")
    assert relinked["remote_id"] == "t2r" and relinked["was"] == ["t2"]
    assert relinked["content_id"] == "2"
    assert not _items(envelope["data"], "rekordbox", "remove")
    assert "t2 to t2r" in _said(envelope, RELINKED)
    assert world.account.offers_asked == []
    held = pairs.PairStore(cfg).get(made)
    assert held.links["t2r"] == "2"
    assert held.account == ("t1", "t2r", "t3")


def test_a_relink_recorded_plans_nothing_on_the_next_sync(world):
    opener, made = _paired(world)
    _reissued(world, made, "t2", "t2r", isrc("2"))
    exited(sync())
    again = exited(sync())
    assert again["outcome"] == "no_op", again
    assert pair_cli.NOTHING in _codes(again)
    assert RELINKED not in _codes(again)
    assert world.held(opener) == ["1", "2", "3"]


def test_a_reissue_whose_isrc_names_two_rows_keeps_the_twins_row(world):
    opener, made = _paired(world)
    _same_isrc(world, isrc("2"), "7")
    _reissued(world, made, "t2", "t2r", isrc("2"))
    envelope = exited(sync())
    assert world.held(opener) == ["1", "2", "3"]
    assert not _items(envelope["data"], "rekordbox", "ambiguous")
    assert pair_cli.AMBIGUOUS not in _codes(envelope)
    assert _items(envelope["data"], "rekordbox", "relinked")


def test_a_new_release_of_a_held_row_beside_its_first_takes_that_row_not_ambiguous(world):
    """A second release of a row the twin holds, added by a person, is that row."""
    opener, made = _paired(world)
    _same_isrc(world, isrc("2"), "7")
    world.codes["t2b"] = isrc("2")
    world.account.playlists[made].append("t2b")
    envelope = exited(sync())
    assert world.held(opener) == ["1", "2", "3"]
    assert pair_cli.AMBIGUOUS not in _codes(envelope)


def test_a_new_id_whose_isrc_names_two_rows_neither_in_the_twin_is_ambiguous_and_removes_nothing(
    world,
):
    opener, made = _paired(world)
    _same_isrc(world, "USBBB2600088", "8", "9")
    world.codes["t8x"] = "USBBB2600088"
    world.account.playlists[made].append("t8x")
    envelope = exited(sync())
    assert world.held(opener) == ["1", "2", "3"]
    (ambiguous,) = _items(envelope["data"], "rekordbox", "ambiguous")
    assert ambiguous["remote_id"] == "t8x"
    assert not _items(envelope["data"], "rekordbox", "remove")
    assert world.account.offers_asked == []


def test_a_reissue_listed_unread_is_still_relinked_and_its_row_kept(world, monkeypatch):
    opener, made = _paired(world)
    _reissued(world, made, "t2", "t2r", isrc("2"))
    real = LivePlaylist.tracks

    def untitled(self, limit=None, offset=0):
        rows = real(self, limit, offset)
        for one in rows:
            if one.id == "t2r":
                one.name = ""
        return rows

    monkeypatch.setattr(LivePlaylist, "tracks", untitled)
    envelope = exited(sync())
    assert world.held(opener) == ["1", "2", "3"]
    assert world.account.offers_asked == []
    (relinked,) = _items(envelope["data"], "rekordbox", "relinked")
    assert relinked["remote_id"] == "t2r"


# A track the service withdrew is kept


def test_a_withdrawn_track_is_kept_and_named(world, cfg):
    opener, made = _paired(world)
    world.account.playlists[made].remove("t2")
    world.account.withdrawn.add("t2")
    envelope = exited(sync())
    assert world.held(opener) == ["1", "2", "3"]
    assert world.account.playlists[made] == ["t1", "t3"], "a withdrawn track was offered back"
    (kept,) = _items(envelope["data"], "rekordbox", "withdrawn")
    assert kept["remote_id"] == "t2" and kept["content_id"] == "2"
    assert "no longer offers it" in _said(envelope, WITHDRAWN)
    assert world.account.offers_asked == ["t2"]
    assert envelope["data"]["totals"]["withdrawn"] == 1
    held = pairs.PairStore(cfg).get(made)
    assert held.account == ("t1", "t3", "t2")
    assert held.kept_off == ("t2",)


def test_a_withdrawn_track_stays_kept_on_the_next_sync_asks_nothing_and_no_gate(world):
    opener, made = _paired(world)
    world.account.playlists[made].remove("t2")
    world.account.withdrawn.add("t2")
    exited(sync())
    again = exited(sync())
    assert again["outcome"] == "no_op", again
    assert world.held(opener) == ["1", "2", "3"]
    assert world.account.playlists[made] == ["t1", "t3"]
    assert world.account.offers_asked == ["t2"]
    assert WITHDRAWN not in _codes(again)


def test_a_withdrawn_track_offered_again_but_not_listed_is_still_kept(world, cfg):
    """No person took it off since it was kept, so the catalogue's later answer moves nothing."""
    opener, made = _paired(world)
    world.account.playlists[made].remove("t2")
    world.account.withdrawn.add("t2")
    exited(sync())
    world.account.withdrawn.discard("t2")
    exited(sync())
    assert world.held(opener) == ["1", "2", "3"]
    assert world.account.offers_asked == ["t2"]
    assert pairs.PairStore(cfg).get(made).kept_off == ("t2",)


def test_a_withdrawn_track_back_on_the_playlist_is_no_longer_kept_off(world, cfg):
    opener, made = _paired(world)
    world.account.playlists[made].remove("t2")
    world.account.withdrawn.add("t2")
    exited(sync())
    world.account.playlists[made].insert(1, "t2")
    exited(sync())
    assert world.held(opener) == ["1", "2", "3"]
    held = pairs.PairStore(cfg).get(made)
    assert held.kept_off == () and held.account == ("t1", "t2", "t3")
    assert exited(sync())["outcome"] == "no_op"


def test_a_row_whose_gone_releases_are_one_offered_and_one_withdrawn_is_kept(world):
    """Only when the catalogue offers every gone release of a row did a person take it off."""
    opener, made = _paired(world)
    world.codes["t2b"] = isrc("2")
    world.account.playlists[made].append("t2b")
    exited(sync())
    assert world.held(opener) == ["1", "2", "3"]
    world.account.playlists[made] = ["t1", "t3"]
    world.account.withdrawn.add("t2b")
    envelope = exited(sync())
    assert world.held(opener) == ["1", "2", "3"]
    assert sorted(world.account.offers_asked) == ["t2", "t2b"]
    (kept,) = _items(envelope["data"], "rekordbox", "withdrawn")
    assert kept["remote_id"] == "t2b"


def test_a_track_whose_offer_cannot_be_told_is_kept(world):
    opener, made = _paired(world)
    world.account.playlists[made].remove("t2")
    world.account.offer_unknown.add("t2")
    envelope = exited(sync())
    assert world.held(opener) == ["1", "2", "3"]
    (kept,) = _items(envelope["data"], "rekordbox", "withdrawn")
    assert "could not tell" in kept["reason"]


def test_a_withdrawn_track_the_person_then_removes_in_rekordbox_is_let_go(world, cfg):
    opener, made = _paired(world)
    world.account.playlists[made].remove("t2")
    world.account.withdrawn.add("t2")
    exited(sync())
    world.rekordbox_remove(opener, "2")
    exited(sync())
    assert world.held(opener) == ["1", "3"]
    held = pairs.PairStore(cfg).get(made)
    assert held.account == ("t1", "t3") and held.kept_off == ()
    exited(sync())
    assert world.account.offers_asked == ["t2"]


# A person's edit is still a person's edit


def test_a_track_a_person_took_off_that_the_catalogue_still_offers_is_removed(world):
    opener, made = _paired(world)
    world.account.playlists[made].remove("t2")
    envelope = exited(sync())
    assert world.held(opener) == ["1", "3"]
    assert world.account.offers_asked == ["t2"]
    assert not _items(envelope["data"], "rekordbox", "withdrawn")
    assert WITHDRAWN not in _codes(envelope)


def test_a_swap_to_another_recording_is_a_removal_and_an_addition(world):
    opener, made = _paired(world)
    _reissued(world, made, "t2", "t4", isrc("4"))
    envelope = exited(sync())
    assert world.held(opener) == ["1", "4", "3"]
    assert not _items(envelope["data"], "rekordbox", "relinked")
    assert world.account.offers_asked == ["t2"]


# What the account did not say is never a removal (R-1264 unchanged)


def test_a_short_listing_asks_no_offer_and_removes_nothing(world, monkeypatch):
    opener, made = _paired(world)
    real = LivePlaylist.tracks

    def short(self, limit=None, offset=0):
        rows = real(self, limit, offset)
        return [one for one in rows if one.id != "t2"] if self.playlist_id == made else rows

    monkeypatch.setattr(LivePlaylist, "tracks", short)
    monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda self: 3))
    envelope = exited(sync())
    assert world.held(opener) == ["1", "2", "3"]
    assert world.account.offers_asked == []
    assert pair_cli.WITHHELD in _codes(envelope)


def test_an_unread_track_asks_no_offer_and_removes_nothing(world, monkeypatch):
    opener, made = _paired(world)
    real = LivePlaylist.tracks

    def untitled(self, limit=None, offset=0):
        rows = real(self, limit, offset)
        for one in rows:
            if one.id == "t2":
                one.name = ""
        return rows

    monkeypatch.setattr(LivePlaylist, "tracks", untitled)
    envelope = exited(sync())
    assert world.held(opener) == ["1", "2", "3"]
    assert world.account.offers_asked == []
    assert pair_cli.UNREAD in _codes(envelope)


# The gate says why a removal was not planned


def test_the_gate_lists_each_kept_row_under_its_own_heading(world):
    _opener, made = _paired(world)
    _reissued(world, made, "t2", "t2r", isrc("2"))
    world.account.playlists[made].remove("t3")
    world.account.withdrawn.add("t3")
    _code, shown = pair_cli_gate_context()
    (relinked,) = shown[pair_screen.RELINKED_FACT]
    assert "GIG READY Opener" in relinked and "t2 to t2r" in relinked
    (withdrawn,) = shown[pair_screen.WITHDRAWN_FACT]
    assert "Title t3 (t3)" in withdrawn and "no longer offers" in withdrawn


# R-2648. One release in place of two rows of one recording relinks both


def _twin_rows(world, cfg) -> tuple[str, str]:
    """Rows 1, 2, 3 and 7 paired, rows 2 and 7 one recording linked to t2 and t7."""
    opener = world.in_gig_ready("Opener", "1", "2", "3", "7")
    assert sync()[0] == int(ExitCode.OK)
    made = world.titled("GIG READY Opener")
    assert sync()[0] == int(ExitCode.OK)
    assert world.account.playlists[made] == ["t1", "t2", "t3", "t7"]
    _same_isrc(world, isrc("2"), "7")
    world.codes["t7"] = isrc("2")
    held = pairs.PairStore(cfg).get(made)
    assert held.links["t2"] == "2" and held.links["t7"] == "7"
    return opener, made


def test_one_release_in_place_of_two_rows_of_one_recording_keeps_both(world, cfg):
    opener, made = _twin_rows(world, cfg)
    world.codes["t2r"] = isrc("2")
    world.account.playlists[made] = ["t1", "t2r", "t3"]
    envelope = exited(sync())
    assert world.held(opener) == ["1", "2", "3", "7"], "a row the service folded was taken out"
    assert world.account.playlists[made] == ["t1", "t2r", "t3"], "a folded release was offered back"
    assert not _items(envelope["data"], "rekordbox", "remove")
    assert world.account.offers_asked == []
    relinked = _items(envelope["data"], "rekordbox", "relinked")
    assert sorted((one["content_id"], one["remote_id"], one["was"]) for one in relinked) == [
        ("2", "t2r", ["t2"]),
        ("7", "t2r", ["t7"]),
    ]
    said = _said(envelope, RELINKED)
    assert "t2 to t2r" in said and "t7 folded into t2r with another row, kept" in said
    assert "t7 to t2r" not in said, "a row with no link to the new release was said relinked"
    held = pairs.PairStore(cfg).get(made)
    assert held.links["t2r"] == "2"
    assert held.kept_off == ("t7",)
    again = exited(sync())
    assert again["outcome"] == "no_op", again
    assert world.held(opener) == ["1", "2", "3", "7"]


def test_a_person_who_took_one_of_two_rows_of_one_recording_off_removes_that_row(world, cfg):
    opener, made = _twin_rows(world, cfg)
    world.account.playlists[made].remove("t7")
    envelope = exited(sync())
    assert world.held(opener) == ["1", "2", "3"]
    assert world.account.offers_asked == ["t7"]
    assert not _items(envelope["data"], "rekordbox", "relinked")


def test_a_row_kept_beside_anothers_relink_is_in_the_digest_and_kept_off():
    """R-2648. Keeping the row binds the gate, and its gone release is recorded kept off."""
    from cratekit.sync import pair_merge
    from cratekit.sync.pair_model import Named, PairPlan, Relinked, Target
    from cratekit.write import playlist_pair

    named = Named(key="r:t7", artist="A", title="B", remote_id="t2r", content_id="7")

    def plan(*relinked):
        return PairPlan(
            target=Target(account_id="a", rekordbox_id="1", marked=True),
            name="x",
            rekordbox_name="x",
            first=False,
            merged=pair_merge.merge(None, pair_merge.Side(()), pair_merge.Side(())),
            account_now=(),
            rekordbox_before=(),
            change=playlist_pair.Change(playlist_id="1", before=(), adds=(), removes=(), order=()),
            relinked=relinked,
        )

    aliased = plan(Relinked(named, ("t7",)))
    kept = plan(Relinked(named, ("t7",), kept_off=True))
    assert aliased.kept_off == () and kept.kept_off == ("t7",)
    assert aliased.identity() != kept.identity()
    assert aliased.identity()["relinked"] == [["t2r", "t7"]]


def test_a_folded_release_a_person_then_takes_off_takes_out_the_row_it_is_linked_to(world, cfg):
    """R-2648. The row kept beside it stays kept off, as GUIDE.md says: one release, one row."""
    opener, made = _twin_rows(world, cfg)
    world.codes["t2r"] = isrc("2")
    world.account.playlists[made] = ["t1", "t2r", "t3"]
    exited(sync())
    world.account.playlists[made].remove("t2r")
    exited(sync())
    assert world.account.offers_asked == ["t2r"]
    assert world.held(opener) == ["1", "3", "7"]
