"""How well a small model trained on the library's own tracks names a genre (U1203).

A MEASUREMENT AND NOTHING ELSE: it names a genre only for a track whose genre is
known, to count how often the name is right. Nothing here writes a genre.

THE MODEL IS LINEAR. Each track is a vector of numbers saying how it sounds
(:mod:`cratekit.analysis.sound`). For each genre the model learns one weight per
number; a track's score for a genre is its numbers times those weights, added
up, and the scores are turned into shares that sum to one. The largest share is
the answer, and its size is how sure the model is.

NO TRACK IS SCORED BY A MODEL THAT HEARD ITS ARTIST OR ANOTHER VERSION OF IT. The
tracks are dealt into :data:`FOLDS` parts by artist. Each part is scored by a
model trained on the others, from which every track sharing a key with ANY track
of the part is taken out: an artist, a guest, a remixer, an ISRC, or the title
with its version off. Taking out rather than chaining tracks into groups is on
purpose, since remixers link most of a dance library into one group.

THE SAME TRACKS ARE GIVEN TO TWO SIMPLER ANSWERS: ``tag guess``'s own planner with
that track's genre hidden, and the commonest genre every time. The rule keeps
the artist's other tracks, as it has them in a real pass.

EVERY NUMBER IS REPEATABLE: the parts come from a digest of the artist and the
seed, the fit starts from zero and takes a fixed path, and tracks are taken in
path order.

Layer: modules. Pure over what it is handed. numpy is imported where it is used,
since a slim install imports this package without it.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING, Any

from cratekit.acquire import brackets, match_identity
from cratekit.core import taxonomy
from cratekit.tagging import genre_sources, guess
from cratekit.tagging.genre_sources import Track, genre_key

if TYPE_CHECKING:  # pragma: no cover
    import numpy as np

#: How many parts the tracks are dealt into, each scored once.
FOLDS = 5

#: The fewest tracks, and the fewest artists, a genre needs to be scored. One
#: with fewer artists could never be both learned and scored apart.
FLOOR = 30
MIN_ARTISTS = 5

#: The confidence cuts reported: at each, the model answers only when it is at
#: least this sure.
CUTS: tuple[float, ...] = (0.0, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95)

#: How many confused pairs a report lists.
PAIRS = 15

#: The fit's settings: how hard weights are held near zero, and its steps.
PENALTY = 0.03
STEPS = 400

#: What stands between two names in one artist tag. Splitting too much only takes
#: a track out of training; splitting too little lets an artist onto both sides.
_BETWEEN = re.compile(
    r"\s*[,;/&+|\\]\s*|\s+(?:x|vs|versus|and|with|feat|ft|featuring|pres|presents|b2b|meets)\b\.?\s*",
    re.IGNORECASE,
)
_CREDIT = re.compile(r"\b(?:feat|ft|featuring|with)\b\.?\s*(.+)$", re.IGNORECASE)


Key = tuple[str, str]


def _names(text: str) -> set[Key]:
    """Every artist a text names, the whole text among them."""
    folded = {match_identity.fold(part) for part in (text, *_BETWEEN.split(text))}
    return {("artist", name) for name in folded if name not in genre_sources.NOBODY}


def _version_artists(version: str) -> set[Key]:
    """Who made a version: its words with the ones that only say what it is taken off
    both ends, so ``Nightwave Extended Remix`` names Nightwave and ``Extended Mix`` nobody."""
    words = match_identity.fold(version).split()
    plain = match_identity.VERSION_WORDS | {"the", "s"}
    while words and (words[-1] in plain or words[-1].isdigit()):
        words.pop()
    while words and (words[0] in plain or words[0].isdigit()):
        words.pop(0)
    return _names(" ".join(words)) if words else set()


def keys_of(track: Track) -> frozenset[Key]:
    """What two tracks share when a model that heard one has an unfair ear for the
    other: any artist either credits, the title with no version, or the ISRC."""
    found = _names(track.artist)
    title, version = match_identity.split_title(track.title)
    for inside in (*brackets.every_group(track.title), version):
        credit = _CREDIT.match(inside.strip())
        found |= _names(credit.group(1)) if credit else _version_artists(inside)
        # ``Name & Other Remix`` folds its mark away, so it is split before too.
        for part in _BETWEEN.split(inside):
            found |= _version_artists(part)
    bare = _CREDIT.search(title)
    if bare and bare.start():
        found |= _names(bare.group(1))
        title = title[: bare.start()]
    identity = match_identity.title_identity(title)
    if identity:
        found.add(("title", identity))
    if track.isrc:
        found.add(("isrc", track.isrc))
    return frozenset(found)


def lead_of(track: Track) -> str:
    """The first artist credited, which deals the track to a part."""
    parts = [match_identity.fold(part) for part in _BETWEEN.split(track.artist)]
    return next((part for part in parts if part), match_identity.fold(track.artist))


def fold_of(track: Track, seed: int) -> int:
    """The part a track is scored in, the same for every track of its first artist."""
    digest = hashlib.sha256(f"{seed}\x1f{lead_of(track)}".encode()).digest()
    return int.from_bytes(digest[:8], "big") % FOLDS


@dataclass(frozen=True, slots=True)
class Example:
    """One track whose genre is known, how it sounds, and where the genre came from."""

    track: Track
    source: str
    vector: "np.ndarray"
    keys: frozenset[Key]


def example(track: Track, source: str, vector: "np.ndarray") -> Example:
    return Example(track, source, vector, keys_of(track))


def split(examples: Sequence[Example], fold: int, seed: int) -> tuple[list[int], list[int]]:
    """One part's training and scoring tracks, by position, which share no key."""
    scoring = [at for at, one in enumerate(examples) if fold_of(one.track, seed) == fold]
    heard = frozenset().union(*(examples[at].keys for at in scoring))
    held = set(scoring)
    training = [
        at
        for at, one in enumerate(examples)
        if at not in held and heard.isdisjoint(one.keys)
    ]
    return training, scoring


@dataclass(frozen=True, slots=True)
class Model:
    """The fitted weights, and the middle and spread each number is read against."""

    genres: tuple[str, ...]
    middle: "np.ndarray"
    spread: "np.ndarray"
    weights: "np.ndarray"

    def shares(self, vectors: "np.ndarray") -> "np.ndarray":
        return _softmax(_with_bias((vectors - self.middle) / self.spread) @ self.weights)


def _softmax(scores: "np.ndarray") -> "np.ndarray":
    import numpy as np

    raised = np.exp(scores - scores.max(axis=1, keepdims=True))
    return raised / raised.sum(axis=1, keepdims=True)


def _with_bias(rows: "np.ndarray") -> "np.ndarray":
    import numpy as np

    return np.hstack([rows, np.ones((rows.shape[0], 1))])


def fit(vectors: "np.ndarray", genres: Sequence[str]) -> Model:
    """Multinomial logistic regression, by a fixed number of accelerated steps from zero.

    The step is one over the steepest the loss can curve, so it never overshoots
    and needs no search. The last column is the bias, which is not penalised.
    """
    import numpy as np

    names = tuple(sorted(set(genres)))
    place = {name: at for at, name in enumerate(names)}
    middle = vectors.mean(axis=0)
    spread = vectors.std(axis=0)
    spread = np.where(spread > 1e-8, spread, 1.0)
    rows = _with_bias((vectors - middle) / spread)
    truth = np.zeros((len(genres), len(names)))
    truth[np.arange(len(genres)), [place[name] for name in genres]] = 1.0
    penalty = np.full((rows.shape[1], 1), PENALTY)
    penalty[-1] = 0.0

    ahead = np.ones(rows.shape[1])
    steepest = 0.0
    for _ in range(30):
        ahead = rows.T @ (rows @ ahead) / len(genres)
        steepest = float(np.linalg.norm(ahead))
        ahead /= steepest
    # Half the largest curvature of the rows bounds the softmax's; the margin is
    # for the thirty rounds not having quite reached it.
    step = 1.0 / (0.55 * steepest + PENALTY)

    weights = np.zeros((rows.shape[1], len(names)))
    leading, pace = weights, 1.0
    for _ in range(STEPS):
        slope = rows.T @ (_softmax(rows @ leading) - truth) / len(genres) + penalty * leading
        moved = leading - step * slope
        quicker = (1.0 + (1.0 + 4.0 * pace * pace) ** 0.5) / 2.0
        leading = moved + (pace - 1.0) / quicker * (moved - weights)
        weights, pace = moved, quicker
    return Model(names, middle, spread, weights)


@dataclass(frozen=True, slots=True)
class Answer:
    """One scored track: its genre, and what each of the three answers said."""

    truth: str
    said: str = ""
    sure: float = 0.0
    ruled: str = ""
    common: str = ""


@dataclass(frozen=True, slots=True)
class Small:
    """A genre left out of the scoring, and how many tracks and artists it has."""

    genre: str
    tracks: int
    artists: int


@dataclass(frozen=True, slots=True)
class Measured:
    """Every scored track's answers, the genres too small to score, and what each
    part was trained on."""

    answers: tuple[Answer, ...]
    small: tuple[Small, ...]
    #: Each genre's own spelling, the commonest on the files.
    spelled: Mapping[str, str]
    #: Per part: tracks trained on, tracks scored, and tracks taken out as shared.
    parts: tuple[tuple[int, int, int], ...] = ()


def sized(tracks: Sequence[Track], floor: int) -> tuple[frozenset[str], tuple[Small, ...]]:
    """The genres with enough tracks and artists to score, and the ones without."""
    counted: Counter[str] = Counter(genre_key(one.genre) for one in tracks)
    artists: dict[str, set[str]] = {}
    for one in tracks:
        artists.setdefault(genre_key(one.genre), set()).add(lead_of(one))
    enough = frozenset(
        name
        for name, count in counted.items()
        if count >= floor and len(artists[name]) >= MIN_ARTISTS
    )
    small = tuple(
        Small(name, counted[name], len(artists[name]))
        for name in sorted(counted, key=lambda name: (-counted[name], name))
        if name not in enough
    )
    return enough, small


def _spellings(tracks: Sequence[Track]) -> dict[str, str]:
    words: dict[str, Counter[str]] = {}
    for one in tracks:
        words.setdefault(genre_key(one.genre), Counter())[one.genre] += 1
    return {
        key: min(found, key=lambda word: (-found[word], word)) for key, found in words.items()
    }


@dataclass(frozen=True, slots=True)
class Rule:
    """``tag guess``'s own rule, over the genres of every track in the library."""

    declared: taxonomy.Taxonomy
    #: Each artist's tracks, as path and genre, by the rule's own artist key.
    library: Mapping[str, tuple[tuple[Path, str], ...]]

    @classmethod
    def over(cls, tracks: Sequence[Track], declared: taxonomy.Taxonomy) -> Rule:
        held: dict[str, list[tuple[Path, str]]] = {}
        for one in tracks:
            key = guess.artist_key(one.artist)
            if key and one.genre:
                held.setdefault(key, []).append((one.path, one.genre))
        return cls(declared, {key: tuple(found) for key, found in held.items()})

    def answer(self, track: Track) -> str:
        """The genre ``tag guess`` would write on this file had it none, or empty."""
        key = guess.artist_key(track.artist)
        others = tuple(word for path, word in self.library.get(key, ()) if path != track.path)
        blank = guess.Staged(path=track.path, artist=track.artist, title=track.title)
        planned = guess.plan(
            track.path.parent, (blank,), guess.Signals(library={key: others}), self.declared
        )
        return planned.items[0].genre


def measure(examples: Sequence[Example], rule: Rule, *, floor: int, seed: int) -> Measured:
    """Score every track of a genre large enough once, by a model that shares no key with it."""
    import numpy as np

    ordered = sorted(examples, key=lambda one: str(one.track.path))
    tracks = [one.track for one in ordered]
    enough, small = sized(tracks, floor)
    spelled = _spellings(tracks)
    kept = [one for one in ordered if genre_key(one.track.genre) in enough]
    if not kept:
        return Measured((), small, spelled)
    truths = [genre_key(one.track.genre) for one in kept]
    counted = Counter(truths)
    common = min(counted, key=lambda name: (-counted[name], name))
    vectors = np.stack([one.vector for one in kept]).astype(np.float64)
    answers = [
        Answer(truth, ruled=genre_key(rule.answer(one.track)), common=common)
        for one, truth in zip(kept, truths, strict=True)
    ]
    parts: list[tuple[int, int, int]] = []
    for fold in range(FOLDS):
        training, scoring = split(kept, fold, seed)
        if not scoring:
            continue
        parts.append((len(training), len(scoring), len(kept) - len(training) - len(scoring)))
        if not training:
            # NOTHING LEFT TO LEARN FROM: the part goes unanswered, which is not right.
            continue
        model = fit(vectors[training], [truths[at] for at in training])
        for at, shares in zip(scoring, model.shares(vectors[scoring]), strict=True):
            best = int(shares.argmax())
            answers[at] = replace(answers[at], said=model.genres[best], sure=float(shares[best]))
    return Measured(tuple(answers), small, spelled, tuple(parts))


# ── The figures ─────────────────────────────────────────────────────────────


def _share(part: int, whole: int) -> float | None:
    """A share to a tenth of a percent, or None over nothing, never a zero."""
    return round(100.0 * part / whole, 1) if whole else None


def _at(answers: Sequence[Answer], cut: float) -> dict[str, Any]:
    given = [one for one in answers if one.said and one.sure >= cut]
    right = sum(one.said == one.truth for one in given)
    return {
        "cut": cut,
        "answered": len(given),
        "right": right,
        "right_share": _share(right, len(given)),
        "unanswered_share": _share(len(answers) - len(given), len(answers)),
    }


def figures(found: Measured) -> dict[str, Any]:
    """Everything a report says of one set of tracks, as plain values."""
    answers = found.answers
    total = len(answers)
    show = lambda key: found.spelled.get(key, key)  # noqa: E731
    right = sum(one.said == one.truth for one in answers)
    ruled = sum(one.ruled == one.truth for one in answers)
    rule_given = sum(bool(one.ruled) for one in answers)
    common = sum(one.common == one.truth for one in answers)
    by_genre: list[dict[str, Any]] = []
    counted = Counter(one.truth for one in answers)
    for name in sorted(counted, key=lambda name: (-counted[name], name)):
        own = [one for one in answers if one.truth == name]
        named = [one for one in answers if one.said == name]
        hits = sum(one.said == name for one in own)
        by_genre.append(
            {
                "genre": show(name),
                "tracks": len(own),
                "right": hits,
                "right_share": _share(hits, len(own)),
                "named": len(named),
                "named_right_share": _share(hits, len(named)),
                "rule_right_share": _share(sum(one.ruled == name for one in own), len(own)),
                "cuts": [_at(own, cut) for cut in CUTS],
            }
        )
    mixed = Counter(
        (one.truth, one.said) for one in answers if one.said and one.said != one.truth
    )
    pairs = sorted(mixed.items(), key=lambda entry: (-entry[1], entry[0]))[:PAIRS]
    return {
        "tracks": total,
        "model": {"right": right, "right_share": _share(right, total)},
        "rule": {
            "right": ruled,
            "right_share": _share(ruled, total),
            "answered": rule_given,
            "right_share_of_answered": _share(ruled, rule_given),
        },
        "commonest": {
            "genre": show(answers[0].common) if answers else None,
            "right": common,
            "right_share": _share(common, total),
        },
        "beats_both": bool(total) and right > ruled and right > common,
        "genres": by_genre,
        "confused": [
            {
                "genre": show(truth),
                "named": show(said),
                "tracks": count,
                "share": _share(count, counted[truth]),
            }
            for (truth, said), count in pairs
        ],
        "cuts": [_at(answers, cut) for cut in CUTS],
        "too_small": [
            {"genre": show(one.genre), "tracks": one.tracks, "artists": one.artists}
            for one in found.small
        ],
        "parts": [
            {"trained": trained, "scored": scored, "taken_out": out}
            for trained, scored, out in found.parts
        ],
    }


__all__ = [
    "Answer", "CUTS", "Example", "FLOOR", "FOLDS", "MIN_ARTISTS", "Measured", "Model", "Rule",
    "Small", "example", "figures", "fit", "fold_of", "keys_of", "lead_of", "measure", "sized",
    "split",
]
