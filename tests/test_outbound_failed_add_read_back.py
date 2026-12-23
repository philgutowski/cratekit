"""R-2982: an add whose read back fails keeps what the answer named, and still stops. D1 applies."""

from __future__ import annotations

import pytest

from cratekit.core import jobs, provider_gate
from cratekit.core.cause import CratekitError, refuse
from cratekit.core.exit_codes import ExitCode
from cratekit.modules.outbound import adds, export, ledger
from tests import outbound_fakes, test_u129_set_account_playlist
from tests._sync_builders import exited, failed
from tests.cli_drive import drive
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
from tests.test_outbound_order import _adapter
from tests.test_outbound_unconfirmed_adds import HELD, Answering, AnsweringClient, Playlist, Real
from tests.test_outbound_workers import _job, _resume, bind
from tests.test_outbound_workers import _less_work as _less_work  # noqa: PLC0414 - fixture
from tests.test_outbound_workers import installed as installed  # noqa: PLC0414 - fixture
from tests.test_u129_set_account_playlist import BUILD, NAME, ROWS, _tracklist, _two_acts

LOST = "the connection was lost"


def lost() -> Exception:
    return ConnectionError(LOST)


def ceiling() -> Exception:
    """The call ceiling's own park, as the provider gate raises it."""
    return jobs.Parked(refuse(provider_gate.CEILING, "one command may make 1 call", detail={"ceiling": 1}).cause)


class Failing(Answering):
    """A right provider whose read back after an add raises ``fault()``, at the open or at its ``where``."""

    def __init__(self, *args, fault=lost, where: str = "open", **kwargs) -> None:
        super().__init__(*args, stale=False, **kwargs)
        self.fault, self.where = fault, where
        #: Whether an add was sent, before which nothing fails.
        self.sent = False

    def meet(self, where: str) -> None:
        if self.fault is not None and self.sent and where == self.where:
            raise self.fault()


class FailingPlaylist(Playlist):
    def tracks(self, limit: int | None = None, offset: int = 0):
        self.provider.meet("read")
        return super().tracks(limit, offset)

    def add(self, media_ids, allow_duplicates: bool = False) -> list[str]:
        said = super().add(media_ids, allow_duplicates)
        self.provider.sent = True
        return said


class FailingClient(AnsweringClient):
    def playlist(self, playlist_id: str) -> FailingPlaylist:
        self.provider.meet("open")
        return FailingPlaylist(self.provider, playlist_id)


def account(cfg, provider: Failing):
    return _adapter(cfg, provider, client=FailingClient)


#: The set verb's catalogue and account, by the name this module's fixture asks for.
account_of_set = test_u129_set_account_playlist.account

FAULTS = pytest.mark.parametrize(
    ("fault", "reason"),
    ((lost, "unavailable-transient"), (ceiling, provider_gate.CEILING)),
    ids=("connection", "ceiling"),
)


# ── the adapter and the split ───────────────────────────────────────────────


@pytest.mark.parametrize("where", ("open", "read"))
@FAULTS
def test_a_failed_read_back_leaves_what_no_answer_named_unconfirmed_and_raises(cfg, where, fault, reason):
    provider = Failing(HELD, wont={"t2"}, unsaid={"t4"}, where=where, fault=fault)
    remote = account(cfg, provider)
    with pytest.raises(CratekitError) as stopped:
        remote.add_tracks("mine", ("t1", "t2", "t3", "t4"))
    assert stopped.value.cause.reason == reason
    assert isinstance(stopped.value, jobs.Parked) == (fault is ceiling)
    assert remote.unconfirmed("mine") == ("t2", "t4")
    # What it goes on from holds what the answer named, and proves nothing to an order.
    assert remote.playlist_tracks("mine") == (*HELD, "t1", "t3")
    assert remote.writes_left("mine") is None


@FAULTS
def test_the_split_is_kept_before_the_same_failure_is_raised(cfg, fault, reason):
    remote = account(cfg, Failing([*HELD, "t0"], wont={"t2"}, fault=fault))
    kept: list[adds.Added] = []
    with pytest.raises(CratekitError) as stopped:
        adds.add(remote, "mine", ("t0", "t1", "t2"), kept.append)
    assert kept == [adds.Added(landed=("t0", "t1"), unconfirmed=("t2",))]
    cause = stopped.value.cause
    assert (type(stopped.value), cause.reason) == (jobs.Parked if fault is ceiling else CratekitError, reason)
    assert "whether 1 track(s) were added is not known" in cause.message
    assert cause.detail["unconfirmed"] == 1


def test_an_add_that_itself_fails_keeps_nothing_and_raises_as_it_was(cfg, monkeypatch):
    """No answer came, so no track is said to have landed, even after an add left some unknown."""
    provider = Failing(HELD, wont={"t2"})
    remote = account(cfg, provider)
    with pytest.raises(CratekitError):
        remote.add_tracks("mine", ("t1", "t2"))
    provider.fault = None

    def refused(self, media_ids, allow_duplicates=False):
        raise ConnectionError(LOST)

    monkeypatch.setattr(FailingPlaylist, "add", refused)
    kept: list[adds.Added] = []
    with pytest.raises(CratekitError) as stopped:
        adds.add(remote, "mine", ("t3",), kept.append)
    assert kept == [] and "is not known" not in stopped.value.cause.message


def test_a_failure_of_no_known_kind_is_raised_as_it_is_once_the_split_is_kept():
    fake = outbound_fakes.FakeAccount()
    playlist = fake.create_playlist("Mine")
    fake.unsaid, fake.read_back_fails = {"t2"}, RuntimeError("odd")
    kept: list[adds.Added] = []
    with pytest.raises(RuntimeError, match="^odd$"):
        adds.add(fake, playlist, ("t1", "t2"), kept.append)
    assert kept == [adds.Added(landed=("t1",), unconfirmed=("t2",))]


# ── a collection export ─────────────────────────────────────────────────────


@FAULTS
def test_an_export_records_the_two_that_landed_and_stops(cfg, fault, reason):
    provider = Failing(HELD, wont={"t2"}, fault=fault)
    ledger.reserve_playlist(cfg, KEY, lambda: "mine")
    with pytest.raises(CratekitError) as stopped:
        export.apply(cfg, account(cfg, provider), _plan(*_rows("t1", "t2", "t3")))
    assert stopped.value.cause.reason == reason
    assert set(_recorded(cfg)[KEY]["added"]) == {"t1", "t3"}


def test_an_export_that_stops_records_the_row_a_track_already_there_came_from(cfg):
    """R-836. Whatever became of the batch's other tracks."""
    provider = Failing(HELD, wont={"t2"}, fault=None)
    ledger.reserve_playlist(cfg, KEY, lambda: "mine")
    remote = account(cfg, provider)
    export.apply(cfg, remote, _plan(("old", "t1")))
    provider.fault, provider.sent = lost, False
    with pytest.raises(CratekitError):
        export.apply(cfg, remote, _plan(("new", "t1"), ("other", "t2")))
    assert _recorded(cfg)[KEY]["rows"]["new"] == "t1"


@FAULTS
def test_an_export_job_resumed_adds_nothing_twice_and_asks_for_the_rest_alone(cfg, monkeypatch, fault, reason):
    fake = outbound_fakes.FakeAccount(catalog=dict(_catalog(3)))
    provider = Failing(HELD, wont={"tid-2"}, fault=fault)
    bind(monkeypatch, Real(fake, account(cfg, provider)))
    ledger.reserve_playlist(cfg, outbound_fakes.CRATE, lambda: "mine")
    job_id = _queue(_crate(cfg, 3))
    _resume(job_id)
    with jobs.open_store() as store:
        items = jobs.items(store, job_id)
    if fault is ceiling:
        assert _job(job_id).state is jobs.JobState.BLOCKED
        assert all(item.cause is None for item in items), "a parked batch goes back whole"
    else:
        assert {item.cause.reason for item in items} == {reason}
        assert all(LOST in item.cause.message for item in items)
    assert len(_recorded(cfg)[outbound_fakes.CRATE]["added"]) == 2
    provider.fault = None
    held = list(provider.members)
    if fault is lost:
        # A lost connection's cause is not one a resume takes, so the export is queued again.
        job_id = _queue(_crate(cfg, 3))
    _resume(job_id)
    assert provider.members == held == [*HELD, "tid-1", "tid-3"]
    with jobs.open_store() as store:
        (left,) = [item for item in jobs.items(store, job_id) if item.cause is not None]
    assert "the provider added nothing for the track 'tid-2'" in left.cause.message


# ── export set ──────────────────────────────────────────────────────────────


@pytest.fixture
def on_set(account_of_set, monkeypatch):
    """``on_set(**provider)``: the set verb over a provider whose read back fails."""
    cfg, _fake, held = account_of_set

    def over(**kwargs) -> tuple:
        provider = Failing(**kwargs)
        bind(monkeypatch, Real(held, account(cfg, provider)))
        return cfg, provider

    return over


def _set(cfg) -> tuple[int, dict]:
    return _two_acts(["export", "set", str(_tracklist(cfg)), "--name", NAME], BUILD)


def test_a_set_of_three_records_the_two_that_landed_refuses_none_and_names_the_connection(on_set):
    cfg, provider = on_set(wont={"tid-2"})
    cause = failed(_set(cfg))["cause"]
    assert cause["reason"] == "unavailable-transient" and LOST in cause["message"]
    assert "2 track(s) added" in cause["message"]
    assert "whether 1 track(s) were added is not known" in cause["message"]
    assert len(cause["detail"]["added"]) == 2
    recorded = ledger.set_playlist(cfg, NAME)
    assert (recorded.added, recorded.refused) == ({"tid-1", "tid-3"}, frozenset())
    # The rerun asks for the third alone and adds nothing twice.
    provider.fault = None
    applied = exited(_set(cfg))["data"]["totals"]["applied"]
    assert (applied["added"], applied["refused"]) == (0, 1)
    assert provider.members == ["tid-1", "tid-3"]
    recorded = ledger.set_playlist(cfg, NAME)
    assert (recorded.added, recorded.refused) == ({"tid-1", "tid-3"}, {"tid-2"})


def test_a_set_whose_read_back_meets_the_ceiling_is_parked_with_the_two_recorded(on_set):
    cfg, _provider = on_set(wont={"tid-2"}, fault=ceiling)
    code, envelope = _set(cfg)
    assert code == int(ExitCode.REFUSED_BY_POLICY), envelope
    assert ledger.set_playlist(cfg, NAME).added == {"tid-1", "tid-3"}


def test_a_later_prune_may_take_off_what_landed_before_the_failure(on_set):
    """It takes off only what the ledger says this product put there."""
    cfg, provider = on_set(wont={"tid-2"})
    failed(_set(cfg))
    provider.fault = None
    path = str(_tracklist(cfg, rows=ROWS[:1]))
    argv = ["export", "set", path, "--name", NAME, "--prune"]
    code, envelope = drive(argv)
    assert code == int(ExitCode.DECISION_REQUIRED), envelope
    items = envelope["cause"]["detail"]["shown"]["items"]
    assert [one["id"] for one in items if one["action"] == "take-off"] == ["tid-3"]
