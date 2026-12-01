"""R-2138: an account job under another account parks, and one resume lands it.

A hearts sweep, an export and a label import each open the streaming account
per item. Under a session signed in as another account than the library's, the
job blocks with every item still queued after one login, rather than failing
each item for good; the same job resumed under the bound account lands every
item. The provider client is faked at its factory, as ``test_account_binding``
does, and what each worker does with the account once open is stubbed, since
the park is decided at the open.
"""

from __future__ import annotations

import contextlib
from types import SimpleNamespace

import pytest

from cratekit.acquire import account_binding
from cratekit.cli import handlers
from cratekit.core import jobs
from cratekit.core.cause import CratekitError, Scope, refuse
from cratekit.export import cli as export_cli
from cratekit.favorites import cli as favorites_cli
from cratekit.label import cli as label_cli
from cratekit.modules.outbound import account, artifacts
from tests import test_account_binding as binding
from tests.test_account_binding import MINE, THEIRS, bind, signed_in

#: The library and the fresh process the binding's own tests use, shared by name.
cfg = binding.cfg
_fresh_process = binding._fresh_process

ITEMS = ("one", "two", "three")


def _stub_hearts(monkeypatch) -> list[str]:
    hearted: list[str] = []

    def heart(_payload, track_id, _cfg, remote):
        assert remote is not None
        hearted.append(track_id)
        return {}

    monkeypatch.setattr(favorites_cli, "run_heart_item", heart)
    return hearted


def _stub_exports(monkeypatch) -> list[str]:
    exported: list[str] = []

    def export_many(_payload, track_ids, _cfg, remote, _stop):
        assert remote is not None
        exported.extend(track_ids)
        return {track_id: {} for track_id in track_ids}

    monkeypatch.setattr(export_cli, "run_export_items", export_many)
    return exported


def _stub_label_sweep(monkeypatch) -> list[str]:
    """Everything the label worker does around the catalogue open, stubbed."""
    swept: list[str] = []
    entry = SimpleNamespace(load=lambda: SimpleNamespace(
        by_id=lambda label_id: SimpleNamespace(label_id=label_id, name=label_id)
    ))
    monkeypatch.setattr(label_cli.labels, "RegistryStore", lambda: entry)
    monkeypatch.setattr(label_cli.labels, "Registry", lambda **_kw: None)
    monkeypatch.setattr(label_cli.labels, "effective_limit", lambda _entry: 0)
    monkeypatch.setattr(label_cli.review, "open_store", lambda _cfg: contextlib.nullcontext())
    monkeypatch.setattr(label_cli.active_taxonomy, "load", lambda _cfg: None)
    monkeypatch.setattr(label_cli, "_asked_for", lambda _cfg, _label: ())
    monkeypatch.setattr(label_cli, "_job_library", lambda _job, _cfg: None)
    monkeypatch.setattr(label_cli, "_job_asking", lambda _job: None)
    monkeypatch.setattr(label_cli.catalogue, "ReleaseTracks", lambda _found: SimpleNamespace(
        release_tracks=None
    ))
    monkeypatch.setattr(label_cli.sweep, "OwnedReleases", lambda *_a, **_kw: None)
    monkeypatch.setattr(label_cli.genre_gate, "SweepGate", lambda *_a, **_kw: None)
    monkeypatch.setattr(label_cli.genre_gate, "StandingHolds", lambda _store: None)
    monkeypatch.setattr(
        label_cli.sweep, "LabelSource",
        lambda _cfg, *, registry, catalogue, **_kw: SimpleNamespace(listings=(), found=catalogue),
    )
    monkeypatch.setattr(label_cli, "_refuse_unfinished", lambda *_a: None)

    def increment(_cfg, source, **_kw):
        assert source.found is not None
        swept.append("label")

    monkeypatch.setattr(label_cli, "run_increment", increment)
    return swept


@pytest.fixture
def queue(tmp_path):
    root = tmp_path / "jobs"
    with jobs.open_store(root / jobs.QUEUE_FILENAME) as store:
        yield store, root


@pytest.fixture(autouse=True)
def _no_artifacts(monkeypatch):
    """The report each worker writes is not what is under test here."""
    monkeypatch.setattr(artifacts, "produced", lambda *_a, **_kw: None)


def _states(store, job) -> dict[str, jobs.ItemState]:
    return {item.item_id: item.state for item in jobs.items(store, job.job_id)}


@pytest.mark.parametrize(
    ("key", "stub"),
    [
        ("sync.favorites", _stub_hearts),
        ("export.playlist", _stub_exports),
        ("label.import", _stub_label_sweep),
        ("sync.labels", _stub_label_sweep),
    ],
)
def test_a_job_under_another_account_parks_and_the_right_login_resumes_it(
    cfg, queue, monkeypatch, key, stub
):
    store, root = queue
    bind(cfg, MINE)
    done = stub(monkeypatch)
    theirs = signed_in(monkeypatch, THEIRS)
    job = jobs.enqueue(store, handler_key=key, payload={}, cfg=cfg, item_ids=list(ITEMS))

    first = handlers.run_job(store, jobs.get(store, job.job_id), root=root)

    assert first.job.state is jobs.JobState.BLOCKED
    assert first.job.cause.reason == "provider-account-mismatch"
    assert _states(store, job) == dict.fromkeys(ITEMS, jobs.ItemState.PENDING)
    # One login for the job, not one per item.
    assert len(theirs.built) == 1
    assert done == []

    mine = signed_in(monkeypatch, MINE)
    second = handlers.run_job(store, jobs.get(store, job.job_id), root=root)

    assert second.job.state is jobs.JobState.SUCCEEDED
    assert _states(store, job) == dict.fromkeys(ITEMS, jobs.ItemState.DONE)
    assert len(mine.built) == 1
    assert len(done) == len(ITEMS)


def test_one_export_item_under_another_account_parks_too(cfg, queue, monkeypatch):
    """The export's single item worker, beside the batch one ``run_job`` drives."""
    store, root = queue
    bind(cfg, MINE)
    monkeypatch.setattr(export_cli, "run_export_item", lambda *_a: {})
    signed_in(monkeypatch, THEIRS)
    job = jobs.enqueue(
        store, handler_key="export.playlist", payload={}, cfg=cfg, item_ids=list(ITEMS)
    )

    result = jobs.drive(store, job.job_id, lambda job, item: export_cli.handle(job, item, cfg),
                        root=root)

    assert result.job.state is jobs.JobState.BLOCKED
    assert _states(store, job) == dict.fromkeys(ITEMS, jobs.ItemState.PENDING)


def _made(origin: tuple[str, ...]) -> CratekitError:
    return refuse("provider-account-mismatch", "x", scope=Scope.RUN, origin=origin)


def test_parking_parks_only_the_bindings_own_refusals():
    with pytest.raises(jobs.Parked) as parked, account_binding.parking():
        raise _made(account_binding.ORIGIN)
    assert parked.value.cause.reason == "provider-account-mismatch"
    assert isinstance(parked.value.__cause__, CratekitError)

    other = _made(("outbound", "account"))
    with pytest.raises(CratekitError) as passed, account_binding.parking():
        raise other
    assert passed.value is other
    assert not isinstance(passed.value, jobs.Parked)

    already = jobs.Parked(_made(account_binding.ORIGIN).cause)
    with pytest.raises(jobs.Parked) as kept, account_binding.parking():
        raise already
    assert kept.value is already

    with pytest.raises(ValueError), account_binding.parking():
        raise ValueError("not a refusal")


# ── R-2163: a session rejected at the open, or none stored ──────────────────


class _Rejected(binding.Client):
    """A client whose login the provider answers by rejecting the stored session."""

    def load_oauth_session(self, *args, **kwargs) -> bool:
        super().load_oauth_session(*args, **kwargs)
        return False


class _RejectingFactory(binding.Factory):
    def __call__(self) -> binding.Client:
        self.built.append(_Rejected(self.account))
        return self.built[-1]


def _rejected(monkeypatch) -> binding.Factory:
    signed_in(monkeypatch, MINE)  # stores the session the provider then rejects
    rejecting = _RejectingFactory(MINE)
    monkeypatch.setattr(binding.provider_session, "CLIENT_FACTORY", rejecting)
    return rejecting


def _unstored(monkeypatch) -> binding.Factory:
    factory = binding.Factory(MINE)
    monkeypatch.setattr(binding.provider_session, "CLIENT_FACTORY", factory)
    return factory


JOBS = [
    ("sync.favorites", _stub_hearts),
    ("export.playlist", _stub_exports),
    ("label.import", _stub_label_sweep),
    ("sync.labels", _stub_label_sweep),
]
TWO = ("one", "two")


@pytest.mark.parametrize(("key", "stub"), JOBS)
@pytest.mark.parametrize(("session", "logins"), [(_rejected, 1), (_unstored, 0)])
def test_a_job_on_a_rejected_or_missing_session_parks_and_a_renewed_one_resumes_it(
    cfg, queue, monkeypatch, key, stub, session, logins
):
    store, root = queue
    bind(cfg, MINE)
    done = stub(monkeypatch)
    dead = session(monkeypatch)
    job = jobs.enqueue(store, handler_key=key, payload={}, cfg=cfg, item_ids=list(TWO))

    first = handlers.run_job(store, jobs.get(store, job.job_id), root=root)

    assert first.job.state is jobs.JobState.BLOCKED
    assert first.job.cause.reason == "credential-missing"
    assert _states(store, job) == dict.fromkeys(TWO, jobs.ItemState.PENDING)
    # One login on a rejected session and none with none stored, not one per item.
    assert len(dead.built) == logins
    assert done == []

    renewed = signed_in(monkeypatch, MINE)
    second = handlers.run_job(store, jobs.get(store, job.job_id), root=root)

    assert second.job.state is jobs.JobState.SUCCEEDED
    assert _states(store, job) == dict.fromkeys(TWO, jobs.ItemState.DONE)
    assert len(renewed.built) == 1
    assert len(done) == len(TWO)


def test_one_export_item_on_a_rejected_session_parks_too(cfg, queue, monkeypatch):
    """The export's single item worker, beside the batch one ``run_job`` drives."""
    store, root = queue
    bind(cfg, MINE)
    monkeypatch.setattr(export_cli, "run_export_item", lambda *_a: {})
    _rejected(monkeypatch)
    job = jobs.enqueue(
        store, handler_key="export.playlist", payload={}, cfg=cfg, item_ids=list(TWO)
    )

    result = jobs.drive(store, job.job_id, lambda job, item: export_cli.handle(job, item, cfg),
                        root=root)

    assert result.job.state is jobs.JobState.BLOCKED
    assert _states(store, job) == dict.fromkeys(TWO, jobs.ItemState.PENDING)


def _item_rejected() -> CratekitError:
    return refuse("credential-missing", "rejected on this heart", scope=Scope.ITEM)


def test_a_tracks_own_refusal_fails_only_that_item(cfg, queue, monkeypatch):
    """R-2191: a refusal of the track, not the session, still fails its item alone."""
    store, root = queue
    bind(cfg, MINE)
    hearted: list[str] = []

    def heart(_payload, track_id, _cfg, _remote):
        if track_id == "two":
            raise refuse("unavailable-transient", "the provider added nothing", scope=Scope.ITEM)
        hearted.append(track_id)
        return {}

    monkeypatch.setattr(favorites_cli, "run_heart_item", heart)
    signed_in(monkeypatch, MINE)
    job = jobs.enqueue(store, handler_key="sync.favorites", payload={}, cfg=cfg,
                       item_ids=list(ITEMS))

    result = handlers.run_job(store, jobs.get(store, job.job_id), root=root)

    assert result.job.state is not jobs.JobState.BLOCKED
    assert _states(store, job) == {
        "one": jobs.ItemState.DONE, "two": jobs.ItemState.FAILED, "three": jobs.ItemState.DONE,
    }
    assert hearted == ["one", "three"]


def test_parking_parks_a_session_refusal_of_either_scope_and_nothing_else():
    run = refuse("credential-missing", "x", scope=Scope.RUN, origin=("label", "catalogue"))
    for refused in (run, _item_rejected()):
        with pytest.raises(jobs.Parked) as parked, account_binding.parking():
            raise refused
        assert parked.value.cause.reason == "credential-missing"
        assert parked.value.cause.scope is refused.cause.scope
        assert parked.value.__cause__ is refused

    for other in (
        refuse("unavailable-transient", "x", scope=Scope.ITEM, origin=("outbound", "account")),
        refuse("unavailable-transient", "x", scope=Scope.RUN, origin=("acquire", "catalogue_api")),
        refuse("outbound-account-unbound", "x", scope=Scope.RUN, origin=("outbound", "account")),
    ):
        with pytest.raises(CratekitError) as passed, account_binding.parking():
            raise other
        assert passed.value is other
        assert not isinstance(passed.value, jobs.Parked)


def test_a_writes_403_alone_fails_its_item_and_a_dead_session_parks():
    """R-2236: ``provider_failure`` marks a 403 alone as the item's, which
    :func:`account_binding.parking` lets through; a 401 still parks (R-2191)."""

    class Answer:
        def __init__(self, status):
            self.status_code = status

    class HTTPFailure(Exception):
        def __init__(self, status):
            super().__init__(f"{status} answered")
            self.response = Answer(status)

    item = account.provider_failure(HTTPFailure(403), "heart two")
    assert item.cause.reason == "credential-missing"
    assert item.cause.detail["refused"] == account.REFUSED_ITEM
    with pytest.raises(CratekitError) as passed, account_binding.parking():
        raise item
    assert passed.value is item
    account_binding.park_refused(item)

    class AuthenticationError(Exception):
        """Named as the provider client names a refused token refresh, no status on it."""

    for failure in (HTTPFailure(401), AuthenticationError("the refresh was refused")):
        dead = account.provider_failure(failure, "heart two")
        assert dead.cause.reason == "credential-missing"
        assert "refused" not in dead.cause.detail
        with pytest.raises(jobs.Parked), account_binding.parking():
            raise dead


def test_park_refused_leaves_a_park_a_foreign_error_and_a_tracks_refusal_alone():
    already = jobs.Parked(_item_rejected().cause)
    for left in (already, ValueError("x"), refuse("outbound-item-absent", "x")):
        account_binding.park_refused(left)
    with pytest.raises(jobs.Parked):
        account_binding.park_refused(_item_rejected())


def test_a_session_rejected_mid_run_parks_and_the_renewed_resume_lands_every_heart(
    cfg, queue, monkeypatch
):
    """R-2191: the second heart's write is rejected and drops the session. The
    sweep blocks with that heart and the third queued, and the resume on a
    renewed session hearts both and SUCCEEDS, rather than ending failed over
    a heart it says resuming cannot redo (R-2163's road)."""
    store, root = queue
    bind(cfg, MINE)
    hearted: list[str] = []
    rejected: list[str] = []

    def heart(_payload, track_id, _cfg, _remote):
        if track_id == "two" and not rejected:
            rejected.append(track_id)
            # As account.provider_failure does: the item is refused, the session is gone.
            _rejected(monkeypatch)
            binding.provider_session.forget()
            binding.account.forget()
            raise _item_rejected()
        hearted.append(track_id)
        return {}

    monkeypatch.setattr(favorites_cli, "run_heart_item", heart)
    signed_in(monkeypatch, MINE)
    job = jobs.enqueue(store, handler_key="sync.favorites", payload={}, cfg=cfg,
                       item_ids=list(ITEMS))

    first = handlers.run_job(store, jobs.get(store, job.job_id), root=root)

    assert first.job.state is jobs.JobState.BLOCKED
    assert first.job.cause.reason == "credential-missing"
    assert _states(store, job) == {
        "one": jobs.ItemState.DONE, "two": jobs.ItemState.PENDING,
        "three": jobs.ItemState.PENDING,
    }

    signed_in(monkeypatch, MINE)
    second = handlers.run_job(store, jobs.get(store, job.job_id), root=root)

    assert second.job.state is jobs.JobState.SUCCEEDED
    assert _states(store, job) == dict.fromkeys(ITEMS, jobs.ItemState.DONE)
    assert hearted == ["one", "two", "three"]


# ── R-2192: app credentials rejected on a lookup, a provider down at the open ──


def test_parking_parks_a_provider_not_reached_at_either_open():
    """R-2192: the account open and the catalogue open, each at run scope."""
    for origin in (("outbound", "account"), ("label", "catalogue")):
        down = refuse("unavailable-transient", "x", scope=Scope.RUN, origin=origin)
        with pytest.raises(jobs.Parked) as parked, account_binding.parking():
            raise down
        assert parked.value.cause.reason == "unavailable-transient"
        assert parked.value.__cause__ is down


def test_a_sweep_whose_app_credentials_are_rejected_parks_and_resumes_once_recorded(
    cfg, queue, monkeypatch
):
    """R-2192: every heart's lookup refused for Cratekit's app credentials, the
    401 the adapter turns into ``catalogue_api.rejected``. The sweep blocks with
    all three hearts queued after one login, and SUCCEEDS once they are recorded
    again, rather than failing each heart."""
    from cratekit.acquire import catalogue_api

    store, root = queue
    bind(cfg, MINE)
    hearted: list[str] = []
    recorded = {"again": False}

    def heart(_payload, track_id, _cfg, _remote):
        if not recorded["again"]:
            rejected = catalogue_api.AppCredentialsRejected("401 Unauthorized", status=401)
            raise catalogue_api.rejected(rejected, f"look up {track_id}") from rejected
        hearted.append(track_id)
        return {}

    monkeypatch.setattr(favorites_cli, "run_heart_item", heart)
    login = signed_in(monkeypatch, MINE)
    job = jobs.enqueue(store, handler_key="sync.favorites", payload={}, cfg=cfg,
                       item_ids=list(ITEMS))

    first = handlers.run_job(store, jobs.get(store, job.job_id), root=root)

    assert first.job.state is jobs.JobState.BLOCKED
    assert first.job.cause.reason == "credential-missing"
    assert _states(store, job) == dict.fromkeys(ITEMS, jobs.ItemState.PENDING)
    assert len(login.built) == 1
    assert hearted == []

    recorded["again"] = True
    second = handlers.run_job(store, jobs.get(store, job.job_id), root=root)

    assert second.job.state is jobs.JobState.SUCCEEDED
    assert _states(store, job) == dict.fromkeys(ITEMS, jobs.ItemState.DONE)
    assert hearted == list(ITEMS)


class _Down(binding.Client):
    """A client whose login the provider answers 503: not reached, not judged."""

    def load_oauth_session(self, *args, **kwargs) -> bool:
        del args, kwargs
        failure = RuntimeError("503 Service Unavailable")
        failure.response = SimpleNamespace(status_code=503)  # type: ignore[attr-defined]
        raise failure


class _DownFactory(binding.Factory):
    def __call__(self) -> binding.Client:
        self.built.append(_Down(self.account))
        return self.built[-1]


@pytest.mark.parametrize(("key", "stub"), JOBS)
def test_a_job_whose_provider_is_down_at_the_open_parks_and_resumes_once_it_answers(
    cfg, queue, monkeypatch, key, stub
):
    """R-2192: the login answers 503. The job blocks after that one login with
    every item queued, the session kept, and SUCCEEDS once the provider answers."""
    store, root = queue
    bind(cfg, MINE)
    done = stub(monkeypatch)
    signed_in(monkeypatch, MINE)  # the stored session the outage leaves unjudged
    down = _DownFactory(MINE)
    monkeypatch.setattr(binding.provider_session, "CLIENT_FACTORY", down)
    job = jobs.enqueue(store, handler_key=key, payload={}, cfg=cfg, item_ids=list(ITEMS))

    first = handlers.run_job(store, jobs.get(store, job.job_id), root=root)

    assert first.job.state is jobs.JobState.BLOCKED
    assert first.job.cause.reason == "unavailable-transient"
    assert _states(store, job) == dict.fromkeys(ITEMS, jobs.ItemState.PENDING)
    assert len(down.built) == 1
    assert done == []

    answering = signed_in(monkeypatch, MINE)
    second = handlers.run_job(store, jobs.get(store, job.job_id), root=root)

    assert second.job.state is jobs.JobState.SUCCEEDED
    assert _states(store, job) == dict.fromkeys(ITEMS, jobs.ItemState.DONE)
    assert len(answering.built) == 1
    assert done


def test_a_heart_the_provider_fails_after_the_open_still_fails_only_that_heart(
    cfg, queue, monkeypatch
):
    """R-2192 parks the open only: ``account.provider_failure`` on one heart's
    write is item scoped and fails that heart alone."""
    from cratekit.modules.outbound import account

    store, root = queue
    bind(cfg, MINE)

    def heart(_payload, track_id, _cfg, _remote):
        if track_id == "two":
            raise account.provider_failure(RuntimeError("502 Bad Gateway"), "heart two")
        return {}

    monkeypatch.setattr(favorites_cli, "run_heart_item", heart)
    signed_in(monkeypatch, MINE)
    job = jobs.enqueue(store, handler_key="sync.favorites", payload={}, cfg=cfg,
                       item_ids=list(ITEMS))

    result = handlers.run_job(store, jobs.get(store, job.job_id), root=root)

    assert result.job.state is not jobs.JobState.BLOCKED
    assert _states(store, job)["two"] is jobs.ItemState.FAILED
