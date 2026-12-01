"""``crate swipe unheart``: take the heart off each favourite a dislike removed (U1002).

The rules are :mod:`cratekit.swipe.unheart`'s; this is the order a person meets them in:

* the favourites ``swipe apply`` recorded and no pass settled are read from the
  answers store and the outbound ledger; none is a no op that reads nothing
  from the account and asks no gate;
* a heart reservation a stopped run left standing is released, first, on every run;
* the session records name the download report of each version's file, for its
  provider id and ISRC, where a playlist job downloaded it; a file the hearts
  job downloaded is matched by its artist and title alone;
* the account's hearts are read once, whole, through ``intake``'s reader; no
  playlist is read;
* the explicit gate ``swipe.unheart.confirm`` over the digest, every heart
  shown, every doubt and a read left said;
* only ``apply`` resolves the account's client, which writes.

A cloud session never runs it against the account: its first live run is an
attended card's. Layer: modules. It names :mod:`cratekit.cli.output` and nothing
else from the command-line layer.
"""

from __future__ import annotations

import argparse
from typing import Any

from cratekit.cli.output import Envelope, digest_of
from cratekit.core import config, session
from cratekit.core.cause import CratekitError, Outcome, refuse
from cratekit.modules.outbound import ledger
from cratekit.swipe import store, unlist_cli
from cratekit.swipe import unheart as engine
from cratekit.sync import removed

#: The explicit gate the account's heart removals are asked behind.
CONFIRM_GATE = "swipe.unheart.confirm"

_ORIGIN = ("swipe", "unheart")


def build_unheart(parser: argparse.ArgumentParser, entry: Any) -> None:
    """Declare ``swipe unheart``."""
    del entry
    parser.set_defaults(_handler=swipe_unheart)


def swipe_unheart(ctx) -> Envelope:
    """Plan, ask, and only on ``apply`` take the planned hearts off and settle them."""
    cfg = config.load()
    with store.open_store(cfg) as held:
        recorded = store.off_account(held)
    # A RESERVATION STILL STANDING IS A RUN STOPPED MID CALL: released on every
    # run, so it vouches for nothing past its own, waiting work or none.
    ledger.release_heart_reservations(cfg)
    waiting = engine.queued(recorded, ledger.settled_hearts(cfg))
    if not waiting:
        return ctx.envelope(
            data=engine.payload(engine.Plan(), digest_of), outcome=Outcome.NO_OP
        )
    records, _unreadable = session.scan_log(cfg)
    found = removed.downloaded(cfg, records)
    from cratekit.label import catalogue  # noqa: PLC0415 - labels is toggleable

    planned = engine.plan(
        unlist_cli.identities(cfg, waiting, found),
        engine.read(catalogue.resolve(cfg)),
        removed_before=lambda arrival: ledger.heart_removed(cfg, arrival),
    )
    data = engine.payload(planned, digest_of)
    remote = unlist_cli.gated_account(ctx, cfg, planned, data, engine.shown(planned))
    if remote is None:
        return ctx.envelope(data=data, outcome=Outcome.NO_OP)
    done = engine.Unhearted()
    try:
        engine.apply(cfg, remote, planned, done)
    except CratekitError as exc:
        raise _part_way(exc, done) from exc
    applied = {"taken": list(done.taken), "settled": list(done.settled)}
    return ctx.envelope(data={**data, "totals": {**data["totals"], "applied": applied}})


def _part_way(exc: CratekitError, done: engine.Unhearted) -> CratekitError:
    """The failure with the hearts already taken off named; run again, it plans only the rest."""
    wrote = (
        f"before this failed {len(done.taken)} heart(s) were taken off and recorded"
        if done.taken
        else "no heart was taken off before this failed"
    )
    cause = exc.cause
    return refuse(
        cause.reason,
        f"{wrote}, and no disliked favourite was settled. {cause.message}",
        remedy=cause.remediation.remedy,
        steps=(*cause.remediation.steps, "run crate swipe unheart again; it plans only what is left"),
        retryable=cause.retryable,
        origin=_ORIGIN,
        detail={**dict(cause.detail), "taken": list(done.taken)},
        inner=cause,
    )


__all__ = ["CONFIRM_GATE", "build_unheart", "swipe_unheart"]
