"""``crate swipe unlist``: take each disliked version off the account's synced playlists (U1001).

The rules are :mod:`cratekit.swipe.unlist`'s; this is the order a person meets them in:

* the versions ``swipe apply`` recorded and no pass settled are read from the
  answers store and the outbound ledger; none is a no op that reads nothing
  from the account and asks no gate;
* a reservation a stopped run left standing is released;
* the session records name the download report of each version's file, for its
  provider id and ISRC, else the landing's record names the provider id of its
  row, else its title is read with its head off (U1038);
* every playlist the library syncs is read once, through ``sync removed``'s
  reader, those the versions were downloaded from first, and one a held read
  answers is not read at all (U1037); the hearts are not read. What a run the
  ceiling or the hour stops read whole and could hold is held for the next,
  a playlist written in the last half hour or listed with another count not;
* the explicit gate ``swipe.unlist.confirm`` over the digest, every track shown
  with the playlist it leaves, every doubt and every playlist left said;
* only ``apply`` resolves the account's client, which writes.

A cloud session never runs it against the account: its first live run is an
attended card's. Layer: modules. It names :mod:`cratekit.cli.output` and nothing
else from the command-line layer.
"""

from __future__ import annotations

import argparse
import dataclasses
from typing import Any

from cratekit.cli.output import Envelope, digest_of
from cratekit.core import config, jobs, naming, provider_gate, session
from cratekit.core.cause import CratekitError, Outcome, refuse
from cratekit.modules.outbound import ledger
from cratekit.swipe import store
from cratekit.swipe import unlist as engine
from cratekit.sync import removed, removed_kept

#: The explicit gate the account's removals are asked behind.
CONFIRM_GATE = "swipe.unlist.confirm"

_ORIGIN = ("swipe", "unlist")


def build_unlist(parser: argparse.ArgumentParser, entry: Any) -> None:
    """Declare ``swipe unlist``."""
    del entry
    parser.set_defaults(_handler=swipe_unlist)


def _reads(
    cfg: config.Config, found: Any, waiting: Any
) -> tuple[list[engine.Read], list[dict[str, str]]]:
    """Every synced playlist once, against the account's listing read once, through the held reads.

    THE STORE IS WRITTEN ON THE WAY OUT whatever stops the run, so a run the
    ceiling or the hour parks keeps what it read (U1037). Returned with what
    the store says of a read or a write refused, since that costs the next run calls.
    """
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
    kept = removed_kept.SyncedReads(cfg)
    reads: list[engine.Read] = []
    try:
        for one in engine.ordered(waiting, found, synced):
            reads.append(engine.read(account, one, listed, names, kept))
    except jobs.Parked as exc:
        kept.flush()
        raise jobs.Parked(_stopped(exc.cause, kept, reads)) from exc
    finally:
        kept.flush()
    return reads, [one for one in kept.warnings() if one["code"] != removed_kept.FROM_KEPT]


def _stopped(cause: Any, kept: removed_kept.SyncedReads, reads: list[engine.Read]) -> Any:
    """The park's cause, saying what this run read and what the next one will not read again."""
    if kept.unkept:
        said = (
            f"; the synced playlist(s) read whole on this run could not be held "
            f"({kept.unkept}), so running it again reads them again"
        )
        held = 0
    else:
        held = len(kept.kept)
        said = (
            f"; {held} synced playlist(s) read whole on this run are held and "
            f"{sum(one.held for one in reads)} came from held reads, so running crate swipe "
            f"unlist again reads only the rest while the account lists each unchanged"
        )
    return dataclasses.replace(
        cause, message=f"{cause.message}{said}", detail={**dict(cause.detail or {}), "kept": held}
    )


def identities(cfg: config.Config, waiting: Any, found: Any) -> tuple[engine.Version, ...]:
    """Each waiting version with the identity its download gave it (U1038), shared with
    ``swipe unheart``: the report, the landing's provider ids, the declared head read off."""
    from cratekit.modules.outbound import source  # noqa: PLC0415
    from cratekit.organize import account_mirror  # noqa: PLC0415

    template = source.name_template(cfg)
    return engine.versions(
        waiting, found, landed=account_mirror.landed_tracks(cfg),
        bare=lambda title: naming.strip_heads(title, template=template),
    )


def cost(reads: list[engine.Read]) -> dict[str, int]:
    """What the reads cost (U1037): from held reads, read now, and the command's calls so far."""
    held = sum(one.held for one in reads)
    return {
        "held": held,
        "read": sum(1 for one in reads if not one.held and one.state != engine.UNLISTED),
        "calls": provider_gate.command_spent(),
    }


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
    reads, warnings = _reads(cfg, found, waiting)
    planned = engine.plan(
        identities(cfg, waiting, found),
        reads,
        removed_before=lambda arrival: ledger.dislike_removed(cfg, arrival),
    )
    data = engine.payload(planned, digest_of)
    data["totals"]["reads"] = cost(reads)
    said = {**engine.shown(planned), "reads": data["totals"]["reads"]}
    if warnings:
        said["reads not held"] = [one["message"] for one in warnings]
    remote = gated_account(ctx, cfg, planned, data, said)
    if remote is None:
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=warnings)
    done = engine.Unlisted()
    try:
        engine.apply(cfg, remote, planned, done)
    except CratekitError as exc:
        raise _part_way(exc, done) from exc
    applied = {"taken": {key: list(ids) for key, ids in done.taken.items()},
               "settled": list(done.settled)}
    return ctx.envelope(
        data={**data, "totals": {**data["totals"], "applied": applied}}, warnings=warnings
    )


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


__all__ = ["CONFIRM_GATE", "build_unlist", "cost", "gated_account", "identities", "swipe_unlist"]
