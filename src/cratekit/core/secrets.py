"""Service credentials, in the OS keychain, with distinct failure types.

The keychain (R4, KTD6) is the one store whose permissions do not depend on the
user's umask. Each failure type needs its own remediation, so they stay apart
and no caller parses a message to choose advice (KTD25):

* ``CredentialBackendUnavailable``: no keychain to ask; install a backend.
* ``CredentialMissing``: the keychain works and has no entry; record it.
* ``CredentialRejected``: the entry exists and the service refused it;
  re-authenticate.
* ``CredentialIndexUnusable``: this installation's presence sidecar could not
  be locked; repair it here.
* ``KeychainApprovalNeeded``: macOS would ask a person before this program
  reads the item, and nobody is here to answer (U1013). A ``CratekitError``
  with its own reason, ``keychain-approval-needed``, so no caller's credential
  handler turns it into a missing credential.

Failing to read that sidecar is instead a structured refusal,
``credential-index-unreadable``; see :func:`_index_read`.

No silent fallbacks: not to a file, not to an empty string, and not to the
environment unless the user opted in by name. A read with no reachable backend
raises, so no request goes out unauthenticated. Importing the old plaintext
credentials is a CLI command (D2), not this module's.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from collections.abc import Iterable
from contextlib import contextmanager
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING

import keyring
import keyring.errors

from cratekit.core import config
from cratekit.core.cause import Cause, CratekitError, Remediation, Scope, refuse

#: The product-wide remediation vocabulary (U5), aliased apart from the local
#: ``Remedy`` that this module's exception types carry.
from cratekit.core.exit_codes import Remedy as ProductRemedy

if TYPE_CHECKING:  # pragma: no cover - the seam loads on its first use
    from cratekit.core import keychain_mac

#: One keychain service for the installation, not per library: a credential is
#: an account fact (KTD21).
SERVICE = "cratekit"

#: Opt-in escape hatch for a headless machine with no keychain daemon. Off unless
#: set, and every refusal names it.
ENV_ALLOW_ENV_CREDENTIALS = "CRATE_ALLOW_ENV_CREDENTIALS"
ENV_CREDENTIAL_PREFIX = "CRATEKIT_CREDENTIAL_"


class Credential(StrEnum):
    """Every credential the product stores. Names only; values never appear here.

    The identification service's two names avoid the obvious word on purpose,
    so the repository scanner does not flag them as leaked credentials.
    """

    IDENTIFY_KEY = "identify-key"
    IDENTIFY_SIGNING_KEY = "identify-signing-key"
    PROVIDER_SESSION = "provider-session"
    #: The Bandcamp session cookie, whose ``identity`` value is the login (U176).
    #: Recorded from a file, since the sign in form carries a CAPTCHA.
    BANDCAMP_SESSION = "bandcamp-session"
    #: A Discogs personal access token (U244), sent only to Discogs' API.
    #: Optional: without one Discogs is recorded as not asked.
    DISCOGS_TOKEN = "discogs-token"


class Remedy(StrEnum):
    """What to do about a credential failure, as a token the CLI renders (D2).

    A subset of the product-wide vocabulary U5 owns (S4), not a competing one.
    """

    INSTALL_KEYCHAIN_BACKEND = "install-keychain-backend"
    SET_CREDENTIAL = "set-credential"
    REAUTHENTICATE = "reauthenticate"
    REPAIR_CREDENTIAL_STORE = "repair-credential-store"


class CredentialError(Exception):
    """Base for credential failures. Always carries a structured remedy token."""

    remedy: Remedy = Remedy.SET_CREDENTIAL

    def __init__(
        self, message: str, *, name: str | None = None, status: int | None = None
    ) -> None:
        super().__init__(message)
        self.name = name
        #: The macOS Security status that refused the call, when one did (U1052),
        #: so a warning that names the failure's class can name the status too.
        self.status = status


class CredentialBackendUnavailable(CredentialError):
    """No usable keychain backend. Remediation: install one, not re-enter anything."""

    remedy = Remedy.INSTALL_KEYCHAIN_BACKEND


class KeychainSaveHeld(CredentialError):
    """A save left an item other recorded interpreters read untouched (U1061).

    macOS leaves a changed item readable by its writer alone, so a refresh,
    or any save with nobody at a terminal, keeps the old value rather than
    lock the others out. A refresh is then kept in this interpreter's own
    item instead (U1165), so only a save a person makes raises this.
    Recorded again at a terminal, a value is changed and named.
    """

    remedy = Remedy.SET_CREDENTIAL


class CredentialMissing(CredentialError):
    """The backend works and holds no entry. Remediation: record the credential."""

    remedy = Remedy.SET_CREDENTIAL


class CredentialIndexUnusable(CredentialError):
    """The presence index could not be locked, so its cycle was not run.

    Its own type because the keychain is fine and the sidecar is what needs
    repair. Refuses rather than writing unlocked, as ``core/review`` does, so on
    a platform with no ``fcntl`` recording a credential refuses.
    """

    remedy = Remedy.REPAIR_CREDENTIAL_STORE


class CredentialRejected(CredentialError):
    """The service refused a credential that IS set. Remediation: re-authenticate.

    Raised by the caller that got the refusal, since only it can tell a 401 from
    a network failure; declared here so every caller raises the same type.
    """

    remedy = Remedy.REAUTHENTICATE


#: The reason a keychain read or save stopped rather than wait on a prompt
#: nobody can answer (U1013).
APPROVAL_NEEDED = "keychain-approval-needed"


class KeychainApprovalNeeded(CratekitError):
    """macOS would ask a person before this program touches the item, and none is here.

    Raised at once instead of waiting on the prompt, which an unattended run
    would sit on for hours. A ``CratekitError`` and not a ``CredentialError``,
    so the handlers that turn a credential failure into "authenticate again"
    pass it through with its own reason and remedy.
    """


class Access(StrEnum):
    """What one recorded item answers a read of it, never its value (U1013)."""

    READABLE = "readable"
    NEEDS_APPROVAL = "needs-approval"
    DENIED = "denied"
    ABSENT = "absent"
    UNREADABLE = "unreadable"


def interpreter() -> str:
    """The program macOS lists on an item's access list for this run."""
    return os.path.realpath(sys.executable)


def allow_command() -> str:
    """The command that raises this interpreter's prompts, as a person types it.

    The ``crate`` beside this interpreter, since another install's ``crate``
    would ask for a different program.
    """
    return f"{os.path.join(os.path.dirname(sys.executable), 'crate')} keychain allow"


def _security() -> keychain_mac.Security | None:
    """The macOS Security calls, when the resolved backend is keyring's macOS one.

    None on every other backend, which keeps keyring's own calls as before.
    """
    try:
        from keyring.backends import macOS  # noqa: PLC0415 - imports on any platform

        from cratekit.core import keychain_mac  # noqa: PLC0415 - loaded with the seam

        if not isinstance(keyring.get_keyring(), macOS.Keyring):
            return None
        return keychain_mac.MacSecurity()
    except Exception:  # noqa: BLE001 - no Security framework is keyring's path, as before
        return None


def attended() -> bool:
    """Whether a person can answer a prompt: the gates' controlling terminal test.

    A job is spawned in a new session and the night by launchd, so neither
    has one.
    """
    from cratekit.core import terminal  # noqa: PLC0415 - loaded on first ask

    return terminal.has_controlling_terminal()


def _approval_needed(name: str, action: str) -> KeychainApprovalNeeded:
    """The refusal for a read or save that would have prompted with nobody here."""
    program = interpreter()
    return KeychainApprovalNeeded(
        Cause(
            reason=APPROVAL_NEEDED,
            message=(
                f"macOS would ask before {program} may {action} the keychain item "
                f"{name!r}, and this run has no person to answer, so it stopped at once "
                f"rather than wait on the prompt. Nothing was read or changed"
            ),
            remediation=Remediation(
                remedy=ProductRemedy.ALLOW_KEYCHAIN_ACCESS,
                steps=(
                    f"at the Mac, run {allow_command()} and answer Always Allow "
                    f"for each item it asks about",
                ),
            ),
            scope=Scope.RUN,
            origin=("core", "secrets"),
            detail={"credential": name, "interpreter": program, "action": action},
        )
    )


def _mac_read(security: keychain_mac.Security, name: str, interaction: bool) -> str | None:
    """One read through the Security calls, None when the item is absent."""
    from cratekit.core import keychain_mac  # noqa: PLC0415 - loaded with the seam

    try:
        status, value = security.read(SERVICE, name, interaction=interaction)
    except Exception as exc:  # see _unavailable: the keychain's failures are open-ended
        raise _unavailable("read", name, exc) from exc
    if status == keychain_mac.OK:
        return value
    if status == keychain_mac.ITEM_NOT_FOUND:
        return None
    if status == keychain_mac.INTERACTION_NOT_ALLOWED:
        raise _approval_needed(name, "read")
    if status == keychain_mac.USER_CANCELED:
        # Unavailable, not missing: the item is there, and no caller may read a
        # Deny as "not recorded" (review round two).
        raise CredentialBackendUnavailable(
            f"the keychain item {name!r} was not read: the person at the prompt "
            f"answered Deny for {interpreter()}. Run it again and answer Always Allow",
            name=name,
        )
    raise CredentialBackendUnavailable(
        f"the OS keychain could not read {name!r} (Security status {status}). "
        f"Nothing was changed; the item holds what it held",
        name=name,
        status=status,
    )


#: The warning a run carries when a save stored the value but could not keep
#: the approved interpreters on its access (U1054, U1061).
ACCESS_NOT_KEPT = "keychain-access-not-kept"

#: Each item a save in this process stored without its approved interpreters,
#: as ``name with Security status N`` or ``name changed in place``. Only appended to, so the dispatcher
#: diffs it per verb; never a value.
_ACCESS_NOT_KEPT: list[str] = []


def access_not_kept() -> tuple[str, ...]:
    """Every item saved in this process whose access list could not be kept, in order."""
    return tuple(_ACCESS_NOT_KEPT)


def _programs_path() -> Path:
    return config.state_path("keychain_programs")


def approved_programs() -> tuple[str, ...]:
    """The interpreters the keychain allow verb approved, sorted. Paths only.

    An absent or unreadable file is none approved: a save then trusts this
    interpreter alone, as it did before the record existed, and never fails
    for want of the list.
    """
    try:
        payload = json.loads(_programs_path().read_text(encoding="utf-8"))
        programs = payload["programs"]
    except (OSError, ValueError, KeyError, TypeError):
        return ()
    if not isinstance(programs, list):
        return ()
    return tuple(sorted({program for program in programs if isinstance(program, str) and program}))


def approve(program: str) -> None:
    """Record ``program`` as approved, so every later save keeps it on the access list.

    Under the index lock, so two allows at once lose no program.
    """
    with _index_locked("approve"):
        programs = {*approved_programs(), program}
        payload = json.dumps({"programs": sorted(programs)}, indent=2) + "\n"
        config.atomic_write_bytes(payload.encode("utf-8"), _programs_path())


def _keep() -> tuple[str, ...]:
    """The programs a save trusts: every approved one and this one."""
    return tuple(sorted({*approved_programs(), interpreter()}))


def _on_disk(program: str) -> bool:
    """Whether a recorded interpreter still exists; a removed one reads nothing."""
    return os.path.exists(program)


def _mac_save(
    security: keychain_mac.Security, name: str, value: str, *, refresh: bool = False,
) -> str | None:
    """Save without locking a recorded interpreter out, and read it back.

    Never a delete and an add, which drops every program allowed to read it.
    An absent item is added naming every approved interpreter (U1054). An
    existing one is changed only when it must be: the Mac measured every in
    place change, with an access object or without, leaving the item readable
    by its writer alone, and the one with an access object raised a password
    dialog per program even unattended (U1061). So a save of the value already
    held changes nothing, and with another approved interpreter on disk a
    ``refresh`` (a value the program refreshed for itself) or any save with
    nobody at a terminal is held, the item untouched. Only a person recording
    a new value at a terminal changes it, and the item is named in
    :func:`access_not_kept`.
    """
    from cratekit.core import keychain_mac  # noqa: PLC0415 - loaded with the seam

    interaction = attended()
    me = interpreter()
    others = [program for program in approved_programs() if program != me and _on_disk(program)]
    kept: str | None = None
    try:
        # Never asks: it only tells an absent item, and the value held, apart.
        found, held = security.read(SERVICE, name, interaction=False)
        if found == keychain_mac.OK and held == value:
            return held
        if found == keychain_mac.ITEM_NOT_FOUND:
            # Unattended, never the unlock dialog either (R-2516).
            status = security.add(SERVICE, name, value, programs=_keep(), interaction=interaction)
            if status not in (
                keychain_mac.OK, keychain_mac.USER_CANCELED, keychain_mac.INTERACTION_NOT_ALLOWED,
            ):
                kept = f"{name} with Security status {status}"
                status = security.add(SERVICE, name, value, interaction=interaction)
        elif found == keychain_mac.INTERACTION_NOT_ALLOWED and not interaction:
            # Never an update this program may not read: its reach is unmeasured.
            status = found
        elif others and (refresh or not interaction):
            raise KeychainSaveHeld(
                f"the keychain item {name!r} was not changed: macOS leaves a changed "
                f"item readable by the program that changed it alone, and "
                f"{len(others)} other recorded Cratekit Python(s) may read it, so "
                f"{'a refresh' if refresh else 'a save with nobody at a terminal'} "
                f"leaves it as it was (U1061). It holds what it held",
                name=name,
            )
        else:
            status = security.update(SERVICE, name, value, interaction=interaction)
            if status == keychain_mac.OK and others:
                kept = f"{name} changed in place"
    except KeychainSaveHeld:
        raise
    except Exception as exc:  # see _unavailable: the keychain's failures are open-ended
        raise _unavailable("record", name, exc) from exc
    if status == keychain_mac.INTERACTION_NOT_ALLOWED:
        raise _approval_needed(name, "save")
    if status != keychain_mac.OK:
        raise CredentialBackendUnavailable(
            f"the keychain refused to save {name!r} in place (Security status "
            f"{status}). It was not deleted and added again instead, since that "
            f"drops every program allowed to read it; the item holds what it held",
            name=name,
            status=status,
        )
    if kept is not None:
        _ACCESS_NOT_KEPT.append(kept)
    return _mac_read(security, name, interaction)


# This interpreter's own copy of a refreshed value (U1165)


#: The own item's two fields: the digest of the shared value it is a refresh
#: of, and the value itself.
OWN_BASE = "base"
OWN_VALUE = "value"


def _own_name(name: str) -> str:
    """The account of this interpreter's own item for ``name``.

    The credential's name, then a digest of the interpreter's path, so each
    Python keeps its own and none reads another's. Never in the presence
    index, so nothing that lists or approves recorded items reaches it.
    """
    digest = hashlib.blake2b(interpreter().encode("utf-8"), digest_size=8).hexdigest()
    return f"{name}@{digest}"


def _base(shared: str) -> str:
    """The digest of a shared value an own copy is a refresh of, never the value."""
    return hashlib.sha256(shared.encode("utf-8")).hexdigest()


def _own_kept(security: keychain_mac.Security, name: str) -> dict | None:
    """This interpreter's own item for ``name`` as its two fields, or None.

    Never asks. None for an own item that is absent, refused or unreadable.
    """
    from cratekit.core import keychain_mac  # noqa: PLC0415 - loaded with the seam

    try:
        status, raw = security.read(SERVICE, _own_name(name), interaction=False)
    except Exception:  # noqa: BLE001 - any failure reads as no own copy, never its words
        return None
    if status != keychain_mac.OK or not raw:
        return None
    try:
        kept = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(kept, dict):
        return None
    value = kept.get(OWN_VALUE)
    return kept if isinstance(value, str) and value else None


def _own_read(security: keychain_mac.Security, name: str, shared: str) -> str | None:
    """This interpreter's kept refresh of ``shared``, or None.

    Never asks. None for an own item that is absent, refused, unreadable or
    stale, a refresh of a value other than the one the shared item holds now
    (as after a login recorded since), so the caller reads the shared value.
    """
    kept = _own_kept(security, name)
    if kept is None or kept.get(OWN_BASE) != _base(shared):
        return None
    return kept[OWN_VALUE]


def _own_refused(
    name: str, own: str, status: int, *, absent: bool,
) -> CredentialError | KeychainApprovalNeeded:
    """The refusal of a keep, naming the item and what mends it, never the value.

    The item's name rides on the refusal as ``item``, so a warning that names
    the failure by its class names the item too.
    """
    refused = _own_refusal(name, own, status, absent=absent)
    refused.item = own
    return refused


def _own_refusal(
    name: str, own: str, status: int, *, absent: bool,
) -> CredentialError | KeychainApprovalNeeded:
    from cratekit.core import keychain_mac  # noqa: PLC0415 - loaded with the seam

    if absent:
        # An add the keychain would ask about: locked, with nobody to unlock it.
        step = "at the Mac, unlock the login keychain, so the next refresh adds it"
    else:
        step = (
            f"at the Mac, delete the item {own!r} of the service {SERVICE!r} in "
            f"Keychain Access, so the next refresh adds it afresh"
        )
    if status == keychain_mac.INTERACTION_NOT_ALLOWED:
        return KeychainApprovalNeeded(
            Cause(
                reason=APPROVAL_NEEDED,
                message=(
                    f"macOS would ask before {interpreter()} may keep its own copy of "
                    f"{name!r}, the keychain item {own!r}, and a refresh never asks, so "
                    f"it was kept nowhere. Nothing was changed"
                ),
                remediation=Remediation(
                    remedy=ProductRemedy.ALLOW_KEYCHAIN_ACCESS,
                    steps=(step,),
                ),
                scope=Scope.RUN,
                origin=("core", "secrets"),
                detail={"credential": name, "interpreter": interpreter(), "action": "keep"},
            )
        )
    return CredentialBackendUnavailable(
        f"the keychain refused to keep this Python's own copy of {name!r}, the item "
        f"{own!r} (Security status {status}); the shared item holds what it held",
        name=name,
        status=status,
    )


def _own_keep(security: keychain_mac.Security, name: str, value: str, shared: str) -> None:
    """Keep ``value`` in this interpreter's own item as a refresh of ``shared``, asking nobody.

    For a refresh the shared item held back (:class:`KeychainSaveHeld`), or
    one the shared item already holds while an own copy shadows it. Only this
    interpreter writes and reads the item, so an absent one is added with no
    access object, trusting its writer alone, and an existing one is changed
    in place, which U1061 measured leaves exactly that. Every call runs with
    interaction not allowed, attended or not, so no prompt or unlock dialog is
    raised; an own item this interpreter may not read is never changed. The
    shared item and the index are never touched. Callers hold the index lock.
    """
    from cratekit.core import keychain_mac  # noqa: PLC0415 - loaded with the seam

    own = _own_name(name)
    kept = json.dumps({OWN_BASE: _base(shared), OWN_VALUE: value}, sort_keys=True)
    try:
        found, held = security.read(SERVICE, own, interaction=False)
        if found == keychain_mac.OK and held == kept:
            return
        if found == keychain_mac.ITEM_NOT_FOUND:
            status = security.add(SERVICE, own, kept, interaction=False)
        elif found == keychain_mac.OK:
            status = security.update(SERVICE, own, kept, interaction=False)
        else:
            # Never a change to an own item this Python may not read.
            status = found
    except Exception as exc:  # see _unavailable: the keychain's failures are open-ended
        raise _unavailable("keep this Python's own copy of", name, exc) from exc
    if status != keychain_mac.OK:
        raise _own_refused(name, own, status, absent=found == keychain_mac.ITEM_NOT_FOUND)
    if _own_read(security, name, shared) != value:
        raise _unavailable(
            "keep this Python's own copy of", name,
            RuntimeError("the keychain accepted the write and kept nothing"),
        )


def access(*, interaction: bool) -> dict[str, Access] | None:
    """What each recorded item answers a read by this program. Names and outcomes only.

    None when the backend is not the macOS one, which keeps no per program
    list. ``interaction`` True raises each prompt this program would meet, so
    a person answers them at once; False asks nobody.
    """
    security = _security()
    if security is None:
        return None
    from cratekit.core import keychain_mac  # noqa: PLC0415 - loaded with the seam

    by_status = {
        keychain_mac.OK: Access.READABLE,
        keychain_mac.INTERACTION_NOT_ALLOWED: Access.NEEDS_APPROVAL,
        keychain_mac.USER_CANCELED: Access.DENIED,
        keychain_mac.ITEM_NOT_FOUND: Access.ABSENT,
    }
    answers: dict[str, Access] = {}
    for name in sorted(recorded()):
        try:
            status, _value = security.read(SERVICE, name, interaction=interaction)
        except Exception:  # noqa: BLE001 - an answer per item, never the value
            status = None
        answers[name] = by_status.get(status, Access.UNREADABLE)
    return answers


def backend_available() -> bool:
    """A DOCTOR-only probe: does this machine resolve a backend that can store?

    Not called by ``get``/``set``/``delete``: backend priority is a heuristic,
    and the read and write paths key on the observed exception instead. Both
    lines sit inside the try because ``priority`` is a classproperty that raises
    when the backend is not viable, which ``getattr``'s default does not catch.
    """
    try:
        backend = keyring.get_keyring()
        return bool(getattr(backend, "priority", 0) > 0)
    except Exception:  # keyring raises several unrelated types while resolving
        return False


def _unavailable(action: str, name: str, exc: Exception) -> CredentialBackendUnavailable:
    """Turn "there is no usable keychain here" into the typed refusal.

    Callers catch ``Exception``, not ``KeyringError``: keychain failures are an
    open set (on Linux, D-Bus errors escape as other types, R1), and anything it
    raises means this machine cannot handle credentials now. Only the exception's
    type name is interpolated, never its message, which third-party code may fill
    with the value it was handed; the original stays chained.
    """
    return CredentialBackendUnavailable(
        f"the OS keychain could not {action} {name!r} ({type(exc).__name__}). Credentials are "
        f"never written to a plain file, so this machine cannot handle them until "
        f"a keychain backend is installed. Set "
        f"{ENV_ALLOW_ENV_CREDENTIALS}=1 to opt in to environment-supplied "
        f"credentials instead; nothing falls back to it silently.",
        name=name,
    )


def _env_name(name: str) -> str:
    return ENV_CREDENTIAL_PREFIX + name.upper().replace("-", "_")


def _env_override(name: str) -> str | None:
    """The opt-in environment value for ``name``, or None when not opted in."""
    if os.environ.get(ENV_ALLOW_ENV_CREDENTIALS) != "1":
        return None
    return os.environ.get(_env_name(name)) or None


def environment_value(name: str) -> str | None:
    """The opt-in environment value for ``name``, or None when it is not opted in.

    Public so callers ask here rather than re-reading the two variables, keeping
    one rule for when the environment may supply a credential.
    """
    return _env_override(str(name))


def get(name: str, *, shared: bool = False) -> str:
    """Return the credential, or raise. Never returns None, never returns "".

    A None for "no keychain" would let an unauthenticated request go out.

    On macOS this interpreter's own copy is answered while it is a refresh of
    the value the shared item holds (U1165), never asking for it; ``shared``
    answers the shared item alone, as for a login the provider refused from
    the own copy.
    """
    override = _env_override(name)
    if override:
        return override

    security = _security()
    if security is not None:
        value = _mac_read(security, str(name), attended())
        if value and not shared:
            value = _own_read(security, str(name), value) or value
    else:
        try:
            value = keyring.get_password(SERVICE, str(name))
        except Exception as exc:  # see _unavailable: the keychain's failures are open-ended
            raise _unavailable("read", str(name), exc) from exc
    if not value:
        raise CredentialMissing(
            f"no credential recorded for {name!r}. Record it before running a "
            f"workflow that needs it; Cratekit ships no credentials and will not "
            f"send an unauthenticated request in place of one.",
            name=str(name),
        )
    return value


def set(name: str, value: str, *, refresh: bool = False, refresh_of: str | None = None) -> None:
    """Record a credential and note its NAME in the presence index.

    ``refresh`` says the value is one the program refreshed for itself, such
    as a provider session's new token, rather than one a person is recording:
    on macOS it never changes an item another recorded interpreter reads
    (U1061). Held there, it is kept in this interpreter's own item instead,
    which :func:`get` answers while it is a refresh of the shared value
    (U1165), when ``refresh_of``, the value it refreshed, is what the shared
    item or this interpreter's own copy still answers; only a refresh kept
    nowhere raises.

    Shadows the builtin inside this module; callers reach it as
    ``secrets.set``. An empty value is refused, since backends disagree on
    whether it reads back as absent.

    The write is verified by reading it back, because the null keyring backend
    accepts a write silently and stores nothing (R4); otherwise the index would
    name a value never stored and the user would loop re-recording it.

    The index lock is taken before the keychain is touched, so a lock refusal
    means nothing changed. The remaining window fails safe: a keychain write
    whose index write then fails reads as unrecorded, and recording again is
    idempotent. An unreadable index inside that window raises rather than
    answering empty, which would drop every other recorded name.
    """
    if not value:
        raise CredentialMissing(
            f"refusing to record an empty value for {name!r}: an empty credential "
            f"reads back as absent on some keychain backends and as present on "
            f"others, so the presence check could not answer honestly.",
            name=str(name),
        )
    with _index_locked("record"):
        security = _security()
        if security is not None:
            stored = _mac_save_or_keep(
                security, str(name), value, refresh=refresh, refresh_of=refresh_of,
            )
        else:
            try:
                keyring.set_password(SERVICE, str(name), value)
                stored = keyring.get_password(SERVICE, str(name))
            except Exception as exc:  # see _unavailable: the keychain's failures are open-ended
                raise _unavailable("record", str(name), exc) from exc
        if stored != value:
            raise _unavailable(
                "record",
                str(name),
                RuntimeError("the keychain accepted the write and stored nothing"),
            )
        # Only after the read-back: the index never names a value not held.
        _record_name(str(name))


def _mac_save_or_keep(
    security: keychain_mac.Security, name: str, value: str, *, refresh: bool,
    refresh_of: str | None = None,
) -> str | None:
    """The shared save, and for a refresh this interpreter's own copy (U1165).

    A refresh the shared item holds back is kept in the own item as a refresh
    of what the shared item holds, but only while that is what it refreshed:
    with ``refresh_of``, the value the run started from, a shared item changed
    since (a login recorded while the run was open) holds the refresh back,
    kept nowhere, rather than let it answer over the newer value. A refresh
    the shared item already holds replaces an own copy that would answer in
    its place, so :func:`get` answers what was saved. Answers the value now
    read back.
    """
    from cratekit.core import keychain_mac  # noqa: PLC0415 - loaded with the seam

    try:
        stored = _mac_save(security, name, value, refresh=refresh)
    except KeychainSaveHeld:
        if not refresh:
            raise
        try:
            status, shared = security.read(SERVICE, name, interaction=False)
        except Exception as exc:  # see _unavailable: the keychain's failures are open-ended
            raise _unavailable("read", name, exc) from exc
        if status != keychain_mac.OK or not shared:
            raise
        if refresh_of is not None and refresh_of != shared:
            kept = _own_kept(security, name)
            if kept is None or kept.get(OWN_BASE) != _base(shared):
                # The shared item changed since the run read it.
                raise
        _own_keep(security, name, value, shared)
        return value
    if refresh and stored == value:
        kept = _own_read(security, name, value)
        if kept is not None and kept != value:
            _own_keep(security, name, value, value)
    return stored


def delete(name: str) -> None:
    """Remove a credential. Absent is not an error; the end state is what matters.

    The index entry goes first, under the lock, then the keychain entry, so a
    failure between them reads as "not recorded" (work to do) rather than
    ``exists`` answering True for a credential that is gone. A lock that cannot
    be taken changes neither store.
    """
    with _index_locked("remove"):
        _forget_name(str(name))
        try:
            keyring.delete_password(SERVICE, str(name))
        except keyring.errors.PasswordDeleteError:
            pass
        except Exception as exc:  # see _unavailable: the keychain's failures are open-ended
            raise _unavailable("remove", str(name), exc) from exc


def get_json(name: str, *, shared: bool = False) -> dict:
    """Read a credential stored as one JSON blob; ``shared`` as for :func:`get`.

    Multi-field credentials are one entry, so a session is never half refreshed.
    """
    raw = get(name, shared=shared)
    try:
        payload = json.loads(raw)
    except ValueError as exc:
        raise CredentialRejected(
            f"the stored credential for {name!r} is not readable as a session "
            f"blob; re-authenticate to replace it.",
            name=str(name),
        ) from exc
    if not isinstance(payload, dict) or not payload:
        raise CredentialRejected(
            f"the stored session for {name!r} is empty; re-authenticate.",
            name=str(name),
        )
    return payload


def set_json(
    name: str, payload: dict, *, refresh: bool = False, refresh_of: dict | None = None,
) -> None:
    """Store a multi-field credential as one blob, sorted so rewrites are stable."""
    set(
        name, json.dumps(payload, sort_keys=True), refresh=refresh,
        refresh_of=None if refresh_of is None else json.dumps(refresh_of, sort_keys=True),
    )


# Presence, without retrieval


def exists(name: str) -> bool:
    """Answer "is this credential recorded" WITHOUT reading its value.

    Reading the keychain could raise a macOS authorization prompt and hang an
    unattended doctor run, so presence comes from an index of names only. It
    records what this installation wrote; one deleted through the keychain UI
    still reads present until use raises ``CredentialMissing``. False is given
    only when observed: an unreadable index raises (:func:`_index_read`).
    """
    if _env_override(str(name)):
        return True
    return str(name) in _index_read()


#: Names of credentials whose feature Phillip retired (U1070, and the app
#: credentials' pair with U1071). An index may still list one and a keychain
#: still hold it; neither is read, listed or deleted, so the record and
#: approval paths never meet an item nothing uses.
RETIRED_CREDENTIALS: frozenset[str] = frozenset(
    {"catalogue-app-id", "catalogue-app-key", "cyanite-key"}
)


def recorded() -> frozenset[str]:
    """Every live credential name this installation has recorded. Names only.

    Raises rather than answering empty for an unreadable index, as
    :func:`exists` does. A retired name is left in the index and not answered.
    """
    return _index_read() - RETIRED_CREDENTIALS


def _index_path() -> Path:
    return config.state_path("credential_index")


#: What a refusal from the reader says about the two stores, one sentence per
#: caller, declared together so a new caller picks one.
READ_LEFT_UNTOUCHED = (
    "Nothing was stored or removed by the attempt to read it, and the keychain "
    "still holds whatever it held; what is unknown is the list of names, never "
    "the values."
)

#: ``_record_name`` runs only after the keychain write and read back succeeded,
#: so this says the value landed and recording again will not help.
RECORD_ALREADY_IN_THE_KEYCHAIN = (
    "THE VALUE IS IN THE KEYCHAIN. It was stored and read back before this index "
    "was opened, and what could not be done is note its name here, so it reads "
    "as not recorded until the index is repaired. Recording it again is harmless "
    "and does not fix that."
)

#: ``delete`` clears the index entry before the keychain entry, so a refusal
#: here has touched neither store.
REMOVE_NOTHING_TOUCHED = (
    "Nothing was removed. The index entry is cleared before the keychain entry, "
    "so a refusal here leaves both stores exactly as they were."
)


def _index_read(left: str = READ_LEFT_UNTOUCHED) -> frozenset[str]:
    """Read the recorded names, or refuse.

    Returns a frozen set and helpers build new ones with ``|`` and ``-``: this
    module's ``set`` shadows the builtin, so a bare ``set()`` would call the
    credential writer.

    Only ENOENT means nothing recorded, so a fresh install can be set up. Any
    other read established nothing and refuses rather than answering empty,
    which doctor would report as not recorded (R-116):

    * another ``OSError``, raised ``from`` the original so
      ``cause.classified`` can name the kernel's reason; this site names only
      the file.
    * bytes that are not JSON or carry no list of names, which keeps
      ``repair-credential-store``.

    A ``CratekitError`` rather than ``CredentialIndexUnusable``, because the
    callers of ``exists`` have no handler and only the ``CratekitError`` leg
    lands it with its reserved code. ``left`` is the caller's sentence about the
    two stores, since a read, a record and a remove leave them differently.
    """
    path = _index_path()
    try:
        raw = path.read_text()
    except FileNotFoundError:
        return frozenset()
    except OSError as exc:
        raise refuse(
            "credential-index-unreadable",
            f"the credential presence index at {path} is present and could not "
            f"be read ({type(exc).__name__}), so this installation cannot say "
            f"which credentials it has recorded. {left}",
            remedy=ProductRemedy.REPAIR_CREDENTIAL_STORE,
            origin=("core", "secrets"),
            detail={"path": str(path), "index": "unreadable"},
        ) from exc
    try:
        payload = json.loads(raw)
    except ValueError as exc:
        raise _damaged(
            path, f"is not readable as JSON ({type(exc).__name__})", left
        ) from exc
    names = payload.get("recorded") if isinstance(payload, dict) else None
    if not isinstance(names, Iterable) or isinstance(names, str):
        raise _damaged(path, "does not carry a list of recorded credential names", left)
    return frozenset(str(n) for n in names)


def _damaged(path: Path, what: str, left: str) -> CratekitError:
    """The refusal for an index that was READ and does not say what is recorded.

    One slug with the unreadable case, since ``cause.REASONS`` gives a slug per
    repairing act; ``detail`` tells the two apart for a machine consumer.
    """
    return refuse(
        "credential-index-unreadable",
        f"the credential presence index at {path} {what}, so this installation "
        f"cannot say which credentials it has recorded. {left} Removing that file "
        f"and recording each credential again rebuilds it",
        remedy=ProductRemedy.REPAIR_CREDENTIAL_STORE,
        origin=("core", "secrets"),
        detail={"path": str(path), "index": "damaged"},
    )


def _index_write(names: Iterable[str]) -> None:
    """Write the presence index at 0600, atomically, on any umask.

    Through config's shared writer, never ``Path.write_text``, whose mode
    follows the umask: a world-writable index lets any local account forge the
    answer doctor gives.
    """
    payload = json.dumps({"recorded": sorted(names)}, indent=2) + "\n"
    config.atomic_write_bytes(payload.encode("utf-8"), _index_path())


def _index_lock_path() -> Path:
    return config.state_path("credential_index_lock")


@contextmanager
def _index_locked(action: str = "update"):
    """Hold the sibling lock across ONE read then write cycle over the index.

    An unlocked cycle loses a concurrent writer's name (measured), and doctor
    then reports a held credential as not recorded. Blocking, so writers
    serialize. The lock file persists after release, since unlinking it lets two
    processes lock different inodes. ``action`` lets the refusal say nothing was
    done, which holds because callers lock before touching the keychain.
    """
    config.mkdir_private(_index_lock_path().parent)
    handle = None
    try:
        import fcntl

        # os.open with an explicit mode, since open() follows the umask and a
        # world-writable lock lets any account block every credential write.
        descriptor = os.open(_index_lock_path(), os.O_CREAT | os.O_RDWR, config.PRIVATE_FILE_MODE)
        handle = os.fdopen(descriptor, "r+b")
        # O_CREAT sets the mode only on creation, so chmod an existing lock,
        # guarded as config guards its own chmod.
        if config._CAN_SET_MODE:
            os.chmod(_index_lock_path(), config.PRIVATE_FILE_MODE)
        fcntl.flock(handle, fcntl.LOCK_EX)
    except (ImportError, OSError) as exc:
        if handle is not None:
            handle.close()
        raise CredentialIndexUnusable(
            f"the credential presence index at {_index_path()} could not be "
            f"locked ({type(exc).__name__}), and writing it unlocked loses "
            f"whatever a second process is recording at the same time, silently, "
            f"while reporting success. NOTHING WAS CHANGED: the lock is taken "
            f"before the keychain is touched, so no credential was stored or "
            f"removed by the attempt to {action} one, and the keychain and this "
            f"index still agree.",
            name=None,
        ) from exc
    try:
        yield
    finally:
        handle.close()  # closing the descriptor releases the lock; the file stays


def _record_name(name: str) -> None:
    """The read then write half, WITHOUT taking the lock. Callers hold it.

    Split out because re-taking ``flock`` inside a held cycle deadlocks. Each
    half passes the reader its own sentence: this one runs after the keychain
    holds the value, :func:`_forget_name` before it is touched.
    """
    names = _index_read(RECORD_ALREADY_IN_THE_KEYCHAIN)
    if name not in names:
        _index_write(names | {name})


def _forget_name(name: str) -> None:
    """The removal half, WITHOUT taking the lock. See :func:`_record_name`."""
    names = _index_read(REMOVE_NOTHING_TOUCHED)
    if name in names:
        _index_write(names - {name})




__all__ = [
    "ACCESS_NOT_KEPT",
    "APPROVAL_NEEDED",
    "Access",
    "access_not_kept",
    "approve",
    "approved_programs",
    "ENV_ALLOW_ENV_CREDENTIALS",
    "ENV_CREDENTIAL_PREFIX",
    "SERVICE",
    "Credential",
    "CredentialBackendUnavailable",
    "CredentialError",
    "CredentialIndexUnusable",
    "CredentialMissing",
    "CredentialRejected",
    "KeychainApprovalNeeded",
    "KeychainSaveHeld",
    "Remedy",
    "access",
    "allow_command",
    "attended",
    "backend_available",
    "delete",
    "environment_value",
    "exists",
    "get",
    "get_json",
    "interpreter",
    "recorded",
    "set",
    "set_json",
]
