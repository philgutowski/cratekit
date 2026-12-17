"""U1132: a bare ``crate sync pair`` never offers Sift's Liked or Disliked playlist to the account.

Sift's playlists are the rows the answers store records for each role, found
as ``swipe.marks`` finds them and never by name: listed under ``not paired``
with why, never made on the account, and a pair already holding one is named
under ``left out`` and never written. D1 applies.
"""

from __future__ import annotations

from cratekit.core import rb_writer
from cratekit.core.exit_codes import ExitCode
from cratekit.modules.outbound import pairs
from cratekit.swipe import marks, store
from cratekit.sync import pair_cli, pair_discover, pair_screen
from tests._sync_builders import exited, pair_decide
from tests.cli_drive import drive
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import VERB, _codes, sync
from tests.test_sync_pair_discover import _items, _said, plan_only
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414 - fixture
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414 - fixture


def _recorded(cfg, role: str, *playlist_ids: str) -> None:
    """The answers store recording ``playlist_ids`` as the playlists Cratekit made for ``role``."""
    with store.open_store(cfg) as held:
        for playlist_id in playlist_ids:
            store.record_playlist(held, role, playlist_id, now="2026-12-01T00:00:00+00:00")


def _gate_shown(args: list[str] = VERB) -> dict:
    """What the first gate shows, nothing answered."""
    code, envelope = drive(args)
    assert code == int(ExitCode.DECISION_REQUIRED), envelope
    return envelope["cause"]["detail"]["shown"]


def _sifted(plan) -> list[str]:
    return [item["where"] for item in _items(plan, "discovery", pair_discover.SIFT)]


# Left out of discovery, by the rows the answers store records


def test_liked_and_disliked_at_the_root_are_listed_and_only_a_persons_own_is_offered(world, cfg):
    liked = world.playlist("Liked", "1")
    disliked = world.playlist("Disliked", "2")
    world.playlist("Mine", "3")
    _recorded(cfg, marks.LIKED, liked)
    _recorded(cfg, marks.DISLIKED, disliked)
    shown = _gate_shown()
    said = shown["not paired"]
    assert said.startswith("2 sift (")
    assert "Disliked: it is Sift's Disliked playlist" in said
    assert "Liked: it is Sift's Liked playlist" in said
    plan = plan_only()
    assert sorted(_sifted(plan)) == ["Disliked", "Liked"]
    envelope = exited(sync())
    assert list(world.in_folder("Playlists")) == ["Playlists Mine"]
    assert not any(
        name in ("Playlists Liked", "Playlists Disliked") for name in world.account.titles.values()
    )
    warned = _said(envelope, pair_cli.NOT_DISCOVERED)
    assert "Disliked (it is Sift's Disliked playlist" in warned
    assert "Liked (it is Sift's Liked playlist" in warned


def test_disliked_inside_a_folder_is_still_left_out(world, cfg):
    gig = world.folder("GIG READY")
    disliked = world.playlist("Disliked", "1", under=gig)
    world.playlist("Opener", "2", under=gig)
    _recorded(cfg, marks.DISLIKED, disliked)
    assert _sifted(plan_only()) == ["GIG READY / Disliked"]
    exited(sync())
    assert list(world.in_folder("GIG READY")) == ["GIG READY Opener"]


def test_two_disliked_playlists_recorded_are_both_left_out_and_named(world, cfg):
    first = world.playlist("Disliked", "1")
    second = world.playlist("Disliked", "2", under=world.folder("WIP"))
    world.playlist("Mine", "3")
    _recorded(cfg, marks.DISLIKED, first, second)
    assert sorted(_sifted(plan_only())) == ["Disliked", "WIP / Disliked"]
    exited(sync())
    assert list(world.in_folder("Playlists")) == ["Playlists Mine"]
    assert not any("Disliked" in name for name in world.account.titles.values())


def test_a_renamed_sift_playlist_is_found_by_its_row_and_a_persons_own_disliked_still_pairs(world, cfg):
    """By the row, never by the name: the brief's conservative reading (a person's list is theirs)."""
    renamed = world.playlist("Nope", "1")
    world.playlist("Disliked", "2")
    _recorded(cfg, marks.DISLIKED, renamed)
    assert _sifted(plan_only()) == ["Nope"]
    exited(sync())
    assert list(world.in_folder("Playlists")) == ["Playlists Disliked"]


def test_a_recorded_row_that_is_gone_or_a_folder_leaves_everything_else_as_it_was(world, cfg):
    folder = world.folder("GIG READY")
    world.playlist("Opener", "1", under=folder)
    world.playlist("Disliked", "2")
    _recorded(cfg, marks.DISLIKED, folder, "999999")
    plan = plan_only()
    assert _sifted(plan) == []
    exited(sync())
    assert list(world.in_folder("GIG READY")) == ["GIG READY Opener"]
    assert list(world.in_folder("Playlists")) == ["Playlists Disliked"]


def test_a_wip_playlist_is_still_offered_beside_sifts(world, cfg):
    phil = world.folder("Phil", under=world.folder("WIP"))
    world.playlist("warm sand", "1", under=phil)
    _recorded(cfg, marks.DISLIKED, world.playlist("Disliked", "2"))
    exited(sync())
    assert list(world.in_folder("WIP")) == ["WIP Phil warm sand"]
    assert "Playlists" not in world.account.folder_names.values()


# A pair already holding one is named and never written


def test_a_paired_disliked_is_named_left_out_and_never_written(world, cfg):
    disliked = world.playlist("Disliked", "1", "2")
    assert sync()[0] == int(ExitCode.OK)
    made = world.titled("Playlists Disliked")
    _recorded(cfg, marks.DISLIKED, disliked)
    world.account.playlists[made].append("t3")
    world.rekordbox_add(disliked, "4")
    # A new playlist of a person's own, so the run reaches its gate.
    world.in_gig_ready("Opener", "5")
    left = _gate_shown()[pair_screen.LEFT_OUT_FACT]
    assert len(left) == 1 and left[0].startswith(f"{made}: ")
    assert "Sift's Disliked playlist" in left[0]
    envelope = exited(sync())
    assert pair_cli.LEFT_OUT in _codes(envelope)
    assert "Sift's Disliked playlist" in _said(envelope, pair_cli.LEFT_OUT)
    assert world.held(disliked) == ["1", "2", "4"]
    assert world.account.playlists[made] == ["t1", "t2", "t3"]
    assert pairs.PairStore(cfg).get(made) is not None
    assert list(world.in_folder("GIG READY")) == ["GIG READY Opener"]


def test_a_playlist_recorded_as_sifts_after_the_plan_is_never_made_at_the_answer(world, cfg):
    """The pair check discovers again before it writes, reading the same marks as the plan."""
    mine = world.playlist("Mine", "1")
    code, envelope = drive(VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), envelope
    run_id = envelope["run_id"]
    # crate swipe apply recorded the row as its Disliked between the plan and the answer.
    _recorded(cfg, marks.DISLIKED, mine)
    for _ in range(2):
        gate = envelope["cause"]["detail"]["gate"]
        exited(pair_decide([run_id, gate, "apply", "--actor", "a-person"]))
        code, envelope = drive(["--run", run_id, *VERB])
        if code != int(ExitCode.DECISION_REQUIRED):
            break
    assert (envelope.get("cause") or {}).get("reason") == "decision-stale", envelope
    assert world.account.created == []


def test_a_sift_playlist_the_account_mirror_copies_is_the_mirrors_and_never_listed(world, cfg, monkeypatch):
    """Review R3: a Sift playlist under WIP the mirror copies is not said to stay in rekordbox only."""
    from cratekit.modules.outbound import ledger, mirror

    disliked = world.playlist("Disliked", "1", under=world.folder("WIP"))
    world.playlist("Mine", "2")
    _recorded(cfg, marks.DISLIKED, disliked)
    held = ledger.MirrorFolder(
        name=mirror.WIP, folder_id="mirror-wip", created=True,
        playlists={"WIP Disliked": ledger.MirrorPlaylist(name="WIP Disliked", remote_id="m-1")},
    )
    monkeypatch.setattr(ledger, "mirror_folders", lambda _cfg: {mirror.WIP: held})
    assert _sifted(plan_only()) == []
    exited(sync())
    assert list(world.in_folder("Playlists")) == ["Playlists Mine"]
    assert not any("Disliked" in name for name in world.account.titles.values())

# What is read, and what an unreadable store does


def test_no_store_is_no_sift_playlist_and_the_store_is_never_made(world, cfg):
    path = store.store_path(cfg)
    assert not path.exists()
    assert marks.recorded_playlists(cfg) == {}
    found = pair_discover.sift_marks(cfg)
    assert found == pair_discover.SiftMarks()
    assert not path.exists()


def test_the_rows_are_read_by_role_in_the_order_made(cfg):
    _recorded(cfg, marks.DISLIKED, "20", "10")
    _recorded(cfg, marks.LIKED, "30")
    assert marks.recorded_playlists(cfg) == {"disliked": ("10", "20"), "liked": ("30",)}
    found = pair_discover.sift_marks(cfg)
    assert dict(found.ids) == {"10": "Disliked", "20": "Disliked", "30": "Liked"}
    assert found.unread == ""


def test_an_unreadable_store_lists_every_playlist_named_as_a_role(world, cfg):
    path = store.store_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"not a database")
    world.playlist("Liked", "1")
    world.playlist("Mine", "2")
    found = pair_discover.sift_marks(cfg)
    assert found.unread.startswith("the answers store could not be read")
    assert found.names == frozenset(marks.NAMES.values())
    plan = plan_only()
    sifted = _items(plan, "discovery", pair_discover.SIFT)
    assert [item["where"] for item in sifted] == ["Liked"]
    assert "could not be read" in sifted[0]["why"]
    exited(sync())
    assert list(world.in_folder("Playlists")) == ["Playlists Mine"]


def test_the_digest_of_a_plan_with_no_sift_playlist_is_the_same_with_or_without_a_store(world, cfg):
    world.playlist("Mine", "1")
    world.in_gig_ready("Opener", "2")
    before = _gate_shown()["digest"]
    _recorded(cfg, marks.DISLIKED, "999999")
    assert _gate_shown()["digest"] == before


def test_discovery_without_marks_is_discovery_with_none_recorded(world, cfg):
    world.playlist("Disliked", "1")
    world.in_gig_ready("Opener", "2")
    handle = world.open()
    try:
        kwargs = dict(
            tops=(frozenset(), frozenset()), favorites="All Favorites", skip=(), paired=(),
            released=(),
        )
        plain = pair_discover.discover(handle, **kwargs)
        marked = pair_discover.discover(handle, **kwargs, sift=pair_discover.sift_marks(cfg))
    finally:
        rb_writer.close_db(handle)
    assert plain == marked
    assert sorted(one.title for one in plain.found) == ["GIG READY Opener", "Playlists Disliked"]
