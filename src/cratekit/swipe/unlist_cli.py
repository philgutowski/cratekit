"""``crate swipe unlist``: take each disliked version off the account's synced playlists (U1001).

The rules are :mod:`cratekit.swipe.unlist`'s; this is the order a person meets them in:

* the versions ``swipe apply`` recorded and no pass settled are read from the
  answers store and the outbound ledger; none is a no op that reads nothing
  from the account and asks no gate;
* a reservation a stopped run left standing is released;
* the session records name the download report of each version's file, for its
  provider id and ISRC;
* every playlist the library syncs is read once, through ``sync removed``'s
  reader; the hearts are not read;
* the explicit gate ``swipe.unlist.confirm`` over the digest, every track shown
  with the playlist it leaves, every doubt and every playlist left said;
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
from cratekit.swipe import store
from cratekit.swipe import unlist as engine
from cratekit.sync import removed

#: The explicit gate the account's removals are asked behind.
CONFIRM_GATE = "swipe.unlist.confirm"

_ORIGIN = ("swipe", "unlist")


def build_unlist(parser: argparse.ArgumentParser, entry: Any) -> None:
    """Declare ``swipe unlist``."""
    del entry
    parser.set_defaults(_handler=swipe_unlist)


def _reads(cfg: config.Config, found: Any) -> list[engine.Read]:
    """Every synced playlist read once, against the account's listing read once."""
    from cratekit.label import catalogue  # noqa: PLC0415 - labels is toggleable
    from cratekit.modules.outbound import pairs  # noqa: PLC0415

    account = catalogue.resolve(cfg)
    listed = removed.account_listing(account)
    paired = pairs.PairStore(cfg).all()
    names = {key: one.name for key, one in paired.items() if one.name}
    names.update({one.account: one.name for one in found if one.name})
    synced = removed.synced(
        cfg, found, paired=frozenset(paired), swept_now=removed.job_playlists(cfg), listed=listed
    )
    return [engine.read(account, one, listed, names) for one in synced]


def swipe_unlist(ctx) -> Envelope:
    """Plan, ask, and only on ``apply`` take the planned tracks off and settle them."""
    cfg = config.load()
    with store.open_store(cfg) as held:
        recorded = store.off_account(held)
    waiting = engine.queued(recorded, ledger.settled_dislikes(cfg))
    if not waiting:
        return ctx.envelope(
            data=engine.payload(engine.Plan(), digest_of), outcome=Outcome.NO_OP
        )
    # A RESERVATION STILL STANDING IS A RUN STOPPED MID CALL: released before the
    # account is read again, so it vouches for nothing past its own run.
    ledger.release_dislike_reservations(cfg)
    records, _unreadable = session.scan_log(cfg)
    found = removed.downloaded(cfg, records)
    planned = engine.plan(
        engine.versions(waiting, found),
        _reads(cfg, found),
        removed_before=lambda arrival: ledger.dislike_removed(cfg, arrival),
    )
    data = engine.payload(planned, digest_of)
    remote = gated_account(ctx, cfg, planned, data, engine.shown(planned))
    if remote is None:
        return ctx.envelope(data=data, outcome=Outcome.NO_OP)
    done = engine.Unlisted()
    try:
        engine.apply(cfg, remote, planned, done)
    except CratekitError as exc:
        raise _part_way(exc, done) from exc
    applied = {"taken": {key: list(ids) for key, ids in done.taken.items()},
               "settled": list(done.settled)}
    return ctx.envelope(data={**data, "totals": {**data["totals"], "applied": applied}})


def gated_account(ctx, cfg: config.Config, planned: engine.Taking, data: dict, context: Any) -> Any:
    """The account's client once the explicit gate is answered ``apply``, else None.

    None too when the plan writes nothing, which asks no gate. Only here is the
    client resolved, so a plan read or refused never opens it. Shared with
    ``swipe unheart`` (U1002).
    """
    if not planned.writes:
        return None
    if ctx.gate.require(ctx.entry.gates[0], plan=data, context=context) != "apply":
        return None
    from cratekit.modules.outbound import account  # noqa: PLC0415

    return account.resolve(cfg)


def _part_way(exc: CratekitError, done: engine.Unlisted) -> CratekitError:
    """The failure with what was already taken off named; run again, it plans only the rest."""
    wrote = (
        f"before this failed {done.count} track(s) were taken off and recorded"
        if done.count
        else "no track was taken off before this failed"
    )
    cause = exc.cause
    return refuse(
        cause.reason,
        f"{wrote}, and no disliked version was settled. {cause.message}",
        remedy=cause.remediation.remedy,
        steps=(*cause.remediation.steps, "run crate swipe unlist again; it plans only what is left"),
        retryable=cause.retryable,
        origin=_ORIGIN,
        detail={**dict(cause.detail), "taken": {k: list(v) for k, v in done.taken.items()}},
        inner=cause,
    )


__all__ = ["CONFIRM_GATE", "build_unlist", "gated_account", "swipe_unlist"]
