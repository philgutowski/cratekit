"""What a phone answered about a track, read from its batch, and which answer wins.

Pure: no store, no clock, no file. ``parse_batch`` turns the versioned batch a
phone sends into answers, refusing the whole batch on the first malformed one,
so nothing is ever half recorded. ``latest`` is decision 10 of idea #1148 as a
function over the history: per row, the latest swipe by the phone's own time
wins across every phone, a tie going to the later arrival, and vocals, genre and
energy each keep their own latest beside it. ``replaced`` is the waiting answers a
later one stands over, and ``idle`` every waiting answer the answers alone say no
pass writes anything for (U1230).

Layer: modules.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum
from typing import Any

from cratekit.core.cause import refuse

#: The batch format this build reads. Another version refuses, never guessed at.
BATCH_VERSION = 1

_ORIGIN = ("swipe", "answers")

#: Why a genre was turned down: the sentence, the steps and the detail.
WhyNot = Callable[[str], tuple[str, tuple[str, ...], Mapping[str, Any]]]


class Kind(StrEnum):
    """What a phone can answer about one track."""

    LIKE = "like"
    DISLIKE = "dislike"
    SKIP = "skip"
    FAVORITE = "favorite"
    UNDO = "undo"
    VOCALS = "vocals"
    GENRE = "genre"
    #: U1023: the energy band a person hears, applied by ``swipe apply`` (U1024).
    ENERGY = "energy"


#: The four swipes, the ones the latest wins rule ranks against each other.
SWIPES: frozenset[Kind] = frozenset({Kind.LIKE, Kind.DISLIKE, Kind.SKIP, Kind.FAVORITE})

#: The two vocals answers.
VOCALS_VALUES: frozenset[str] = frozenset({"yes", "no"})

#: The three level bands, lowest first: Low, Med and High on the phone, each the
#: band of that place in the active taxonomy's three way split.
BAND_VALUES: tuple[str, ...] = ("low", "medium", "high")

#: The fourth energy answer (U1126): Peak, after High, the band only a person's mark
#: files a track into (U1125). Never a level: ``swipe apply`` writes the mark.
PEAK = "peak"

#: Every energy answer the phone may send, the three bands and Peak. Anything else
#: refuses the batch, never guessed at.
ENERGY_VALUES: tuple[str, ...] = (*BAND_VALUES, PEAK)

#: The answers that carry a value.
_VALUED: frozenset[Kind] = frozenset({Kind.VOCALS, Kind.GENRE, Kind.ENERGY})

#: The genre answer that confirms the genre the track already has.
GENRE_VERIFIED = "verified"


class State(StrEnum):
    """Where an answer stands. ``store.settle`` or ``store.settle_pass`` moves one, from
    waiting only, for an applier; the one other move is an undo retracting a waiting swipe."""

    WAITING = "waiting"
    APPLIED = "applied"
    KEPT = "kept"
    NO_EFFECT = "no effect"


@dataclass(frozen=True, slots=True)
class Answer:
    """One answer as the phone sent it."""

    phone: str
    answer_id: str
    content_id: str
    artist: str
    title: str
    location: str
    kind: Kind
    #: ``yes`` or ``no`` for vocals, ``verified`` or a genre for genre, ``low``,
    #: ``medium``, ``high`` or ``peak`` for energy, else empty.
    value: str
    #: The phone's time, as a UTC instant in a fixed width that sorts as text.
    phone_time: str

    def content(self) -> dict[str, str]:
        """Everything but the identity, to tell a resent answer from a reused id."""
        return {
            "content_id": self.content_id, "artist": self.artist, "title": self.title,
            "location": self.location, "kind": str(self.kind), "value": self.value,
            "phone_time": self.phone_time,
        }


@dataclass(frozen=True, slots=True)
class Recorded:
    """One answer in the history: what was sent, when it arrived, and where it stands."""

    arrival: int
    answer: Answer
    state: State
    reason: str = ""
    #: The arrival this undo retracted, or None.
    retracts: int | None = None
    #: The undo that had already arrived when this swipe, made before it, came:
    #: the swipe was undone on the phone before it reached the Mac. Or None.
    undone_by: int | None = None


@dataclass(frozen=True, slots=True)
class Latest:
    """The answers that stand for one row."""

    content_id: str
    swipe: Recorded | None
    vocals: Recorded | None
    genre: Recorded | None
    energy: Recorded | None = None


def _invalid(
    message: str, index: int | None, detail: Mapping[str, Any] | None = None,
    steps: tuple[str, ...] = (),
):
    where = "the batch" if index is None else f"answer {index}"
    return refuse(
        "swipe-batch-invalid",
        f"{where}: {message}, so the whole batch was refused and nothing in it was recorded",
        steps=(*steps, "send the batch again from the phone once it is corrected"),
        origin=_ORIGIN,
        detail={"answer": index, **(detail or {})},
    )


def phone_instant(raw: Any, index: int | None = None) -> str:
    """The phone's time as a UTC instant of fixed width, or a refusal.

    An instant with no offset is refused rather than read as this machine's
    zone: two phones in two zones would otherwise rank each other wrongly.
    """
    if not isinstance(raw, str) or not raw.strip():
        raise _invalid("it carries no phone_time", index)
    try:
        moment = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
    except ValueError:
        raise _invalid(f"its phone_time {raw!r} is not an ISO 8601 instant", index) from None
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise _invalid(f"its phone_time {raw!r} carries no offset", index)
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _text(raw: Mapping[str, Any], field: str, index: int, *, required: bool) -> str:
    value = raw.get(field)
    if value is None:
        if required:
            raise _invalid(f"it carries no {field}", index, {"field": field})
        return ""
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise _invalid(f"its {field} is not text", index, {"field": field})
    text = str(value).strip()
    if required and not text:
        raise _invalid(f"it carries no {field}", index, {"field": field})
    return text


def _answer(raw: Any, index: int, is_genre: Callable[[str], bool], why: WhyNot | None) -> Answer:
    if not isinstance(raw, Mapping):
        raise _invalid("it is not an object", index)
    phone = _text(raw, "phone", index, required=True)
    answer_id = _text(raw, "id", index, required=True)
    content_id = _text(raw, "content_id", index, required=True)
    kind_text = _text(raw, "kind", index, required=True)
    try:
        kind = Kind(kind_text)
    except ValueError:
        raise _invalid(
            f"its kind {kind_text!r} is not one of {', '.join(k.value for k in Kind)}",
            index, {"kind": kind_text},
        ) from None
    value = _text(raw, "value", index, required=kind in _VALUED)
    if kind is Kind.VOCALS and value not in VOCALS_VALUES:
        raise _invalid(f"its vocals answer {value!r} is not yes or no", index, {"value": value})
    if kind is Kind.ENERGY and value not in ENERGY_VALUES:
        raise _invalid(f"its energy answer {value!r} is not low, medium, high or peak",
                       index, {"value": value})
    if kind is Kind.GENRE and value != GENRE_VERIFIED and not is_genre(value):
        sentence, steps, detail = why(value) if why is not None else (
            f"{value!r} is not a genre the active taxonomy declares", (), {"genre": value},
        )
        raise _invalid(f"its genre {sentence}", index, detail, steps)
    if kind not in _VALUED and value:
        raise _invalid(f"a {kind} answer carries no value, and this one carries {value!r}",
                       index, {"value": value})
    return Answer(
        phone=phone, answer_id=answer_id, content_id=content_id,
        artist=_text(raw, "artist", index, required=False),
        title=_text(raw, "title", index, required=False),
        location=_text(raw, "location", index, required=True),
        kind=kind, value=value, phone_time=phone_instant(raw.get("phone_time"), index),
    )


def genres_named(text: str) -> bool:
    """Whether a batch names a genre other than ``verified``, so the caller loads
    the taxonomy only when one is there to judge. False for a batch that does not
    parse, which ``parse_batch`` then refuses on its own terms."""
    try:
        document = json.loads(text)
        return any(
            isinstance(raw, Mapping) and str(raw.get("kind") or "").strip() == Kind.GENRE
            and str(raw.get("value") or "").strip() != GENRE_VERIFIED
            for raw in document.get("answers") or ()
        )
    except (ValueError, AttributeError, TypeError):
        return False


def parse_batch(
    text: str, is_genre: Callable[[str], bool], why: WhyNot | None = None
) -> tuple[Answer, ...]:
    """Every answer of a batch, in its order, or a refusal of the whole batch.

    ``why`` says why ``is_genre`` turned a genre down, in the words ``tag set``
    gives the same word (U1214)."""
    try:
        document = json.loads(text)
    except json.JSONDecodeError as exc:
        raise _invalid(f"it is not JSON ({exc.msg})", None) from None
    except ValueError:
        # The one other: a whole number past Python's digit limit (U1225).
        raise _invalid("it holds a number too long to read", None) from None
    if not isinstance(document, Mapping):
        raise _invalid("it is not a JSON object", None)
    version = document.get("version")
    if type(version) is not int or version != BATCH_VERSION:
        raise _invalid(
            f"its version {version!r} is not {BATCH_VERSION}, the one this build reads",
            None, {"version": version},
        )
    raws = document.get("answers")
    if not isinstance(raws, list):
        raise _invalid("it carries no list of answers", None)
    answers = tuple(_answer(raw, index, is_genre, why) for index, raw in enumerate(raws))
    seen: dict[tuple[str, str], Answer] = {}
    for index, answer in enumerate(answers):
        key = (answer.phone, answer.answer_id)
        if key in seen and seen[key] != answer:
            raise _invalid(
                f"its id {answer.answer_id!r} names two different answers from one phone",
                index, {"id": answer.answer_id},
            )
        seen[key] = answer
    return answers


def _rank(recorded: Recorded) -> tuple[str, int]:
    """Later phone time first, then later arrival: decision 10's order."""
    return (recorded.answer.phone_time, recorded.arrival)


def latest(history: Iterable[Recorded]) -> dict[str, Latest]:
    """Per row, the swipe, the vocals answer, the genre answer and the energy answer that stand.

    A swipe an undo retracted never stands. History is read, never changed.
    """
    rows = list(history)
    retracted = {r.retracts for r in rows if r.retracts is not None}
    best: dict[str, dict[str, Recorded]] = {}
    for recorded in rows:
        kind = recorded.answer.kind
        if kind is Kind.UNDO or recorded.arrival in retracted or recorded.undone_by is not None:
            continue
        slot = "swipe" if kind in SWIPES else str(kind)
        held = best.setdefault(recorded.answer.content_id, {})
        if slot not in held or _rank(recorded) > _rank(held[slot]):
            held[slot] = recorded
    return {
        content_id: Latest(
            content_id=content_id, swipe=held.get("swipe"),
            vocals=held.get("vocals"), genre=held.get("genre"), energy=held.get("energy"),
        )
        for content_id, held in best.items()
    }


def replaced(history: Iterable[Recorded], kind: Kind) -> tuple[Recorded, ...]:
    """Every answer of ``kind`` (vocals, genre or energy) still waiting that is not its row's
    standing one, in arrival order: a later answer stands, so this one is never applied."""
    rows = tuple(history)
    stands = {
        one.arrival for held in latest(rows).values() if (one := getattr(held, str(kind))) is not None
    }
    return tuple(
        one for one in rows
        if one.answer.kind is kind and one.state is State.WAITING and one.arrival not in stands
    )


#: Why an answer still waiting is one no pass writes anything for, said beside it (U1230).
LATER_STANDS = "a later answer for this track stands, so nothing is applied for it"
RECORD_ONLY = "it confirms the genre the track has, a record that writes nothing"


def idle(history: Iterable[Recorded]) -> dict[int, str]:
    """Each waiting answer no pass writes anything for, by the answers alone, and why (U1230).

    A vocals, genre or energy answer a later one replaced; a genre only confirmed; a
    dislike or a favourite while the row's standing swipe is not one of the same kind
    still waiting. Two phones' dislikes of one row are one removal that settles both
    (U1058), so neither is idle; a favourite beside the standing one is its own phone's
    standing swipe or idle (U1066). A like, a skip and an undo wait for nothing and are
    not named. What only the library can say is not here: the plan says it.
    """
    rows = tuple(history)
    found = {
        one.arrival: LATER_STANDS
        for kind in (Kind.VOCALS, Kind.GENRE, Kind.ENERGY) for one in replaced(rows, kind)
    }
    stands = latest(rows)
    own = {
        held.swipe.arrival
        for phone in {one.answer.phone for one in rows}
        for held in latest(one for one in rows if one.answer.phone == phone).values()
        if held.swipe is not None
    }
    for one in rows:
        kind = one.answer.kind
        if one.state is not State.WAITING or one.arrival in found:
            continue
        if kind is Kind.GENRE and one.answer.value == GENRE_VERIFIED:
            found[one.arrival] = RECORD_ONLY
        elif kind in (Kind.DISLIKE, Kind.FAVORITE):
            swipe = stands[one.answer.content_id].swipe
            acts = swipe is not None and swipe.answer.kind is kind and swipe.state is State.WAITING
            if not acts or (kind is Kind.FAVORITE and one.arrival not in own):
                found[one.arrival] = LATER_STANDS
    return found


def reversals(history: Iterable[Recorded]) -> dict[int, Recorded]:
    """Each row's standing swipe, by arrival, to the swipe it replaced, where that came from
    another phone (U1058): a cross phone reversal, which ``crate swipe verdicts`` names.
    Ranked as :func:`latest` ranks, so the swipe before is the one that stood before."""
    rows = list(history)
    retracted = {r.retracts for r in rows if r.retracts is not None}
    by_row: dict[str, list[Recorded]] = {}
    for recorded in rows:
        if (
            recorded.answer.kind in SWIPES and recorded.arrival not in retracted
            and recorded.undone_by is None
        ):
            by_row.setdefault(recorded.answer.content_id, []).append(recorded)
    found: dict[int, Recorded] = {}
    for swipes in by_row.values():
        if len(swipes) < 2:
            continue
        before, standing = sorted(swipes, key=_rank)[-2:]
        if before.answer.phone != standing.answer.phone:
            found[standing.arrival] = before
    return found


__all__ = [
    "BAND_VALUES", "BATCH_VERSION", "ENERGY_VALUES", "GENRE_VERIFIED", "LATER_STANDS", "PEAK",
    "RECORD_ONLY", "SWIPES", "VOCALS_VALUES",
    "Answer", "Kind", "Latest", "Recorded", "State", "genres_named", "idle", "latest", "parse_batch",
    "phone_instant", "replaced", "reversals",
]
