"""A paired phone approves the swipes waiting at the apply gate (U1010).

When answers wait for a person at ``swipe.apply.confirm``, any paired phone is
shown the counts of what the plan does, remove, favourite, genres, vocal
tags and energy bands (U1024), with the digest those counts were read from, and nothing else of the
plan, by Phillip's choice. Its Approve names that digest, and the Mac:

* takes the one apply lock the unattended runner holds, so two approvals, or
  an approval and a sync's own run, never run together, and a second phone
  approving the same digest finds the plan changed and applies nothing, told
  which phone's Approve applied it, by its paired name (U1058);
* reads the phone again, refusing one revoked while it waited (R-2270);
* plans again on a read only copy and refuses a digest that is no longer the
  plan's, minting nothing and writing nothing;
* refuses a phone paired as never removes (U1003) while the plan removes any
  row; with no removal it approves the rest;
* holds an Approve the phone does not say a person tapped to the removal limit
  of a run with nobody at the gate, ``swipe.auto_apply_max_removals`` (U1235):
  a plan over it waits for that tap, kept as waiting with its count, and a
  tapped Approve has no limit;
* then runs as the unattended run does (U994), with the phone's id as the
  actor: the backup acknowledgment minted by the ages rule, never the terminal
  rule, ``crate swipe apply`` driven to its gate, rehearsed on a copy, and the
  gate answered with ``run decide --actor PHONE --expect-digest DIGEST``, so
  the run's own offer must be the digest the phone showed.

Every rule of the Mac holds with no override: rekordbox or its agent running,
a backup five days old or of unknown age, a backup copying the database (U1237),
the volume away, a rehearsal that fails or differs, each refuses, writes nothing to the database (one refused
after rows had left is kept as partly applied, as U994 keeps it), and is kept as
the last run with its reason; the reply carries the status line's code for it,
which the phone shows until it next reads the status (U1009).

It never starts or quits rekordbox and answers no gate but the apply gate.

Layer: modules. The dispatcher is handed in as :class:`auto_apply.Wiring`, by
:mod:`cratekit.cli.swipe_serve`; this names nothing of ``cli`` but ``cli.output``.
"""

from __future__ import annotations

import dataclasses
import threading
from collections.abc import Mapping, MutableMapping
from dataclasses import dataclass
from typing import Any

from cratekit.cli.output import timestamp
from cratekit.core import config
from cratekit.core.cause import CratekitError
from cratekit.swipe import apply as engine
from cratekit.swipe import (
    apply_cli,
    auto_apply,
    energies,
    favourites,
    genres,
    phones,
    plan,
    rules,
    status,
    store,
    vocals,
)

#: The full verb a person's approval drives: every kind, Liked and Disliked too.
VERB: tuple[str, ...] = ("swipe", "apply")

#: What a phone is told of the plan, in this order, and nothing else.
COUNTS: tuple[str, ...] = ("remove", "favourite", "genres", "vocals", "energy")

#: The outcomes of one approval besides a run's own (``auto_apply``'s).
STALE = "stale"
NOT_ALLOWED = "not allowed"
REVOKED = "revoked"
NOTHING_WAITS = "nothing waits"
#: U1235: an Approve nobody tapped, of a plan that removes more than the limit.
OVER_LIMIT = "over the limit"
TAPPED = "if you tapped Approve, close Sift, open it again and tap it once more"


def counts(planned: engine.ApplyPlan) -> dict[str, int]:
    """The plan's counts, read off the totals a terminal's gate shows; an energy band
    chosen (U1024) is counted, so a phone never approves a write it was not shown."""
    totals = apply_cli.payload(planned)["totals"]
    return {
        "remove": totals[plan.OFFERED] + totals[engine.FINISH],
        "favourite": totals[favourites.FAVOURITE],
        "genres": totals[genres.GENRE],
        "vocals": totals[vocals.VOCALS],
        "energy": totals[energies.ENERGY],
    }


def _over(planned: engine.ApplyPlan, limit: int) -> dict[str, int] | None:
    """What the plan removes and the limit it is over, or None within it (U1235)."""
    removes = counts(planned)["remove"]
    return {"remove": removes, "limit": limit} if removes > limit else None


def shown(cfg: config.Config) -> dict[str, Any]:
    """What a phone shows: whether anything waits, the counts, their digest, and whether they
    are over what an Approve nobody tapped may remove (U1235), the limit read again now."""
    planned = apply_cli.waiting_plan(cfg)
    if not planned.anything:
        return {"waiting": False, "digest": None, "counts": dict.fromkeys(COUNTS, 0), "over_limit": None}
    return {"waiting": True, "digest": planned.digest, "counts": counts(planned),
            "over_limit": _over(planned, config.load().swipe.auto_apply_max_removals)}


def may_remove(cfg: config.Config, phone: str) -> bool:
    """Whether ``phone`` may approve a plan that removes, by the rule :func:`approve`
    holds, so a phone paired as never removes is offered no Approve for one and its
    automatic Approve is never sent (U1053, R-2417)."""
    return _phone(cfg, phone)[1] == rules.REMOVE


@dataclass(frozen=True, slots=True)
class Approval:
    """What one Approve came to: ``outcome`` is one of this module's or a run's."""

    outcome: str
    message: str = ""
    run: store.UnattendedRun | None = None
    #: U1058. The paired name of the phone whose Approve already applied this digest,
    #: on a refusal as stale or nothing waits that only says it was applied before.
    applied_by: str = ""


def _phone(cfg: config.Config, phone: str) -> tuple[bool, str | None]:
    """Whether the phone is paired and unrevoked now, and its cap."""
    with store.open_store(cfg) as held:
        live = any(one.phone == phone and one.revoked_at is None for one in phones.listed(held))
        cap = store.read_context(held, cfg).cap(phone)
    return live, cap


def approve(
    cfg: config.Config, phone: str, digest: object, *, wiring: auto_apply.Wiring,
    lock: threading.Lock, by_hand: bool, applied: MutableMapping[str, str] | None = None,
) -> Approval:
    """Apply the plan ``digest`` names, as ``phone``, under the Mac's rules, or say why not.

    ``by_hand`` says a person tapped it; without that the removal limit holds (U1235).
    ``applied`` is each digest an Approve applied, to the phone that approved it,
    kept by the service across requests (U1058): a later Approve of one of them,
    refused as stale or nothing waits, says which phone already applied it.
    """
    if not isinstance(digest, str) or not digest:
        return Approval(STALE, "the approval names no plan; read the counts again")
    with lock:
        done = _approve(cfg, phone, digest, wiring, by_hand=by_hand)
        if applied is None:
            return done
        if done.outcome == auto_apply.APPLIED:
            applied[digest] = phone
        elif done.outcome in (STALE, NOTHING_WAITS) and digest in applied:
            name = _name(cfg, applied[digest])
            return dataclasses.replace(
                done, applied_by=name,
                message=f"already applied on the Mac, approved from {name}; nothing more was written",
            )
        return done


def _name(cfg: config.Config, phone: str) -> str:
    """The paired name ``phone`` gave itself, or its id when it has none."""
    with store.open_store(cfg) as held:
        return next((one.name for one in phones.listed(held) if one.phone == phone and one.name), phone)


def _approve(
    cfg: config.Config, phone: str, digest: str, wiring: auto_apply.Wiring, *, by_hand: bool,
) -> Approval:
    live, cap = _phone(cfg, phone)
    if not live:
        return Approval(REVOKED, "this phone is no longer paired, so it approves nothing")
    started = timestamp()
    try:
        cfg = config.load()
        planned = apply_cli.waiting_plan(cfg)
    except CratekitError as exc:
        return _kept(cfg, auto_apply.waited(exc.cause, None), started)
    if not planned.anything:
        return Approval(NOTHING_WAITS, "nothing waits to be applied now")
    if planned.digest != digest:
        return Approval(STALE, "the plan changed since these counts were read; read them again")
    if cap != rules.REMOVE and counts(planned)["remove"]:
        return Approval(
            NOT_ALLOWED,
            "this phone is paired as never removes, and the plan removes tracks; approve "
            "from a phone that may remove, or at the Mac",
        )
    over = None if by_hand else _over(planned, cfg.swipe.auto_apply_max_removals)
    if over is not None:
        held = auto_apply.keep(cfg, auto_apply.over_limit("", over["remove"], over["limit"]), started)
        # A phone's page loaded before U1235 never says a person tapped it.
        return Approval(OVER_LIMIT, f"{held.message}; {TAPPED}", held)
    # No limit left to hold: the run must offer the digest just counted, or nothing is written.
    mine = dataclasses.replace(wiring, actor=phone)
    found = auto_apply.attempt(cfg, mine, verb=VERB, expect=digest, limit=None)
    if found.outcome == auto_apply.APPLIED:
        auto_apply.close_held(cfg, mine)
    return _kept(cfg, found, started)


def _kept(cfg: config.Config, found: store.UnattendedRun, started: str) -> Approval:
    done = auto_apply.keep(cfg, found, started)
    if done.reason == auto_apply.STALE:
        return Approval(STALE, "the plan changed since these counts were read; read them again", done)
    return Approval(done.outcome, done.message, done)


#: The error code of an approval the Mac's rules refused; the status line says why.
WAITS = "approval-waits"

def status_code(reason: str) -> str:
    """The status line's code for a run's wait reason, as ``swipe.status`` says it. A backup
    copying the database passes on its own, so the phone reads again and offers the Approve
    again (U1237)."""
    return {
        auto_apply.REKORDBOX: status.REKORDBOX_OPEN, auto_apply.BACKUP: status.BACKUP_STALE,
        auto_apply.BACKING_UP: status.NONE,
    }.get(reason, status.NEEDS_PERSON)


#: How each outcome answers the phone: a status and an error code, or 200.
HTTP: Mapping[str, tuple[int, str]] = {
    STALE: (409, "approval-stale"),
    NOTHING_WAITS: (409, "approval-nothing-waits"),
    NOT_ALLOWED: (403, "approval-not-allowed"),
    OVER_LIMIT: (409, "approval-over-limit"),
}


__all__ = ["COUNTS", "HTTP", "NOTHING_WAITS", "NOT_ALLOWED", "OVER_LIMIT", "REVOKED", "STALE", "VERB", "WAITS", "status_code", "Approval", "approve", "counts", "may_remove", "shown"]
