"""``crate setbuild --from-playlist``: a running order over a pool, to a length (U1143).

PURE over the pool it is handed: no database, no file, no clock. The command
reads the named playlists and hands each track here as a :class:`Candidate`;
this module orders them and says how the order holds together.

Each step keeps the key or moves one place on the Camelot wheel, the engine's
``perfect`` tier (:func:`~cratekit.modules.tools.setbuilder.compatible_keys`),
and a step that cannot is named with the tier it took and why: no track
left that fits kept the key, or one did and the vocal rule set it aside. The tempo follows a
shape across the set, each place scored toward the shape's tempo by the
engine's :func:`~cratekit.modules.tools.setbuilder.bpm_score`, and the largest
step between neighbours is shown. A strong vocal follows a strong vocal only
when no track left that fits the length is free of one, and that step is
named. The music runs to the target within the margin, or the answer says
how short it is, and whether the whole pool holds too little music or this
order stopped where no track left fit.

The ordering is greedy, one place at a time, never a search over every order.

NOTHING HERE WRITES A TEMPO, A BPM OR A GRID: a tempo is read and compared.

Layer: modules.
"""

from __future__ import annotations

import statistics
from collections.abc import Sequence
from dataclasses import dataclass

from cratekit.modules.tools import setbuilder

#: The tempo shapes a person may ask for: a climb to the pool's fastest, level
#: at the opening tempo, and a drop to the pool's slowest over the first third
#: then a climb to its fastest.
SHAPES: tuple[str, ...] = ("climb", "level", "dip")

#: The share of the set a ``dip`` spends coming down.
DIP_LOW_AT = 1 / 3

#: The tier a step must take to keep the key or move one place on the wheel.
KEPT_TIER = "perfect"

#: A broken step taken because the vocal rule set aside every track that kept the key.
BROKEN_BY_VOCALS = "vocals"
#: A broken step taken because no track left that fits keeps the key.
BROKEN_NO_PATH = "no_path"

#: What a track's vocal reading is. ``proven``: a level and the detector that
#: scored it. ``unproven``: a level with no detector recorded, which older files
#: carry and which may read 0 on a plain vocal, so never read as no vocal.
#: ``unmeasured``: the file was read and holds no level. ``unread``: the file
#: could not be read.
VOCAL_STATES: tuple[str, ...] = ("proven", "unproven", "unmeasured", "unread")


@dataclass(frozen=True, slots=True)
class Candidate:
    """One track of the pool as the collection holds it, read only."""

    row: str
    title: str
    artist: str
    #: Canonical Camelot, ``8A``.
    key: str
    tempo: float
    seconds: int
    #: One of :data:`VOCAL_STATES`.
    vocal: str = "unread"
    #: Whether its level clears the vocal cut for its detector; a level with no
    #: detector that clears it still counts, since a level is evidence of a vocal.
    strong: bool = False

    @property
    def display(self) -> str:
        return f"{self.artist} - {self.title}" if self.artist else self.title


@dataclass(frozen=True, slots=True)
class Opening:
    """Where the set starts: the last track of the playlist it continues."""

    key: str
    tempo: float | None
    strong: bool
    display: str


@dataclass(frozen=True, slots=True)
class Step:
    """One track placed, and how it follows the one before it."""

    track: Candidate
    position: int
    #: The tier of the key step, ``perfect`` kept or moved one place, another
    #: tier or ``none`` a broken step; ``""`` for the first track of a fresh set.
    tier: str
    #: The tempo change from the track before, None for the first of a fresh set.
    tempo_step: float | None
    #: The tempo the shape asked for at this place.
    wanted: float
    #: A strong vocal straight after a strong vocal.
    vocal_clash: bool
    #: Minutes of music before this track starts.
    starts_at: float
    #: Why a broken step was taken: :data:`BROKEN_BY_VOCALS` when a track that
    #: fits kept the key and the vocal rule set it aside, :data:`BROKEN_NO_PATH`
    #: when no track that fits kept the key; "" for a step that is not broken.
    broken_by: str = ""

    @property
    def broken(self) -> bool:
        return bool(self.tier) and self.tier != KEPT_TIER


@dataclass(frozen=True, slots=True)
class Ordered:
    """The running order and what it says about itself."""

    steps: tuple[Step, ...]
    seconds: int
    target: int
    margin: int
    #: Seconds the order falls short of the target less the margin, 0 when it lands.
    short: int
    #: Seconds of music in the whole pool, placed or not: under the target less
    #: the margin, no order could fill the set; at or over it, this one stopped short.
    pool_seconds: int = 0

    @property
    def pool_short(self) -> bool:
        """Whether the whole pool holds less music than the target less the margin."""
        return self.pool_seconds < self.target - self.margin

    @property
    def lands(self) -> bool:
        return self.short == 0

    @property
    def broken(self) -> tuple[Step, ...]:
        return tuple(step for step in self.steps if step.broken)

    @property
    def clashes(self) -> tuple[Step, ...]:
        return tuple(step for step in self.steps if step.vocal_clash)

    @property
    def largest_tempo_step(self) -> Step | None:
        """The step with the largest tempo change, the earliest on a tie."""
        known = [step for step in self.steps if step.tempo_step is not None]
        if not known:
            return None
        return max(known, key=lambda step: (abs(step.tempo_step or 0.0), -step.position))

    @property
    def rows(self) -> tuple[str, ...]:
        return tuple(step.track.row for step in self.steps)


def step_tier(before: str, after: str) -> str:
    """The engine's tier for a move from ``before`` to ``after``, ``none`` off every tier."""
    return setbuilder.compatible_keys(before).get(after, "none")


class Shape:
    """The tempo a shape asks for at each share of the set, from where it opens."""

    def __init__(self, shape: str, opening: float, slowest: float, fastest: float) -> None:
        if shape not in SHAPES:
            raise ValueError(f"{shape!r} is not one of {', '.join(SHAPES)}")
        self.shape = shape
        self.opening = opening
        self.low = min(slowest, opening)
        self.high = max(fastest, opening)

    def at(self, share: float) -> float:
        share = min(max(share, 0.0), 1.0)
        if self.shape == "level":
            return self.opening
        if self.shape == "climb":
            return self.opening + (self.high - self.opening) * share
        if share <= DIP_LOW_AT:
            return self.opening + (self.low - self.opening) * (share / DIP_LOW_AT)
        return self.low + (self.high - self.low) * ((share - DIP_LOW_AT) / (1 - DIP_LOW_AT))


def opening_tempo(pool: Sequence[Candidate], opening: Opening | None, shape: str) -> float:
    """Where the tempo starts: the continued track's, else the pool's slowest for a climb, else its median."""
    if opening is not None and opening.tempo is not None:
        return opening.tempo
    tempos = [track.tempo for track in pool]
    return min(tempos) if shape == "climb" else float(statistics.median(tempos))


def _broken_by(key: str, placed: str, could_keep: bool) -> str:
    """Why a step from ``key`` to ``placed`` is broken, "" when it is not."""
    if not key or step_tier(key, placed) == KEPT_TIER:
        return ""
    return BROKEN_BY_VOCALS if could_keep else BROKEN_NO_PATH


def _tight(left: Sequence[Candidate]) -> bool:
    """Whether more strong vocals are left than clean tracks to part them."""
    strong = sum(1 for track in left if track.strong)
    return strong > len(left) - strong


def order(
    pool: Sequence[Candidate], *, target: int, margin: int, shape: str,
    opening: Opening | None = None,
    weights: setbuilder.Weights = setbuilder.DEFAULT_WEIGHTS,
    width: float = setbuilder.DEFAULT_BPM_WIDTH,
) -> Ordered:
    """The running order over ``pool``, to ``target`` seconds within ``margin``.

    At each place the tracks that still fit under the target plus the margin
    are narrowed, in turn, to those that are not a strong vocal after a strong
    vocal, to the strong ones when more strong vocals are left than clean
    tracks to part them, then to those that keep the key or move one place; each narrowing
    is skipped when it would leave none, and the step it lets through is
    named, with whether the vocal rule or the pool broke it. The best of what is left by the engine's harmonic and tempo scores,
    toward the shape's tempo at that place, is placed; ties break on the row
    id, so the order is the same on every run. It stops once the music
    reaches the target less the margin, or when nothing left fits.
    """
    if not pool:
        return Ordered(steps=(), seconds=0, target=target, margin=margin,
                       short=max(target - margin, 0))
    tempos = [track.tempo for track in pool]
    curve = Shape(shape, opening_tempo(pool, opening, shape), min(tempos), max(tempos))
    left = sorted(pool, key=lambda track: track.row)
    key = opening.key if opening else ""
    tempo = opening.tempo if opening else None
    strong = opening.strong if opening else False
    floor, ceiling = target - margin, target + margin
    total = 0
    steps: list[Step] = []
    while total < floor:
        fits = [track for track in left if total + track.seconds <= ceiling]
        if not fits:
            break
        wanted = curve.at(total / target if target else 1.0)
        clean = [track for track in fits if not (strong and track.strong)] or fits
        if not strong and _tight(left):
            # More strong vocals left than clean tracks to part them: a clean
            # track placed now would leave two strong ones side by side later.
            clean = [track for track in clean if track.strong] or clean
        kept = [track for track in clean if key and step_tier(key, track.key) == KEPT_TIER]
        choices = kept or clean
        # Whether any track that fits kept the key before the vocal rule narrowed them.
        could_keep = any(key and step_tier(key, track.key) == KEPT_TIER for track in fits)

        def rank(track: Candidate, key: str = key, wanted: float = wanted) -> tuple[float, str]:
            harmonic = setbuilder.harmonic_score(step_tier(key, track.key)) if key else 1.0
            fit = weights.harmonic * harmonic + weights.bpm * setbuilder.bpm_score(
                track.tempo, wanted, width=width
            )
            return -fit, track.row

        pick = min(choices, key=rank)
        steps.append(
            Step(
                track=pick,
                position=len(steps) + 1,
                tier=step_tier(key, pick.key) if key else "",
                broken_by=_broken_by(key, pick.key, could_keep),
                tempo_step=None if tempo is None else round(pick.tempo - tempo, 2),
                wanted=round(wanted, 2),
                vocal_clash=strong and pick.strong,
                starts_at=round(total / 60, 2),
            )
        )
        left.remove(pick)
        total += pick.seconds
        key, tempo, strong = pick.key, pick.tempo, pick.strong
    return Ordered(
        steps=tuple(steps), seconds=total, target=target, margin=margin,
        short=max(floor - total, 0), pool_seconds=sum(track.seconds for track in pool),
    )


__all__ = [
    "BROKEN_BY_VOCALS", "BROKEN_NO_PATH", "DIP_LOW_AT", "KEPT_TIER", "SHAPES", "VOCAL_STATES", "Candidate", "Opening", "Ordered",
    "Shape", "Step", "opening_tempo", "order", "step_tier",
]
