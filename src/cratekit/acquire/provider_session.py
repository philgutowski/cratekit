"""The adapter is the sole owner of the provider credential (R4, plan U14.5).

The keychain is the system of record. For one invocation, or one drive of a job
(U274), the session is materialised into a private file (P1) that is erased on every
exit path, and a validated refresh goes back to the keychain. The catalogue and the
account share one login per process through :func:`session_for` (U261), and a
refresh the keychain cannot take never fails that login (R-1694). A refresh the
shared item holds back is kept in this Python's own item and read first while it
is a refresh of what the shared item holds (U1165).
"""

from __future__ import annotations

import hashlib
import importlib
import json
import os
import re
import shutil
import stat
import tempfile
import tomllib
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import tomli_w

from cratekit.acquire import account_binding
from cratekit.acquire.adapter import AdapterAuthFailed, AdapterBroken, AdapterError, Remedy
from cratekit.core import config, provider_gate, secrets
from cratekit.core.cause import CratekitError, answered_status, failure_links

#: Fields that make a session blob usable; a write back missing all of them is a
#: truncated file and must never replace a good keychain entry.
SESSION_FIELDS = ("access_token", "refresh_token", "token_type", "expiry_time")


@dataclass(frozen=True, slots=True)
class Codec:
    """How one tool expects its credential file encoded; the keychain keeps one blob."""

    name: str
    dumps: Callable[[dict], bytes]
    loads: Callable[[str], object]


JSON = Codec(
    name="json", dumps=lambda payload: json.dumps(payload, sort_keys=True).encode("utf-8"),
    loads=json.loads,
)

TOML = Codec(name="toml", dumps=lambda payload: tomli_w.dumps(payload).encode("utf-8"),
             loads=tomllib.loads)


@dataclass(frozen=True, slots=True)
class SessionScope:
    """The live, private token file for one invocation, or one drive (U274)."""

    #: The private directory holding it. Erased whole when the scope closes.
    directory: Path
    #: The file the wrapped tool reads and rewrites.
    path: Path
    #: The session the keychain held at open, for the write back. Never in a repr.
    stored: Any = field(default=None, repr=False, compare=False)
    #: Whether :attr:`stored` is this Python's own copy rather than the shared item (U1165).
    own: bool = False


#: The name every token directory starts with, followed by the process id (U274).
SESSION_PREFIX = "cratekit-session-"

#: A token directory this build made; one named any other way is never swept.
_OWNED_BY = re.compile(rf"^{re.escape(SESSION_PREFIX)}([1-9][0-9]*)-[A-Za-z0-9_]+$")


def _gone(pid: int) -> bool:
    """Whether no process has this id; only "no such process" is gone, so the sweep
    never removes a live run's file."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    except (OSError, OverflowError, ValueError):
        # Another account's process, or an id no process can have, which only
        # a directory someone else named could carry: never proven gone.
        return False
    return False


def sweep_orphans(root: Path | None = None) -> tuple[Path, ...]:
    """Remove token directories whose process is gone, and return them (U274).

    Only a real directory this account owns, named in this build's form, goes.
    """
    base = Path(root) if root is not None else Path(tempfile.gettempdir())
    try:
        entries = list(base.iterdir())
    except OSError:
        return ()
    account = os.getuid()
    removed: list[Path] = []
    for entry in entries:
        owned = _OWNED_BY.match(entry.name)
        if owned is None or not _gone(int(owned.group(1))):
            continue
        try:
            info = entry.lstat()
        except OSError:
            continue
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != account:
            continue
        shutil.rmtree(entry, ignore_errors=True)
        removed.append(entry)
    return tuple(removed)


#: The warning a report carries when a refreshed session could not be stored (U274,
#: R-1694).
SESSION_NOT_STORED = "provider-session-not-stored"

#: What storing a refreshed session can meet that is not a defect; anything else raises.
STORE_FAILURES: tuple[type[BaseException], ...] = (
    secrets.CredentialError,
    CratekitError,
    OSError,
)

#: The class of each store failure a login met, with its Security status when one
#: refused it (U1052), in order (R-1694). Only appended to, so the dispatcher diffs
#: it per verb; never the words, written for a person.
_UNSTORED: list[str] = []


def importable(module: str) -> bool:
    """Whether this build can import ``module``, reading no credential."""
    try:
        importlib.import_module(module)
    except ImportError:
        return False
    return True


def failure_label(exc: BaseException) -> str:
    """A store failure as a warning names it: its class, and the keychain's
    Security status when one refused it (U1052), never its words."""
    status = getattr(exc, "status", None)
    name = type(exc).__name__
    return name if status is None else f"{name} with Security status {status}"


def unstored() -> tuple[str, ...]:
    """The class of every store failure a login in this process met, in order."""
    return tuple(_UNSTORED)


def _to_auth_failure(exc: secrets.CredentialError) -> AdapterAuthFailed | AdapterBroken:
    """Translate a credential failure: no keychain is broken, a bad entry is auth."""
    if isinstance(exc, secrets.CredentialBackendUnavailable):
        return AdapterBroken(str(exc), remedy=Remedy.REPAIR_CREDENTIAL_STORE)
    return AdapterAuthFailed(str(exc), remedy=Remedy.REAUTHENTICATE_PROVIDER)


#: The own item's two fields (U1165): the digest of the shared session it is a
#: refresh of, and the session itself.
OWN_BASE = "base"
OWN_SESSION = "session"


def _digest(payload: Any) -> str | None:
    """The digest of what ``secrets.set_json`` would store, never the value."""
    canonical = _canonical(payload)
    if canonical is None:
        return None
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _own(name: str, shared: dict) -> dict | None:
    """This Python's kept refresh of ``shared``, or None (U1165).

    None for an own copy that is absent, refused, unreadable, carries no
    session field, or is stale: a refresh of a session other than the one the
    shared item holds now, as after a ``crate login``.
    """
    raw = secrets.get_own(name)
    if raw is None:
        return None
    try:
        kept = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(kept, dict):
        return None
    base = _digest(shared)
    if base is None or kept.get(OWN_BASE) != base:
        return None
    session = kept.get(OWN_SESSION)
    if not isinstance(session, dict) or not any(name in session for name in SESSION_FIELDS):
        return None
    return session


def freshest(name: str = secrets.Credential.PROVIDER_SESSION) -> tuple[dict, dict]:
    """The session to start from and the shared one it is read against (U1165).

    This Python's own copy while it is a refresh of the shared item, else the
    shared item. Raises as ``secrets.get_json`` does, so with no shared session
    nothing is read from an own copy.
    """
    shared = secrets.get_json(name)
    kept = _own(str(name), shared)
    return (shared if kept is None else kept), shared


def unstored_remedy(name: str = secrets.Credential.PROVIDER_SESSION) -> str:
    """What to do about a refresh kept nowhere, said beside its warning (U1165)."""
    if not secrets.keeps_own():
        return "install a keychain backend this Python can write to, so the next refresh is kept"
    return (
        f"if it repeats, unlock the login keychain at the Mac, or delete this "
        f"Python's own copy, the keychain item {secrets.own_name(str(name))!r}, so "
        f"the next refresh adds it afresh"
    )


@contextmanager
def materialised_session(
    name: str = secrets.Credential.PROVIDER_SESSION, *, filename: str = "session.json",
    codec: Codec = JSON, unstored: Callable[[BaseException], None] | None = None,
    fallback: bool = False,
) -> Iterator[SessionScope]:
    """Yield a private, short-lived file holding the stored provider session.

    The session is this Python's own copy while it is a refresh of the shared
    item, else the shared one (U1165); ``fallback`` starts from the shared one
    and replaces the own copy with what the login holds, after the provider
    refused the own copy.

    ``unstored``, when given, receives a write back failure of :data:`STORE_FAILURES`
    instead of it raising (R-1694); an exception from the body is never caught.
    """
    try:
        if fallback:
            shared = secrets.get_json(name)
            payload = shared
        else:
            payload, shared = freshest(name)
    except secrets.CredentialError as exc:
        raise _to_auth_failure(exc) from exc

    # What a killed process left behind goes first (U274).
    sweep_orphans()
    # mkdtemp creates at 0700 already; the private writer re-asserts it (P1).
    directory = Path(tempfile.mkdtemp(prefix=f"{SESSION_PREFIX}{os.getpid()}-"))
    path = directory / filename
    try:
        config.atomic_write_bytes(codec.dumps(payload), path, mode=config.PRIVATE_FILE_MODE)
        yield SessionScope(directory=directory, path=path, stored=payload, own=payload is not shared)
        if unstored is None:
            write_back(name, path, codec=codec, stored=payload, shared=shared, replace_own=fallback)
        else:
            try:
                write_back(
                    name, path, codec=codec, stored=payload, shared=shared, replace_own=fallback,
                )
            except STORE_FAILURES as exc:
                unstored(exc)
    finally:
        # Unconditional: a run that raised is the likeliest to leave a token.
        shutil.rmtree(directory, ignore_errors=True)


def _tidalapi_client() -> Any:
    """A fresh, unauthenticated client, imported late so the downloader skips it."""
    import tidalapi  # noqa: PLC0415 - deferred on purpose, see docstring

    return tidalapi.Session()


#: How :func:`client_session` builds its unauthenticated client, looked up at call
#: time so the conftest guard can replace it and no test reaches the live provider.
CLIENT_FACTORY: Callable[[], Any] = _tidalapi_client


#: Response statuses that mean the provider judged the credential; any other login
#: failure says nothing about the session.
REJECTED_STATUSES = frozenset({400, 401, 403})


class ProviderUnavailable(AdapterError):
    """The login could not be ASKED, as distinct from being refused."""

    remedy = Remedy.RETRY_LATER


def _rejected(exc: BaseException) -> bool:
    """Whether a login failure is the provider refusing this session (R-1305)."""
    for link, declared in failure_links(exc):
        if answered_status(link) in REJECTED_STATUSES:
            return True
        if declared and type(link).__name__ == "AuthenticationError":
            return True
    return False


def _epoch(value: Any) -> Any:
    """An expiry the session file can hold: a datetime as epoch, naive read as UTC."""
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.timestamp()
    return value


def client_session(
    name: str = secrets.Credential.PROVIDER_SESSION, *, gate: provider_gate.Gate | None = None,
) -> Any:
    """An authenticated provider client, built from the stored session.

    The gate is asked first and attached before login (R-705). PKCE always, since a
    device flow session was served lossy audio (R-210). A refresh the keychain cannot
    take is noted, not failed (R-1694). A verb takes :func:`session_for` instead.
    """
    return _login(name, gate or provider_gate.Gate())[0]


class _OwnRefused(Exception):
    """The provider refused this Python's own copy, so the shared one is tried (U1165)."""


def _login(name: str, gate: provider_gate.Gate) -> tuple[Any, dict]:
    """:func:`client_session`'s login, and the session the keychain holds for its
    client: the refresh written back, or the stored one when it could not be (R-1694).

    A refusal of this Python's own copy logs in from the shared item instead, as
    before the own copy existed, and replaces the refused copy (U1165)."""
    try:
        return _login_from(name, gate, fallback=False)
    except _OwnRefused:
        return _login_from(name, gate, fallback=True)


def _login_from(name: str, gate: provider_gate.Gate, *, fallback: bool) -> tuple[Any, dict]:
    gate.assert_open()
    failed: list[BaseException] = []
    with materialised_session(name, unstored=failed.append, fallback=fallback) as scope:
        try:
            client, refreshed, stored = _open(scope, gate)
        except AdapterAuthFailed as exc:
            if scope.own:
                raise _OwnRefused from exc
            raise
        # Only a changed session is written, so a file that cannot be written is
        # never reported over a session with nothing to store.
        if _canonical(refreshed) != _canonical(stored):
            try:
                config.atomic_write_bytes(
                    JSON.dumps(refreshed), scope.path, mode=config.PRIVATE_FILE_MODE
                )
            except OSError as exc:
                failed.append(exc)
    if failed:
        _UNSTORED.extend(failure_label(exc) for exc in failed)
        return client, stored
    return client, refreshed


def _open(scope: SessionScope, gate: provider_gate.Gate) -> tuple[Any, dict, dict]:
    """Log a client in from the scope's file: the client, its session, and the file's."""
    stored = JSON.loads(scope.path.read_text(encoding="utf-8"))
    if not isinstance(stored, dict) or not stored.get("access_token"):
        raise AdapterAuthFailed(
            "the stored provider session carries no access token",
            remedy=Remedy.REAUTHENTICATE_PROVIDER,
        )
    client = CLIENT_FACTORY()
    gate.attach(client)
    try:
        authorised = client.load_oauth_session(
            stored.get("token_type") or "Bearer",
            stored["access_token"],
            stored.get("refresh_token"),
            stored.get("expiry_time"),
            is_pkce=True,
        )
    except CratekitError:
        # The gate's own refusal passes through as itself (R-705).
        raise
    except Exception as exc:  # noqa: BLE001 - translated, never swallowed
        if _rejected(exc):
            raise AdapterAuthFailed(
                f"the provider rejected the stored session ({exc})",
                remedy=Remedy.REAUTHENTICATE_PROVIDER,
            ) from exc
        raise ProviderUnavailable(
            f"the provider could not be reached to open the stored session ({exc})",
            remedy=Remedy.RETRY_LATER,
        ) from exc
    if not authorised:
        raise AdapterAuthFailed(
            "the stored provider session is no longer valid",
            remedy=Remedy.REAUTHENTICATE_PROVIDER,
        )
    refreshed = dict(stored)
    for session_field in SESSION_FIELDS:
        value = getattr(client, session_field, None)
        if value is not None:
            refreshed[session_field] = _epoch(value)
    return client, refreshed, stored


#: Statuses that judge the session on a call after login; 400 there is about the
#: read, not the token (``account.SESSION_REFUSED_STATUSES`` matches).
SESSION_REFUSED_STATUSES = frozenset({401, 403})


@dataclass(eq=False, slots=True)
class HeldSession:
    """The logged in session one process shares between its openers, by identity (U261)."""

    #: The keychain entry it was opened from.
    name: str
    #: The gate settings it was opened under; other settings open their own session.
    settings: provider_gate.GateSettings
    #: The gate the client is attached to.
    gate: provider_gate.Gate
    #: The logged in provider client, out of the repr since it carries the tokens.
    client: Any = field(repr=False)
    #: The bytes the keychain holds for this client, which a reuse compares against.
    blob: str = field(repr=False)
    #: The account the login answered with (U976), asked at most once per process.
    account: str | None = None
    #: Whether :attr:`account` has been read, so a client that did not say is asked once.
    identified: bool = False


def _held_to(session: HeldSession, cfg: Any) -> None:
    """Hold the library to the account this session signed in as (U976).

    Every opener reaches it, on a fresh login and on every reuse, before the
    session is handed out, so nothing lists, reads or writes on another
    account. The account is read off the login's own answer, or asked once.
    """
    place = account_binding.where(cfg)
    if place is None:
        return
    if not session.identified:
        session.account = account_binding.identify(session.client)
        session.identified = True
    account_binding.require(place, session.account)


#: The session this process holds, or None.
_HELD: HeldSession | None = None


def held() -> HeldSession | None:
    """The session this process holds, if any."""
    return _HELD


def forget() -> None:
    """Drop the held session, so the next :func:`session_for` logs in again."""
    global _HELD
    _HELD = None


def drop(session: HeldSession) -> None:
    """Drop ``session`` only if it is still the held one."""
    global _HELD
    if _HELD is session:
        _HELD = None


def _watch(session: HeldSession) -> None:
    """Drop ``session`` the moment the provider refuses it on any account call."""
    transport = getattr(session.client, "request_session", None)
    send = getattr(transport, "request", None)
    if not callable(send):
        return

    def watched(method: Any, url: Any, *args: Any, **kwargs: Any) -> Any:
        try:
            response = send(method, url, *args, **kwargs)
        except Exception as exc:
            if answered_status(exc) in SESSION_REFUSED_STATUSES:
                drop(session)
            raise
        if getattr(response, "status_code", None) in SESSION_REFUSED_STATUSES:
            drop(session)
        return response

    transport.request = watched


def hold_to(cfg: Any) -> None:
    """Hold ``cfg``'s library to the held session's account (U976), for an opener
    that reuses what it built over the held session rather than asking
    :func:`session_for` again. A file read, plus the one question of whose the
    session is when the held session has not yet been asked."""
    current = _HELD
    if current is not None:
        _held_to(current, cfg)


def session_for(cfg: Any = None, name: str = secrets.Credential.PROVIDER_SESSION) -> HeldSession:
    """The process's logged in session, opened once and reused (U261).

    A reuse asks the gate and reads the keychain once, reusing the client only while
    the keychain holds the session it was opened from. Both the open and every reuse hold ``cfg``'s library to the account
    the session signed in as (U976), so a verb never checks for itself.
    """
    global _HELD
    settings = (
        provider_gate.GateSettings.from_config(cfg)
        if cfg is not None
        else provider_gate.GateSettings()
    )
    current = _HELD
    if current is not None and current.name == str(name) and current.settings == settings:
        current.gate.assert_open()
        try:
            stored, _shared = freshest(name)
        except secrets.CredentialError as exc:
            drop(current)
            raise _to_auth_failure(exc) from exc
        if _canonical(stored) == current.blob:
            _held_to(current, cfg)
            return current
    forget()
    gate = provider_gate.Gate(settings)
    client, refreshed = _login(name, gate)
    blob = _canonical(refreshed)
    opened = HeldSession(
        name=str(name), settings=settings, gate=gate, client=client,
        blob=blob if blob is not None else "",
    )
    # Checked before any account call (U976); a refusal, like a failed login,
    # holds nothing.
    _held_to(opened, cfg)
    _watch(opened)
    _HELD = opened
    return opened


def captured(client: Any, stored: Any) -> dict | None:
    """The stored session with the client's changed token fields over it, or None (U274)."""
    if not isinstance(stored, dict):
        return None
    refreshed = dict(stored)
    for name in SESSION_FIELDS:
        value = getattr(client, name, None)
        if value is None:
            continue
        value = _epoch(value)
        if value != stored.get(name):
            refreshed[name] = value
    return refreshed


def _canonical(payload: Any) -> str | None:
    """The bytes ``secrets.set_json`` would store, or None when it cannot encode."""
    try:
        return json.dumps(payload, sort_keys=True)
    except (TypeError, ValueError):
        return None


def write_back(
    name: str, path: Path, *, codec: Codec = JSON, stored: dict | None = None,
    shared: dict | None = None, replace_own: bool = False,
) -> bool:
    """Return a refreshed session to the keychain, or leave it alone; True when written.

    An unreadable file keeps the last good credential, and an unchanged one is not
    written (U261). A refresh the shared item holds back is kept in this Python's
    own copy, read against ``shared`` (U1165), and ``replace_own`` writes the own
    copy even for an unchanged session, replacing one the provider refused.
    """
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        return False
    try:
        refreshed = codec.loads(raw)
    except Exception:  # noqa: BLE001 - every codec fails differently; none may raise out
        return False
    if not isinstance(refreshed, dict):
        return False
    if not any(field in refreshed for field in SESSION_FIELDS):
        return False
    if stored is not None:
        unchanged = _canonical(refreshed)
        if unchanged is not None and unchanged == _canonical(stored):
            if not replace_own or shared is None:
                return False
            _keep_own(name, refreshed, shared)
            return True
    try:
        # A refresh, never changing an item another recorded Python reads (U1061).
        secrets.set_json(name, refreshed, refresh=True)
    except secrets.KeychainSaveHeld:
        if shared is None:
            raise
        _keep_own(name, refreshed, shared)
    return True


def _keep_own(name: str, session: dict, shared: dict) -> None:
    """Keep ``session`` in this Python's own copy, as a refresh of ``shared`` (U1165)."""
    kept = {OWN_BASE: _digest(shared), OWN_SESSION: session}
    secrets.set_own(name, json.dumps(kept, sort_keys=True))


__all__ = [
    "CLIENT_FACTORY", "HeldSession", "JSON", "REJECTED_STATUSES",
    "SESSION_FIELDS", "SESSION_REFUSED_STATUSES", "TOML", "Codec", "ProviderUnavailable",
    "SessionScope", "SESSION_NOT_STORED", "SESSION_PREFIX", "STORE_FAILURES", "answered_status",
    "OWN_BASE", "OWN_SESSION",
    "captured", "client_session", "drop", "failure_label", "failure_links",
    "forget", "freshest", "held", "hold_to", "unstored_remedy",
    "materialised_session", "session_for", "sweep_orphans", "unstored", "write_back",
]
