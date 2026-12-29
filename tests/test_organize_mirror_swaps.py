"""U1242: a track the service moved to a new release is one swap, and a removal nobody is known to
have made is kept and named. D1 applies."""

from __future__ import annotations

import dataclasses

import pytest

from cratekit.core import config
from cratekit.core.exit_codes import ExitCode
from cratekit.modules.outbound import ledger, shell
from cratekit.modules.outbound import mirror_edits as edits
from cratekit.modules.outbound.service import PlaylistListing
from cratekit.organize import account_mirror, mirror_swaps
from cratekit.organize import cli as organize_cli
from cratekit.organize import mirror_edits as carry
from cratekit.organize.steps import NOTHING
from cratekit.sync.removed_withdrawn import NOT_OFFERED, UNTOLD
from tests.cli_drive import drive
from tests.test_label_workers import installed as installed  # noqa: PLC0414
from tests.test_organize_mirror_edits import _dated_adapter
from tests.test_organize_mirror_edits_u204 import BATCH_A, MONTH, SOURCE
from tests.test_organize_mirror_edits_u204 import _field_policies as _field_policies  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import _release_process_locks as _release_process_locks
from tests.test_organize_mirror_edits_u204 import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import configured as configured  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import library as library  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import world as world  # noqa: PLC0414
from tests.test_outbound_workers import bind

LOW, MED, OTHER = "Deep House Low", "Deep House Med", "Tech House Med"
INBOX_A, MONTHLY = f"INBOX {BATCH_A}", f"Favorites {MONTH}"
#: Every mirrored playlist the fixture's track 1 sits on.
HOLDING = (LOW, SOURCE, MONTHLY, INBOX_A)
NEW, CODE = "n1", "ISRC00000001"


def replaced(world, *titles: str, old: str = "r1", new: str = NEW, code: str = CODE) -> None:
    """The service's own change: the old release gone from each playlist and the new one on it."""
    for title in titles:
        world.take_off(title, old)
        world.put_in(title, new)
    world.account.isrcs[new] = code


def gone(world, track: str = "r1") -> None:
    for title in HOLDING:
        world.take_off(title, track)


def decisions(world) -> list[edits.Decision]:
    _area, _step, shared = world.plan()
    return list(shared.reading().decided.decisions)


def agreed(world, title: str) -> set[str]:
    return next(
        set(folder.playlists[title].agreed)
        for folder in ledger.mirror_folders(world.cfg).values() if title in folder.playlists
    )


def kept(world, title: str) -> dict[str, str]:
    """What the ledger keeps for one mirrored playlist, each track to why."""
    return next(
        {track: why for track, (why, _since) in folder.playlists[title].kept.items()}
        for folder in ledger.mirror_folders(world.cfg).values() if title in folder.playlists
    )


def untouched(world) -> None:
    """Track 1 as the library held it: its genre, its band, its month, its batch."""
    assert world.genre_row("1") == "100"
    assert world.places("1") == {("Deep House", "Low")}
    assert world.members(world.source) == world.members(world.month) == {"1"}
    assert world.members(world.batch_a) == {"1"}


# 1. A swap


def test_a_track_moved_to_a_new_release_everywhere_plans_nothing_and_is_followed(world):
    replaced(world, *HOLDING)
    added, removed = list(world.account.added), list(world.account.removed)
    area, step, queue = world.run_all()
    assert step.state == queue.state == NOTHING and not step.items
    assert {one.state for one in area.steps} <= {"nothing", "listed"}, [one.detail for one in area.steps]
    untouched(world)
    assert (world.account.added, world.account.removed) == (added, removed)
    assert ledger.mirror_links(world.cfg)["1"] == (NEW, CODE)
    assert [agreed(world, title) for title in HOLDING] == [{NEW}] * 4
    # Counted on a line of its own, and never as an edit waiting.
    assert step.counts["swaps"] == 1 and "1 track(s) the service moved to a new release" in step.detail
    counted, said = area.facts[account_mirror.SWAPS_FACT]
    assert counted.startswith("1 track(s) the service moved") and said.endswith("r1 is now n1")
    assert area.facts[account_mirror.EDITS_FACT].startswith("no mirrored playlist was changed")
    # Told by the code alone: the catalogue is asked nothing, and the next run reads no swap and no edit.
    assert world.account.offers_asked == []
    world.plans_nothing()
    assert world.plan()[1].counts["swaps"] == 0


@pytest.mark.parametrize("title", [LOW, INBOX_A])
def test_a_swap_on_one_playlist_plans_no_removal_there(world, title):
    """The rest of the account still lists the old release, so the recording is read as there twice."""
    replaced(world, title)
    assert not [one for one in decisions(world) if one.outcome in edits.CARRIED or one.acquire]


def test_a_swap_and_a_move_to_another_genre_carry_the_move_once(world):
    replaced(world, SOURCE, MONTHLY, INBOX_A)
    world.take_off(LOW, "r1")
    world.put_in(OTHER, NEW)
    _area, step, queue = world.run_all()
    (one,) = [item for item in step.items if item.get("edit")]
    assert one["edit"] == edits.MOVE and queue.state == NOTHING
    assert world.places("1") == {("Tech House", "Med")} and world.genre_row("1") == "101"
    assert (world.held(LOW), world.held(OTHER)) == ([], [NEW])
    world.plans_nothing()


def test_a_swap_and_a_move_to_another_month_carry_the_move(world):
    other = world.playlist("2026-09", world.favorites, [])
    world.run_all()
    replaced(world, LOW, SOURCE, INBOX_A)
    world.take_off(MONTHLY, "r1")
    world.put_in("Favorites 2026-09", NEW)
    (one,) = decisions(world)
    assert (one.outcome, one.to.title, [each.title for each in one.away]) == (
        edits.FAVOURITE, "Favorites 2026-09", [MONTHLY],
    )
    world.run_all()
    assert (world.members(other), world.members(world.month)) == ({"1"}, set())


def test_a_true_removal_beside_a_swap_is_still_an_unfile(world):
    replaced(world, *HOLDING)
    world.take_off(MED, "r2")
    area, step, _queue = world.run_all()
    (one,) = step.items
    assert (one["edit"], step.counts["swaps"]) == (edits.UNFILE, 1)
    assert world.places("2") == set() and world.account.offers_asked == ["r2"]
    plan = area.facts[account_mirror.PLAN_FACT]
    assert "1 of them asking whether a track gone is still offered" in plan and "withdrawal" not in plan
    untouched(world)


def test_a_report_tells_the_swap_and_writes_nothing(world):
    replaced(world, *HOLDING)
    path = config.state_path("outbound_writes", world.cfg)
    before = path.read_bytes()
    shared = account_mirror.Shared(world.cfg, lambda: world.account, None)
    reading = shared.reading()
    assert len(reading.swaps) == 1 and reading.decided.decisions == ()
    assert path.read_bytes() == before
    # A report of a removal keeps nothing either.
    world.account.withdrawn.add("r2")
    world.take_off(MED, "r2")
    assert account_mirror.Shared(world.cfg, lambda: world.account, None).reading().kept == ("r2",)
    assert path.read_bytes() == before


def mirrored(world, run_id: str, *, decided: bool) -> account_mirror.Area:
    """The account area on one run: its gate shown, or answered and rebuilt."""
    run = account_mirror.Run(run_id=run_id, record=True, decided=decided)
    shared = account_mirror.Shared(world.cfg, lambda: world.account, run)
    area = account_mirror.Area(name="account")
    account_mirror.add_steps(world.cfg, area, shared.account, run, shared=shared)
    return area


def test_every_act_of_a_run_names_the_swap_its_first_told_of(world):
    """Followed in the ledger at once, so the account's gate, planned a run later, reads none of its own."""
    replaced(world, *HOLDING)
    shown = mirrored(world, "gate", decided=False)
    again = mirrored(world, "gate", decided=False)
    answered = mirrored(world, "gate", decided=True)
    assert answered.digest() == again.digest() == shown.digest()
    said = shown.facts[account_mirror.SWAPS_FACT]
    assert len(said) == 2 and again.facts[account_mirror.SWAPS_FACT] == said
    assert answered.facts[account_mirror.SWAPS_FACT] == said
    # Another run is told of nothing.
    assert account_mirror.SWAPS_FACT not in mirrored(world, "next", decided=False).facts


def test_a_placement_of_the_library_follows_its_release(world):
    ledger.settle_mirror_tracks(world.cfg, [], [("Favorites", MONTHLY, "r1", "2026-10-20 10:00:00")])
    replaced(world, *HOLDING)
    world.plan()
    placed = ledger.mirror_folders(world.cfg)["Favorites"].placed
    assert "r1" not in placed.get(MONTHLY, {})


# 2. Not certain: kept and named


def test_a_replacement_with_no_code_is_kept_named_and_not_queued(world):
    replaced(world, *HOLDING, code="")
    world.account.names[NEW] = ("Probe", "Track 1")
    area, step, queue = world.run_all()
    untouched(world)
    assert queue.state == NOTHING and not any(one.get("edit") for one in step.items)
    said = {(one["track"], one["outcome"]) for one in step.items}
    assert said == {("r1", edits.HELD), (NEW, edits.HELD)}
    whys = " ".join(one["why"] for one in step.items)
    assert "may be the same recording" in whys and "(r1)" in whys and "(n1)" in whys
    assert "take it off in rekordbox too" in whys and "not queued for download" in whys
    assert area.facts[account_mirror.KEPT_FACT].startswith("1 track(s)")
    # Neither side of it is written, on this run or the next.
    assert world.held(LOW) == [NEW] and agreed(world, LOW) == {"r1"}
    assert [kept(world, title) for title in HOLDING] == [{"r1": mirror_swaps.REPLACED}] * 4
    assert {one.outcome for one in decisions(world)} == {edits.HELD}


def test_an_addition_of_another_recording_leaves_the_removal_a_persons(world):
    replaced(world, *HOLDING, code="ISRC00000099")
    world.account.names[NEW] = ("Somebody", "Wholly Different")
    outcomes = {(one.track, one.outcome) for one in decisions(world)}
    assert {("r1", edits.UNFILE), ("r1", edits.UNFAVOURITE), ("r1", edits.LEAVE)} <= outcomes


@pytest.mark.parametrize(
    ("ask", "reason", "said"),
    [("withdrawn", NOT_OFFERED, "no longer offers"), ("offer_unknown", UNTOLD, "")],
)
def test_a_release_the_catalogue_no_longer_offers_is_kept_even_once_it_is_offered_again(world, ask, reason, said):
    getattr(world.account, ask).add("r1")
    gone(world)
    _area, step, _queue = world.run_all()
    untouched(world)
    assert step.state == NOTHING and all("a person may not have taken" in one["why"] for one in step.items)
    assert all(said in one["why"] for one in step.items)
    assert [kept(world, title) for title in HOLDING] == [{"r1": reason}] * 4
    # R-2653, as ``sync removed`` keeps it: offered again and still gone is no person's removal.
    getattr(world.account, ask).clear()
    asked = len(world.account.offers_asked)
    assert {one.outcome for one in decisions(world)} == {edits.HELD}
    assert len(world.account.offers_asked) == asked
    # Listed again on ONE playlist it is let go there alone, and clears nothing on the others.
    world.put_in(LOW, "r1")
    _area, step, _queue = world.run_all()
    untouched(world)
    assert not any(one.get("edit") for one in step.items)
    assert [kept(world, title) for title in HOLDING] == [{}] + [{"r1": reason}] * 3
    # A removal there after that is a person's, and still says nothing of the others.
    world.take_off(LOW, "r1")
    outcomes = {(one.tree, one.outcome) for one in decisions(world)}
    assert outcomes == {(edits.GENRE, edits.UNFILE), (edits.FAVORITES, edits.HELD), (edits.INBOX, edits.HELD)}
    # And the run that answers its gate reads the same, whatever the others keep.
    assert {(one.tree, one.outcome) for one in decisions(world)} == outcomes and kept(world, LOW) == {}
    world.run_all()
    assert world.places("1") == set() and world.members(world.month) == {"1"}


def test_a_removal_in_one_place_is_carried_beside_a_doubt_in_another(world, monkeypatch):
    """Taken off its band by a person, and off a batch where the recording's other release was put."""
    world.take_off(LOW, "r1")
    replaced(world, INBOX_A)
    world.account.names[NEW] = ("Probe", "Track 1")
    # Still a favourite under the old release, so this is no swap.
    outcomes = {(one.tree, one.outcome) for one in decisions(world) if one.track == "r1"}
    assert outcomes == {(edits.GENRE, edits.UNFILE), (edits.INBOX, edits.HELD)}
    assert {(one.tree, one.outcome) for one in decisions(world) if one.track == "r1"} == outcomes
    assert kept(world, LOW) == {} and kept(world, INBOX_A) == {"r1": mirror_swaps.REPLACED}
    # So the answer to its gate is taken, not refused as stale.
    bind(monkeypatch, world.account)
    code, out, _shown = answered("approve", "session")
    assert code == int(ExitCode.OK), out
    assert world.places("1") == set() and world.members(world.batch_a) == {"1"}


def test_a_batch_removal_beside_a_swap_is_a_persons_on_every_run(world):
    replaced(world, LOW, SOURCE, MONTHLY)
    world.take_off(INBOX_A, "r1")
    outcomes = [(one.track, one.outcome) for one in decisions(world)]
    assert outcomes == [(NEW, edits.LEAVE)] and kept(world, INBOX_A) == {}
    assert [(one.track, one.outcome) for one in decisions(world)] == outcomes


def test_a_move_of_a_replaced_track_is_not_kept_where_it_left(world):
    replaced(world, SOURCE, MONTHLY, INBOX_A)
    world.take_off(LOW, "r1")
    world.put_in(OTHER, NEW)
    assert {one.outcome for one in decisions(world)} == {edits.MOVE} and kept(world, LOW) == {}
    # Not applied, and then taken off the account whole: a person's removal.
    world.take_off(OTHER, NEW)
    assert {one.outcome for one in decisions(world)} == {edits.UNFILE}


def test_what_a_batch_keeps_follows_a_release_replaced_later(world):
    world.account.withdrawn.add("r1")
    world.take_off(INBOX_A, "r1")
    decisions(world)
    assert kept(world, INBOX_A) == {"r1": NOT_OFFERED}
    replaced(world, LOW, SOURCE, MONTHLY)
    world.run_all()
    assert kept(world, INBOX_A) == {NEW: NOT_OFFERED}
    world.run_all()
    untouched(world)


def test_a_kept_track_taken_off_in_rekordbox_too_is_done_with(world):
    world.account.withdrawn.add("r1")
    world.take_off(INBOX_A, "r1")
    world.run_all()
    assert kept(world, INBOX_A) == {"r1": NOT_OFFERED}
    world.playlist("", world.batch_a, ["2"])
    world.sql("DELETE FROM djmdSongPlaylist WHERE PlaylistID = ? AND ContentID = '1'", world.batch_a)
    world.run_all()
    assert agreed(world, INBOX_A) == {"r2"} and kept(world, INBOX_A) == {}


def test_a_reading_is_recorded_whole_in_one_write(world, monkeypatch):
    """A snapshot followed with what is kept not said would read the next run as a person's removal."""
    replaced(world, LOW, SOURCE, MONTHLY)
    world.take_off(INBOX_A, "r1")
    world.account.withdrawn.add("r1")
    told, real = [], ledger._write

    def write(cfg, document):
        entry = document["mirrors"]["INBOX"]["playlists"][INBOX_A]
        told.append((NEW in entry["agreed"], "kept" in entry))
        real(cfg, document)

    monkeypatch.setattr(ledger, "_write", write)
    world.plan()
    assert (True, True) in told and (True, False) not in told


def test_a_catalogue_that_cannot_be_asked_keeps_the_track_and_records_nothing(world, monkeypatch):
    from cratekit.core.cause import refuse

    def down(_track):
        raise refuse("provider-no-answer", "the provider did not answer")

    gone(world)
    with monkeypatch.context() as patched:
        patched.setattr(world.account, "track_offered", down)
        assert {one.outcome for one in decisions(world)} == {edits.HELD}
    assert kept(world, LOW) == {}
    # Asked again on the next run, and answered there.
    assert edits.UNFILE in {one.outcome for one in decisions(world)}


def test_a_batch_the_service_dropped_a_replaced_track_from_is_kept(world):
    """The old release is gone from the batch with nothing in its place: withdrawn, so not a person's."""
    replaced(world, LOW, SOURCE, MONTHLY)
    world.take_off(INBOX_A, "r1")
    world.account.withdrawn.add("r1")
    (one,) = decisions(world)
    assert (one.outcome, one.track) == (edits.HELD, NEW) and "(r1)" in one.why
    assert agreed(world, INBOX_A) == {NEW} and kept(world, INBOX_A) == {NEW: NOT_OFFERED}
    # The new release is offered, and the batch it is not on is still no person's edit.
    world.run_all()
    untouched(world)
    assert world.held(INBOX_A) == [] and {one.outcome for one in decisions(world)} == {edits.HELD}


def test_a_replaced_track_dropped_where_no_removal_was_asked_about_is_kept_for_the_next_run(world, monkeypatch):
    """Its removal from the favourites waits on a month served stale, so the catalogue is not asked."""
    world.playlist("2026-09", world.favorites, [])
    world.run_all()
    replaced(world, LOW, INBOX_A)
    world.take_off(SOURCE, "r1")
    world.take_off(MONTHLY, "r1")
    real, other = world.account.playlist_listing, world.remote("Favorites 2026-09")
    monkeypatch.setattr(
        world.account, "playlist_listing", lambda one, **kw: dataclasses.replace(real(one, **kw), stale=one == other)
    )
    assert {one.outcome for one in decisions(world)} == {edits.HELD} and world.account.offers_asked == []
    assert kept(world, SOURCE) == kept(world, MONTHLY) == {NEW: mirror_swaps.REPLACED}
    # The next run reads every month, and the catalogue offers the new release.
    monkeypatch.setattr(world.account, "playlist_listing", real)
    assert {one.outcome for one in decisions(world)} == {edits.HELD}
    world.run_all()
    untouched(world)


def test_a_track_replaced_in_its_month_alone_stays_a_favourite(world):
    replaced(world, LOW, INBOX_A, MONTHLY)
    world.take_off(SOURCE, "r1")
    assert {one.outcome for one in decisions(world)} == {edits.HELD}
    assert kept(world, SOURCE) == {NEW: mirror_swaps.REPLACED}
    world.run_all()
    untouched(world)


def test_the_answering_run_applies_beside_a_replaced_track_dropped_from_a_batch(world):
    replaced(world, LOW, SOURCE, MONTHLY)
    world.take_off(INBOX_A, "r1")
    world.account.withdrawn.add("r1")
    world.playlist("", world.batch_a, ["2"])
    shown = mirrored(world, "gate", decided=False)
    assert mirrored(world, "gate", decided=True).digest() == shown.digest()


@pytest.mark.parametrize("why", ["stale", "moved-in-rekordbox"])
def test_a_likely_replacement_is_not_queued_when_the_removal_is_held_or_beaten(world, monkeypatch, why):
    """A track it cannot tell from the one the library holds is never downloaded a second time."""
    world.account.names[NEW] = ("Probe", "Track 2")
    replaced(world, MED, old="r2", code="")
    if why == "stale":
        real, other = world.account.playlist_listing, world.remote(OTHER)
        monkeypatch.setattr(
            world.account, "playlist_listing",
            lambda one, **kw: dataclasses.replace(real(one, **kw), stale=one == other),
        )
    else:
        world.move_in_rekordbox("2", ("Tech House", "Low"), "2026-12-01 10:00:00.000 +00:00")
    _area, _step, queue, shared = world.plan_all()
    assert queue.state == NOTHING
    (one,) = [one for one in shared.reading().decided.decisions if one.track == NEW]
    assert (one.outcome, one.acquire) == (edits.HELD, False)


def test_a_filed_batch_with_a_replaced_release_is_removed_as_one_with_no_edit(world):
    world.into_old(world.batch_a)
    replaced(world, *HOLDING)
    remote = world.remote(INBOX_A)
    area, step, _queue = world.run_all()
    assert remote not in world.account.playlists and not step.items


# 3. The reading alone, playlist by playlist

DHL = edits.Place(LOW, "Deep House", "Low", True)
DHM = edits.Place(MED, "Deep House", "Med", True)
A = edits.Place("INBOX a", "INBOX", "a", True, edits.INBOX)
B = edits.Place("INBOX b", "INBOX", "b", True, edits.INBOX)
X, Y = "ISRC00000007", "ISRC00000008"
CODES = {"c1": X, "c2": X, "c3": Y, "c4": ""}


def heard(place, was: str, now: str, *, codes: dict[str, str] | None = None, short=False) -> mirror_swaps.Heard:
    listed = now.split()
    listing = PlaylistListing(
        names={one: ("Probe", one) for one in listed}, listed=len(listed),
        declared=len(listed) + short, isrcs={"n1": X.lower(), "n2": X, **(codes or {})},
    )
    return mirror_swaps.Heard(place, place.title, listing, frozenset(was.split()))


def pairs(owner: dict[str, list[str]], *playlists) -> list[tuple[str, str]]:
    return [(one.old, one.new) for one in mirror_swaps.find(playlists, owner, CODES.__getitem__)]


def test_two_rows_of_one_recording_tie_to_one_addition_only():
    owner = {"o1": ["c1"], "o2": ["c2"]}
    assert pairs(owner, heard(DHL, "o1 o2", "n1")) == [("o1", "n1")]
    assert pairs(owner, heard(DHL, "o1 o2", "n1 n2")) == [("o1", "n1"), ("o2", "n2")]


def test_an_addition_beside_the_old_release_is_its_own_before_it_is_a_move():
    """o1's only match is on o2's playlist, where o2 left: it is o2's."""
    owner = {"o1": ["c1"], "o2": ["c2"]}
    assert pairs(owner, heard(DHL, "o1", ""), heard(DHM, "o2", "n1")) == [("o2", "n1")]
    assert pairs(owner, heard(DHL, "o1", "n1"), heard(DHM, "o2", "n1")) == [("o1", "n1"), ("o2", "n1")]


@pytest.mark.parametrize(
    ("rows", "playlists"),
    [
        (["c4"], [heard(DHL, "o1", "n1")]),
        (["c1", "c3"], [heard(DHL, "o1", "n1")]),
        ([], [heard(DHL, "o1", "n1")]),
        (["c1"], [heard(DHL, "o1", "n1", codes={"n1": ""})]),
        (["c1"], [heard(DHL, "o1 n1", "n1")]),
        (["c1"], [heard(DHL, "o1", "n1", short=True)]),
        (["c1"], [heard(DHL, "o1", "n1"), heard(DHM, "n1", "")]),
        (["c1"], [heard(DHL, "o1", "n1"), heard(DHM, "o1", "o1")]),
        (["c1"], [heard(DHL, "o1", "n1"), heard(DHM, "o1", "", short=True)]),
        (["c1"], [heard(A, "o1", ""), heard(B, "", "n1")]),
        (["c1"], [heard(A, "o1", ""), heard(DHL, "", "n1")]),
    ],
    ids=[
        "no-code", "rows-of-two", "no-row", "addition-with-no-code", "there-before", "short", "itself-gone",
        "still-listed", "maybe-still-there", "another-batch", "another-tree",
    ],
)
def test_what_is_not_certain_is_no_swap(rows, playlists):
    assert pairs({"o1": rows}, *playlists) == []


def test_two_rows_of_the_old_release_both_follow_it():
    (one,) = mirror_swaps.find([heard(DHL, "o1", "n1")], {"o1": ["c2", "c1"]}, CODES.__getitem__)
    assert one == mirror_swaps.Swap("o1", "n1", ("c1", "c2"))


def test_the_adapter_lists_each_tracks_code_and_leaves_out_one_it_has_none_for(installed, monkeypatch):
    adapter = _dated_adapter(installed, ["a", "b"])
    real = adapter._listed

    def coded(*args, **kwargs):
        tracks = real(*args, **kwargs)
        for track in tracks:
            track.isrc = X if str(track.id) == "a" else None
        return tracks

    monkeypatch.setattr(adapter, "_listed", coded)
    assert adapter.playlist_listing("p").isrcs == {"a": X}


# 4. The limit on an unattended apply (U1235)

VERB = ["organize", "--only", carry.KIND]


def limited(monkeypatch, most: int) -> None:
    real = shell.load_config

    def read(*args, **kwargs):
        cfg = real(*args, **kwargs)
        return dataclasses.replace(cfg, swipe=dataclasses.replace(cfg.swipe, auto_apply_max_removals=most))

    monkeypatch.setattr(shell, "load_config", read)


def answered(option: str, actor: str) -> tuple[int, dict, dict]:
    code, _done = drive([*VERB, "--rehearse"])
    assert code == int(ExitCode.OK)
    _code, asked = drive(VERB)
    shown = asked["cause"]["detail"]["shown"]
    code, said = drive(
        ["run", "decide", asked["run_id"], organize_cli.REKORDBOX_GATE, option, "--actor", actor,
         "--expect-digest", shown["digest"]]
    )
    assert code == int(ExitCode.OK), said
    code, out = drive(["--run", asked["run_id"], *VERB])
    return code, out, shown


def test_more_unfiles_than_the_limit_wait_for_a_person_and_the_gate_says_the_count_first(world, monkeypatch):
    bind(monkeypatch, world.account)
    limited(monkeypatch, 0)
    world.take_off(MED, "r2")
    code, out, shown = answered("approve", "session")
    assert code != int(ExitCode.OK) and out["cause"]["reason"] == "decision-required", out
    # First by name, as the envelope and the app order what a gate shows.
    assert min(shown) == next(iter(shown)) == organize_cli.UNFILED_FACT
    assert shown[organize_cli.UNFILED_FACT].startswith("this would unfile 1 track, ")
    assert "over the limit of 0 with nobody at the gate" in shown[organize_cli.UNFILED_FACT]
    (said,) = [one for one in out["warnings"] if one["code"] == organize_cli.OVER_LIMIT]
    assert "nothing was written" in said["message"]
    assert world.places("2") == {("Deep House", "Med")} and world.genre_row("2") == "100"
    # Dropped and not spent: a person's answer on the same run is taken.
    code, answer = drive(
        ["run", "decide", out["run_id"], organize_cli.REKORDBOX_GATE, "approve", "--actor", "app",
         "--expect-digest", out["cause"]["detail"]["shown"]["digest"]]
    )
    assert code == int(ExitCode.OK), answer
    code, done = drive(["--run", out["run_id"], *VERB])
    assert code == int(ExitCode.OK), done
    assert world.places("2") == set()


@pytest.mark.parametrize(
    ("most", "option", "actor", "left"),
    [(1, "approve", "session", set()), (0, "approve", "cli", set()), (0, "abort", "session", {("Deep House", "Med")})],
    ids=["at-the-limit", "a-person", "a-no"],
)
def test_an_answer_the_limit_does_not_hold_is_taken(world, monkeypatch, most, option, actor, left):
    bind(monkeypatch, world.account)
    limited(monkeypatch, most)
    world.take_off(MED, "r2")
    code, out, shown = answered(option, actor)
    assert code == int(ExitCode.OK), out
    assert world.places("2") == left
    assert (organize_cli.UNFILED_FACT in shown) == (most == 0)
