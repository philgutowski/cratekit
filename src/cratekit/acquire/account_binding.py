"""A library bound to the streaming account its account state describes (U976).

The record is one library state entry, ``provider_account``: the provider and
the account's own id as the provider gives it, and nothing else about the
person. It is checked where an account login completes, never per verb:
``provider_session.session_for``, which every account and catalogue opener
reaches, and a download source's ``authenticate``, which logs in through the
tool's own session. A verb added later is covered without knowing about it.

An absent record is bound by the first account session that opens, and the run
says so, but only with the library's music folder in place: a library that is
not there reads as no record, which is not a library that was never bound. The
music folder, not the root, since a lock or a state write under the root makes
the root and nothing makes the music folder. A library
that already held account state when it was bound records which, as adopted,
since nothing proved that state was this account's. A present one refuses any other account, and a session that does not
say whose it is, before any call that lists, reads or writes. An unreadable
record refuses and is never bound over, since a record that could not be read
is not a record that is absent. The app identity is never bound or checked.

Rebinding is :func:`unbind`, a person's act at ``crate account rebind``, which
refuses while any account state is held, except over an adopted binding, so a
first binding taken under the wrong login has a way back.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cratekit.core import config, secrets
from cratekit.core.cause import CratekitError, Scope, refuse
from cratekit.core.exit_codes import Remedy

logger = logging.getLogger(__name__)

#: The only provider an account session is opened for today.
PROVIDER = "tidal"

#: The library entry the record lives in, and its lock.
RECORD_KEY = "provider_account"
LOCK_KEY = "provider_account_lock"

#: The installation note of which account the stored session last signed in as,
#: so doctor answers whether it matches with no provider call.
SEEN_KEY = "provider_account_seen"

#: Bumped only when the record's shape changes incompatibly.
RECORD_VERSION = 1

#: The remedy a mismatch names, spelled once.
LOGIN_STEP = "sign in as the recorded account with crate login provider-session"

#: The library state that holds account state, which a rebind refuses over.
#: Each names records that describe one account: its paired playlists, the
#: marks a pass wrote on its playlists, the remote ids written on it, and the
#: playlist cursors read off it.
HELD_KEYS: tuple[str, ...] = (
    "playlist_pairs", "sync_mark_record", "outbound_writes", "source_watermarks",
)

#: Top level fields of a state document that are its header, not its records.
_HEADER_FIELDS = frozenset({"version", "library_id", "schema"})

#: The warning code a run carries when it bound its library.
BOUND = "provider-account-bound"

#: Where every refusal of this module comes from, so a caller can tell one apart.
ORIGIN: tuple[str, ...] = ("acquire", "account_binding")


@dataclass(frozen=True, slots=True)
class Where:
    """Where one library's record, its lock, its music folder and its account state live."""

    record: Path
    lock: Path
    music: Path
    held: tuple[tuple[str, Path], ...] = ()


@dataclass(frozen=True, slots=True)
class Binding:
    """The account a library's account state belongs to."""

    provider: str
    account: str
    bound_at: str
    #: The account state the library already held when it was bound, which no
    #: open proved was this account's; empty for a library bound before it held any.
    adopted: tuple[str, ...] = ()

    def to_json(self) -> dict[str, Any]:
        return {
            "version": RECORD_VERSION, "provider": self.provider, "account": self.account,
            "bound_at": self.bound_at, "adopted": list(self.adopted),
        }


def where(cfg: Any) -> Where | None:
    """The record's place for a library config, or None for no library.

    None only for the defaults a test or a bare gate opens with; every opener
    a verb reaches hands one (``tests/test_account_binding.py`` checks each
    opener names its library).
    """
    if not isinstance(cfg, config.Config):
        return None
    return Where(
        record=config.state_path(RECORD_KEY, cfg), lock=config.state_path(LOCK_KEY, cfg),
        music=Path(cfg.library.root) / cfg.library.music_dir,
        held=tuple((key, config.state_path(key, cfg)) for key in HELD_KEYS),
    )


def _id(value: Any) -> str | None:
    """An account id as the provider gives it, or None when it is not one."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return str(value) if value > 0 else None
    if isinstance(value, str):
        text = value.strip()
        if text and text == value and text.isprintable() and len(text) <= 128:
            return text
    return None


def account_of(client: Any) -> str | None:
    """The account the login answered with, off the client, with no call.

    The provider's login asks its sessions endpoint, which names the account,
    and the client keeps it as ``user.id``.
    """
    return _id(getattr(getattr(client, "user", None), "id", None))


def streamrip_account_of(client: Any) -> str | None:
    """The account a streamrip client carries after its login, off the client, with no call.

    Read from streamrip 2.1.0 (R-2141): the client keeps it on its provider
    configuration as ``config.user_id`` and sets ``logged_in`` once its login
    completes. With more than a day left on the token the login asks the
    provider's sessions endpoint and refuses an answer naming another account;
    within a day it only refreshes the token, and ``user_id`` stays as
    configured, so the adapter configures it from the provider's answer
    before the login (R-2170). A client whose login did not complete says
    nothing.
    """
    if getattr(client, "logged_in", None) is not True:
        return None
    return _id(getattr(getattr(client, "config", None), "user_id", None))


def ask_account(client: Any) -> str | None:
    """Ask the provider whose the session is, once, for a client whose login did not say.

    Through the client's own request seam, which the provider gate is attached
    to, so the call is paced and counted like any other. A refusal of the gate
    passes through as itself, and so does any other failure of the call.
    """
    requester = getattr(getattr(client, "request", None), "request", None)
    if not callable(requester):
        return None
    answer = requester("GET", "sessions")
    try:
        body = answer.json()
    except Exception:  # noqa: BLE001 - an unreadable answer says no account
        return None
    if not isinstance(body, dict):
        return None
    return _id(body.get("userId"))


def identify(client: Any) -> str | None:
    """The account a logged in client is, asking the provider only when the login did not say."""
    return account_of(client) or ask_account(client)


def _refused(reason: str, message: str, *, detail: dict[str, Any], **kwargs: Any) -> CratekitError:
    return refuse(reason, message, scope=Scope.RUN, origin=ORIGIN, detail=detail, **kwargs)


def parks(exc: CratekitError) -> bool:
    """Whether a refusal is a fact about the run a job parks on, this module's or the keychain's.

    The session is the wrong account, or the library's record cannot be used
    yet, or the keychain would ask a person nobody is here to be (U1013);
    none is the item's, and one resume after the fix redoes the rest.
    """
    cause = exc.cause
    return tuple(cause.origin) == ORIGIN or cause.reason == secrets.APPROVAL_NEEDED


def _session_refused(exc: CratekitError) -> bool:
    """Whether the session itself was refused: rejected, unreadable or none stored.

    The account and the catalogue open raise ``credential-missing`` with run
    scope for each (R-2163). The rejection a write meets after the open
    (``account.provider_failure``) is item scoped, and parks too (R-2191): the
    item was refused for the session, not the track, so failing it would leave
    a failure the renewed session's resume could not redo. A write's 403 alone
    is marked ``refused: item`` and fails its item, since a 403 about the one
    track would park every resume on it (R-2236).
    """
    cause = exc.cause
    return cause.reason == "credential-missing" and cause.detail.get("refused") != "item"


#: The opens whose provider not reached is a fact about the run (R-2192): the
#: account open and the catalogue open, each raising it with run scope.
_OPENS = frozenset({("outbound", "account"), ("label", "catalogue")})


def _open_unreached(exc: CratekitError) -> bool:
    """Whether the provider could not be reached at the account or catalogue open.

    Every later item would meet the same outage, one login each, so the job
    parks with its items queued (R-2192). A provider failure on one item's
    write (``account.provider_failure``) is item scoped and stays the item's.
    """
    cause = exc.cause
    return (
        cause.reason == "unavailable-transient"
        and cause.scope is Scope.RUN
        and tuple(cause.origin) in _OPENS
    )


@contextmanager
def parking() -> Iterator[None]:
    """A job item's account work, parking the job on a refusal of the run (R-2138, R-2163).

    For a worker that opens the account or the catalogue per item: a refusal
    of :func:`parks`, or a session the provider rejects at the open, on a
    write after it (R-2191), or none stored, or a provider not reached at the
    open (R-2192), becomes the job engine's
    ``Parked``, so the job blocks with the item and the rest queued and one
    resume after the fix runs them, where failing the item would fail every
    item alike, one login each, as ``_acquire`` parks an adapter's rejected
    login.
    """
    try:
        yield
    except CratekitError as exc:
        park_refused(exc)
        raise


def park_refused(exc: BaseException) -> None:
    """Raise the job engine's ``Parked`` for a refusal :func:`parking` parks; else nothing.

    For a worker that keeps each item's failure as a value rather than letting
    it raise, as the export's batch does (R-2191). A ``Parked`` is left as it is.
    """
    from cratekit.core.jobs import Parked  # noqa: PLC0415 - every opener loads this module, few run jobs

    if isinstance(exc, Parked) or not isinstance(exc, CratekitError):
        return
    if parks(exc) or _session_refused(exc) or _open_unreached(exc):
        raise Parked(exc.cause) from exc


def _unreadable(path: Path, why: str) -> CratekitError:
    return _refused(
        "provider-account-record-unreadable",
        f"the record of which streaming account this library belongs to could not be "
        f"read ({why}), so no account was opened; it is never bound over, since a "
        f"record that cannot be read is not one that is absent",
        steps=(f"repair or restore {path.name} in the library's state directory, then retry",),
        detail={"path": str(path)},
    )


def read(path: Path) -> Binding | None:
    """The library's binding, None when it has none, or a refusal when unreadable."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError) as exc:
        raise _unreadable(path, type(exc).__name__) from exc
    try:
        raw = json.loads(text)
    except ValueError as exc:
        raise _unreadable(path, "it is not JSON") from exc
    if not isinstance(raw, dict) or raw.get("version") != RECORD_VERSION:
        raise _unreadable(path, "its shape or version is not one this build reads")
    provider = raw.get("provider")
    account = _id(raw.get("account"))
    if not isinstance(provider, str) or not provider or account is None:
        raise _unreadable(path, "it names no provider or no account")
    adopted = raw.get("adopted", [])
    if not isinstance(adopted, list) or not all(isinstance(key, str) for key in adopted):
        raise _unreadable(path, "the account state it adopted is not a list of names")
    return Binding(
        provider=provider, account=account, bound_at=str(raw.get("bound_at") or ""),
        adopted=tuple(adopted),
    )


def _write(path: Path, binding: Binding) -> None:
    payload = json.dumps(binding.to_json(), indent=2, sort_keys=True) + "\n"
    config.atomic_write_bytes(payload.encode("utf-8"), path)


@contextmanager
def _locked(place: Where, doing: str) -> Iterator[None]:
    def refused(exc: config.ConfigLockUnavailable) -> CratekitError:
        return _refused(
            "provider-account-record-unreadable",
            f"the record of which streaming account this library belongs to could not "
            f"be locked ({exc}), so {doing} was not done and no account was opened",
            steps=("make the library state directory writable by this account, then retry",),
            detail={"path": str(place.lock)},
        )

    with config.held(place.lock, refused):
        yield


#: The libraries this process bound, as the notes a run reports.
_BOUND: list[str] = []


def bound_notes() -> tuple[str, ...]:
    """What this process bound, in order, for the run's warnings."""
    return tuple(_BOUND)


def _mismatch(place: Where, recorded: Binding, signed_in: str | None) -> CratekitError:
    said = (
        "is another account"
        if signed_in is not None
        else "does not say which account it is, so it is never taken as the recorded one"
    )
    steps = [LOGIN_STEP]
    if recorded.adopted:
        steps.append(
            f"if the account state it adopted when it was bound ({', '.join(recorded.adopted)}) "
            f"is not that account's, release it with crate account rebind, then sign in as "
            f"the account it belongs to"
        )
    return _refused(
        "provider-account-mismatch",
        f"this library's account state belongs to the {recorded.provider} account "
        f"{recorded.account}, and the stored session {said}; nothing was listed, read "
        f"or written on the account",
        remedy=Remedy.REAUTHENTICATE_PROVIDER,
        steps=tuple(steps),
        detail={
            "provider": recorded.provider, "recorded": recorded.account,
            "signed_in": signed_in, "record": str(place.record),
        },
    )


def require(
    place: Where | None, signed_in: str | None, *,
    now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
) -> Binding | None:
    """Pass the signed in account, bind an unbound library to it, or refuse.

    ``signed_in`` is the account the login answered with, None when it did not
    say. Nothing happens for no library. Returns the library's binding.
    """
    if place is None:
        return None
    note_seen(signed_in)
    recorded = read(place.record)
    if recorded is None:
        require_library(place)
        with _locked(place, "binding it"):
            # Read again under the lock, so two first opens bind one account.
            recorded = read(place.record)
            if recorded is None:
                if signed_in is None:
                    raise _refused(
                        "provider-account-mismatch",
                        "the stored session does not say which streaming account it is, "
                        "so this library cannot be bound to it and no account was opened",
                        remedy=Remedy.REAUTHENTICATE_PROVIDER,
                        steps=("sign in again with crate login provider-session",),
                        detail={"provider": PROVIDER, "recorded": None, "signed_in": None,
                                "record": str(place.record)},
                    )
                adopted = _holding(place.held)
                recorded = Binding(
                    provider=PROVIDER, account=signed_in,
                    bound_at=now().isoformat(timespec="seconds"), adopted=adopted,
                )
                _write(place.record, recorded)
                note = (
                    f"this library was not yet bound to a streaming account, and is now "
                    f"bound to the {PROVIDER} account {signed_in} the stored session "
                    f"signed in as; a session signed in as any other account is refused"
                )
                if adopted:
                    note += (
                        f". It already held account state ({', '.join(adopted)}), taken "
                        f"to be this account's; if it is another account's, run crate "
                        f"account rebind before anything else, then sign in as that "
                        f"account with crate login provider-session"
                    )
                _BOUND.append(note)
                logger.info("bound the library to the %s account %s", PROVIDER, signed_in)
                return recorded
    if signed_in is None or recorded.provider != PROVIDER or recorded.account != signed_in:
        raise _mismatch(place, recorded, signed_in)
    return recorded


def library_present(place: Where) -> bool:
    """Whether the library is there to be read: its music folder is a directory."""
    return place.music.is_dir()


def require_library(place: Where) -> None:
    """Refuse to read a binding for a library that is not there.

    Its record reads as absent then and its account state as empty, so a bind
    would write a new record beside the missing one for whichever account is
    signed in, and a rebind would release a binding it cannot see.
    """
    if library_present(place):
        return
    raise _refused(
        "library-volume-unmounted",
        f"this library's music folder {place.music} is not there, so whether it is "
        f"bound to a streaming account cannot be read; nothing was bound or released "
        f"and no account was opened",
        remedy=Remedy.MOUNT_LIBRARY_VOLUME,
        steps=("mount the library volume, then retry",),
        detail={"library": str(place.music), "record": str(place.record)},
    )


def note_seen(signed_in: str | None) -> None:
    """Record which account the stored session last signed in as, for doctor.

    A note, never a gate: a note that cannot be written is logged and the run
    goes on, since the check itself does not read it.
    """
    try:
        path = config.state_path(SEEN_KEY)
        payload = {"version": RECORD_VERSION, "provider": PROVIDER, "account": signed_in}
        try:
            if json.loads(path.read_text(encoding="utf-8")) == payload:
                return
        except (OSError, ValueError):
            pass
        config.atomic_write_bytes(
            (json.dumps(payload, sort_keys=True) + "\n").encode("utf-8"), path
        )
    except OSError as exc:
        logger.warning("the note of the signed in account could not be written: %s", exc)


def forget_seen() -> None:
    """Drop the note, since a new session is not yet known to be any account."""
    try:
        config.state_path(SEEN_KEY).unlink(missing_ok=True)
    except OSError as exc:
        logger.warning("the note of the signed in account could not be removed: %s", exc)


def seen() -> tuple[str | None, bool]:
    """The account the stored session last signed in as, and whether it is known."""
    try:
        raw = json.loads(config.state_path(SEEN_KEY).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, False
    if not isinstance(raw, dict) or raw.get("provider") != PROVIDER:
        return None, False
    return _id(raw.get("account")), True


def held_state(cfg: config.Config) -> tuple[str, ...]:
    """Each library entry that holds account state, named, a rebind refuses over.

    A document that cannot be read is named as holding it, since what it holds
    is not known.
    """
    place = where(cfg)
    assert place is not None
    return _holding(place.held)


def _holding(held: tuple[tuple[str, Path], ...]) -> tuple[str, ...]:
    holding: list[str] = []
    for key, path in held:
        try:
            text = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            continue
        except (OSError, UnicodeDecodeError):
            holding.append(f"{key} (unreadable)")
            continue
        try:
            raw = json.loads(text)
        except ValueError:
            holding.append(f"{key} (unreadable)")
            continue
        if not isinstance(raw, dict):
            holding.append(f"{key} (unreadable)")
            continue
        if any(value for name, value in raw.items() if name not in _HEADER_FIELDS):
            holding.append(key)
    return tuple(holding)


def assert_unheld(cfg: config.Config) -> tuple[str, ...]:
    """Refuse a rebinding while the library holds account state, naming what holds it.

    Not over an adopted binding, one taken over state the library already held:
    nothing proved that state was its account's, so releasing it is the way
    back from a first binding taken under the wrong login. Returns what is held.
    """
    place = where(cfg)
    assert place is not None
    require_library(place)
    holding = _holding(place.held)
    if not holding:
        return holding
    try:
        recorded = read(place.record)
    except CratekitError:
        recorded = None
    if recorded is not None and recorded.adopted:
        return holding
    whose = (
        "describes the account it is bound to"
        if recorded is not None
        else "describes the account it was used with"
    )
    raise _refused(
        "provider-account-rebind-held",
        f"this library still holds account state ({', '.join(holding)}), which "
        f"{whose}, so it was not rebound; moving a library that holds account state "
        f"to another account is not supported",
        steps=(LOGIN_STEP,),
        detail={"holding": list(holding), "record": str(place.record)},
    )


def unbind(cfg: config.Config) -> tuple[bool, Binding | None]:
    """Remove the library's binding, refusing as :func:`assert_unheld` does.

    Returns whether a record was removed and the binding it held, None for one
    that could not be read, which a person at the rebind verb may remove. The
    caller is the rebind verb, which has already made sure a person asked.
    """
    place = where(cfg)
    assert place is not None
    assert_unheld(cfg)
    with _locked(place, "rebinding it"):
        try:
            recorded = read(place.record)
        except CratekitError:
            recorded = None
        try:
            place.record.unlink()
        except FileNotFoundError:
            return False, None
        return True, recorded


__all__ = [
    "BOUND", "Binding", "HELD_KEYS", "LOCK_KEY", "LOGIN_STEP", "ORIGIN", "PROVIDER", "RECORD_KEY",
    "RECORD_VERSION", "SEEN_KEY", "Where", "account_of", "assert_unheld", "ask_account", "bound_notes",
    "forget_seen", "held_state", "identify", "library_present", "note_seen", "park_refused", "parking", "parks",
    "read", "require", "require_library", "seen", "streamrip_account_of", "unbind", "where",
]
