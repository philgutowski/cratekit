"""Suggest a genre for a row with none, from the library and the catalogue (U114).

THE CANDIDATES ARE ROWS WITH NO GENRE ON THE ROW AND NONE ON THE FILE; a file
with one is left to ``tag rows`` and an unreadable one is never offered. THREE
SIGNALS, each a weighted vote: the catalogue lookup ``tag folder`` makes, opt
in, :data:`CATALOGUE_WEIGHT`; the artist's other tracks, :data:`ARTIST_WEIGHT`;
the folder's, :data:`FOLDER_WEIGHT`; a neighbour votes once. ONLY A DECLARED
GENRE IS SUGGESTED, :func:`suggestable`, and a tie is a ``split`` written only
when a person picks.

THE CATALOGUE'S ANSWERS ARE KEPT for :data:`CATALOGUE_DAYS` days, an unread one
for the day. A ROW ONE CATALOGUE READ IS NOT ONE NOBODY COULD READ (U322): the
walk stops after :data:`STOP_AFTER_UNREAD` rows in a row no catalogue answered,
and one refusing catalogue is passed over by the searcher's count (U281).

Layer: modules. It opens no database of its own and names no verb.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from contextlib import nullcontext
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path
from types import MappingProxyType
from typing import Any

from cratekit.adopt import collection
from cratekit.adopt import scan as adopt_scan
from cratekit.adopt.plan import Placements
from cratekit.cli.output import digest_of
from cratekit.core import config, tags, taxonomy
from cratekit.core.cause import CratekitError, refuse
from cratekit.intake import file_steps
from cratekit.tagging import file_half, rows, searchers
from cratekit.tagging.tag import PublishedGenre, Searcher, SearchHit
from cratekit.write import hand_marks, metadata, trees

#: The name a plan digests under and a session record carries.
WORKFLOW = "tag-suggest"

#: The weights of the three signals.
CATALOGUE_WEIGHT = 6
ARTIST_WEIGHT = 2
FOLDER_WEIGHT = 1

#: The bands, strongest first, and their bounds: the suggested genre's share of
#: the weighted votes, over at least so many votes (measured 2026-10-07).
HIGH = "high"
MEDIUM = "medium"
LOW = "low"
BANDS: tuple[str, ...] = (HIGH, MEDIUM, LOW)
_BOUNDS: tuple[tuple[str, float, int], ...] = ((HIGH, 0.8, 6), (MEDIUM, 0.6, 3))

#: A tie at the top, and no vote at all. Neither has a default genre.
SPLIT = "split"
NONE = "none"

#: The outcomes, in the order a summary lists them, zero filled.
WRITE = "write"
HELD_OUT = "held-out"
BELOW_BAND = "below-band"
TIED = "tied"
NO_VOTES = "no-votes"
GENRE_UNKNOWN = "genre-unknown"
ROW_HAS_GENRE = "row-has-genre"
FILE_HAS_GENRE = "file-has-genre"

OUTCOMES: tuple[str, ...] = (
    WRITE, HELD_OUT, BELOW_BAND, TIED, NO_VOTES, GENRE_UNKNOWN, ROW_HAS_GENRE, FILE_HAS_GENRE,
    *rows.UNREAD,
)

#: The outcomes of a candidate offered and not written, each an item.
LEFT: tuple[str, ...] = (HELD_OUT, BELOW_BAND, TIED, NO_VOTES, GENRE_UNKNOWN)

#: What an item whose row is not written says it does.
LEAVE = "leave"

#: What the catalogue said about one row, as an item carries it.
MATCHED = "matched"
DECLINED = "declined"
UNREAD = "unread"

#: The word :attr:`Asked.answers` carries for a catalogue not sent the row since
#: it had refused this client in the run (U281), counted as not asked (U322).
NOT_SENT = "not-sent"

#: The note on a row Discogs was passed over on for refusing the recorded token,
#: said apart from no token; the same words on every row, since it is digested.
TOKEN_UNUSABLE = "the recorded Discogs token could not be used"

#: A catalogue's words that say it answered about the row, a match or a miss (U322).
_ANSWERED: tuple[str, ...] = (searchers.Answer.MATCHED.value, searchers.Answer.MISS.value)

#: How long a catalogue answer is reused, in days.
CATALOGUE_DAYS = 7

#: The state entry the catalogue's answers are kept in, under the library's state.
CATALOGUE_STATE = "tag_suggest_catalogue"

#: How many lookups are kept between saves.
_SAVE_EVERY = 20

#: How many rows in a row the catalogues could not be read for before the walk
#: stops asking them, so a refusing catalogue does not rate limit the account.
STOP_AFTER_UNREAD = 3

#: The note on a row the walk did not ask about because it had stopped.
STOPPED_NOTE = (
    f"not asked: the catalogues could not be read for {STOP_AFTER_UNREAD} rows in a row"
)

#: What :func:`catalogue_counts` counts for each catalogue, in reading order (U322).
COUNTED: tuple[str, ...] = ("asked", "matched", "missed", "unread", "not_asked", "not_sent")

_ORIGIN = ("tagging", "suggest")

#: Given one row's artist, title and ISRC, what the catalogue said. The shipped
#: one is :func:`catalogue_lookup`; a suite hands in its own.
Lookup = Callable[[str, str, str], "Asked"]


@dataclass(frozen=True, slots=True)
class Asked:
    """What the catalogue said about one row.

    ``passed_over`` names catalogues not asked at all, Discogs with no token
    (U244): UNREAD, but never counted toward :data:`STOP_AFTER_UNREAD`.
    ``answers`` is each catalogue's word in walk order (U322).
    """

    said: str
    genre: str = ""
    source: str = ""
    source_genre: str = ""
    off_taxonomy: bool = False
    note: str = ""
    passed_over: tuple[str, ...] = ()
    answers: tuple[tuple[str, str], ...] = ()

    @property
    def partly_read(self) -> bool:
        """Whether a catalogue refused the row beside one that answered (U322),
        which ends a run of refusals. A row only :attr:`passed_over` is not this."""
        if self.said != UNREAD or self.passed_over:
            return False
        return any(word in _ANSWERED for _source, word in self.answers)

    @property
    def unread_by(self) -> tuple[str, ...]:
        """The catalogues that could not be read for the row, sent or not sent."""
        return tuple(
            source
            for source, word in self.answers
            if word in searchers.UNREAD_ANSWERS or word == NOT_SENT
        )

    @property
    def unread_beside_an_answer(self) -> tuple[str, ...]:
        """The catalogues that could not be read for a row another one answered,
        whatever the row was then said to be (U322)."""
        if not any(word in _ANSWERED for _source, word in self.answers):
            return ()
        return self.unread_by

    def digested(self) -> dict[str, Any]:
        """What a plan's digest covers of the answer: everything but the words,
        which record who answered and move between two runs that write the same."""
        found = self.to_json()
        del found["answers"]
        return found

    def to_json(self) -> dict[str, Any]:
        return {
            "said": self.said,
            "genre": self.genre,
            "source": self.source,
            "source_genre": self.source_genre,
            "off_taxonomy": self.off_taxonomy,
            "note": self.note,
            "passed_over": list(self.passed_over),
            "answers": [[source, word] for source, word in self.answers],
        }


@dataclass(frozen=True, slots=True)
class Item:
    """One candidate row, what the evidence suggests, and what the plan does;
    ``chosen`` says the genre is a person's ``--set`` pick."""

    content_id: str
    path: str
    artist: str
    title: str
    genre: str
    band: str
    options: tuple[str, ...]
    votes: tuple[tuple[str, int], ...]
    catalogue: Asked | None
    action: str
    reason: str = ""
    genre_id: str = ""
    chosen: bool = False
    #: The genre folder a written row leaves (U1117), the fallback one where the
    #: tree filed the row with no genre, and the bucket its genre names.
    leaves: str = ""
    into: str = ""

    def digested(self) -> dict[str, Any]:
        """What the digest covers: every vote, the answer, what is written, and
        the folder a written row leaves, where it leaves one."""
        digested = {
            "content_id": self.content_id,
            "genre": self.genre,
            "band": self.band,
            "options": list(self.options),
            "votes": [[word, weight] for word, weight in self.votes],
            "catalogue": self.catalogue.digested() if self.catalogue else None,
            "action": self.action,
            "reason": self.reason,
            "genre_id": self.genre_id,
            "chosen": self.chosen,
        }
        return {**digested, "leaves": self.leaves} if self.leaves else digested

    def to_json(self) -> dict[str, Any]:
        """The item as the gate shows it, with the file, name and words (U322)."""
        return {
            **self.digested(),
            "catalogue": self.catalogue.to_json() if self.catalogue else None,
            "path": self.path,
            "artist": self.artist,
            "title": self.title,
        }


@dataclass(frozen=True, slots=True)
class Scope:
    """The rows a ``--playlist`` scope holds (U1153): the paths or ids named, as
    given, the playlist rows they reached, and the content rows those hold."""

    named: tuple[str, ...]
    playlists: tuple[str, ...]
    content_ids: frozenset[str]
    #: Smart or unrecorded nodes under a named folder, as paths, not taken.
    passed: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class SuggestPlan(rows.Tallied):
    """Every candidate, the count of every outcome, and the row write itself."""

    items: tuple[Item, ...]
    counts: Mapping[str, int]
    changes: metadata.Plan
    band: str
    catalogue: bool
    #: ``--leave`` or ``--set`` identifiers naming no candidate, shown and digested,
    #: since a mistyped one is a row the person meant to hold or pick.
    unmatched: tuple[str, ...] = ()
    #: The ``--playlist`` scope (U1153): what was named and the playlist rows it
    #: reached, digested only when set, so a whole library plan keeps its digest
    #: and a continue cannot plan another scope under the same approval.
    scope: Scope | None = None

    @property
    def digest(self) -> str:
        """The fingerprint an approval is bound to: the items, counts and choices,
        nothing that names a copy, as :attr:`cratekit.tagging.rows.RowsPlan.digest`."""
        digested: dict[str, Any] = {
            "kind": WORKFLOW,
            "items": [item.digested() for item in self.items],
            "counts": dict(self.counts),
            "band": self.band,
            "catalogue": self.catalogue,
            "unmatched": list(self.unmatched),
        }
        if self.scope is not None:
            digested["scope"] = {
                "named": list(self.scope.named), "playlists": list(self.scope.playlists),
            }
        return digest_of(digested)

    def groups(self) -> list[dict[str, Any]]:
        """The candidates grouped by suggested genre and band, largest first, a
        split row under its tied genres joined."""
        seen = Counter(
            (item.genre or " or ".join(item.options), item.band, item.action)
            for item in self.items
        )
        ordered = sorted(seen.items(), key=lambda entry: (-entry[1], entry[0]))
        return [
            {"genre": genre, "band": band, "action": action, "rows": count}
            for (genre, band, action), count in ordered
        ]


def suggestable(declared: taxonomy.Taxonomy, genre: str) -> bool:
    """Whether a genre is one this module may suggest: one adoption routes AND
    the taxonomy names exactly, not one a keyword tier or catch all places."""
    word = (genre or "").strip()
    if not word:
        return False
    disposition, _bucket, _match = adopt_scan.classify_genre(declared, word)
    return disposition is adopt_scan.Disposition.ROUTE and declared.named_folder(word) is not None


def band_of(weight: int, total: int) -> str:
    """The band a genre holding ``weight`` of ``total`` weighted votes earns. Pure."""
    if total <= 0 or weight <= 0:
        return NONE
    share = weight / total
    for name, least, votes in _BOUNDS:
        if share >= least and total >= votes:
            return name
    return LOW


def weigh(
    declared: taxonomy.Taxonomy, votes: Mapping[str, int]
) -> tuple[str, str, tuple[str, ...]]:
    """The suggested genre, its band, and the genres offered. Pure. The total
    counts undeclared words too; a tie at the top is a split with no default."""
    total = sum(votes.values())
    declared_votes = {word: weight for word, weight in votes.items() if suggestable(declared, word)}
    if not declared_votes:
        return "", NONE, ()
    top = max(declared_votes.values())
    tied = tuple(sorted(word for word, weight in declared_votes.items() if weight == top))
    if len(tied) > 1:
        return "", SPLIT, tied
    return tied[0], band_of(top, total), tied


def _at_or_above(band: str, least: str) -> bool:
    """Whether ``band`` is at least ``least``. Split and none never are."""
    if band not in BANDS:
        return False
    return BANDS.index(band) <= BANDS.index(least)


def _word(answer: str, note: str) -> str:
    """One catalogue's word for a row, a refusal never sent told from one sent."""
    if answer == searchers.Answer.BLOCKED.value and note.startswith(searchers.NOT_SENT):
        return NOT_SENT
    return answer


def _words_of(hit: SearchHit) -> tuple[tuple[str, str], ...]:
    return tuple((said.source, _word(said.answer, said.note)) for said in hit.answers)


def _words_of_refusal(exc: CratekitError) -> tuple[tuple[str, str], ...]:
    """Each catalogue's word off a refusal the searcher raised, when it names
    them (U281, U284), Discogs passed over for want of a token named apart."""
    detail = exc.cause.detail if isinstance(exc.cause.detail, Mapping) else {}
    sources, answers = detail.get("sources"), detail.get("answers")
    if not isinstance(sources, list) or not isinstance(answers, list):
        return ()
    if len(sources) != len(answers):
        return ()
    notes = detail.get("notes")
    if not isinstance(notes, list) or len(notes) != len(sources):
        notes = [""] * len(sources)
    words = tuple(
        (str(source), _word(str(answer), str(note)))
        for source, answer, note in zip(sources, answers, notes, strict=True)
    )
    if detail.get(searchers.DISCOGS_DETAIL) and searchers.DISCOGS not in sources:
        words = ((searchers.DISCOGS, searchers.NOT_ASKED), *words)
    return words


def _asked_from(hit: SearchHit | None) -> Asked:
    if hit is None:
        return Asked(DECLINED)
    words = _words_of(hit)
    if hit.genre:
        return Asked(
            MATCHED,
            genre=hit.genre,
            source=hit.source,
            source_genre=hit.source_genre,
            off_taxonomy=hit.off_taxonomy,
            answers=words,
        )
    if hit.unread and not hit.source_genre:
        # A CATALOGUE THE WALK NEVER ASKED IS NOT ONE THAT REFUSED (U244), and is
        # kept apart so the walk does not stop over it.
        unasked = {
            said.source: said.note
            for said in hit.answers
            if said.source in hit.unread and said.answer == searchers.NOT_ASKED
        }
        refused = [source for source in hit.unread if source not in unasked]
        if refused:
            # A REFUSAL BESIDE A CATALOGUE THAT ANSWERED IS STILL UNREAD (U322);
            # its words keep it out of the stop, see :attr:`Asked.partly_read`.
            return Asked(UNREAD, note=f"unread: {', '.join(refused)}", answers=words)
        return Asked(
            UNREAD,
            note="; ".join(f"unread: {source}, {why}" for source, why in unasked.items()),
            passed_over=tuple(unasked),
            answers=words,
        )
    return Asked(DECLINED, source=hit.source, source_genre=hit.source_genre, answers=words)


def catalogue_lookup(searcher: Searcher, published: PublishedGenre | None = None) -> Lookup:
    """The catalogue lookup ``tag folder`` makes, record shops then ``published``,
    asked again once on a plain miss. A refusal is the row's :data:`UNREAD` answer."""

    def once(artist: str, title: str, isrc: str) -> Asked:
        try:
            hit = searcher(artist, title)
            if published is not None and hit is not None and not hit.genre:
                hit = published(hit, isrc)
        except CratekitError as exc:
            if exc.cause.reason == searchers.CREDENTIAL_REASON:
                # A TOKEN DISCOGS COULD NOT USE IS DISCOGS PASSED OVER, as no token
                # is (U244): the row neither counts toward the stop nor resets it.
                return Asked(
                    UNREAD,
                    note=f"unread: {searchers.DISCOGS}, {TOKEN_UNUSABLE}",
                    passed_over=(searchers.DISCOGS,),
                    answers=((searchers.DISCOGS, searchers.NOT_ASKED),),
                )
            return Asked(
                UNREAD,
                note=f"{exc.cause.reason}: {exc.cause.message}",
                answers=_words_of_refusal(exc),
            )
        return _asked_from(hit)

    def lookup(artist: str, title: str, isrc: str) -> Asked:
        first = once(artist, title, isrc)
        # ONLY A PLAIN MISS IS ASKED AGAIN; asking a refusing catalogue twice
        # deepens the block.
        if first.said != DECLINED or first.source_genre:
            return first
        return once(artist, title, isrc)

    return lookup


def kept_only(artist: str, title: str, isrc: str) -> Asked:
    """The lookup a rehearsal is given (U1179): IT ASKS NOBODY. Reached for a row
    whose answer is not kept, or is one a live run would ask again, so the plan
    is refused rather than read without it."""
    del isrc
    raise refuse(
        "decision-stale",
        f"the catalogues' answer for {artist!r}, {title!r} is not kept, or is one a run "
        f"would ask again today, and a rehearsal asks no catalogue, so nothing was "
        f"rehearsed; run the verb without --rehearse, which asks them, and rehearse the "
        f"plan its gate shows",
        steps=("run the verb again without --rehearse, then rehearse the plan it shows",),
        origin=("tagging", "suggest"),
        detail={"artist": artist, "title": title},
    )


def catalogue_path(cfg: config.Config) -> Path:
    return config.state_path(CATALOGUE_STATE, cfg)


def _read_kept(path: Path) -> dict[str, Any]:
    """The kept answers, or none: an unreadable file costs asking again, never
    an answer nobody gave."""
    try:
        found = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def _save_kept(path: Path, kept: Mapping[str, Any]) -> None:
    payload = json.dumps(dict(sorted(kept.items())), indent=1, sort_keys=True)
    config.atomic_write_bytes(payload.encode("utf-8"), path)


def _kept_answer(entry: Any, asked_for: dict[str, str], today: date) -> Asked | None:
    """A kept answer still good for this row, or None."""
    if not isinstance(entry, dict) or entry.get("for") != asked_for:
        return None
    try:
        age = (today - date.fromisoformat(str(entry.get("on")))).days
        said = dict(entry["answer"])
        # AN ANSWER KEPT BEFORE THE WORDS WERE IS ASKED AGAIN, once (U322).
        if "answers" not in said:
            return None
        answer = Asked(
            str(said["said"]),
            genre=str(said.get("genre") or ""),
            source=str(said.get("source") or ""),
            source_genre=str(said.get("source_genre") or ""),
            off_taxonomy=bool(said.get("off_taxonomy")),
            note=str(said.get("note") or ""),
            passed_over=tuple(str(one) for one in said.get("passed_over") or ()),
            answers=tuple((str(source), str(word)) for source, word in said.get("answers") or ()),
        )
    except (KeyError, TypeError, ValueError):
        return None
    if not 0 <= age < CATALOGUE_DAYS:
        return None
    # AN ANSWER NOBODY COULD READ IS KEPT FOR THE DAY AND NO LONGER.
    if answer.said == UNREAD and age != 0:
        return None
    return answer


class KeptCatalogue:
    """The catalogue lookup with its answers kept across invocations, a context
    manager so what was asked is saved however the walk ends."""

    def __init__(
        self,
        cfg: config.Config,
        lookup: Lookup,
        *,
        today: date | None = None,
        unasked: frozenset[str] | None = None,
    ):
        """``unasked`` is the catalogues this run cannot ask, or None when not
        known. A kept answer that passed over one this run CAN ask is asked again
        whatever its day (U244)."""
        self._path = catalogue_path(cfg)
        self._lookup = lookup
        self._unasked = unasked
        self._today = today or date.today()
        self._kept = _read_kept(self._path)
        self._unsaved = 0
        self._unread_running = 0
        self.asked = 0
        #: True once the walk stopped asking, see :data:`STOP_AFTER_UNREAD`.
        self.stopped = False

    def __enter__(self) -> KeptCatalogue:
        return self

    def __exit__(self, *exc: object) -> None:
        self.save()

    def _askable_now(self, kept: Asked) -> bool:
        """Whether a kept answer passed over a catalogue this run can ask. One
        passed over for a refused token is kept for the day: the token is the same."""
        if self._unasked is None or not kept.passed_over or kept.note.endswith(TOKEN_UNUSABLE):
            return False
        return not set(kept.passed_over) <= self._unasked

    def save(self) -> None:
        if self._unsaved:
            _save_kept(self._path, self._kept)
            self._unsaved = 0

    def answer(self, content_id: str, artist: str, title: str, isrc: str) -> Asked:
        asked_for = {"artist": artist, "title": title, "isrc": isrc}
        kept = _kept_answer(self._kept.get(content_id), asked_for, self._today)
        if kept is not None and not self._askable_now(kept):
            return kept
        if self.stopped:
            answer = Asked(UNREAD, note=STOPPED_NOTE)
        else:
            answer = self._lookup(artist, title, isrc)
            self.asked += 1
            # A ROW UNREAD ONLY BY A CATALOGUE NOBODY ASKED neither counts toward
            # the stop nor ends a run (U244); A ROW SOME CATALOGUE ANSWERED ends
            # the run, so the walk stops only when every catalogue refused (U322).
            if answer.said != UNREAD or answer.partly_read:
                self._unread_running = 0
            elif not answer.passed_over:
                self._unread_running += 1
            self.stopped = self._unread_running >= STOP_AFTER_UNREAD
        self._kept[content_id] = {
            "for": asked_for,
            "on": self._today.isoformat(),
            "answer": answer.to_json(),
        }
        self._unsaved += 1
        if self._unsaved >= _SAVE_EVERY:
            self.save()
        return answer


@dataclass(frozen=True, slots=True)
class Unread:
    """The rows a walk could not read whole, by why, as the two verbs warn (U322)."""

    refused: tuple[str, ...] = ()
    partly: tuple[str, ...] = ()
    partly_by: str = ""
    no_token: tuple[str, ...] = ()
    token_unusable: tuple[str, ...] = ()


def sort_unread(answers: Iterable[tuple[str, Asked]]) -> Unread:
    """Each row's answer, by content identifier, sorted into :class:`Unread`. Pure."""
    refused: list[str] = []
    partly: list[str] = []
    named: list[str] = []
    no_token: list[str] = []
    unusable: list[str] = []
    for content_id, asked in answers:
        beside = asked.unread_beside_an_answer
        if beside:
            partly.append(content_id)
            named.extend(source for source in beside if source not in named)
        elif asked.said != UNREAD:
            continue
        elif not asked.passed_over:
            refused.append(content_id)
        elif TOKEN_UNUSABLE in asked.note:
            unusable.append(content_id)
        else:
            no_token.append(content_id)
    return Unread(
        refused=tuple(refused),
        partly=tuple(partly),
        partly_by=" and ".join(named),
        no_token=tuple(no_token),
        token_unusable=tuple(unusable),
    )


def catalogue_counts(answers: Iterable[Asked]) -> dict[str, Any]:
    """What each catalogue said across a walk's rows, as the backlog reports it
    (U322): asked, matched, missed, unread, not asked and not sent. Pure."""
    listed = list(answers)
    sources: list[str] = []
    for asked in listed:
        for source, _word in asked.answers:
            if source not in sources:
                sources.append(source)
    counted = {source: dict.fromkeys(COUNTED, 0) for source in sources}
    for asked in listed:
        words = dict(asked.answers)
        for source in sources:
            word = words.get(source, "")
            entry = counted[source]
            if word in _ANSWERED or word in searchers.UNREAD_ANSWERS:
                entry["asked"] += 1
                entry["matched"] += word == searchers.Answer.MATCHED.value
                entry["missed"] += word == searchers.Answer.MISS.value
                entry["unread"] += word in searchers.UNREAD_ANSWERS
            else:
                entry["not_asked"] += 1
                entry["not_sent"] += word == NOT_SENT
    return {
        "rows": len(listed),
        "stopped": sum(asked.note == STOPPED_NOTE for asked in listed),
        "catalogues": counted,
    }


@dataclass(slots=True)
class _Row:
    content_id: str
    artist: str
    folder: str
    genre: str
    title: str
    mapped: Any = field(repr=False, default=None)


def _artist_key(value: str) -> str:
    return " ".join(value.casefold().split())


def _folder_of(recorded: str) -> str:
    """The folder a recorded location names, as text, or empty."""
    text = recorded.strip()
    if "/" not in text:
        return ""
    return text.rsplit("/", 1)[0]


def _neighbours(live: Mapping[str, _Row]) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """The rows carrying a genre, by artist and by folder."""
    by_artist: dict[str, list[str]] = {}
    by_folder: dict[str, list[str]] = {}
    for row in live.values():
        if not row.genre:
            continue
        if row.artist:
            by_artist.setdefault(_artist_key(row.artist), []).append(row.content_id)
        if row.folder:
            by_folder.setdefault(row.folder, []).append(row.content_id)
    return by_artist, by_folder


def _votes(
    row: _Row,
    live: Mapping[str, _Row],
    by_artist: Mapping[str, list[str]],
    by_folder: Mapping[str, list[str]],
    asked: Asked | None,
    declared: taxonomy.Taxonomy,
) -> dict[str, int]:
    """Every word's weight for one candidate. A neighbour votes once."""
    weights: dict[str, int] = {}
    for other in by_folder.get(row.folder, ()) if row.folder else ():
        weights[other] = FOLDER_WEIGHT
    for other in by_artist.get(_artist_key(row.artist), ()) if row.artist else ():
        weights[other] = max(weights.get(other, 0), ARTIST_WEIGHT)
    weights.pop(row.content_id, None)
    votes: Counter[str] = Counter()
    for other, weight in weights.items():
        votes[live[other].genre] += weight
    if (
        asked is not None
        and asked.said == MATCHED
        and not asked.off_taxonomy
        and suggestable(declared, asked.genre)
    ):
        votes[asked.genre] += CATALOGUE_WEIGHT
    return dict(votes)


def _ordered(votes: Mapping[str, int]) -> tuple[tuple[str, int], ...]:
    return tuple(sorted(votes.items(), key=lambda entry: (-entry[1], entry[0])))


def plan_suggestions(
    cfg: config.Config,
    db: Any,
    declared: taxonomy.Taxonomy,
    *,
    band: str = HIGH,
    leave: Iterable[str] = (),
    chosen: Mapping[str, str] | None = None,
    catalogue: KeptCatalogue | None = None,
    progress: Callable[[str], None] | None = None,
    probe: Callable[[Path], adopt_scan.Readability] = adopt_scan.probe_readability,
    held: Placements | None = None,
    within: Scope | None = None,
) -> SuggestPlan:
    """Walk the collection once and sort every live row into one outcome, as
    :func:`cratekit.tagging.rows.plan_rows` walks it. A candidate is written at or
    above ``band``, unless held or without a lookup row; a ``chosen`` genre
    whatever the band. ``held`` is the tree, as ``tag rows`` takes it (U1117):
    every candidate has no genre, so a written row leaves the fallback folder
    where the tree holds it there. ``within`` (U1153) limits what is counted,
    offered and written to the rows it holds; every row outside it still votes,
    so a row in scope is suggested exactly as a whole library run suggests it.
    """
    held_out = frozenset(str(content_id) for content_id in leave)
    picks = {str(key): value for key, value in (chosen or {}).items()}
    counts = dict.fromkeys(OUTCOMES, 0)
    mapped = {str(row.ID): row for row in db.get_content()}
    live: dict[str, _Row] = {}
    for content_id, row in mapped.items():
        if trees.soft_delete_marker(row):
            continue
        live[content_id] = _Row(
            content_id=content_id,
            artist=str(getattr(row, "ArtistName", "") or "").strip(),
            folder=_folder_of(str(getattr(row, "FolderPath", "") or "")),
            genre=collection.genre_of(row).strip(),
            title=str(getattr(row, "Title", "") or "").strip(),
            mapped=row,
        )
    census = rows.scanned(cfg, mapped, declared, probe)
    candidates: list[tuple[_Row, str]] = []
    for track in census:
        # A ROW OUTSIDE THE SCOPE IS NEITHER COUNTED NOR OFFERED, and votes as it would.
        inside = within is None or track.content_id in within.content_ids
        tally = counts if inside else Counter()
        if track.genre.strip():
            tally[ROW_HAS_GENRE] += 1
            continue
        if track.readability is not adopt_scan.Readability.READABLE or track.path is None:
            tally[rows._PROBED.get(track.readability, rows.FILE_UNREADABLE)] += 1
            continue
        word, outcome = rows._file_word(Path(track.path))
        if outcome == rows.FILE_UNREADABLE:
            tally[rows.FILE_UNREADABLE] += 1
            continue
        if word:
            tally[FILE_HAS_GENRE] += 1
            # IT VOTES WITH ITS FILE'S WORD. The row lags its file, which is
            # what ``tag rows`` repairs, and the file is the newer of the two.
            live[track.content_id].genre = word
            continue
        if inside:
            candidates.append((live[track.content_id], track.path))
    by_artist, by_folder = _neighbours(live)

    items: list[Item] = []
    to_write: dict[str, str] = {}
    for ordinal, (row, path) in enumerate(sorted(candidates, key=lambda c: c[0].content_id), 1):
        asked = None
        # A ROW HELD OUT OR PICKED IS NOT LOOKED UP: no answer changes it.
        settled_by_person = row.content_id in held_out or row.content_id in picks
        if catalogue is not None and not settled_by_person:
            isrc = tags.read_tag(Path(path), "isrc") or ""
            asked = catalogue.answer(row.content_id, row.artist, row.title, isrc.strip())
            if progress is not None and (ordinal == 1 or ordinal % 25 == 0):
                progress(f"catalogue: row {ordinal} of {len(candidates)}")
        votes = _votes(row, live, by_artist, by_folder, asked, declared)
        genre, earned, options = weigh(declared, votes)
        picked = picks.get(row.content_id)
        if row.content_id in held_out:
            reason = HELD_OUT
        elif picked:
            genre, reason = picked, ""
        elif earned == SPLIT:
            reason = TIED
        elif earned == NONE:
            reason = NO_VOTES
        elif not _at_or_above(earned, band):
            reason = BELOW_BAND
        else:
            reason = ""
        item = Item(
            content_id=row.content_id,
            path=path,
            artist=row.artist,
            title=row.title,
            genre=genre,
            band=earned,
            options=options,
            votes=_ordered(votes),
            catalogue=asked,
            action=LEAVE if reason else WRITE,
            reason=reason,
            chosen=bool(picked) and not reason,
        )
        if item.action == WRITE:
            to_write[row.content_id] = genre
        items.append(item)

    changes = metadata.plan_genre_retag(
        [live[content_id].mapped for content_id in to_write], to_write, db=db
    )
    linked = {change.content_id: str(change.new) for change in changes.changes}
    settled: list[Item] = []
    for item in items:
        if item.action == WRITE:
            genre_id = linked.get(item.content_id)
            item = (
                replace(item, action=LEAVE, reason=GENRE_UNKNOWN)
                if genre_id is None
                else replace(
                    item, genre_id=genre_id,
                    **rows._moved(declared, item.genre, "", item.content_id, held),
                )
            )
        counts[item.reason or WRITE] += 1
        settled.append(item)
    listed = {item.content_id for item in settled}
    return SuggestPlan(
        items=tuple(settled),
        counts=MappingProxyType(counts),
        changes=changes,
        band=band,
        catalogue=catalogue is not None,
        unmatched=tuple(sorted((held_out | set(picks)) - listed)),
        scope=within,
    )


@dataclass(frozen=True, slots=True)
class FilesWritten:
    """What the file half of an apply did, per content identifier: ``read_back``
    carry the genre now, ``moved`` carried one by then, ``failed`` were not
    written, ``wrong`` read back otherwise."""

    read_back: tuple[str, ...] = ()
    moved: tuple[str, ...] = ()
    failed: tuple[str, ...] = ()
    wrong: tuple[str, ...] = ()

    @property
    def clean(self) -> bool:
        return not (self.moved or self.failed or self.wrong)


def write_files(
    plan: SuggestPlan, *, on: date | None = None, noting: file_steps.Noting = nullcontext
) -> FilesWritten:
    """Write each planned genre onto its file and read it back, a ``--set`` pick
    with its hand mark for ``on``, today when not given. EACH FILE IS READ
    AGAIN FIRST, and one carrying a genre by now is named and left. Nothing
    raises for one file. REFUSED WHILE A REHEARSAL HOLDS THE FILE HALF (U1179).
    Each write runs inside ``noting`` of its file."""
    file_half.assert_free(len(plan.writes))
    read_back: list[str] = []
    moved: list[str] = []
    failed: list[str] = []
    wrong: list[str] = []
    on = on or date.today()
    for item in plan.writes:
        target = Path(item.path)
        word, outcome = rows._file_word(target)
        if word or outcome != rows.FILE_BLANK:
            moved.append(item.content_id)
            continue
        # A PERSON'S ``--set`` PICK IS MARKED SET BY HAND (U1025), in the same
        # write; the catalogue's own top answer is not.
        fields: dict[str, object] = {"genre": item.genre}
        if item.chosen:
            fields[hand_marks.mark_of("genre")] = hand_marks.stamp(on)
        with noting(target):
            wrote = tags.write_tags(target, fields)
        if not wrote:
            failed.append(item.content_id)
            continue
        if rows._file_word(target)[0] != item.genre or (
            item.chosen and hand_marks.read_mark(target, "genre") != hand_marks.stamp(on)
        ):
            wrong.append(item.content_id)
            continue
        read_back.append(item.content_id)
    return FilesWritten(tuple(read_back), tuple(moved), tuple(failed), tuple(wrong))


def narrowed(plan: SuggestPlan, keep: Mapping[str, str]) -> SuggestPlan:
    """The plan with every write held out but those ``keep`` names with the same
    genre, so ``tag campaign`` writes nothing unseen (U294). Pure."""
    held = {
        item.content_id
        for item in plan.writes
        if keep.get(item.content_id) != item.genre
    }
    if not held:
        return plan
    items = tuple(
        replace(item, action=LEAVE, reason=HELD_OUT, genre_id="", chosen=False, leaves="", into="")
        if item.content_id in held
        else item
        for item in plan.items
    )
    counts = dict(plan.counts)
    counts[WRITE] -= len(held)
    counts[HELD_OUT] += len(held)
    return replace(
        plan,
        items=items,
        counts=MappingProxyType(counts),
        changes=metadata.Plan(
            owner=plan.changes.owner,
            changes=tuple(
                change for change in plan.changes.changes if change.content_id not in held
            ),
            skipped=plan.changes.skipped,
        ),
    )


def rows_plan(plan: SuggestPlan, content_ids: Iterable[str]) -> rows.RowsPlan:
    """The row half of an apply, as the row verb's engine takes it, for the
    rows named, whose file read back."""
    wanted = frozenset(content_ids)
    items = tuple(
        rows.Item(
            item.content_id, item.path, "", item.genre, rows.WRITE, genre_id=item.genre_id,
            leaves=item.leaves, into=item.into,
        )
        for item in plan.writes
        if item.content_id in wanted
    )
    changes = metadata.Plan(
        owner=plan.changes.owner,
        changes=tuple(change for change in plan.changes.changes if change.content_id in wanted),
    )
    counts = MappingProxyType({rows.WRITE: len(items)})
    return rows.RowsPlan(items=items, counts=counts, changes=changes)


__all__ = [
    "ARTIST_WEIGHT", "BANDS", "BELOW_BAND", "CATALOGUE_DAYS", "CATALOGUE_STATE", "CATALOGUE_WEIGHT",
    "COUNTED", "DECLINED", "FILE_HAS_GENRE", "FOLDER_WEIGHT", "GENRE_UNKNOWN", "HELD_OUT", "HIGH",
    "LEAVE", "LEFT", "LOW", "MATCHED", "MEDIUM", "NONE", "NOT_SENT", "NO_VOTES", "OUTCOMES",
    "ROW_HAS_GENRE", "SPLIT", "STOPPED_NOTE", "STOP_AFTER_UNREAD", "TIED", "TOKEN_UNUSABLE",
    "UNREAD", "Unread", "WORKFLOW", "WRITE", "Asked", "FilesWritten", "Item", "KeptCatalogue",
    "Lookup", "Scope", "SuggestPlan", "band_of", "catalogue_counts", "catalogue_lookup",
    "catalogue_path", "kept_only",
    "narrowed", "plan_suggestions", "rows_plan", "sort_unread", "suggestable", "weigh",
    "write_files",
]
