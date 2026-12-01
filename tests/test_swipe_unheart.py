"""U1002: ``crate swipe unheart`` takes the heart off each favourite a dislike removed.

Driven against the fake catalogue the sync tests read and the fake account the
outbound tests write; no live service is called. A version ``swipe apply``
recorded is put in the answers store as that verb settles it.
"""

from __future__ import annotations

import pytest

from cratekit.acquire import match
from cratekit.core.cause import CratekitError, refuse
from cratekit.core.exit_codes import ExitCode
from cratekit.label import catalogue
from cratekit.label.catalogue import HeartsShortfall
from cratekit.modules.outbound import account as outbound_account
from cratekit.modules.outbound import hearts, ledger, tidal_account
from cratekit.swipe import answers, store, unheart_cli, unlist
from cratekit.swipe import unheart as engine
from tests.cli_drive import drive
from tests.label_fakes import FakeCatalogue, catalogue_factory
from tests.outbound_fakes import FakeAccount, account_factory
from tests.test_outbound_workers import _less_work as _less_work  # noqa: PLC0414 - fixture
from tests.test_outbound_workers import installed as installed  # noqa: PLC0414 - fixture

VERB = ["swipe", "unheart"]


class Hearted:
    """A provider track in the shape the hearts reader reads."""

    def __init__(self, track_id: str, name: str, *, artist: str = "Probe", code: str = "") -> None:
        self.id = track_id
        self.name = name
        self.artist = {"name": artist}
        self.isrc = code


def version(title: str, *, arrival: int = 1, ref: str = "", isrc: str = "") -> unlist.Version:
    wanted = match.Wanted(artist="Probe", title=title, ref=ref, isrc=isrc or None)
    return unlist.Version(arrival=arrival, artist="Probe", title=title, wanted=wanted)


def whole(*tracks: tuple[str, str, str]) -> unlist.Read:
    """The hearts read whole, ``(id, title, isrc)`` as the reader gives them."""
    return unlist.Read("", engine.HEARTS, unlist.READ, tracks={
        one: match.Wanted(artist="Probe", title=title, isrc=code or None, ref=one)
        for one, title, code in tracks
    })


def off(arrival: int, *, favourite: bool) -> store.OffAccount:
    return store.OffAccount(arrival, str(arrival), "Probe", "Dusk", "/Music/Dusk.flac", "s1",
                            favourite=favourite)


# ── The queue and the plan ───────────────────────────────────────────────────


def test_only_a_favourite_no_pass_settled_is_queued():
    records = (off(1, favourite=True), off(2, favourite=False), off(3, favourite=True))
    assert [one.arrival for one in engine.queued(records, {3})] == [1]


def test_a_removed_favourites_heart_is_planned_and_a_heart_not_held_plans_nothing():
    planned = engine.plan(
        [version("Dusk", arrival=1, ref="t1"), version("Gone", arrival=2, ref="t9")],
        whole(("t1", "Dusk", ""), ("t2", "Dawn", "")),
    )
    assert [(one.version.arrival, one.heart) for one in planned.takes] == [(1, "t1")]
    assert len(planned.steps) == 1 and planned.settles == (1, 2) and planned.writes


def test_an_ambiguous_match_leaves_the_heart_and_says_why():
    planned = engine.plan([version("Dusk", isrc="ISRC1")],
                          whole(("t1", "Dusk", "ISRC1"), ("t2", "Dusk Edit", "ISRC1")))
    (step,) = planned.steps
    assert step.action == engine.LEFT and not planned.takes
    assert "2 hearts carry its ISRC" in step.why and planned.settles == (1,)


def test_a_version_that_had_a_heart_taken_off_is_never_matched_again():
    """The heart there now was put back, or is another release of the ISRC: neither is taken."""
    planned = engine.plan([version("Dusk", ref="t1", isrc="ISRC1")],
                          whole(("t1", "Dusk", "ISRC1"), ("t2", "Dusk", "ISRC1")),
                          removed_before=lambda arrival: ("t1",))
    (step,) = planned.steps
    assert (step.action, step.why) == (engine.LEFT, engine.PUT_BACK) and not planned.takes
    gone = engine.plan([version("Dusk", isrc="ISRC1")], whole(("t2", "Dusk", "ISRC1")),
                       removed_before=lambda arrival: ("t1",))
    assert not gone.takes and gone.steps[0].why == engine.PUT_BACK


def test_two_versions_matching_one_heart_take_it_off_once():
    planned = engine.plan(
        [version("Dusk", arrival=1, ref="t1"), version("Dusk", arrival=2, ref="t1")],
        whole(("t1", "Dusk", "")),
    )
    assert [(one.version.arrival, one.heart) for one in planned.takes] == [(1, "t1")]
    second = planned.steps[1]
    assert (second.action, second.why) == (engine.LEFT, engine.TAKEN_ALREADY)
    assert planned.settles == (1, 2)


def test_hearts_not_read_whole_plan_nothing_and_settle_nothing():
    short = unlist.Read("", engine.HEARTS, unlist.SHORT, "listed short")
    planned = engine.plan([version("Dusk", ref="t1")], short)
    assert planned.steps == () and planned.settles == () and planned.left is short
    assert not planned.writes
    items = engine.payload(planned, lambda _identity: "d")["items"]
    assert items == [{"id": "", "kind": "hearts", "name": engine.HEARTS, "action": engine.LEFT,
                      "state": unlist.SHORT, "why": "listed short"}]
    assert engine.HEARTS in engine.shown(planned)["left alone"]


def test_the_digest_moves_with_the_heart_taken():
    one = engine.plan([version("Dusk", ref="t1")], whole(("t1", "Dusk", "")))
    other = engine.plan([version("Dusk", ref="t2")], whole(("t2", "Dusk", "")))
    assert engine.payload(one, repr)["digest"] != engine.payload(other, repr)["digest"]


# ── The read ─────────────────────────────────────────────────────────────────


def test_the_hearts_read_whole_short_or_unreadable():
    fake = FakeCatalogue(hearts=[Hearted("t1", "Dusk", code="ISRC1")])
    held = engine.read(fake)
    assert held.whole and held.tracks["t1"].isrc == "ISRC1"

    class Short(FakeCatalogue):
        def favourite_tracks(self):
            raise HeartsShortfall([Hearted("t1", "Dusk")], 2)

    assert engine.read(Short()).state == unlist.SHORT

    class Broken(FakeCatalogue):
        def favourite_tracks(self):
            raise RuntimeError("the catalogue could not list the account's favourites")

    assert engine.read(Broken()).state == unlist.UNREADABLE

    class Other(FakeCatalogue):
        def favourite_tracks(self):
            raise refuse("internal-error", "not a listing's failure", origin=("test",))

    with pytest.raises(CratekitError):
        engine.read(Other())


# ── The apply ────────────────────────────────────────────────────────────────


class _Says:
    """An account whose heart removal answers ``said``, or raises."""

    def __init__(self, said=True, *, fails: bool = False) -> None:
        self.said, self.fails, self.asked = said, fails, []

    def remove_heart(self, remote_id):
        self.asked.append(remote_id)
        if self.fails:
            raise RuntimeError("the call was cut")
        return self.said


def _one() -> engine.Plan:
    return engine.plan([version("Dusk", arrival=4, ref="t1")], whole(("t1", "Dusk", "")))


def test_a_heart_taken_off_is_recorded_settled_and_dropped_from_the_recorded_hearts(installed):
    ledger.record_heart(installed, "t1")
    done = engine.apply(installed, _Says(), _one(), engine.Unhearted())
    assert done.taken == ["t1"] and done.settled == (4,)
    assert ledger.heart_removed(installed, 4) == ("t1",)
    assert ledger.settled_hearts(installed) == frozenset({4})
    assert "t1" not in ledger.recorded_hearts(installed)
    assert not ledger.heart_reserved(installed, "t1")
    assert ledger.settled_dislikes(installed) == frozenset(), "the playlists settle apart"


def test_an_answer_not_saying_the_heart_is_off_refuses_and_settles_nothing(installed):
    ledger.record_heart(installed, "t1")
    done = engine.Unhearted()
    with pytest.raises(CratekitError) as refused:
        engine.apply(installed, _Says(said=False), _one(), done)
    assert refused.value.cause.detail["heart"] == "t1" and done.taken == []
    assert ledger.settled_hearts(installed) == frozenset()
    assert ledger.heart_removed(installed, 4) == () and "t1" in ledger.recorded_hearts(installed)
    assert not ledger.heart_reserved(installed, "t1")


def test_an_answer_that_is_not_true_is_not_read_as_the_heart_off(installed):
    with pytest.raises(CratekitError):
        engine.apply(installed, _Says(said=None), _one(), engine.Unhearted())
    assert ledger.heart_removed(installed, 4) == ()


def test_the_apply_through_the_real_client_reserves_each_heart_it_asks(installed):
    adapter, favorites = _client(installed, "t1", "t2")
    done = engine.apply(installed, adapter, _one(), engine.Unhearted())
    assert done.taken == ["t1"] and favorites.asked == ["t1"] and favorites.hearts == ["t2"]
    assert not ledger.heart_reserved(installed, "t1")


def test_a_call_that_raises_releases_its_reservation_and_settles_nothing(installed):
    with pytest.raises(RuntimeError):
        engine.apply(installed, _Says(fails=True), _one(), engine.Unhearted())
    assert not ledger.heart_reserved(installed, "t1")
    assert ledger.settled_hearts(installed) == frozenset()


def test_a_reservation_vouches_while_it_stands_and_a_stale_one_is_released(installed):
    assert not ledger.heart_reserved(installed, "t1") and not ledger.heart_reserved(installed, "")
    ledger.reserve_heart_removal(installed, 4, "t1")
    assert ledger.heart_reserved(installed, "t1") and not ledger.heart_reserved(installed, "t2")
    assert ledger.release_heart_reservations(installed) == 1
    assert not ledger.heart_reserved(installed, "t1")
    assert ledger.release_heart_reservations(installed) == 0


def test_a_heart_record_that_is_not_one_reads_as_nothing_done(installed):
    ledger.reserve_dislike_removal(installed, 5, "pl-a", ("t1",))
    with ledger._open(installed) as document:
        document["dislikes"]["5"]["heart"] = "broken"
        ledger._write(installed, document)
    assert ledger.heart_removed(installed, 5) == () and ledger.settled_hearts(installed) == frozenset()


# ── The verb, end to end ─────────────────────────────────────────────────────


class Scene:
    """The installed config, the fake catalogue and the fake account."""

    def __init__(self, cfg, monkeypatch) -> None:
        self.cfg = cfg
        self.catalogue = FakeCatalogue()
        self.account = FakeAccount()
        monkeypatch.setattr(catalogue, "resolve", catalogue_factory(self.catalogue))
        monkeypatch.setattr(outbound_account, "resolve", account_factory(self.account))

    def hearts(self, *tracks: Hearted) -> None:
        self.catalogue.hearts = list(tracks)
        self.account.hearts = {one.id for one in tracks}
        for one in tracks:
            ledger.record_heart(self.cfg, one.id)

    def disliked(self, title: str, *, favourite: bool = True, arrival_of: str = "11") -> None:
        answer = answers.Answer(
            phone="phone-a", answer_id=f"a{arrival_of}", content_id=arrival_of, artist="Probe",
            title=title, location=f"/Music/{title}.flac", kind=answers.Kind.DISLIKE, value="",
            phone_time="2026-12-01T10:00:00.000000Z",
        )
        with store.open_store(self.cfg) as held:
            store.record(held, [answer], now="2026-12-01T10:00:01Z")
            recorded = store.history(held)[-1]
            store.settle_pass(held, applied=[store.OffAccount(
                recorded.arrival, arrival_of, "Probe", title, f"/Music/{title}.flac", "s1",
                favourite=favourite,
            )], settled=[], now="2026-12-01T10:00:02Z")


def _decide(out: dict, answer: str) -> tuple[int, dict]:
    detail = out["cause"]["detail"]
    assert detail["gate"] == unheart_cli.CONFIRM_GATE and detail["explicit"] is True
    code, said = drive(["run", "decide", out["run_id"], unheart_cli.CONFIRM_GATE, answer,
                        "--actor", "a-person"])
    assert code == int(ExitCode.OK), said
    return drive(["--run", out["run_id"], *VERB])


@pytest.fixture
def scene(installed, monkeypatch) -> Scene:
    return Scene(installed, monkeypatch)


def test_a_removed_favourites_heart_comes_off_and_no_other_heart_does(scene):
    scene.hearts(Hearted("t1", "Dusk"), Hearted("t2", "Dawn"))
    scene.disliked("Dusk")
    code, out = drive(VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), out
    assert out["cause"]["detail"]["shown"]["take the heart off"] == ["Probe - Dusk"]
    code, out = _decide(out, "apply")
    assert code == int(ExitCode.OK), out
    assert scene.account.hearts == {"t2"} and scene.account.removed == ["t1"]
    assert out["data"]["totals"]["applied"] == {"taken": ["t1"], "settled": [1]}
    listings = scene.catalogue.heart_listings
    code, out = drive(VERB)
    assert code == int(ExitCode.OK) and out["data"]["totals"]["queued"] == 0, out
    assert scene.catalogue.heart_listings == listings and scene.account.removed == ["t1"]


def test_a_removed_track_that_was_no_favourite_plans_nothing_and_reads_nothing(scene):
    scene.hearts(Hearted("t1", "Dusk"))
    scene.disliked("Dusk", favourite=False)
    code, out = drive(VERB)
    assert code == int(ExitCode.OK) and out["data"]["totals"]["queued"] == 0, out
    assert scene.catalogue.heart_listings == 0 and scene.account.hearts == {"t1"}


def test_an_ambiguous_heart_is_left_and_the_favourite_settles(scene):
    scene.hearts(Hearted("t1", "Dusk"), Hearted("t2", "DUSK!"))
    scene.disliked("Dusk")
    code, out = _decide(drive(VERB)[1], "apply")
    assert code == int(ExitCode.OK), out
    (item,) = out["data"]["items"]
    assert item["action"] == engine.LEFT and "2 hearts carry its artist and title" in item["why"]
    assert scene.account.hearts == {"t1", "t2"} and scene.account.removed == []
    assert ledger.settled_hearts(scene.cfg) == frozenset({1})


def test_sync_favorites_after_it_does_not_put_the_heart_back_but_a_held_favourite_does(scene):
    scene.hearts(Hearted("t1", "Dusk"))
    scene.disliked("Dusk")
    code, out = _decide(drive(VERB)[1], "apply")
    assert code == int(ExitCode.OK), out
    # The removed row is out of the collection, so the sweep names no candidate for it.
    report = hearts.heart_back(scene.cfg, scene.account, [])
    assert report.hearted == () and scene.account.hearts == set()
    # A favourite the library still holds that matches it is hearted again, not read as hearted.
    again = hearts.heart_back(
        scene.cfg, scene.account, [hearts.HeartCandidate(row_id="row-2", remote_id="t1")]
    )
    assert again.hearted == ("t1",) and scene.account.hearts == {"t1"}


def test_a_heart_on_a_track_the_library_still_holds_is_never_planned(scene):
    scene.hearts(Hearted("t1", "Dusk"), Hearted("t2", "Dawn"))
    scene.disliked("Other")
    code, out = _decide(drive(VERB)[1], "apply")
    assert code == int(ExitCode.OK), out
    assert out["data"]["totals"]["take_off"] == 0 and out["data"]["items"] == []
    assert scene.account.removed == [] and scene.account.hearts == {"t1", "t2"}
    assert ledger.settled_hearts(scene.cfg) == frozenset({1})


def test_a_plan_that_moved_before_the_answer_is_refused_and_takes_nothing(scene):
    scene.hearts(Hearted("t1", "Dusk"))
    scene.disliked("Dusk")
    code, out = drive(VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), out
    scene.catalogue.hearts = [Hearted("t1", "Dusk"), Hearted("t3", "Dusk")]
    code, out = _decide(out, "apply")
    assert code != int(ExitCode.OK), out
    assert scene.account.removed == [] and ledger.settled_hearts(scene.cfg) == frozenset()


def test_an_abort_writes_nothing(scene):
    scene.hearts(Hearted("t1", "Dusk"))
    scene.disliked("Dusk")
    code, out = _decide(drive(VERB)[1], "abort")
    assert code == int(ExitCode.OK), out
    assert scene.account.removed == [] and ledger.settled_hearts(scene.cfg) == frozenset()


def test_a_failure_part_way_names_what_came_off(scene, monkeypatch):
    scene.hearts(Hearted("t1", "Dusk"), Hearted("t2", "Dawn"))
    scene.disliked("Dusk", arrival_of="11")
    scene.disliked("Dawn", arrival_of="12")
    real = scene.account.remove_heart

    def refusing(remote_id):
        if remote_id == "t2":
            raise refuse("internal-error", "the provider stopped", origin=("test",))
        return real(remote_id)

    monkeypatch.setattr(scene.account, "remove_heart", refusing)
    code, out = _decide(drive(VERB)[1], "apply")
    assert code != int(ExitCode.OK), out
    assert "1 heart(s) were taken off" in out["cause"]["message"]
    assert out["cause"]["detail"]["taken"] == ["t1"]
    assert ledger.settled_hearts(scene.cfg) == frozenset()
    # The rerun matches the first again by nothing, put back or not, and takes the second.
    monkeypatch.setattr(scene.account, "remove_heart", real)
    code, out = _decide(drive(VERB)[1], "apply")
    assert code == int(ExitCode.OK), out
    steps = {one["arrival"]: (one["action"], one.get("why")) for one in out["data"]["items"]}
    assert steps == {1: (engine.LEFT, engine.PUT_BACK), 2: (engine.TAKE, None)}
    assert scene.account.removed == ["t1", "t2"]
    assert ledger.settled_hearts(scene.cfg) == frozenset({1, 2})


def test_a_reservation_left_standing_is_released_even_with_nothing_waiting(scene):
    ledger.reserve_heart_removal(scene.cfg, 9, "t1")
    code, out = drive(VERB)
    assert code == int(ExitCode.OK) and out["data"]["totals"]["queued"] == 0, out
    assert not ledger.heart_reserved(scene.cfg, "t1")


# ── The client's one heart removal ───────────────────────────────────────────


class _Favorites:
    def __init__(self, hearts: list[str], answer=True) -> None:
        self.hearts, self.answer, self.asked = hearts, answer, []

    def remove_track(self, track_id: str):
        self.asked.append(track_id)
        if track_id in self.hearts:
            self.hearts.remove(track_id)
        return self.answer


class _User:
    def __init__(self, favorites: _Favorites) -> None:
        self.favorites = favorites


class _Client:
    def __init__(self, favorites: _Favorites) -> None:
        self.user = _User(favorites)


def _client(cfg, *hearts: str, answer=True) -> tuple[tidal_account.TidalAccount, _Favorites]:
    favorites = _Favorites(list(hearts), answer)
    return tidal_account.TidalAccount(_Client(favorites), sleep=lambda s: None, cfg=cfg), favorites


def test_the_client_refuses_a_heart_no_reservation_names_before_any_call(installed):
    adapter, favorites = _client(installed, "t1")
    ledger.reserve_heart_removal(installed, 4, "t2")
    with pytest.raises(CratekitError) as refused:
        adapter.remove_heart("t1")
    assert refused.value.cause.reason == "outbound-remove-refused"
    assert favorites.asked == [] and favorites.hearts == ["t1"]


def test_the_client_takes_off_a_reserved_heart_and_a_refused_answer_raises(installed):
    ledger.reserve_heart_removal(installed, 4, "t1")
    adapter, favorites = _client(installed, "t1")
    adapter._hearts = {"t1"}
    assert adapter.remove_heart("t1") is True
    assert favorites.asked == ["t1"] and favorites.hearts == []
    assert not adapter.has_heart("t1"), "the read the next heart is judged by forgets it"
    adapter, favorites = _client(installed, "t1", answer=False)
    with pytest.raises(CratekitError):
        adapter.remove_heart("t1")


# ── U1038: hearts short only by what the provider withholds read whole ───────


def _served(count: int) -> list[Hearted]:
    return [Hearted(f"t{at}", "Dusk" if at == 1 else f"Other {at}") for at in range(1, count + 1)]


def _withholding(withheld: int, served: int) -> FakeCatalogue:
    class Withholding(FakeCatalogue):
        def favourite_tracks(self):
            raise HeartsShortfall(_served(served), served + withheld)

    return Withholding()


def test_hearts_short_only_by_the_withheld_margin_read_whole_and_past_it_stay_short():
    held = engine.read(_withholding(9, 340))
    assert held.whole and "t1" in held.tracks and "read whole" in held.why
    assert engine.read(_withholding(2, 20)).whole
    assert engine.read(_withholding(3, 20)).state == unlist.SHORT
    assert engine.read(_withholding(50, 1000)).state == unlist.SHORT
    assert engine.read(_withholding(49, 1000)).whole
    planned = engine.plan([version("Dusk", ref="t1")], engine.read(_withholding(9, 340)))
    assert [one.heart for one in planned.takes] == ["t1"] and planned.settles == (1,)


def _short_by(scene, monkeypatch, withheld: int) -> None:
    """The provider serves the scene's hearts and declares ``withheld`` more."""
    def listing():
        scene.catalogue.heart_listings += 1
        raise HeartsShortfall(list(scene.catalogue.hearts), len(scene.catalogue.hearts) + withheld)

    monkeypatch.setattr(scene.catalogue, "favourite_tracks", listing)


def test_the_verb_takes_the_heart_off_a_listing_short_by_the_withheld_margin(scene, monkeypatch):
    scene.hearts(*_served(20))
    _short_by(scene, monkeypatch, 1)
    scene.disliked("Dusk")
    code, out = drive(VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), out
    code, out = _decide(out, "apply")
    assert code == int(ExitCode.OK), out
    assert scene.account.removed == ["t1"]
    assert out["data"]["totals"]["applied"] == {"taken": ["t1"], "settled": [1]}


def test_the_verb_leaves_a_listing_short_past_the_margin_and_settles_nothing(scene, monkeypatch):
    scene.hearts(*_served(20))
    _short_by(scene, monkeypatch, 3)
    scene.disliked("Dusk")
    code, out = drive(VERB)
    assert code == int(ExitCode.OK), out
    assert scene.account.removed == [] and out["data"]["totals"]["settles"] == 0


def test_the_verb_finds_a_headed_favourite_by_its_landed_id_or_its_title_head_off(scene, monkeypatch):
    from cratekit.organize import account_mirror  # noqa: PLC0415

    monkeypatch.setattr(account_mirror, "landed_tracks", lambda cfg: {"11": "t1"})
    scene.hearts(Hearted("t1", "Metronome Click"), Hearted("t2", "Basic Beat"), Hearted("t3", "Dawn"))
    scene.disliked("03A - 120 - Metronome Click Two")
    scene.disliked("04A - 121 - Basic Beat", arrival_of="12")
    code, out = drive(VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), out
    code, out = _decide(out, "apply")
    assert code == int(ExitCode.OK), out
    assert sorted(scene.account.removed) == ["t1", "t2"] and scene.account.hearts == {"t3"}
