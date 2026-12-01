"""What ``crate swipe apply`` does with each row's standing favorite (U992).

A swipe up is a favourite exactly as favourites work now (decision 5 of idea
#1148): All Favorites, the month the phone swiped it, Pink where the row has no
colour, and its genre folder's Favorites, through ``crate favorites add``'s own
planner and the backfill's writer. NO SECOND WRITER AND NO SECOND GATE: this
plan is composed into ``swipe apply``'s and its identity into the one digest.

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
from cratekit.favorites import add, placeholders, placement
from cratekit.swipe import answers, plan
from cratekit.write import trees

_ORIGIN = ("swipe", "favourites")

#: The answer a favorite placed on this pass gets, as the screen shows it.
FAVOURITE = "favourite"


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


def swiped_at(answer: answers.Answer) -> datetime:
    """The moment the phone swiped, in UTC, whose month the row joins."""
    return datetime.fromisoformat(answer.phone_time.replace("Z", "+00:00")).astimezone(timezone.utc)


@dataclass(frozen=True, slots=True)
class FavouritePlan:
    """Every standing favorite answered, and the placement of those placed."""

    answers: tuple[plan.Planned, ...] = ()
    #: ``favorites add``'s plan over the rows placed, None when none is.
    added: add.AddPlan | None = None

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
    }


def plan_favourites(
    cfg: config.Config,
    db: Any,
    *,
    declared: taxonomy.Taxonomy,
    favourites: Sequence[answers.Recorded],
) -> FavouritePlan:
    """Answer every standing favorite against the library as it is now. Reads, writes nothing."""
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
    try:
        added = add.plan_dated(
            cfg, db, source=placement.source_name(declared), declared=declared, dated=dated,
            when=", ".join(sorted({when.date().isoformat() for _row, when in dated})),
        )
    except CratekitError as exc:
        raise _unplaceable(exc.cause, len(dated)) from exc
    return FavouritePlan(answers=shaped.answers, added=added)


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


__all__ = ["FAVOURITE", "FavouritePlan", "identity", "plan_favourites", "swiped_at", "waiting"]
