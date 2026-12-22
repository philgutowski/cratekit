"""``crate favorites order``: the Favorites folder put in order newest first (U180).

A one time verb: each playlist's position now and after is shown, and on
approval written in one commit, All Favorites on top, the months newest first,
``Undated``, then the rest in their relative order. A folder already in order
asks nothing. The order is :func:`spine.run`'s.

ALWAYS REHEARSED (U1193): every move is of a playlist that exists, so an apply
is refused until ``--rehearse`` wrote this order, from these positions, on a copy.

Layer: modules.
"""

from __future__ import annotations

from cratekit.cli.output import Envelope, load_config
from cratekit.core import active_taxonomy
from cratekit.favorites import order, placement, rehearsed, spine
from cratekit.intake import rehearsal_rule, rehearsal_verbs

#: The gate, explicit: a write to the positions of the live library's playlists.
APPROVE_GATE = "favorites.order.approve"

#: The notes the verb carries on its warnings channel.
IN_ORDER = "favorites-in-order"
ORDERED = "favorites-ordered"

#: The verb on the rehearsal rule (U1193), as its records and refusals name it.
VERB = rehearsal_verbs.Verb(name="favorites order", rehearse="crate favorites order --rehearse")

_ORIGIN = ("favorites", "order_cli")


def build(parser, entry) -> None:
    rehearsed.options(parser, "the order")
    parser.set_defaults(_handler=favorites_order)


#: The plan on a handle opened to read and closed, and the write on its own write handle.
planned, written = spine.handles(order, lambda _cfg, db, source: order.plan(db, source=source))


def classify(plan: order.OrderPlan, _gaps: tuple = ()) -> rehearsal_rule.Classified:
    """Every move a change: it renumbers a playlist that exists."""
    return rehearsed.every_change(
        f"the playlist {one.name!r} moves from position {one.at} to {one.to}" for one in plan.moves
    )


def beside(db, plan: order.OrderPlan) -> rehearsed.Reading:
    """Where each playlist of the folder sits now, which the digest leaves out."""
    return rehearsed.Reading(seats=rehearsed.seats(db, plan.home.folder_id))


def _done(plan: order.OrderPlan, done: order.Ordered) -> tuple[dict, dict[str, str]]:
    return {"moved": len(done.moved)}, spine.note(
        ORDERED,
        f"{len(done.moved)} playlist(s) moved in {plan.home.folder_name!r}, "
        f"which now reads {', '.join(done.order)}; read back from the "
        f"database in that order, and no membership changed; undo with a "
        f"restore of session {done.session_id}",
    )


def favorites_order(ctx) -> Envelope:
    """Read the Favorites folder, ask, then put it in order newest first."""
    cfg = load_config(_ORIGIN)
    source = placement.source_name(active_taxonomy.load(cfg))
    rule = rehearsed.Rule(
        ctx, cfg, VERB, classify=classify, beside=beside,
        again=lambda _cfg, db, _plan: order.plan(db, source=source),
    )

    def admit(plan: order.OrderPlan, actor: str) -> None:
        rehearsal_verbs.assert_may_apply(VERB, APPROVE_GATE, *rule.judged(plan), actor=actor)

    return rule.run(
        APPROVE_GATE, order,
        planned=lambda: planned(cfg, source=source, seen=rule.seen),
        written=lambda plan, marked: written(
            cfg, plan, source=source, adds_only=marked, settle=rule.settle
        ),
        copied=spine.copied(order, source=source),
        admit=admit,
        idle=lambda plan: spine.note(
            IN_ORDER,
            f"the folder {plan.home.folder_name!r} already reads {source!r} "
            f"first and its months newest first, so nothing was written",
        ),
        done=_done,
    )


__all__ = [
    "APPROVE_GATE",
    "IN_ORDER",
    "ORDERED",
    "VERB",
    "beside",
    "build",
    "classify",
    "favorites_order",
    "planned",
    "written",
]
