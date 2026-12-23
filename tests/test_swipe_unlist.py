"""U1001: ``crate swipe unlist`` takes each disliked version off the account's synced playlists.

Driven against the fake catalogue the sync tests read and the fake account the
outbound tests write; no live service is called. A version ``swipe apply``
recorded is put in the answers store as that verb settles it.
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timedelta, timezone

import pytest

from cratekit.acquire import match
from cratekit.core import config, jobs, provider_gate
from cratekit.core.cause import CratekitError, refuse
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import account_playlists
from cratekit.label import catalogue
from cratekit.label.catalogue import AccountPlaylist
from cratekit.modules.outbound import account as outbound_account
from cratekit.modules.outbound import ledger
from cratekit.swipe import answers, store, unlist_cli
from cratekit.swipe import unlist as engine
from cratekit.sync import playlists, removed, removed_kept, unavailable
from cratekit.sync.watermarks import WatermarkStore
from tests.cli_drive import drive
from tests.label_fakes import FakeCatalogue, FakePagedPlaylist, StalePlaylist, catalogue_factory
from tests.outbound_fakes import FakeAccount, account_factory
from tests.test_outbound_workers import _less_work as _less_work  # noqa: PLC0414 - fixture
from tests.test_outbound_workers import installed as installed  # noqa: PLC0414 - fixture
from tests.test_prune import _adapter, _mine, _refused

VERB = ["swipe", "unlist"]


class Listed:
    """A provider track in the shape the playlist reader reads."""

    def __init__(self, track_id: str, name: str, *, artist: str = "Probe", code: str = "") -> None:
        self.id = track_id
        self.name = name
        self.artist = {"name": artist}
        self.isrc = code


def version(title: str, *, arrival: int = 1, ref: str = "", isrc: str = "") -> engine.Version:
    wanted = match.Wanted(artist="Probe", title=title, ref=ref, isrc=isrc or None)
    return engine.Version(arrival=arrival, artist="Probe", title=title, wanted=wanted)


def listing(*tracks: tuple[str, str, str]) -> dict[str, match.Wanted]:
    """``(id, title, isrc)`` as the reader gives them."""
    return {
        one: match.Wanted(artist="Probe", title=title, isrc=code or None, ref=one)
        for one, title, code in tracks
    }


def whole(playlist: str, *tracks: tuple[str, str, str]) -> engine.Read:
    return engine.Read(playlist, f"name {playlist}", engine.READ, tracks=listing(*tracks))


# ── The match, in its order ──────────────────────────────────────────────────


def test_the_provider_id_wins_over_an_isrc_and_a_title_another_track_carries():
    tracks = listing(("t1", "Dusk", "ISRC1"), ("t2", "Dusk", "ISRC1"))
    assert engine.matched(version("Dusk", ref="t2", isrc="isrc1"), tracks) == (("t2",), "")


def test_an_isrc_one_track_carries_is_taken_and_one_two_carry_is_a_doubt():
    one = listing(("t1", "Dusk", "ISRC1"), ("t2", "Dawn", "ISRC2"))
    assert engine.matched(version("Other", isrc=" isrc1 "), one) == (("t1",), "")
    two = listing(("t1", "Dusk", "ISRC1"), ("t2", "Dusk Edit", "ISRC1"))
    taken, why = engine.matched(version("Dusk", isrc="ISRC1"), two)
    assert taken == () and "2 listed tracks carry its ISRC" in why


def test_a_folded_title_two_tracks_share_is_a_doubt_and_left():
    tracks = listing(("t1", "Dusk", ""), ("t2", "DUSK!", ""))
    taken, why = engine.matched(version("dusk"), tracks)
    assert taken == () and "2 listed tracks carry its artist and title" in why
    assert engine.matched(version("dusk"), listing(("t1", "Dusk", ""))) == (("t1",), "")


def test_a_title_match_whose_isrc_disagrees_is_never_taken():
    tracks = listing(("t7", "Dusk", "USBBB2300009"), ("t8", "Other", "ISRC8"))
    assert engine.matched(version("Dusk", isrc="GBAAA0000001"), tracks) == ((), "")
    assert engine.matched(version("Dusk", isrc="GBAAA0000001"), listing(("t7", "Dusk", ""))) == (
        ("t7",), "")


def test_a_version_named_by_nothing_matches_nothing():
    tracks = {"t1": match.Wanted(artist="", title="", ref="t1")}
    nameless = engine.Version(1, "", "", match.Wanted(artist="", title=""))
    assert engine.matched(nameless, tracks) == ((), "")


def test_another_mix_held_in_its_own_field_is_never_taken():
    tracks = {"t1": match.Wanted(artist="Probe", title="Dusk", version="Radio Edit", ref="t1")}
    mix = match.Wanted(artist="Probe", title="Dusk", version="Extended Mix")
    assert engine.matched(engine.Version(1, "Probe", "Dusk", mix), tracks) == ((), "")


def test_another_mix_of_the_title_is_never_taken():
    tracks = listing(("t1", "Dusk (Radio Edit)", ""))
    assert engine.matched(version("Dusk (Extended Mix)"), tracks) == ((), "")


# ── The plan ─────────────────────────────────────────────────────────────────


def test_a_version_on_two_playlists_leaves_both_and_settles():
    planned = engine.plan(
        [version("Dusk", arrival=7, ref="t1")],
        [whole("pl-a", ("t1", "Dusk", "")), whole("pl-b", ("t1", "Dusk", "")),
         whole("pl-c", ("t9", "Other", ""))],
    )
    assert [(one.playlist, one.take) for one in planned.takes] == [("pl-a", ("t1",)), ("pl-b", ("t1",))]
    assert planned.settles == (7,) and planned.writes


def test_a_playlist_not_read_whole_is_left_named_and_settles_nothing():
    left = engine.Read("pl-x", "Broken", engine.UNREADABLE, "the catalogue could not read it")
    planned = engine.plan([version("Dusk", ref="t1")], [whole("pl-a", ("t1", "Dusk", "")), left])
    assert [one.playlist for one in planned.takes] == ["pl-a"]
    assert planned.left == (left,) and planned.settles == ()
    items = engine.payload(planned, lambda _identity: "d")["items"]
    assert {"id": "pl-x", "kind": "playlist", "name": "Broken", "action": engine.LEFT,
            "state": engine.UNREADABLE, "why": "the catalogue could not read it"} in items


def test_a_track_taken_off_before_for_the_dislike_is_left_as_put_back():
    planned = engine.plan(
        [version("Dusk", ref="t1")], [whole("pl-a", ("t1", "Dusk", ""))],
        removed_before=lambda arrival: {"pl-a": ("t1",)},
    )
    (step,) = planned.steps
    assert step.action == engine.LEFT and step.why == engine.PUT_BACK and not planned.takes


def test_the_digest_moves_with_what_is_taken():
    one = engine.plan([version("Dusk", ref="t1")], [whole("pl-a", ("t1", "Dusk", ""))])
    two = engine.plan([version("Dusk", ref="t1")], [whole("pl-b", ("t1", "Dusk", ""))])
    assert one.identity() != two.identity()


def test_the_identity_a_version_is_matched_by_comes_from_its_download_report():
    row = account_playlists.Row(
        position=1, state="owned",
        wanted=match.Wanted(artist="Probe", title="Dusk", ref="t1", isrc="ISRC1"),
        paths=("Music/dusk.flac",),
    )
    found = [removed.Downloaded(account="pl-a", name="A", pass_name="p", job_id="j", rows=(row,))]
    recorded = [
        store.OffAccount(1, "11", "Probe", "Dusk", "Music/dusk.flac", "s"),
        store.OffAccount(2, "12", "Probe", "Dawn", "Music/dawn.flac", "s"),
    ]
    first, second = engine.versions(recorded, found)
    assert (first.wanted.ref, first.wanted.isrc) == ("t1", "ISRC1")
    assert (second.wanted.ref, second.wanted.title) == ("", "Dawn")


# ── The client's voucher ─────────────────────────────────────────────────────


def test_a_dislike_reservation_vouches_a_removal_alone_and_only_while_it_stands(installed):
    store_ = _mine(installed, "x")
    store_.members["theirs"] = ["a", "b"]
    assert _refused(installed, store_, "theirs", ("a",)).detail["problem"] == "not-product-made"
    ledger.reserve_dislike_removal(installed, 3, "theirs", ("a",))
    remote = _adapter(installed, store_)
    with pytest.raises(CratekitError) as order:
        remote.order_tracks("theirs", ("b", "a"))
    assert order.value.cause.detail["problem"] == "not-product-made"
    assert _refused(installed, store_, "theirs", ("a", "b")).detail["problem"] == "not-product-made"
    assert _refused(installed, store_, "theirs", ("b",)).detail["problem"] == "not-product-made"
    assert remote.remove_tracks("theirs", ("a",)) == ("a",)
    assert store_.members["theirs"] == ["b"]
    ledger.record_dislike_removal(installed, 3, "theirs", ("a",))
    assert ledger.dislike_removed(installed, 3) == {"theirs": ("a",)}
    store_.members["theirs"] = ["a", "b"]
    assert _refused(installed, store_, "theirs", ("a",)).detail["problem"] == "not-product-made"


def test_a_reservation_a_stopped_run_left_is_released_and_a_settlement_clears_its_own(installed):
    ledger.reserve_dislike_removal(installed, 3, "theirs", ("a",))
    ledger.reserve_dislike_removal(installed, 4, "other", ("c",))
    assert ledger.release_dislike_reservations(installed) == 2
    assert not ledger.dislike_reserved(installed, "theirs", ("a",))
    ledger.reserve_dislike_removal(installed, 5, "theirs", ("a",))
    ledger.settle_dislikes(installed, [5])
    assert not ledger.dislike_reserved(installed, "theirs", ("a",))
    assert ledger.release_dislike_reservations(installed) == 0


@pytest.mark.parametrize("broken", [[], {"9": 3}])
def test_a_dislikes_map_that_is_not_one_refuses_rather_than_reads_empty(installed, broken):
    import json

    ledger.settle_dislikes(installed, [4])
    path = ledger.config.state_path("outbound_writes", installed)
    document = json.loads(path.read_text(encoding="utf-8"))
    assert document["dislikes"]["4"]["settled"] is True
    document["dislikes"] = broken
    path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(CratekitError) as refused:
        ledger.settled_dislikes(installed)
    assert refused.value.cause.reason == "outbound-ledger-unusable"
    assert "dislikes must be a map" in refused.value.cause.message


def test_a_reservation_vouches_for_no_removal_naming_no_track(installed):
    ledger.reserve_dislike_removal(installed, 3, "theirs", ("a",))
    assert ledger.dislike_reserved(installed, "theirs", ("a",))
    assert not ledger.dislike_reserved(installed, "theirs", ())


# ── The verb, against the fakes ──────────────────────────────────────────────


class Scene:
    """The account as both fakes hold it, the synced cursor, and one recorded dislike."""

    def __init__(self, cfg, monkeypatch) -> None:
        self.cfg = cfg
        self.catalogue = FakeCatalogue(hearts=[Listed("t1", "Dusk")])
        self.account = FakeAccount(hearts={"t1"})
        monkeypatch.setattr(catalogue, "resolve", catalogue_factory(self.catalogue))
        monkeypatch.setattr(outbound_account, "resolve", account_factory(self.account))

    def lists(
        self, playlist_id: str, *tracks: Listed, readable: bool = True, updated: str | None = None
    ) -> None:
        if readable:
            self.catalogue.playlists[playlist_id] = FakePagedPlaylist(list(tracks), declared=len(tracks))
        self.catalogue.account.append(
            AccountPlaylist(
                playlist_id=playlist_id, name=f"name {playlist_id}", tracks=len(tracks) or 3,
                updated=updated,
            )
        )
        self.account.playlists[playlist_id] = [one.id for one in tracks]

    def synced(self, *playlist_ids: str) -> None:
        WatermarkStore(self.cfg).record_swept(
            playlists.SOURCE_ID, list(playlist_ids), library_id=self.cfg.library.volume_id
        )

    def disliked(self, title: str, *, arrival_of: str = "11") -> None:
        answer = answers.Answer(
            phone="phone-a", answer_id=f"a{arrival_of}", content_id=arrival_of, artist="Probe",
            title=title, location=f"/Music/{title}.flac", kind=answers.Kind.DISLIKE, value="",
            phone_time="2026-12-01T10:00:00.000000Z",
        )
        with store.open_store(self.cfg) as held:
            store.record(held, [answer], now="2026-12-01T10:00:01Z")
            (recorded,) = store.history(held)
            store.settle_pass(held, applied=[store.OffAccount(
                recorded.arrival, arrival_of, "Probe", title, f"/Music/{title}.flac", "s1",
            )], settled=[], now="2026-12-01T10:00:02Z")


def _decide(out: dict, answer: str) -> tuple[int, dict]:
    detail = out["cause"]["detail"]
    assert detail["gate"] == unlist_cli.CONFIRM_GATE and detail["explicit"] is True
    code, said = drive(["run", "decide", out["run_id"], unlist_cli.CONFIRM_GATE, answer,
                        "--actor", "a-person"])
    assert code == int(ExitCode.OK), said
    return drive(["--run", out["run_id"], *VERB])


@pytest.fixture
def scene(installed, monkeypatch) -> Scene:
    return Scene(installed, monkeypatch)


def test_a_disliked_version_leaves_both_synced_playlists_and_nothing_else(scene):
    scene.lists("pl-a", Listed("t1", "Dusk"), Listed("t2", "Dawn"))
    scene.lists("pl-b", Listed("t1", "Dusk"))
    scene.lists("pl-mine", Listed("t1", "Dusk"))
    scene.synced("pl-a", "pl-b")
    scene.disliked("Dusk")
    code, out = drive(VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), out
    code, out = _decide(out, "apply")
    assert code == int(ExitCode.OK), out
    assert scene.account.playlists == {"pl-a": ["t2"], "pl-b": [], "pl-mine": ["t1"]}
    assert scene.account.taken == [("pl-a", ("t1",)), ("pl-b", ("t1",))]
    assert scene.account.hearts == {"t1"} and scene.catalogue.heart_listings == 0
    applied = out["data"]["totals"]["applied"]
    assert applied == {"taken": {"pl-a": ["t1"], "pl-b": ["t1"]}, "settled": [1]}
    assert ledger.dislike_removed(scene.cfg, 1) == {"pl-a": ("t1",), "pl-b": ("t1",)}
    asked = len(scene.catalogue.playlists_asked_for)
    code, out = drive(VERB)
    assert code == int(ExitCode.OK) and out["data"]["totals"]["queued"] == 0, out
    assert len(scene.catalogue.playlists_asked_for) == asked
    assert scene.account.taken == [("pl-a", ("t1",)), ("pl-b", ("t1",))]


def test_an_unreadable_playlist_is_left_named_and_the_version_asked_again(scene):
    scene.lists("pl-a", Listed("t1", "Dusk"))
    scene.lists("pl-x", Listed("t1", "Dusk"), readable=False)
    scene.synced("pl-a", "pl-x")
    scene.disliked("Dusk")
    code, out = _decide(drive(VERB)[1], "apply")
    assert code == int(ExitCode.OK), out
    left = [one for one in out["data"]["items"] if one["kind"] == "playlist"]
    assert [(one["id"], one["state"]) for one in left] == [("pl-x", engine.UNREADABLE)]
    assert scene.account.taken == [("pl-a", ("t1",))]
    assert scene.account.playlists["pl-x"] == ["t1"]
    assert ledger.settled_dislikes(scene.cfg) == frozenset()
    scene.account.playlists["pl-a"] = ["t1"]
    scene.catalogue.playlists["pl-a"] = FakePagedPlaylist([Listed("t1", "Dusk")], declared=1)
    code, out = drive(VERB)
    assert code == int(ExitCode.OK) and out["data"]["totals"]["writes"] is False, out
    (step,) = [one for one in out["data"]["items"] if one["kind"] == "track"]
    assert step["action"] == engine.LEFT and step["why"] == engine.PUT_BACK
    assert scene.account.taken == [("pl-a", ("t1",))]


def test_a_plan_that_moved_before_the_answer_is_refused_and_takes_nothing(scene):
    scene.lists("pl-a", Listed("t1", "Dusk"))
    scene.lists("pl-b", Listed("t9", "Other"))
    scene.synced("pl-a", "pl-b")
    scene.disliked("Dusk")
    code, out = drive(VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), out
    scene.catalogue.playlists["pl-b"] = FakePagedPlaylist([Listed("t1", "Dusk")], declared=1)
    code, out = _decide(out, "apply")
    assert code != int(ExitCode.OK), out
    assert scene.account.taken == [] and ledger.dislike_removed(scene.cfg, 1) == {}


def test_a_dislike_on_no_synced_playlist_settles_with_nothing_taken(scene):
    scene.lists("pl-a", Listed("t9", "Other"))
    scene.synced("pl-a")
    scene.disliked("Dusk")
    code, out = _decide(drive(VERB)[1], "apply")
    assert code == int(ExitCode.OK), out
    assert scene.account.taken == [] and ledger.settled_dislikes(scene.cfg) == frozenset({1})


def test_an_abort_writes_nothing(scene):
    scene.lists("pl-a", Listed("t1", "Dusk"))
    scene.synced("pl-a")
    scene.disliked("Dusk")
    code, out = _decide(drive(VERB)[1], "abort")
    assert code == int(ExitCode.OK), out
    assert scene.account.taken == [] and ledger.settled_dislikes(scene.cfg) == frozenset()


# ── The reads, each one not whole left ───────────────────────────────────────


def _catalogue_with(playlist: list, *, declared: int | None, counted: int) -> FakeCatalogue:
    fake = FakeCatalogue()
    fake.playlists["pl-a"] = FakePagedPlaylist(playlist, declared=declared)
    fake.account.append(AccountPlaylist(playlist_id="pl-a", name="A", tracks=counted))
    return fake


def _read(fake: FakeCatalogue, playlist: str = "pl-a") -> engine.Read:
    listed = removed.account_listing(fake)
    return engine.read(fake, playlist, listed)


def test_a_read_short_of_its_count_empty_against_its_count_or_unlisted_is_left():
    assert _read(_catalogue_with([Listed("t1", "Dusk")], declared=2, counted=2)).state == engine.SHORT
    assert _read(_catalogue_with([], declared=0, counted=3)).state == engine.EMPTY
    assert _read(_catalogue_with([], declared=0, counted=0)).state == engine.READ
    assert _read(_catalogue_with([], declared=0, counted=0), "pl-gone").state == engine.UNLISTED
    held = _read(_catalogue_with([Listed("t1", "Dusk", code="ISRC1")], declared=1, counted=1))
    assert held.whole and held.tracks["t1"].isrc == "ISRC1"


# ── The apply ────────────────────────────────────────────────────────────────


class _Says:
    """An account whose removal says ``said``, or raises."""

    def __init__(self, said=(), *, fails: bool = False) -> None:
        self.said, self.fails, self.asked = tuple(said), fails, []

    def remove_tracks(self, playlist_id, remote_ids):
        self.asked.append((playlist_id, tuple(remote_ids)))
        if self.fails:
            raise RuntimeError("the call was cut")
        return self.said


def _two() -> engine.Plan:
    return engine.plan(
        [version("Dusk", arrival=2, ref="t1")],
        [whole("pl-a", ("t1", "Dusk", "")), whole("pl-b", ("t1", "Dusk", ""))],
    )


def test_an_answer_not_saying_a_track_is_off_refuses_and_settles_nothing(installed):
    done = engine.Unlisted()
    with pytest.raises(CratekitError) as refused:
        engine.apply(installed, _Says(), _two(), done)
    assert refused.value.cause.detail["unsaid"] == ["t1"]
    assert done.taken == {} and ledger.settled_dislikes(installed) == frozenset()
    assert not ledger.dislike_reserved(installed, "pl-a", ("t1",))


def test_a_call_that_raises_releases_its_reservation_and_settles_nothing(installed):
    with pytest.raises(RuntimeError):
        engine.apply(installed, _Says(fails=True), _two(), engine.Unlisted())
    assert not ledger.dislike_reserved(installed, "pl-a", ("t1",))
    assert ledger.settled_dislikes(installed) == frozenset()
    assert ledger.dislike_removed(installed, 2) == {}


def test_a_failure_on_the_second_playlist_keeps_the_first_settled_once_and_the_version_waiting(installed):
    class Second(_Says):
        def remove_tracks(self, playlist_id, remote_ids):
            if playlist_id == "pl-b":
                raise RuntimeError("the call was cut")
            return super().remove_tracks(playlist_id, remote_ids)

    done = engine.Unlisted()
    with pytest.raises(RuntimeError):
        engine.apply(installed, Second(said=("t1",)), _two(), done)
    assert done.taken == {"pl-a": ["t1"]}
    assert ledger.dislike_removed(installed, 2) == {"pl-a": ("t1",)}
    assert ledger.settled_dislikes(installed) == frozenset()


# ── The verb through the real client, its voucher and all ────────────────────


def test_the_verb_through_the_real_client_takes_off_only_what_its_reservation_names(scene, monkeypatch):
    from tests.test_prune import _Store

    held = _Store()
    held.members.update({"pl-a": ["t1", "t2"], "pl-b": ["t1"]})
    monkeypatch.setattr(outbound_account, "resolve", lambda cfg: _adapter(cfg, held))
    scene.lists("pl-a", Listed("t1", "Dusk"), Listed("t2", "Dawn"))
    scene.lists("pl-b", Listed("t1", "Dusk"))
    scene.synced("pl-a", "pl-b")
    scene.disliked("Dusk")
    ledger.reserve_dislike_removal(scene.cfg, 99, "pl-a", ("t2",))
    code, out = _decide(drive(VERB)[1], "apply")
    assert code == int(ExitCode.OK), out
    assert held.members == {"pl-a": ["t2"], "pl-b": []}
    assert not ledger.dislike_reserved(scene.cfg, "pl-a", ("t2",))
    assert ledger.settled_dislikes(scene.cfg) == frozenset({1})


# ── The held reads (U1037) ───────────────────────────────────────────────────

NOW = datetime(2026, 12, 1, 20, 0, tzinfo=timezone.utc)
#: A last updated stamp long settled before every run here.
STAMP = "2026-11-20T09:15:00+00:00"


@pytest.fixture
def held(scene, monkeypatch):
    """Four synced playlists the account lists with a count and a settled stamp, one dislike,
    and the clock both stores read pinned."""
    clock = {"now": NOW}
    monkeypatch.setattr(unavailable, "now", lambda: clock["now"])
    scene.clock = clock
    scene.lists("pl-a", Listed("t1", "Dusk"), Listed("t2", "Dawn"), updated=STAMP)
    for one in ("pl-b", "pl-c", "pl-d"):
        scene.lists(one, Listed(f"{one}-1", "Other"), updated=STAMP)
    scene.synced("pl-a", "pl-b", "pl-c", "pl-d")
    scene.disliked("Dusk")
    return scene


def _planned(scene) -> dict:
    code, out = drive(VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), out
    return out


def _asked(scene) -> Counter:
    return Counter(scene.catalogue.playlists_asked_for)


def _relisted(scene, playlist_id: str, **moved) -> None:
    scene.catalogue.account[:] = [
        AccountPlaylist(one.playlist_id, one.name, moved.get("tracks", one.tracks),
                        moved.get("updated", one.updated))
        if one.playlist_id == playlist_id else one
        for one in scene.catalogue.account
    ]


def test_a_held_unchanged_playlist_costs_no_call_and_the_plan_is_the_same(held):
    first = _planned(held)
    assert first["cause"]["detail"]["shown"]["reads"] == {"held": 0, "read": 4, "calls": 0}
    second = _planned(held)
    assert _asked(held) == Counter({"pl-a": 1, "pl-b": 1, "pl-c": 1, "pl-d": 1})
    assert second["cause"]["detail"]["shown"]["reads"] == {"held": 4, "read": 0, "calls": 0}
    assert second["cause"]["detail"]["shown"]["digest"] == first["cause"]["detail"]["shown"]["digest"]
    code, out = _decide(second, "apply")
    assert code == int(ExitCode.OK), out
    assert held.account.taken == [("pl-a", ("t1",))]
    assert ledger.settled_dislikes(held.cfg) == frozenset({1})


@pytest.mark.parametrize("moved", [{"updated": "2026-11-30T09:15:00+00:00"}, {"tracks": 2}])
def test_a_playlist_whose_stamp_or_count_moved_is_read_again_and_only_it(held, moved):
    _planned(held)
    _relisted(held, "pl-b", **moved)
    out = _planned(held)
    assert _asked(held) == Counter({"pl-a": 1, "pl-b": 2, "pl-c": 1, "pl-d": 1})
    assert out["cause"]["detail"]["shown"]["reads"]["held"] == 3


def test_a_held_read_past_six_hours_with_its_mark_unchanged_costs_no_call_until_a_week(held):
    _planned(held)
    held.clock["now"] = NOW + removed_kept.HELD_FOR + timedelta(hours=1)
    assert _planned(held)["cause"]["detail"]["shown"]["reads"]["held"] == 4
    held.clock["now"] = NOW + removed_kept.MARKED_FOR
    assert _planned(held)["cause"]["detail"]["shown"]["reads"]["held"] == 0
    assert set(_asked(held).values()) == {2}


def test_a_playlist_not_read_whole_now_drops_its_held_read_and_settles_nothing(held):
    _planned(held)
    _relisted(held, "pl-c", updated="2026-11-30T09:15:00+00:00")
    held.catalogue.playlists["pl-c"] = FakePagedPlaylist([Listed("x", "Other")], declared=2)
    out = _planned(held)
    assert out["cause"]["detail"]["shown"]["left alone"] == {"name pl-c": "listed 1 of the 2 tracks it declares"}
    _relisted(held, "pl-c", updated=STAMP)
    _planned(held)
    assert _asked(held)["pl-c"] == 3


def test_a_run_stopped_at_its_ceiling_and_continued_reads_no_playlist_twice(held, monkeypatch):
    reader = held.catalogue.playlist_for
    ceiling = {"left": 2}

    def playlist_for(reference: str):
        if ceiling["left"] == 0:
            said = "this command made its ceiling of provider calls"
            raise jobs.Parked(refuse(provider_gate.CEILING, said).cause)
        ceiling["left"] -= 1
        return reader(reference)

    monkeypatch.setattr(held.catalogue, "playlist_for", playlist_for)
    code, out = drive(VERB)
    assert code == int(ExitCode.REFUSED_BY_POLICY), out
    assert out["cause"]["reason"] == provider_gate.CEILING
    assert "2 synced playlist(s) read whole on this run are held" in out["cause"]["message"]
    assert out["cause"]["detail"]["kept"] == 2
    ceiling["left"] = -1
    out = _planned(held)
    assert set(_asked(held).values()) == {1} and len(_asked(held)) == 4
    assert out["cause"]["detail"]["shown"]["reads"] == {"held": 2, "read": 2, "calls": 0}


def test_the_report_carries_the_calls_the_command_spent(held, monkeypatch):
    monkeypatch.setattr(provider_gate, "command_spent", lambda: 9)
    assert _planned(held)["cause"]["detail"]["shown"]["reads"] == {"held": 0, "read": 4, "calls": 9}


def test_the_playlists_a_waiting_version_was_downloaded_from_are_read_first():
    def report(account: str, path: str) -> removed.Downloaded:
        row = account_playlists.Row(
            position=1, state="owned", wanted=match.Wanted(artist="Probe", title="X"),
            paths=(path,),
        )
        return removed.Downloaded(account=account, name="", pass_name="p", job_id="j", rows=(row,))

    found = [report("pl-a", "Music/other.flac"), report("pl-c", "Music/dusk.flac"),
             report("pl-x", "Music/dusk.flac")]
    waiting = [store.OffAccount(1, "11", "Probe", "Dusk", "Music/dusk.flac", "s")]
    assert engine.ordered(waiting, found, ["pl-a", "pl-b", "pl-c"]) == ("pl-c", "pl-a", "pl-b")


def test_a_read_sync_removed_held_answers_unlist_for_no_call_and_an_older_one_is_read(
    installed, monkeypatch
):
    monkeypatch.setattr(unavailable, "now", lambda: NOW)
    fake = FakeCatalogue()
    fake.playlists["pl-a"] = FakePagedPlaylist(
        [Listed("t1", "Dusk (Club Mix)", code="isrc1"), Listed("t2", "Dawn")], declared=2
    )
    fake.account.append(AccountPlaylist("pl-a", "A", 2, STAMP))
    listed = removed.account_listing(fake)
    kept = removed_kept.SyncedReads(installed)
    (made,) = removed.read_account(fake, ["pl-a"], listed=listed, kept=kept).values()
    kept.flush()

    again = engine.read(fake, "pl-a", listed, kept=removed_kept.SyncedReads(installed))
    fresh = engine.read(fake, "pl-a", listed)
    assert fake.playlists_asked_for == ["pl-a", "pl-a"]
    assert again.held and again.whole and not fresh.held
    assert set(again.tracks) == set(made.tracks) == {"t1", "t2"}
    for title in ("Dusk (Club Mix)", "Dusk"):
        version = engine.Version(1, "Probe", title, match.Wanted(artist="Probe", title=title))
        assert engine.matched(version, again.tracks) == engine.matched(version, fresh.tracks)
    coded = engine.Version(1, "Probe", "x", match.Wanted(artist="P", title="x", isrc="ISRC1"))
    assert engine.matched(coded, again.tracks) == (("t1",), "")

    # A read held before its tracks were: sync removed still uses it, unlist reads again.
    path = config.state_path(removed_kept.STATE_KEY, installed)
    document = json.loads(path.read_text())
    del document["reads"]["pl-a"]["tracks"]
    path.write_text(json.dumps(document))
    older = removed_kept.SyncedReads(installed)
    assert older.get("pl-a", listed["pl-a"]) is not None
    assert not engine.read(fake, "pl-a", listed, kept=older).held


def test_a_day_later_one_changed_playlist_is_read_and_the_rest_stay_held_past_its_write(held):
    _planned(held)
    held.clock["now"] = NOW + timedelta(days=1)
    _relisted(held, "pl-b", updated="2026-11-30T09:15:00+00:00")
    assert _planned(held)["cause"]["detail"]["shown"]["reads"]["held"] == 3
    held.clock["now"] = NOW + timedelta(days=1, minutes=5)
    assert _planned(held)["cause"]["detail"]["shown"]["reads"] == {"held": 4, "read": 0, "calls": 0}


def test_a_held_read_another_reader_made_is_read_again(held):
    _planned(held)
    path = config.state_path(removed_kept.STATE_KEY, held.cfg)
    document = json.loads(path.read_text())
    document["reads"]["pl-c"]["reader"] = removed_kept.READER + 1
    path.write_text(json.dumps(document))
    assert _planned(held)["cause"]["detail"]["shown"]["reads"]["held"] == 3
    assert _asked(held)["pl-c"] == 2


def test_a_store_that_cannot_be_written_is_said_on_the_gate_screen(held):
    config.state_path(removed_kept.STATE_KEY, held.cfg).mkdir(parents=True)
    out = _planned(held)
    said = out["cause"]["detail"]["shown"]["reads not held"]
    assert any("could not be held" in one for one in said), said
    assert _planned(held)["cause"]["detail"]["shown"]["reads"]["held"] == 0


# ── U1038: a removed version found by its download identity, past a retired playlist ──

HEADED = "03A - 120 - 120 BPM Basic Drum Beat Metronome"


def _bare(title: str) -> str:
    from cratekit.core import naming  # noqa: PLC0415

    return naming.strip_heads(title, template=naming.NameTemplate.lossy_if_marked(""))


def _filed(title: str, *, content_id: str = "11") -> store.OffAccount:
    """A version where the landing filed it, under the title the landing headed."""
    return store.OffAccount(1, content_id, "Probe", title, f"Filed/{title}.flac", "s")


def test_a_headed_version_the_report_names_in_the_download_folder_is_found_by_the_landed_id():
    row = account_playlists.Row(
        position=1, state="owned",
        wanted=match.Wanted(artist="Probe", title="Metronome", ref="t1", isrc="ISRC1"),
        paths=("Downloads/metronome.flac",),
    )
    found = [removed.Downloaded(account="pl-a", name="A", pass_name="p", job_id="j", rows=(row,))]
    (by_row,) = engine.versions([_filed(HEADED)], found, landed={"11": "t1"}, bare=_bare)
    assert (by_row.wanted.ref, by_row.wanted.isrc) == ("t1", "ISRC1")
    (by_id,) = engine.versions([_filed(HEADED)], (), landed={"11": "t9"}, bare=_bare)
    assert (by_id.wanted.ref, by_id.wanted.title) == ("t9", "120 BPM Basic Drum Beat Metronome")
    planned = engine.plan([by_row], [whole("pl-a", ("t1", "Metronome Click", ""))])
    assert [(one.playlist, one.take) for one in planned.takes] == [("pl-a", ("t1",))]
    # ANOTHER ROW'S ID IS NEVER TAKEN for it.
    (other,) = engine.versions([_filed(HEADED)], found, landed={"12": "t1"}, bare=_bare)
    assert other.wanted.ref == "" and not engine.plan(
        [other], [whole("pl-a", ("t1", "Metronome Click", ""))]
    ).takes


def test_a_headed_version_no_report_or_landing_names_is_matched_with_its_head_read_off():
    (one,) = engine.versions([_filed(HEADED)], (), bare=_bare)
    assert one.title == HEADED and one.wanted.title == "120 BPM Basic Drum Beat Metronome"
    planned = engine.plan([one], [whole("pl-a", ("t1", "120 BPM Basic Drum Beat Metronome", ""))])
    assert [one.take for one in planned.takes] == [("t1",)]
    (kept,) = engine.versions([_filed(HEADED)], ())
    assert kept.wanted.title == HEADED


def test_an_unlisted_playlist_is_named_and_blocks_no_settle_and_an_unreadable_one_still_does():
    gone = engine.Read("pl-gone", "Retired", engine.UNLISTED, "the account no longer lists it")
    planned = engine.plan([version("Dusk", ref="t1")], [whole("pl-a", ("t1", "Dusk", "")), gone])
    assert planned.left == (gone,) and planned.settles == (1,) and planned.writes
    assert "settles" not in engine.shown(planned) and "Retired" in engine.shown(planned)["left alone"]
    alone = engine.plan([version("Dusk", ref="t1")], [gone])
    assert alone.settles == (1,) and alone.writes and not alone.takes
    broken = engine.Read("pl-x", "Broken", engine.UNREADABLE, "could not read it")
    for state in (engine.UNREADABLE, engine.SHORT, engine.EMPTY):
        held = engine.plan([version("Dusk", ref="t1")], [gone, engine.Read("pl-x", "B", state)])
        assert held.settles == (), state
    assert "settles" in engine.shown(engine.plan([version("Dusk")], [gone, broken]))


def test_the_verb_takes_a_headed_version_off_by_its_landed_id_past_a_retired_playlist(
    scene, monkeypatch
):
    from cratekit.organize import account_mirror  # noqa: PLC0415

    monkeypatch.setattr(account_mirror, "landed_tracks", lambda cfg: {"11": "t1"})
    scene.lists("pl-a", Listed("t1", "Metronome Click"), Listed("t2", "Dawn"))
    scene.synced("pl-a", "pl-retired")
    scene.disliked(HEADED)
    code, out = drive(VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), out
    code, out = _decide(out, "apply")
    assert code == int(ExitCode.OK), out
    assert scene.account.playlists["pl-a"] == ["t2"]
    assert out["data"]["totals"]["applied"] == {"taken": {"pl-a": ["t1"]}, "settled": [1]}


def test_the_verb_matches_a_headed_version_nothing_names_by_its_title_head_off(scene):
    scene.lists("pl-a", Listed("t1", "120 BPM Basic Drum Beat Metronome"), Listed("t2", "Dawn"))
    scene.synced("pl-a")
    scene.disliked(HEADED)
    code, out = drive(VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), out
    code, out = _decide(out, "apply")
    assert code == int(ExitCode.OK), out
    assert scene.account.playlists["pl-a"] == ["t2"]
    assert out["data"]["totals"]["applied"]["settled"] == [1]


def test_a_playlist_served_stale_is_left_with_its_retry_and_nothing_settles(scene):
    """R-2939."""
    scene.lists("pl-a", Listed("t1", "Dusk"))
    rows = [Listed(f"x{one}", f"Other {one}") for one in range(58)]
    scene.lists("pl-x", *rows)
    scene.catalogue.playlists["pl-x"] = StalePlaylist(rows)
    scene.synced("pl-a", "pl-x")
    scene.disliked("Dusk")
    code, out = _decide(drive(VERB)[1], "apply")
    assert code == int(ExitCode.OK), out
    (left,) = [one for one in out["data"]["items"] if one["kind"] == "playlist"]
    assert (left["id"], left["state"]) == ("pl-x", engine.UNREADABLE)
    assert "served 8" in left["why"] and "run crate swipe unlist again" in left["why"]
    assert scene.account.taken == [("pl-a", ("t1",))]
    assert ledger.settled_dislikes(scene.cfg) == frozenset()
