"""What adoption's filing writes, read for the rehearsal rule (U1096).

:func:`cratekit.adopt.apply_cli.file_plan` writes in two commits of its own:
the tree memberships (:func:`cratekit.write.trees.write_tree_membership`),
then the genre Favorites' additive half
(:func:`cratekit.write.genre_favorites.refresh_additive`). It removes nothing.
Each membership it adds is an add, and each folder or playlist it makes is
appended, renumbering no sibling; so what it changes of what the library
held is what the guarded commit's closing up of a playlist's gaps moves of
the memberships already there (R-2585). This reads those on the handle a
plan is made on, for a landing's filing and for ``crate adopt apply`` alike.

A WIDER NET COUNTS MORE, NEVER LESS. Every playlist the writer's own find
(``ensure_folder``, then ``ensure_playlist``, under the tree's root) could
answer for a display pair, removed or not; and every genre Favorites already
there in a folder the filing files into, or in one that lacks a favourite
now, which the additive half always adds too. A genre half that cannot be
planned before the run and can still write is a change in words, never read
as nothing.

A ROOT THAT CANNOT BE ANCHORED READS AS NO WRITE: both writers anchor it
first, by the same :func:`cratekit.core.tree_registry.anchored_root`, and
refuse before they write, the membership writer by raising and the additive
half by skipping.

Layer: modules.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

from cratekit.adopt import plan as plan_engine
from cratekit.adopt.scan import Disposition
from cratekit.core import config, rb_writer, taxonomy, tree_registry
from cratekit.core.cause import CratekitError
from cratekit.intake import rehearsal_rule
from cratekit.write import genre_favorites, numbers
from cratekit.write.routing_pass import destination

#: One gap a commit closes: ``(playlist id, membership id, place now, place after)``.
Gap = tuple[str, str, int, int]


@dataclass(frozen=True, slots=True)
class Reading:
    """What a filing writes, as the rule reads it: its adds, the gaps it closes, what is unknown."""

    adds: int = 0
    #: Each held membership the filing's commits would move, sorted.
    gaps: tuple[Gap, ...] = ()
    #: Each part of the filing that could not be read before it runs, in words.
    unread: tuple[str, ...] = ()

    def changed(self) -> tuple[str, ...]:
        """Each change in words: every gap, then every part not read."""
        from cratekit.intake import land_native  # noqa: PLC0415 - the landing's own words

        return (*land_native.gap_changes(self.gaps), *self.unread)

    def classified(self) -> rehearsal_rule.Classified:
        changed = self.changed()
        return rehearsal_rule.Classified(adds=self.adds, changes=len(changed), changed=changed)


#: The reading of a filing that writes nothing.
NOTHING = Reading()


#: Each display pair a filing files into, with the content row of each membership
#: it asks for there: a row id, or None for a row made by the same run.
Pairs = Mapping[tuple[str, str], Sequence[str | None]]


def pairs_of_places(
    declared: taxonomy.Taxonomy, places: Iterable[plan_engine.Predicted]
) -> dict[tuple[str, str], list[str | None]]:
    """The display pairs a landing's predicted places file into, one new row each.

    By :func:`cratekit.write.routing_pass.destination`, as
    :func:`cratekit.adopt.apply_cli.membership_locations` names them; a place
    filed nowhere files nothing, and a sub the taxonomy no longer declares is
    left out, as the writer's mapping leaves it.
    """
    pairs: dict[tuple[str, str], list[str | None]] = {}
    for place in places:
        if place.disposition is not Disposition.ROUTE:
            continue
        for sub in (place.sub, place.vocal_sub):
            if not sub:
                continue
            try:
                pair = destination(declared, place.bucket, sub)
            except KeyError:
                continue
            pairs.setdefault(pair, []).append(None)
    return pairs


def read(
    cfg: config.Config,
    db: Any,
    declared: taxonomy.Taxonomy,
    *,
    pairs: Pairs,
    filed: Mapping[str, Iterable[str | None]] = MappingProxyType({}),
    hearted: Iterable[str] = (),
    source_fills: bool = False,
) -> Reading:
    """What filing into ``pairs`` writes, read on ``db``: the adds, the gaps, and what is unknown.

    A membership is an add only when the writer will insert it: a row made by
    the run, or one not live in every playlist the writer's find could answer
    for its pair. Only a playlist an add goes into is closed up, so only its
    gaps are read. ``filed`` names, by genre folder, each row the filing files
    there: a row id, or None for a new row the run makes a favourite;
    ``hearted`` the rows already held the run makes favourites, and
    ``source_fills`` says it does, so a source empty now does not mean the
    additive half skips.
    """
    if not pairs:
        return NOTHING
    try:
        known = {str(row.ID) for row in db.get_playlist()}
        registry = tree_registry.read(cfg)
        root_id = tree_registry.anchored_root(
            declared.tree.id, registry, root_exists=lambda one: one in known
        )
    except CratekitError:
        # BOTH WRITERS REFUSE THIS ROOT BEFORE THEY WRITE (the module docstring).
        return Reading(adds=sum(len(rows) for rows in pairs.values()))
    adds, playlists = _inserted(db, root_id, pairs)
    into, made, others, unread = _genre_into(
        cfg, db, declared, registry, filed, frozenset(hearted), source_fills=source_fills,
    )
    return Reading(
        adds=adds + made + others,
        gaps=numbers.held_moves(db, (*playlists, *into)),
        unread=unread,
    )


def _inserted(db: Any, root_id: str, pairs: Pairs) -> tuple[int, tuple[str, ...]]:
    """How many memberships the writer inserts, and every playlist one could go into."""
    root = str(root_id)
    members: dict[str, frozenset[str]] = {}

    def live(playlist: str) -> frozenset[str]:
        if playlist not in members:
            members[playlist] = frozenset(
                str(song.ContentID)
                for song in db.get_playlist_songs(PlaylistID=playlist)
                if not rb_writer.membership_removed(song)
            )
        return members[playlist]

    adds = 0
    into: list[str] = []
    for (folder_display, sub_display), rows in sorted(pairs.items()):
        found = _found(db, root, folder_display, sub_display)
        new = [
            one for one in rows
            if one is None or not found or not all(str(one) in live(pl) for pl in found)
        ]
        adds += len(new)
        if new:
            into.extend(found)
    return adds, tuple(dict.fromkeys(into))


def _found(db: Any, root: str, folder_display: str, sub_display: str) -> list[str]:
    """Every playlist the writer's find could answer for one pair, under the root, removed or not."""
    folders = {
        str(row.ID)
        for row in db.get_playlist(Name=folder_display)
        if rb_writer.is_folder(row) and str(getattr(row, "ParentID", "")) == root
    }
    if not folders:
        return []
    return [
        str(row.ID)
        for row in db.get_playlist(Name=sub_display)
        if not rb_writer.is_folder(row) and str(getattr(row, "ParentID", "")) in folders
    ]


def _genre_into(
    cfg: config.Config,
    db: Any,
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    filed: Mapping[str, Iterable[str | None]],
    hearted: frozenset[str],
    *,
    source_fills: bool,
) -> tuple[tuple[str, ...], int, int, tuple[str, ...]]:
    """The genre Favorites the additive half adds to, how many it makes, its adds, and what is unknown.

    The half adds to a folder's Favorites only where the folder's members
    that are favourites grow past what it holds: a favourite missing now, a
    row already held the run makes a favourite (an owned heart), and a row the
    filing files there that is a favourite or that the run makes one.
    """
    if genre_favorites.favorites_class(declared) is None:
        return (), 0, 0, ()
    try:
        planned = genre_favorites.plan_refresh(cfg, db, declared, registry)
    except CratekitError as exc:
        if exc.cause.reason == genre_favorites.SOURCE_MISSING and not source_fills:
            # NOTHING FILLS AN EMPTY SOURCE BEFORE THE HALF RUNS, so it skips on the same refusal.
            return (), 0, 0, ()
        return (), 0, 0, (
            f"the genre Favorites the filing adds to could not be planned before it runs "
            f"({exc.cause.message}), so what they write is not known",
        )
    favourites = genre_favorites.live_members(db, planned.source_id) | hearted
    into: list[str] = []
    made = adds = 0
    for folder in planned.folders:
        present = frozenset(folder.present)
        rows = tuple(filed.get(folder.bucket, ()))
        gained = (
            set(folder.adds)
            | ((hearted & frozenset(folder.members)) - present)
            | {one for one in rows if one is not None and one in favourites and one not in present}
        )
        joining = len(gained) + sum(1 for one in rows if one is None)
        if not joining:
            continue
        adds += joining
        if folder.playlist_id:
            into.append(folder.playlist_id)
        else:
            made += 1
    return tuple(into), made, adds, ()
