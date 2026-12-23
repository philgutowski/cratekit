"""U1115: a paired playlist sync that does not fit in one hour keeps what it read.

A pair's account playlist read whole is held in the store ``sync removed``
keeps, and taken while the account lists it with the same count and stamp, so
a quiet pair costs no read; a stop on the call ceiling or the hour plans and
gates the pairs read whole and leaves the rest out, named, for the next run.
Every catalogue read goes through a real provider gate, so ``--calls`` and the
hour's budget stop the plan as they stop a live one. D1 applies.
"""

from __future__ import annotations

import json
import zlib
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from cratekit.core import config, provider_gate
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import cli as intake_cli
from cratekit.label import catalogue
from cratekit.label.catalogue import AccountPlaylist
from cratekit.sync import (
    pair_calls,
    pair_cli,
    pair_held,
    pair_screen,
    removed_kept,
    unavailable,
)
from tests._sync_builders import exited
from tests.cli_drive import drive
from tests.label_fakes import catalogue_factory
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import VERB, _codes, sync
from tests.test_sync_pair_discover import LiveCatalogue, LivePlaylist, World
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414

BLOCKED = int(ExitCode.REFUSED_BY_POLICY)

#: R-2942. Hours after which a changed pair is read with no question about its last
#: write, so a budget counted in reads holds the pairs' own reads alone.
PAST_DOUBT = 7.0


class Answer:
    """What the transport answers, as the gate reads its status off it."""

    status_code = 200


class Gated:
    """A real provider gate every catalogue read is sent through, counting what it let pass."""

    def __init__(self) -> None:
        self.gate = provider_gate.Gate(
            provider_gate.GateSettings(min_interval_s=0.0), sleep=lambda seconds: None
        )
        self.calls = 0

    def call(self, read):
        found = []

        def send():
            self.calls += 1
            found.append(read())
            return Answer()

        self.gate.call(send)
        return found[0]

    def hour(self, more: int) -> None:
        """The hour's budget set so ``more`` reads pass from here, and no reserve kept."""
        self.gate.settings = provider_gate.GateSettings(
            min_interval_s=0.0, calls_per_hour=self.calls + more, reserve_share=0.0
        )


class GatedPlaylist(LivePlaylist):
    def __init__(self, world, playlist_id: str) -> None:
        super().__init__(world, playlist_id)
        # R-2783. A count beyond what it serves is a shortfall the reader withholds.
        self.num_tracks = len(world.account.playlists.get(playlist_id, [])) + world.withheld.get(
            playlist_id, 0
        )

    def tracks(self, limit=None, offset=0):
        return self.world.gated.call(lambda: LivePlaylist.tracks(self, limit, offset))


class StampedCatalogue(LiveCatalogue):
    """The account's listing with each playlist's count and a stamp that moves with its tracks."""

    def account_playlists(self):
        def listed():
            self.account_listings += 1
            return tuple(
                AccountPlaylist(
                    playlist_id=pid,
                    name=name,
                    tracks=len(self.world.account.playlists.get(pid, [])),
                    updated=self.world.stamp(pid),
                )
                for pid, name in self.world.account.titles.items()
            )

        return self.world.gated.call(listed)

    def playlist_for(self, reference: str):
        def opened():
            self.playlists_asked_for.append(reference)
            if reference not in self.world.account.titles:
                raise LookupError(f"no catalogue playlist for {reference!r}")
            return GatedPlaylist(self.world, reference)

        return self.world.gated.call(opened)


class Stamped(World):
    """The discovery suite's world, its listing stamped and every catalogue read gated."""

    def __init__(self, cfg, monkeypatch) -> None:
        super().__init__(cfg, monkeypatch)
        self.gated = Gated()
        self.catalogue = StampedCatalogue(self)
        monkeypatch.setattr(catalogue, "resolve", catalogue_factory(self.catalogue))
        self.base = datetime.now(UTC)
        #: Playlists the account wrote a few minutes ago, whatever their tracks.
        self.recent: set[str] = set()

    def stamp(self, playlist_id: str) -> str:
        """An hour or more ago, moving whenever the playlist's tracks do; minutes ago when recent."""
        if playlist_id in self.recent:
            return (unavailable.now() - timedelta(minutes=5)).isoformat()
        members = ",".join(self.account.playlists.get(playlist_id, []))
        minutes = 60 + zlib.crc32(members.encode()) % 600
        return (self.base - timedelta(minutes=minutes)).isoformat()


@pytest.fixture
def stamped(cfg, gates_pass, db, monkeypatch) -> Stamped:
    return Stamped(cfg, monkeypatch)


@pytest.fixture
def later(monkeypatch):
    """Move this suite's clock on, so a sync made a moment ago reads as an hour old."""

    def move(hours: float = 1.0) -> None:
        moment = datetime.now(UTC) + timedelta(hours=hours)
        monkeypatch.setattr(unavailable, "now", lambda: moment)

    return move


def _made(world: Stamped, count: int) -> dict[str, str]:
    """``count`` GIG READY playlists made on the account and paired: rekordbox id to account id."""
    folder = world.folder("GIG READY")
    made = {
        world.playlist(f"Set {index}", str(index), under=folder): f"GIG READY Set {index}"
        for index in range(1, count + 1)
    }
    exited(sync())
    return {rekordbox: world.titled(title) for rekordbox, title in made.items()}


def _held_doc(cfg) -> dict:
    path = config.state_path(removed_kept.STATE_KEY, cfg)
    return json.loads(path.read_text())["reads"] if path.exists() else {}


def _asked(world: Stamped, run) -> tuple[list[str], object]:
    """The account playlists ``run`` opened, and what it answered."""
    before = len(world.catalogue.playlists_asked_for)
    answered = run()
    return world.catalogue.playlists_asked_for[before:], answered


def _shown(envelope) -> dict:
    return envelope["cause"]["detail"]["shown"]


# A pair read whole is held, and a quiet pair is not read again


def test_every_pair_unchanged_ends_no_op_in_a_handful_of_calls_and_reads_no_playlist(
    stamped, later, cfg
):
    made = _made(stamped, 3)
    later()
    asked, first = _asked(stamped, lambda: exited(sync()))
    assert first["outcome"] == "no_op"
    assert sorted(asked) == sorted(made.values())
    held = _held_doc(cfg)
    assert set(held) == set(made.values())
    assert all(entry[pair_held.PAIR_KEY]["reader"] == pair_held.PAIR_READER for entry in held.values())
    spent = stamped.gated.calls
    asked, again = _asked(stamped, lambda: exited(sync()))
    assert again["outcome"] == "no_op"
    assert asked == []
    # The account's listing alone.
    assert stamped.gated.calls - spent == 1
    assert pair_held.FROM_HELD in _codes(again)


def test_a_pair_changed_since_its_held_read_is_read_again_and_its_new_track_reaches_rekordbox(
    stamped, later, cfg
):
    made = _made(stamped, 3)
    later()
    exited(sync())
    (rekordbox, account), *_rest = made.items()
    stamped.account.playlists[account].append("t9")
    # The command that plans opens the changed playlist alone.
    asked, (code, _gate) = _asked(stamped, lambda: drive(VERB))
    assert code == int(ExitCode.DECISION_REQUIRED)
    assert asked == [account]
    envelope = exited(sync())
    assert envelope["data"]["totals"]["rekordbox_added"] == 1
    assert stamped.held(rekordbox)[-1] == "9"


def test_a_pair_written_in_the_last_half_hour_is_read_again(stamped, later):
    made = _made(stamped, 2)
    later()
    exited(sync())
    account = next(iter(made.values()))
    stamped.recent.add(account)
    asked, _envelope = _asked(stamped, lambda: exited(sync()))
    assert asked == [account]


def test_a_pair_synced_in_the_last_half_hour_is_read_again_whatever_is_held(stamped, later):
    made = _made(stamped, 2)
    later()
    exited(sync())
    # The making sync was a moment ago on the real clock: back to it.
    later(0)
    asked, _envelope = _asked(stamped, lambda: exited(sync()))
    assert sorted(asked) == sorted(made.values())


# A stop on the call ceiling or the hour


def test_a_ceiling_stop_after_half_the_pairs_gates_them_and_the_next_run_reads_only_the_rest(
    stamped, later, cfg
):
    made = _made(stamped, 4)
    later(PAST_DOUBT)
    for account in made.values():
        stamped.account.playlists[account].append("t9")
    # The listing, then three reads a pair: the third pair's open is refused.
    read, (code, envelope) = _asked(stamped, lambda: drive(["--calls", "7", *VERB]))
    assert code == int(ExitCode.DECISION_REQUIRED), envelope
    assert len(read) == 2
    shown = _shown(envelope)
    left = sorted(set(made.values()) - set(read))
    assert sorted(line.split(":")[0] for line in shown[pair_screen.LEFT_OUT_FACT]) == left
    calls = shown[pair_screen.CALLS_FACT]
    assert calls["left_out"] == 2
    # Each two track playlist: its open, one page and the unpaged read.
    assert calls["left_out_calls"] == 6
    planned = {pair["pair"] for pair in shown[pair_screen.PAIRS_FACT]}
    assert planned == set(read), shown[pair_screen.PAIRS_FACT]
    assert shown[pair_screen.STOPPED_FACT].startswith("the plan stopped at the call ceiling")
    # What the two pairs read whole is held; nothing of the pair stopped in.
    assert set(_held_doc(cfg)) == set(read)
    # Nothing answered: the next run reads only the two left out.
    asked, (code, again) = _asked(stamped, lambda: drive(VERB))
    assert code == int(ExitCode.DECISION_REQUIRED), again
    assert sorted(asked) == left
    assert pair_screen.LEFT_OUT_FACT not in _shown(again)
    final = exited(sync())
    assert final["data"]["totals"]["rekordbox_added"] == 4


def test_a_stop_mid_pair_keeps_nothing_of_that_pair(stamped, later, cfg):
    made = _made(stamped, 3)
    later(PAST_DOUBT)
    for account in made.values():
        stamped.account.playlists[account].append("t9")
    # The listing, one whole pair, then the second pair's open: its first page is refused.
    asked, (code, envelope) = _asked(stamped, lambda: drive(["--calls", "5", *VERB]))
    assert code == int(ExitCode.DECISION_REQUIRED), envelope
    first, second = asked
    assert set(_held_doc(cfg)) == {first}
    left = [line.split(":")[0] for line in _shown(envelope)[pair_screen.LEFT_OUT_FACT]]
    assert second in left


def test_a_miss_told_to_a_pair_stopped_part_way_is_not_asked_again(stamped, later, monkeypatch):
    """R-2665. A pair stopped in its lookups keeps no plan, but each miss it was told stands."""
    made = _made(stamped, 2)
    later()
    _first, second_rb = made
    for content_id in ("7", "8"):
        stamped.account.catalog.pop(content_id, None)
    stamped.rekordbox_add(second_rb, "7", "8")
    # Every lookup sent through the same gate as the reads, so the ceiling can fall between two.
    real = stamped.account.match_track
    monkeypatch.setattr(
        stamped.account,
        "match_track",
        lambda **asked: stamped.gated.call(lambda: real(**asked)),
    )

    def looked_up(run) -> tuple[list[str], tuple[int, dict]]:
        before = len(stamped.account.matches)
        answered = run()
        return [one["identity"] for one in stamped.account.matches[before:]], answered

    # The listing, three reads a pair, then the second pair's first lookup: its second is refused.
    asked, (code, envelope) = looked_up(lambda: drive(["--calls", "8", *VERB]))
    assert code == BLOCKED, envelope
    assert envelope["cause"]["reason"] == provider_gate.CEILING
    assert asked == ["7"]
    # The next plan asks only the row the stopped pair was not told about.
    asked, (code, again) = looked_up(lambda: drive(VERB))
    assert code == int(ExitCode.DECISION_REQUIRED), again
    assert asked == ["8"]


def test_the_hours_budget_reached_before_any_pair_is_read_whole_stops_as_before(
    stamped, later, cfg
):
    """Sitting 129's run: provider-budget, exit 42, nothing planned and nothing held."""
    _made(stamped, 3)
    later()
    stamped.gated.hour(2)
    code, envelope = drive(VERB)
    assert code == BLOCKED, envelope
    assert envelope["cause"]["reason"] == provider_gate.BUDGET
    assert "left out unread" not in envelope["cause"]["message"]
    assert "the plan stopped" not in envelope["cause"]["message"]
    assert _held_doc(cfg) == {}


def test_the_hours_budget_reached_after_two_pairs_plans_and_gates_them(stamped, later, cfg):
    """Sitting 129's run shape, now reaching its gate with the pairs it read whole."""
    made = _made(stamped, 4)
    later(PAST_DOUBT)
    for account in made.values():
        stamped.account.playlists[account].append("t9")
    stamped.gated.hour(7)
    code, envelope = drive(VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), envelope
    assert envelope["cause"]["detail"]["gate"] == pair_cli.REKORDBOX_GATE
    assert len(_shown(envelope)[pair_screen.LEFT_OUT_FACT]) == 2
    assert "the hour's call budget" in _shown(envelope)[pair_screen.STOPPED_FACT]
    assert len(_held_doc(cfg)) == 2


def test_a_stop_with_nothing_to_write_among_the_pairs_read_parks_again_not_no_op(
    stamped, later, cfg
):
    made = _made(stamped, 4)
    later()
    code, envelope = drive(["--calls", "7", *VERB])
    assert code == BLOCKED, envelope
    assert envelope["cause"]["reason"] == provider_gate.CEILING
    assert "left out unread" in envelope["cause"]["message"]
    assert len(_held_doc(cfg)) == 2
    asked, again = _asked(stamped, lambda: exited(sync()))
    assert again["outcome"] == "no_op"
    assert len(asked) == 2
    assert set(asked) <= set(made.values())



def test_a_stop_looking_for_new_playlists_with_no_pair_left_out_names_none_left_out():
    """R-2665. A discovery stop over pairs with nothing to write says no pair was left out unread.

    Driven on the plan directly: every marked pair read whole, then the
    ceiling while new playlists were looked for, so ``not_read`` is empty.
    """
    from cratekit.core.cause import refuse

    planned = pair_screen.Plan(
        pairs=(SimpleNamespace(), SimpleNamespace()),
        stopped=(
            "the plan stopped at the call ceiling after planning 2 pair(s) from reads "
            "made whole, and new playlists to pair were not all looked for"
        ),
    )
    planned.stop = refuse(provider_gate.CEILING, "the call ceiling was reached")
    cause = pair_cli._unread_stop(planned)
    assert cause.reason == provider_gate.CEILING
    assert cause.message == (
        f"the call ceiling was reached; {planned.stopped}, and none of the 2 pair(s) "
        "planned has anything to write"
    )
    assert "left out unread" not in cause.message
    assert cause.detail["left_out"] == []
    assert cause.detail["left_out_calls"] == 0


# The rules a held read is taken by


def _readable(order=("t1", "t2")) -> intake_cli.Readable:
    return intake_cli.Readable(
        tracks={ref: {"ref": ref, "artist": "A", "title": ref, "isrc": None} for ref in order},
        short=None,
        unread={},
        order=tuple(order),
        dates={order[0]: "2026-12-01T00:00:00+00:00"},
    )


def test_a_held_read_round_trips_and_a_damaged_one_reads_as_none():
    held = pair_held.stored(_readable())
    assert pair_held.readable_of(json.loads(json.dumps(held))) == _readable()
    for damaged in (
        {**held, "reader": pair_held.PAIR_READER + 1},
        {**held, "order": ["t1"]},
        {**held, "order": ["t1", "t1", "t2"]},
        {**held, "tracks": {"t1": held["tracks"]["t1"], "t2": {"ref": "t3"}}},
        {**held, "dates": {"t9": "2026-12-01"}},
        None,
    ):
        assert pair_held.readable_of(damaged) is None, damaged


def test_a_read_not_whole_is_not_held():
    whole = _readable()
    assert pair_held.stored(whole) is not None
    for partial in (
        intake_cli.Readable(whole.tracks, object(), {}, whole.order),
        intake_cli.Readable(whole.tracks, None, {"t3": object()}, (*whole.order, "t3")),
        intake_cli.Readable(whole.tracks, None, {}, whole.order, window="unpaged"),
    ):
        assert pair_held.stored(partial) is None


def _pair(**changed):
    return SimpleNamespace(
        **{"seen": None, "stop_seen": None, "synced": "", "left": None, **changed}
    )


def test_a_pair_is_read_fresh_when_anything_asks_for_it():
    target = SimpleNamespace(account_id="pl-1", new=False)
    reader = SimpleNamespace(first_stop=lambda account_id: None)
    now = datetime(2026, 12, 11, 20, tzinfo=UTC)
    assert pair_held.fresh_needed(reader, target, _pair(), now) == ""
    old = (now - timedelta(minutes=31)).isoformat()
    assert pair_held.fresh_needed(reader, target, _pair(synced=old), now) == ""
    for pair in (
        _pair(synced=(now - timedelta(minutes=29)).isoformat()),
        _pair(synced="not a moment"),
        _pair(seen=("t1",)),
        _pair(stop_seen=object()),
        _pair(left=("t1",)),
        None,
    ):
        assert pair_held.fresh_needed(reader, target, pair, now), pair
    stopped = SimpleNamespace(first_stop=lambda account_id: object())
    assert pair_held.fresh_needed(stopped, target, _pair(), now)
    assert pair_held.fresh_needed(reader, SimpleNamespace(account_id="", new=True), _pair(), now)


def test_a_held_read_whose_stamp_is_not_settled_now_is_not_taken(cfg, monkeypatch):
    """A held entry under a stamp minutes old, as a store from a skewed clock would hold."""
    now = datetime.now(UTC)
    stamp = (now - timedelta(minutes=5)).isoformat()
    shown = AccountPlaylist(playlist_id="pl-1", name="One", tracks=2, updated=stamp)
    path = config.state_path(removed_kept.STATE_KEY, cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "read_at": now.isoformat(),
        "reader": removed_kept.READER,
        "mark": {"tracks": 2, "updated": stamp},
        "refs": ["t1", "t2"],
        "isrcs": [],
        "recordings": [],
        pair_held.PAIR_KEY: pair_held.stored(_readable()),
    }
    path.write_text(json.dumps({"version": removed_kept.VERSION, "reads": {"pl-1": entry}}))
    reads = pair_held.PairReads(cfg)
    assert reads.take("pl-1", shown) is None
    settled = (now - timedelta(minutes=31)).isoformat()
    entry["mark"]["updated"] = settled
    path.write_text(json.dumps({"version": removed_kept.VERSION, "reads": {"pl-1": entry}}))
    shown = AccountPlaylist(playlist_id="pl-1", name="One", tracks=2, updated=settled)
    assert pair_held.PairReads(cfg).take("pl-1", shown) == _readable()
    assert pair_held.PairReads(cfg).take("pl-1", shown, fresh="synced lately") is None


def test_a_pair_read_is_held_for_sync_removed_too(stamped, later, cfg):
    made = _made(stamped, 1)
    later()
    exited(sync())
    account = next(iter(made.values()))
    shown = next(
        one for one in stamped.catalogue.account_playlists() if one.playlist_id == account
    )
    listing = removed_kept.SyncedReads(cfg).get(account, shown)
    assert listing is not None
    assert listing.refs == frozenset(stamped.account.playlists[account])


def test_the_left_out_pairs_calls_are_their_judged_reads():
    # Three for a playlist under a page, unknown read as empty; 250 tracks take
    # the open, three pages and an unpaged read of three requests.
    assert pair_calls.unread_pairs([2, None, 250]) == 3 + 3 + 8


# Fix round one


def _gate_folders(world: Stamped, monkeypatch) -> None:
    """The account's root folder read through the same gate, as the live account's reads are."""
    real = world.account.folders
    monkeypatch.setattr(world.account, "folders", lambda: world.gated.call(real))


def test_a_stop_while_looking_for_new_playlists_parks_and_never_ends_no_op(
    stamped, later, monkeypatch
):
    _made(stamped, 3)
    later()
    exited(sync())
    _gate_folders(stamped, monkeypatch)
    # The listing passes; the root folders read that discovery makes is refused.
    stamped.gated.hour(1)
    code, envelope = drive(VERB)
    assert code == BLOCKED, envelope
    assert envelope["cause"]["reason"] == provider_gate.BUDGET
    assert "new playlists to pair were not all looked for" in envelope["cause"]["message"]
    assert "left out unread" not in envelope["cause"]["message"]


def test_a_stop_while_looking_for_new_playlists_gates_the_pairs_and_says_so(
    stamped, later, monkeypatch
):
    made = _made(stamped, 3)
    later(PAST_DOUBT)
    exited(sync())
    stamped.account.playlists[next(iter(made.values()))].append("t9")
    _gate_folders(stamped, monkeypatch)
    # The listing and the changed pair's three reads pass; discovery's is refused.
    stamped.gated.hour(4)
    code, envelope = drive(VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), envelope
    assert "not all looked for" in _shown(envelope)[pair_screen.STOPPED_FACT]


def test_a_refusal_part_way_keeps_the_reads_made_whole_before_it(stamped, later, cfg, monkeypatch):
    made = _made(stamped, 3)
    later()
    real = StampedCatalogue.playlist_for
    opened = []

    def second_refused(self, reference):
        opened.append(reference)
        if len(opened) == 2:
            raise RuntimeError("the provider fell over")
        return real(self, reference)

    monkeypatch.setattr(StampedCatalogue, "playlist_for", second_refused)
    code, envelope = drive(VERB)
    assert code != int(ExitCode.OK), envelope
    assert set(_held_doc(cfg)) == {opened[0]}
    assert opened[0] in made.values()


def _entry(stamp: str, order=("t1", "t2"), tracks: int = 2) -> dict:
    return {
        "read_at": datetime.now(UTC).isoformat(),
        "reader": removed_kept.READER,
        "mark": {"tracks": tracks, "updated": stamp},
        "refs": list(order),
        "isrcs": [],
        "recordings": [],
        pair_held.PAIR_KEY: pair_held.stored(_readable(order)),
    }


def _write_doc(cfg, entry: dict) -> None:
    path = config.state_path(removed_kept.STATE_KEY, cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"version": removed_kept.VERSION, "reads": {"pl-1": entry}}))


def test_a_held_read_holding_another_count_than_its_mark_is_not_taken(cfg):
    settled = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
    _write_doc(cfg, _entry(settled, order=("t1",), tracks=2))
    shown = AccountPlaylist(playlist_id="pl-1", name="One", tracks=2, updated=settled)
    assert pair_held.PairReads(cfg).take("pl-1", shown) is None


def test_a_read_made_minutes_after_its_stamp_is_not_held_however_long_its_plan_took(
    cfg, monkeypatch
):
    stamp = datetime.now(UTC) - timedelta(hours=2)
    shown = AccountPlaylist(playlist_id="pl-1", name="One", tracks=2, updated=stamp.isoformat())
    reads = pair_held.PairReads(cfg)
    monkeypatch.setattr(unavailable, "now", lambda: stamp + timedelta(minutes=5))
    reads.stage("pl-1", shown, _readable())
    monkeypatch.setattr(unavailable, "now", lambda: stamp + timedelta(minutes=40))
    reads.keep("pl-1")
    assert reads.kept == {}
    # Read settled, it is held under the moment it was read.
    reads.stage("pl-1", shown, _readable())
    reads.keep("pl-1")
    assert reads.kept == {"pl-1": None}


def test_sync_removed_reading_the_same_mark_keeps_the_pairs_field(cfg):
    settled = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
    shown = AccountPlaylist(playlist_id="pl-1", name="One", tracks=2, updated=settled)
    pair_reads = pair_held.PairReads(cfg)
    pair_reads.stage("pl-1", shown, _readable())
    pair_reads.keep("pl-1")
    pair_reads.flush()
    store = removed_kept.SyncedReads(cfg)
    from cratekit.sync import removed

    store.keep("pl-1", shown, removed.whole_listing("pl-1", "One", _readable()))
    store.flush()
    assert pair_held.PairReads(cfg).take("pl-1", shown) == _readable()
    # Read under another mark, the pair's field goes with the old read.
    moved = AccountPlaylist(
        playlist_id="pl-1",
        name="One",
        tracks=3,
        updated=(datetime.now(UTC) - timedelta(minutes=45)).isoformat(),
    )
    store = removed_kept.SyncedReads(cfg)
    store.keep("pl-1", moved, removed.whole_listing("pl-1", "One", _readable(("t1", "t2", "t3"))))
    store.flush()
    assert pair_held.PAIR_KEY not in _held_doc(cfg)["pl-1"]


def _paired_read(cfg) -> AccountPlaylist:
    """``pl-1`` read whole by a pair and held, every track named; the listing that shows it."""
    settled = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
    shown = AccountPlaylist(playlist_id="pl-1", name="One", tracks=2, updated=settled)
    pair_reads = pair_held.PairReads(cfg)
    pair_reads.stage("pl-1", shown, _readable())
    pair_reads.keep("pl-1")
    pair_reads.flush()
    from cratekit.sync import removed

    store = removed_kept.SyncedReads(cfg)
    store.keep("pl-1", shown, removed.whole_listing("pl-1", "One", _readable()))
    store.flush()
    assert {pair_held.PAIR_KEY, "tracks"} <= set(_held_doc(cfg)["pl-1"])
    return shown


def test_a_read_held_by_an_older_reader_carries_no_other_verbs_field(cfg, monkeypatch):
    """R-2665. Under a bumped reader the pair's field is not kept beside a read of the same mark."""
    shown = _paired_read(cfg)
    from cratekit.sync import removed

    monkeypatch.setattr(removed_kept, "READER", removed_kept.READER + 1)
    store = removed_kept.SyncedReads(cfg)
    store.keep("pl-1", shown, removed.whole_listing("pl-1", "One", _readable()))
    store.flush()
    entry = _held_doc(cfg)["pl-1"]
    assert entry["reader"] == removed_kept.READER
    assert pair_held.PAIR_KEY not in entry


def test_a_read_naming_fewer_tracks_keeps_no_track_of_the_read_before(cfg):
    """R-2665. The module's own fields are never carried: a later read not naming every track holds none."""
    import dataclasses

    shown = _paired_read(cfg)
    from cratekit.sync import removed

    whole = removed.whole_listing("pl-1", "One", _readable())
    fewer = dataclasses.replace(whole, tracks={"t1": whole.tracks["t1"]})
    store = removed_kept.SyncedReads(cfg)
    store.keep("pl-1", shown, fewer)
    store.flush()
    entry = _held_doc(cfg)["pl-1"]
    assert "tracks" not in entry
    # Another verb's field of the same mark and reader is still kept beside it.
    assert pair_held.PAIR_KEY in entry


# R-2942. A read held from before the pair's last write


@pytest.mark.parametrize("lagging", [True, False], ids=["the-listing-lags", "the-listing-is-right"])
def test_a_read_held_from_before_a_swap_is_never_planned_from_after_it(
    stamped, later, monkeypatch, lagging
):
    """The account's listing can keep the old stamp past the half hour, the count being the same."""
    rekordbox = stamped.in_gig_ready("Opener", "1", "2", "3")
    exited(sync())
    account_id = stamped.titled("GIG READY Opener")
    exited(sync())
    old = stamped.stamp(account_id)
    stamped.rekordbox_remove(rekordbox, "2")
    stamped.rekordbox_add(rekordbox, "4")
    exited(sync())
    later(2.0)
    if lagging:
        monkeypatch.setattr(stamped, "stamp", lambda playlist_id: old)
    asked, envelope = _asked(stamped, lambda: exited(sync()))
    assert asked == [account_id], "planned from the read held before the swap"
    assert envelope["outcome"] == "no_op"
    assert stamped.held(rekordbox) == ["1", "3", "4"]
    assert stamped.account.playlists[account_id] == ["t1", "t3", "t4"]


def test_a_persons_swap_read_since_the_last_sync_is_planned_from_its_held_read(stamped, later):
    """A read held since the write was judged when it was made, so a stopped plan's next run keeps it."""
    rekordbox = stamped.in_gig_ready("Opener", "1", "2", "3")
    exited(sync())
    account_id = stamped.titled("GIG READY Opener")
    stamped.account.playlists[account_id] = ["t1", "t3", "t4"]
    later()
    exited(drive(VERB), ExitCode.DECISION_REQUIRED)
    asked, _gate = _asked(stamped, lambda: exited(drive(VERB), ExitCode.DECISION_REQUIRED))
    assert asked == []
    assert stamped.held(rekordbox) == ["1", "2", "3"]


def test_another_verbs_newer_read_does_not_make_the_pairs_older_one_current(
    cfg, monkeypatch
):
    """``sync removed`` renews the entry and keeps the pair's field, read before the write."""
    from cratekit.sync import removed

    now = datetime.now(UTC)
    shown = AccountPlaylist(
        playlist_id="pl-1", name="One", tracks=2, updated=(now - timedelta(hours=9)).isoformat()
    )
    reads = pair_held.PairReads(cfg)
    monkeypatch.setattr(unavailable, "now", lambda: now - timedelta(hours=2))
    reads.stage("pl-1", shown, _readable())
    reads.keep("pl-1")
    reads.flush()
    monkeypatch.setattr(unavailable, "now", lambda: now)
    store = removed_kept.SyncedReads(cfg)
    store.keep("pl-1", shown, removed.whole_listing("pl-1", "One", _readable()))
    store.flush()
    wrote = now - timedelta(hours=1)
    other = pair_held.Left(at=wrote, account=("x", "y"))
    same = pair_held.Left(at=wrote, account=_readable().order)
    earlier = pair_held.Left(at=now - timedelta(hours=3), account=("x", "y"))
    taken = pair_held.PairReads(cfg)
    assert taken.take("pl-1", shown, left=other) is None
    assert taken.take("pl-1", shown, left=same) == _readable()
    assert taken.take("pl-1", shown, left=earlier) == _readable()
