"""R-2941: an add answered in part and read back stale calls no landed track refused. D1 applies."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from cratekit.core import jobs
from cratekit.modules.outbound import export, ledger
from tests import outbound_fakes, test_u129_set_account_playlist
from tests._sync_builders import exited
from tests.test_outbound_export_batches import (
    KEY,
    _catalog,
    _crate,
    _plan,
    _queue,
    _recorded,
    _rows,
)
from tests.test_outbound_export_batches import cfg as cfg  # noqa: PLC0414 - fixture
from tests.test_outbound_order import Client, _adapter, _refused
from tests.test_outbound_stale_count import Behind, Opened
from tests.test_outbound_workers import _less_work as _less_work  # noqa: PLC0414 - fixture
from tests.test_outbound_workers import _resume, _retried, bind
from tests.test_outbound_workers import installed as installed  # noqa: PLC0414 - fixture
from tests.test_u129_set_account_playlist import BUILD, NAME, _tracklist, _two_acts


class Answering(Behind):
    """A provider whose count is right and whose read back after an add may be stale.

    ``wont``: tracks it will not add. ``unsaid``: tracks it adds and leaves out of
    its answer. ``stale``: once an add is sent, reads from the start serve the
    playlist from before the first. ``counted_before``: so does its count.
    ``old``: the list any read from the start serves; ``old_once_added``: from an add on.
    """

    def __init__(self, members=(), *, wont=(), unsaid=(), stale: bool = True) -> None:
        super().__init__([str(one) for one in members])
        self.wont, self.unsaid = set(wont), set(unsaid)
        self.stale, self.counted_before = stale, False
        self.before: int | None = None
        self.old: list[str] | None = None
        self.old_once_added: list[str] | None = None

    @property
    def declared(self) -> int:
        if self.counted_before and self.before is not None:
            return self.before
        return len(self.members)

    @declared.setter
    def declared(self, value: int | None) -> None:
        del value


class Playlist(Opened):
    def tracks(self, limit: int | None = None, offset: int = 0):
        page = super().tracks(limit, offset)
        provider = self.provider
        if provider.old is not None and not offset:
            return [SimpleNamespace(id=one) for one in provider.old[:limit]]
        if not provider.stale or provider.before is None or offset:
            return page
        return page[: provider.before]

    def add(self, media_ids, allow_duplicates: bool = False) -> list[str]:
        provider = self.provider
        if provider.before is None:
            provider.before = len(provider.members)
        said = super().add([one for one in media_ids if one not in provider.wont], allow_duplicates)
        if provider.old_once_added is not None:
            provider.old = provider.old_once_added
        return [one for one in said if one not in provider.unsaid]


class AnsweringClient(Client):
    def playlist(self, playlist_id: str) -> Playlist:
        return Playlist(self.provider, playlist_id)


def account(cfg, provider: Answering):
    return _adapter(cfg, provider, client=AnsweringClient)


#: The set verb's catalogue and account, by the name this module's fixture asks for.
account_of_set = test_u129_set_account_playlist.account

HELD = [f"other-{n}" for n in range(8)]


# ── the adapter ─────────────────────────────────────────────────────────────


def test_what_the_answer_named_landed_beside_a_stale_read_back(cfg):
    provider = Answering(HELD, wont={"t2"})
    remote = account(cfg, provider)
    assert remote.add_tracks("mine", ("t1", "t2", "t3")) == ("t1", "t3")
    assert remote.unconfirmed("mine") == ("t2",)
    assert remote.playlist_tracks("mine") == (*HELD, "t1", "t3")


def test_an_empty_answer_and_a_stale_read_back_leave_every_asked_track_unconfirmed(cfg):
    provider = Answering(HELD, unsaid={"t1", "t2"})
    remote = account(cfg, provider)
    assert remote.add_tracks("mine", ("t1", "t2")) == ()
    assert remote.unconfirmed("mine") == ("t1", "t2")
    assert remote.playlist_tracks("mine") == tuple(HELD)


def test_a_right_read_back_reports_a_refused_track_and_one_landed_unsaid(cfg):
    """And costs what it did: one open and one read, nothing more asked of a whole listing."""
    provider = Answering(HELD, wont={"t2"}, unsaid={"t3"}, stale=False)
    remote = account(cfg, provider)
    remote.playlist_tracks("mine")
    opened, reads = provider.opened, provider.reads
    assert remote.add_tracks("mine", ("t1", "t2", "t3")) == ("t1", "t3")
    assert remote.unconfirmed("mine") == ()
    assert (provider.opened - opened, provider.reads - reads) == (2, 1)


def test_a_read_back_short_of_a_withheld_track_alone_is_a_right_one(cfg):
    """A hidden track keeps the listing under its count for good, and is no staleness."""
    provider = Answering(HELD, wont={"t2"}, stale=False)
    provider.hidden = {"other-3"}
    remote = account(cfg, provider)
    assert remote.add_tracks("mine", ("t1", "t2")) == ("t1",)
    assert remote.unconfirmed("mine") == ()


def test_a_read_back_lacking_a_track_the_answer_named_is_stale_whatever_it_counts(cfg):
    """Its count from before the add as well, which its length alone calls whole."""
    provider = Answering(HELD, wont={"t2"})
    provider.counted_before = True
    remote = account(cfg, provider)
    assert remote.add_tracks("mine", ("t1", "t2")) == ("t1",)
    assert remote.unconfirmed("mine") == ("t2",)


def test_a_stale_read_back_that_shows_an_unnamed_track_says_it_landed(cfg):
    """Served from between two of the tracks landing: what it does show is there."""
    provider = Answering(HELD, unsaid={"t1", "t2"})
    provider.before = len(HELD) + 1
    remote = account(cfg, provider)
    provider.stale = False
    remote.playlist_tracks("mine")
    provider.stale = True
    assert remote.add_tracks("mine", ("t1", "t2")) == ("t1",)
    assert remote.unconfirmed("mine") == ("t2",)
    assert remote.playlist_tracks("mine") == (*HELD, "t1")


def test_an_empty_read_back_under_a_count_is_stale(cfg):
    """A playlist of one track has nothing to ask past, so nothing served there says it is right."""
    provider = Answering(unsaid={"t1"})
    remote = account(cfg, provider)
    assert remote.add_tracks("mine", ("t1",)) == ()
    assert remote.unconfirmed("mine") == ("t1",)


def test_a_track_refused_by_an_empty_playlist_is_refused(cfg):
    provider = Answering(wont={"t1"}, stale=False)
    remote = account(cfg, provider)
    assert remote.add_tracks("mine", ("t1",)) == ()
    assert remote.unconfirmed("mine") == ()


def _swapping(cfg, provider):
    """An adapter that has just taken one track off, by position."""
    remote = account(cfg, provider)
    remote._vouched = lambda *args, **kwargs: None
    assert remote.remove_tracks("mine", ("other-0",)) == ("other-0",)
    return remote


def test_a_read_back_holding_a_track_just_taken_off_is_from_before_both(cfg):
    """One off and one on leave the old list as long as the count, so only what came off tells."""
    provider = Answering(HELD, unsaid={"t1"})
    provider.old_once_added = list(HELD)
    remote = _swapping(cfg, provider)
    assert remote.add_tracks("mine", ("t1",)) == ()
    assert remote.unconfirmed("mine") == ("t1",)


def test_a_track_taken_off_and_put_back_is_not_read_as_from_before(cfg):
    provider = Answering(HELD, wont={"t2"}, stale=False)
    remote = _swapping(cfg, provider)
    assert remote.add_tracks("mine", ("other-0", "t2")) == ("other-0",)
    assert remote.unconfirmed("mine") == ()
    # And what came off before one add says nothing of the next.
    provider.wont = {"t3"}
    assert remote.add_tracks("mine", ("t3",)) == () and remote.unconfirmed("mine") == ()


def test_a_right_read_back_over_a_judged_playlist_is_still_judged(cfg):
    """R-2966. One track the provider will not add never refuses the next batch."""
    provider = Answering(HELD, wont={"t2"}, stale=False)
    remote = account(cfg, provider)
    remote.playlist_listing("mine")
    assert remote.remembers("mine")
    remote.add_tracks("mine", ("t1", "t2"))
    assert remote.remembers("mine")


def test_a_later_add_there_answers_for_itself(cfg):
    provider = Answering(HELD, wont={"t2"})
    remote = account(cfg, provider)
    remote.add_tracks("mine", ("t1", "t2"))
    provider.stale = False
    assert remote.add_tracks("mine", ("t1", "t2")) == ("t1",)
    assert remote.unconfirmed("mine") == ()
    remote.add_tracks("mine", ("t1",))
    assert remote.unconfirmed("mine") == ()


def test_every_request_of_one_call_keeps_what_its_own_answer_named(cfg):
    """Two hundred and fifty asked in three requests, one of the last not addable."""
    asked = tuple(f"t{n}" for n in range(250))
    provider = Answering(HELD, wont={"t249"})
    remote = account(cfg, provider)
    assert remote.add_tracks("mine", asked) == asked[:-1]
    assert remote.unconfirmed("mine") == ("t249",)


def test_a_write_left_unconfirmed_proves_nothing_to_an_order(cfg):
    provider = Answering(HELD, wont={"t2"})
    remote = account(cfg, provider)
    remote.playlist_tracks("mine")
    remote.add_tracks("mine", ("t1", "t2"))
    assert remote.writes_left("mine") is None


def test_an_order_after_an_unconfirmed_add_moves_nothing_over_a_track_that_landed(cfg):
    provider = Answering(HELD, unsaid={"t1"})
    remote = account(cfg, provider)
    remote.add_tracks("mine", ("t1",))
    provider.stale = False
    cause = _refused(lambda: remote.order_tracks("mine", tuple(reversed(HELD))))
    assert cause.detail["problem"] == "read-differs"
    assert provider.moves == []


# ── a collection export ─────────────────────────────────────────────────────


def test_an_export_of_three_records_the_two_that_landed(cfg):
    provider = Answering(HELD, wont={"t2"})
    ledger.reserve_playlist(cfg, KEY, lambda: "mine")
    report = export.apply(cfg, account(cfg, provider), _plan(*_rows("t1", "t2", "t3")))
    assert report.added == ("t1", "t3")
    assert (report.refused, report.unconfirmed) == ((), ("t2",))


def test_an_export_reports_a_refused_track_as_before_over_a_right_read_back(cfg):
    provider = Answering(HELD, wont={"t2"}, stale=False)
    ledger.reserve_playlist(cfg, KEY, lambda: "mine")
    report = export.apply(cfg, account(cfg, provider), _plan(*_rows("t1", "t2")))
    assert (report.added, report.refused, report.unconfirmed) == (("t1",), ("t2",), ())


#: What the shipped adapter answers here; a fake account answers the rest.
ADAPTED = ("add_tracks", "unconfirmed", "unanswered", "answered", "playlist_tracks",
           "playlist_listing", "remembers", "added_dates")


class Real:
    """A fake account with the shipped adapter behind its playlist reads and adds."""

    def __init__(self, fake, adapter) -> None:
        self._fake, self._adapter = fake, adapter

    def __getattr__(self, name: str):
        return getattr(self._adapter if name in ADAPTED else self._fake, name)


def test_a_job_of_two_hundred_and_fifty_calls_no_landed_track_refused(cfg, monkeypatch):
    """One the provider will not add fails its own item; the resume, read right, says it refused."""
    fake = outbound_fakes.FakeAccount(catalog=dict(_catalog(250)))
    provider = Answering(HELD, wont={"tid-2"})
    bind(monkeypatch, Real(fake, account(cfg, provider)))
    ledger.reserve_playlist(cfg, outbound_fakes.CRATE, lambda: "mine")
    job_id = _queue(_crate(cfg, 250))
    _resume(job_id)
    with jobs.open_store() as store:
        items = {item.item_id: item for item in jobs.items(store, job_id)}
    failed = {one for one, item in items.items() if item.cause is not None}
    assert failed == {"2"}
    cause = items["2"].cause.to_json()
    assert cause["detail"]["problem"] == "unconfirmed" and cause["retryable"]
    assert "whether it was added is not known" in cause["message"]
    assert "crate job resume" in " ".join(cause["remediation"]["steps"])
    assert len(_recorded(cfg)[outbound_fakes.CRATE]["added"]) == 249
    provider.stale = False
    _retried(job_id)
    with jobs.open_store() as store:
        (left,) = [item for item in jobs.items(store, job_id) if item.cause is not None]
    assert "the provider added nothing for the track 'tid-2'" in left.cause.message


# ── export set ──────────────────────────────────────────────────────────────


@pytest.fixture
def on_set(account_of_set, monkeypatch):
    """``on_set(**provider)``: the set verb over a provider that answers in part."""
    cfg, _fake, held = account_of_set

    def over(**kwargs) -> tuple:
        provider = Answering(**kwargs)
        bind(monkeypatch, Real(held, account(cfg, provider)))
        return cfg, provider

    return over


def _set(cfg) -> dict:
    path = str(_tracklist(cfg))
    return exited(_two_acts(["export", "set", path, "--name", NAME], BUILD))


def _set_codes(done: dict) -> list[str]:
    return [one["code"] for one in done["warnings"]]


def test_a_set_of_three_records_the_two_that_landed_and_calls_none_refused(on_set):
    cfg, provider = on_set(wont={"tid-2"})
    done = _set(cfg)
    applied = done["data"]["totals"]["applied"]
    assert (applied["added"], applied["refused"], applied["unconfirmed"]) == (2, 0, 1)
    assert "export-set-tracks-refused" not in _set_codes(done)
    (said,) = [one for one in done["warnings"] if one["code"] == "export-set-tracks-unconfirmed"]
    assert "crate export set" in said["message"]
    recorded = ledger.set_playlist(cfg, NAME)
    assert (recorded.added, recorded.refused) == ({"tid-1", "tid-3"}, frozenset())
    # The rerun, read right, asks for it once more and says it refused as it always did.
    provider.stale = False
    again = _set(cfg)
    assert again["data"]["totals"]["applied"]["refused"] == 1
    assert ledger.set_playlist(cfg, NAME).refused == {"tid-2"}


def test_a_set_track_that_landed_unsaid_is_never_recorded_refused(on_set):
    cfg, provider = on_set(unsaid={"tid-2"})
    _set(cfg)
    assert ledger.set_playlist(cfg, NAME).refused == frozenset()
    provider.stale = False
    assert _set(cfg)["outcome"] == "no_op"
    assert provider.members == ["tid-1", "tid-2", "tid-3"]


def test_a_set_reports_a_refused_track_as_before_over_a_right_read_back(on_set):
    cfg, _provider = on_set(wont={"tid-2"}, stale=False)
    done = _set(cfg)
    applied = done["data"]["totals"]["applied"]
    assert (applied["added"], applied["refused"], applied["unconfirmed"]) == (2, 1, 0)
    assert "export-set-tracks-refused" in _set_codes(done)
    assert "export-set-tracks-unconfirmed" not in _set_codes(done)
