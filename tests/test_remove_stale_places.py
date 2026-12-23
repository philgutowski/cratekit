"""R-2990: a removal never sends places read from an old list that holds every asked track elsewhere.

The old list is as long as the count and carries the playlist's current version tag, so
nothing but a read from past its start tells it. Every caller of the removal, over the
real adapter and a stand in for the provider. D1 applies.
"""

from __future__ import annotations

import pytest

from cratekit.acquire import listing
from cratekit.core.cause import CratekitError, Scope
from cratekit.label import heard, sync_cli
from cratekit.modules.outbound import ledger, prune, tidal_account
from cratekit.swipe import unlist
from cratekit.sync import pair_cli, pair_merge, pair_write
from cratekit.write import playlist_pair
from tests import outbound_fakes
from tests.test_organize_mirror import World, _added_on_the_phone
from tests.test_outbound_workers import installed as installed  # noqa: PLC0414 - fixture
from tests.test_prune import ASKED, EXPORT_PRUNE, LABEL, OK, PRUNE, _shape
from tests.test_prune import built as built  # noqa: PLC0414 - fixture
from tests.test_prune_stale_start import (
    EXPORT_AGAIN,
    LABEL_AGAIN,
    Before,
    _approved,
    _behind,
    _export_behind,
    _old_at_the_removal,
    _over,
    _said_old,
    _ServedClient,
    _year_behind,
)
from tests.test_swipe_unlist import version, whole

#: t4 and t5 are to come off. The old list holds both at its first two places, where t6 and t7 stand now.
NOW, OLD = ["t6", "t7", "t4", "t5"], ["t4", "t5", "t6", "t7"]
ASKED_OFF = ("t4", "t5")


def provider_playlist(provider: Before):
    return _ServedClient(provider).playlist("mine")


def _refused_stale(provider: Before, call) -> None:
    before = list(provider.members)
    with pytest.raises(CratekitError) as refused:
        call()
    assert refused.value.cause.detail["problem"] == "read-stale"
    assert provider.removals == [] and provider.members == before


# ── every caller ────────────────────────────────────────────────────────────


def test_a_label_prune_sends_no_place_of_an_old_list_and_records_nothing(built):
    provider = _year_behind(built)
    before = _shape(built.cfg)
    _old_at_the_removal(built.account, built.monkeypatch, provider, OLD)
    code, refused = _approved(["label", "prune", LABEL], PRUNE, lambda: None)
    assert code not in (OK, ASKED), refused
    _said_old(refused["cause"], LABEL_AGAIN, 4)
    assert provider.removals == [] and provider.members == NOW
    assert _shape(built.cfg) == before


def test_an_export_prune_sends_no_place_of_an_old_list_and_records_nothing(installed, monkeypatch):
    account, provider, argv = _export_behind(installed, monkeypatch)
    before = ledger.exported_playlist(installed, outbound_fakes.CRATE)
    _old_at_the_removal(account, monkeypatch, provider, ["tid-3", "tid-1", "tid-2"])
    code, refused = _approved(argv, EXPORT_PRUNE, lambda: None)
    assert code not in (OK, ASKED), refused
    _said_old(refused["cause"], EXPORT_AGAIN, 3)
    assert provider.removals == [] and provider.members == ["tid-1", "tid-2", "tid-3"]
    assert ledger.exported_playlist(installed, outbound_fakes.CRATE) == before


def test_a_set_prune_sends_no_place_of_an_old_list_and_forgets_nothing(installed):
    ledger.reserve_set_playlist(installed, "A Set", "2026", lambda: "mine")
    ledger.record_set_tracks(installed, "A Set", added=ASKED_OFF, refused=[])
    provider = Before(NOW, OLD)
    step = prune.PlaylistPrune(
        "A Set", "A Set", "mine", take=tuple(prune.Taken(one) for one in ASKED_OFF)
    )
    planned = prune.Plan(kind=prune.SET, subject="A Set", playlists=(step,))
    account = _over(installed, provider)
    _refused_stale(provider, lambda: prune.apply(installed, account, planned, prune.Pruned()))
    assert ledger.set_playlist(installed, "A Set").added == set(ASKED_OFF)


def test_a_disliked_versions_removal_sends_no_place_of_an_old_list_and_settles_nothing(installed):
    provider = Before(NOW, OLD)
    planned = unlist.plan(
        [version("Dusk", arrival=2, ref="t4")], [whole("mine", ("t4", "Dusk", ""), ("t6", "Dawn", ""))]
    )
    done, account = unlist.Unlisted(), _over(installed, provider)
    _refused_stale(provider, lambda: unlist.apply(installed, account, planned, done))
    assert done.taken == {} and ledger.settled_dislikes(installed) == frozenset()
    assert ledger.dislike_removed(installed, 2) == {}


def test_hearing_part_of_a_dated_playlist_sends_no_place_of_an_old_list_and_marks_nothing(built):
    provider = Before(NOW, OLD)
    planned = heard.HeardPlan(
        label_id="lab", label="Lab", year="2023", day="2026-10-09", name="Lab 2023 new 2026-10-09",
        releases=("r3", "r4"), target=("r3",), newly=("r3",), unheard=("r4",),
        action=heard.TAKE_OFF, dated_id="mine", year_id="year", tracks=tuple(NOW), merging=ASKED_OFF,
    )
    account, before = _over(built.cfg, provider), sync_cli.load_record(built.cfg)
    _refused_stale(provider, lambda: heard.apply(built.cfg, account, planned))
    assert sync_cli.load_record(built.cfg) == before


def test_the_account_mirror_keeps_the_playlist_whose_removal_was_served_an_old_list(
    installed, monkeypatch
):
    world = World(installed, monkeypatch)
    low = _added_on_the_phone(world)
    provider = _behind(installed, monkeypatch, world.account, low, ["r1", "r2", "r77"])
    _old_at_the_removal(world.account, monkeypatch, provider, ["r77", "r1", "r2"])
    (applied,) = world.apply(world.plan())
    (kept,) = applied["kept"]
    assert kept.startswith("Deep House Low: ") and "from before a recent change" in kept
    assert applied["removed"] == 0 and provider.removals == []
    assert provider.members == ["r1", "r2", "r77"]
    # Not recorded as agreed without it: the next plan, caught up, takes it off.
    provider.old = None
    assert world.plan().deletes == [
        "1 track(s) off the mirrored playlist 'Deep House Low':  -  (r77)"
    ]


def test_a_pairs_removal_sends_no_place_of_an_old_list_and_counts_nothing_off(installed):
    provider = Before(NOW, OLD)
    one = pair_cli.PairPlan(
        target=pair_cli.Target(account_id="mine", rekordbox_id="7", marked=True),
        name="Opener", rekordbox_name="Opener", first=False,
        merged=pair_merge.Merged(order=(), leader="rekordbox", first=False),
        account_now=tuple(NOW), rekordbox_before=(),
        change=playlist_pair.Change(playlist_id="7", before=()),
        account_removes=ASKED_OFF,
    )
    done, account = pair_cli.Done(account_id="mine"), _over(installed, provider)
    _refused_stale(
        provider,
        lambda: pair_write._write_account(one, account, "mine", done, None, account_listed=None),
    )
    assert done.account_removed == 0


# ── the adapter ─────────────────────────────────────────────────────────────


def test_an_old_reading_holding_every_asked_track_refuses_then_the_right_one_takes_them(installed):
    provider = Before(NOW, OLD)
    account = _over(installed, provider)
    with pytest.raises(CratekitError) as refused:
        account.remove_tracks("mine", ASKED_OFF)
    cause = refused.value.cause
    assert (cause.reason, cause.scope) == ("outbound-remove-refused", Scope.SOURCE)
    assert (cause.detail["problem"], cause.detail["declared"], cause.detail["listed"]) == ("read-stale", 4, 4)
    assert provider.removals == [] and provider.members == NOW
    # The window, the unpaged read and the one from past the start; the old list is forgotten.
    assert provider.reads == 3 and not account.remembers("mine")
    provider.old, provider.reads = None, 0
    assert account.remove_tracks("mine", ASKED_OFF) == ASKED_OFF
    # One more than the two readings before the removal and the two after it.
    assert provider.reads == 5
    assert provider.removals == [(2, 3)] and provider.members == ["t6", "t7"]


def test_only_the_first_request_of_a_removal_asks_from_past_the_start(installed, monkeypatch):
    names = [f"n{number}" for number in range(tidal_account.REMOVE_CHUNK * 2 + 3)]
    asked = tuple(names[1:])
    provider = Before(names)
    account = _over(installed, provider)
    sent_at: list[int] = []
    real = listing.unpaged_start_is_stale

    def asking(*args):
        sent_at.append(len(provider.removals))
        return real(*args)

    monkeypatch.setattr(listing, "unpaged_start_is_stale", asking)
    assert account.remove_tracks("mine", asked) == asked
    assert provider.members == ["n0"] and len(provider.removals) == 3
    assert sent_at == [0]


def test_a_removal_from_a_long_playlist_changed_past_its_first_page_refuses(installed):
    now = [f"n{number}" for number in range(150)]
    old = [*now[:120], "n121", "n120", *now[122:]]
    provider = Before(now, old)
    # Every read up to there is old, the page asked after the first with them.
    provider.current_from = 101
    account = _over(installed, provider)
    _refused_stale(provider, lambda: account.remove_tracks("mine", ("n120",)))


def test_a_removal_is_sent_with_the_tag_of_the_places_it_read(installed):
    """A read from past the start carrying the newer tag never lends it to the older places."""
    provider = Before(["a", "b"])
    provider.later_tag = True
    account = _over(installed, provider)
    with pytest.raises(Exception):  # noqa: B017, PT011 - any refusal, nothing taken off
        account.remove_tracks("mine", ("b",))
    assert provider.members == ["a", "b"]


@pytest.mark.parametrize("old", [["a", "c", "b"], ["a", "b"], ["a", "b", "c", "d"]],
                         ids=["another-order", "shorter", "longer"])
def test_a_reading_other_than_what_stands_past_its_start_is_old(old):
    provider = Before(["a", "b", "c"])
    assert listing.unpaged_start_is_stale(provider_playlist(provider), old)
    assert not listing.unpaged_start_is_stale(provider_playlist(provider), ["a", "b", "c"])


def test_nothing_asked_opens_nothing(installed):
    provider = Before(NOW, OLD)
    assert _over(installed, provider).remove_tracks("mine", ()) == ()
    assert (provider.opened, provider.reads) == (0, 0)
