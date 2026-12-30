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
  removes it, and its My Tag links with it (U1051), so a tag written now goes too;
* ``no effect, not the track the phone was shown``: its artist, title or file
  differs by more than the title's key and tempo head (U1230), so the answer may
  be about another track;
* ``no effect, the vox tag was taken off by hand in rekordbox``
  (:data:`TAKEN_OFF`): a Vocals answer never adds it back (U1026), nor a gender
  without it, and the reason says how the person puts it back (R-3366);
* ``left, no My Tag can be made here``: the library has no template to make the
  Vocals category or a value in it, so the answer stays waiting;
* ``vocals``: applied, with the values it adds, none when the row already
  carries them; a No vocals answer on a row already carrying a vocal value is
  applied with the values it takes off (R-2277), a soft delete of each
  association through the same guarded commit, whose guard admits it in the My
  Tag link table alone, and ``metadata mytags-vocals`` never adds them back.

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
NO_TEMPLATE = "no My Tag can be made in this library"
REPLACED = "a later vocals answer replaced it"
TAKEN_OFF = (
    "the vox tag was taken off this track by hand in rekordbox, so it is not put back; "
    "if you want it, add vox to the track in rekordbox"
)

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
    return answers.replaced(history, answers.Kind.VOCALS)


@dataclass(frozen=True, slots=True)
class VocalPlan:
    """Every standing vocals answer answered, the earlier ones it replaced, and the tags to add and
    take off."""

    answers: tuple[plan.Planned, ...] = ()
    replaced: tuple[plan.Planned, ...] = ()
    #: The values each applied answer adds, by content id; a row needing none is absent.
    adds: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    #: The vocal values each answered row carries now, what stays put, by content id.
    carried: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    #: The values each applied No vocals answer takes off, by content id (R-2277).
    removes: Mapping[str, tuple[str, ...]] = field(default_factory=dict)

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
        """Whether the pass adds a My Tag or takes one off."""
        return bool(self.adds or self.removes)

    def items(self) -> list[dict[str, Any]]:
        """The adds and the removals as the write layer's plan items."""
        return [
            {
                "content_id": content_id,
                "values": list(self.adds.get(content_id, ())),
                **({"removes": list(self.removes[content_id])} if content_id in self.removes else {}),
            }
            for content_id in sorted({*self.adds, *self.removes})
        ]


def identity(planned: VocalPlan) -> dict[str, Any]:
    """What the digest covers: every answer, what each row carries now, gains and loses."""
    return {
        "answers": [one.identity() for one in planned.answers],
        "replaced": [one.identity() for one in planned.replaced],
        "carried": {key: list(value) for key, value in sorted(planned.carried.items())},
        "adds": {key: list(value) for key, value in sorted(planned.adds.items())},
        "removes": {key: list(value) for key, value in sorted(planned.removes.items())},
    }


def hand_answers(db: Any, history: Sequence[answers.Recorded]) -> dict[str, str]:
    """Each row's standing vocals answer that holds on ``db``, ``yes`` or ``no``, by content id.

    What ``metadata mytags-vocals`` reads before the score. THE SAME TEST AS THE
    PLAN'S: an answer settled as of no effect stands for nothing, and one on a
    row gone or no longer the track the phone was shown is not read, so the two
    paths never disagree about an answer. No earlier answer is read in its place.
    ONE SETTLED AS :data:`TAKEN_OFF` IS READ: the hand change outranks it while it
    holds, and once the person puts ``vox`` back it stands as they gave it (R-3366).
    """
    found: dict[str, str] = {}
    for content_id, held in answers.latest(history).items():
        one = held.vocals
        if one is None or (one.state is answers.State.NO_EFFECT and one.reason != TAKEN_OFF):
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
    removes: dict[str, tuple[str, ...]] = {}
    answered: dict[int, plan.Planned] = {}
    if live:
        resolve = set_playlist.collection_rows(cfg, db)
        writable: bool | None = None
        # A VALUE A PERSON TOOK OFF BY HAND IN REKORDBOX IS NEVER ADDED BACK (U1026):
        # the gender is the model's, and when the answer and the hand change
        # cannot be ordered, the hand change on the row stands.
        taken_off = vox_tag.taken_off_by_hand(cfg, db)
        for one in live:
            now = held.get(one.content_id, ())
            if one.dealt.value == metadata_cli.HAND_NO:
                if now:
                    removes[one.content_id] = now
                continue
            gone = taken_off.get(one.content_id, frozenset())
            if metadata_cli.VALUE_VOX in gone:
                # NEVER APPLIED WITH NO TAG ADDED (R-3366): the row reads No vocals.
                answered[one.arrival] = replace(one, answer=plan.NO_EFFECT, why=TAKEN_OFF)
                continue
            gender = _gender(resolve((one.dealt.location,)), one.content_id)
            wanted = metadata_cli.vocal_tag_values(None, gender, 0.0, metadata_cli.HAND_YES)
            missing = tuple(value for value in wanted if value not in now and value not in gone)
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
        removes=removes,
    )


def apply_tags(cfg: config.Config, db: Any, planned: VocalPlan) -> dict[str, int]:
    """Add the planned values, and take off the planned removals, through the write layer's guarded
    commit, then read both back.

    A value the commit reported and the database does not show, or a value taken
    off that the database still shows, refuses by name.
    """
    if not planned.writes:
        return {"written": 0, "already": 0, "removed": 0}
    counts = metadata_cli.commit_vocal_tags(cfg, db, {"items": planned.items()}, workflow=WORKFLOW)
    now = carried(db, {*planned.adds, *planned.removes})
    missing = {
        content_id: [value for value in values if value not in now.get(content_id, ())]
        for content_id, values in planned.adds.items()
    }
    missing = {key: value for key, value in missing.items() if value}
    stayed = {
        content_id: [value for value in values if value in now.get(content_id, ())]
        for content_id, values in planned.removes.items()
    }
    stayed = {key: value for key, value in stayed.items() if value}
    if missing or stayed:
        raise refuse(
            "session-committed-unverified",
            f"the vocal My Tags of {len(missing) + len(stayed)} row(s) were committed and do not "
            f"read back, so their answers still wait: "
            + "; ".join(
                [f"{key}: {', '.join(value)}" for key, value in sorted(missing.items())]
                + [f"{key}: {', '.join(value)} still on it" for key, value in sorted(stayed.items())]
            ),
            origin=_ORIGIN,
            detail={"missing": missing, "stayed": stayed},
        )
    return counts


__all__ = [
    "NO_TEMPLATE", "hand_answers", "REMOVED_HERE", "REPLACED", "TAKEN_OFF", "VALUES", "VOCALS", "WORKFLOW",
    "VocalPlan", "apply_tags", "carried", "identity", "plan_vocals", "replaced", "standing",
]
