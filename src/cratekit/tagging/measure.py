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
the artist's other tracks, as it has them in a real pass. It is given NO PLAYLIST,
where a real pass has the paired playlists' votes too, and the report says so.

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
from cratekit.tagging import genre_sources, guess, titles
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

#: What stands between two names in one credit. Splitting too much only takes a
#: track out of training; splitting too little lets an artist onto both sides.
_BETWEEN = re.compile(
    r"\s*[,;/&+|\\×·•()\[\]]"
    r"|\s+-\s+|\s+(?:x|vs|versus|and|y|with|feat|ft|featuring|pres|presents|b2b|meets|prod|aka|a\.k\.a)"
    r"\b\.?\s*",
    re.IGNORECASE,
)
#: What opens a credit inside a bracket, and in a title with none.
_CREDIT = re.compile(
    r"(?:\b(?:feat|ft|featuring|with|by|prod)\b\.?|\bw/)\s*(.+)$", re.IGNORECASE
)
_BARE_CREDIT = re.compile(
    r"\s(?:(?:feat|ft|featuring|with|prod|remix(?:ed)? by)\b\.?|w/)\s*(.+)$", re.IGNORECASE
)
#: What stands between the parts of a title: an artist's name, or a second song.
_PARTS = re.compile(r"\s+[-/]\s+")
_YEAR = re.compile(r"(?:19|20)\d\d")

#: Words that end a version's name, and the ones that only describe one.
_KINDS = match_identity.VERSION_WORDS | {
    "rmx", "remixed", "refix", "reedit", "rerub", "remake", "mixed", "rerecorded",
}
_PLAIN = _KINDS | titles.MIX_DESCRIPTIONS | {"the", "s", "a", "by"}

#: Where an artist is from, written after the name and naming nobody.
_PLACES = frozenset({"uk", "us", "usa", "de", "fr", "it", "nl", "es", "br", "ca", "au", "ofc"})
_LETTERS = str.maketrans({"ø": "o", "Ø": "O", "ł": "l", "Ł": "L", "đ": "d", "Đ": "D"})

#: The most words of a title read as one artist's name.
_NAME_WORDS = 5


Key = tuple[str, str]


def _words(text: str) -> list[str]:
    return match_identity.fold(text.translate(_LETTERS)).split()


def _joined(words: Sequence[str]) -> str:
    """Words run together, so ``BoReed`` and ``Bo Reed`` are one name."""
    return "".join(words)


def _split(text: str) -> tuple[str, ...]:
    """A credit whole, then each name in it, a bracket spaced so ``(feat.`` splits."""
    return (text, *_BETWEEN.split(re.sub(r"[()\[\]]", r" \g<0> ", text)))


def _names(text: str) -> set[Key]:
    """Every artist a credit names, the whole credit among them, each also without a
    leading ``DJ`` or ``The``."""
    found: set[Key] = set()
    for part in _split(text):
        words = _words(part)
        if " ".join(words) in genre_sources.NOBODY or _PLACES.issuperset(words):
            continue
        found.add(("artist", _joined(words)))
        if len(words) > 1 and words[0] in {"dj", "the"}:
            found.add(("artist", _joined(words[1:])))
    return found


def _makers(version: str, known: frozenset[Key]) -> set[Key]:
    """Who may have made a version. ``Nightwave Extended Remix`` names Nightwave and
    ``Extended Mix`` nobody; ``Bo Reed Night Mix`` may name Bo Reed or Bo Reed Night,
    so every run of words from its start counts, a lone word only when it is an
    artist these tracks credit or all there is.

    READ TWICE, since a describing word may open or end a name: ``Deep Tide Remix`` is
    Deep Tide's or Tide's, so the runs are taken with those words on and off."""
    credit = _CREDIT.search(version)
    found = _names(credit.group(1)) if credit else set()
    for part in _split(version):
        words = _words(part)
        plain = [word in _PLAIN or word.isdigit() for word in words]
        named = [at for at, one in enumerate(plain) if not one]
        ends = len(words)
        while ends and words[ends - 1] in _KINDS:
            ends -= 1
        for size in range(1, len(words) + 1):
            key = ("artist", _joined(words[:size]))
            if key in known or (1 < size <= ends and not all(plain[:size])):
                found.add(key)
        if named:
            inside = words[named[0] : named[-1] + 1]
            for size in range(1, len(inside) + 1):
                key = ("artist", _joined(inside[:size]))
                if size == len(inside) or size > 1 or key in known:
                    found.add(key)
    return found


def _title(words: Sequence[str]) -> set[Key]:
    """A title's key, and its key with a version written into it bare taken off."""
    found = {("title", _joined(words))} if words else set()
    if len(words) > 1 and (words[-1] in _KINDS or _YEAR.fullmatch(words[-1])):
        left = list(words)
        while len(left) > 1 and (left[-1] in _PLAIN or left[-1].isdigit()):
            left.pop()
        found.add(("title", _joined(left)))
    return found


def _titled(text: str, known: frozenset[Key]) -> set[Key]:
    """What a title with no bracket and no dash holds: its keys, a bare credit's
    artists, and any known artist named ahead of a bare version."""
    found: set[Key] = set()
    credit = _BARE_CREDIT.search(text)
    if credit:
        found |= _names(credit.group(1)) | _title(_words(text[: credit.start()]))
    words = _words(text)
    found |= _title(words)
    if words and words[-1] in _KINDS:
        for start in range(1, len(words)):
            for end in range(start + 1, min(start + _NAME_WORDS, len(words)) + 1):
                key = ("artist", _joined(words[start:end]))
                if key in known:
                    found |= {key} | _title(words[:start])
    return found


def keys_of(track: Track, known: frozenset[Key] = frozenset()) -> frozenset[Key]:
    """What two tracks share when a model that heard one has an unfair ear for the
    other: any artist either credits, the title with no version, or the ISRC.

    ``known`` is every artist the scored tracks credit, which tells a name inside a
    title or a version from any other words.
    """
    found: set[Key] = set()
    for credit in track.credits or (track.artist,):
        found |= _names(credit)
    # THE HEAD COMES OFF FIRST: a landed title opens with its key and tempo.
    text = titles.question(track.title, track.artist).title.translate(
        str.maketrans("{}", "()")
    )
    title, version = match_identity.split_title(text)
    for inside in (*brackets.every_group(text), version):
        found |= _makers(inside, known)
    found |= _title(_words(title))
    parts = [part for part in _PARTS.split(title) if not _PLAIN.issuperset(_words(part))]
    for part in parts:
        found |= _titled(part, known)
    if len(parts) > 1:
        # ``Artist - Title`` in the title, or a version the dash reader left there.
        found |= _names(parts[0]) | _makers(parts[-1], known)
    if track.isrc:
        found.add(("isrc", track.isrc))
    return frozenset(found)


def keyed(tracks: Sequence[Track]) -> list[frozenset[Key]]:
    """Every track's keys, read against all the artists these tracks credit."""
    known = frozenset().union(
        *(_names(credit) for one in tracks for credit in one.credits or (one.artist,))
    )
    return [keys_of(one, known) for one in tracks]


def lead_of(track: Track) -> str:
    """The first artist credited, which deals the track to a part."""
    parts = [_joined(_words(part)) for part in _split(track.artist)[1:]]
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


def split(
    tracks: Sequence[Track], keys: Sequence[frozenset[Key]], fold: int, seed: int
) -> tuple[list[int], list[int]]:
    """One part's training and scoring tracks, by position, which share no key."""
    scoring = [at for at, one in enumerate(tracks) if fold_of(one, seed) == fold]
    heard = frozenset().union(*(keys[at] for at in scoring))
    held = set(scoring)
    training = [
        at for at in range(len(tracks)) if at not in held and heard.isdisjoint(keys[at])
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


def spellings(tracks: Sequence[Track]) -> dict[str, str]:
    """Each genre as most of its files spell it."""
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
    spelled = spellings(tracks)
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
    heard = [one.track for one in kept]
    keys = keyed(heard)
    for fold in range(FOLDS):
        training, scoring = split(heard, keys, fold, seed)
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
    "Small", "figures", "fit", "fold_of", "keyed", "keys_of", "lead_of", "measure", "sized",
    "spellings", "split",
]
