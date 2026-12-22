"""``crate favorites refresh``: every genre folder's Favorites made to mirror All Favorites (U119).

The one path that REMOVES a genre Favorites membership, behind its own
explicit gate: each folder's adds and removes are shown, and on approval
written through the genre favorites engine, the additions in one commit and
the removals in a second. The order is :func:`spine.run`'s, the gate asked
before the nothing to refresh check; the engine refuses a tree on the bridge.

ON THE REHEARSAL RULE (U1193): each membership taken out is a change, as is each
held one the commit moves as it closes up a playlist it adds to; each added, and
a Favorites playlist made, is an add. So a plan with a removal is refused until
``--rehearse`` wrote both halves on a copy.

Layer: modules.
"""

from __future__ import annotations

from cratekit.cli.output import Envelope, load_config
from cratekit.core import active_taxonomy, analysis_store, config, rb_writer, tree_registry
from cratekit.core.cause import CratekitError, Remedy, refuse
from cratekit.favorites import rehearsed, spine
from cratekit.intake import rehearsal_rule, rehearsal_verbs
from cratekit.write import genre_favorites, numbers

#: The gate, explicit: a removal is the one write that takes something away.
APPROVE_GATE = "favorites.refresh.approve"

#: The notes the verb carries on its warnings channel.
NOTHING_TO_REFRESH = "favorites-nothing-to-refresh"
REFRESHED = "favorites-refreshed"
LEFT_ALONE = "favorites-folders-left-alone"

#: The verb on the rehearsal rule (U1193), as its records and refusals name it.
VERB = rehearsal_verbs.Verb(name="favorites refresh", rehearse="crate favorites refresh --rehearse")

_ORIGIN = ("favorites", "refresh_cli")


def build(parser, entry) -> None:
    rehearsed.options(
        parser, "the memberships added and the ones taken out", if_required=True
    )
    parser.set_defaults(_handler=favorites_refresh)


def classify(
    plan: genre_favorites.RefreshPlan, gaps: tuple[rehearsed.Gap, ...] = ()
) -> rehearsal_rule.Classified:
    """Each membership taken out and each gap closed a change, each addition an add."""
    from cratekit.intake import land_native  # noqa: PLC0415 - the landing's own wording

    changed = [
        f"the row {row} is taken out of {folder.folder_display!r}'s {folder.playlist_display!r}"
        for folder in plan.folders
        for row in folder.removes
    ]
    changed.extend(land_native.gap_changes(gaps))
    return rehearsal_rule.Classified(
        adds=plan.adds + plan.creates, changes=len(changed), changed=tuple(changed)
    )


def beside(db, plan: genre_favorites.RefreshPlan) -> rehearsed.Reading:
    """What each folder's Favorites lacks, which the digest leaves out (R-788), and holds, where."""
    return rehearsed.Reading(
        adds=tuple([one.folder_id, one.playlist_id, list(one.adds)] for one in plan.folders),
        gaps=numbers.held_moves(
            db, [one.playlist_id for one in plan.folders if one.adds and one.playlist_id]
        ),
        places=numbers.places(
            db, (one.playlist_id for one in plan.folders if one.adds or one.removes)
        ),
    )


def planned(
    cfg: config.Config, declared, registry: tree_registry.Registry, *, seen=None
) -> genre_favorites.RefreshPlan:
    """The plan over the tree as it stands, through a handle opened to read and closed.

    ``seen(db, plan)`` reads what the rehearsal rule needs beside it, on its handle.
    """
    with spine.handle(cfg) as db:
        plan = genre_favorites.plan_refresh(cfg, db, declared, registry)
        if seen is not None:
            seen(db, plan)
        return plan


def _both_halves(cfg: config.Config, db, declared, registry, plan) -> genre_favorites.Refreshed:
    """The engine's write on this handle, the additions and then the removals."""
    return genre_favorites.apply_refresh(
        cfg,
        db,
        plan,
        declared=declared,
        registry=registry,
        analysis_roots=analysis_store.watch_roots(cfg),
        remove=True,
    )


def written(
    cfg: config.Config,
    declared,
    registry: tree_registry.Registry,
    plan: genre_favorites.RefreshPlan,
    *,
    adds_only: bool = False,
    settle=None,
) -> genre_favorites.Refreshed:
    """Apply the plan, both halves, through a handle of this function's own, opened to write.

    MARKED ADDS ONLY when the plan is, and ``settle`` refuses first a plan that
    would write other than was judged, as :func:`spine.handles` has them.
    """
    with spine.handle(cfg, write=True) as db, rb_writer.adds_only(db, adds_only):
        if settle is not None:
            settle(cfg, db, plan)
        return _both_halves(cfg, db, declared, registry, plan)


def _copied(cfg: config.Config, db, declared, plan) -> genre_favorites.Refreshed:
    """Both halves on a rehearsal's copy, a failure past the additions kept to its own reason."""
    try:
        return _both_halves(cfg, db, declared, tree_registry.read(cfg), plan)
    except genre_favorites.RefreshInterrupted as exc:
        # THE COPY'S ADDITIONS ARE NOBODY'S, so only what stopped it is said.
        if isinstance(exc.__cause__, CratekitError):
            raise exc.__cause__ from None
        raise


def _left_alone(plan: genre_favorites.RefreshPlan) -> list[dict[str, str]]:
    return spine.notes(
        (
            plan.unclaimed,
            LEFT_ALONE,
            f"{len(plan.unclaimed)} folder(s) under the tree are nobody's declared "
            f"bucket, or two folders carry one bucket's name, and were left alone: "
            + ", ".join(plan.unclaimed),
        )
    )


def _written(cfg, declared, registry, plan, **judged) -> genre_favorites.Refreshed:
    """The write, an interruption between its two commits said with what landed."""
    try:
        return written(cfg, declared, registry, plan, **judged)
    except genre_favorites.RefreshInterrupted as exc:
        # THE ADDITIONS LANDED: said with the count and the session, and the
        # failure that stopped the removals, keeping its own reason when it has one.
        inner = exc.__cause__
        cause = inner.cause if isinstance(inner, CratekitError) else None
        raise refuse(
            cause.reason if cause is not None else "internal-error",
            f"the refresh added {exc.partial.added} membership(s), committed in session "
            f"{exc.partial.session_id}, and then stopped before the removals were made "
            f"({cause.message if cause is not None else inner}); every favourite is in "
            f"its genre Favorites and nothing was taken out, so rehearse what is left "
            f"with {VERB.rehearse} and run it again to finish",
            remedy=cause.remediation.remedy if cause is not None else Remedy.REPORT_DEFECT,
            steps=cause.remediation.steps if cause is not None else (),
            origin=_ORIGIN,
            detail={"added": exc.partial.added, "session": exc.partial.session_id},
            inner=cause,
        ) from exc


def _done(
    plan: genre_favorites.RefreshPlan, done: genre_favorites.Refreshed
) -> tuple[dict, dict[str, str]]:
    totals = {"added": done.added, "removed": done.removed, "created": len(done.created)}
    return totals, spine.note(
        REFRESHED,
        f"{done.added} membership(s) added and {done.removed} removed "
        f"across {len(plan.folders)} genre folder(s), "
        f"{len(done.created)} Favorites playlist(s) created; every folder "
        f"read back from the database as its plan, and no track left the "
        f"collection; undo with a restore of session {done.session_id}",
    )


def favorites_refresh(ctx) -> Envelope:
    """Plan every folder's Favorites, ask, then add and remove and read back."""
    cfg = load_config(_ORIGIN)
    declared = active_taxonomy.load(cfg)
    registry = tree_registry.read(cfg)
    rule = rehearsed.Rule(
        ctx, cfg, VERB, classify=classify, beside=beside,
        again=lambda cfg, db, _plan: genre_favorites.plan_refresh(
            cfg, db, declared, tree_registry.read(cfg)
        ),
    )

    def admit(plan: genre_favorites.RefreshPlan, actor: str) -> None:
        rehearsal_verbs.assert_may_apply(VERB, APPROVE_GATE, *rule.judged(plan), actor=actor)

    return rule.run(
        APPROVE_GATE, genre_favorites,
        planned=lambda: planned(cfg, declared, registry, seen=rule.seen),
        written=lambda plan, marked: _written(
            cfg, declared, registry, plan, adds_only=marked, settle=rule.settle
        ),
        copied=lambda cfg, db, plan: _copied(cfg, db, declared, plan),
        admit=admit,
        idle=lambda plan: spine.note(
            NOTHING_TO_REFRESH,
            f"every genre Favorites already mirrors {plan.source_name!r}: "
            f"{len(plan.folders)} folder(s) checked, {plan.favourites} "
            f"favourite(s), nothing to add or remove",
        ),
        told=_left_alone,
        done=_done,
        gate_first=True,
    )


__all__ = [
    "APPROVE_GATE",
    "LEFT_ALONE",
    "NOTHING_TO_REFRESH",
    "REFRESHED",
    "VERB",
    "beside",
    "build",
    "classify",
    "favorites_refresh",
    "planned",
    "written",
]
