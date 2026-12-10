"""Rows named by id made favourites, exactly as a landed heart is (U989).

``crate favorites add`` asks; this module plans and writes. Each named row is
planned as an owned heart dated by the day given, so the backfill's planner and
writer place it: All Favorites, that day's month, Pink where it has no colour.
Then the genre favourites engine's additive half puts every favourite in its
genre folder's Favorites, as an adoption's end runs it.

**NO NEW WRITER**: the placement is :func:`backfill.apply`'s, the genre adds
:func:`genre_favorites.refresh_additive`'s. **ADD ONLY**: nothing is taken out
or moved between months. **A ROW NAMING NO LIVE ROW REFUSES BY NAME** before
any gate. **THE GENRE ADDS ARE PREDICTED AND DIGESTED**, so the gate shows the
whole plan and an answer over a moved one refuses.

Layer: modules.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from cratekit.core import config, convergence, tree_registry
from cratekit.core.cause import CratekitError, Remedy, refuse
from cratekit.favorites import backfill, placement, spine
from cratekit.write import genre_favorites, trees

#: The refusal when a named row is not a live content row.
ROW_UNKNOWN = "favorites-row-unknown"

#: The refusal when the rows or the date given cannot be read.
INVALID = "favorites-add-invalid"

#: Where a named row's date came from, as the screen names it.
NAMED = "named"

_ORIGIN = ("favorites", "add")


def _invalid(message: str, detail: dict[str, Any]) -> CratekitError:
    return refuse(INVALID, message, remedy=Remedy.FIX_COMMAND_LINE, origin=_ORIGIN, detail=detail)


def day(said: str | None, *, now: datetime | None = None) -> datetime:
    """The moment the rows are dated by: ``YYYY-MM-DD`` at noon UTC, else now in UTC."""
    if said is None:
        return (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    try:
        parsed = datetime.strptime(said.strip(), "%Y-%m-%d")
    except ValueError:
        raise _invalid(
            f"the date {said!r} is not a day written YYYY-MM-DD, so no row was planned",
            {"date": said},
        ) from None
    return parsed.replace(hour=12, tzinfo=timezone.utc)


def row_ids(row: str | None, rows_file: str | None) -> tuple[str, ...]:
    """The row ids asked for, from one id or a file of one per line, in order, each once.

    A blank line and a line opening ``#`` are skipped. One of the two is
    required, and both together refuse, so a run never names more than it says.
    """
    row = (row or "").strip() or None
    if bool(row) == bool(rows_file):
        raise _invalid(
            "name one row id, or a file of row ids with --rows, and not both",
            {"row": row or "", "rows": rows_file or ""},
        )
    if row:
        said = [row]
    else:
        try:
            text = Path(str(rows_file)).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as exc:
            raise _invalid(
                f"the file of row ids {rows_file!r} could not be read: {exc}",
                {"rows": str(rows_file)},
            ) from None
        said = [line.strip() for line in text.splitlines()]
    kept = (one for one in said if one and not one.startswith("#"))
    ids = tuple(dict.fromkeys(kept))
    if not ids:
        named = f"the file of row ids {rows_file!r}" if rows_file else f"the row {row!r}"
        raise _invalid(f"{named} names no row", {"row": row or "", "rows": rows_file or ""})
    return ids


def named_hearts(db: Any, ids: Sequence[str], when: datetime) -> tuple[backfill.OwnedHeart, ...]:
    """Each named row as a heart dated ``when``, or the refusal naming every row not live."""
    return dated_hearts(db, [(content_id, when) for content_id in ids])


def dated_hearts(
    db: Any, dated: Sequence[tuple[str, datetime]]
) -> tuple[backfill.OwnedHeart, ...]:
    """Each named row as a heart dated by its own moment (U992), or the refusal naming every row not live."""
    hearts: list[backfill.OwnedHeart] = []
    unknown: list[str] = []
    for content_id, when in dated:
        row = db.get_content(ID=str(content_id))
        if row is None or trees.soft_delete_marker(row):
            unknown.append(str(content_id))
            continue
        hearts.append(
            backfill.OwnedHeart(
                ref="",
                path=Path(str(getattr(row, "FolderPath", "") or "")),
                content_id=str(row.ID),
                title=str(getattr(row, "Title", "") or ""),
                job_id="",
                hearted=when,
                dated_by=NAMED,
            )
        )
    if unknown:
        raise refuse(
            ROW_UNKNOWN,
            f"{len(unknown)} row id(s) name no live track in this library: "
            f"{', '.join(unknown)}; no row was made a favourite",
            remedy=Remedy.FIX_COMMAND_LINE,
            origin=_ORIGIN,
            detail={"rows": unknown},
        )
    return tuple(hearts)


@dataclass(frozen=True, slots=True)
class GenreAdd:
    """One named row the additive half puts in one genre folder's Favorites."""

    content_id: str
    folder: str


@dataclass(frozen=True, slots=True)
class AddPlan:
    """The named rows' placement, and what the genre half adds after it."""

    placed: backfill.BackfillPlan
    #: Every row asked for, in order.
    asked: tuple[str, ...]
    #: The named rows' genre adds, predicted on the read handle.
    genre: tuple[GenreAdd, ...] = ()
    #: How many other favourites the additive half also adds, which it always does.
    genre_others: int = 0
    #: Why the genre adds could not be predicted, empty when they were.
    genre_unread: str = ""
    #: Whether the taxonomy declares the genre Favorites at all.
    genre_declared: bool = True
    #: Each genre Favorites playlist already there the additive half adds to,
    #: by row id, whose gaps its commit closes (U1094). Not digested.
    genre_into: tuple[str, ...] = ()
    #: How many genre Favorites playlists the additive half makes. Not digested.
    genre_made: int = 0
    #: The day the rows are dated by.
    when: str = ""
    digest: str = ""

    @property
    def genre_runs(self) -> bool:
        """Whether the additive half has anything to add, or could not be told."""
        return bool(self.genre or self.genre_others or self.genre_unread)

    @property
    def writes(self) -> bool:
        """Whether a named row takes anything: the other favourites' genre adds alone are not this verb's."""
        return self.placed.writes or bool(self.genre)

    def identity(self) -> dict[str, Any]:
        return {
            "kind": "favorites-add",
            "placement": self.placed.identity(),
            "genre": [[one.content_id, one.folder] for one in self.genre],
            "genre_others": self.genre_others,
            "genre_unread": bool(self.genre_unread),
        }


@dataclass(frozen=True, slots=True)
class GenrePrediction:
    """What the additive half will write once the named rows are favourites."""

    #: The named rows' adds, each into one folder's Favorites.
    adds: tuple[GenreAdd, ...] = ()
    #: How many other favourites it also adds.
    others: int = 0
    #: Why it could not be predicted, empty when it was.
    unread: str = ""
    #: Each Favorites playlist already there that takes an add, by row id.
    into: tuple[str, ...] = ()
    #: How many Favorites playlists it makes to take an add.
    made: int = 0


def predict_genre(
    cfg: config.Config, db: Any, declared: Any, favourites: Iterable[str], named: Iterable[str]
) -> GenrePrediction:
    """The additive half's adds once ``named`` join ``favourites``: the named ones, the rest counted.

    A CLASS THE TAXONOMY DOES NOT DECLARE ADDS NOTHING, and an empty source
    cannot be planned until the placement fills it, which is said. ANY OTHER
    REFUSAL, A TREE ON THE BRIDGE AMONG THEM, IS THE VERB'S, before the gate.
    Each Favorites playlist that takes an add is named, or counted when made
    (U1094), so the rehearsal rule reads what its commit closes up.
    """
    sub = genre_favorites.favorites_class(declared)
    if sub is None:
        return GenrePrediction()
    registry = tree_registry.read(cfg)
    try:
        plan = genre_favorites.plan_refresh(cfg, db, declared, registry)
    except CratekitError as exc:
        if exc.cause.reason != genre_favorites.SOURCE_MISSING:
            raise
        # NOT THE REFUSAL'S SENTENCE: the source is empty until the placement fills it.
        return GenrePrediction(
            unread=f"{sub.signal_playlist!r} holds no live track until this placement fills it"
        )
    wanted = frozenset(named)
    after = frozenset(favourites) | wanted
    adds: list[GenreAdd] = []
    others = 0
    into: list[str] = []
    made = 0
    for folder in plan.folders:
        new = sorted((frozenset(folder.members) & after) - frozenset(folder.present))
        adds.extend(GenreAdd(one, folder.folder_display) for one in new if one in wanted)
        others += sum(1 for one in new if one not in wanted)
        if new and folder.playlist_id:
            into.append(folder.playlist_id)
        elif new:
            made += 1
    return GenrePrediction(tuple(adds), others, "", tuple(into), made)


def plan(
    cfg: config.Config,
    db: Any,
    *,
    source: str,
    declared: Any,
    ids: Sequence[str],
    when: datetime,
) -> AddPlan:
    """The named rows planned against the home and the genre folders, on this handle.

    A ROW ALREADY IN ALL FAVORITES AND A DATED PLAYLIST BESIDE IT is the
    backfill's already placed: it takes no membership and only Pink.
    """
    return plan_dated(
        cfg, db, source=source, declared=declared, dated=[(one, when) for one in ids],
        when=when.date().isoformat(),
    )


def plan_dated(
    cfg: config.Config,
    db: Any,
    *,
    source: str,
    declared: Any,
    dated: Sequence[tuple[str, datetime]],
    when: str,
    people: Mapping[str, Iterable[str]] | None = None,
) -> AddPlan:
    """:func:`plan` with each row dated by its own moment, as a swipe up is (U992).

    ``when`` is the day or days the screen names; the months are each row's own.
    ``people`` is whose favourite each row is (U1066), a row not named general.
    """
    home = placement.resolve_home(db, source)
    hearts = dated_hearts(db, dated)
    in_source = placement.members(db, home.source_id)
    filed = placement.filed(db, home)
    done = frozenset(in_source & filed)
    placed = tuple(one for one in hearts if one.content_id not in done)
    already = tuple((one.content_id, one.title) for one in hearts if one.content_id in done)
    gathered = backfill.BackfillPlan(
        hearts=placed, recolour=already, already=len(already),
        people=tuple(
            (str(row), tuple(sorted(frozenset(named))))
            for row, named in sorted((people or {}).items())
        ),
    )
    planned = backfill.replan(db, gathered, source=source)
    genre = predict_genre(cfg, db, declared, in_source, (one.content_id for one in hearts))
    shaped = AddPlan(
        placed=planned,
        asked=tuple(one.content_id for one in hearts),
        genre=genre.adds,
        genre_others=genre.others,
        genre_unread=genre.unread,
        genre_declared=genre_favorites.favorites_class(declared) is not None,
        genre_into=genre.into,
        genre_made=genre.made,
        when=when,
    )
    if shaped.writes and shaped.genre_runs:
        # THE CHECK THE GENRE WRITE ASKS, asked before the gate whenever the genre
        # half will run, an empty source included, so an unconverged tree refuses
        # the verb rather than skip the genre half after the placement. A plan
        # that writes nothing, or whose genre half adds nothing, is not refused.
        convergence.assert_tree_writable(cfg, db, declared.tree.id, tree_registry.read(cfg))
    return spine.digested(shaped)


def payload(planned: AddPlan, cfg: config.Config) -> dict[str, Any]:
    """The plan as the gate shows it: one item per row asked for."""
    shown = planned.placed.placements
    by_row = {one.content_id: one for one in shown.placements}
    colours = frozenset(shown.to_colour)
    moved = {row: name for row, _colour_id, name in shown.moves}
    held = {one.content_id: one.colour for one in shown.held}
    titles = {one.content_id: one.title for one in planned.placed.hearts}
    titles.update(dict(planned.placed.recolour))
    root = Path(cfg.library.root)
    paths = {
        one.content_id: (
            one.path.relative_to(root) if one.path.is_relative_to(root) else one.path
        )
        for one in planned.placed.hearts
    }
    items = []
    for row in planned.asked:
        one = by_row.get(row)
        items.append(
            {
                "action": "place" if one is not None else "already",
                "row": row,
                "title": titles.get(row, ""),
                "path": str(paths.get(row, "")),
                "month": one.month if one is not None else "",
                "into_source": bool(one and one.into_source),
                "into_month": bool(one and one.into_month),
                "into_colour": row in colours,
                "colour_to": moved.get(row, ""),
                "colour_held": held.get(row, ""),
                "genre": [add.folder for add in planned.genre if add.content_id == row],
            }
        )
    return spine.shown(planned, items, {
        "count": len(planned.asked),
        "adds": shown.adds,
        "creates": len(shown.creates),
        "colours": shown.colours,
        "recoloured by whose favourite": len(shown.moves),
        "colour held": len(shown.held),
        "already placed": planned.placed.already,
        "genre adds": len(planned.genre),
        "genre adds for other favourites": planned.genre_others,
    })


def facts(planned: AddPlan) -> dict[str, Any]:
    """The facts beside the items on the gate screen, one line per fact."""
    shown = planned.placed.placements
    home = shown.home
    facts: dict[str, Any] = {
        "into": f"{home.source_name!r} (row {home.source_id})"
        + (f" under {home.folder_name!r}" if home.folder_name else ""),
        "dated": planned.when,
        "rows to place": len(planned.placed.hearts),
        "memberships to add": shown.adds,
        "month playlists to create": list(shown.creates),
        "rows to colour Pink": (
            f"none, {skipped}" if (skipped := shown.colour_skipped) else len(shown.to_colour)
        ),
        "already placed": planned.placed.already,
        "genre Favorites to join": [f"{add.content_id} into {add.folder}" for add in planned.genre],
        "genre adds for other favourites": planned.genre_others,
    }
    if shown.held:
        facts["colour held"] = [one.said() for one in shown.held]
    if shown.moves:
        facts["rows recoloured by whose favourite"] = len(shown.moves)
    if planned.genre_unread:
        facts["genre Favorites"] = (
            f"planned after the placement, since {planned.genre_unread}"
        )
    if not planned.genre_declared:
        facts["genre Favorites"] = "none, the taxonomy declares no genre Favorites class"
    return facts


@dataclass(frozen=True, slots=True)
class Added:
    """What the write did: the placement, if any, and the genre half's outcome, if it ran."""

    placed: backfill.Backfilled | None = None
    genre: genre_favorites.AdditiveOutcome | None = None


def apply(
    cfg: config.Config,
    approved: AddPlan,
    *,
    source: str,
    declared: Any,
    placed_by: Any,
    analysis_roots: Iterable[Path | str],
    adds_only: bool = False,
) -> Added:
    """Place the approved rows through the backfill's writer, then run the genre additive half.

    ``placed_by(approved_backfill)`` is the backfill write on a handle of its
    own. THE PLACEMENT'S READ BACK IS ASKED BEFORE THE GENRE HALF RUNS, so a
    placement the database does not hold adds nothing more. ``adds_only``
    marks the genre half's own handle, as ``placed_by`` marks its (U1094).
    """
    done = None
    if approved.placed.writes:
        done = placed_by(approved.placed)
        backfill.assert_read_back(done)
    outcome = None
    if approved.genre_runs:
        outcome = genre_favorites.refresh_additive(
            cfg, declared, analysis_roots=analysis_roots, adds_only=adds_only
        )
    return Added(placed=done, genre=outcome)


def assert_read_back(done: Added) -> None:
    """Refuse an answer the database does not hold: the placement's, then the genre half's."""
    if done.placed is not None:
        backfill.assert_read_back(done.placed)
    refreshed = done.genre.refreshed if done.genre is not None else None
    if refreshed is not None:
        genre_favorites.assert_read_back(refreshed)


__all__ = [
    "Added",
    "AddPlan",
    "GenreAdd",
    "GenrePrediction",
    "INVALID",
    "NAMED",
    "ROW_UNKNOWN",
    "apply",
    "assert_read_back",
    "dated_hearts",
    "day",
    "facts",
    "named_hearts",
    "payload",
    "plan",
    "plan_dated",
    "predict_genre",
    "row_ids",
]
