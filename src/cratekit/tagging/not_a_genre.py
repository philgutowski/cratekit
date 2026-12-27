"""Why a word is not a genre a row may be given, and the genres that are (U1214).

ONE REFUSAL FOR ONE TEST: ``tag set``, ``tag suggest --set`` and a phone's genre
answer all ask :func:`cratekit.tagging.suggest.suggestable`, so all three say the
same sentence. The reason is the taxonomy's own
(:meth:`cratekit.core.taxonomy.Taxonomy.folder_problem`), and every genre named
passes that same test, so a word taken from the refusal is accepted.

Layer: modules. Pure, and names no verb.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any, NamedTuple

from cratekit.core import taxonomy
from cratekit.tagging import suggest


class Refusal(NamedTuple):
    """What a refusal of one word says: its sentence, its steps and its detail."""

    sentence: str
    steps: tuple[str, ...]
    detail: dict[str, Any]


def usable(declared: taxonomy.Taxonomy) -> dict[str, tuple[str, str | None]]:
    """Every genre a row may be given, with the place it names, in the taxonomy's order."""
    found: dict[str, tuple[str, str | None]] = {}
    for bucket in declared.buckets:
        sources = bucket.sub_by_source.map if bucket.sub_by_source is not None else ()
        for word in (bucket.display, *bucket.aliases, *sources):
            place = declared.named_folder(word)
            if place is not None and suggest.suggestable(declared, word):
                found.setdefault(word, place)
    return found


def offered(
    declared: taxonomy.Taxonomy, word: str, genres: Mapping[str, tuple[str, str | None]]
) -> tuple[str, ...]:
    """The usable genres a refused word points at, nearest first, or none. Pure.

    The word itself in another case; then the genres of a folder the word names,
    or is an alias of; of a style or genre sub it names; and those written under
    it, as ``Trap / Wave`` is under Trap.
    """
    said = word.casefold()
    if not said:
        return ()
    found = [genre for genre in genres if genre.casefold() == said]
    for bucket in declared.buckets:
        inside = [genre for genre, place in genres.items() if place[0] == bucket.id]
        if said in {name.casefold() for name in (bucket.id, bucket.display, *bucket.aliases)}:
            found += inside
            continue
        for sub in bucket.subs:
            if sub.display.casefold() == said:
                found += [genre for genre in inside if genres[genre][1] == sub.id]
        for sub in bucket.genre_subs:
            if sub.display.casefold() == said:
                found += [genre for genre in sub.sources if genre in genres]
    found += [genre for genre in genres if genre.casefold().startswith(f"{said} / ")]
    return tuple(dict.fromkeys(found))


def _listed(genres: Iterable[str]) -> str:
    return ", ".join(repr(genre) for genre in genres)


def why_not(declared: taxonomy.Taxonomy, genre: str) -> Refusal:
    """The refusal of a word :func:`~cratekit.tagging.suggest.suggestable` turned down."""
    word = (genre or "").strip()
    reason = declared.folder_problem(word)
    genres = usable(declared)
    near = offered(declared, word, genres)
    rest = [one for one in genres if one not in near]
    steps = [f"name one of the genres nearest {word!r}, exactly as written: {_listed(near)}"] if near else []
    if rest:
        other = "or any other genre" if near else "name a genre"
        steps.append(f"{other} the active taxonomy files by, exactly as written: {_listed(rest)}")
    return Refusal(
        f"{word!r} is not a genre the active taxonomy declares as one adoption files by: {reason}",
        tuple(steps),
        {"genre": word, "reason": reason, "offered": list(near), "usable": list(genres)},
    )
