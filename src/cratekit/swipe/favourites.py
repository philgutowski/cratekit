"""What ``crate swipe apply`` does with each row's standing favorite (U992).

A swipe up is a favourite exactly as favourites work now (decision 5 of idea
#1148): All Favorites, the month the phone swiped it, and its genre folder's
Favorites, through ``crate favorites add``'s own planner and the backfill's
writer. NO SECOND WRITER AND NO SECOND GATE: this plan is composed into ``swipe
apply``'s and its identity into the one digest.

ITS COLOUR SAYS WHOSE IT IS (U1066), by :func:`colour.colour_for`: a phone
assigned to Phil makes Blue favourites, one assigned to Lisa Purple, and one
assigned to nobody a general favourite, which on its own fills an uncoloured
row Pink and moves no colour. A row's people are Cratekit's record, every
phone whose own standing swipe on it is a favourite still waiting, and its
colour, Blue reading as Phil's and Purple as Lisa's; both people make it Pink.

Each row's standing favorite still waiting gets the first answer that holds:

* ``no effect, already removed``: the row is gone or marked removed;
* ``left, not the track the phone was shown``: it stays waiting;
* ``favourite``: placed, dated by the month of the swipe, not of the apply.

ADD ONLY, as the engine is. A FAVOURITE THAT CANNOT BE PLACED (the source
playlist absent or doubled) refuses the whole plan by name, before the
rehearsal and the gate, so the removals are not applied either and one gate
never half applies.

Layer: modules. It writes nothing; the verb hands it a read only copy.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from cratekit.core import config, taxonomy
from cratekit.core.cause import CratekitError, refuse
from cratekit.favorites import add, colour, placeholders, placement
from cratekit.swipe import answers, plan, rules
from cratekit.write import trees

_ORIGIN = ("swipe", "favourites")

#: The answer a favorite placed on this pass gets, as the screen shows it.
FAVOURITE = "favourite"

#: U1066. The reason another phone's favorite of a row settles with when the row's
#: standing favorite is placed: its person joins the record, so it stops waiting and
#: assigning its phone later never re-reads it. The last apply does not count it twice.
JOINED_WHY = "made a favourite with the favourite of this track that stood"


def waiting(history: Iterable[answers.Recorded]) -> tuple[answers.Recorded, ...]:
    """Each row's standing swipe, when it is a favorite still waiting, in arrival order."""
    standing = (held.swipe for held in answers.latest(history).values())
    return tuple(
        sorted(
            (
                one for one in standing
                if one is not None and one.answer.kind is answers.Kind.FAVORITE
                and one.state is answers.State.WAITING
            ),
            key=lambda one: one.arrival,
        )
    )


def favouring_answers(history: Iterable[answers.Recorded]) -> dict[str, tuple[answers.Recorded, ...]]:
    """Each row's favourites still waiting that stand for their own phone (U1066), in arrival order.

    PER PHONE, so a favourite another phone's later swipe replaced on the row
    still says whose it was, and one its own phone took back does not. ONLY ONE
    STILL WAITING: one applied already is Cratekit's record, kept with the person
    its phone had then, and a pass that places the row settles every one of
    these with it (:data:`JOINED_WHY`), so assigning a phone later never changes
    whose it was.
    """
    by_phone: dict[str, list[answers.Recorded]] = {}
    for one in history:
        by_phone.setdefault(one.answer.phone, []).append(one)
    found: dict[str, list[answers.Recorded]] = {}
    for rows in by_phone.values():
        for content_id, held in answers.latest(rows).items():
            if (
                held.swipe is not None and held.swipe.answer.kind is answers.Kind.FAVORITE
                and held.swipe.state is answers.State.WAITING
            ):
                found.setdefault(content_id, []).append(held.swipe)
    return {
        content_id: tuple(sorted(ones, key=lambda one: one.arrival))
        for content_id, ones in found.items()
    }


def favouring(history: Iterable[answers.Recorded]) -> dict[str, frozenset[str]]:
    """Each row's phones whose own standing swipe on it is a favourite still waiting (U1066)."""
    return {
        content_id: frozenset(one.answer.phone for one in ones)
        for content_id, ones in favouring_answers(history).items()
    }


def people_of_row(
    db: Any, content_id: str, phones: Iterable[str], context: rules.Context
) -> tuple[str, ...]:
    """Whose favourite a row is, as Cratekit records it (U1066): the record, each phone's
    person, ``general`` for a phone assigned to nobody, and the row's own colour."""
    found = set(context.favoured.get(content_id, ()))
    found.update(context.person(phone) or colour.GENERAL for phone in phones)
    row = colour.find_row(db, content_id)
    current = getattr(row, colour.COLUMN, None) if row is not None else None
    if not colour.is_uncoloured(current):
        named = colour.colour_name(db, str(current))
        found.update(colour.people_of(named))
        if named == colour.PINK_COLOUR_NAME:
            found.add(colour.GENERAL)
    return tuple(sorted(found & frozenset(colour.KINDS)))


def swiped_at(answer: answers.Answer) -> datetime:
    """The moment the phone swiped, in UTC, whose month the row joins."""
    return datetime.fromisoformat(answer.phone_time.replace("Z", "+00:00")).astimezone(timezone.utc)


@dataclass(frozen=True, slots=True)
class FavouritePlan:
    """Every standing favorite answered, and the placement of those placed."""

    answers: tuple[plan.Planned, ...] = ()
    #: ``favorites add``'s plan over the rows placed, None when none is.
    added: add.AddPlan | None = None
    #: Whose favourite each placed row is, ``(content id, people)`` (U1066), which the
    #: colour is decided by and the record keeps.
    people: tuple[tuple[str, tuple[str, ...]], ...] = ()
    #: Each placed row's other favourites still waiting, by arrival, which settle with
    #: it (U1066).
    joined: tuple[tuple[str, tuple[int, ...]], ...] = ()

    def people_of(self, content_id: str) -> tuple[str, ...]:
        """The people of one placed row, as the record keeps them."""
        return dict(self.people).get(content_id, ())

    def joined_of(self, content_id: str) -> tuple[int, ...]:
        """The other favourites still waiting that settle with one placed row."""
        return dict(self.joined).get(content_id, ())

    @property
    def placed(self) -> tuple[plan.Planned, ...]:
        """The favorites this pass applies, whether or not the row needs a write."""
        return tuple(one for one in self.answers if one.answer == FAVOURITE)

    @property
    def settled(self) -> tuple[plan.Planned, ...]:
        """The favorites settled with their reason."""
        return tuple(one for one in self.answers if one.answer == plan.NO_EFFECT)

    @property
    def writes(self) -> bool:
        """Whether the placement writes the database: an already placed Pink row does not."""
        return self.added is not None and self.added.placed.writes

    def month(self, one: plan.Planned) -> str:
        """The month playlist a placed favorite joins."""
        return placeholders.month_label(swiped_at(one.dealt))


def identity(planned: FavouritePlan) -> dict[str, Any]:
    """What the digest covers: every answer, and the placement with its genre adds."""
    return {
        "answers": [one.identity() for one in planned.answers],
        "added": planned.added.identity() if planned.added is not None else None,
        "people": [[row, list(kinds)] for row, kinds in planned.people],
        "joined": [[row, list(arrivals)] for row, arrivals in planned.joined],
    }


def plan_favourites(
    cfg: config.Config,
    db: Any,
    *,
    declared: taxonomy.Taxonomy,
    favourites: Sequence[answers.Recorded],
    history: Sequence[answers.Recorded] = (),
    context: rules.Context | None = None,
) -> FavouritePlan:
    """Answer every standing favorite against the library as it is now. Reads, writes nothing.

    ``history`` and ``context`` say whose favourite each row is (U1066): with
    neither, each row is its own phone's, and a phone assigned to nobody's is general.
    """
    context = context or rules.Context()
    planned: list[plan.Planned] = []
    for recorded in favourites:
        one = plan.Planned(arrival=recorded.arrival, dealt=recorded.answer, answer=FAVOURITE)
        row = db.get_content(ID=one.content_id)
        if row is None or trees.soft_delete_marker(row):
            planned.append(plan.Planned(
                arrival=one.arrival, dealt=one.dealt, answer=plan.NO_EFFECT, why=plan.ALREADY_REMOVED
            ))
        elif not plan._shown(one.dealt, row):
            planned.append(plan.Planned(
                arrival=one.arrival, dealt=one.dealt, answer=plan.LEFT, why=plan.NOT_SHOWN
            ))
        else:
            planned.append(one)
    shaped = FavouritePlan(answers=tuple(planned))
    if not shaped.placed:
        return shaped
    dated = [(one.content_id, swiped_at(one.dealt)) for one in shaped.placed]
    standing = favouring_answers(history)
    people = {
        one.content_id: people_of_row(
            db, one.content_id,
            {one.dealt.phone, *(other.answer.phone for other in standing.get(one.content_id, ()))},
            context,
        )
        for one in shaped.placed
    }
    joined = tuple(
        (one.content_id, arrivals)
        for one in shaped.placed
        if (arrivals := tuple(
            other.arrival for other in standing.get(one.content_id, ()) if other.arrival != one.arrival
        ))
    )
    try:
        added = add.plan_dated(
            cfg, db, source=placement.source_name(declared), declared=declared, dated=dated,
            when=", ".join(sorted({when.date().isoformat() for _row, when in dated})),
            people=people,
        )
    except CratekitError as exc:
        raise _unplaceable(exc.cause, len(dated)) from exc
    return FavouritePlan(
        answers=shaped.answers, added=added, people=tuple(sorted(people.items())), joined=joined
    )


def _unplaceable(inner: Any, count: int) -> CratekitError:
    """The placement's refusal, said as the favourites' part of the whole pass."""
    return refuse(
        inner.reason,
        f"{count} swiped up track(s) cannot be made favourites: {inner.message}; nothing "
        f"was applied, the disliked tracks' removal included, so one gate never half applies",
        remedy=inner.remediation.remedy,
        steps=inner.remediation.steps,
        origin=_ORIGIN,
        detail={**dict(inner.detail), "favourites": count},
        inner=inner,
    )


__all__ = [
    "FAVOURITE", "FavouritePlan", "JOINED_WHY", "favouring", "favouring_answers", "identity",
    "people_of_row", "plan_favourites",
    "swiped_at", "waiting",
]
