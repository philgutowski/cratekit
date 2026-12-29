"""``crate swipe apply``: take disliked tracks out of the collection and into the Trash, behind a gate (U991).

The rules are :mod:`cratekit.swipe.apply`'s; this is the order a person meets them in:

* the waiting answers are read from the answers store, with the settings and
  the phones' caps; nothing waiting, no Liked or Disliked recorded and no
  standing answer to put a row in one is a no op that opens no database;
* the plan is made on a read only copy of the database; with nothing to remove,
  finish, favourite, tag, mark or mirror, nothing is written, the answers
  included;
* rekordbox and its agent gone (the copy refuses them), the volume under its
  identity and the backup acknowledgment, each asked before the gate;
* the REHEARSAL: the removal applied to a scratch area's copy, the plan made
  there equal to this one, the live database witnessed unmoved;
* the explicit gate ``swipe.apply.confirm`` over the digest, every row shown
  with what it does and why; the app answers it only over the digest it was
  shown (U962);
* only ``apply`` opens the database to write, where the engine rechecks the
  session gates and replans, refusing ``decision-stale`` on any change;
* once that handle is closed, the genre folders' Favorites for the favourites
  placed (U992), as ``crate favorites add`` adds them, a skip said.

A swipe up is planned, shown, rehearsed and approved with the dislikes, in
the one digest behind the one gate (U992), and so is a genre chosen on the
phone, through ``tag set``'s own planner and writer (U1000), and an energy band
chosen on the phone, through ``organize mirror-edits``' band move (U1024).

Layer: modules. It names :mod:`cratekit.cli.output` and nothing else from the
command-line layer.
"""

from __future__ import annotations

import argparse
import sqlite3
from typing import Any

from cratekit.cli.output import Envelope, timestamp
from cratekit.core import active_taxonomy, analysis_store, config, rb_writer, session, tree_registry
from cratekit.core.cause import CratekitError, Outcome
from cratekit.swipe import answers, energies, favourites, genres, left, marks, plan, store, vocals
from cratekit.swipe import apply as engine

#: The explicit gate a disliked row's removal and its file's move are asked behind.
CONFIRM_GATE = "swipe.apply.confirm"

#: What the pass did, read back.
APPLIED = "swipe-apply-applied"

#: Files that stayed where they were, each said.
STAYED = "swipe-apply-files-stayed"

#: The deletion pass's category of a file no longer at its path, spelled as ``deletion.candidates`` spells it.
GONE = "gone"

#: A removed row whose dislike was undone after it left.
UNDONE = "swipe-apply-undone-after-removal"

#: The genre folders' Favorites not all added; the favourites placed stand (U992).
GENRE_SKIPPED = "swipe-apply-genre-skipped"

#: Session records that could not be read, so a stopped pass's rows may go unfinished.
RECORDS_UNREADABLE = "swipe-apply-records-unreadable"

#: A genre chosen whose file did not take; its answer waits (U1000).
GENRE_WAITS = "swipe-apply-genre-waits"

#: An energy band chosen whose file did not take; its answer waits (U1024).
ENERGY_WAITS = "swipe-apply-energy-waits"


def build_apply(parser: argparse.ArgumentParser, entry: Any) -> None:
    """Declare ``swipe apply``."""
    del entry
    parser.add_argument(
        marks.REMAKE_FLAG, dest="remake", action="store_true", default=False,
        help="make Liked or Disliked again when the one Cratekit made is gone (deleted, or "
        "taken back by a restore), with the tracks the answers now give it",
    )
    parser.add_argument(
        "--unattended", action="store_true",
        help=(
            "plan the dislikes and the favourites only, as crate swipe serve runs it when "
            "swipe.auto_apply is on; a vocals answer or a genre chosen waits for a run without "
            "it, and so do Liked and Disliked, though a dislike that only marks is settled"
        ),
    )
    parser.set_defaults(_handler=swipe_apply)


def _why(planned: engine.ApplyPlan, one: plan.Planned) -> str:
    return engine.STOPPED if one.arrival in planned.sessions else one.why


def _genres(planned: engine.ApplyPlan, one: plan.Planned) -> list[str]:
    """The genre folders' Favorites a placed favourite joins."""
    added = planned.favoured.added
    return [] if added is None else [add.folder for add in added.genre if add.content_id == one.content_id]


def _item(planned: engine.ApplyPlan, one: plan.Planned) -> dict[str, Any]:
    item = {**one.identity(), "action": planned.action(one), "why": _why(planned, one)}
    if one.answer == favourites.FAVOURITE:
        item.update(month=planned.favoured.month(one), genre=_genres(planned, one))
    if one.dealt.kind is answers.Kind.GENRE:
        item.update(chosen=one.dealt.value, change=genres.said(planned.genred).get(one.arrival, ""))
    if one.dealt.kind is answers.Kind.ENERGY:
        item.update(
            chosen=one.dealt.value, change=energies.said(planned.energised).get(one.arrival, "")
        )
    return item


def payload(planned: engine.ApplyPlan) -> dict[str, Any]:
    """The plan as the envelope carries it: one item per standing dislike and favorite, its action
    what this pass does."""
    items = [_item(planned, one) for one in planned.answers]
    return {
        "digest": planned.digest,
        "items": items,
        "totals": {
            "count": len(items),
            **{
                kind: sum(1 for item in items if item["action"] == kind)
                for kind in (
                    plan.OFFERED, engine.FINISH, favourites.FAVOURITE, vocals.VOCALS, genres.GENRE,
                    energies.ENERGY, plan.MARKED,
                    plan.KEPT, plan.LEFT, plan.NO_EFFECT,
                )
            },
            "memberships renumbered": planned.swiped.renumbered,
            **{
                f"{marks.NAMES[one.role]} {doing}": len(rows)
                for one in planned.marked.mirrors
                for doing, rows in (("added", one.adds), ("removed", one.removes))
            },
        },
        "chunk": None,
    }


def facts(planned: engine.ApplyPlan, rehearsed: dict[str, Any]) -> dict[str, Any]:
    """What the gate puts in front of the items: every row and why, the rehearsal, what is written."""
    def shown(one: plan.Planned) -> str:
        return f"{one.dealt.artist} - {one.dealt.title}: {one.dealt.location}"

    added = planned.favoured.added
    # U1066: a favourite whose colour moves by whose it is says the colour it takes.
    recoloured = (
        {row: name for row, _colour_id, name in added.placed.placements.moves} if added else {}
    )

    def into(one: plan.Planned) -> str:
        coloured = [recoloured[one.content_id]] if one.content_id in recoloured else []
        return ", ".join([planned.favoured.month(one), *_genres(planned, one), *coloured])

    changed = genres.said(planned.genred)
    banded = energies.said(planned.energised)
    return {
        "offered": [shown(one) for one in planned.offered],
        "to finish": [f"{shown(one)} ({engine.STOPPED})" for one in planned.finishing],
        "kept": [
            f"{shown(one)} ({one.why}"
            + (f": {', '.join(one.kept_by)}" if one.kept_by else "")
            + ")"
            for one in (*planned.swiped.answers, *planned.genred.answers, *planned.energised.answers)
            if one.answer == plan.KEPT
        ],
        "favourites": [f"{shown(one)} (into {into(one)})" for one in planned.favoured.placed],
        "month playlists to create": list(added.placed.placements.creates) if added else [],
        "genres": [
            f"{shown(one)} ({changed.get(one.arrival, one.dealt.value)})"
            for one in planned.genred.placed
        ],
        "energy bands": [
            f"{shown(one)} ({one.dealt.value}: {banded.get(one.arrival, '')})"
            for one in planned.energised.placed
        ],
        "no effect or left": [
            f"{shown(one)} ({one.answer}, {one.why})"
            for one in planned.answers
            if one.answer in (plan.NO_EFFECT, plan.LEFT) and one.arrival not in planned.sessions
        ],
        "marked": [f"{shown(one)} ({one.why})" for one in planned.marking],
        "liked and disliked": [
            f"{marks.NAMES[one.role]}"
            + (f" (row {one.playlist_id})" if one.playlist_id else ", made on this pass")
            + f": {len(one.adds)} added, {len(one.removes)} taken out"
            for one in planned.marked.mirrors
            if one.adds or one.removes
        ],
        "vocals": [
            f"{shown(one)} ({one.dealt.value}: "
            + (
                ", ".join(planned.voiced.adds.get(one.content_id, ()))
                or (
                    "takes off " + ", ".join(planned.voiced.removes[one.content_id])
                    if one.content_id in planned.voiced.removes
                    else "no tag to add"
                )
            )
            + ")"
            for one in planned.voiced.applied
        ],
        "vocals left": [
            f"{shown(one)} ({one.dealt.value}, {one.why}"
            + (f": {', '.join(one.kept_by)}" if one.kept_by else "")
            + ")"
            for one in planned.voiced.answers
            if one.answer == plan.LEFT
        ],
        "memberships renumbered": (
            f"{planned.swiped.renumbered} before the favourites are placed; the rehearsal's "
            f"count is the pass's"
            if planned.favoured.writes and planned.offered
            else planned.swiped.renumbered
        ),
        "rehearsal": rehearsed,
        "writes": (
            "each offered row out of the rekordbox collection, with every membership, cue, "
            "history entry, analysis file row, mixer row and live My Tag link naming it (the "
            "My Tag values and a link already marked removed left), as rekordbox's Remove "
            "from Collection does, the tracks after it in each playlist moved up; then each "
            "removed row's file moved into its own volume's Trash, never deleted, and its "
            "version tombstoned so no sync acquires it again; then each answer settled, an "
            "applied one with a record that its version is to come off the account's "
            "playlists. A Trash this process cannot write refuses before any row leaves; a "
            "file the Trash refuses at the move stays where it is and crate delete review "
            "offers it; a file the deletion pass will not call the row's stays too, named. "
            "Before all of it, each vocals answer's My Tags added, vox with the model's gender "
            "for Vocals, and for No vocals the vocal My Tags the row carries taken off, each "
            "association marked removed and kept, never written to the file; and "
            "each swiped up row made a favourite as crate favorites add makes one: All "
            "Favorites, the month of its swipe, the colour of whose favourite it is (Blue for "
            "a phone assigned to phil, Purple for lisa, Pink once both have; a favourite from "
            "a phone assigned to nobody on its own fills an uncoloured row Pink and moves no "
            "colour; any other colour "
            "kept), and after the pass "
            "its genre folder's Favorites; nothing is taken out, and its answer reads applied. "
            "Then, still before any row leaves, each genre chosen on the phone written as crate "
            "tag set writes it: the file's genre tag, then the row's genre once the file reads "
            "back, and the genre folder it leaves recorded for crate adopt move; a file that "
            "does not take leaves its answer waiting. Then each energy band chosen on the phone "
            "moved as organize mirror-edits moves a band: the file's energy level, the nearest "
            "inside the band, with its hand mark, so no restamp or landing writes the model's "
            "level over it, then its routing tree memberships, the row's genre untouched; a "
            "Peak answer gives the file the Peak mark instead, its level unchanged, and files "
            "it in its genre's Peak playlist, and a Low, Med or High answer on a file with the "
            "mark takes it off; a "
            "file that does not take leaves its answer waiting. And each liked or marked track put in "
            "Liked or Disliked, at the playlist root, made the first time it is needed, and "
            "each whose answer changed taken out. A marked dislike removes nothing and reads kept"
        ),
    }


def _gate(entry) -> Any:
    for spec in entry.gates:
        if spec.name == CONFIRM_GATE:
            return spec
    raise LookupError(f"{entry.name} declares no {CONFIRM_GATE} gate")


def _preconditions(cfg: config.Config) -> None:
    """The volume under its identity and the acknowledgment valid. Rekordbox and its agent
    are refused by the copy the plan is read on, the rehearsal's copy and the write handle."""
    session.assert_volume_identity(cfg)
    session.assert_backup_acknowledged(cfg)


def _waiting(cfg: config.Config, *, only_swipes: bool) -> tuple[Any, Any, Any, Any]:
    """The answers, the rule's context and the session records a plan reads."""
    with store.open_store(cfg) as held:
        history = store.history(held)
        context = store.read_context(held, cfg)
    if only_swipes:
        # The same filtered answers plan here, in the rehearsal and on the write
        # handle, so the three plans compare (U994).
        history = engine.unattended(history)
    records, unreadable = session.scan_log(cfg)
    return history, context, records, unreadable


def _asked(cfg: config.Config, records: Any, *, remake: bool, only_swipes: bool) -> dict[str, Any]:
    return {
        "declared": active_taxonomy.load(cfg),
        "registry": tree_registry.read(cfg),
        "records": records,
        "remake": remake,
        # U1003. An unattended pass writes no Liked or Disliked (CLAUDE.md).
        "mirror": not only_swipes,
    }


def _planned(cfg: config.Config, history: Any, context: Any, asked: dict[str, Any], *,
             files: bool) -> engine.ApplyPlan:
    """The plan, made on a read only copy, which refuses rekordbox and its agent."""
    from cratekit.deletion import run as deletion_run

    # Read before the copy is made, so a change during it is never taken as read (U1230).
    with store.open_store(cfg) as held:
        read = left.facts(held.conn, cfg)
    with rb_writer.read_only_copy(rb_writer.live_db_path(cfg), cfg=cfg) as copy:
        planned = engine.plan_apply(cfg, copy, history=history, context=context, **asked)
        _keep_left(cfg, engine.left_waiting(planned, history), history, read)
        if files and (planned.offered or planned.finishing):
            # BEFORE THE GATE, what would stop the files once the rows are gone; a pass
            # that only makes favourites or tags moves no file (U992).
            # The Trash each leaving file would move into included (U1036).
            deletion_run.assert_files_answerable(
                cfg, copy,
                content_ids=[one.content_id for one in (*planned.offered, *planned.finishing)],
            )
    return planned


def _keep_left(cfg: config.Config, found: Any, history: Any, read: Any) -> None:
    """Keep what a plan would write nothing for beside the answers, so the status counts what
    a review can act on (U1230). Nothing is kept with the volume away: a file unread for that
    says nothing of its answer, which waits and is counted as before."""
    try:
        session.assert_volume_identity(cfg)
    except CratekitError:
        return
    with store.open_store(cfg) as held:
        left.keep(held, history, found, read=read, now=timestamp())


def _keep_written(cfg: config.Config, planned: engine.ApplyPlan, standing: Any) -> None:
    """After a pass wrote: ``standing``, what held just before of the answers it left, still
    does, and the other answers of a row it took out have nothing left to do (U1230).

    NEVER FAILS THE PASS, which has written: what cannot be kept is counted until a plan
    reads it again."""
    try:
        with store.open_store(cfg) as held:
            left.carry(held, cfg, standing)
            history = store.history(held)
            found = engine.left_by_removal(planned, history)
            left.keep(
                held, [one for one in history if one.arrival in found], found,
                read=left.facts(held.conn, cfg), now=timestamp(),
            )
    except (CratekitError, OSError, sqlite3.Error):
        return


#: How many answers :func:`left_said` names before it counts the rest.
LEFT_NAMED = 5


def left_said(cfg: config.Config) -> str:
    """The waiting answers the last plan would write nothing for, each named with why, for a
    review that found nothing to apply (U1230); empty when there is none."""
    with store.open_store(cfg) as held:
        unacted = left.unacted(held.conn, cfg)
        waiting = store.history(held, state=answers.State.WAITING)
    named = [
        f"{one.answer.artist} - {one.answer.title} ({one.answer.kind}): {unacted[one.arrival]}"
        for one in waiting
        if unacted.get(one.arrival) not in (None, answers.LATER_STANDS, answers.RECORD_ONLY)
    ]
    if not named:
        return ""
    more = len(named) - LEFT_NAMED
    return (
        f"{len(named)} answer(s) stay waiting that a review would write nothing for: "
        + "; ".join(named[:LEFT_NAMED])
        + (f"; and {more} more" if more > 0 else "")
        + ". crate swipe verdicts --state waiting names every one"
    )


def waiting_plan(cfg: config.Config) -> engine.ApplyPlan:
    """The plan ``crate swipe apply`` would offer now, read on a read only copy by the same code, so
    a phone's counts carry the digest the verb's gate then offers (U1010); empty when
    nothing waits. Rekordbox running refuses, as the verb's copy does. It
    writes nothing but what it would leave waiting, beside the answers (U1230)."""
    history, context, records, _unreadable_records = _waiting(cfg, only_swipes=False)
    if not engine.waiting_work(history, records, context):
        return engine.ApplyPlan()
    asked = _asked(cfg, records, remake=False, only_swipes=False)
    return _planned(cfg, history, context, asked, files=False)


def swipe_apply(ctx) -> Envelope:
    """Plan, rehearse, ask, and only on ``apply`` remove, trash and settle."""
    cfg = config.load()
    only_swipes = bool(getattr(ctx.args, "unattended", False))
    history, context, records, unreadable = _waiting(cfg, only_swipes=only_swipes)
    warnings = _unreadable(unreadable) + _undone(engine.undone_after_removal(history, records))
    if not engine.waiting_work(history, records, context):
        ctx.run.withdraw(CONFIRM_GATE)
        return ctx.envelope(data=payload(engine.ApplyPlan()), outcome=Outcome.NO_OP, warnings=warnings)
    asked = _asked(cfg, records, remake=bool(getattr(ctx.args, "remake", False)), only_swipes=only_swipes)
    planned = _planned(cfg, history, context, asked, files=True)
    data = payload(planned)
    if not planned.anything:
        # A run carried on past its gate with nothing left to do waits no more (U1235).
        ctx.run.withdraw(CONFIRM_GATE)
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=warnings)
    # BEFORE THE GATE, and again on the write handle.
    _preconditions(cfg)
    roots = analysis_store.watch_roots(cfg)
    rehearsed = engine.rehearse(
        cfg, ctx.run.run_id, planned, analysis_roots=roots, history=history, context=context,
        **asked,
    )
    if ctx.gate.require(_gate(ctx.entry), plan=data, context=facts(planned, rehearsed)) != "apply":
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=warnings)
    # AGAIN JUST BEFORE THE WRITE: the handle refuses rekordbox, the engine's
    # session gates the volume and the acknowledgment, its replan the digest
    # over the answers read again, and the deletion pass's check the library.
    answered = ctx.gate.state.decisions.get(CONFIRM_GATE)
    by = (ctx.run.run_id, answered.actor if answered is not None else "")
    with store.open_store(cfg) as held:
        standing = left.standing(held.conn, cfg)
    db = rb_writer.open_db(rb_writer.live_db_path(cfg), require_closed=True, cfg=cfg)
    try:
        with store.open_store(cfg) as held:
            done = engine.apply(
                cfg, db, planned.digest, held=held, analysis_roots=roots, by=by,
                only_swipes=only_swipes, **asked,
            )
    finally:
        rb_writer.close_db(db)
    try:
        genre = engine.genre_half(cfg, done, declared=asked["declared"], analysis_roots=roots)
    finally:
        _keep_written(cfg, planned, standing)
    return ctx.envelope(data=data, warnings=[*warnings, *warnings_of(done), *_skipped(genre)])


def _skipped(genre: Any) -> list[dict[str, str]]:
    """The genre half's skip, said; the favourites placed stand."""
    if genre is None or not genre.skipped:
        return []
    return [
        {
            "code": GENRE_SKIPPED,
            "message": (
                f"the genre Favorites were not all added: {genre.skipped}; the favourites "
                f"placed stand, and crate favorites refresh adds what is owed"
            ),
        }
    ]


def _undone(found: Any) -> list[dict[str, str]]:
    """Every row a swipe removal took whose dislike was undone after it left, said with its session."""
    if not found:
        return []
    return [
        {
            "code": UNDONE,
            "message": (
                f"{len(found)} track(s) left the collection on a swipe apply whose dislike was "
                f"undone on the phone afterwards, so nothing more was done to them: "
                + "; ".join(
                    f"{answer.artist} - {answer.title} (session {session_id})"
                    for answer, session_id in found
                )
                + ". If one is still out of the collection, a restore of its session brings it "
                "back; its file is where the pass left it, and crate delete review offers one "
                "still on disk"
            ),
        }
    ]


def _unreadable(unreadable: Any) -> list[dict[str, str]]:
    if not unreadable:
        return []
    return [
        {
            "code": RECORDS_UNREADABLE,
            "message": (
                f"{len(unreadable)} session record(s) could not be read, so a row a stopped "
                f"swipe apply removed may not be shown to finish"
            ),
        }
    ]


def _said(one: Any) -> str:
    """Where one removed row's file is now, and who answers it next."""
    where = one.resolved or one.row.recorded
    if str(one.category) == GONE:
        return (
            f"{where}: no longer at its path, so nothing was moved here (a pass before this one "
            f"may have moved it to the Trash; its tombstone names where)"
        )
    if one.deletable:
        return f"{where}: stays where it is ({one.problem}); crate delete review offers it"
    return (
        f"{where}: stays where it is, and crate delete review does not offer it while this "
        f"holds ({one.category}: {one.problem})"
    )


def warnings_of(done: engine.Applied) -> list[dict[str, str]]:
    """What the pass did, and what became of every file it did not move."""
    files = done.files
    removal = done.removal
    trashed = len(files.trashed) if files is not None else 0
    tombstoned = len(files.tombstoned) if files is not None else 0
    found = [
        {
            "code": APPLIED,
            "message": (
                f"{len(done.applied)} disliked track(s) out of the collection, "
                f"{len(done.applied) - len(done.finished)} of them on this pass, {sum(removal.deleted.values()) if removal else 0} row(s) "
                f"in all and {removal.renumbered if removal else 0} playlist membership(s) "
                f"renumbered, each read back; {trashed} file(s) moved to the Trash and "
                f"{tombstoned} version(s) tombstoned; {len(done.favoured)} swiped up track(s) "
                f"made favourites; {len(done.genred.applied)} genre(s) chosen applied, "
                f"{done.genred.files} file(s) and "
                f"{sum(one.written for one in done.genred.written)} row(s) written; "
                f"{len(done.energised.applied)} energy band(s) chosen applied, "
                f"{done.energised.left} band membership(s) left and {done.energised.joined} joined; "
                f"{len(done.settled)} answer(s) kept or of "
                f"no effect, each with its reason; {len(done.voiced)} vocals answer(s) applied, "
                f"{done.tagged.get('written', 0)} vocal My Tag(s) added and "
                f"{done.tagged.get('removed', 0)} taken off; {len(done.marking)} "
                f"dislike(s) marked, {done.mirrored.added} membership(s) added to Liked or "
                f"Disliked and {done.mirrored.removed} taken out"
                + (
                    f". A restore of session {done.placed.session_id} takes the favourites' "
                    f"memberships and colours back out"
                    if done.placed is not None
                    else ""
                )
                + "".join(
                    f". A restore of session {one.session_id} puts back the genre its "
                    f"{one.written} row(s), and any file it wrote, carried"
                    for one in done.genred.written
                )
                + (
                    f". A restore of session {removal.session_id} brings the rows back; the "
                    f"files stay in the Trash and the tombstones stand until revoked"
                    if removal
                    else ""
                )
            ),
        }
    ]
    found.extend(_undone(done.undone))
    if done.genred.unwritten:
        found.append(
            {
                "code": GENRE_WAITS,
                "message": (
                    f"{len(done.genred.unwritten)} genre(s) chosen not written, since the file "
                    f"did not read back carrying it (it moved since the plan, refused the write, "
                    f"or read back wrong), so the answer waits for the next pass: "
                    + "; ".join(
                        f"{one.dealt.artist} - {one.dealt.title} ({one.dealt.value})"
                        for one in done.genred.unwritten
                    )
                ),
            }
        )
    if done.energised.unwritten:
        found.append(
            {
                "code": ENERGY_WAITS,
                "message": (
                    f"{len(done.energised.unwritten)} energy band(s) chosen not written, since the "
                    f"file did not read back carrying the level and its mark, so its memberships "
                    f"stay and the answer waits for the next pass: "
                    + "; ".join(
                        f"{one.dealt.artist} - {one.dealt.title} ({one.dealt.value})"
                        for one in done.energised.unwritten
                    )
                ),
            }
        )
    if done.unfavoured:
        found.append(
            {
                "code": UNDONE,
                "message": (
                    f"{len(done.unfavoured)} swiped up track(s) were placed as favourites and "
                    f"their favorite undone on the phone while the pass ran, so the answer reads "
                    f"as the undo left it: "
                    + "; ".join(f"{one.dealt.artist} - {one.dealt.title}" for one in done.unfavoured)
                    + (
                        f". A restore of session {done.placed.session_id} takes the placement back "
                        f"out of All Favorites and its month; its genre folder's Favorites, added "
                        f"after the pass, keep it until crate favorites refresh takes out what is no "
                        f"longer a favourite"
                        if done.placed is not None
                        else ""
                    )
                ),
            }
        )
    stayed = list(files.stayed) if files is not None else []
    unreached = list(files.unreached) if files is not None else []
    if stayed or unreached:
        found.append(
            {
                "code": STAYED,
                "message": (
                    f"{len(stayed) + len(unreached)} removed track(s)' file(s) not moved to the "
                    f"Trash: "
                    + "; ".join(
                        [_said(one) for one in stayed]
                        + [
                            f"row {one}: the deletion pass holds no open removal for it, so "
                            f"nothing was moved or tombstoned here; crate delete review may "
                            f"already have answered it"
                            for one in unreached
                        ]
                    )
                ),
            }
        )
    return found


__all__ = ["APPLIED", "CONFIRM_GATE", "ENERGY_WAITS", "GENRE_SKIPPED", "GENRE_WAITS", "RECORDS_UNREADABLE", "STAYED", "UNDONE", "build_apply", "facts", "left_said", "payload", "swipe_apply", "waiting_plan", "warnings_of"]
