"""Provider candidates for a missing row nothing names exactly (U79, R-302).

A typed tracklist line, a transcribed screenshot or a set track with no usable
ISRC carries an artist and a title and nothing a provider can be asked for by
identifier. This module asks the catalogue's text search about such a row and
decides what the answer is allowed to mean.

A SEARCH IS A PROPOSAL, NEVER A PICK. A provider ranks by its own relevance,
and a wrong pick spends a download where an offer costs one answer, so every
doubt lands on the offer side:

- A row is LISTED without a person only when the answer holds candidates that
  fold to exactly the row under ``match``'s own fold, all carry ONE distinct
  identifier, every row of the answer was read, the answer's last page is
  shorter than the seam's page, and the row's title reads one way only. A full
  page is read on to the next within a bound (R-879). Anything that could hide
  a second exact candidate sends the row to review.
- SEVERAL EXACT IDENTIFIERS ARE ONE ROW'S TRACK only when they are proven
  releases of ONE RECORDING (U1163): one ISRC, or failing that the same
  artists, title and version and known lengths within :data:`SAME_LENGTH`.
  The earliest release is taken, then the lowest provider identifier, and a
  release the caller already holds before either. Never a score.
- Anything else with a candidate worth showing is OFFERED into the review
  queue, exact candidates first and then by score, keyed on the folded row.
- A SCORE NEVER LISTS ANYTHING. It orders the screen and drops hits that do
  not resemble the row at all.
- No candidate is REPORTED, with the hit count and the best score.

An ACCEPTED item is read back on the next run before any search is spent. A
rejected item stays rejected until cleared, and an open one is not searched
again, because the question is already in front of a person.

Layer: modules. Nothing here writes a file or composes a download.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

from cratekit.acquire import match
from cratekit.core import review
from cratekit.intake import cli as intake_cli

#: The queue: the version confirm gate's own surface, whose legacy file is this
#: question exactly, what a provider text search resolved a recording to.
QUEUE = review.Queue.VERSION_MATCH

#: The kind, distinct from ``match.QUESTION_KIND`` on the same queue, which asks
#: about a copy the LIBRARY holds; this one asks about tracks the PROVIDER holds.
KIND = "provider-candidate"

#: How many candidates one item offers: twice the library's limit, because one
#: ISRC is commonly a single, an album cut and a compilation, all exact (R-356).
OFFER_LIMIT = 2 * match.APPROXIMATE_LIMIT

#: The score under which a hit that is not exact is not shown. NOT MEASURED
#: AGAINST A LIVE PROVIDER. It never lists anything and never hides an exact
#: candidate, so being wrong costs a near miss a person finds by hand.
CANDIDATE_FLOOR = 60.0

#: The most rows the provider's client says one search serves, across pages.
SEARCH_CEILING = 300

#: How far apart, in seconds, two releases of one recording may say they run
#: (U1163): a provider rounds a length, and another master runs longer.
SAME_LENGTH = 2.0

#: How several exact releases were proven one recording (:func:`one_recording`).
BY_ISRC = "isrc"
BY_TRACK = "track"


def __getattr__(name: str) -> int:
    """``SEARCH_PAGES``, worked out when asked for, since the page size is a toggle's.

    How many pages :func:`search_pages` reads at most: as many whole pages as
    fit under :data:`SEARCH_CEILING`, past which an empty page would be the
    provider declining to serve, not the end of what it holds (R-879).
    """
    if name == "SEARCH_PAGES":
        from cratekit.label.catalogue import TRACK_SEARCH_PAGE  # noqa: PLC0415 - a toggle's

        return SEARCH_CEILING // TRACK_SEARCH_PAGE
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


#: What became of one row, one word a script can switch on.
LISTED = "listed"
ACCEPTED = "accepted"
OFFERED = "offered"
WAITING = "waiting"
REJECTED = "rejected"
NO_CANDIDATES = "no-candidates"
STALLED = "stalled"
#: An accepted candidate the library now holds, or that was deleted on purpose.
#: The verb's word and not this module's: it is set where the library is asked.
HELD = "held"

#: The states in which the row's ``track`` is a provider track to list.
NAMED = frozenset({LISTED, ACCEPTED})

#: The states in which a question is in front of a person.
ASKED = frozenset({OFFERED, WAITING})


@dataclass(frozen=True, slots=True)
class Candidate:
    """One provider track an answer held, read and compared with the row."""

    track: match.Wanted
    exact: bool
    score: float
    album: str = ""
    #: What the provider row says of its release, read and never guessed (U1163):
    #: its ISRC folded, ``""`` for none; its length in seconds, ``None`` for none;
    #: its release day ``YYYY-MM-DD``, ``""`` for none; every artist it bills, folded.
    isrc: str = ""
    length: float | None = None
    released: str = ""
    artists: frozenset[str] = frozenset()


@dataclass(frozen=True, slots=True)
class Answer:
    """One search answer, read. ``unreadable`` rows are counted, never dropped."""

    candidates: tuple[Candidate, ...]
    hits: int
    unreadable: int
    #: The row's title reads two ways, so no candidate can be called THE exact one.
    ambiguous: bool = False
    #: How many of the provider's pages the answer was read from.
    pages: int = 1
    #: How many rows the LAST page read held. ``None`` for one page, which is
    #: every row, so a single page answer is read as it always was.
    last_page: int | None = None

    @property
    def full(self) -> bool:
        """The last page read filled the seam's page: a full then a short page is the end."""
        from cratekit.label.catalogue import TRACK_SEARCH_PAGE  # noqa: PLC0415 - a toggle's

        last = self.hits if self.last_page is None else self.last_page
        return last >= TRACK_SEARCH_PAGE

    @property
    def exact_refs(self) -> frozenset[str]:
        """The distinct identifiers the exact candidates carry."""
        return frozenset(one.track.ref for one in self.candidates if one.exact and one.track.ref)


@dataclass(frozen=True, slots=True)
class Proposal:
    """What one row came to: its state, the sentence, and the track if named."""

    wanted: match.Wanted
    state: str
    reason: str
    track: match.Wanted | None = None
    item_id: str | None = None
    offered: int = 0

    def to_json(self) -> dict[str, Any]:
        return {"artist": self.wanted.artist, "title": self.wanted.listed, "state": self.state,
                "reason": self.reason, "id": self.track.ref if self.track is not None else None,
                "item_id": self.item_id, "candidates": self.offered}


def identity(wanted: match.Wanted) -> dict[str, str]:
    """What a row's question is addressed by: the folded row and nothing else.

    KEYED ON THE ROW, not its list or position, so the same line in two
    tracklists is one question. The title is its :func:`match.title_identity`,
    so two titles of emoji alone by one artist are two questions.
    """
    return wanted.folded_row()


def item_id(wanted: match.Wanted) -> str:
    return review.item_id_for(QUEUE, KIND, identity(wanted))


def query_title(wanted: match.Wanted) -> str:
    """The title half of the search: the title, and the version when it names one.

    A remix asked for by its plain title ranks under the original and can fall
    off the page. A qualifier meaning no version, original mix, is left out.
    """
    return f"{wanted.title} {wanted.version}".strip() if wanted.version_key else wanted.title


def _tokens(wanted: match.Wanted) -> frozenset[tuple[str, str]]:
    """Every (recording, version) the row reads as, the ambiguous reading too.

    BOTH READINGS MARK A CANDIDATE EXACT, AND NEITHER LISTS IT: a candidate
    matching either leads the screen, and a row with two readings is never
    listed without a person (:func:`sole_exact`). THE RECORDING'S IDENTITY, NOT
    ITS TOKEN, since two titles that fold to nothing share a token.
    """
    return frozenset((one.distinct, one.version_key) for one in wanted.readings)


#: What joins two credited artists in a typed or provider artist string. Each
#: is whole: ``x`` and ``and`` only between spaces, ``feat`` only as a word.
#: Only what the brief names; ``vs`` joins a mashup, which is not one credit.
_JOINERS = re.compile(
    r"\s*(?:,|&|\s(?:and|x)\s|\b(?:feat|ft)\b\.?|\bfeaturing\b)\s*", re.IGNORECASE
)

#: A bracketed group anywhere in a title, read for a featured credit.
_GROUP = re.compile(r"[(\[]([^()\[\]]*)[)\]]")

#: Words that open a bracketed credit, as the title reader drops them.
_CREDIT_OPENERS = frozenset({"feat", "ft", "featuring", "with"})

#: Versions spelled two ways for one cut. Short on purpose: a pair joined here is
#: two releases read as one, so only what the brief names.
_SAME_VERSION = {"extended version": "extended mix"}


@dataclass(frozen=True, slots=True)
class NormalForm:
    """A recording as the second exact test reads it (U1164): artists as a set."""

    artists: frozenset[str]
    title: str
    version: str


def _names(text: str) -> set[str]:
    """The names one credit string joins, or the whole string when a name repeats.

    ``Years & Years`` is one act, never one ``years``: a split that names the
    same artist twice is not a list, so the string stays whole.
    """
    parts = [folded for part in _JOINERS.split(str(text)) if (folded := match.fold(part))]
    if len(set(parts)) < len(parts):
        return {match.fold(text)}
    return set(parts)


def _featured(spelled: str) -> set[str]:
    named: set[str] = set()
    for group in _GROUP.findall(str(spelled)):
        words = match.fold(group).split()
        if words and words[0] in _CREDIT_OPENERS:
            named |= _names(re.sub(r"^\W*\w+\.?", "", group.strip()))
    return named


def _remixers(version: str) -> set[str]:
    words = match.fold(version).split()
    while words and words[-1] in match.VERSION_WORDS:
        words.pop()
    return _names(" ".join(words)) if words else set()


def normal_form(track: match.Wanted, artists: Iterable[str] = ()) -> NormalForm:
    """One recording's artists, title and version, spelled one way (U1164).

    EXACT ON THE RESULT, NEVER A SCORE. Artists are a set, whatever joins them,
    with a title's featured credit and every name in ``artists`` added, and a
    remixer the version names taken out unless nobody would be left. The title
    is its :func:`match.title_identity`; the version its token, with
    :data:`_SAME_VERSION` read as one.
    """
    named = _names(track.artist) | _featured(track.listed)
    for one in artists:
        named |= _names(one)
    version = match.version_token(track.version)
    kept = named - _remixers(track.version)
    return NormalForm(frozenset(kept or named), match.title_identity(track.title),
                      _SAME_VERSION.get(version, version))


def _forms(wanted: match.Wanted) -> frozenset[NormalForm]:
    """Every reading's :func:`normal_form`, the ambiguous one too, as :func:`_tokens` reads."""
    return frozenset(normal_form(one) for one in wanted.readings)


def _billed(row: object) -> tuple[str, ...]:
    """Every artist name a provider row's ``artists`` list carries, for :func:`normal_form`."""
    listed = _value(row, "artists")
    if not isinstance(listed, (list, tuple)):
        return ()
    names = (one if isinstance(one, str) else _value(one, "name") for one in listed)
    return tuple(name for name in names if isinstance(name, str))


def _album_of(row: object) -> str:
    album = row.get("album") if isinstance(row, Mapping) else getattr(row, "album", None)
    if isinstance(album, str):
        return album.strip()
    name = album.get("name") if isinstance(album, Mapping) else getattr(album, "name", None)
    return name.strip() if isinstance(name, str) else ""


def _value(row: object, name: str) -> Any:
    return row.get(name) if isinstance(row, Mapping) else getattr(row, name, None)


def _length_of(row: object) -> float | None:
    """The row's length in seconds, or ``None`` when it states none that can be read."""
    held = _value(row, "duration")
    if isinstance(held, bool) or not isinstance(held, (int, float)):
        return None
    return float(held) if held > 0 else None


def _released_of(row: object) -> str:
    """The day the row's release came out, ``YYYY-MM-DD``, or ``""``. Never a guess.

    The track's own date, else its album's, else the day the provider listed
    it. A year alone, or text of another shape, is no day and reads as none.
    """
    album = _value(row, "album")
    for held in (
        _value(row, "release_date"),
        _value(album, "release_date") if album is not None else None,
        _value(album, "releaseDate") if album is not None else None,
        _value(row, "tidal_release_date"),
    ):
        text = held.isoformat() if hasattr(held, "isoformat") else held
        if isinstance(text, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", text.strip()[:10]):
            return text.strip()[:10]
    return ""


def _artists_of(row: object, track: match.Wanted) -> frozenset[str]:
    """Every artist the row bills, folded, or the one it was read as when it lists none."""
    held = _value(row, "artists")
    names: set[str] = set()
    if isinstance(held, (list, tuple)):
        for entry in held:
            name = entry if isinstance(entry, str) else _value(entry, "name")
            if isinstance(name, str) and match.fold(name):
                names.add(match.fold(name))
    return frozenset(names or {match.fold(track.artist)})


def read_answer(wanted: match.Wanted, rows: tuple[Any, ...]) -> Answer:
    """The provider's rows as candidates, in the provider's order.

    A ROW THAT CANNOT BE READ IS COUNTED, or one exact track and one unreadable
    row would read as one exact candidate and list a guess.
    """
    from rapidfuzz import fuzz

    exact_tokens = _tokens(wanted)
    exact_forms = _forms(wanted)
    candidates: list[Candidate] = []
    unreadable = 0
    for position, row in enumerate(rows, start=1):
        try:
            track = match.read_row(row, origin=match.TIDAL, position=position)
        except match.UnreadableList:
            unreadable += 1
            continue
        score = round(float(fuzz.token_sort_ratio(wanted.recording, track.recording)), 1)
        # THE FOLD'S TEST, OR ONE NORMAL FORM (U1164): exact either way, never a score,
        # so two entries that normalise alike under two ids both count and refuse.
        exact = (track.distinct, track.version_key) in exact_tokens or (
            normal_form(track, _billed(row)) in exact_forms
        )
        candidates.append(Candidate(
            track=track, exact=exact, score=score, album=_album_of(row),
            isrc=match.isrc_token(track.isrc), length=_length_of(row),
            released=_released_of(row), artists=_artists_of(row, track),
        ))
    return Answer(candidates=tuple(candidates), hits=len(rows), unreadable=unreadable,
                  ambiguous=wanted.other_reading is not None)


def read_pages(wanted: match.Wanted, pages: Sequence[tuple[Any, ...]]) -> Answer:
    """Several pages of one search, read as one answer that knows its last page."""
    answer = read_answer(wanted, tuple(row for page in pages for row in page))
    return replace(answer, pages=len(pages), last_page=len(pages[-1]) if pages else 0)


def _settled_early(answer: Answer) -> bool:
    """Whether another page could change what :func:`sole_exact` says. ``True`` if not.

    Each of these refuses the row however many pages follow, so reading on
    would spend a provider call on a question already answered.
    """
    exact = [one for one in answer.candidates if one.exact]
    return (
        answer.ambiguous
        or bool(answer.unreadable)
        or any(not one.track.ref for one in exact)
        or (len(answer.exact_refs) > 1 and not one_recording(releases(answer)))
    )


def search_pages(search: Callable[[int], Iterable[Any]], wanted: match.Wanted, *,
                 bound: int | None = None) -> Answer:
    """One search read page by page, until what past the cut is ruled in or out.

    ``search`` is handed the offset of each page (R-879). A common query fills
    its first page, and a full page alone would refuse nearly every row. The
    walk stops at a short page, the end of the listing; at an answer no further
    page can make listable; or at ``bound`` pages, default ``SEARCH_PAGES``,
    still full and refused. NOTHING IS LOWERED: the exact test is the same.
    """
    from cratekit.label.catalogue import TRACK_SEARCH_PAGE  # noqa: PLC0415 - a toggle's

    bound = SEARCH_CEILING // TRACK_SEARCH_PAGE if bound is None else bound
    pages: list[tuple[Any, ...]] = []
    while True:
        pages.append(tuple(search(len(pages) * TRACK_SEARCH_PAGE)))
        answer = read_pages(wanted, pages)
        if not answer.full or _settled_early(answer) or len(pages) >= bound:
            return answer


def releases(answer: Answer) -> tuple[Candidate, ...]:
    """The exact candidates, the first of each identifier, in the provider's order."""
    held: dict[str, Candidate] = {}
    for one in answer.candidates:
        if one.exact and one.track.ref and one.track.ref not in held:
            held[one.track.ref] = one
    return tuple(held.values())


def one_recording(exact: Sequence[Candidate]) -> str:
    """How several exact releases were proven ONE RECORDING, or ``""`` when they were not.

    Its own function, so a later normaliser of artists and versions replaces
    only the comparison (U1163, U1164). Neither route is a score:

    - :data:`BY_ISRC`: every release carries the one ISRC;
    - :data:`BY_TRACK`: failing that, every release bills the same artists under
      the same title and version and states its length;

    and in both no two releases carry different ISRCs and no two stated lengths
    are more than :data:`SAME_LENGTH` apart. Another master, a radio edit filed
    under the album's code, or two codes, are two recordings.
    """
    if len(exact) < 2:
        return ""
    codes = {one.isrc for one in exact if one.isrc}
    if len(codes) > 1:
        return ""
    lengths = [one.length for one in exact if one.length is not None]
    if lengths and max(lengths) - min(lengths) > SAME_LENGTH:
        return ""
    if codes and all(one.isrc for one in exact):
        return BY_ISRC
    if len(lengths) != len(exact):
        return ""
    if len({(one.artists, one.track.distinct, one.track.version_key) for one in exact}) != 1:
        return ""
    return BY_TRACK


def _release_order(one: Candidate) -> tuple[bool, str, int, int, str]:
    """The earliest release first, an undated one last, then the lowest provider id."""
    ref = one.track.ref
    number = int(ref) if ref.isdigit() else 0
    return (not one.released, one.released, not ref.isdigit(), number, ref)


def _identified(answer: Answer) -> list[Candidate] | None:
    """The exact candidates of an answer whose every row could be listed, else ``None``.

    One reading of the title, every row read, an exact candidate at all, and
    every one identified.
    """
    exact = [one for one in answer.candidates if one.exact]
    if answer.ambiguous or answer.unreadable or not exact:
        return None
    if any(not one.track.ref for one in exact):
        return None
    return exact


def sole_exact(answer: Answer, *, prefer: frozenset[str] = frozenset()) -> Candidate | None:
    """The one candidate the row may be listed as without a person, or ``None``.

    FIVE CONDITIONS, EACH REMOVABLE ALONE: one reading of the title, a last page
    that did not fill (a second exact one could sit past the cut), every row
    read, every exact candidate identified, and those identifiers one, or
    releases of one recording (:func:`one_recording`, U1163). Of those, a
    release in ``prefer`` (what the caller already wrote, so a rerun never
    takes a second release of one recording), else the earliest.
    """
    exact = _identified(answer)
    if exact is None or answer.full:
        return None
    held = releases(answer)
    if len(held) == 1:
        return exact[0]
    if not one_recording(held):
        return None
    return min([one for one in held if one.track.ref in prefer] or held, key=_release_order)


def bound_exact(answer: Answer) -> Candidate | None:
    """The one exact candidate an answer left open ONLY by filling its page bound.

    For a caller that can narrow the question another way (U1163); ``None``
    for anything else, releases of one recording at the bound included.
    """
    exact = _identified(answer)
    if exact is None or not answer.full or len(answer.exact_refs) != 1:
        return None
    return exact[0]


def shown(answer: Answer) -> tuple[Candidate, ...]:
    """The candidates an item offers: exact first, then best score, one per id.

    One with no identifier cannot be downloaded and is not an option. The
    provider's order breaks a tie, so a repeat run offers the same list.
    """
    ranked = sorted(
        (
            (not one.exact, -one.score, position, one)
            for position, one in enumerate(answer.candidates)
            if one.track.ref and (one.exact or one.score >= CANDIDATE_FLOOR)
        ),
        key=lambda entry: entry[:3],
    )
    seen: set[str] = set()
    kept: list[Candidate] = []
    for _not_exact, _score, _position, one in ranked:
        if one.track.ref in seen:
            continue
        seen.add(one.track.ref)
        kept.append(one)
    return tuple(kept)


def _summary(one: Candidate) -> str:
    said = f"{one.track.artist} - {one.track.listed}"
    if one.album:
        said += f" [{one.album}]"
    return f"{said} ({'exact' if one.exact else f'score {one.score:g}'})"


def _option(one: Candidate) -> review.Option:
    detail = {"track": intake_cli.frozen(one.track), "exact": one.exact, "score": one.score,
              "album": one.album}
    return review.Option(option_id=one.track.ref, summary=_summary(one), detail=detail)


def _why_offered(answer: Answer, offered: tuple[Candidate, ...]) -> str:
    exact = len({one.track.ref for one in offered if one.exact})
    if exact and answer.ambiguous:
        return ("its title reads two ways, as a version or as the end of the title, so "
            "no candidate can be called the exact one without a person")
    if exact > 1:
        return (f"the provider holds {exact} tracks that match it exactly, and which "
            f"release to download is not something the row decides")
    if exact and answer.full:
        return (f"one candidate matches it exactly and the provider's answer filled its "
            f"page of {answer.hits}, so another exact one may sit past the cut")
    if exact and answer.unreadable:
        return (f"one candidate matches it exactly and {answer.unreadable} row(s) of the "
            f"answer could not be read, so it may not be the only one")
    if exact:
        return ("one candidate matches it exactly and another exact one carries no "
            "identifier, so it may not be the only one")
    return "no candidate matches it exactly, and a near miss is never picked from a score"


def settled(items: review.ReviewStore, wanted: match.Wanted) -> Proposal | None:
    """What the queue already says about this row, or ``None`` when it says nothing.

    READ BEFORE ANY SEARCH, so an answered or open row spends no provider call.
    AN ACCEPTANCE NAMES ITS CANDIDATE OR IT IS NOT ONE: with no option over one
    candidate it is that one, over several it stalls, never taking the first.
    """
    held = review.find(items, item_id(wanted))
    if held is None:
        return None

    def held_as(state: str, reason: str, track: match.Wanted | None = None) -> Proposal:
        return Proposal(wanted, state, reason, track, held.item_id, len(held.options))

    if held.verdict is None:
        return Proposal(
            wanted,
            WAITING,
            f"offered for review with {len(held.options)} candidate(s) and not yet answered",
            item_id=held.item_id,
            offered=len(held.options),
        )
    if held.verdict is review.Verdict.REJECTED:
        return held_as(
            REJECTED,
            "every provider candidate was rejected in review, so it is not searched "
            "for again until that answer is cleared",
        )
    chosen = held.option
    if chosen is None and len(held.options) == 1:
        chosen = held.options[0].option_id
    option = next((one for one in held.options if one.option_id == chosen), None)
    if option is None:
        return held_as(
            STALLED,
            f"accepted in review without naming which of its {len(held.options)} "
            f"candidates, so there is nothing to list",
        )
    said = (option.detail or {}).get("track")
    track = intake_cli.thawed(said) if isinstance(said, Mapping) else None
    if track is None or not track.ref or track.ref != option.option_id:
        return held_as(
            STALLED,
            f"the accepted candidate {option.option_id} does not carry the track it "
            f"was offered as, so there is nothing to list",
        )
    return held_as(ACCEPTED, f"accepted in review as {option.summary}", track)


def propose(items: review.ReviewStore, wanted: match.Wanted, answer: Answer, *,
            handler_key: str) -> Proposal:
    """List the row, offer its candidates, or say there are none. Never pick."""
    sole = sole_exact(answer)
    if sole is not None:
        several = len(answer.exact_refs)
        said = (
            f"the provider's search holds exactly one track matching it, {_summary(sole)}"
            if several == 1
            else f"the provider's search holds {several} releases of one recording matching "
            f"it, and the earliest was taken, {_summary(sole)}"
        )
        return Proposal(wanted, LISTED, said, track=sole.track)
    offered = shown(answer)
    if not offered:
        # A MATCH WITH NO IDENTIFIER IS SAID AS THAT, not as "none resembles it",
        # which would send a person after a spelling problem they do not have.
        unnamed = sum(1 for one in answer.candidates
                      if not one.track.ref and (one.exact or one.score >= CANDIDATE_FLOOR))
        best = max((one.score for one in answer.candidates if one.track.ref), default=None)
        return Proposal(
            wanted, NO_CANDIDATES, (
                "the provider's search returned nothing for it"
                if not answer.hits
                else f"the provider's search returned {answer.hits} hit(s) and none "
                f"that can be downloaded resembles it"
                + (f", the best scoring {best:g}" if best is not None else "")
                + (
                    f"; {unnamed} that do resemble it carry no identifier"
                    if unnamed
                    else ""
                )
                + (f"; {answer.unreadable} could not be read" if answer.unreadable else "")
            ),
        )
    withheld = len(offered) - OFFER_LIMIT if len(offered) > OFFER_LIMIT else 0
    on_screen = offered[:OFFER_LIMIT]
    why = _why_offered(answer, offered)
    shown_rows = [{"id": one.track.ref, "artist": one.track.artist, "title": one.track.listed,
                   "album": one.album, "exact": one.exact, "score": one.score} for one in on_screen]
    payload = {"wanted": intake_cli.frozen(wanted), "why": why, "hits": answer.hits,
               "unreadable": answer.unreadable, "withheld": withheld, "candidates": shown_rows}
    held = review.offer(items, queue=QUEUE, kind=KIND, identity=identity(wanted), payload=payload,
                        options=[_option(one) for one in on_screen], handler_key=handler_key)
    return Proposal(wanted, OFFERED, why, item_id=held.item_id, offered=len(on_screen))


__all__ = [
    "ACCEPTED", "ASKED", "BY_ISRC", "BY_TRACK", "CANDIDATE_FLOOR", "HELD", "KIND", "LISTED",
    "NAMED", "NO_CANDIDATES", "NormalForm", "OFFERED", "OFFER_LIMIT", "QUEUE", "REJECTED", "SAME_LENGTH",
    "SEARCH_CEILING",
    "SEARCH_PAGES",  # noqa: F822 - served by __getattr__
    "STALLED", "WAITING", "Answer", "Candidate", "Proposal", "bound_exact", "identity", "item_id",
    "normal_form", "one_recording", "propose", "query_title", "read_answer", "read_pages", "releases",
    "search_pages", "settled", "shown", "sole_exact",
]
