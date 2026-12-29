"""What ``crate swipe apply`` does with each row's standing genre answer (U1000).

A genre chosen on the phone goes through ``tag set`` (decision 8 of idea
#1148): the file's genre tag, the row's genre, and the genre folder the row
leaves recorded for ``adopt move``, by :func:`cratekit.tagging.genre_set.plan_set`
and :func:`cratekit.tagging.genre_set.apply_set`. NO SECOND WRITER AND NO
SECOND GATE: the rows are grouped by the genre chosen, one ``tag set`` plan a
genre, and each plan's digest is in ``swipe apply``'s one digest.

Each row's standing genre answer still waiting gets the first answer that holds:

* ``no effect, verified, a record only``: a tap that confirmed the genre the
  track has; it plans no write and never makes a pass on its own;
* ``no effect, its row leaves the collection on this pass``: a dislike the pass
  removes or finishes gets the removal alone; a dislike kept by a playlist of
  yours, or left, holds the genre back in nothing;
* ``no effect, already removed``: the row is gone or marked removed;
* ``left, not the track the phone was shown``: it stays waiting;
* ``kept, no longer a genre the active taxonomy declares``: checked again here,
  as the answer was checked when it was recorded;
* then ``tag set``'s own outcome for the row: ``genre`` where it writes;
  ``no effect`` where the file and the row already carry it, the file marked set
  by hand (U1025), a file without the mark being written for it; ``kept`` where the
  file holds several genres, which ``tag set`` leaves; ``left`` where the file
  cannot be read, the volume away included, so the answer waits for it while
  nothing else in the pass is held back.

An earlier genre answer still waiting that a later one replaced settles as of no
effect (U1230), whether the later one waits, is written on this pass or was
applied before it arrived.

And since U1065, :func:`folders`: the genre folders the phone offers, read from the
taxonomy with the word that files each, for the service's genre route.

Layer: modules. It writes nothing; the verb hands it a read only copy, and the
pass its write handle, which :func:`apply_genres` writes through ``tag set``.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from cratekit.adopt import placements
from cratekit.adopt.plan import UNREAD, Placements
from cratekit.core import config, convergence, taxonomy, tree_registry
from cratekit.swipe import answers, plan
from cratekit.tagging import genre_set, suggest
from cratekit.write import rebuild, trees

#: The answer a genre written on this pass gets, as the screen shows it.
GENRE = "genre"

#: Why, as the screen says it.
VERIFIED = "verified, a record only"
DISLIKED = "its row leaves the collection on this pass, so it gets the removal alone"
UNDECLARED = "no longer a genre the active taxonomy declares"
ALREADY = "the file and the row already carry it"
MULTI_VALUED = "its file holds several genres, which tag set leaves"
UNREADABLE = "its file cannot be read, so the genre waits for it"
REPLACED = "a later genre answer replaced it"
NOT_READ_BACK = "its file did not read back carrying the genre, so the answer waits"


def waiting(history: Iterable[answers.Recorded]) -> tuple[answers.Recorded, ...]:
    """Each row's standing genre answer, when it still waits, in arrival order."""
    standing = (held.genre for held in answers.latest(history).values())
    return tuple(
        sorted(
            (one for one in standing if one is not None and one.state is answers.State.WAITING),
            key=lambda one: one.arrival,
        )
    )


def to_write(history: Iterable[answers.Recorded]) -> tuple[answers.Recorded, ...]:
    """The waiting genre answers that choose a genre: the ones that may make a pass."""
    return tuple(one for one in waiting(history) if one.answer.value != answers.GENRE_VERIFIED)


@dataclass(frozen=True, slots=True)
class GenrePlan:
    """Every standing genre answer answered, and ``tag set``'s plan for each genre chosen."""

    answers: tuple[plan.Planned, ...] = ()
    #: The earlier answers a later one replaced (U1230).
    replaced: tuple[plan.Planned, ...] = ()
    #: One ``tag set`` plan a genre, in the genre's order, each over its rows in arrival order.
    sets: tuple[genre_set.SetPlan, ...] = ()

    @property
    def placed(self) -> tuple[plan.Planned, ...]:
        """The genre answers this pass writes."""
        return tuple(one for one in self.answers if one.answer == GENRE)

    @property
    def settled(self) -> tuple[plan.Planned, ...]:
        """The genre answers settled with their reason: no effect and kept, the replaced among them."""
        return tuple(
            one for one in (*self.answers, *self.replaced) if one.answer in (plan.NO_EFFECT, plan.KEPT)
        )

    @property
    def writes(self) -> bool:
        """Whether a ``tag set`` plan writes a file or a row."""
        return any(one.writes for one in self.sets)

    def chosen(self, one: plan.Planned) -> str:
        """The genre the answer chose."""
        return one.dealt.value


def identity(planned: GenrePlan) -> dict[str, Any]:
    """What the digest covers: every answer, and each ``tag set`` plan by its own digest."""
    return {
        "answers": [one.identity() for one in planned.answers],
        "sets": [{"genre": one.genre, "digest": one.digest} for one in planned.sets],
        # Only where an earlier answer was replaced (U1230), so a pass with none digests as before.
        **({"replaced": [one.identity() for one in planned.replaced]} if planned.replaced else {}),
    }


def held(cfg: config.Config, db: Any, declared: taxonomy.Taxonomy, registry: tree_registry.Registry) -> Placements:
    """The routing tree as adoption reads it, off THIS handle, so the copy and the write handle
    read it alike; a tree that cannot be anchored reads as unread, and ``tag set`` then records
    the folder a row leaves for ``adopt move`` to ask."""
    try:
        root_id = tree_registry.anchored_root(
            declared.tree.id, registry, root_exists=lambda root: db.get_playlist(ID=str(root)) is not None
        )
    except (tree_registry.TreeModeRefused, tree_registry.RegistrySkew):
        return UNREAD
    nodes = rebuild.read_tree(db, root_id)
    return placements.placements_from(declared, nodes, convergence.read(cfg).tree(declared.tree.id))


def _by_outcome(one: plan.Planned, item: genre_set.Item) -> plan.Planned:
    """``tag set``'s outcome for the row, as the answer it gets."""
    if item.action == genre_set.WRITE:
        return replace(one, answer=GENRE)
    if item.reason == genre_set.ALREADY:
        return replace(one, answer=plan.NO_EFFECT, why=ALREADY)
    if item.reason == genre_set.ROW_GONE:
        return replace(one, answer=plan.NO_EFFECT, why=plan.ALREADY_REMOVED)
    if item.reason == genre_set.FILE_MULTI_VALUED:
        return replace(one, answer=plan.KEPT, why=MULTI_VALUED)
    # EVERY OTHER LEAVING WAITS: a file that cannot be read now may be read later.
    return replace(one, answer=plan.LEFT, why=f"{UNREADABLE} ({item.reason})")


def plan_genres(
    cfg: config.Config,
    db: Any,
    *,
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    history: Sequence[answers.Recorded],
    removing: Iterable[str] = (),
) -> GenrePlan:
    """Answer every standing genre answer against the library as it is now. Reads, writes nothing.

    ``removing`` is every row the same pass takes out of the collection, offered or
    finishing: ONLY THOSE get the removal alone. A dislike the swipe plan keeps or
    leaves removes nothing, so the genre chosen goes ahead (review round one).
    """
    dislikes = frozenset(str(one) for one in removing)
    gone = tuple(
        plan.Planned(arrival=one.arrival, dealt=one.answer, answer=plan.NO_EFFECT, why=REPLACED)
        for one in answers.replaced(history, answers.Kind.GENRE)
    )
    planned: list[plan.Planned] = []
    for recorded in waiting(history):
        one = plan.Planned(arrival=recorded.arrival, dealt=recorded.answer, answer=GENRE)
        row = db.get_content(ID=one.content_id)
        if one.dealt.value == answers.GENRE_VERIFIED:
            planned.append(replace(one, answer=plan.NO_EFFECT, why=VERIFIED))
        elif one.content_id in dislikes:
            planned.append(replace(one, answer=plan.NO_EFFECT, why=DISLIKED))
        elif row is None or trees.soft_delete_marker(row):
            planned.append(replace(one, answer=plan.NO_EFFECT, why=plan.ALREADY_REMOVED))
        elif not plan._shown(one.dealt, row):
            planned.append(replace(one, answer=plan.LEFT, why=plan.NOT_SHOWN))
        elif not suggest.suggestable(declared, one.dealt.value):
            planned.append(replace(one, answer=plan.KEPT, why=UNDECLARED))
        else:
            planned.append(one)
    chosen = [one for one in planned if one.answer == GENRE]
    if not chosen:
        return GenrePlan(answers=tuple(planned), replaced=gone)
    tree = held(cfg, db, declared, registry)
    sets: list[genre_set.SetPlan] = []
    outcome: dict[int, plan.Planned] = {}
    for genre in sorted({one.dealt.value for one in chosen}):
        group = [one for one in chosen if one.dealt.value == genre]
        made = genre_set.plan_set(
            cfg, db, declared, genre, [one.content_id for one in group], held=tree
        )
        items = {item.content_id: item for item in made.items}
        outcome.update({one.arrival: _by_outcome(one, items[one.content_id]) for one in group})
        sets.append(made)
    return GenrePlan(
        answers=tuple(outcome.get(one.arrival, one) for one in planned), replaced=gone, sets=tuple(sets)
    )


@dataclass(frozen=True, slots=True)
class GenresWritten:
    """What the pass's ``tag set`` writes did: each genre's write, and the answers it applied."""

    written: tuple[genre_set.Written, ...] = ()
    applied: tuple[plan.Planned, ...] = ()
    #: The files written, apart from those already carrying the genre and its hand
    #: mark; a file written for its mark alone is counted.
    files: int = 0
    #: The genre answers whose file did not read back, still waiting.
    unwritten: tuple[plan.Planned, ...] = ()


def apply_genres(
    cfg: config.Config,
    db: Any,
    planned: GenrePlan,
    *,
    declared: taxonomy.Taxonomy,
    analysis_roots: Iterable[Path | str],
) -> GenresWritten:
    """Write each genre's ``tag set`` plan on this handle and read it back, as ``tag set`` does.

    THE CALLER TOOK THE PLAN AGAIN ON THIS HANDLE and refused a moved digest,
    which covers every ``tag set`` plan's. ``tag set``'s own refusals stand: a
    row that does not read back refuses, naming the session that undoes it. A
    file that did not take leaves its answer waiting, and the pass says so.
    """
    roots = list(analysis_roots)
    written: list[genre_set.Written] = []
    landed: set[str] = set()
    files = 0
    for one in planned.sets:
        if not one.writes:
            continue
        done = genre_set.apply_set(
            cfg, db, one, declared=declared, analysis_roots=roots,
        )
        genre_set.assert_read_back(done)
        written.append(done)
        landed.update(f"{one.genre}\0{content_id}" for content_id in done.files.read_back)
        took = frozenset(done.files.read_back)
        files += sum(1 for item in one.writes if item.file_writes and item.content_id in took)
    applied = tuple(
        one for one in planned.placed if f"{one.dealt.value}\0{one.content_id}" in landed
    )
    return GenresWritten(
        written=tuple(written),
        applied=applied,
        files=files,
        unwritten=tuple(one for one in planned.placed if one not in applied),
    )


def said(planned: GenrePlan) -> Mapping[int, str]:
    """Each written answer's genre and what it changes, for the screen."""
    items = {
        (one.genre, item.content_id): item for one in planned.sets for item in one.items
    }
    shown: dict[int, str] = {}
    for one in planned.placed:
        item = items.get((one.dealt.value, one.content_id))
        if item is None:
            continue
        surfaces = [name for name, on in (("file", item.file_writes), ("row", item.row_writes)) if on]
        shown[one.arrival] = (
            f"{item.row or 'no genre'} to {one.dealt.value} on the {' and '.join(surfaces)}"
            + (f", leaving {item.leaves}" if item.leaves else "")
        )
    return shown


# The genre folders the phone offers (U1065).


@dataclass(frozen=True, slots=True)
class Folder:
    """One genre folder a track may be filed into from the phone, and the word that files it.

    ``genre`` is what an answer carries and ``tag set`` writes, ``folder`` the
    folder's own name, ``parent`` the bucket folder holding it, empty for a
    bucket's own folder. The word differs from the name only where the name
    would file elsewhere: NonElectronic's Pop takes ``NonElectronic / Pop``,
    since ``Pop`` files into Dance / Pop (R-799).
    """

    genre: str
    folder: str
    parent: str = ""

    def to_json(self) -> dict[str, str | None]:
        return {"genre": self.genre, "folder": self.folder, "parent": self.parent or None}


def _word(
    declared: taxonomy.Taxonomy,
    candidates: Iterable[str],
    place: tuple[str, str | None],
    fits: Callable[[str], bool] = lambda _word: True,
) -> str:
    """The first candidate ``tag set`` writes that files a row at ``place`` and
    ``fits`` the folder, or empty when none does."""
    for word in candidates:
        if suggest.suggestable(declared, word) and declared.named_folder(word) == place and fits(word):
            return word
    return ""


def _names(word: str, folder: str) -> bool:
    """Whether a source word names a style sub: its own name, or a combined word
    ending in that whole name, as ``NonElectronic / Pop`` names Pop. A name may
    itself hold `` / `` (a Dance / Pop sub)."""
    said, name = word.strip().casefold(), folder.strip().casefold()
    return said == name or said.endswith(f" / {name}")


def folders(declared: taxonomy.Taxonomy) -> tuple[Folder, ...]:
    """Every genre folder the taxonomy files into that a genre word reaches. Pure.

    Each bucket's own folder in the taxonomy's order first; then, alphabetical
    by name, a source filed bucket's style subs (its own folder only holds
    them) and every genre sub. The taxonomy is what organize and adoption file
    by, so these are the genre tree's folders. THE CATCH ALL IS LEFT OUT: its
    name is too coarse to write, and the words that reach it (Electro, Acapella)
    are genres of their own a person did not choose by choosing the folder.

    A FOLDER IS OFFERED ONLY BY A WORD THAT NAMES IT: a style sub by its name
    or a source word ending in it, a genre sub by its sources in the order the
    tagger writes them, a bucket by its name or an alias no genre sub takes. A
    folder no such word places is left out, since writing another genre to
    reach it would put a word on the file nobody chose. Working folders
    (months, Undated, quarters, sub classes such as Favorites, energy bands,
    INBOX, WIP) are not genre places, so they never appear.
    """
    own: list[Folder] = []
    rest: list[Folder] = []
    for bucket in declared.buckets:
        if bucket.id == declared.fallback.bucket:
            continue
        if bucket.sub_by_source is not None:
            for sub in bucket.subs:
                sources = [
                    word for word, to in bucket.sub_by_source.map.items()
                    if to == sub.id and _names(word, sub.display)
                ]
                word = _word(declared, (sub.display, *sources), (bucket.id, sub.id))
                if word:
                    rest.append(Folder(word, sub.display, bucket.display))
            continue
        # A WORD A GENRE SUB TAKES FILES INTO THAT SUB, never the bucket's own folder.
        # The loader lets no two genre subs share a source, so each word reaches one.
        taken = frozenset(word for genre in bucket.genre_subs for word in genre.sources)
        word = _word(
            declared, (bucket.display, *bucket.aliases), (bucket.id, None),
            fits=lambda word, taken=taken: word not in taken,
        )
        if word:
            own.append(Folder(word, bucket.display))
        for genre in bucket.genre_subs:
            word = _word(declared, genre.sources, (bucket.id, None))
            if word:
                rest.append(Folder(word, genre.display, bucket.display))
    rest.sort(key=lambda one: (one.folder.casefold(), one.parent.casefold()))
    return (*own, *rest)

__all__ = [
    "ALREADY", "DISLIKED", "GENRE", "Folder", "GenrePlan", "GenresWritten", "MULTI_VALUED",
    "NOT_READ_BACK", "REPLACED", "UNDECLARED", "UNREADABLE", "VERIFIED", "apply_genres", "folders", "held",
    "identity", "plan_genres", "said", "to_write", "waiting",
]
