"""``crate favorites split``: the quarter playlists under Favorites split into months and retired (U145).

A one time verb: each month it fills or makes and each quarter it retires is
shown, and on approval the memberships go in one commit and the emptied
quarters are retired in a second. A member dated nowhere goes to ``Undated``.
A library with no quarter left asks nothing, and a run stopped between its two
commits plans the same split again and finishes. The order is :func:`spine.run`'s.

ALWAYS REHEARSED (U1193): the split retires playlists that exist, so an apply is
refused until ``--rehearse`` wrote this split, both commits, on a copy. A run
stopped between its commits has less left to write, so it is rehearsed again.

Layer: modules.
"""

from __future__ import annotations

from cratekit.cli.output import Envelope, load_config
from cratekit.core import active_taxonomy
from cratekit.favorites import placeholders, placement, rehearsed, spine, split
from cratekit.intake import rehearsal_rule, rehearsal_verbs
from cratekit.write import numbers

#: The gate, explicit: a write that retires playlists of the live library.
APPROVE_GATE = "favorites.split.approve"

#: The notes the verb carries on its warnings channel.
NOTHING_TO_SPLIT = "favorites-no-quarter-left"
SPLIT = "favorites-quarters-split"
UNDATED = "favorites-split-undated"
JOBS_UNREAD = "favorites-split-jobs-unread"
WITHHELD = "favorites-split-hearts-withheld"
TAKEN_BACK = "favorites-split-hearts-taken-back"

#: The verb on the rehearsal rule (U1193), as its records and refusals name it.
VERB = rehearsal_verbs.Verb(name="favorites split", rehearse="crate favorites split --rehearse")

_ORIGIN = ("favorites", "split_cli")


def build(parser, entry) -> None:
    rehearsed.options(parser, "the months and the retired quarters")
    parser.set_defaults(_handler=favorites_split)


#: The plan on a handle opened to read and closed, and the write on its own write handle.
planned, written = spine.handles(split)


def classify(plan: split.SplitPlan, _gaps: tuple = ()) -> rehearsal_rule.Classified:
    """Every item a change: each month filled is half of a retirement, and each quarter one."""
    return rehearsed.every_change(
        [
            f"the month playlist {name!r} takes {plan.adding(name)} membership(s) of the "
            f"quarters retired behind it"
            for name in plan.months
        ]
        + [f"the quarter playlist {one.name!r} is retired" for one in plan.quarters]
    )


def beside(db, plan: split.SplitPlan) -> rehearsed.Reading:
    """What each month lacks, what it and each quarter retired holds, and the folder renumbered."""
    present = plan.home.present
    return rehearsed.Reading(
        adds=tuple(
            [name, present.get(name, ""), [one for one in ids if one not in plan.held[name]]]
            for name, ids in plan.months.items()
        ),
        places=numbers.places(
            db,
            [*(present.get(name, "") for name in plan.months),
             *(one.playlist_id for one in plan.quarters)],
        ),
        seats=rehearsed.seats(db, plan.home.folder_id),
    )


def _notes(plan: split.SplitPlan) -> list[dict[str, str]]:
    """What a person reads about the plan beside its counts, whatever the answer."""
    return spine.notes(
        (
            plan.undated,
            UNDATED,
            f"{len(plan.undated)} member(s) carry no date on any hearts job and the "
            f"account dates them nowhere, so they go to {placeholders.UNDATED!r} "
            f"and stay there: " + "; ".join(one.said() for one in plan.undated),
        ),
        (
            plan.taken_back,
            TAKEN_BACK,
            f"{len(plan.taken_back)} member(s) the author took out of "
            f"{plan.home.source_name!r} by hand go to no month, and their quarter "
            f"is retired all the same: " + "; ".join(one.said() for one in plan.taken_back),
        ),
        (
            plan.withheld,
            WITHHELD,
            f"the account's hearts listed short, {plan.withheld} withheld by the "
            f"provider, which does not say which; a member undated here may be one",
        ),
        (
            plan.unreadable,
            JOBS_UNREAD,
            f"{len(plan.unreadable)} hearts job(s) could not be read and were "
            f"skipped: {', '.join(plan.unreadable)}; a date only such a job froze "
            f"was not read",
        ),
    )


def _done(plan: split.SplitPlan, done: split.Split) -> tuple[dict, dict[str, str]]:
    months = ", ".join(
        f"{name} {count}{' (made)' if name in done.created else ''}"
        for name, _row, count in done.months
    )
    totals = {"added": done.added, "created": len(done.created), "retired": len(done.retired)}
    return totals, spine.note(
        SPLIT,
        f"{done.added} membership(s) added for {len(plan.members)} member(s) "
        f"of {len(done.retired)} quarter playlist(s), into {months}; "
        f"{', '.join(done.retired)} retired; every month read back from the "
        f"database holds its members, and no track left the collection; undo "
        f"with a restore of session {done.session_id}",
    )


def favorites_split(ctx) -> Envelope:
    """Find the quarter playlists, ask, then split them into months and retire them."""
    cfg = load_config(_ORIGIN)
    source = placement.source_name(active_taxonomy.load(cfg))
    rule = rehearsed.Rule(
        ctx, cfg, VERB, classify=classify, beside=beside,
        # THE APPROVED DATES REUSED, so neither write asks the account again.
        again=lambda _cfg, db, plan: split.replan(db, plan, source=source),
    )

    def admit(plan: split.SplitPlan, actor: str) -> None:
        rehearsal_verbs.assert_may_apply(VERB, APPROVE_GATE, *rule.judged(plan), actor=actor)

    return rule.run(
        APPROVE_GATE, split,
        planned=lambda: planned(cfg, source=source, seen=rule.seen),
        written=lambda plan, marked: written(
            cfg, plan, source=source, adds_only=marked, settle=rule.settle
        ),
        copied=spine.copied(split, source=source),
        admit=admit,
        idle=lambda plan: spine.note(
            NOTHING_TO_SPLIT,
            f"no quarter playlist sits beside {source!r}, so there is "
            f"nothing to split and nothing was written",
        ),
        told=_notes,
        done=_done,
    )


__all__ = [
    "APPROVE_GATE",
    "JOBS_UNREAD",
    "NOTHING_TO_SPLIT",
    "SPLIT",
    "TAKEN_BACK",
    "UNDATED",
    "VERB",
    "WITHHELD",
    "beside",
    "build",
    "classify",
    "favorites_split",
    "planned",
    "written",
]
