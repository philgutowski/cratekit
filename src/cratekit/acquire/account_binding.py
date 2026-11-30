"""A library bound to the streaming account its account state describes (U976).

The record is one library state entry, ``provider_account``: the provider and
the account's own id as the provider gives it, and nothing else about the
person. It is checked where an account login completes, never per verb:
``provider_session.session_for``, which every account and catalogue opener
reaches, and a download source's ``authenticate``, which logs in through the
tool's own session. A verb added later is covered without knowing about it.

An absent record is bound by the first account session that opens, and the run
says so. A present one refuses any other account, and a session that does not
say whose it is, before any call that lists, reads or writes. An unreadable
record refuses and is never bound over, since a record that could not be read
is not a record that is absent. The app identity is never bound or checked.

Rebinding is :func:`unbind`, a person's act at ``crate account rebind``, which
refuses while any account state is held.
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

from cratekit.core import config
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


@dataclass(frozen=True, slots=True)
class Where:
    """Where one library's record and its lock live, resolved from its config."""

    record: Path
    lock: Path


@dataclass(frozen=True, slots=True)
class Binding:
    """The account a library's account state belongs to."""

    provider: str
    account: str
    bound_at: str

    def to_json(self) -> dict[str, Any]:
        return {
            "version": RECORD_VERSION, "provider": self.provider, "account": self.account,
            "bound_at": self.bound_at,
        }


def where(cfg: Any) -> Where | None:
    """The record's place for a library config, or None for no library.

    None only for the defaults a test or a bare gate opens with; every verb
    hands its library's config (``tests/test_account_binding.py`` proves it).
    """
    if not isinstance(cfg, config.Config):
        return None
    return Where(record=config.state_path(RECORD_KEY, cfg), lock=config.state_path(LOCK_KEY, cfg))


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


def ask_account(client: Any) -> str | None:
    """Ask the provider whose the session is, once, for a client whose login did not say.

    Through the client's own request seam, which the provider gate is attached
    to, so the call is paced and counted like any other. A refusal of the gate
    passes through as itself; so does any failure of the call, translated by
    the opener as a failed login would be.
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
    return refuse(
        reason, message, scope=Scope.RUN, origin=("acquire", "account_binding"),
        detail=detail, **kwargs,
    )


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
    except OSError as exc:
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
    return Binding(provider=provider, account=account, bound_at=str(raw.get("bound_at") or ""))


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
    return _refused(
        "provider-account-mismatch",
        f"this library's account state belongs to the {recorded.provider} account "
        f"{recorded.account}, and the stored session {said}; nothing was listed, read "
        f"or written on the account",
        remedy=Remedy.REAUTHENTICATE_PROVIDER,
        steps=(LOGIN_STEP,),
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
                recorded = Binding(
                    provider=PROVIDER, account=signed_in,
                    bound_at=now().isoformat(timespec="seconds"),
                )
                _write(place.record, recorded)
                _BOUND.append(
                    f"this library was not yet bound to a streaming account, and is now "
                    f"bound to the {PROVIDER} account {signed_in} the stored session "
                    f"signed in as; a session signed in as any other account is refused"
                )
                logger.info("bound the library to the %s account %s", PROVIDER, signed_in)
                return recorded
    if signed_in is None or recorded.provider != PROVIDER or recorded.account != signed_in:
        raise _mismatch(place, recorded, signed_in)
    return recorded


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
    holding: list[str] = []
    for key in HELD_KEYS:
        path = config.state_path(key, cfg)
        try:
            text = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            continue
        except OSError:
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


def assert_unheld(cfg: config.Config) -> None:
    """Refuse a rebinding while the library holds account state, naming what holds it."""
    place = where(cfg)
    assert place is not None
    holding = held_state(cfg)
    if holding:
        raise _refused(
            "provider-account-rebind-held",
            f"this library still holds account state ({', '.join(holding)}), which "
            f"describes the account it is bound to, so it was not rebound; moving a "
            f"library that holds account state to another account is not supported",
            steps=(LOGIN_STEP,),
            detail={"holding": list(holding), "record": str(place.record)},
        )


def unbind(cfg: config.Config) -> tuple[bool, Binding | None]:
    """Remove the library's binding, refusing while any account state is held.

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
    "BOUND", "Binding", "HELD_KEYS", "LOCK_KEY", "LOGIN_STEP", "PROVIDER", "RECORD_KEY",
    "RECORD_VERSION", "SEEN_KEY", "Where", "account_of", "assert_unheld", "ask_account", "bound_notes",
    "forget_seen", "held_state", "identify", "note_seen", "read", "require", "seen", "unbind",
    "where",
]
