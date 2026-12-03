"""What ``crate swipe apply`` would do with each row's standing dislike, and why (U990).

A dislike a phone sent is answered against a read only copy of the library,
the first answer that holds:

* ``no effect, already removed``: the row is gone or marked removed;
* ``left, not the track the phone was shown``: its artist, title or file
  location differs from what the phone was dealt;
* ``marked``: the weaker of ``swipe.dislike`` and its phone's cap says
  ``mark`` (U1003), so it removes nothing and the row joins Disliked;
* ``left, two rows claim its file``, or its file resolves to no row of its own;
* ``kept, in a playlist of yours``, naming each playlist;
* ``kept, named by a table rekordbox's removal was never measured on``;
* ``offered``.

A PLAYLIST OF YOURS is a live membership outside every tree Cratekit made: the
intake tree, the routing tree with its genre folders and their Favorites, every
recorded twin of an account playlist, Liked and Disliked (U1003), and the favourites home with the dated
playlists beside it that a favourites placement recorded making (R-2239). A
playlist beside All Favorites named like a month, ``Undated`` or a quarter that
no session record says Cratekit made is a person's: the name alone proves
nothing, since a person may name a playlist alike. The first three are
``sync removed``'s, through the functions both planners call. EVERY DOUBT KEEPS
THE ROW: a bridge tree, an unanchored root or a favourites home that cannot be
resolved names nothing, and a membership whose playlist row is missing is a
person's, named by its id. A label year playlist keeps the row (R-1823).

A ROW TWO PHONES DISLIKED IS ONE REMOVAL (U1058): the latest dislike stands and
is answered; every other dislike of the row still waiting is ``joined`` to it and
settles with it, an applied one with :data:`JOINED_WHY`.

THE MEMBERSHIP WALK IS PROVED COMPLETE, as ``deletion.library`` proves its own:
a short walk would read as "no playlist holds it" and offer the row.

Layer: modules. It writes nothing and calls no service; the verb hands it a
read only copy.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

from cratekit.cli.output import digest_of
from cratekit.core import config, locations, rb_writer, session, taxonomy, tree_registry
from cratekit.core.cause import CratekitError, Remedy, refuse
from cratekit.favorites import placeholders, placement
from cratekit.intake import set_playlist
from cratekit.swipe import answers, rules
from cratekit.sync import removed
from cratekit.write import trees

_ORIGIN = ("swipe", "plan")

#: The four answers a dislike can get; the first matches the store's settled state.
NO_EFFECT = str(answers.State.NO_EFFECT)
LEFT = removed.LEFT
KEPT = removed.KEPT
OFFERED = removed.OFFERED
#: U1003. A dislike the settings or its phone's cap only let mark.
MARKED = "marked"

#: Why, as the screen says it.
ALREADY_REMOVED = "already removed"
NOT_SHOWN = "not the track the phone was shown"
TWO_ROWS = "two rows claim its file"
NOT_ITS_FILE = "its file resolves to no row of its own"
IN_YOURS = removed.IN_YOURS
UNMEASURED = removed.UNMEASURED
#: Why a marked dislike stays, and the reason it settles ``kept`` with, which
#: the Disliked mirror reads back to know the dislike was marked.
MARKED_WHY = "marked, so it stays in the collection and sits in Disliked"

#: U1058. The reason a dislike settles with when another dislike of its row, from
#: any phone, stood and was applied: one removal, so the last apply counts it once.
JOINED_WHY = "removed with the dislike of this track that stood"

INCOMPLETE = "swipe-plan-incomplete"


@dataclass(frozen=True, slots=True)
class Planned:
    """One waiting dislike and its answer."""

    arrival: int
    #: The dislike as the phone sent it, with the row it was shown.
    dealt: answers.Answer
    answer: str = OFFERED
    why: str = ""
    #: The playlists of yours, or the tables, that keep it.
    kept_by: tuple[str, ...] = ()
    #: Every live playlist holding the row, by id, so a moved membership moves the digest.
    held_in: tuple[str, ...] = ()
    #: U1058. Every other dislike of the row still waiting, from any phone, by arrival:
    #: settled with this one, so a removal queued twice is one removal.
    joined: tuple[int, ...] = ()

    @property
    def content_id(self) -> str:
        return self.dealt.content_id

    def identity(self) -> dict[str, Any]:
        dealt = self.dealt
        return {
            "arrival": self.arrival, "phone": dealt.phone, "id": dealt.answer_id,
            "content_id": dealt.content_id, "artist": dealt.artist, "title": dealt.title,
            "location": dealt.location, "answer": self.answer, "why": self.why,
            "kept_by": list(self.kept_by), "held_in": list(self.held_in),
            # Only where another dislike joins it, so a pass with none digests as before.
            **({"joined": list(self.joined)} if self.joined else {}),
        }


@dataclass(frozen=True, slots=True)
class SwipePlan:
    """Every waiting dislike answered, digested."""

    answers: tuple[Planned, ...] = ()
    #: The memberships removing the offered rows would renumber (R-1830).
    renumbered: int = 0
    digest: str = ""

    @property
    def offered(self) -> tuple[Planned, ...]:
        return tuple(one for one in self.answers if one.answer == OFFERED)

    def count(self, answer: str) -> int:
        return sum(1 for one in self.answers if one.answer == answer)


def identity(plan: SwipePlan) -> dict[str, Any]:
    """What the digest covers: every answer with its memberships, and the renumbering."""
    return {
        "kind": "swipe-plan",
        "answers": [one.identity() for one in plan.answers],
        "renumbered": plan.renumbered,
    }


def digested(plan: SwipePlan) -> SwipePlan:
    """The plan with its digest."""
    return replace(plan, digest=digest_of(identity(plan)))


def waiting_dislikes(history: Iterable[answers.Recorded]) -> tuple[answers.Recorded, ...]:
    """Each row's standing swipe, when it is a dislike still waiting, in arrival order."""
    standing = (held.swipe for held in answers.latest(history).values())
    return tuple(
        sorted(
            (
                one for one in standing
                if one is not None and one.answer.kind is answers.Kind.DISLIKE
                and one.state is answers.State.WAITING
            ),
            key=lambda one: one.arrival,
        )
    )


def joined_dislikes(history: Iterable[answers.Recorded]) -> dict[int, tuple[int, ...]]:
    """Each standing waiting dislike's arrival, to the other dislikes of its row still
    waiting, in arrival order (U1058). A row two phones disliked is one removal: the
    later dislike stands, and the earlier settles with it."""
    rows = tuple(history)
    standing = {one.answer.content_id: one.arrival for one in waiting_dislikes(rows)}
    joined: dict[int, list[int]] = {}
    for one in rows:
        arrival = standing.get(one.answer.content_id)
        if (
            arrival is not None and one.arrival != arrival
            and one.answer.kind is answers.Kind.DISLIKE and one.state is answers.State.WAITING
        ):
            joined.setdefault(arrival, []).append(one.arrival)
    return {arrival: tuple(sorted(found)) for arrival, found in joined.items()}


def recorded_months(records: Iterable[session.SessionRecord]) -> frozenset[str]:
    """Every dated playlist a favourites placement recorded making, by id.

    Read from ``favorites_placed``, which a placement writes on its session only
    once its commit is witnessed: each month it wrote to, by name and row, and the
    names it made. ONLY A MADE ONE COUNTS: a month the placement found live and
    filed into may be one a person made first. An entry that cannot be read names
    nothing, so it keeps.
    """
    found: set[str] = set()
    for record in records:
        placed = record.detail.get(placement.PLACED_KEY)
        if not isinstance(placed, Mapping):
            continue
        created = placed.get("created")
        months = placed.get("months")
        if not isinstance(created, list) or not isinstance(months, list):
            continue
        made = {str(name) for name in created}
        for month in months:
            if isinstance(month, Mapping) and month.get("id") and str(month.get("name", "")) in made:
                found.add(str(month["id"]))
    return frozenset(found)


def _favourites_nodes(
    db: Any, declared: taxonomy.Taxonomy, records: Sequence[session.SessionRecord]
) -> frozenset[str]:
    """All Favorites and the dated playlists beside it a placement recorded making, or nothing
    when the home cannot be resolved."""
    try:
        home = placement.resolve_home(db, placement.source_name(declared))
    except CratekitError:
        return frozenset()
    made = recorded_months(records)
    return frozenset(
        {
            home.source_id,
            *(row for name, row in home.present.items() if placeholders.is_filing(name) and row in made),
        }
    )


def own_nodes(
    db: Any,
    *,
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    records: Sequence[session.SessionRecord],
    swiped: Iterable[str] = (),
) -> frozenset[str]:
    """Every playlist node Cratekit made, by id; a node in doubt is not among them.
    ``swiped`` is every playlist the answers store records making to mirror the answers."""
    return frozenset().union(
        removed.tree_nodes(db, declared.intake.id, registry),
        removed.tree_nodes(db, declared.tree.id, registry),
        *removed.recorded_twins(records).values(),
        _favourites_nodes(db, declared, records),
        {str(one) for one in swiped},
    )


def _incomplete(message: str, detail: Mapping[str, Any]) -> CratekitError:
    return refuse(INCOMPLETE, message, remedy=Remedy.RUN_DOCTOR, origin=_ORIGIN, detail=detail)


def _declared(rows: Any) -> int | None:
    """How many membership rows the database says it holds, or None when it cannot say."""
    try:
        return len(rows)
    except TypeError:
        pass
    try:
        return int(rows.count())
    except Exception:  # noqa: BLE001 - any failure to count is "it cannot say"
        return None


def held_memberships(db: Any, content_ids: Iterable[str]) -> dict[str, tuple[tuple[str, str], ...]]:
    """Each row's live memberships in playlists not marked removed, as (playlist id, name), PROVED COMPLETE.

    The whole membership table is walked and must reach the count the database
    declares. A live membership naming no row refuses, as ``deletion.library``
    refuses one; one marked removed is counted and holds nothing. One whose
    playlist row is missing is kept as a playlist named by its id. Each row's
    playlists come in id order, so the digest reads the set, not the walk's order.
    """
    wanted = {str(one) for one in content_ids}
    rows = db.get_playlist_songs()
    declared = _declared(rows)
    walked = 0
    found: dict[str, list[str]] = {}
    try:
        for row in rows:
            walked += 1
            if rb_writer.membership_removed(row):
                continue
            content_id = str(getattr(row, "ContentID", "") or "")
            if not content_id:
                raise _incomplete(
                    "a playlist membership in this library names no collection row, so what it "
                    "holds cannot be read; no dislike is planned over a membership nobody can address",
                    {"walked": walked},
                )
            if content_id in wanted:
                found.setdefault(content_id, []).append(str(row.PlaylistID))
    except CratekitError:
        raise
    except Exception as exc:  # noqa: BLE001 - any failure to walk is one refusal
        raise _incomplete(
            f"the walk of this library's playlist memberships failed after {walked} of them "
            f"({exc}), so no row can be shown to sit in no playlist of yours",
            {"walked": walked},
        ) from exc
    if declared is None or walked != declared:
        raise _incomplete(
            f"the database declares {declared if declared is not None else 'no count of'} playlist "
            f"memberships and the walk saw {walked}, so no row can be shown to sit in no "
            "playlist of yours",
            {"declared": declared, "walked": walked},
        )
    playlists = {str(row.ID): row for row in db.get_playlist()}
    held: dict[str, tuple[tuple[str, str], ...]] = {}
    for content_id, ids in found.items():
        live: list[tuple[str, str]] = []
        for playlist_id in sorted(set(ids)):
            row = playlists.get(playlist_id)
            if row is None:
                live.append((playlist_id, ""))
            elif not rb_writer.node_removed(row):
                live.append((playlist_id, str(getattr(row, "Name", "") or "")))
        held[content_id] = tuple(live)
    return held


def _same_text(shown: str, now: Any) -> bool:
    """One field as the phone was shown it and as the row holds it, in one Unicode form, edges
    trimmed, since a batch's fields are trimmed when recorded."""
    return unicodedata.normalize("NFC", shown.strip()) == unicodedata.normalize("NFC", str(now or "").strip())


def _shown(answer: answers.Answer, row: Any) -> bool:
    """Whether the row is still the track the phone was dealt."""
    return (
        _same_text(answer.artist, getattr(row, "ArtistName", ""))
        and _same_text(answer.title, getattr(row, "Title", ""))
        and locations.norm_for_compare(answer.location.strip())
        == locations.norm_for_compare(str(getattr(row, "FolderPath", "") or "").strip())
    )


def plan_swipe(
    cfg: config.Config,
    db: Any,
    *,
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    records: Sequence[session.SessionRecord],
    dislikes: Sequence[answers.Recorded],
    context: rules.Context | None = None,
    joined: Mapping[int, tuple[int, ...]] | None = None,
) -> SwipePlan:
    """Answer every waiting dislike against the library as it is now. Reads, writes nothing.

    ``context`` is the settings, the caps and the recorded playlists, read when the
    pass plans (U1003); none is the shipped values with no phone capped. ``joined`` is
    :func:`joined_dislikes`, the other waiting dislikes each one settles with (U1058).
    """
    context = context or rules.Context()
    joined = joined or {}
    planned: list[Planned] = []
    standing: list[Planned] = []
    for recorded in dislikes:
        answer = recorded.answer
        one = Planned(arrival=recorded.arrival, dealt=answer, joined=joined.get(recorded.arrival, ()))
        row = db.get_content(ID=answer.content_id)
        if row is None or trees.soft_delete_marker(row):
            planned.append(replace(one, answer=NO_EFFECT, why=ALREADY_REMOVED))
        elif not _shown(answer, row):
            planned.append(replace(one, answer=LEFT, why=NOT_SHOWN))
        elif rules.does(answer.kind, context.settings, context.cap(answer.phone)) == rules.MARK:
            planned.append(replace(one, answer=MARKED, why=MARKED_WHY))
        else:
            planned.append(one)
            standing.append(one)
    if standing:
        resolve = set_playlist.collection_rows(cfg, db)
        ids = [one.content_id for one in standing]
        members = held_memberships(db, ids)
        own = own_nodes(
            db, declared=declared, registry=registry, records=records,
            swiped=(one for ids in context.playlists.values() for one in ids),
        )
        unmeasured = rb_writer.CollectionRemoval.held(db, ids)
        answered = {
            one.arrival: _answer(
                one, resolve((one.dealt.location,)), held_by=members.get(one.content_id, ()), own=own,
                unmeasured=unmeasured.get(one.content_id, {}),
            )
            for one in standing
        }
        planned = [answered.get(one.arrival, one) for one in planned]
    offered = [one.content_id for one in planned if one.answer == OFFERED]
    plan = SwipePlan(
        answers=tuple(planned),
        renumbered=len(rb_writer.CollectionRemoval.renumbering(db, offered)) if offered else 0,
    )
    return digested(plan)


def _answer(
    one: Planned,
    resolved: tuple[str, str, str],
    *,
    held_by: Sequence[tuple[str, str]],
    own: frozenset[str],
    unmeasured: Mapping[str, int],
) -> Planned:
    """The answer a row still the phone's track gets, the first that holds."""
    one = replace(one, held_in=tuple(playlist_id for playlist_id, _name in held_by))
    row_id, _path, why = resolved
    if row_id != one.content_id:
        return replace(one, answer=LEFT, why=TWO_ROWS if why == set_playlist.AMBIGUOUS_ROWS else NOT_ITS_FILE)
    yours = removed.in_yours(held_by, own)
    if yours:
        return replace(one, answer=KEPT, why=IN_YOURS, kept_by=yours)
    if unmeasured:
        return replace(one, answer=KEPT, why=UNMEASURED, kept_by=tuple(sorted(unmeasured)))
    return replace(one, answer=OFFERED)
