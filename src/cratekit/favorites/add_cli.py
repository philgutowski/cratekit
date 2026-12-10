"""``crate favorites add``: one row, or a file of rows, made favourites by row id (U989).

Each row ends where a heart ends after a landing and a refresh: All Favorites,
its month, Pink where it has no colour, and its genre folder's Favorites. The
order is :func:`spine.run`'s: the acknowledgment, the plan on a handle opened
to read, one explicit gate over the digested plan, then the write.

ON THE REHEARSAL RULE (U1094): the plan is classified into adds and changes,
so one that only adds (memberships in All Favorites, its month and the genre
Favorites, rows already carrying a favourite colour) goes straight to its gate,
read ``skipped``, while Pink on a row that existed, a colour moved by person, a
month made among months, or a held membership a commit's closing up moves, is
a change and is rehearsed first. ``--rehearse`` writes the plan, placement and
genre half, on a copy; the placement's handle and the genre half's own are
both marked adds only when the plan is.

Layer: modules.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from cratekit.cli.output import Envelope, digest_of, load_config
from cratekit.core import active_taxonomy, analysis_store, config, session, tree_registry
from cratekit.core.cause import Outcome, refuse
from cratekit.favorites import add, backfill, colour, placement, spine
from cratekit.intake import rehearsal_rule, rehearsal_verbs
from cratekit.write import genre_favorites, numbers

#: The gate, explicit: a write to the live library's playlists and colours.
APPROVE_GATE = "favorites.add.approve"

#: The notes the verb carries on its warnings channel.
NOTHING_TO_ADD = "favorites-add-nothing"
ADDED = "favorites-added"
#: A row a person coloured otherwise, left as it is and named.
COLOUR_HELD = "favorites-add-colour-held"
#: No live Pink row, so the memberships are placed and nothing is coloured.
PINK_MISSING = colour.PINK_COLOUR_MISSING
#: The genre half did not run to its end; the placement stands.
GENRE_SKIPPED = "favorites-add-genre-skipped"
#: The plan was written on a copy and recorded, nothing in the library.
REHEARSED = "favorites-add-rehearsed"

#: The verb on the rehearsal rule (U1094), as its records and refusals name it.
VERB = rehearsal_verbs.Verb(
    name="favorites add", rehearse="crate favorites add, the same rows and date, with --rehearse"
)

_ORIGIN = ("favorites", "add_cli")


def build(parser, entry) -> None:
    parser.add_argument("row", nargs="?", default=None, metavar="ROW", help="one content row id")
    parser.add_argument(
        "--rows", default=None, metavar="FILE", help="a file of content row ids, one per line"
    )
    parser.add_argument(
        "--date", default=None, metavar="YYYY-MM-DD",
        help="the day whose month the rows join; today in UTC when absent",
    )
    parser.add_argument(
        "--rehearse", action="store_true",
        help=(
            "rehearse the plan instead of asking to apply it: write the placement and "
            "the genre half on a copy of the database in a scratch area of this run's "
            "own, check the copy, record the plan's digest (with the gaps its commits "
            "would close, when it has any) and remove the area; "
            "nothing in the library is written"
        ),
    )
    parser.add_argument(
        "--if-required", action="store_true",
        help=(
            "rehearse only when the rehearsal rule requires it: the plan changes a "
            "row or playlist already there, holds more items than "
            "gates.rehearsal_threshold, or the verb's write is unproven or changed "
            "since its last equal rehearsal; otherwise nothing is copied and the "
            "answer says skipped, adds only, and why; implies --rehearse"
        ),
    )
    parser.set_defaults(_handler=favorites_add)


#: The held memberships each half's commit would move as it closes up a
#: playlist's gaps, read on the handle the plan was made on: the placement's
#: (All Favorites and its months), then the genre half's (its Favorites).
Gaps = tuple[tuple[tuple[str, str, int, int], ...], tuple[tuple[str, str, int, int], ...]]


def gaps_of(db: Any, planned: add.AddPlan) -> Gaps:
    """What closing up the playlists this plan adds to would move, on ``db`` (U1094, R-2585)."""
    from cratekit.intake import land_native  # noqa: PLC0415 - the landing's own reader

    placed = land_native.owned_gaps(db, planned.placed) if planned.placed.writes else ()
    genre = numbers.held_moves(db, planned.genre_into) if planned.genre_runs else ()
    return placed, genre


def classify(planned: add.AddPlan, gaps: Gaps = ((), ())) -> rehearsal_rule.Classified:
    """The plan split into adds and changes, as the landing reads its hearts (U1094).

    The placement is read as :func:`land_native.classify_owned` reads the owned
    hearts: a membership in All Favorites or its month an add; Pink on a row
    that existed, a colour moved by whose favourite it is, a month made among
    the months already there, and each held membership its closing up moves,
    changes. The genre half: each membership it adds, the named rows' and the
    other favourites' it always adds too, and each Favorites playlist it makes
    (appended, renumbering no sibling), adds; each held membership its closing
    up moves, a change. A genre half that cannot be predicted before the
    placement fills an empty source is a change, since what it writes is unknown.
    """
    from cratekit.intake import land_native  # noqa: PLC0415 - the landing's own reading

    placed_gaps, genre_gaps = gaps
    placement_classified = (
        land_native.classify_owned(planned.placed, placed_gaps)
        if planned.placed.writes
        else rehearsal_rule.Classified(adds=0, changes=0)
    )
    adds = placement_classified.adds
    changed = list(placement_classified.changed)
    if planned.genre_runs:
        adds += len(planned.genre) + planned.genre_others + planned.genre_made
        changed.extend(land_native.gap_changes(genre_gaps))
        if planned.genre_unread:
            changed.append(
                f"the genre Favorites are planned only after the placement, since "
                f"{planned.genre_unread}, so what they write is not known before they run"
            )
    return rehearsal_rule.Classified(adds=adds, changes=len(changed), changed=tuple(changed))


def rehearsal_digest(planned: add.AddPlan, gaps: Gaps) -> str:
    """What a rehearsal of this plan is kept under: its digest, and its gaps when it has any.

    The plan's own digest, which ``swipe apply`` shares, is unchanged; a gap
    made after a rehearsal makes that rehearsal no rehearsal of this plan.
    """
    moved = [list(one) for one in (*gaps[0], *gaps[1])]
    if not moved:
        return planned.digest
    return digest_of({"plan": planned.digest, "gaps": moved})


def _rehearsed_write(planned: add.AddPlan, *, source: str, declared: Any):
    """The plan's write on a rehearsal's copy, both halves on its one marked handle, read back."""

    def write(area_cfg: config.Config, db: Any) -> dict[str, Any]:
        roots = analysis_store.watch_roots(area_cfg)
        facts: dict[str, Any] = {"hearts placed": 0, "colours": 0, "genre added": 0}
        if planned.placed.writes:
            done = backfill.apply(area_cfg, db, planned.placed, source=source, analysis_roots=roots)
            backfill.assert_read_back(done)
            facts["hearts placed"] = done.placed.added
            facts["colours"] = done.placed.colour_writes
        if planned.genre_runs:
            outcome = genre_favorites.additive_on(
                area_cfg, db, declared, tree_registry.read(area_cfg), analysis_roots=roots
            )
            if outcome.skipped:
                # A GENRE HALF THE COPY COULD NOT WRITE IS NO REHEARSAL OF IT.
                raise refuse(
                    outcome.cause or "internal-error",
                    f"the genre Favorites were not written on the copy: {outcome.skipped}",
                    origin=_ORIGIN,
                    detail={"skipped": outcome.skipped},
                )
            if outcome.refreshed is not None:
                genre_favorites.assert_read_back(outcome.refreshed)
                facts["genre added"] = outcome.refreshed.added
        return facts

    return write


def _idle(planned: add.AddPlan, source: str) -> str:
    """What a plan with nothing to write found, each clause one the plan read."""
    shown = planned.placed.placements
    colour = (
        f"no row is coloured, {shown.colour_skipped}"
        if shown.colour_skipped
        else "each carries a favourite colour, Pink, Blue or Purple, or a colour a person chose"
    )
    return (
        f"{len(planned.asked)} row(s) asked for: each is in {source!r} and a dated "
        f"playlist beside it, {colour}, and no genre Favorites would take it; "
        f"nothing was written"
    )


def _notes(planned: add.AddPlan) -> list[dict[str, str]]:
    shown = planned.placed.placements
    return spine.notes(
        (
            shown.colour_skipped,
            PINK_MISSING,
            f"no row is coloured: {shown.colour_skipped}; the memberships are placed "
            f"all the same",
        ),
        (
            shown.held,
            COLOUR_HELD,
            f"{len(shown.held)} row(s) carry a colour a person chose and keep it: "
            + "; ".join(one.said() for one in shown.held),
        ),
    )


def _done(planned: add.AddPlan, done: add.Added) -> tuple[dict, dict[str, str]]:
    placed = done.placed.placed if done.placed is not None else None
    refreshed = done.genre.refreshed if done.genre is not None else None
    totals = {
        "added": placed.added if placed else 0,
        "created": len(placed.created) if placed else 0,
        "coloured": len(placed.coloured) if placed else 0,
        "genre added": refreshed.added if refreshed else 0,
    }
    said = placed.said() if placed else "no membership placed and no row coloured"
    genre = f"{totals['genre added']} genre Favorites membership(s) added"
    undo = (
        f"; undo with a restore of session {done.placed.session_id}"
        if done.placed is not None
        else ""
    )
    return totals, spine.note(
        ADDED,
        f"{said}; {genre}, for {len(planned.asked)} row(s) asked; every playlist read "
        f"back from the database holds its rows and nothing was taken out{undo}",
    )


def _rehearse(ctx, cfg: config.Config, planned: add.AddPlan, gaps: Gaps, *, source: str,
              declared: Any) -> Envelope:
    """``--rehearse``: the plan written on a copy and recorded, or skipped when not required."""
    data = add.payload(planned, cfg)
    if not planned.writes:
        return ctx.envelope(
            data=data, outcome=Outcome.NO_OP,
            warnings=[spine.note(NOTHING_TO_ADD, _idle(planned, source))],
        )
    needed = rehearsal_verbs.requirement(VERB, classify(planned, gaps), cfg)
    key = rehearsal_digest(planned, gaps)
    if getattr(ctx.args, "if_required", False) and not needed.required:
        said = rehearsal_verbs.skipped(key, needed)
        return ctx.envelope(data={**data, "totals": {**data["totals"], "rehearsal": said}})
    facts = rehearsal_verbs.rehearse(
        cfg, ctx.run.run_id, VERB, digest=key,
        plan=[str(item) for item in data["items"]], needed=needed,
        write=_rehearsed_write(planned, source=source, declared=declared),
    )
    return ctx.envelope(
        data={**data, "totals": {**data["totals"], "rehearsal": facts}},
        warnings=[
            spine.note(
                REHEARSED,
                f"the plan was rehearsed on a copy: {facts['hearts placed']} membership(s) "
                f"placed, {facts['colours']} colour(s), {facts['genre added']} genre "
                f"Favorites membership(s), read back and checked; nothing in the library "
                f"was written, so run crate favorites add again, without --rehearse, to "
                f"make them favourites",
            )
        ],
    )


def favorites_add(ctx) -> Envelope:
    """Plan the named rows, ask, then place them and run the genre additive half."""
    args = ctx.args
    cfg = load_config(_ORIGIN)
    declared = active_taxonomy.load(cfg)
    source = placement.source_name(declared)
    ids = add.row_ids(getattr(args, "row", None), getattr(args, "rows", None))
    when = add.day(getattr(args, "date", None))
    # EACH PLAN WITH THE GAPS ITS COMMITS WOULD CLOSE, read on the handle it was planned on.
    gapped: dict[int, Gaps] = {}

    def plan_on(cfg, db, source) -> add.AddPlan:
        planned = add.plan(cfg, db, source=source, declared=declared, ids=ids, when=when)
        gapped[id(planned)] = gaps_of(db, planned)
        return planned

    planned_by, placed_by = spine.handles(backfill, plan=plan_on)
    # --if-required ALONE IS A REHEARSAL ONLY WHEN THE RULE REQUIRES ONE.
    if getattr(args, "rehearse", False) or getattr(args, "if_required", False):
        # BEFORE THE PLAN IS BUILT (R-733), as the apply asks it.
        session.assert_backup_acknowledged(cfg)
        planned = planned_by(cfg, source=source)
        return _rehearse(
            ctx, cfg, planned, gapped.get(id(planned), ((), ())), source=source,
            declared=declared,
        )

    def judged(planned: add.AddPlan) -> tuple[rehearsal_rule.Requirement, dict[str, Any]]:
        gaps = gapped.get(id(planned), ((), ()))
        needed = rehearsal_verbs.requirement(VERB, classify(planned, gaps), cfg)
        return needed, rehearsal_verbs.verdict(VERB, rehearsal_digest(planned, gaps), needed)

    def admit(planned: add.AddPlan, actor: str) -> None:
        # ANY ANSWER ONLY OVER ONE THE RULE REQUIRES (U1094).
        needed, found = judged(planned)
        rehearsal_verbs.assert_may_apply(VERB, APPROVE_GATE, found, needed, actor=actor)

    outcome: list[add.Added] = []

    def written(planned: add.AddPlan) -> add.Added:
        needed, found = judged(planned)
        marked = needed.classified.adds_only
        done = add.apply(
            cfg, planned, source=source, declared=declared,
            placed_by=lambda approved: placed_by(cfg, approved, source=source, adds_only=marked),
            analysis_roots=analysis_store.watch_roots(cfg),
            adds_only=marked,
        )
        # PROVEN ONLY BY A WRITE THAT READ BACK WHOLE, its genre half included.
        add.assert_read_back(done)
        if done.genre is None or not done.genre.skipped:
            rehearsal_verbs.prove(VERB, ctx.run.run_id, found, needed)
        outcome.append(done)
        return done

    envelope = spine.run(
        ctx, cfg, APPROVE_GATE, add,
        planned=lambda: planned_by(cfg, source=source),
        written=written,
        payload=lambda planned: add.payload(planned, cfg),
        idle=lambda planned: spine.note(NOTHING_TO_ADD, _idle(planned, source)),
        told=_notes,
        done=_done,
        shown=lambda planned: {**add.facts(planned), **rehearsal_verbs.facts(*judged(planned))},
        admit=admit,
    )
    genre = outcome[0].genre if outcome else None
    if genre is None or not genre.skipped:
        return envelope
    skipped = spine.note(
        GENRE_SKIPPED,
        f"the genre Favorites were not all added: {genre.skipped}; the placement "
        f"stands, and crate favorites refresh adds what is owed",
    )
    return replace(envelope, warnings=(*envelope.warnings, skipped))


__all__ = [
    "ADDED",
    "APPROVE_GATE",
    "COLOUR_HELD",
    "GENRE_SKIPPED",
    "NOTHING_TO_ADD",
    "PINK_MISSING",
    "REHEARSED",
    "VERB",
    "build",
    "classify",
    "favorites_add",
    "gaps_of",
    "rehearsal_digest",
]
