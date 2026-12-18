"""Liked and Disliked: two playlists of Cratekit's own that mirror the standing answers (U1003).

A row is in Liked while its standing swipe is a like and ``swipe.like`` says
``playlist``, and in Disliked while its standing swipe is a marked dislike: one
this pass marks, or one a pass before settled ``kept`` with the marked reason.
When the standing answer changes, the row leaves. A track is never in both,
since a row has one standing swipe. Only a live row that is still the track the
phone was shown joins; a row leaving the collection on this pass is left to the
removal, which takes its memberships with it.

THE PLAYLISTS ARE FOUND BY ID, NEVER BY NAME: Cratekit makes each the first time
it has a row to hold, at the playlist root, and records its id in the answers
store, so a person may rename either. A recorded playlist no longer live, when
it has rows to hold, refuses by name, and ``swipe apply --remake-missing``
makes it again and records the new one; two live ones recorded for one role
refuse always, since either could be the one a person made.

NEITHER PROTECTS A TRACK: the planner counts both as Cratekit's own.

The write is the genre Favorites' shape: the additions, the playlists made
among them, in one guarded commit, then the removals in a second that admits
the membership table alone, each behind the session gates and recorded, then
read back. The plan digests the target and the members, so a moved membership
moves the digest.

Layer: modules.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from cratekit.core import analysis_store, config, rb_writer, session
from cratekit.core.cause import refuse
from cratekit.favorites import spine
from cratekit.swipe import answers, plan, rules
from cratekit.write import genre_favorites, trees

_ORIGIN = ("swipe", "marks")

#: The two roles, and the name each playlist is made under.
LIKED = "liked"
DISLIKED = "disliked"
ROLES = (LIKED, DISLIKED)
NAMES = {LIKED: "Liked", DISLIKED: "Disliked"}

#: The workflow the memberships' session record names, and its change key.
WORKFLOW = "swipe-apply-marks"
CHANGE_KEY = "swipe-playlists"

#: The refusals this module owns.
MISSING = "swipe-playlist-missing"
DOUBLED = "swipe-playlist-doubled"


@dataclass(frozen=True, slots=True)
class Mirror:
    """One playlist: its id, empty when this pass makes it, the rows it should hold and holds."""

    role: str
    playlist_id: str
    target: tuple[str, ...]
    members: tuple[str, ...]

    @property
    def adds(self) -> tuple[str, ...]:
        return tuple(sorted(set(self.target) - set(self.members)))

    @property
    def removes(self) -> tuple[str, ...]:
        return tuple(sorted(set(self.members) - set(self.target)))

    def identity(self) -> dict[str, Any]:
        return {
            "role": self.role, "playlist": self.playlist_id,
            "target": list(self.target), "members": list(self.members),
        }


@dataclass(frozen=True, slots=True)
class MarkPlan:
    """Both playlists, planned."""

    mirrors: tuple[Mirror, ...] = ()

    @property
    def writes(self) -> bool:
        return any(one.adds or one.removes for one in self.mirrors)

    def mirror(self, role: str) -> Mirror | None:
        return next((one for one in self.mirrors if one.role == role), None)


def identity(planned: MarkPlan) -> list[dict[str, Any]]:
    """What the digest covers: each playlist, what it should hold and what it holds."""
    return [one.identity() for one in planned.mirrors]


def marked_before(recorded: answers.Recorded) -> bool:
    """Whether a pass before settled this dislike as marked."""
    return (
        recorded.answer.kind is answers.Kind.DISLIKE
        and recorded.state is answers.State.KEPT
        and recorded.reason == plan.MARKED_WHY
    )


def standing_targets(
    history: Iterable[answers.Recorded], context: rules.Context, *, marking: Iterable[int] = ()
) -> dict[str, dict[str, answers.Answer]]:
    """Each role's rows by their standing swipe alone, with the answer each was shown as."""
    now_marked = set(marking)
    found: dict[str, dict[str, answers.Answer]] = {LIKED: {}, DISLIKED: {}}
    for content_id, held in answers.latest(history).items():
        swipe = held.swipe
        if swipe is None:
            continue
        kind = swipe.answer.kind
        if kind is answers.Kind.LIKE:
            if rules.does(kind, context.settings, context.cap(swipe.answer.phone)) == rules.LIKE_PLAYLIST:
                found[LIKED][content_id] = swipe.answer
        elif kind is answers.Kind.DISLIKE and (swipe.arrival in now_marked or marked_before(swipe)):
            found[DISLIKED][content_id] = swipe.answer
    return found


def _live(db: Any, content_id: str, shown: answers.Answer) -> bool:
    row = db.get_content(ID=content_id)
    return row is not None and not trees.soft_delete_marker(row) and plan._shown(shown, row)


#: The flag of ``swipe apply`` that makes a gone playlist again.
REMAKE_FLAG = "--remake-missing"


def _resolve(db: Any, role: str, recorded: Sequence[str], *, needed: bool, remake: bool = False) -> str:
    """The one live playlist recorded for the role, empty when none was ever recorded, or when
    the recorded one is gone and ``remake`` says to make it again."""
    live = []
    for playlist_id in recorded:
        row = db.get_playlist(ID=playlist_id)
        if row is not None and not rb_writer.node_removed(row) and not rb_writer.is_folder(row):
            live.append(playlist_id)
    name = NAMES[role]
    if len(live) > 1:
        raise refuse(
            DOUBLED,
            f"the answers store records {len(live)} live playlists Cratekit made as {name} "
            f"(rows {', '.join(live)}), so which one mirrors the answers cannot be told and "
            f"nothing was written",
            steps=(f"delete every {name} playlist but one in rekordbox, then run it again",),
            origin=_ORIGIN, detail={"role": role, "ids": live},
        )
    if recorded and not live and needed and not remake:
        raise refuse(
            MISSING,
            f"the {name} playlist Cratekit made (row {', '.join(recorded)}) is no longer in the "
            f"library (deleted, or taken back by a restore), and it has tracks to hold, so "
            f"nothing was written; it is found by its row and never by its name, so a playlist "
            f"made by hand does not take its place",
            steps=(
                f"run crate swipe apply {REMAKE_FLAG} to make {name} again with the tracks the "
                f"answers now give it",
            ),
            origin=_ORIGIN, detail={"role": role, "ids": list(recorded)},
        )
    return live[0] if live else ""


def recorded_playlists(cfg: config.Config) -> dict[str, tuple[str, ...]]:
    """Each role's playlists the answers store records Cratekit making, through a connection
    that cannot write, for a verb that must leave them alone (U1132, ``crate sync pair``).

    The rows :func:`plan_marks` resolves, read off the same table; no store file
    is none recorded. A store this build cannot read raises, as ``status.read`` does.
    """
    from cratekit.swipe import status, store

    path = store.store_path(cfg)
    if not path.exists():
        return {}
    conn = status._read_only(path)
    try:
        return store.recorded_playlists(conn)
    finally:
        conn.close()


def plan_marks(
    db: Any,
    *,
    history: Sequence[answers.Recorded],
    context: rules.Context,
    marking: Iterable[int] = (),
    leaving: Iterable[str] = (),
    remake: bool = False,
) -> MarkPlan:
    """Plan both playlists against the library as it is now. Reads, writes nothing.

    ``marking`` is every dislike this pass marks, by arrival; ``leaving`` every row
    this pass takes out of the collection or finishes; ``remake`` makes a recorded
    playlist that is gone again rather than refusing.
    """
    gone = {str(one) for one in leaving}
    wanted = standing_targets(history, context, marking=marking)
    mirrors: list[Mirror] = []
    for role in ROLES:
        target = sorted(
            content_id for content_id, shown in wanted[role].items()
            if content_id not in gone and _live(db, content_id, shown)
        )
        recorded = tuple(context.playlists.get(role, ()))
        playlist_id = _resolve(db, role, recorded, needed=bool(target), remake=remake)
        members = (
            sorted(set(genre_favorites.live_members(db, playlist_id)) - gone) if playlist_id else []
        )
        if target or members or playlist_id:
            mirrors.append(Mirror(role, playlist_id, tuple(target), tuple(members)))
    return MarkPlan(tuple(mirrors))


@dataclass(frozen=True, slots=True)
class Marked:
    """What the write did: the playlists made, by role, and the memberships added and removed."""

    made: Mapping[str, str] = field(default_factory=dict)
    added: int = 0
    removed: int = 0


def _record_marks_commit(
    record: session.SessionRecord, cfg: config.Config, *, added: int, removed: int
) -> None:
    """Record one commit on the session, when it wrote anything."""
    if added <= 0 and removed <= 0:
        return
    session.record_commit(
        record,
        CHANGE_KEY,
        session.ChangeSummary((session.TreeChange(tree=CHANGE_KEY, created=added, updated=removed),)),
        cfg,
    )


def _playlist(db: Any, mirror: Mirror) -> Any:
    row = db.get_playlist(ID=mirror.playlist_id)
    if row is None or rb_writer.node_removed(row):
        raise refuse(
            "decision-stale",
            f"the {NAMES[mirror.role]} playlist (row {mirror.playlist_id}) is not live any "
            f"more, so nothing more was written",
            origin=_ORIGIN, detail={"role": mirror.role, "playlist": mirror.playlist_id},
        )
    return row


def _add(db: Any, planned: MarkPlan, created: dict[str, str], landed: Callable[[int], None]) -> int:
    """The additions, the playlists made among them in ``created``, in one commit; ``landed`` is
    told how many once the commit landed, even when it then raised."""
    added = 0
    with spine.witnessed(db, lambda: landed(added)):
        for mirror in planned.mirrors:
            if not mirror.adds:
                continue
            if mirror.playlist_id:
                playlist = _playlist(db, mirror)
            else:
                playlist = db.create_playlist(NAMES[mirror.role])
                created[mirror.role] = str(playlist.ID)
            added += len(rb_writer.add_memberships(db, playlist, mirror.adds))
        rb_writer.commit_guarded(db)
    return added


def _remove(db: Any, planned: MarkPlan, landed: Callable[[int], None]) -> int:
    """The removals, behind the additions, in a commit of their own."""
    removed = 0
    with spine.witnessed(db, lambda: landed(removed)):
        for mirror in planned.mirrors:
            if mirror.removes:
                removed += len(rb_writer.remove_memberships(db, _playlist(db, mirror), mirror.removes))
        # THE MEMBERSHIP TABLE ALONE, never the whole removable set.
        rb_writer.commit_guarded(db, removals=(rb_writer.MEMBERSHIP_TABLE,))
    return removed


def apply_marks(
    cfg: config.Config, db: Any, planned: MarkPlan, *, made: Callable[[str, str], None] | None = None
) -> Marked:
    """Write the plan behind the session gates, then read every playlist back.

    ``made`` is told each playlist made, once its commit landed, so the live pass
    records its id; the rehearsal passes none. A playlist that does not read back
    as its target refuses by name.
    """
    if not planned.writes:
        return Marked()
    with session.assert_gates(
        cfg, workflow=WORKFLOW, analysis_roots=analysis_store.watch_roots(cfg), keep=session.Keep.RECORD
    ) as gates:
        # The record is what makes the capture an undo (R-375).
        record, _capture = trees.attached_capture(gates, cfg, db)
        created: dict[str, str] = {}

        def added_landed(count: int) -> None:
            # Each playlist made is told before the commit is recorded, so its id is kept.
            for role, playlist_id in created.items():
                if made is not None:
                    made(role, playlist_id)
            _record_marks_commit(record, cfg, added=count, removed=0)

        def removed_landed(count: int) -> None:
            _record_marks_commit(record, cfg, added=0, removed=count)

        added = _add(db, planned, created, added_landed)
        removed = (
            _remove(db, planned, removed_landed) if any(one.removes for one in planned.mirrors) else 0
        )
    wrong = []
    for mirror in planned.mirrors:
        playlist_id = mirror.playlist_id or created.get(mirror.role, "")
        held = set(genre_favorites.live_members(db, playlist_id)) if playlist_id else set()
        if held & set(mirror.removes) or set(mirror.target) - held:
            wrong.append(NAMES[mirror.role])
    if wrong:
        raise refuse(
            "session-committed-unverified",
            f"{' and '.join(wrong)} were committed and do not read back as planned, so the "
            f"answers they mirror still wait",
            origin=_ORIGIN, detail={"playlists": wrong},
        )
    return Marked(made=created, added=added, removed=removed)


__all__ = [
    "CHANGE_KEY", "DISLIKED", "DOUBLED", "LIKED", "MISSING", "MarkPlan", "Marked", "Mirror",
    "NAMES", "ROLES", "WORKFLOW", "apply_marks", "identity", "marked_before", "plan_marks",
    "recorded_playlists", "standing_targets",
]
