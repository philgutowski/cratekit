"""What one run of the account mirror covers: the folders ``--folder`` named (U1246).

THE LIBRARY IS READ WHOLE AND THE REST IS LEFT OUT. A folder ties to its record
by rekordbox's node ids, which every folder has a say in, so the reading keeps
the folders not named under ``left`` and everything asked of the account, and
everything recorded, is over ``folders`` alone. The next run over every folder
plans those left out as if this one had not been.

WHAT NEEDS A FOLDER LEFT OUT TO BE TOLD IS NOT DONE. Where a person put a track
taken off a genre playlist is told by reading every genre folder, so with one left
out each such edit is held as the account has it, its snapshot's word kept
(:func:`decided`). A track the library moved to a folder left out stays where the
account lists it, or it would be on neither, and so does one in no genre folder the
run covers; an INBOX playlist holding one is not removed (:func:`_moves`). Each is
named on its folder's step. And each track the run moved is remembered, since an edit
of it on a genre folder left out was not read: the next run that reads them all holds
it, neither taken nor undone (:func:`_maybe_before`).

A RELEASE THE SERVICE MAY HAVE REPLACED is followed by a run that reads every folder
alone (U1242). Until then its old name stays in the snapshot of each named playlist it
left (:func:`holds`), and a refusal of it is not remembered (:func:`held_apart`).

A LIBRARY WRITTEN AFTER THE PLAN BEGAN is told by :func:`differs`, over what the
mirror copies, so a write that touches none of it is not said.

Reads and writes nothing: every function is over what the mirror read.

Layer: modules.
"""

from __future__ import annotations

import shlex
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

from cratekit.core.cause import Cause, refuse

#: The refusal of a ``--folder`` name the mirror copies nothing of.
UNKNOWN_REASON = "organize-folder-unknown"
#: The refusal of ``--folder`` beside any step but the mirror.
USAGE_REASON = "organize-folder-usage"

#: The refusals no step stands for: the run ends with nothing asked.
REFUSES_THE_RUN = frozenset({UNKNOWN_REASON, "decision-stale"})

#: The fact, and the warning's code, of a library written since the plan began.
CHANGED_FACT = "library written since this plan began"
CHANGED = "organize-library-changed"

_ORIGIN = ("organize", "mirror_scope")

_EDIT_HELD = (
    "another genre folder is left out of this run, so where else it was put is not known, and it "
    "stays as the account has it until every folder is mirrored"
)

_MOVED_UNREAD = (
    ", but a run over named folders left it where rekordbox has it at {at} without reading "
    "this, so which came later is not known and neither is taken; move it in rekordbox to where "
    "you want it or, if it is there already, undo it on the account"
)


@dataclass(frozen=True, slots=True)
class Scope:
    """What a run that leaves folders out holds as the account has it."""

    #: By named folder, each account track that left it and stays: to the playlists left
    #: out it moved to that do not list it yet, or to none when no genre folder named holds it.
    staying: Mapping[str, Mapping[str, tuple[str, ...]]] = field(default_factory=dict)
    #: Each account track a playlist left out still lists though its rekordbox one
    #: does not hold it, to those playlists.
    behind: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    #: Each account track, as its library row names it.
    said: Mapping[str, str] = field(default_factory=dict)


def names(asked: Iterable[str]) -> tuple[str, ...]:
    """The folder names ``--folder`` gave, stripped, each once, sorted."""
    return tuple(sorted({str(one).strip() for one in asked}))


def narrowed(library: Any, asked: Sequence[str]) -> Any:
    """The library holding only the folders named, the rest under ``left``; whole for none named.

    A name that is not mirrored refuses the run, naming those that are.
    """
    wanted = names(asked)
    if not wanted:
        return library
    known = {one.name for one in library.folders} | set(library.refused)
    called = {name.strip() for name in known}
    unknown = [one for one in wanted if one not in called]
    if unknown:
        why = [one for one in (library.favorites, library.inbox, library.wip) if one]
        raise refuse(
            UNKNOWN_REASON,
            f"no mirrored folder is named {', '.join(map(repr, unknown))}, so nothing was planned; "
            f"the mirrored folders are {', '.join(map(repr, sorted(known))) or 'none'}"
            + (f" ({'; '.join(why)})" if why else ""),
            steps=("give --folder one of those names, or leave it out to mirror every folder",),
            origin=_ORIGIN, detail={"unknown": unknown, "mirrored": sorted(known)},
        )

    def mine(name: str) -> bool:
        return name.strip() in wanted

    return replace(
        library,
        folders=tuple(one for one in library.folders if mine(one.name)),
        refused={name: cause for name, cause in library.refused.items() if mine(name)},
        favorites="", inbox="", wip="", named=wanted,
        left=tuple(one for one in library.folders if not mine(one.name)),
    )


def assert_answered_over(library: Any, asked: Sequence[str], run_id: str) -> None:
    """Refuse an answer continued over other folders than its gate showed, before the account is asked."""
    wanted = names(asked)
    if library.named == wanted:
        return

    def words(folders: Sequence[str]) -> str:
        return ", ".join(map(repr, folders)) or "every mirrored folder"

    raise refuse(
        "decision-stale",
        f"the answer on run {run_id} was given over a plan of {words(library.named)}, and this command "
        f"names {words(wanted)}, so nothing was planned or written",
        steps=(
            "continue the run with the folders its gate showed",
            "or start a new run without --run to plan the folders you want",
        ),
        origin=_ORIGIN, detail={"run_id": run_id, "shown": list(library.named), "asked": list(wanted)},
    )


def refused_before(recorded: Mapping[str, Any], library: Any, links: Mapping[str, tuple[str, str]]) -> set[str]:
    """Every track a mirrored add was refused, to ask about again (U1161).

    Never one a folder left out was refused too, or holds a row of: the answer clears
    the refusal on every playlist, and that folder's is the next full run's to ask.
    """

    def of(folders: Iterable[Any]) -> set[str]:
        return {one for held in folders for entry in held.playlists.values() for one in entry.refused}

    if not library.named:
        return of(recorded.values())
    mine = {folder.name for folder in library.folders}
    theirs = {
        links[row.content_id][0]
        for folder in library.left for source in folder.playlists for row in source.rows
        if row.content_id in links
    }
    return (
        of(one for name, one in recorded.items() if name in mine)
        - of(one for name, one in recorded.items() if name not in mine)
        - theirs
    )


def scope(
    library: Any, recorded: Mapping[str, Any], remote_of: Mapping[str, str], listings: Mapping[str, Any]
) -> Scope | None:
    """What this run holds since folders are left out, or ``None`` when none is.

    ``remote_of`` is each library row to its account track, a row of a folder left
    out by its recorded link alone, so nothing is asked for it.
    """
    if not library.left:
        return None
    staying, behind = _moves(library, recorded, remote_of, listings)
    said = {
        remote_of[row.content_id]: " - ".join(filter(None, (row.artist, row.title))) or "a track"
        for folder in (*library.left, *library.folders) for source in folder.playlists for row in source.rows
        if remote_of.get(row.content_id)
    }
    return Scope(staying, behind, said)


def _is_genre(folder: Any) -> bool:
    """Whether a folder files a track by its genre: Favorites, INBOX and WIP hold it beside that."""
    from cratekit.modules.outbound import mirror_edits as edits

    return folder.edits not in (edits.FAVORITES, edits.INBOX, edits.WIP)


def _base(mine: Any, listing: Any) -> frozenset[str]:
    """What the mirror last left on one recorded playlist, its own unanswered writes read in."""
    from cratekit.modules.outbound import mirror_edits as edits

    if listing is None:
        return mine.agreed or frozenset()
    if mine.agreed is None:
        return frozenset(listing.names)
    return edits.agreed_with(
        mine.agreed, mine.unconfirmed, listing.names, listing.added, removing=mine.removing, short=listing.short
    )


def _moves(
    library: Any, recorded: Mapping[str, Any], remote_of: Mapping[str, str], listings: Mapping[str, Any]
) -> tuple[dict[str, dict[str, tuple[str, ...]]], dict[str, tuple[str, ...]]]:
    """The tracks each named folder keeps on the account, and those a playlist left out still lists.

    EACH PLAYLIST A TRACK MOVED TO IS JUDGED BY ITS OWN SNAPSHOT, and each folder by its
    own rows: a batch, or a second genre, holding the track too says nothing of the move.
    """
    from cratekit.modules.outbound import mirror_edits as edits

    def tracks(source: Any) -> set[str]:
        return {remote_of[row.content_id] for row in source.rows if remote_of.get(row.content_id)}

    def all_of(folders: Iterable[Any]) -> set[str]:
        return {one for folder in folders for source in folder.playlists for one in tracks(source)}

    genres: dict[str, list[str]] = {}
    batches: dict[str, list[str]] = {}
    missing: set[tuple[str, str]] = set()
    still: dict[str, list[str]] = {}
    for folder in library.left:
        if folder.edits in (edits.FAVORITES, edits.WIP):
            continue
        to = genres if _is_genre(folder) else batches
        holds = {source.name: tracks(source) for source in folder.playlists}
        held = recorded.get(folder.name)
        on = {title: entry.agreed or frozenset() for title, entry in held.playlists.items()} if held else {}
        for title, wanted in sorted(holds.items()):
            for one in wanted:
                to.setdefault(one, []).append(title)
                if one not in on.get(title, ()):
                    missing.add((one, title))
        for title, listed in sorted(on.items()):
            for one in listed - holds.get(title, set()):
                still.setdefault(one, []).append(title)
    filed = all_of(filter(_is_genre, library.folders))
    partial = _genre_left(library)
    staying: dict[str, dict[str, tuple[str, ...]]] = {}
    for folder in library.folders:
        held = recorded.get(folder.name)
        if held is None or folder.edits in (edits.FAVORITES, edits.WIP):
            continue
        by_genre = _is_genre(folder)
        left = {one for mine in held.playlists.values() for one in _base(mine, listings.get(mine.remote_id))}
        for one in left - all_of((folder,)):
            if not by_genre and one in filed:
                continue
            to = genres.get(one) or (batches.get(one, []) if by_genre else [])
            waits = tuple(title for title in to if (one, title) in missing)
            # IN NO GENRE FOLDER THIS RUN COVERS, a person may have put it on one left out.
            if waits or (by_genre and partial and one not in genres and one not in filed):
                staying.setdefault(folder.name, {})[one] = waits
    return staying, {one: tuple(titles) for one, titles in still.items()}


def unheard(library: Any, recorded: Mapping[str, Any]) -> tuple[Any, ...]:
    """Each recorded playlist of a folder this run leaves out, as one the account said nothing of.

    So a release replaced on one is never certain here (U1242), and no snapshot or
    placement of a folder left out follows it.
    """
    if not library.named:
        return ()
    from cratekit.modules.outbound import mirror_edits as edits
    from cratekit.organize import mirror_swaps

    mine = {folder.name for folder in library.folders}
    return tuple(
        mirror_swaps.Heard(
            edits.Place(title, name, "", False, ""), entry.remote_id if entry is not None else "", None,
            ((entry.agreed if entry is not None else None) or frozenset()) | frozenset(held.placed.get(title, {})),
        )
        for name, held in sorted(recorded.items()) if name not in mine
        for title in sorted(held.playlists.keys() | held.placed.keys())
        for entry in (held.playlists.get(title),)
    )


def _moved_unread(
    recorded: Mapping[str, Any], names: Mapping[str, str]
) -> dict[str, tuple[str, frozenset[str]]]:
    """Each track a run that left a genre folder out moved, to when and to its folder's playlists."""
    found: dict[str, tuple[str, frozenset[str]]] = {}
    for held in recorded.values():
        for track, at in held.partial.items():
            was, titles = found.get(names.get(track, track), ("", frozenset()))
            found[names.get(track, track)] = (max(was, at), titles | held.playlists.keys())
    return found


def _maybe_before(decision: Any, moved: Mapping[str, tuple[str, frozenset[str]]], read: Sequence[Any]) -> str:
    """When a run over named folders moved a track whose edit it may not have read, or ``""``.

    LATER FOR CERTAIN IS DECIDED AS EVER: an edit off a playlist of the folder that run
    wrote, or one the account dates after it; and where rekordbox's place would stand, a
    place given it there since, no other telling which side came last.
    """
    from cratekit.modules.outbound import mirror_edits as edits

    at, titles = moved.get(decision.track, ("", frozenset()))
    ran = edits.moment(at)
    if ran is None:
        return ""

    def since(on: set[str], dates: str) -> bool:
        times = [edits.moment(getattr(one, dates).get(decision.track, "")) for one in read if one.place.title in on]
        return any(one is not None and one > ran for one in times)

    if decision.outcome == edits.REKORDBOX:
        return "" if since(set(decision.rekordbox) - set(decision.was), "rekordbox_added") else at
    if titles & (set(decision.was) - set(decision.account)):
        return ""
    new = set(decision.account) - set(decision.was)
    return "" if since(new, "account_added") else at


def _genre_left(library: Any) -> bool:
    """Whether a genre folder is left out, so an edit across the genre tree is not read whole."""
    from cratekit.modules.outbound import mirror_edits as edits

    return any(folder.edits == edits.GENRE for folder in library.left)


def settled_since(found: Any, recorded: Mapping[str, Any], read: Iterable[Any], library: Any) -> set[str]:
    """Each track such a run moved that no edit waits on, once every genre playlist was read.

    ONE LISTED SHORT WAS READ: some always are. Nor is one settled while a snapshot and
    rekordbox differ on it, as after a gate nobody answered or where the snapshot keeps a
    release that may be replaced (:func:`holds`).
    """
    from cratekit.modules.outbound import mirror_edits as edits

    if _genre_left(library) or any(one.place.tree == edits.GENRE and one.silent for one in read):
        return set()
    waiting = {one.track for one in found.decisions if one.outcome == edits.HELD and one.tree == edits.GENRE}
    waiting |= {track for one in read if one.place.tree == edits.GENRE for track in one.base ^ one.rekordbox}
    return {one for held in recorded.values() for one in held.partial} - waiting


def decided(
    found: Any, library: Any, recorded: Mapping[str, Any], read: Sequence[Any], names: Mapping[str, str]
) -> Any:
    """The edit rule's answer with every edit a folder left out has a say in held, and none queued it knows.

    And, on a run that reads every genre folder, each edit an earlier run may have left
    unread when it moved the track: which came later is not known, so neither is taken.
    ``read`` is each playlist as the rule read it, ``names`` each release replaced.
    """
    from cratekit.modules.outbound import mirror_edits as edits

    partial = _genre_left(library)
    moved = {} if partial else _moved_unread(recorded, names)
    if not library.left and not moved:
        return found
    known = held_apart(library, recorded)

    def held(decision: Any, why: str) -> Any:
        return replace(decision, outcome=edits.HELD, why=f"{decision.why}{why}", settle=(), acquire=False)

    def one_of(decision: Any) -> Any:
        if partial and decision.tree == edits.GENRE:
            return held(decision, f"; {_EDIT_HELD}")
        if decision.tree == edits.GENRE and (
            decision.outcome in edits.CARRIED or decision.outcome == edits.REKORDBOX
        ):
            if at := _maybe_before(decision, moved, read):
                return held(decision, _MOVED_UNREAD.format(at=at))
        return replace(decision, acquire=decision.acquire and decision.track not in known)

    ruled = tuple(map(one_of, found.decisions))
    return replace(found, decisions=ruled, holds=edits.holds_of(read, ruled))


def holds(
    said: Scope | None, folder: Any, found: Mapping[str, Any] | None, waiting: Mapping[str, frozenset[str]]
) -> Mapping[str, Any] | None:
    """One named folder's holds by title, with what this run holds since folders are left out.

    ``waiting`` is each playlist's releases that may have been replaced there
    (:func:`mirror_swaps.waiting`), whose snapshot keeps them: let go, the next full run
    would read the new one as a person's.
    """
    from cratekit.modules.outbound import mirror_edits as edits

    if said is None:
        return found
    keep = frozenset(said.staying.get(folder.name, ()))
    held = dict(found or {})
    for source in folder.playlists:
        stay = waiting.get(source.name, frozenset())
        if keep or stay:
            was = held.get(source.name, edits.Hold())
            held[source.name] = replace(was, keep=was.keep | keep, stay=was.stay | stay)
    return held or found


def planned(
    said: Scope | None, plan: Any, recorded: Any, listings: Mapping[str, Any]
) -> tuple[Any, tuple[str, ...]]:
    """One folder's plan with no playlist removed that holds a track staying, and each track that moved, named."""
    if said is None:
        return plan, ()
    lines: list[str] = []
    staying = said.staying.get(plan.name, {})

    def stays(tracks: Iterable[str], title: str) -> list[str]:
        moved = sorted(set(tracks) & set(staying), key=lambda one: (said.said.get(one, ""), one))
        lines.extend(
            f"{said.said.get(one, one)} stays on {title!r} on the account, since "
            + (
                f"it moved to {', '.join(map(repr, staying[one]))}, which this run leaves out"
                if staying[one]
                else "no genre folder this run covers holds it, and those left out are not read"
            )
            for one in moved
        )
        return moved

    for step in plan.playlists:
        stays((one for one in step.held if one in step.hold.keep), step.name)
        lines.extend(
            f"{said.said.get(one, one)} is added to {step.name!r} and is still on "
            f"{', '.join(map(repr, said.behind[one]))} on the account, which this run leaves out"
            for one in step.add if one in said.behind
        )
    retire, left = [], list(plan.left)
    for title, remote_id in plan.retire:
        listing = listings.get(remote_id)
        entry = recorded.playlists.get(title) if recorded is not None else None
        on = set(listing.names if listing is not None else ()) | set((entry.agreed if entry else None) or ())
        moved = stays(on, title)
        if moved:
            left.append(
                f"{title} ({remote_id}): {len(moved)} track(s) of it moved to a folder this run "
                f"leaves out, so it is left on the account until that folder is mirrored"
            )
        else:
            retire.append((title, remote_id))
    return replace(plan, retire=tuple(retire), left=tuple(left)), tuple(lines)


def _copied(folder: Any) -> dict[tuple[str, str], frozenset[tuple[str, str]]]:
    """What the mirror copies of one folder: each playlist's rows, in no order, by row and code."""
    return {
        (source.name, source.node_id): frozenset((row.content_id, row.isrc) for row in source.rows)
        for source in folder.playlists
    }


def differs(then: Any, now: Any) -> tuple[str, ...]:
    """Each folder of the plan whose tracks or playlists the library holds otherwise now, by name."""

    def held(library: Any) -> dict[str, Any]:
        found: dict[str, Any] = {folder.name: _copied(folder) for folder in library.folders}
        found.update((name, "refused") for name in library.refused)
        return {name: one for name, one in found.items() if not then.named or name.strip() in then.named}

    was, is_now = held(then), held(now)
    return tuple(sorted(name for name in was.keys() | is_now.keys() if was.get(name) != is_now.get(name)))


def changed(folders: Collection[str], command: Sequence[str], *, answered: bool = False) -> str:
    """What a gate, or an answer, says of a library written since its plan began; ``""`` for none."""
    if not folders:
        return ""
    again = shlex.join(command)
    return (
        f"rekordbox holds {', '.join(sorted(folders))} differently now than when this plan was made. "
        + (
            f"The answer stands for what its gate showed; plan what changed since with: {again}"
            if answered
            else f"An answer applies what is shown here; plan it again in place with: {again}"
        )
    )


def unread(cause: Cause) -> str:
    """What is said when the library could not be read again: unread is not unchanged."""
    return f"whether rekordbox was written since this plan began could not be read: {cause.message}"


def moved_alone(
    library: Any, planned: Any, replaced: frozenset[str], *, unwritten: bool = False
) -> tuple[str, ...]:
    """The tracks a folder's plan moves in its snapshot, when another genre folder is left out.

    Put on, taken off, or found changed on both sides, which writes nothing. ``unwritten``
    asks of the playlists with nothing to write alone, whose snapshot follows at the plan.
    With every genre folder read, only one of ``replaced``, the releases a snapshot keeps
    (:func:`holds`): against its old place an edit made after this run reads as undated.
    """
    from cratekit.modules.outbound import mirror_edits as edits

    mine = next((one for one in library.folders if one.name == planned.name), None)
    if mine is None or mine.edits != edits.GENRE:
        return ()
    moved = {
        track for one in planned.playlists if not (unwritten and one.writes)
        for track in (
            *one.add, *one.remove,
            *((one.agreed ^ one.held) - one.hold.tracks - one.unlisted() if one.agreed is not None else ()),
        )
    }
    return tuple(sorted(moved if _genre_left(library) else moved & replaced))


def held_apart(library: Any, recorded: Mapping[str, Any]) -> frozenset[str]:
    """Every track the snapshot of a playlist left out holds.

    A REFUSAL OF ONE IS NOT REMEMBERED: the service may have replaced it there, which the
    next full run follows, and a refusal remembered would drop its link first (U1161).
    """
    return frozenset(
        one for folder in library.left if folder.name in recorded
        for entry in recorded[folder.name].playlists.values() for one in entry.agreed or ()
    )


__all__ = [
    "CHANGED", "CHANGED_FACT", "REFUSES_THE_RUN", "UNKNOWN_REASON", "USAGE_REASON", "Scope",
    "assert_answered_over", "changed", "decided", "differs", "held_apart", "holds", "moved_alone", "names", "narrowed",
    "planned", "refused_before", "scope", "settled_since", "unheard", "unread",
]
