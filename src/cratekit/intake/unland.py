"""``crate intake unland``: rows a landing added by false match, out of the collection and into the Trash (U1156).

A landing that matched the wrong file adds a row nobody wanted. Phillip names
such rows, one rekordbox content id a line of a rows file, and this verb takes
them out of the collection and moves their files to the volume's Trash, so a
false match is undone without a rekordbox sitting.

EACH NAMED ROW IS ANSWERED against a read only copy, the first answer that holds:

* ``no effect, already removed``: the row is marked removed, or gone and named
  by a recorded removal or a landing's record of THIS database, so a run again
  after the write plans nothing;
* ``refused, the library holds no such row``: gone and named by no record, so
  a mistyped id is said, never read as a removal;
* ``refused, no Cratekit landing added it``: no native landing's record of THIS
  database (``collection_landed``, R-1037) names the row under the UUID it
  holds now. An id alone is no proof, since a later import can draw it again,
  so a row a person imported by hand, or one a landing before R-1037 made,
  refuses;
* ``refused, in a playlist of yours``: a live membership in a playlist under one
  of the keep folders, ``library.keep_folders``, naming each playlist, by the
  test ``sync removed`` and ``swipe apply`` share (U1059). A keep folder that
  cannot be named refuses the whole plan;
* ``refused, named by a table rekordbox's removal was never measured on``;
* ``offered``, shown with its title, artist, file and the landing that added it.

ONE REFUSED ROW REFUSES THE WHOLE PLAN, each refused row named with why, so a
mistaken list removes nothing.

THE WRITE IS ``swipe apply``'s removal half, and nothing in swipe changes:
the rows leave through ``sync removed``'s guarded commit
(:func:`cratekit.sync.removed.commit_removal`), its session record naming each
row with the landing that added it, so links and My Tags go as rekordbox's own
Remove from Collection takes them; then each row's file goes to its volume's
Trash and its version is tombstoned through the deletion pass's own plan and
checks (:func:`cratekit.deletion.run.finish_removed`). A file the move refuses
stays where it is and is said, and ``delete review`` offers it as it offers any
removed row's. NOTHING IS UNLINKED, and nothing writes a tempo, a BPM or a grid.

THE REHEARSAL (:func:`rehearse`) plans again on a scratch area's copy of the
database, refuses unless that plan equals the live one, applies the removal
there with the library state redirected and checks the copy's integrity; the
live database is witnessed untouched before and after. The write handle plans
again and refuses ``decision-stale`` on any change.

Layer: modules. The verb hands :func:`plan_unland` a read only copy and
:func:`apply` a handle opened to write.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from cratekit.cli.output import digest_of
from cratekit.core import config, rb_writer, session, taxonomy, tree_registry
from cratekit.core.cause import CratekitError, refuse
from cratekit.intake import file_steps, native, rehearsal
from cratekit.sync import removed
from cratekit.write import trees

_ORIGIN = ("intake", "unland")

#: The workflow the removal's session record names.
WORKFLOW = "intake-unland"

#: Who the deletion pass's records and the tombstones name.
ACTOR = "intake-unland"

#: The answers a named row can get.
OFFERED = removed.OFFERED
NO_EFFECT = "no effect"
REFUSED = "refused"

#: Why each answer holds.
ALREADY_REMOVED = "already removed"
NOT_LANDED = "no Cratekit landing added it"
NOT_HELD = "the library holds no such row, and no removal or landing of it is recorded"
IN_YOURS = removed.IN_YOURS
UNMEASURED = removed.UNMEASURED

#: The guarded writer's ``RECORDED_REMOVALS_KEY``, as ``swipe.apply`` spells it.
RECORDED_REMOVALS_KEY = "collection_removed"

#: The refusal of a rows file that names nothing usable.
ROWS_INVALID = "unland-rows-invalid"
#: The refusal of a plan holding a row it may not remove.
ROW_REFUSED = "unland-row-refused"

#: A content id as rekordbox writes one: no sign, no leading zero, which would
#: name another row's digits.
_ROW_ID = re.compile(r"[1-9][0-9]*")


@dataclass(frozen=True, slots=True)
class Landing:
    """The landing whose record names a row: its session, when it started, its batch."""

    session_id: str
    started: str = ""
    batch: str = ""

    def said(self) -> str:
        """The landing as the screen names it."""
        return ", ".join(part for part in (self.batch, self.started, f"session {self.session_id}") if part)


@dataclass(frozen=True, slots=True)
class Named:
    """One row the rows file names, and its answer."""

    content_id: str
    answer: str = OFFERED
    why: str = ""
    title: str = ""
    artist: str = ""
    file: str = ""
    landing: Landing | None = None
    #: The playlists of yours, or the unmeasured tables, that refuse it.
    kept_by: tuple[str, ...] = ()

    def identity(self) -> dict[str, Any]:
        """What the digest covers of this row."""
        return {
            "content_id": self.content_id, "answer": self.answer, "why": self.why,
            "title": self.title, "artist": self.artist, "file": self.file,
            "landing": self.landing.session_id if self.landing is not None else "",
            "kept_by": list(self.kept_by),
        }


@dataclass(frozen=True, slots=True)
class UnlandPlan:
    """Every named row answered, the keep folders read, and one digest."""

    rows: tuple[Named, ...] = ()
    #: The keep folders the plan read, so a changed setting moves the digest.
    keep: tuple[str, ...] = ()
    #: The memberships removing the offered rows would renumber.
    renumbered: int = 0
    digest: str = ""

    @property
    def offered(self) -> tuple[Named, ...]:
        return tuple(one for one in self.rows if one.answer == OFFERED)

    @property
    def refused(self) -> tuple[Named, ...]:
        return tuple(one for one in self.rows if one.answer == REFUSED)


def identity(planned: UnlandPlan) -> dict[str, Any]:
    """What the digest covers: every row's answer, the keep folders and the renumbering."""
    return {
        "kind": WORKFLOW,
        "rows": [one.identity() for one in planned.rows],
        "keep": list(planned.keep),
        "renumbered": planned.renumbered,
    }


def _digested(planned: UnlandPlan) -> UnlandPlan:
    return UnlandPlan(
        rows=planned.rows, keep=planned.keep, renumbered=planned.renumbered,
        digest=digest_of(identity(planned)),
    )


def read_rows(path: Path) -> tuple[str, ...]:
    """The content ids a rows file names, in its order, each once. Or REFUSE.

    One rekordbox content id a line; a blank line and anything after ``#`` do
    not count. A line that is not a whole content id refuses the file, since a
    row the file meant and this read missed would be a row nobody checked.
    """
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise refuse(
            ROWS_INVALID, f"the rows file {path} could not be read ({exc}), so no row is named",
            origin=_ORIGIN, detail={"rows": str(path)},
        ) from exc
    found: list[str] = []
    bad: list[str] = []
    for number, line in enumerate(text.splitlines(), start=1):
        said = line.split("#", 1)[0].strip()
        if not said:
            continue
        if _ROW_ID.fullmatch(said) is None:
            bad.append(f"line {number}: {said!r}")
            continue
        found.append(said)
    if bad:
        raise refuse(
            ROWS_INVALID,
            f"the rows file {path} holds {len(bad)} line(s) that are not a rekordbox content id, "
            f"so nothing is planned: " + "; ".join(bad[:10]),
            origin=_ORIGIN, detail={"rows": str(path), "invalid": bad},
        )
    if not found:
        raise refuse(
            ROWS_INVALID, f"the rows file {path} names no row, one rekordbox content id a line",
            origin=_ORIGIN, detail={"rows": str(path)},
        )
    return tuple(dict.fromkeys(found))


def landings(
    records: Iterable[session.SessionRecord], *, database_identity: str
) -> dict[tuple[str, str], Landing]:
    """Every row a native landing of THIS database recorded making, by (content id, UUID).

    A record of another database, a row recorded with no UUID, or a record not
    shaped as a landing writes it, names nothing: skipped, never guessed at. Of
    two landings naming one row under one UUID, the later started is kept.
    """
    found: dict[tuple[str, str], Landing] = {}
    for record in records:
        landed = record.detail.get(native.LANDED_ROWS_KEY)
        if not isinstance(landed, Mapping):
            continue
        if str(landed.get("database_identity") or "") != str(database_identity):
            continue
        filed = record.detail.get(native.FILED_BATCH_KEY)
        batch = str(filed.get("batch") or "") if isinstance(filed, Mapping) else ""
        landing = Landing(session_id=record.session_id, started=str(record.started or ""), batch=batch)
        for entry in landed.get("rows") or ():
            if not isinstance(entry, Mapping):
                continue
            content_id = str(entry.get("content_id") or "")
            uuid = entry.get(native.LANDED_UUID_KEY)
            if not content_id or not isinstance(uuid, str) or not uuid:
                continue
            seen = found.get((content_id, uuid))
            if seen is None or seen.started <= landing.started:
                found[(content_id, uuid)] = landing
    return found


def recorded_gone(records: Iterable[session.SessionRecord], *, database_identity: str) -> frozenset[str]:
    """Every content id a recorded removal or a landing of THIS database names.

    A row gone and named here was held and taken; one gone and named nowhere
    was never this library's, and refuses as a mistyped id.
    """
    named: set[str] = set()
    for record in records:
        for key in (RECORDED_REMOVALS_KEY, native.LANDED_ROWS_KEY):
            held = record.detail.get(key)
            if not isinstance(held, Mapping):
                continue
            if str(held.get("database_identity") or "") != str(database_identity):
                continue
            for entry in held.get("rows") or ():
                if isinstance(entry, Mapping) and entry.get("content_id"):
                    named.add(str(entry["content_id"]))
    return frozenset(named)


def _database_identity(db: Any) -> str:
    from cratekit.deletion import library as deletion_library

    return deletion_library.database_identity(db)


def _text(row: Any, name: str) -> str:
    return str(getattr(row, name, "") or "")


def plan_unland(
    cfg: config.Config,
    db: Any,
    named: Sequence[str],
    *,
    records: Iterable[session.SessionRecord],
) -> UnlandPlan:
    """Answer every named row against the library as it is now. Reads, writes nothing."""
    records = tuple(records)
    identity_of = _database_identity(db)
    by_landing = landings(records, database_identity=identity_of)
    taken = recorded_gone(records, database_identity=identity_of)
    planned: list[Named] = []
    standing: list[Named] = []
    for content_id in named:
        row = db.get_content(ID=content_id)
        if row is None and content_id not in taken:
            planned.append(Named(content_id=content_id, answer=REFUSED, why=NOT_HELD))
            continue
        if row is None or trees.soft_delete_marker(row):
            planned.append(Named(content_id=content_id, answer=NO_EFFECT, why=ALREADY_REMOVED))
            continue
        uuid = _text(row, "UUID")
        one = Named(
            content_id=content_id, title=_text(row, "Title"), artist=_text(row, "ArtistName"),
            file=_text(row, "FolderPath"), landing=by_landing.get((content_id, uuid)) if uuid else None,
        )
        if one.landing is None:
            planned.append(_refused(one, NOT_LANDED))
            continue
        planned.append(one)
        standing.append(one)
    if standing:
        ids = [one.content_id for one in standing]
        keep = removed.keep_nodes(db, cfg.library.keep_folders)
        held = removed.memberships(db, ids)
        unmeasured = rb_writer.CollectionRemoval.held(db, ids)
        answered = {one.content_id: _answer(one, held.get(one.content_id, ()), keep, unmeasured) for one in standing}
        planned = [answered.get(one.content_id, one) if one.answer == OFFERED else one for one in planned]
    offered = [one.content_id for one in planned if one.answer == OFFERED]
    return _digested(
        UnlandPlan(
            rows=tuple(planned),
            keep=tuple(cfg.library.keep_folders),
            renumbered=len(rb_writer.CollectionRemoval.renumbering(db, offered)) if offered else 0,
        )
    )


def _refused(one: Named, why: str, kept_by: tuple[str, ...] = ()) -> Named:
    return Named(
        content_id=one.content_id, answer=REFUSED, why=why, title=one.title, artist=one.artist,
        file=one.file, landing=one.landing, kept_by=kept_by,
    )


def _answer(
    one: Named,
    held_by: Sequence[tuple[str, str]],
    keep: removed.Keeping,
    unmeasured: Mapping[str, Mapping[str, int]],
) -> Named:
    """A landed row's answer: refused while a playlist of yours or an unmeasured table holds it."""
    yours = removed.in_yours(held_by, keep)
    if yours:
        return _refused(one, IN_YOURS, yours)
    tables = unmeasured.get(one.content_id) or {}
    if tables:
        return _refused(one, UNMEASURED, tuple(sorted(tables)))
    return one


def said(one: Named) -> str:
    """One row as a screen or a refusal names it."""
    shown = f"{one.artist} - {one.title}" if one.artist else (one.title or f"row {one.content_id}")
    return f"row {one.content_id}, {shown}"


def assert_whole(planned: UnlandPlan, *, unreadable: int = 0) -> None:
    """Refuse a plan holding any row it may not remove, naming each and why.

    ``unreadable`` is how many session records could not be read: a landing's
    record may be among them, and the refusal says so.
    """
    if not planned.refused:
        return
    reasons = [
        f"{said(one)}: {one.why}" + (f": {', '.join(one.kept_by)}" if one.kept_by else "")
        for one in planned.refused
    ]
    raise refuse(
        ROW_REFUSED,
        f"{len(reasons)} of the {len(planned.rows)} row(s) named may not be taken out, so none "
        f"is: " + "; ".join(reasons[:10])
        + (
            f"; {unreadable} session record(s) could not be read, and a landing's record may be "
            f"among them"
            if unreadable else ""
        ),
        origin=_ORIGIN,
        detail={
            "refused": [one.identity() for one in planned.refused], "digest": planned.digest,
            "records unreadable": unreadable,
        },
    )


@dataclass(frozen=True, slots=True)
class Applied:
    """What one pass did: the removal, and the deletion pass's account of each file."""

    removal: removed.Removed | None = None
    files: Any = None
    offered: tuple[Named, ...] = field(default_factory=tuple)


def _about(planned: UnlandPlan) -> dict[str, dict[str, Any]]:
    """Each offered row as the removal's session record names it."""
    return {
        one.content_id: {
            "artist": one.artist, "title": one.title, "file": one.file,
            "landing": one.landing.session_id if one.landing is not None else "",
        }
        for one in planned.offered
    }


def _remove(
    cfg: config.Config,
    db: Any,
    planned: UnlandPlan,
    *,
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    analysis_roots: Iterable[Path | str],
) -> removed.Removed:
    """The offered rows out of the collection through the one removal path."""
    about = _about(planned)
    return removed.commit_removal(
        cfg, db, list(about), about=about, workflow=WORKFLOW, intake_tree=declared.intake.id,
        registry=registry, analysis_roots=analysis_roots,
    )


def apply(
    cfg: config.Config,
    db: Any,
    approved: str,
    named: Sequence[str],
    *,
    records: Iterable[session.SessionRecord],
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    analysis_roots: Iterable[Path | str],
    home: Path | None = None,
) -> Applied:
    """Plan again on this handle, refuse a moved digest, then remove and trash.

    THE PLAN IS TAKEN AGAIN ON THE WRITE HANDLE, since the approved plan was
    read on a copy before the rehearsal: a moved digest refuses with nothing
    written. The deletion pass's own refusals are asked before a row leaves.
    """
    from cratekit.deletion import run as deletion_run

    again = plan_unland(cfg, db, named, records=records)
    if again.digest != approved:
        raise refuse(
            "decision-stale",
            "the named rows, their playlists or the landings' records are not as the approved "
            "plan read them, so nothing was written; run it again and approve what it shows now",
            origin=_ORIGIN,
            detail={"approved": approved, "now": again.digest},
        )
    assert_whole(again)
    if not again.offered:
        return Applied()
    ids = [one.content_id for one in again.offered]
    # The Trash each leaving file would move into is asked here too (U1036).
    deletion_run.assert_files_answerable(cfg, db, content_ids=ids, home=home)
    removal = _remove(cfg, db, again, declared=declared, registry=registry, analysis_roots=analysis_roots)
    try:
        files = deletion_run.finish_removed(
            cfg, db, ids, actor=ACTOR, home=home,
            noting=file_steps.leaving(cfg, dict.fromkeys(ids, removal.session_id)),
        )
    except CratekitError as exc:
        inner = exc.cause
        raise refuse(
            inner.reason,
            f"{len(ids)} row(s) left the collection (session {removal.session_id}), and then their "
            f"files could not be finished: {inner.message}; crate delete review offers each as "
            f"any removed row's file",
            remedy=inner.remediation.remedy,
            steps=inner.remediation.steps,
            origin=_ORIGIN,
            detail={**dict(inner.detail), "session_id": removal.session_id},
            inner=inner,
        ) from exc
    return Applied(removal=removal, files=files, offered=again.offered)


# The rehearsal


def _rehearse_in(
    cfg: config.Config,
    area: rehearsal.Area,
    live: UnlandPlan,
    named: Sequence[str],
    *,
    records: Sequence[session.SessionRecord],
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    analysis_roots: Iterable[Path | str],
) -> dict[str, Any]:
    """Plan on the area's copy, compare, remove there with the state redirected, check the copy."""
    db = rehearsal.open_copy(area)
    try:
        # THE LIVE CONFIGURATION AND RECORDS PLAN, so the two plans differ only in the database.
        there = plan_unland(cfg, db, named, records=records)
        if there.digest != live.digest:
            differ = rehearsal.differing(
                rehearsal.lines(identity(there)), rehearsal.lines(identity(live))
            )
            raise refuse(
                "decision-stale",
                f"the plan made on the rehearsal's copy of the database is not the live plan "
                f"in {len(differ)} line(s), so nothing was applied there or to the library; a "
                f"line only the copy's plan has is marked -, one only the live plan has +: "
                + "; ".join(differ[:5]),
                origin=_ORIGIN,
                detail={"live": live.digest, "rehearsed": there.digest, "differs": differ},
            )
        with rehearsal.redirected(area):
            done = _remove(
                area.cfg, db, there, declared=declared, registry=registry,
                analysis_roots=analysis_roots,
            )
    finally:
        rb_writer.close_db(db)
    if not rb_writer.integrity_ok(area.database):
        raise refuse(
            "snapshot-integrity-failed",
            f"the database copy {area.database} fails SQLite's integrity check after the "
            f"rehearsal's removal, so nothing was written to the library",
            origin=_ORIGIN,
            detail={"database": str(area.database)},
        )
    return {
        "run": area.run_id,
        "digest": there.digest,
        "removed": len(there.offered),
        "rows deleted": sum(done.deleted.values()),
        "memberships renumbered": done.renumbered,
        "files": "not moved there: the live pass moves each through the deletion pass's checks",
        "integrity": "ok",
    }


def _kept(exc: Exception, area: rehearsal.Area) -> CratekitError:
    """A rehearsal's failure, said with the area it keeps, its own cause kept when it has one."""
    kept = [str(path) for path in area.paths]
    where = f"its area is kept at {', '.join(kept)}"
    if not isinstance(exc, CratekitError):
        return refuse(
            "internal-error",
            f"the rehearsal failed ({exc}) before anything live was written; {where}",
            origin=_ORIGIN, detail={"rehearsal_area": kept},
        )
    inner = exc.cause
    return refuse(
        inner.reason,
        f"{inner.message}; the rehearsal stopped before anything live was written, and {where}",
        remedy=inner.remediation.remedy, steps=inner.remediation.steps, origin=_ORIGIN,
        detail={**dict(inner.detail), "rehearsal_area": kept}, inner=inner,
    )


def rehearse(
    cfg: config.Config, run_id: str, live: UnlandPlan, named: Sequence[str], **planned: Any
) -> dict[str, Any]:
    """Apply the live plan's removal to a scratch area's copy first; any failure or difference refuses.

    NOTHING LIVE IS WRITTEN, witnessed before and after, a failure included. A
    plan that removes no row has nothing to rehearse and says so. A failure
    keeps the area and names it.
    """
    if not live.offered:
        return {"rehearsed": False, "why": "no row leaves the collection on this pass"}
    before = rehearsal.witness(cfg, ())
    area = rehearsal.open_area(cfg, run_id)
    failed: Exception | None = None
    try:
        facts = _rehearse_in(cfg, area, live, named, **planned)
    except Exception as exc:  # noqa: BLE001 - every failure is said with the area it keeps
        failed = exc
    rehearsal.assert_untouched(before, kept=area.paths)
    if failed is not None:
        raise _kept(failed, area) from failed
    rehearsal.remove(area)
    return {"rehearsed": True, **facts, "area removed": True}


__all__ = [
    "ACTOR", "ALREADY_REMOVED", "Applied", "IN_YOURS", "Landing", "NOT_HELD", "NOT_LANDED", "NO_EFFECT",
    "Named", "OFFERED", "REFUSED", "ROWS_INVALID", "ROW_REFUSED", "UNMEASURED", "UnlandPlan",
    "WORKFLOW", "apply", "assert_whole", "identity", "landings", "plan_unland", "read_rows",
    "recorded_gone", "rehearse", "said",
]
