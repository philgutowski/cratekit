"""The rows whose genre a person moved, and the bucket each was moved out of (U339).

``tag set`` gives a row a genre over the one it carried. Adoption then files
the row in the new genre's bucket, and nothing takes it out of the old one:
``adopt move`` never asks a bucket holding a track once, which is right for a
track a person put in a second genre folder by hand (U340). So the verb that
changed the genre says where from, and :mod:`cratekit.adopt.move` asks THAT
bucket for THAT row and no other.

EVERY VERB THAT CHANGES A ROW'S GENRE SAYS IT (U1117): ``tag set``, ``tag rows``
and ``tag suggest`` (and so ``tag campaign``) each ask :func:`bucket_left` for
every row they write, and ``adopt backfill`` offers the rows those verbs
changed before they asked. A row whose old word was blank or too coarse to be a
genre (``fallback.too_coarse_as_source``) leaves the fallback bucket, Electronica
/ Other, where the tree filed it under that word; a new word that files nowhere
leaves nothing.

ONE ENTRY PER ROW: the buckets the tree filed it in under a genre a verb
replaced, each run's added to the last's, less the bucket its new genre names.
A bucket is taken off the entry when an ``adopt move`` job reads the row back
out of it, and the entry is spent when none is left; a bucket means nothing
once the row's genre names it again, which the move plan asks before it
removes anything.

COUPLED with the database (:mod:`cratekit.core.state_files`): written inside the
session that changes the genre, after its capture, so a restore of that session
takes the entries back with the rows.

Layer: modules. It reads and writes one state file and opens no database.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from pathlib import Path
from types import MappingProxyType
from typing import Any

from cratekit.adopt.plan import Placements
from cratekit.core import config, routing, taxonomy

#: The state entry the moves are kept in, under the library's state.
STATE_KEY = "genre_moves"


def path_of(cfg: config.Config) -> Path:
    return config.state_path(STATE_KEY, cfg)


def read(cfg: config.Config) -> Mapping[str, frozenset[str]]:
    """Every row a genre was moved on, and the buckets it was moved out of.

    AN UNREADABLE FILE READS AS NO ENTRY, which costs a track left in its old
    folder as before this unit, never a membership removed that nobody asked
    for. An entry in another shape is skipped for the same reason.
    """
    try:
        found = json.loads(path_of(cfg).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return MappingProxyType({})
    if not isinstance(found, dict):
        return MappingProxyType({})
    moved: dict[str, frozenset[str]] = {}
    for content_id, buckets in found.items():
        if isinstance(buckets, list) and all(isinstance(one, str) and one for one in buckets):
            moved[str(content_id)] = frozenset(buckets)
    return MappingProxyType(moved)


def _save(cfg: config.Config, moved: Mapping[str, Iterable[str]]) -> None:
    payload = {key: sorted(set(value)) for key, value in sorted(moved.items()) if value}
    config.atomic_write_bytes(
        json.dumps(payload, indent=1, sort_keys=True).encode("utf-8"), path_of(cfg)
    )


def named_bucket(declared: taxonomy.Taxonomy, genre: str) -> str:
    """The bucket a genre word files a row into, or empty for a blank word and
    one only the fallback tier places, as :func:`cratekit.adopt.move.genre_names`
    reads it."""
    if not genre.strip():
        return ""
    resolution = routing.resolve_bucket(declared, genre)
    return "" if resolution.match is routing.Match.FALLBACK else resolution.bucket_id


def bucket_was(declared: taxonomy.Taxonomy, word: str) -> str:
    """The bucket a row's old word filed it in: the one it names, or THE FALLBACK
    BUCKET FOR A BLANK OR TOO COARSE WORD (U1117), which names none but is where
    the tree files a row that has no genre yet. A word only the fallback tier
    places names nothing here, so its row records nothing."""
    named = named_bucket(declared, word)
    if named:
        return named
    if not word.strip() or declared.is_too_coarse_as_source(word):
        return declared.fallback.bucket
    return ""


def bucket_left(
    declared: taxonomy.Taxonomy,
    genre: str,
    row_word: str,
    content_id: str,
    held: Placements | None,
) -> str:
    """The bucket a row leaves when its word ``row_word`` becomes ``genre``: the
    one its old word filed it in, when the tree holds it there and the new
    genre files it into another; else empty. THE ROW'S WORD, since adoption
    files by the row's genre and not the file's.

    A NEW WORD THAT FILES NOWHERE LEAVES NOTHING (U1117): a blank one, one too
    coarse to be a genre and one only the fallback tier places would be filed
    in the fallback bucket again, so taking the row out of its old folder would
    leave it in no genre folder at all.

    A TREE THAT COULD NOT BE READ IS NOT A TREE THAT HOLDS NOTHING (U339's
    review round two): the bucket is recorded, and ``adopt move`` asks it only
    where the tree it reads then holds the row."""
    into = routing.files_by_genre(declared, genre)
    was = bucket_was(declared, row_word)
    if into is None or not was or was == into:
        return ""
    if held is None or not held.read:
        return was
    return was if held.holds(was, content_id) else ""


def record(
    cfg: config.Config,
    moved: Mapping[str, Iterable[str]],
    *,
    into: str | Mapping[str, str],
) -> None:
    """Record the buckets each row was moved out of, beside any its entry still
    holds, less the bucket its genre now names, ``into`` (one for every row, or
    each row's own): a row moved twice before ``adopt move`` ran still sits in
    the first bucket, and a row moved back has nothing to leave there."""
    if not moved:
        return
    before = {key: set(value) for key, value in read(cfg).items()}
    kept: dict[str, Any] = {key: set(value) for key, value in before.items()}
    for content_id, buckets in moved.items():
        now = into if isinstance(into, str) else into.get(str(content_id), "")
        kept[str(content_id)] = (kept.get(str(content_id), set()) | set(buckets)) - {now}
    # A RUN THAT MOVES NOTHING WRITES NOTHING: every ``tag rows`` run names its rows.
    if {key: value for key, value in kept.items() if value} != before:
        _save(cfg, kept)


def discharge(cfg: config.Config, left: Mapping[str, Iterable[str]]) -> None:
    """Take each bucket a row has now left off its entry, and the entry once empty."""
    if not left:
        return
    kept = {key: set(value) for key, value in read(cfg).items()}
    changed = False
    for content_id, buckets in left.items():
        if content_id not in kept:
            continue
        before = len(kept[content_id])
        kept[content_id] -= set(buckets)
        changed = changed or len(kept[content_id]) != before
    if changed:
        _save(cfg, kept)


__all__ = [
    "STATE_KEY", "bucket_left", "bucket_was", "discharge", "named_bucket", "path_of", "read",
    "record",
]
