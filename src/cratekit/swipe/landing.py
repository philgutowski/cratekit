"""A paired phone approves a landing waiting at its gate (U1187).

Decided by Phillip on 2026-12-22, "Yes with app rules". A phone that landing
approval was turned on for at the Mac (``crate swipe phones --landing-on``),
and only such a phone, is shown the one landing that waits at
``intake.land.native``: how many rows it lands, how many it sets aside and how
many are already in the library, the INBOX playlists they go to, and the digest
and run those were read from, off the screen the gate kept with its run, and
nothing else of the plan. Every other gate is never shown: a pass waiting at a
pair gate or the vocals gate, or a landing at any gate but its own, shows
nothing, since those stay at the Mac. Two landings waiting at once, or a run
record the Mac cannot read, show nothing either, so a phone never approves one
landing while another it was not shown waits beside it.

Its Approve names that run and digest, and the Mac:

* takes the one apply lock the swipe's applies hold (U1010), so two approvals,
  or an approval and a sync's own run, never run together, and a second phone
  approving the same landing finds it no longer waits, told which phone's
  Approve landed it;
* reads the phone again, refusing one revoked or turned off while it waited;
* reads the runs again, refusing a run that no longer waits at the landing's
  gate or no longer offers that digest;
* refuses, recording nothing, while a live check of the gate's own would
  refuse: rekordbox or its agent running, a backup five days old or of unknown
  age, the volume away, each read by :func:`cratekit.swipe.status.blockers`,
  any check it could not read counted as refusing;
* mints the backup acknowledgment by the ages rule as the phone, never the
  terminal rule;
* refuses, still recording no answer, while a backup copies the database, and
  otherwise keeps one from starting until the landing ends (U1237, the
  wiring's ``dispatch``), so an answer recorded is never refused for a backup;
* and answers with ``run decide RUN intake.land.native apply --actor PHONE
  --expect-digest DIGEST --continue``, the menu bar app's own command. The
  landing then plans again and its bound gate refuses a plan that moved, and an
  answer recorded as a phone's id takes the app's verdict rule
  (``Gates.answered_by_app``): it lands only over a rehearsal ``equal``,
  ``differs-in-paths`` or ``skipped``. Every other check of the verb holds for
  it as for any actor, again, at its write.

No new write path: the landing verb writes, as it does when the app answers it.
A landing adds rows and removes none, so a phone paired as never removes may
approve one. Nothing here is kept in the answers store: the run's own record
names the phone as the gate's actor, and the acknowledgment its minter.

Layer: modules. The run records are the command line's, read through
:attr:`auto_apply.Wiring.landings`, which :mod:`cratekit.cli.swipe_serve`
hands in; this names nothing of ``cli`` but ``cli.output``.
"""

from __future__ import annotations

import dataclasses
import threading
from collections.abc import Mapping, MutableMapping
from dataclasses import dataclass
from typing import Any

from cratekit.core import config, session
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.swipe import auto_apply, phones, status, store

#: The one gate a phone answers here, the verb that owns it, and its one option.
GATE = "intake.land.native"
VERB = "intake.land"
APPLY = "apply"

#: What a phone is told of the landing, in this order, and the screen's fact each is read from.
COUNTS: Mapping[str, str] = {"land": "adds", "set_aside": "left in staging", "present": "already present"}

#: The outcomes of one approval.
APPLIED = "applied"
OFF = "off"
STALE = "stale"
NOTHING_WAITS = "nothing waits"
REVOKED = "revoked"
WAITS = "waits"

#: The gate's refusals that say the plan the answer was bound to is not the run's now.
STALE_REASONS: frozenset[str] = frozenset({"decision-stale", "decision-digest-mismatch"})

#: Why nothing is shown, each said to the phone.
NONE_WAITS = "no landing waits at its gate"
MANY_WAIT = "more than one landing waits at its gate, so each is approved at the Mac"
UNREAD = "a run record on the Mac could not be read, so a landing is approved at the Mac"
UNCOUNTED = "the waiting landing's counts could not be read, so it is approved at the Mac"

#: A live check that would refuse, by its code, in the words the phone shows.
BLOCKED: Mapping[str, str] = {
    status.REKORDBOX_OPEN: "rekordbox or its agent is running on the Mac; approve the landing "
    "again once rekordbox is quit",
    status.BACKUP_STALE: "a backup is five days old or its age is unknown; approve the landing "
    "again after a backup",
    status.VOLUME_AWAY: "the library's volume is not on the Mac; approve the landing again once "
    "it is back",
}
#: Said beside a blocker the Mac could not read, never read as clear.
UNKNOWN = "the Mac could not tell whether this check passes, so nothing was approved"


@dataclass(frozen=True, slots=True)
class Offer:
    """The one landing a phone may be shown, read off its run's kept screen."""

    run_id: str
    digest: str
    counts: dict[str, int]
    playlists: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Approval:
    """What one Approve came to: ``outcome`` is one of this module's."""

    outcome: str
    message: str = ""
    #: A live check's code (``status.BLOCKERS``), or the verb's refusal's reason.
    reason: str = ""
    run_id: str = ""
    #: The paired name of the phone whose Approve already landed this run and digest.
    applied_by: str = ""


def _count(shown: Mapping[str, Any], fact: str) -> int | None:
    value = shown.get(fact)
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def _playlists(shown: Mapping[str, Any]) -> tuple[str, ...] | None:
    """The INBOX playlists the landing fills, in the screen's own words, or None unread."""
    named = shown.get("account playlists")
    batch = shown.get("playlist")
    if named is None:
        if not isinstance(batch, str):
            return None
        return () if batch.startswith("none") else (batch,)
    if not isinstance(named, list) or not all(isinstance(one, str) for one in named):
        return None
    holds = shown.get("batch playlist holds")
    if not isinstance(holds, str) or not isinstance(batch, str):
        return None
    return (*named, *(() if holds.startswith("nothing") else (batch,)))


def offer_of(found: Mapping[str, Any]) -> Offer | None:
    """The offer one waiting landing makes, or None when its screen cannot be read whole."""
    shown = found.get("shown")
    digest = found.get("digest")
    run_id = found.get("run_id")
    if not isinstance(shown, Mapping) or not isinstance(digest, str) or not digest:
        return None
    if not isinstance(run_id, str) or not run_id:
        return None
    counts = {name: _count(shown, fact) for name, fact in COUNTS.items()}
    named = _playlists(shown)
    if any(value is None for value in counts.values()) or named is None:
        return None
    return Offer(run_id, digest, {name: int(value or 0) for name, value in counts.items()}, named)


def offered(wiring: auto_apply.Wiring | None) -> tuple[Offer | None, str]:
    """The one landing a phone may be shown now, or None and why not."""
    if wiring is None or wiring.landings is None:
        return None, NONE_WAITS
    waiting, unreadable = wiring.landings()
    if unreadable:
        return None, UNREAD
    landings = [one for one in waiting if one.get("gate") == GATE and one.get("verb") == VERB]
    if not landings:
        return None, NONE_WAITS
    if len(landings) > 1:
        return None, MANY_WAIT
    found = offer_of(landings[0])
    return (found, "") if found is not None else (None, UNCOUNTED)


def _phone(cfg: config.Config, phone: str) -> tuple[bool, bool]:
    """Whether the phone is paired and unrevoked now, and whether landing approval is on for it."""
    with store.open_store(cfg) as held:
        found = next((one for one in phones.listed(held) if one.phone == phone), None)
    live = found is not None and found.revoked_at is None
    return live, live and found is not None and found.landing


def shown(cfg: config.Config, phone: str, wiring: auto_apply.Wiring | None) -> dict[str, Any]:
    """What a phone shows: nothing of a landing unless landing approval is on for it."""
    _live, allowed = _phone(cfg, phone)
    quiet = {"enabled": allowed, "waiting": False, "run_id": None, "digest": None,
             "counts": None, "playlists": [], "note": ""}
    if not allowed:
        return quiet
    found, why = offered(wiring)
    if found is None:
        return {**quiet, "note": "" if why == NONE_WAITS else why}
    return {**quiet, "waiting": True, "run_id": found.run_id, "digest": found.digest,
            "counts": dict(found.counts), "playlists": list(found.playlists)}


def approve(
    cfg: config.Config, phone: str, run_id: object, digest: object, *,
    wiring: auto_apply.Wiring, lock: threading.Lock,
    applied: MutableMapping[tuple[str, str], str] | None = None,
) -> Approval:
    """Land the landing ``run_id`` waits with at ``digest``, as ``phone``, or say why not.

    ``applied`` is each run and digest an Approve landed, to the phone that
    approved it, kept by the service across requests: a later Approve of one,
    refused as stale or nothing waits, says which phone already landed it.
    """
    if not isinstance(digest, str) or not digest or not isinstance(run_id, str) or not run_id:
        return Approval(STALE, "the approval names no landing; read the landing again")
    with lock:
        done = _approve(cfg, phone, run_id, digest, wiring)
        if applied is None:
            return done
        if done.outcome == APPLIED:
            applied[(run_id, digest)] = phone
        elif done.outcome in (STALE, NOTHING_WAITS) and (run_id, digest) in applied:
            name = _name(cfg, applied[(run_id, digest)])
            return dataclasses.replace(
                done, applied_by=name,
                message=f"already landed on the Mac, approved from {name}; nothing more was written",
            )
        return done


def _name(cfg: config.Config, phone: str) -> str:
    """The paired name ``phone`` gave itself, or its id when it has none."""
    with store.open_store(cfg) as held:
        return next((one.name for one in phones.listed(held) if one.phone == phone and one.name), phone)


def _approve(
    cfg: config.Config, phone: str, run_id: str, digest: str, wiring: auto_apply.Wiring,
) -> Approval:
    live, allowed = _phone(cfg, phone)
    if not live:
        return Approval(REVOKED, "this phone is no longer paired, so it approves nothing")
    if not allowed:
        return Approval(OFF, "landing approval is off for this phone; turn it on at the Mac "
                        "with crate swipe phones --landing-on, or approve the landing there")
    found, why = offered(wiring)
    if found is None:
        return Approval(NOTHING_WAITS, f"nothing was approved: {why}")
    if found.run_id != run_id or found.digest != digest:
        return Approval(STALE, "the landing changed since it was read; read it again")
    try:
        cfg = config.load()
        held = status.blockers(cfg)
    except CratekitError as exc:
        return Approval(WAITS, exc.cause.message, exc.cause.reason, run_id)
    if held:
        # A check the Mac read as refusing is named before one it could not read.
        first = sorted(held, key=lambda one: not one["known"])[0]
        said = BLOCKED.get(first["code"], first["code"])
        return Approval(WAITS, said if first["known"] else f"{UNKNOWN}: {said}", first["code"], run_id)
    try:
        # The ages rule every time, as the swipe's Approve mints, never a record reused.
        session.record_acknowledgment(cfg, decided_by=phone)
        done = wiring.dispatch(
            ["run", "decide", run_id, GATE, APPLY, "--actor", phone, "--expect-digest", digest,
             "--continue"]
        )
    except CratekitError as exc:
        return _refused(exc.cause.reason, exc.cause.message, run_id)
    if done.exit_code == ExitCode.OK:
        return Approval(APPLIED, "landed on the Mac", run_id=run_id)
    cause = done.cause
    if cause is None:
        return Approval(WAITS, f"the landing ended {done.exit_code!s} without a reason it could read",
                        "internal-error", run_id)
    return _refused(cause.reason, cause.message, run_id)


def _refused(reason: str, message: str, run_id: str) -> Approval:
    """A refusal of the Mac's: one that names another digest than the one shown is stale."""
    if reason in STALE_REASONS:
        return Approval(STALE, "the landing changed since it was read; read it again", reason, run_id)
    return Approval(WAITS, message, reason, run_id)


#: How each outcome answers the phone: a status and an error code.
HTTP: Mapping[str, tuple[int, str]] = {
    OFF: (403, "landing-not-allowed"),
    STALE: (409, "landing-stale"),
    NOTHING_WAITS: (409, "landing-nothing-waits"),
    WAITS: (409, "landing-waits"),
}


__all__ = [
    "APPLIED", "BLOCKED", "COUNTS", "GATE", "HTTP", "MANY_WAIT", "NOTHING_WAITS", "OFF", "REVOKED",
    "STALE", "UNCOUNTED", "UNREAD", "VERB", "WAITS", "Approval", "Offer", "approve", "offer_of",
    "offered", "shown",
]
