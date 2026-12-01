"""What ``crate swipe apply`` does with each row's standing vocals answer (U999).

A PERSON'S ANSWER OUTRANKS THE MODEL (decision 8 of idea #1148): a Vocals answer
gives the row the ``vox`` My Tag whatever its score, with the gender the model's
file tag names, and a No vocals answer gives it none of the three. The model's
score in the file is never written. The values are
:func:`cratekit.write.metadata_cli.vocal_tag_values`'s, the one answer every
place that derives the vocal My Tags asks, and the write is that module's
guarded commit. NO SECOND GATE: this plan is composed into ``swipe apply``'s and
its identity into the one digest.

Each row's standing vocals answer still waiting gets the first answer that holds:

* ``no effect, already removed``: the row is gone or marked removed;
* ``no effect, it leaves the collection on this pass``: a dislike on this pass
  removes it, and a My Tag on it would be a table the removal never measured;
* ``no effect, not the track the phone was shown``: its artist, title or file
  differs, so the answer may be about another track;
* ``left, no My Tag can be made here``: the library has no template to make the
  Vocals category or a value in it, so the answer stays waiting;
* ``left, the guarded writer removes no My Tag``: a No vocals answer on a row
  already carrying a vocal value, which ADD ONLY cannot take off; it stays
  waiting, and ``metadata mytags-vocals`` never adds the tag back over it;
* ``vocals``: applied, with the values it adds, none when the row already
  carries them.

An earlier vocals answer still waiting that a later one replaced settles as of
no effect, so a later answer replaces an earlier one.

Layer: modules. It writes nothing; the verb hands it a read only copy.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from cratekit.core import config, rb_writer, tags
from cratekit.core.cause import refuse
from cratekit.intake import set_playlist
from cratekit.swipe import answers, plan
from cratekit.write import metadata_cli, trees, vox_tag

_ORIGIN = ("swipe", "vocals")

#: The answer a vocals answer applied on this pass gets, as the screen shows it.
VOCALS = "vocals"

#: The workflow the tags' session record names.
WORKFLOW = "swipe-apply-vocals"

#: Why, as the screen says it.
REMOVED_HERE = "it leaves the collection on this pass"
CANNOT_UNTAG = "the guarded writer removes no My Tag, so the vocal tags it carries stay"
NO_TEMPLATE = "no My Tag can be made in this library"
REPLACED = "a later vocals answer replaced it"

#: The three values a vocals answer decides.
VALUES = (metadata_cli.VALUE_VOX, metadata_cli.VALUE_MALE, metadata_cli.VALUE_FEMALE)


def standing(history: Iterable[answers.Recorded]) -> tuple[answers.Recorded, ...]:
    """Each row's standing vocals answer, when it still waits, in arrival order."""
    held = (one.vocals for one in answers.latest(history).values())
    return tuple(
        sorted(
            (one for one in held if one is not None and one.state is answers.State.WAITING),
            key=lambda one: one.arrival,
        )
    )


def replaced(history: Sequence[answers.Recorded]) -> tuple[answers.Recorded, ...]:
    """Every vocals answer still waiting that is not its row's standing one, in arrival order."""
    stands = {
        one.vocals.arrival for one in answers.latest(history).values() if one.vocals is not None
    }
    return tuple(
        one
        for one in history
        if one.answer.kind is answers.Kind.VOCALS
        and one.state is answers.State.WAITING
        and one.arrival not in stands
    )


@dataclass(frozen=True, slots=True)
class VocalPlan:
    """Every standing vocals answer answered, the earlier ones it replaced, and the tags to add."""

    answers: tuple[plan.Planned, ...] = ()
    replaced: tuple[plan.Planned, ...] = ()
    #: The values each applied answer adds, by content id; a row needing none is absent.
    adds: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    #: The vocal values each answered row carries now, what stays put, by content id.
    carried: Mapping[str, tuple[str, ...]] = field(default_factory=dict)

    @property
    def applied(self) -> tuple[plan.Planned, ...]:
        """The answers this pass applies, whether or not the row needs a write."""
        return tuple(one for one in self.answers if one.answer == VOCALS)

    @property
    def settled(self) -> tuple[plan.Planned, ...]:
        """The answers settled as of no effect, with their reason, the replaced ones included."""
        return tuple(one for one in self.answers if one.answer == plan.NO_EFFECT) + self.replaced

    @property
    def writes(self) -> bool:
        """Whether the pass adds a My Tag."""
        return bool(self.adds)

    def items(self) -> list[dict[str, Any]]:
        """The adds as the write layer's plan items."""
        return [
            {"content_id": content_id, "values": list(values)}
            for content_id, values in sorted(self.adds.items())
        ]


def identity(planned: VocalPlan) -> dict[str, Any]:
    """What the digest covers: every answer, what each row carries now and what it gains."""
    return {
        "answers": [one.identity() for one in planned.answers],
        "replaced": [one.identity() for one in planned.replaced],
        "carried": {key: list(value) for key, value in sorted(planned.carried.items())},
        "adds": {key: list(value) for key, value in sorted(planned.adds.items())},
    }


def hand_answers(db: Any, history: Sequence[answers.Recorded]) -> dict[str, str]:
    """Each row's standing vocals answer that holds on ``db``, ``yes`` or ``no``, by content id.

    What ``metadata mytags-vocals`` reads before the score. THE SAME TEST AS THE
    PLAN'S: an answer settled as of no effect stands for nothing, and one on a
    row gone or no longer the track the phone was shown is not read, so the two
    paths never disagree about an answer. No earlier answer is read in its place.
    """
    found: dict[str, str] = {}
    for content_id, held in answers.latest(history).items():
        one = held.vocals
        if one is None or one.state is answers.State.NO_EFFECT:
            continue
        row = db.get_content(ID=content_id)
        if row is None or trees.soft_delete_marker(row) or not plan._shown(one.answer, row):
            continue
        found[content_id] = one.answer.value
    return found


def carried(db: Any, content_ids: Iterable[str]) -> dict[str, tuple[str, ...]]:
    """The vocal values each named row carries, in the order of :data:`VALUES`."""
    held = vox_tag.vocal_values(db, content_ids)
    return {
        content_id: tuple(value for value in VALUES if value in held.get(content_id, ()))
        for content_id in {str(one) for one in content_ids}
    }


def _gender(resolved: tuple[str, str, str], content_id: str) -> str | None:
    """The model's gender from the row's own file, or None when the file is not the row's."""
    row_id, path, _why = resolved
    if row_id != content_id or not path:
        return None
    return tags.read_voxgender_from_file(Path(path))


def plan_vocals(
    cfg: config.Config,
    db: Any,
    *,
    history: Sequence[answers.Recorded],
    removing: Iterable[str] = (),
) -> VocalPlan:
    """Answer every standing vocals answer against the library as it is now. Reads, writes nothing.

    ``removing`` is every row this pass takes out of the collection or finishes.
    """
    leaving = {str(one) for one in removing}
    planned: list[plan.Planned] = []
    live: list[plan.Planned] = []
    for recorded in standing(history):
        one = plan.Planned(arrival=recorded.arrival, dealt=recorded.answer, answer=VOCALS)
        row = db.get_content(ID=one.content_id)
        if row is None or trees.soft_delete_marker(row):
            planned.append(replace(one, answer=plan.NO_EFFECT, why=plan.ALREADY_REMOVED))
        elif one.content_id in leaving:
            planned.append(replace(one, answer=plan.NO_EFFECT, why=REMOVED_HERE))
        elif not plan._shown(one.dealt, row):
            planned.append(replace(one, answer=plan.NO_EFFECT, why=plan.NOT_SHOWN))
        else:
            planned.append(one)
            live.append(one)
    held = carried(db, [one.content_id for one in live]) if live else {}
    adds: dict[str, tuple[str, ...]] = {}
    answered: dict[int, plan.Planned] = {}
    if live:
        resolve = set_playlist.collection_rows(cfg, db)
        writable: bool | None = None
        for one in live:
            now = held.get(one.content_id, ())
            if one.dealt.value == metadata_cli.HAND_NO:
                if now:
                    answered[one.arrival] = replace(one, answer=plan.LEFT, why=CANNOT_UNTAG, kept_by=now)
                continue
            gender = _gender(resolve((one.dealt.location,)), one.content_id)
            wanted = metadata_cli.vocal_tag_values(None, gender, 0.0, metadata_cli.HAND_YES)
            missing = tuple(value for value in wanted if value not in now)
            if not missing:
                continue
            if writable is None:
                writable = rb_writer.my_tag_writable(db)
            if not writable:
                answered[one.arrival] = replace(one, answer=plan.LEFT, why=NO_TEMPLATE)
                continue
            adds[one.content_id] = missing
        planned = [answered.get(one.arrival, one) for one in planned]
    return VocalPlan(
        answers=tuple(planned),
        replaced=tuple(
            plan.Planned(arrival=one.arrival, dealt=one.answer, answer=plan.NO_EFFECT, why=REPLACED)
            for one in replaced(history)
        ),
        adds=adds,
        carried=held,
    )


def apply_tags(cfg: config.Config, db: Any, planned: VocalPlan) -> dict[str, int]:
    """Add the planned values through the write layer's guarded commit, then read them back.

    A value the commit reported and the database does not show refuses by name.
    """
    if not planned.writes:
        return {"written": 0, "already": 0}
    counts = metadata_cli.commit_vocal_tags(cfg, db, {"items": planned.items()}, workflow=WORKFLOW)
    now = carried(db, planned.adds)
    missing = {
        content_id: [value for value in values if value not in now.get(content_id, ())]
        for content_id, values in planned.adds.items()
    }
    missing = {key: value for key, value in missing.items() if value}
    if missing:
        raise refuse(
            "session-committed-unverified",
            f"the vocal My Tags of {len(missing)} row(s) were committed and do not read back, "
            f"so their answers still wait: "
            + "; ".join(f"{key}: {', '.join(value)}" for key, value in sorted(missing.items())),
            origin=_ORIGIN,
            detail={"missing": missing},
        )
    return counts


__all__ = [
    "CANNOT_UNTAG", "NO_TEMPLATE", "hand_answers", "REMOVED_HERE", "REPLACED", "VALUES", "VOCALS", "WORKFLOW",
    "VocalPlan", "apply_tags", "carried", "identity", "plan_vocals", "replaced", "standing",
]
