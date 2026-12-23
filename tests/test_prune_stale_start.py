"""R-2979: a prune never calls a track off from a list served from before a change, though it is as long as the count.

Both prune verbs through the real dispatcher, their account reads and removals through
the real adapter over a stand in for the provider. D1 applies.
"""

from __future__ import annotations

import pytest

from cratekit.core.cause import CratekitError, Scope
from cratekit.modules.outbound import ledger, prune
from tests import outbound_fakes
from tests.cli_drive import drive
from tests.test_outbound_order import Client, Stale, _adapter
from tests.test_outbound_stale_count import Behind, Opened, said_stale
from tests.test_outbound_workers import installed as installed  # noqa: PLC0414 - fixture
from tests.test_prune import (
    ASKED,
    EXPORT_PRUNE,
    LABEL,
    OK,
    PRUNE,
    _bound,
    _crate,
    _exported,
    _hold,
    _prune,
    _shape,
    _taken,
    _year,
)
from tests.test_prune import built as built  # noqa: PLC0414 - fixture

LABEL_AGAIN, EXPORT_AGAIN = "run crate label prune again", "run crate export prune again"
#: The year the prune takes t4 and t5 off, and as long a list from before both were put on it.
NOW, OLD = ["t6", "t7", "t4", "t5"], ["gone-1", "gone-2", "t6", "t7"]


class Before(Behind):
    """A provider whose count is right and whose reads from before ``current_from`` serve ``old``.

    ``old`` None is a provider caught up. ``later_tag``: only a read from past the start
    carries the tag of the playlist as it stands.
    """

    def __init__(self, members: list[str], old: list[str] | None = None) -> None:
        super().__init__(members)
        self.old = old
        self.current_from = 1
        self.later_tag = False
        self.undeclared = False


class _Served(Opened):
    def __init__(self, provider: Before, playlist_id: str) -> None:
        super().__init__(provider, playlist_id)
        if provider.undeclared:
            self.num_tracks = None

    def tracks(self, limit: int | None = None, offset: int = 0):
        provider, held = self.provider, list(self.provider.members)
        if provider.old is not None and offset < provider.current_from:
            provider.members[:] = provider.old
        try:
            page = super().tracks(limit, offset)
        finally:
            provider.members[:] = held
        if provider.later_tag and not offset:
            self._etag = provider.version - 1
        return page


class _ServedClient(Client):
    def playlist(self, playlist_id: str) -> _Served:
        return _Served(self.provider, playlist_id)


def _over(cfg, provider: Before):
    return _adapter(cfg, provider, client=_ServedClient)


READ_AND_PRUNED = ("playlist_listing", "playlist_tracks", "remove_tracks")


def _behind(
    cfg, monkeypatch, account, remote_id: str, now: list[str], old=None,
    through: tuple[str, ...] = READ_AND_PRUNED,
) -> Before:
    """``remote_id`` on the fake ``account``, its ``through`` calls the adapter's over ``now``."""
    provider = Before(list(now), old)
    adapter = _over(cfg, provider)
    for name in through:
        fake, real = getattr(account, name), getattr(adapter, name)
        monkeypatch.setattr(
            account, name,
            lambda one, *rest, fake=fake, real=real, **asked: (
                real("mine", *rest, **asked) if one == remote_id else fake(one, *rest, **asked)
            ),
        )
    return provider


def _year_behind(built, old=None, now=NOW) -> Before:
    _hold(built.cfg, "r3")
    return _behind(built.cfg, built.monkeypatch, built.account, "pl-3", list(now), old)


def _said_old(refused: dict, again: str, count: int) -> None:
    """The plan's refusal, its own retry in the words and in the first step, not only appended after."""
    said_stale(refused, again, declared=count, served=count)
    way_on = f"wait a few minutes, then {again}"
    assert way_on in refused["message"] and way_on in refused["remediation"]["steps"][0]


def _approved(argv: list[str], gate: str, between) -> tuple[int, dict]:
    """The verb driven to its gate, ``between`` run, then the approved act."""
    code, asked = drive(argv)
    assert code == ASKED, asked
    code, decided = drive(["run", "decide", asked["run_id"], gate, "apply", "--actor", "a-person"])
    assert code == OK, decided
    between()
    return drive(["--run", asked["run_id"], *argv])


def _old_at_the_removal(account, monkeypatch, provider: Before, old: list[str]) -> None:
    """The plan's read is right and the removal's own is served ``old``."""
    real = account.remove_tracks

    def removing(*asked, **more):
        provider.old = old
        return real(*asked, **more)

    monkeypatch.setattr(account, "remove_tracks", removing)


# ── the plan ────────────────────────────────────────────────────────────────


def test_a_label_prune_over_an_old_list_as_long_as_the_count_refuses_and_writes_nothing(built):
    provider = _year_behind(built, OLD)
    before = _shape(built.cfg)
    code, refused = drive(["label", "prune", LABEL])
    assert code not in (OK, ASKED), refused
    _said_old(refused["cause"], LABEL_AGAIN, 4)
    assert "'Kompakt 2023'" in refused["cause"]["message"]
    assert provider.removals == [] and _shape(built.cfg) == before
    # The provider caught up: the same prune takes both off, neither read as already off.
    provider.old = None
    code, done = _prune()
    assert code == OK, done
    assert _taken(done) == [("pl-3", "t4"), ("pl-3", "t5")] and _taken(done, "already-off") == []
    assert provider.members == ["t6", "t7"] and _year(built.cfg).pruned == {"t4", "t5"}


def _export_behind(cfg, monkeypatch, old=None):
    account = _bound(monkeypatch)
    _exported(cfg, account)
    now = ["tid-1", "tid-2", "tid-3"]
    provider = _behind(cfg, monkeypatch, account, "pl-1", now, old)
    argv = ["export", "prune", outbound_fakes.CRATE, "--export", str(_crate(cfg, 1, 2))]
    return account, provider, argv


OLD_CRATE = ["gone-1", "tid-1", "tid-2"]


def test_an_export_prune_over_an_old_list_as_long_as_the_count_refuses_and_writes_nothing(
    installed, monkeypatch
):
    _account, provider, argv = _export_behind(installed, monkeypatch, OLD_CRATE)
    before = ledger.exported_playlist(installed, outbound_fakes.CRATE)
    code, refused = drive(argv)
    assert code not in (OK, ASKED), refused
    _said_old(refused["cause"], EXPORT_AGAIN, 3)
    assert provider.removals == []
    assert ledger.exported_playlist(installed, outbound_fakes.CRATE) == before


def test_a_track_a_person_took_off_is_still_settled_for_one_more_request(built):
    provider = _year_behind(built, now=["t6", "t7", "t5"])
    code, asked = drive(["label", "prune", LABEL])
    assert code == ASKED, asked
    assert (provider.opened, provider.reads) == (1, 2)
    code, done = _prune()
    assert code == OK, done
    assert _taken(done) == [("pl-3", "t5")] and _taken(done, "already-off") == [("pl-3", "t4")]
    assert _year(built.cfg).pruned == {"t4", "t5"} and provider.members == ["t6", "t7"]


def test_a_plan_with_nothing_already_off_asks_what_it_asked(built):
    provider = _year_behind(built)
    assert drive(["label", "prune", LABEL])[0] == ASKED
    assert (provider.opened, provider.reads) == (1, 1)


# ── the approved run ────────────────────────────────────────────────────────


@pytest.mark.parametrize("off", [(), ("t4",)], ids=["both-to-take", "one-settled"])
def test_a_label_prune_whose_removal_is_served_an_old_list_records_nothing(built, off):
    """What the plan would take off is missing from the old list as what it would settle is."""
    now = [one for one in NOW if one not in off]
    provider = _year_behind(built, now=now)
    before = _shape(built.cfg)
    _old_at_the_removal(built.account, built.monkeypatch, provider, OLD[: len(now)])
    code, refused = _approved(["label", "prune", LABEL], PRUNE, lambda: None)
    assert code not in (OK, ASKED), refused
    _said_old(refused["cause"], LABEL_AGAIN, len(now))
    assert "'Kompakt 2023'" in refused["cause"]["message"]
    assert provider.removals == [] and provider.members == now
    assert _shape(built.cfg) == before


def test_an_export_prune_whose_removal_is_served_an_old_list_records_nothing(installed, monkeypatch):
    account, provider, argv = _export_behind(installed, monkeypatch)
    before = ledger.exported_playlist(installed, outbound_fakes.CRATE)
    _old_at_the_removal(account, monkeypatch, provider, OLD_CRATE)
    code, refused = _approved(argv, EXPORT_PRUNE, lambda: None)
    assert code not in (OK, ASKED), refused
    _said_old(refused["cause"], EXPORT_AGAIN, 3)
    assert provider.removals == []
    assert ledger.exported_playlist(installed, outbound_fakes.CRATE) == before


def test_a_list_old_from_the_approved_act_on_records_nothing(built):
    provider = _year_behind(built)
    before = _shape(built.cfg)
    code, refused = _approved(
        ["label", "prune", LABEL], PRUNE, lambda: setattr(provider, "old", OLD)
    )
    assert code not in (OK, ASKED), refused
    _said_old(refused["cause"], LABEL_AGAIN, 4)
    assert provider.removals == [] and _shape(built.cfg) == before


def test_a_set_prune_over_an_old_list_forgets_nothing(installed):
    ledger.reserve_set_playlist(installed, "A Set", "2026", lambda: "mine")
    ledger.record_set_tracks(installed, "A Set", added=["b"], refused=[])
    account = _over(installed, Before(["a", "b"], ["x", "a"]))
    step = prune.PlaylistPrune("A Set", "A Set", "mine", take=(prune.Taken("b"),))
    planned = prune.Plan(kind=prune.SET, subject="A Set", playlists=(step,))
    with pytest.raises(CratekitError) as refused:
        prune.apply(installed, account, planned, prune.Pruned())
    assert "run crate export set --prune again" in refused.value.cause.message
    assert ledger.set_playlist(installed, "A Set").added == {"b"}


# ── the adapter ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize("asked", [("b",), ("a", "b")], ids=["alone", "beside-one-there"])
def test_a_removal_refuses_an_old_reading_with_nothing_sent_and_asks_once_more_of_a_right_one(
    installed, asked
):
    provider = Before(["a", "b"], ["x", "a"])
    account = _over(installed, provider)
    with pytest.raises(CratekitError) as refused:
        account.remove_tracks("mine", asked)
    cause = refused.value.cause
    assert (cause.reason, cause.scope) == ("outbound-remove-refused", Scope.SOURCE)
    assert cause.detail["problem"] == "read-stale" and provider.removals == []
    # The old list is forgotten, so nothing this account does next goes on from it.
    provider.old = None
    assert account.playlist_tracks("mine") == ("a", "b")
    provider.reads = 0
    # Nothing to take off: the window, the unpaged read and one from past the start.
    assert _over(installed, provider).remove_tracks("mine", ("c",)) == ("c",)
    assert provider.reads == 3
    # The same three before the removal (R-2990) and both reads after it.
    provider.reads = 0
    assert _over(installed, provider).remove_tracks("mine", ("b",)) == ("b",)
    assert provider.reads == 5 and provider.members == ["a"]


def test_a_playlist_emptied_by_hand_is_asked_once_more_and_reads_as_empty(installed):
    provider = Before([])
    listing = _over(installed, provider).playlist_listing("mine", leaving=("b",))
    assert (listing.stale, listing.listed, provider.reads) == (False, 0, 2)


def test_a_long_playlist_changed_past_its_first_page_is_asked_there_too(installed):
    old = [f"n{number}" for number in range(150)]
    now = [*old[:120], *old[121:], "late"]
    provider = Before(now, old)
    # Every read up to there is old, the page after the first with them.
    provider.current_from = 101
    assert _over(installed, provider).playlist_listing("mine", leaving=("late",)).stale
    with pytest.raises(CratekitError) as refused:
        _over(installed, provider).remove_tracks("mine", ("late",))
    assert refused.value.cause.detail["problem"] == "read-stale"
    provider.old = None
    assert not _over(installed, provider).playlist_listing("mine", leaving=("n120",)).stale


def test_the_question_from_past_the_start_never_lends_the_removal_its_version_tag(installed):
    """The positions are of the reading, so a newer tag would let them take the wrong track."""
    provider = Before(["a", "b"])
    provider.later_tag = True
    with pytest.raises(Exception) as refused:  # noqa: PT011 - any refusal, nothing taken off
        _over(installed, provider).remove_tracks("mine", ("b", "c"))
    assert isinstance(refused.value, (CratekitError, Stale)) and provider.members == ["a", "b"]


def test_a_listing_of_no_declared_count_is_asked_and_a_short_one_is_judged_as_before(installed):
    provider = Before(["a", "b"], ["x", "a"])
    provider.undeclared = True
    assert _over(installed, provider).playlist_listing("mine", leaving=("b",)).stale
    # Short of its count for a track withheld at its very start, which moves every later place.
    withheld = Before(["hid", "a", "b"])
    withheld.hidden = {"hid"}
    account = _over(installed, withheld)
    assert not account.playlist_listing("mine", leaving=("hid",)).stale
    assert account.remembers("mine")
