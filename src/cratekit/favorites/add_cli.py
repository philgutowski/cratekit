"""``crate favorites add``: one row, or a file of rows, made favourites by row id (U989).

Each row ends where a heart ends after a landing and a refresh: All Favorites,
its month, Pink where it has no colour, and its genre folder's Favorites. The
order is :func:`spine.run`'s: the acknowledgment, the plan on a handle opened
to read, one explicit gate over the digested plan, then the write.

Layer: modules.
"""

from __future__ import annotations

from dataclasses import replace

from cratekit.cli.output import Envelope, load_config
from cratekit.core import active_taxonomy, analysis_store
from cratekit.favorites import add, backfill, colour, placement, spine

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
    parser.set_defaults(_handler=favorites_add)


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


def favorites_add(ctx) -> Envelope:
    """Plan the named rows, ask, then place them and run the genre additive half."""
    args = ctx.args
    cfg = load_config(_ORIGIN)
    declared = active_taxonomy.load(cfg)
    source = placement.source_name(declared)
    ids = add.row_ids(getattr(args, "row", None), getattr(args, "rows", None))
    when = add.day(getattr(args, "date", None))
    planned_by, placed_by = spine.handles(
        backfill,
        plan=lambda cfg, db, source: add.plan(
            cfg, db, source=source, declared=declared, ids=ids, when=when
        ),
    )
    outcome: list[add.Added] = []

    def written(planned: add.AddPlan) -> add.Added:
        done = add.apply(
            cfg, planned, source=source, declared=declared,
            placed_by=lambda approved: placed_by(cfg, approved, source=source),
            analysis_roots=analysis_store.watch_roots(cfg),
        )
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
    "build",
    "favorites_add",
]
