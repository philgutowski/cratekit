"""What ``crate swipe apply`` does with each row's standing dislike, in the order that makes a stopped run safe (U991).

THE PLAN IS ``swipe plan``'s (U990), with one more answer: a dislike whose row a
recorded ``swipe apply`` removal took out FOR THAT VERY ANSWER is to FINISH,
since a run that stopped after its removal committed owes the rest. One digest
covers both, and the gate binds it.

THE STANDING VOCALS ANSWERS (U999) are planned by :mod:`cratekit.swipe.vocals`
into the same plan and the same digest, behind the same gate, and so are Liked
and Disliked (U1003), by :mod:`cratekit.swipe.marks`: a dislike the settings or
its phone's cap only let mark removes nothing, joins Disliked and settles
``kept`` with the marked reason. The settings and the caps are read when the
pass plans, and again on the write handle, so a cap lowered while an answer
waits governs it.

THE ORDER, each step one the next run can tell it reached:

0. the vocal My Tags each applied vocals answer adds, through the write
   layer's guarded commit, and read back; a row this pass removes gets none,
   and a run that stops after it plans those rows as already tagged;
0b. Liked and Disliked made where needed and given their rows in one commit,
   then their departing rows taken out in a second, read back (U1003); a run
   that stops after it plans the memberships as they now are;
1. the offered rows leave the collection through ``sync removed``'s guarded
   commit (:func:`cratekit.sync.removed.commit_removal`), its session record
   naming each row with the answer that removed it;
2. each removed or finishing row's file goes to its volume's Trash and its
   version is tombstoned, through the deletion pass's own plan and checks
   (:func:`cratekit.deletion.run.finish_removed`); a file the move refuses stays
   where it is and is said, and ``delete review`` offers it as any removed row's;
3. the answers are settled in one transaction: each applied one with the record
   of its version to come off the account's playlists, each vocals answer
   ``applied``, each kept or no effect one with its reason. A ``left`` answer
   stays waiting.

A run that stops after step 1 or 2 plans again, finds those rows gone and
named, and finishes them. NOTHING IS UNLINKED, by any path here.

THE REHEARSAL (:func:`rehearse`) applies the tags and the removal to a scratch area's copy of
the database first, the library state redirected, and refuses unless the plan
made there equals the live one; the live database is witnessed untouched before
and after.

Layer: modules. The verb hands :func:`plan_apply` a read only copy and
:func:`apply` a handle opened to write.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from cratekit.cli.output import digest_of, timestamp
from cratekit.core import config, rb_writer, session, taxonomy, tree_registry
from cratekit.core.cause import CratekitError, refuse
from cratekit.intake import rehearsal
from cratekit.swipe import answers, marks, plan, rules, store, vocals
from cratekit.sync import removed
from cratekit.write import trees

_ORIGIN = ("swipe", "apply")

#: The workflow a removal's session record names, read back by :func:`removed_by_swipe`.
WORKFLOW = "swipe-apply"

#: The action a row a stopped run removed gets, and why.
FINISH = "finish"
STOPPED = "removed by a swipe apply that stopped before it finished"

#: Who the deletion pass's records and the tombstones name.
ACTOR = "swipe-apply"

#: The guarded writer's ``RECORDED_REMOVALS_KEY``, spelled here as
#: ``deletion.library`` and ``session.restore_cli`` spell it, so this package
#: names no more of the core; a test holds the spellings equal.
RECORDED_REMOVALS_KEY = "collection_removed"


@dataclass(frozen=True, slots=True)
class ApplyPlan:
    """The swipe plan, the rows a stopped run left to finish, and one digest over both."""

    swiped: plan.SwipePlan = field(default_factory=plan.SwipePlan)
    finishing: tuple[plan.Planned, ...] = ()
    #: Each standing vocals answer and the tags it adds (U999).
    voiced: vocals.VocalPlan = field(default_factory=vocals.VocalPlan)
    #: Liked and Disliked (U1003).
    marked: marks.MarkPlan = field(default_factory=marks.MarkPlan)
    #: The removal session that took each finishing row, by arrival.
    sessions: Mapping[int, str] = field(default_factory=dict)
    digest: str = ""

    @property
    def offered(self) -> tuple[plan.Planned, ...]:
        return self.swiped.offered

    @property
    def settled(self) -> tuple[plan.Planned, ...]:
        """The kept and no effect answers settled with their reason, finishing rows apart."""
        finishing = {one.arrival for one in self.finishing}
        return tuple(
            one
            for one in self.swiped.answers
            if one.answer in (plan.KEPT, plan.NO_EFFECT) and one.arrival not in finishing
        )

    @property
    def marking(self) -> tuple[plan.Planned, ...]:
        """The dislikes this pass marks, each settled ``kept`` with the marked reason (U1003)."""
        return tuple(one for one in self.swiped.answers if one.answer == plan.MARKED)

    @property
    def anything(self) -> bool:
        """Whether a row leaves the collection, a removed one is finished, a vocals answer is
        applied, a dislike is marked or Liked or Disliked changes: all a pass writes for. A
        vocals answer that adds no tag is still applied."""
        return bool(
            self.offered or self.finishing or self.voiced.applied or self.marking
            or self.marked.writes
        )

    @property
    def answers(self) -> tuple[plan.Planned, ...]:
        """Every answer the pass shows: the swipe plan's, then each finishing one it does not hold."""
        held = {one.arrival for one in self.swiped.answers}
        return (
            self.swiped.answers
            + tuple(one for one in self.finishing if one.arrival not in held)
            + self.voiced.answers
            + self.voiced.replaced
        )

    def action(self, one: plan.Planned) -> str:
        """The answer as the screen shows it."""
        return FINISH if one.arrival in self.sessions else one.answer


def identity(planned: ApplyPlan) -> dict[str, Any]:
    """What the digest covers: the swipe plan's own, and each finishing answer with its session."""
    return {
        "kind": "swipe-apply",
        "plan": plan.identity(planned.swiped),
        "finishing": [
            {"arrival": one.arrival, "content_id": one.content_id, "session": planned.sessions[one.arrival]}
            for one in planned.finishing
        ],
        "vocals": vocals.identity(planned.voiced),
        "marks": marks.identity(planned.marked),
    }


def removed_by_swipe(records: Iterable[session.SessionRecord]) -> dict[int, tuple[str, str]]:
    """Each answer a recorded ``swipe apply`` removal took a row out for: arrival to (row, session).

    Only a removal that landed is recorded under the key, so a refused one names nothing.
    """
    named: dict[int, tuple[str, str]] = {}
    for record in records:
        if record.workflow != WORKFLOW:
            continue
        recorded = record.detail.get(RECORDED_REMOVALS_KEY) or {}
        for row in recorded.get("rows") or ():
            arrival = row.get("arrival")
            if isinstance(arrival, int) and row.get("content_id"):
                named[arrival] = (str(row["content_id"]), record.session_id)
    return named


def _gone(db: Any, content_id: str) -> bool:
    """Whether the row is out of the collection, as ``swipe plan`` reads it."""
    row = db.get_content(ID=content_id)
    return row is None or bool(trees.soft_delete_marker(row))


def plan_apply(
    cfg: config.Config,
    db: Any,
    *,
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    records: Sequence[session.SessionRecord],
    history: Sequence[answers.Recorded],
    context: rules.Context | None = None,
) -> ApplyPlan:
    """The swipe plan over the standing dislikes, and the rows a stopped pass left to finish. Reads only.

    ``context`` is the settings, caps and recorded playlists as they stand now
    (U1003); none is the shipped values with no phone capped.

    A ROW IS FINISHED BY THE ANSWER ITS REMOVAL NAMES, while that answer still
    waits and the row is still out of the collection, whatever answer now
    stands on the row: a later dislike from another phone is then no effect.
    """
    context = context or rules.Context()
    swiped = plan.plan_swipe(
        cfg, db, declared=declared, registry=registry, records=records,
        dislikes=plan.waiting_dislikes(history), context=context,
    )
    named = removed_by_swipe(records)
    standing = {one.arrival: one for one in swiped.answers}
    finishing = tuple(
        standing.get(one.arrival)
        or plan.Planned(arrival=one.arrival, dealt=one.answer, answer=plan.NO_EFFECT, why=plan.ALREADY_REMOVED)
        for one in history
        if one.state is answers.State.WAITING
        and named.get(one.arrival, ("",))[0] == one.answer.content_id
        and _gone(db, one.answer.content_id)
    )
    voiced = vocals.plan_vocals(
        cfg, db, history=history,
        removing=[one.content_id for one in (*swiped.offered, *finishing)],
    )
    marked = marks.plan_marks(
        db, history=history, context=context,
        marking=[one.arrival for one in swiped.answers if one.answer == plan.MARKED],
        leaving=[one.content_id for one in (*swiped.offered, *finishing)],
    )
    unsigned = ApplyPlan(
        swiped=swiped,
        finishing=finishing,
        voiced=voiced,
        marked=marked,
        sessions={one.arrival: named[one.arrival][1] for one in finishing},
    )
    return replace(unsigned, digest=digest_of(identity(unsigned)))


def undone_after_removal(
    history: Sequence[answers.Recorded], records: Sequence[session.SessionRecord]
) -> tuple[tuple[answers.Answer, str], ...]:
    """Each answer a swipe removal names that was settled other than applied: undone on the
    phone after its row left, so nothing finished it. With the removal's session, to restore."""
    named = removed_by_swipe(records)
    return tuple(
        (one.answer, named[one.arrival][1])
        for one in history
        if one.arrival in named
        and named[one.arrival][0] == one.answer.content_id
        and one.state not in (answers.State.WAITING, answers.State.APPLIED)
    )


def waiting_work(
    history: Sequence[answers.Recorded],
    records: Sequence[session.SessionRecord],
    context: rules.Context | None = None,
) -> bool:
    """Whether a standing dislike or vocals answer waits, an answer a stopped pass's removal
    names still waits, or Liked or Disliked may need a change: one is recorded, or a standing
    answer would put a row in one (U1003)."""
    named = removed_by_swipe(records)
    context = context or rules.Context()
    return (
        bool(plan.waiting_dislikes(history) or vocals.standing(history))
        or any(one.state is answers.State.WAITING and one.arrival in named for one in history)
        or bool(context.playlists)
        or any(marks.standing_targets(history, context).values())
    )


def _remove(
    cfg: config.Config,
    db: Any,
    planned: ApplyPlan,
    *,
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    analysis_roots: Iterable[Path | str],
) -> removed.Removed:
    """Step 1: the offered rows out of the collection, each named with the answer that removed it."""
    about = {
        one.content_id: {
            "artist": one.dealt.artist,
            "title": one.dealt.title,
            "file": one.dealt.location,
            "arrival": one.arrival,
            "phone": one.dealt.phone,
            "answer": one.dealt.answer_id,
        }
        for one in planned.offered
    }
    return removed.commit_removal(
        cfg,
        db,
        list(about),
        about=about,
        workflow=WORKFLOW,
        intake_tree=declared.intake.id,
        registry=registry,
        analysis_roots=analysis_roots,
    )


@dataclass(frozen=True, slots=True)
class Applied:
    """What one pass did: the removal, the files, and the answers it settled."""

    removal: removed.Removed | None = None
    #: The deletion pass's account of each removed row's file.
    files: Any = None
    applied: tuple[plan.Planned, ...] = ()
    settled: tuple[plan.Planned, ...] = ()
    #: The applied answers whose rows a stopped pass had removed.
    finished: tuple[plan.Planned, ...] = ()
    #: Each removed row whose answer an undo settled while the pass ran, with its session.
    undone: tuple[tuple[answers.Answer, str], ...] = ()
    #: The vocals answers applied, and the tags written and already carried (U999).
    voiced: tuple[plan.Planned, ...] = ()
    tagged: Mapping[str, int] = field(default_factory=dict)
    #: The dislikes marked, and what Liked and Disliked gained and lost (U1003).
    marking: tuple[plan.Planned, ...] = ()
    mirrored: marks.Marked = field(default_factory=marks.Marked)


def _reason(one: plan.Planned) -> str:
    return f"{one.why}: {', '.join(one.kept_by)}" if one.kept_by else one.why


def apply(
    cfg: config.Config,
    db: Any,
    approved: str,
    *,
    held: store.AnswerStore,
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    records: Sequence[session.SessionRecord],
    analysis_roots: Iterable[Path | str],
    home: Path | None = None,
) -> Applied:
    """Plan again on this handle, refuse a moved digest, then remove, finish the files, and settle.

    THE PLAN IS TAKEN AGAIN ON THE WRITE HANDLE, over the phones' answers read
    again from the store, since the approved plan was read on a copy before the
    rehearsal: a moved digest refuses with nothing written. The deletion pass's
    own refusals are asked before a row leaves. With nothing to remove or
    finish, nothing is written, the answers included.
    """
    again = plan_apply(
        cfg, db, declared=declared, registry=registry, records=records,
        history=store.history(held), context=store.read_context(held, cfg),
    )
    if again.digest != approved:
        raise refuse(
            "decision-stale",
            "the collection, its playlists or the phones' answers are not as the approved "
            "plan read them, so nothing was written; run it again and approve what it shows now",
            origin=_ORIGIN,
            detail={"approved": approved, "now": again.digest},
        )
    if not again.anything:
        return Applied()
    from cratekit.deletion import run as deletion_run

    done = (*again.offered, *again.finishing)
    if done:
        deletion_run.assert_files_answerable(cfg, db)
    tagged = vocals.apply_tags(cfg, db, again.voiced)
    marked = marks.apply_marks(
        cfg, db, again.marked,
        made=lambda role, playlist_id: store.record_playlist(held, role, playlist_id, now=timestamp()),
    )
    removal = (
        _remove(cfg, db, again, declared=declared, registry=registry, analysis_roots=analysis_roots)
        if again.offered
        else None
    )
    files = None
    if done:
        try:
            files = deletion_run.finish_removed(
                cfg, db, [one.content_id for one in done], actor=ACTOR, home=home
            )
        except CratekitError as exc:
            if removal is None:
                raise
            raise _removed_then(exc.cause, removal, len(again.offered)) from exc
    sessions = {
        **again.sessions,
        **{one.arrival: removal.session_id for one in again.offered if removal is not None},
    }
    moved = store.settle_pass(
        held,
        applied=[
            store.OffAccount(
                arrival=one.arrival,
                content_id=one.content_id,
                artist=one.dealt.artist,
                title=one.dealt.title,
                location=one.dealt.location,
                session_id=sessions[one.arrival],
            )
            for one in done
        ],
        settled=[
            *((one.arrival, answers.State(one.answer), _reason(one)) for one in again.settled),
            *((one.arrival, answers.State.APPLIED, "") for one in again.voiced.applied),
            *((one.arrival, answers.State.KEPT, plan.MARKED_WHY) for one in again.marking),
            *((one.arrival, answers.State(one.answer), _reason(one)) for one in again.voiced.settled),
        ],
        now=timestamp(),
    )
    return Applied(
        removal=removal, files=files, applied=done,
        settled=again.settled + again.voiced.settled, finished=again.finishing,
        undone=tuple((one.dealt, sessions[one.arrival]) for one in done if one.arrival in moved),
        voiced=again.voiced.applied, tagged=tagged, marking=again.marking, mirrored=marked,
    )


def _removed_then(inner: Any, removal: removed.Removed, count: int) -> CratekitError:
    """A refusal met after rows left the collection, said with the removal it followed."""
    return refuse(
        inner.reason,
        f"{count} disliked row(s) left the collection (session {removal.session_id}), and then "
        f"their files could not be finished: {inner.message}; their answers still wait, so "
        f"running crate swipe apply again finishes them",
        remedy=inner.remediation.remedy,
        steps=inner.remediation.steps,
        origin=_ORIGIN,
        detail={**dict(inner.detail), "session_id": removal.session_id},
        inner=inner,
    )


# The rehearsal


def _rehearse_in(
    cfg: config.Config,
    area: rehearsal.Area,
    live: ApplyPlan,
    *,
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    records: Sequence[session.SessionRecord],
    history: Sequence[answers.Recorded],
    analysis_roots: Iterable[Path | str],
    context: rules.Context | None = None,
) -> dict[str, Any]:
    """Plan on the area's copy, compare, remove there with the state redirected, check the copy."""
    db = rb_writer.open_db(area.database, require_closed=True, cfg=area.cfg)
    try:
        # THE LIVE CONFIGURATION PLANS, so the two plans differ only in the database.
        there = plan_apply(
            cfg, db, declared=declared, registry=registry, records=records, history=history,
            context=context,
        )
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
            tagged = vocals.apply_tags(area.cfg, db, there.voiced)
            # The copy's playlists are never recorded: the store is the live library's.
            marked = marks.apply_marks(area.cfg, db, there.marked)
            done = (
                _remove(
                    area.cfg, db, there, declared=declared, registry=registry,
                    analysis_roots=analysis_roots,
                )
                if there.offered
                else None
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
        "rows deleted": sum(done.deleted.values()) if done is not None else 0,
        "memberships renumbered": done.renumbered if done is not None else 0,
        "vocal tags added": tagged["written"],
        "liked and disliked added": marked.added,
        "liked and disliked removed": marked.removed,
        "integrity": "ok",
    }


def rehearse(cfg: config.Config, run_id: str, live: ApplyPlan, **planned: Any) -> dict[str, Any]:
    """Apply the live plan's removal to a scratch area's copy first; any failure or difference refuses.

    NOTHING LIVE IS WRITTEN, witnessed before and after. A pass that removes no
    row has nothing to rehearse and says so. A failure keeps the area and names it.
    """
    if not live.offered and not live.voiced.writes and not live.marked.writes:
        return {
            "rehearsed": False,
            "why": "no row leaves the collection, no tag is added and Liked and Disliked stay as "
            "they are on this pass",
        }
    before = rehearsal.witness(cfg, ())
    area = rehearsal.open_area(cfg, run_id)
    kept = [str(path) for path in area.paths]
    try:
        facts = _rehearse_in(cfg, area, live, **planned)
    except CratekitError as exc:
        rehearsal.assert_untouched(before, kept=area.paths)
        inner = exc.cause
        raise refuse(
            inner.reason,
            f"{inner.message}; the rehearsal stopped before anything live was written, and "
            f"its area is kept at {', '.join(kept)}",
            remedy=inner.remediation.remedy,
            steps=inner.remediation.steps,
            origin=_ORIGIN,
            detail={**dict(inner.detail), "rehearsal_area": kept},
            inner=inner,
        ) from exc
    except Exception as exc:
        rehearsal.assert_untouched(before, kept=area.paths)
        raise refuse(
            "internal-error",
            f"the rehearsal failed ({exc}) before anything live was written; its area is "
            f"kept at {', '.join(kept)}",
            origin=_ORIGIN,
            detail={"rehearsal_area": kept},
        ) from exc
    rehearsal.assert_untouched(before, kept=area.paths)
    rehearsal.remove(area)
    return {"rehearsed": True, **facts, "area removed": True}


__all__ = [
    "ACTOR", "Applied", "ApplyPlan", "FINISH", "STOPPED", "WORKFLOW", "apply", "identity",
    "plan_apply", "rehearse", "removed_by_swipe", "undone_after_removal", "waiting_work",
]
