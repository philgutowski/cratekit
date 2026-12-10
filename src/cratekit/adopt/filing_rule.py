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

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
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


def pairs_of_places(
    declared: taxonomy.Taxonomy, places: Iterable[plan_engine.Predicted]
) -> tuple[dict[tuple[str, str], int], frozenset[str]]:
    """The display pairs a landing's predicted places file into, each with its count, and the buckets.

    By :func:`cratekit.write.routing_pass.destination`, as
    :func:`cratekit.adopt.apply_cli.membership_locations` names them; a place
    filed nowhere files nothing, and a sub the taxonomy no longer declares is
    left out, as the writer's mapping leaves it.
    """
    pairs: dict[tuple[str, str], int] = {}
    buckets: set[str] = set()
    for place in places:
        if place.disposition is not Disposition.ROUTE:
            continue
        buckets.add(place.bucket)
        for sub in (place.sub, place.vocal_sub):
            if not sub:
                continue
            try:
                pair = destination(declared, place.bucket, sub)
            except KeyError:
                continue
            pairs[pair] = pairs.get(pair, 0) + 1
    return pairs, frozenset(buckets)


def read(
    cfg: config.Config,
    db: Any,
    declared: taxonomy.Taxonomy,
    *,
    pairs: Mapping[tuple[str, str], int],
    buckets: Iterable[str],
    source_fills: bool = False,
) -> Reading:
    """What filing into ``pairs`` writes, read on ``db``: the adds, the gaps, and what is unknown.

    ``pairs`` maps each display pair to the memberships filed there;
    ``buckets`` names the genre folders those are in. ``source_fills`` says
    the run fills the favourites' source before the filing, as a landing's
    hearts do, so a source empty now does not mean the additive half skips.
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
        return Reading(adds=sum(pairs.values()))
    playlists = _found(db, root_id, pairs)
    into, made, others, unread = _genre_into(cfg, db, declared, registry, frozenset(buckets),
                                              source_fills=source_fills)
    return Reading(
        adds=sum(pairs.values()) + made + others,
        gaps=numbers.held_moves(db, (*playlists, *into)),
        unread=unread,
    )


def _found(db: Any, root_id: str, pairs: Iterable[tuple[str, str]]) -> tuple[str, ...]:
    """Every playlist the writer's find could answer for each pair, under the root, removed or not."""
    root = str(root_id)
    found: list[str] = []
    for folder_display, sub_display in sorted(set(pairs)):
        folders = {
            str(row.ID)
            for row in db.get_playlist(Name=folder_display)
            if rb_writer.is_folder(row) and str(getattr(row, "ParentID", "")) == root
        }
        if not folders:
            continue
        found.extend(
            str(row.ID)
            for row in db.get_playlist(Name=sub_display)
            if not rb_writer.is_folder(row) and str(getattr(row, "ParentID", "")) in folders
        )
    return tuple(dict.fromkeys(found))


def _genre_into(
    cfg: config.Config,
    db: Any,
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    buckets: frozenset[str],
    *,
    source_fills: bool,
) -> tuple[tuple[str, ...], int, int, tuple[str, ...]]:
    """The genre Favorites the additive half may add to, how many it makes, the others it adds, and what is unknown."""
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
    into: list[str] = []
    made = others = 0
    for folder in planned.folders:
        lacking = len(folder.adds)
        others += lacking
        if not (lacking or folder.bucket in buckets):
            continue
        if folder.playlist_id:
            into.append(folder.playlist_id)
        else:
            made += 1
    return tuple(into), made, others, ()
