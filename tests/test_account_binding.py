"""U976: a library is bound to the streaming account that made its account state.

Against the in memory keychain and a client whose login sends the provider
library's two requests and then FAILS THE TEST on any further account call, so
a refusal is proven to land before a list, a read or a write. The record is
read where the login completes, never per verb.
"""

from __future__ import annotations

import ast
import functools
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from cratekit.acquire import account_binding, provider_session, vendored
from cratekit.acquire.adapter import AdapterSettings
from cratekit.core import config, secrets, state_files
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import Remedy
from cratekit.label import catalogue
from cratekit.modules.outbound import account
from tests.test_config import valid_data

SESSION = secrets.Credential.PROVIDER_SESSION

STORED = {
    "token_type": "Bearer", "access_token": "FAKE-value-1", "refresh_token": "FAKE-value-2",
    "expiry_time": 946684800.0,
}

#: The two requests the provider library's login sends; the first names the account.
LOGIN = [("GET", "https://api.invalid/sessions"), ("GET", "https://api.invalid/users/u1")]

MINE, THEIRS = "111", "222"


class Answer:
    def __init__(self, body: dict | None = None) -> None:
        self.status_code = 200
        self.headers: dict[str, str] = {}
        self._body = body or {}

    def json(self) -> dict:
        return self._body


class Transport:
    """The client's transport: the login's two requests, then any call fails the test."""

    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []
        self.logged_in = False

    def request(self, method: str, url: str, **kwargs: Any) -> Answer:
        del kwargs
        if self.logged_in:
            raise AssertionError(f"an account call was made after the login: {method} {url}")
        self.sent.append((method, url))
        return Answer()


class Client:
    """A provider client whose login answers with ``account``, or with none."""

    def __init__(self, account: str | None) -> None:
        self.request_session = Transport()
        self.account = account
        self.user: Any = None
        self.country_code = None
        self.token_type = self.access_token = self.refresh_token = self.expiry_time = None

    def load_oauth_session(self, token_type, access_token, refresh_token=None,
                           expiry_time=None, is_pkce=False) -> bool:
        del is_pkce
        for method, url in LOGIN:
            self.request_session.request(method, url)
        self.request_session.logged_in = True
        if self.account is not None:
            self.user = SimpleNamespace(id=int(self.account))
        self.token_type, self.access_token = token_type, access_token
        self.refresh_token, self.expiry_time = refresh_token, expiry_time
        return True


class Factory:
    def __init__(self, account: str | None) -> None:
        self.account = account
        self.built: list[Client] = []

    def __call__(self) -> Client:
        self.built.append(Client(self.account))
        return self.built[-1]

    @property
    def requests(self) -> list[tuple[str, str]]:
        return [one for client in self.built for one in client.request_session.sent]


@pytest.fixture
def cfg(tmp_path, monkeypatch) -> config.Config:
    root = tmp_path / "library"
    (root / "Music").mkdir(parents=True)
    (root / "db").mkdir(parents=True)
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(root))
    return config.from_dict(valid_data(root, provider={"min_interval_s": 0.001}))


@pytest.fixture(autouse=True)
def _fresh_process(monkeypatch):
    provider_session.forget()
    account.forget()
    monkeypatch.setattr(account_binding, "_BOUND", [])
    yield
    provider_session.forget()
    account.forget()


def signed_in(monkeypatch, who: str | None) -> Factory:
    factory = Factory(who)
    monkeypatch.setattr(provider_session, "CLIENT_FACTORY", factory)
    secrets.set_json(SESSION, dict(STORED))
    return factory


def bind(cfg, who: str = MINE) -> None:
    place = account_binding.where(cfg)
    place.record.parent.mkdir(parents=True, exist_ok=True)
    place.record.write_text(json.dumps(
        {"version": 1, "provider": "tidal", "account": who, "bound_at": "2026-11-30T00:00:00+00:00"}
    ))


def recorded(cfg) -> dict | None:
    path = account_binding.where(cfg).record
    return json.loads(path.read_text()) if path.exists() else None


def refusal(call) -> Any:
    with pytest.raises(CratekitError) as excinfo:
        call()
    return excinfo.value.cause


# ── Binding ─────────────────────────────────────────────────────────────────


def test_an_unbound_library_binds_on_its_first_account_open_and_says_so(cfg, monkeypatch):
    factory = signed_in(monkeypatch, MINE)

    provider_session.session_for(cfg)

    assert recorded(cfg)["account"] == MINE
    assert recorded(cfg)["provider"] == "tidal"
    assert set(recorded(cfg)) == {"version", "provider", "account", "bound_at", "adopted"}
    assert recorded(cfg)["adopted"] == []
    notes = account_binding.bound_notes()
    assert len(notes) == 1 and MINE in notes[0] and "now bound" in notes[0]
    # The login's own answer named the account: no call was added to bind it.
    assert factory.requests == LOGIN


def test_the_dispatcher_carries_the_bind_as_a_warning(cfg, monkeypatch):
    import dataclasses

    from cratekit import cli

    @dataclasses.dataclass(frozen=True)
    class Shown:
        warnings: tuple = ()

    signed_in(monkeypatch, MINE)
    before = cli._bound_count()
    provider_session.session_for(cfg)
    shown = cli._with_bound(Shown(), before)
    assert cli._with_bound(Shown(), cli._bound_count()) == Shown()

    assert [entry["code"] for entry in shown.warnings] == [account_binding.BOUND]
    assert MINE in shown.warnings[0]["message"]


def test_a_bound_library_under_its_own_account_makes_the_same_calls(cfg, monkeypatch):
    bind(cfg, MINE)
    factory = signed_in(monkeypatch, MINE)

    account.resolve(cfg)
    catalogue.resolve(cfg)

    assert factory.requests == LOGIN
    assert len(factory.built) == 1
    assert account_binding.bound_notes() == ()
    assert recorded(cfg)["account"] == MINE


# ── Mismatch, before every road to the account ─────────────────────────────


def _mismatch(cause, signed: str | None) -> None:
    assert cause.reason == "provider-account-mismatch"
    assert cause.remediation.remedy is Remedy.REAUTHENTICATE_PROVIDER
    assert "crate login provider-session" in " ".join(cause.remediation.steps)
    assert cause.detail["recorded"] == MINE
    assert cause.detail["signed_in"] == signed


def test_another_account_is_refused_by_the_account_and_the_catalogue(cfg, monkeypatch):
    bind(cfg, MINE)
    factory = signed_in(monkeypatch, THEIRS)

    _mismatch(refusal(lambda: account.resolve(cfg)), THEIRS)
    _mismatch(refusal(lambda: catalogue.resolve(cfg)), THEIRS)

    # The login, and nothing after it; the record is untouched.
    assert set(factory.requests) <= set(LOGIN)
    assert recorded(cfg)["account"] == MINE


def test_a_list_call_is_never_made_under_another_account(cfg, monkeypatch):
    from cratekit.sync import mark_cli

    bind(cfg, MINE)
    signed_in(monkeypatch, THEIRS)

    _mismatch(refusal(lambda: mark_cli.listed(cfg)), THEIRS)


def test_a_pair_read_is_never_made_under_another_account(cfg, monkeypatch):
    from cratekit.sync import pair_read

    bind(cfg, MINE)
    signed_in(monkeypatch, THEIRS)
    reader = pair_read._Reader.__new__(pair_read._Reader)
    reader.cfg = cfg

    _mismatch(refusal(lambda: reader.remote), THEIRS)


def test_a_mirror_write_is_never_made_under_another_account(cfg, monkeypatch):
    from cratekit.organize import account_mirror

    bind(cfg, MINE)
    signed_in(monkeypatch, THEIRS)
    shared = account_mirror.Shared(cfg, lambda: account.resolve(cfg))

    _mismatch(refusal(shared.account), THEIRS)
    # Kept and raised again to the second area, with no second login.
    _mismatch(refusal(shared.account), THEIRS)


def test_a_mark_write_is_never_made_under_another_account(cfg, monkeypatch):
    """The label mark writes through the outbound account; it is refused at the resolve."""
    bind(cfg, MINE)
    signed_in(monkeypatch, THEIRS)

    _mismatch(refusal(lambda: account.resolve(cfg)), THEIRS)


def test_a_session_that_does_not_say_whose_it_is_is_never_a_match(cfg, monkeypatch):
    bind(cfg, MINE)
    signed_in(monkeypatch, None)

    _mismatch(refusal(lambda: account.resolve(cfg)), None)


def test_a_session_that_does_not_say_whose_it_is_never_binds(cfg, monkeypatch):
    signed_in(monkeypatch, None)

    cause = refusal(lambda: account.resolve(cfg))

    assert cause.reason == "provider-account-mismatch"
    assert recorded(cfg) is None


def test_an_unreadable_record_refuses_and_is_never_bound_over(cfg, monkeypatch):
    place = account_binding.where(cfg)
    place.record.parent.mkdir(parents=True, exist_ok=True)
    place.record.write_text("{not json")
    signed_in(monkeypatch, MINE)

    cause = refusal(lambda: account.resolve(cfg))

    assert cause.reason == "provider-account-record-unreadable"
    assert place.record.read_text() == "{not json"


@pytest.mark.parametrize("made", ["nothing", "the-root", "a-file-for-the-music"])
def test_a_library_that_is_not_there_is_never_bound(cfg, monkeypatch, made):
    """Its record reads as absent then, which is not a library never bound.

    Even once a lock or a state write under the root has made the root again.
    """
    bind(cfg, MINE)
    root = Path(cfg.library.root)
    away = root.with_name("away")
    root.rename(away)
    if made != "nothing":
        (root / ".cratekit" / "local").mkdir(parents=True)
    if made == "a-file-for-the-music":
        (root / "Music").write_text("")
    factory = signed_in(monkeypatch, THEIRS)

    cause = refusal(lambda: provider_session.session_for(cfg))

    assert cause.reason == "library-volume-unmounted"
    assert cause.remediation.remedy is Remedy.MOUNT_LIBRARY_VOLUME
    assert not (root / ".cratekit" / "history").exists(), "the refusal wrote a record"
    if made == "nothing":
        assert not root.exists(), "the refusal made the missing root"
    assert account_binding.bound_notes() == ()
    assert factory.requests == LOGIN
    if made == "nothing":
        away.rename(root)
        _mismatch(refusal(lambda: provider_session.session_for(cfg)), THEIRS)


def test_a_library_that_is_not_there_is_never_released(cfg):
    bind(cfg, MINE)
    _hold(cfg, "playlist_pairs", {"version": 1, "pairs": {"a": {}}})
    root = Path(cfg.library.root)
    root.rename(root.with_name("away"))
    (root / ".cratekit" / "local").mkdir(parents=True)

    cause = refusal(lambda: account_binding.unbind(cfg))

    assert cause.reason == "library-volume-unmounted"
    assert recorded(cfg) is None  # still away, not removed
    assert (root.with_name("away") / ".cratekit").exists()


def test_only_the_bindings_own_refusals_park_a_job():
    from cratekit.core.cause import Scope, refuse

    def made(origin):
        return refuse("provider-account-mismatch", "x", scope=Scope.RUN, origin=origin)

    assert account_binding.parks(made(account_binding.ORIGIN))
    assert not account_binding.parks(made(("acquire",)))
    assert not account_binding.parks(made(("acquire", "vendored")))
    assert not account_binding.parks(made(("acquire", "account_binding", "more")))


def test_a_mismatch_on_an_adopted_binding_names_the_way_back(cfg, monkeypatch):
    _hold(cfg, "playlist_pairs", {"version": 1, "library_id": "x", "pairs": {"a": {}}})
    signed_in(monkeypatch, THEIRS)
    provider_session.session_for(cfg)
    provider_session.forget()
    signed_in(monkeypatch, MINE)

    cause = refusal(lambda: provider_session.session_for(cfg))

    assert cause.reason == "provider-account-mismatch"
    assert any("crate account rebind" in step for step in cause.remediation.steps)


def test_a_download_into_a_library_whose_root_is_not_there_refuses(cfg):
    settings = AdapterSettings.from_config(cfg)
    root = Path(cfg.library.root)
    root.rename(root.with_name("away"))

    class Session:
        user = SimpleNamespace(id=int(THEIRS))

    source = vendored._VendoredSource(settings, Path("unused"), session=Session())

    cause = refusal(source.authenticate)
    assert cause.reason == "library-volume-unmounted"
    assert account_binding.parks(CratekitError(cause))
    assert not root.exists()


def test_a_record_for_another_provider_is_a_mismatch(cfg, monkeypatch):
    bind(cfg, MINE)
    path = account_binding.where(cfg).record
    path.write_text(json.dumps({**json.loads(path.read_text()), "provider": "another"}))
    signed_in(monkeypatch, MINE)

    cause = refusal(lambda: provider_session.session_for(cfg))

    assert cause.reason == "provider-account-mismatch"


@pytest.mark.parametrize(
    "document",
    [
        {"version": 1, "provider": "tidal"},
        {"version": 1, "provider": "tidal", "account": 0},
        {"version": 2, "provider": "tidal", "account": "222"},
        ["tidal", "222"],
    ],
    ids=["no-account", "not-an-account", "another-version", "not-an-object"],
)
def test_a_record_naming_no_account_is_unreadable_and_never_bound_over(cfg, monkeypatch, document):
    path = account_binding.where(cfg).record
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document))
    signed_in(monkeypatch, THEIRS)

    cause = refusal(lambda: provider_session.session_for(cfg))

    assert cause.reason == "provider-account-record-unreadable"
    assert json.loads(path.read_text()) == document


def test_bytes_that_are_not_text_are_unreadable_never_raw(cfg):
    bind(cfg, MINE)
    account_binding.where(cfg).record.write_bytes(b"\xff\xfe{")
    _hold(cfg, "playlist_pairs", {})
    config.state_path("playlist_pairs", cfg).write_bytes(b"\xff\xfe{")

    cause = refusal(lambda: account_binding.read(account_binding.where(cfg).record))

    assert cause.reason == "provider-account-record-unreadable"
    assert account_binding.held_state(cfg) == ("playlist_pairs (unreadable)",)


def test_a_record_that_cannot_be_read_from_disk_is_unreadable(cfg, monkeypatch):
    path = account_binding.where(cfg).record
    path.mkdir(parents=True)
    signed_in(monkeypatch, THEIRS)

    cause = refusal(lambda: provider_session.session_for(cfg))

    assert cause.reason == "provider-account-record-unreadable"
    assert path.is_dir()


def test_a_first_open_that_lost_the_race_reads_the_winner_under_the_lock(cfg, monkeypatch):
    """Two first opens bind one account: the second reads again once it holds the lock."""
    import contextlib

    place = account_binding.where(cfg)
    real = account_binding._locked

    @contextlib.contextmanager
    def raced(where, doing):
        bind(cfg, THEIRS)  # the other open bound while this one waited
        with real(where, doing):
            yield

    monkeypatch.setattr(account_binding, "_locked", raced)

    cause = refusal(lambda: account_binding.require(place, MINE))

    assert cause.reason == "provider-account-mismatch"
    assert (cause.detail["recorded"], cause.detail["signed_in"]) == (THEIRS, MINE)
    assert recorded(cfg)["account"] == THEIRS
    assert account_binding.bound_notes() == ()


def test_a_bind_that_cannot_take_the_lock_refuses_and_writes_nothing(cfg, monkeypatch):
    class Unavailable:
        def __init__(self, path):
            self.path = path

        def __enter__(self):
            raise config.ConfigLockUnavailable(f"{self.path} is held")

        def __exit__(self, *exc):
            return False

    unavailable = Unavailable

    monkeypatch.setattr(config, "exclusive_lock", unavailable)

    cause = refusal(lambda: account_binding.require(account_binding.where(cfg), MINE))

    assert cause.reason == "provider-account-record-unreadable"
    assert recorded(cfg) is None


def test_a_reused_session_is_checked_again_for_another_library(cfg, tmp_path, monkeypatch):
    signed_in(monkeypatch, MINE)
    provider_session.session_for(cfg)
    other_root = tmp_path / "other"
    (other_root / "Music").mkdir(parents=True)
    (other_root / "db").mkdir(parents=True)
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(other_root))
    other = config.from_dict(valid_data(other_root, provider={"min_interval_s": 0.001}))
    bind(other, THEIRS)

    cause = refusal(lambda: provider_session.session_for(other))

    assert cause.detail["recorded"] == THEIRS
    assert cause.detail["signed_in"] == MINE


def test_the_account_cached_for_the_process_is_checked_for_another_library(
    cfg, tmp_path, monkeypatch
):
    signed_in(monkeypatch, MINE)
    account.resolve(cfg)
    other_root = tmp_path / "other"
    (other_root / "Music").mkdir(parents=True)
    (other_root / "db").mkdir(parents=True)
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(other_root))
    other = config.from_dict(valid_data(other_root, provider={"min_interval_s": 0.001}))
    bind(other, THEIRS)

    cause = refusal(lambda: account.resolve(other))

    assert cause.detail["recorded"] == THEIRS
    assert cause.detail["signed_in"] == MINE


def test_a_client_whose_login_did_not_say_is_asked_once(cfg, monkeypatch):
    """One call per process, through the client's own gated request seam."""
    asked: list[str] = []

    class Requests:
        def request(self, method, path):
            asked.append(f"{method} {path}")
            return Answer({"userId": int(MINE)})

    client = SimpleNamespace(user=None, request=Requests())
    assert account_binding.identify(client) == MINE
    assert asked == ["GET sessions"]
    assert account_binding.account_of(SimpleNamespace(user=SimpleNamespace(id=7))) == "7"
    assert account_binding.account_of(SimpleNamespace(user=SimpleNamespace(id=True))) is None
    assert account_binding.account_of(SimpleNamespace(user=SimpleNamespace(id=0))) is None


def test_the_held_session_asks_whose_it_is_once_per_process(cfg, monkeypatch):
    calls: list[str] = []

    def identify(client):
        calls.append("asked")
        return MINE

    monkeypatch.setattr(account_binding, "identify", identify)
    signed_in(monkeypatch, None)
    provider_session.session_for(cfg)
    provider_session.session_for(cfg)

    assert calls == ["asked"]


# ── The app identity ────────────────────────────────────────────────────────


def test_catalogue_lookups_under_the_app_are_not_checked(cfg, monkeypatch):
    """The app client is built with no record read, whoever the account is."""
    from cratekit.acquire import catalogue_api

    for name in catalogue_api.CREDENTIALS:
        secrets.set(str(name), "FAKE-app-value")
    monkeypatch.setattr(provider_session, "CATALOGUE_TRANSPORT_FACTORY", lambda: Transport())

    def unexpected(*args, **kwargs):
        raise AssertionError("the app client consulted the account binding")

    monkeypatch.setattr(account_binding, "require", unexpected)
    monkeypatch.setattr(account_binding, "read", unexpected)
    bind(cfg, MINE)
    built = provider_session.catalogue_client(
        SimpleNamespace(country_code="GB", user=SimpleNamespace(id=int(THEIRS))),
        gate=provider_session.provider_gate.Gate(),
    )

    assert built is not None


# ── Downloads ───────────────────────────────────────────────────────────────


def test_settings_from_a_library_carry_its_binding(cfg):
    settings = AdapterSettings.from_config(cfg)

    assert settings.binding == account_binding.where(cfg)


def test_a_download_is_never_made_under_another_account(cfg):
    bind(cfg, MINE)
    fetched: list[str] = []

    class Session:
        user = SimpleNamespace(id=int(THEIRS))

        def track(self, key):
            fetched.append(key)
            raise AssertionError("a track was asked for under another account")

    settings = AdapterSettings.from_config(cfg)
    source = vendored._VendoredSource(settings, Path("unused"), session=Session())

    _mismatch(refusal(source.authenticate), THEIRS)
    assert fetched == []


def test_a_download_under_the_recorded_account_goes_on(cfg):
    bind(cfg, MINE)

    class Session:
        user = SimpleNamespace(id=int(MINE))

    source = vendored._VendoredSource(
        AdapterSettings.from_config(cfg), Path("unused"), session=Session()
    )
    source.authenticate()


#: A token with a week to run takes 2.1.0's sessions path; one within a day, its refresh path.
_WEEK, _HOUR = 7 * 86400, 3600


def _streamrip(cfg, tmp_path, monkeypatch, answer: Any, *, left: float = _WEEK):
    """A streamrip source on a stand in shaped like 2.1.0, the provider answering ``answer``."""
    import time

    import tomli_w

    from cratekit.acquire import streamrip
    from tests import _streamrip_stand_in as stand_in

    provider = stand_in.Provider(accounts={} if answer is _REFUSED else {"token": answer})
    path = tmp_path / streamrip.CREDENTIAL_FILENAME
    path.write_text(tomli_w.dumps({
        "access_token": "token", "refresh_token": "refresh", "token_type": "Bearer",
        "expiry_time": time.time() + left,
    }))
    source = streamrip._StreamripSource(AdapterSettings.from_config(cfg), path)
    monkeypatch.setattr(source, "_load", lambda: stand_in.module(provider))
    return source, provider


#: The provider refusing the token outright.
_REFUSED = object()


def _track_calls(provider) -> list:
    from tests import _streamrip_stand_in as stand_in

    return stand_in.track_calls(provider)


@pytest.mark.parametrize("left", [_WEEK, _HOUR], ids=["sessions-path", "refresh-path"])
@pytest.mark.parametrize("account", [MINE, int(MINE)])
def test_streamrip_under_the_recorded_account_goes_on(cfg, tmp_path, monkeypatch, account, left):
    bind(cfg, MINE)
    source, provider = _streamrip(cfg, tmp_path, monkeypatch, account, left=left)
    source.authenticate()
    client = provider.clients[-1]
    assert account_binding.streamrip_account_of(client) == MINE
    assert _track_calls(provider) == []
    source.close()
    assert provider.sessions_closed >= 2, "the ask's session and the client's were left open"


@pytest.mark.parametrize("left", [_WEEK, _HOUR], ids=["sessions-path", "refresh-path"])
def test_streamrip_under_another_account_refuses_before_any_track_call(
    cfg, tmp_path, monkeypatch, left
):
    """On the refresh path too, where 2.1.0's own login checks nothing (R-2170)."""
    bind(cfg, MINE)
    source, provider = _streamrip(cfg, tmp_path, monkeypatch, THEIRS, left=left)
    _mismatch(refusal(source.authenticate), THEIRS)
    assert _track_calls(provider) == []
    assert provider.calls[0] == ("GET", "https://api.tidal.com/v1/sessions"), (
        "the provider was not asked whose the session is before the login"
    )


def test_streamrip_binds_an_unbound_library_to_its_account(cfg, tmp_path, monkeypatch):
    source, _ = _streamrip(cfg, tmp_path, monkeypatch, MINE, left=_HOUR)
    source.authenticate()
    assert recorded(cfg)["account"] == MINE


@pytest.mark.parametrize("left", [_WEEK, _HOUR], ids=["sessions-path", "refresh-path"])
@pytest.mark.parametrize(
    "answer", [_REFUSED, "", None, True, 0],
    ids=["refused", "empty", "none", "a-bool", "zero"],
)
def test_a_streamrip_session_the_provider_does_not_name_is_refused(
    cfg, tmp_path, monkeypatch, answer, left
):
    """Never the binding record standing in for the provider's answer (R-2168).

    On the refresh path streamrip's own login checks nothing, so only the
    adapter's refusal stands between an unnamed session and the library.
    """
    from cratekit.acquire import adapter

    bind(cfg, MINE)
    source, provider = _streamrip(cfg, tmp_path, monkeypatch, answer, left=left)
    with pytest.raises(adapter.AdapterAuthFailed) as excinfo:
        source.authenticate()
    assert excinfo.value.remedy is adapter.Remedy.REAUTHENTICATE_PROVIDER
    assert all(not client.logged_in for client in provider.clients), "a login ran unconfirmed"
    assert _track_calls(provider) == []


@pytest.mark.parametrize(
    "client",
    [
        SimpleNamespace(logged_in=False, config=SimpleNamespace(user_id=MINE)),
        SimpleNamespace(logged_in=True, config=SimpleNamespace(user_id="")),
        SimpleNamespace(logged_in=True, config=SimpleNamespace(user_id=None)),
        SimpleNamespace(logged_in=True, config=SimpleNamespace(user_id=True)),
        SimpleNamespace(logged_in=True),
        SimpleNamespace(logged_in="yes", config=SimpleNamespace(user_id=MINE)),
    ],
    ids=["not-logged-in", "empty", "none", "a-bool", "no-config", "logged-in-not-true"],
)
def test_a_streamrip_client_that_cannot_say_says_nothing(client):
    assert account_binding.streamrip_account_of(client) is None


# ── The rehearsal and the restore ───────────────────────────────────────────


def test_a_rehearsal_copy_under_another_account_refuses(cfg, tmp_path, monkeypatch):
    from cratekit.intake import rehearsal

    bind(cfg, MINE)
    copy_root = tmp_path / "copy"
    (copy_root / "Music").mkdir(parents=True)
    (copy_root / "db").mkdir(parents=True)
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(copy_root))
    copy = config.from_dict(valid_data(copy_root, provider={"min_interval_s": 0.001}))
    rehearsal._copy_library_state(cfg, copy)
    signed_in(monkeypatch, THEIRS)

    assert recorded(copy)["account"] == MINE
    _mismatch(refusal(lambda: provider_session.session_for(copy)), THEIRS)


def test_a_restore_never_rolls_the_binding_back(cfg):
    """SURVIVES rollback: outside the one directory a restore replaces."""
    entry = state_files.state_file(account_binding.RECORD_KEY)

    assert entry.snapshot is state_files.SnapshotRole.SURVIVES_ROLLBACK
    assert entry.root is state_files.StateRoot.LIBRARY
    path = config.state_path(account_binding.RECORD_KEY, cfg)
    assert not path.is_relative_to(config.library_coupled_dir(cfg))
    assert path.is_relative_to(config.library_history_dir(cfg))
    lock = state_files.state_file(account_binding.LOCK_KEY)
    assert lock.snapshot is state_files.SnapshotRole.NEVER_RESTORED


# ── Rebinding ───────────────────────────────────────────────────────────────


def _hold(cfg, key: str, document: dict) -> None:
    path = config.state_path(key, cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document))


def test_rebinding_with_account_state_held_refuses_and_names_it(cfg):
    bind(cfg, MINE)
    _hold(cfg, "playlist_pairs", {"version": 1, "library_id": "x", "pairs": {"a": {}}})
    _hold(cfg, "outbound_writes", {"version": 1, "playlists": {}, "hearts": {"1": "2"}})
    _hold(cfg, "sync_mark_record", {"version": 1, "marks": [], "taken": []})
    _hold(cfg, "source_watermarks", "not a document")  # type: ignore[arg-type]

    cause = refusal(lambda: account_binding.unbind(cfg))

    assert cause.reason == "provider-account-rebind-held"
    assert cause.detail["holding"] == [
        "playlist_pairs", "outbound_writes", "source_watermarks (unreadable)",
    ]
    assert recorded(cfg)["account"] == MINE


@pytest.mark.parametrize(
    ("key", "document"),
    [
        ("sync_mark_record", {"version": 1, "marks": [{"track": "1"}], "taken": []}),
        ("sync_mark_record", {"version": 1, "marks": [], "taken": [{"track": "1"}]}),
        ("outbound_writes", {"version": 1, "playlists": {"a": "b"}}),
        ("source_watermarks", {"version": 1, "sources": {"a": "b"}}),
        ("source_watermarks", None),
        ("outbound_writes", "dir"),
    ],
    ids=["marks", "taken", "playlists", "sources", "not-json", "unreadable"],
)
def test_each_holder_of_account_state_refuses_a_rebind(cfg, key, document):
    bind(cfg, MINE)
    path = config.state_path(key, cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    if document is None:
        path.write_text("{not json")
    elif document == "dir":
        path.mkdir()
    else:
        path.write_text(json.dumps(document))

    cause = refusal(lambda: account_binding.unbind(cfg))

    assert cause.reason == "provider-account-rebind-held"
    assert cause.detail["holding"] == [key if isinstance(document, dict) else f"{key} (unreadable)"]
    assert recorded(cfg)["account"] == MINE


def test_rebinding_an_empty_library_releases_it_for_the_next_open(cfg, monkeypatch):
    bind(cfg, MINE)
    _hold(cfg, "sync_mark_record", {"version": 1, "library_id": "x", "marks": [], "taken": []})

    removed, was = account_binding.unbind(cfg)

    assert removed and was.account == MINE
    assert recorded(cfg) is None
    signed_in(monkeypatch, THEIRS)
    provider_session.session_for(cfg)
    assert recorded(cfg)["account"] == THEIRS


def test_a_first_binding_over_held_state_adopts_it_and_says_how_to_undo_it(cfg, monkeypatch):
    _hold(cfg, "playlist_pairs", {"version": 1, "library_id": "x", "pairs": {"a": {}}})
    _hold(cfg, "outbound_writes", {"version": 1, "hearts": {"1": "2"}})
    signed_in(monkeypatch, THEIRS)

    provider_session.session_for(cfg)

    assert recorded(cfg)["account"] == THEIRS
    assert recorded(cfg)["adopted"] == ["playlist_pairs", "outbound_writes"]
    (note,) = account_binding.bound_notes()
    assert "playlist_pairs, outbound_writes" in note and "crate account rebind" in note


def test_an_adopted_binding_can_be_released_while_its_state_is_held(cfg, monkeypatch):
    """The way back from a first binding taken under the wrong login."""
    _hold(cfg, "playlist_pairs", {"version": 1, "library_id": "x", "pairs": {"a": {}}})
    signed_in(monkeypatch, THEIRS)
    provider_session.session_for(cfg)
    provider_session.forget()

    assert account_binding.assert_unheld(cfg) == ("playlist_pairs",)
    removed, was = account_binding.unbind(cfg)

    assert removed and was.account == THEIRS and was.adopted == ("playlist_pairs",)
    signed_in(monkeypatch, MINE)
    provider_session.session_for(cfg)
    assert recorded(cfg)["account"] == MINE


def test_a_binding_that_wrote_its_own_state_is_never_released_over_it(cfg, monkeypatch):
    signed_in(monkeypatch, MINE)
    provider_session.session_for(cfg)
    _hold(cfg, "playlist_pairs", {"version": 1, "library_id": "x", "pairs": {"a": {}}})

    cause = refusal(lambda: account_binding.unbind(cfg))

    assert cause.reason == "provider-account-rebind-held"
    assert recorded(cfg)["account"] == MINE


def test_held_state_with_no_record_is_named_without_claiming_a_binding(cfg):
    _hold(cfg, "playlist_pairs", {"version": 1, "pairs": {"a": {}}})

    cause = refusal(lambda: account_binding.assert_unheld(cfg))

    assert cause.reason == "provider-account-rebind-held"
    assert "bound to" not in cause.message


def test_a_record_whose_adopted_state_is_not_a_list_is_unreadable(cfg):
    bind(cfg, MINE)
    path = account_binding.where(cfg).record
    path.write_text(json.dumps({**json.loads(path.read_text()), "adopted": "playlist_pairs"}))

    cause = refusal(lambda: account_binding.read(path))

    assert cause.reason == "provider-account-record-unreadable"


# ── Every road to the account passes the check ─────────────────────────────

SRC = Path(__file__).resolve().parents[1] / "src" / "cratekit"


@functools.cache
def _trees() -> tuple[tuple[Path, ast.AST], ...]:
    """Every product module but the vendored tree, parsed once for the run."""
    return tuple(
        (path, ast.parse(path.read_text(encoding="utf-8")))
        for path in sorted(SRC.rglob("*.py"))
        if "_vendor" not in path.parts
    )


@functools.cache
def _every_call() -> tuple[tuple[str, Path, ast.Call], ...]:
    found = []
    for path, tree in _trees():
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                func = node.func
                called = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)
                if called:
                    found.append((called, path.relative_to(SRC), node))
    return tuple(found)


def _calls(name: str) -> list[tuple[Path, ast.Call]]:
    return [(path, node) for called, path, node in _every_call() if called == name]


def test_every_login_in_the_product_is_followed_by_the_check():
    """The two login sites are the only ones, and each function that logs in checks."""
    logins = {str(path) for path, _ in _calls("load_oauth_session")}
    logins |= {str(path) for path, _ in _calls("login_token")}
    logins |= {str(path) for path, _ in _calls("login")}
    assert logins == {
        "acquire/provider_session.py", "acquire/vendored.py", "acquire/streamrip.py",
    }
    checked = {str(path) for path, _ in _calls("require")}
    assert logins - {"acquire/provider_session.py"} <= checked
    # The account session is built only by the login, and only session_for logs in for a verb.
    assert {str(path) for path, _ in _calls("_login")} == {"acquire/provider_session.py"}
    assert {str(path) for path, _ in _calls("client_session")} == set()


def test_every_verb_that_opens_the_account_hands_its_library():
    """Walk the registry: each verb module reaches the account only through the two
    resolves or a download's settings, and every opener passes a config."""
    from cratekit.cli import registry_state  # noqa: F401 - the registry loads its entries
    from cratekit.cli.registry import ENTRIES

    forbidden = {"CLIENT_FACTORY", "client_session", "_login", "load_oauth_session", "tidalapi"}
    trees = dict(_trees())
    for entry in ENTRIES:
        tree = trees[SRC.joinpath(*entry.module.split(".")[1:]).with_suffix(".py")]
        names = {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
        names |= {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
        assert not names & forbidden, (entry.name, names & forbidden)
    for path, call in _calls("session_for") + _calls("open_account") + _calls("open_catalogue"):
        assert call.args or call.keywords, f"{path} opens the account with no library"


# ── The rebind verb, through the dispatcher ────────────────────────────────


def _drive(argv: list[str]) -> tuple[int, dict]:
    import io

    from cratekit import cli

    out, err = io.StringIO(), io.StringIO()
    code = cli.run(["--output", "json", *argv], stdout=out, stderr=err)
    return code, json.loads(out.getvalue())


@pytest.fixture
def saved(cfg):
    config.save(cfg)
    config.reset_cache()
    yield cfg
    config.reset_cache()


def _rebind_through_the_gate(option: str) -> tuple[int, dict]:
    from cratekit.core.exit_codes import ExitCode

    code, refused = _drive(["account", "rebind"])
    assert code == ExitCode.DECISION_REQUIRED, refused
    run = refused["run_id"]
    answered, _ = _drive(["run", "decide", run, "account.rebind.confirm", option, "--actor", "a-person"])
    assert answered == 0
    return _drive(["--run", run, "account", "rebind"])


def test_rebinding_with_nobody_at_a_terminal_refuses(saved, monkeypatch):
    from cratekit.core import session

    monkeypatch.setattr(session, "has_controlling_terminal", lambda: False)
    bind(saved, MINE)

    code, envelope = _drive(["account", "rebind"])

    assert envelope["cause"]["reason"] == "provider-account-rebind-no-terminal"
    assert code != 0
    assert recorded(saved)["account"] == MINE


def test_rebinding_at_a_terminal_through_the_gate_releases_the_library(saved, monkeypatch):
    from cratekit.core import session

    monkeypatch.setattr(session, "has_controlling_terminal", lambda: True)
    bind(saved, MINE)

    code, envelope = _rebind_through_the_gate("rebind")

    assert code == 0, envelope
    assert envelope["data"]["summary"]["released"]["account"] == MINE
    assert recorded(saved) is None


def test_an_abort_at_the_gate_keeps_the_binding(saved, monkeypatch):
    from cratekit.core import session

    monkeypatch.setattr(session, "has_controlling_terminal", lambda: True)
    bind(saved, MINE)

    code, envelope = _rebind_through_the_gate("abort")

    assert code == 0, envelope
    assert envelope["data"]["summary"]["aborted"] is True
    assert recorded(saved)["account"] == MINE


def test_rebinding_with_pairs_held_refuses_before_its_question_and_names_them(saved, monkeypatch):
    from cratekit.core import session

    monkeypatch.setattr(session, "has_controlling_terminal", lambda: True)
    bind(saved, MINE)
    _hold(saved, "playlist_pairs", {"version": 1, "pairs": {"a": {}}})

    code, envelope = _drive(["account", "rebind"])

    assert envelope["cause"]["reason"] == "provider-account-rebind-held"
    assert envelope["cause"]["detail"]["holding"] == ["playlist_pairs"]
    assert recorded(saved)["account"] == MINE


def test_a_person_releasing_an_adopted_binding_is_shown_what_it_holds(saved, monkeypatch):
    from cratekit.core import session

    monkeypatch.setattr(session, "has_controlling_terminal", lambda: True)
    _hold(saved, "playlist_pairs", {"version": 1, "pairs": {"a": {}}})
    place = account_binding.where(saved)
    place.record.parent.mkdir(parents=True, exist_ok=True)
    place.record.write_text(json.dumps({
        "version": 1, "provider": "tidal", "account": THEIRS,
        "bound_at": "2026-11-30T00:00:00+00:00", "adopted": ["playlist_pairs"],
    }))

    code, refused = _drive(["account", "rebind"])
    assert refused["cause"]["detail"]["shown"]["holding"] == ["playlist_pairs"], refused
    code, envelope = _rebind_through_the_gate("rebind")

    assert code == 0, envelope
    assert envelope["data"]["summary"]["released"]["adopted"] == ["playlist_pairs"]
    assert recorded(saved) is None


def test_the_rebind_gate_is_never_answered_inline(saved, monkeypatch):
    from cratekit.core import session

    monkeypatch.setattr(session, "has_controlling_terminal", lambda: True)
    bind(saved, MINE)

    code, envelope = _drive(["-d", "account.rebind.confirm=rebind", "account", "rebind"])

    assert code != 0, envelope
    assert recorded(saved)["account"] == MINE


def test_a_run_that_bound_its_library_says_so_in_its_envelope(saved, monkeypatch):
    """Through the dispatcher: the bind is a warning on the run's own answer."""
    from cratekit.cli.output import load_config
    from cratekit.cli.verbs import account as account_verb

    signed_in(monkeypatch, MINE)

    def opens(ctx, **kwargs):
        del kwargs
        provider_session.session_for(load_config(("tests",)))
        return ctx.envelope(data={"checks": [], "summary": {}})

    monkeypatch.setattr(account_verb, "rebind", opens)

    code, envelope = _drive(["account", "rebind"])

    assert code == 0, envelope
    (bound,) = [entry for entry in envelope["warnings"] if entry["code"] == account_binding.BOUND]
    assert MINE in bound["message"]


def test_an_unreadable_record_can_be_removed_by_a_person(saved, monkeypatch):
    from cratekit.core import session

    monkeypatch.setattr(session, "has_controlling_terminal", lambda: True)
    place = account_binding.where(saved)
    place.record.parent.mkdir(parents=True, exist_ok=True)
    place.record.write_text("{not json")

    code, envelope = _rebind_through_the_gate("rebind")

    assert code == 0, envelope
    assert envelope["data"]["summary"]["released"] == "unreadable"
    assert not place.record.exists()


# ── Doctor and the login ───────────────────────────────────────────────────


def _doctor(cfg):
    from cratekit.cli import doctor_keys
    from cratekit.cli.doctor_model import _Inputs

    return doctor_keys._check_account_binding(_Inputs(cfg, None, probes=None))


def test_doctor_says_an_unbound_library_is_a_note(cfg):
    found = _doctor(cfg)

    assert found.status.value == "info"
    assert "not yet bound" in found.detail


def test_doctor_never_calls_a_library_that_is_not_there_unbound(cfg):
    bind(cfg, MINE)
    root = Path(cfg.library.root)
    root.rename(root.with_name("away"))

    finding = _doctor(cfg)

    assert finding.status.value == "info"
    assert finding.detail.startswith("not asserted")
    assert "not yet bound" not in finding.detail


def test_doctor_reports_the_recorded_account_and_whether_the_session_matches(cfg, monkeypatch):
    signed_in(monkeypatch, MINE)
    provider_session.session_for(cfg)

    found = _doctor(cfg)
    assert found.status.value == "ok"
    assert MINE in found.detail

    provider_session.forget()
    signed_in(monkeypatch, THEIRS)
    refusal(lambda: provider_session.session_for(cfg))
    found = _doctor(cfg)
    assert found.status.value == "fail"
    assert MINE in found.detail and THEIRS in found.detail
    assert found.remedy is Remedy.REAUTHENTICATE_PROVIDER


def test_recording_a_session_again_forgets_which_account_it_was(cfg, tmp_path, monkeypatch):
    from cratekit import cli

    signed_in(monkeypatch, MINE)
    provider_session.session_for(cfg)
    assert account_binding.seen() == (MINE, True)
    token = tmp_path / "token.json"
    token.write_text(json.dumps(STORED))

    import io

    code = cli.run(
        ["--output", "json", "login", "provider-session", "--from-file", str(token)],
        stdout=io.StringIO(), stderr=io.StringIO(),
    )

    assert code == 0
    assert account_binding.seen() == (None, False)
    found = _doctor(cfg)
    assert found.status.value == "info" and "has not signed in" in found.detail


def test_an_unreadable_record_fails_doctor(cfg):
    place = account_binding.where(cfg)
    place.record.parent.mkdir(parents=True, exist_ok=True)
    place.record.write_text("[]")

    found = _doctor(cfg)

    assert found.status.value == "fail"
