"""What ``crate swipe apply`` does with each row's standing dislike, in the order that makes a stopped run safe (U991).

THE PLAN IS ``swipe plan``'s (U990), with one more answer: a dislike whose row a
recorded ``swipe apply`` removal took out FOR THAT VERY ANSWER is to FINISH,
since a run that stopped after its removal committed owes the rest. One digest
covers both, and the gate binds it.

THE SWIPED UP ROWS (U992) are planned by :mod:`cratekit.swipe.favourites`, and
THE STANDING VOCALS ANSWERS (U999) by :mod:`cratekit.swipe.vocals`, into the
same plan and the same digest, behind the same gate: no second gate and no
second writer. THE GENRES CHOSEN ON THE PHONE (U1000) are planned by
:mod:`cratekit.swipe.genres` through ``tag set``'s own planner the same way,
and THE ENERGY BANDS CHOSEN (U1024) by :mod:`cratekit.swipe.energies` through
``organize mirror-edits``' band move.
So are Liked and Disliked (U1003), by :mod:`cratekit.swipe.marks`: a dislike
the settings or its phone's cap only let mark removes nothing, joins Disliked
and settles ``kept`` with the marked reason. The settings and the caps are read
when the pass plans, and again on the write handle, so a cap lowered while an
answer waits governs it.

THE ORDER, each step one the next run can tell it reached:

0. the vocal My Tags each applied vocals answer adds, or a No vocals answer
   takes off (R-2277), through the write layer's guarded commit, and read back; a row this pass removes gets none,
   and a run that stops after it plans those rows as already tagged; then the
   favourites placed through the backfill's writer on this handle, read back,
   before any row leaves, so the removal's renumbering cannot move the
   placement's own digest; a run that stops after it plans those rows as
   already placed and settles them; then each genre chosen written by ``tag
   set``'s own writer on this handle, the file then the row, read back, BEFORE
   ANY ROW LEAVES, so a refusal of ``tag set``'s stops the pass with nothing
   removed; a run that stops after it finds those rows already carrying the
   genre and settles them; then each energy band chosen moved by
   ``mirror-edits``' writer on this handle, the file's level and hand mark then
   the memberships, read back, before any row leaves; a run that stops after it
   finds those rows already in the band and marked, and settles them; then Liked and Disliked made where needed and given
   their rows in one commit, their departing rows taken out in a second, read
   back (U1003), after the placement so a playlist made at the root cannot
   move its digest; a run that stops after it plans the memberships as they
   now are;
1. the offered rows leave the collection through ``sync removed``'s guarded
   commit (:func:`cratekit.sync.removed.commit_removal`), its session record
   naming each row with the answer that removed it;
2. each removed or finishing row's file goes to its volume's Trash and its
   version is tombstoned, through the deletion pass's own plan and checks
   (:func:`cratekit.deletion.run.finish_removed`); a file the move refuses stays
   where it is and is said, and ``delete review`` offers it as any removed row's;
3. the answers are settled in one transaction: each applied one with the record
   of its version to come off the account's playlists, each placed favourite
   and each vocals answer ``applied``, each genre and each energy band whose
   file read back ``applied``, each kept or no effect one with its reason. A ``left`` answer,
   and a genre whose file did not take, stays waiting.

The genre folders' Favorites are added by :func:`genre_half` after the write
handle closes, as ``crate favorites add`` adds them: a skip is said, never a
failure, and ``crate favorites refresh`` adds what is owed.

A run that stops after step 1 or 2 plans again, finds those rows gone and
named, and finishes them. NOTHING IS UNLINKED, by any path here.

THE REHEARSAL (:func:`rehearse`) applies the tags, the placement and the removal to a scratch area's copy of
the database first, the library state redirected, and refuses unless the plan
made there equals the live one; the live database is witnessed untouched before
and after. The genre and energy writes are planned there and compared, never
written there, since the first write of each is the file itself.

Layer: modules. The verb hands :func:`plan_apply` a read only copy and
:func:`apply` a handle opened to write.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from cratekit.cli.output import digest_of, timestamp
from cratekit.core import config, locations, rb_writer, session, taxonomy, tree_registry
from cratekit.core.cause import CratekitError, refuse
from cratekit.favorites import add, backfill, placement
from cratekit.intake import file_steps, rehearsal
from cratekit.swipe import (
    answers,
    energies,
    favourites,
    genres,
    left,
    marks,
    plan,
    rules,
    store,
    vocals,
)
from cratekit.sync import removed
from cratekit.write import genre_favorites, trees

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
    """The swipe plan, the rows a stopped run left to finish, the favourites, and one digest over all."""

    swiped: plan.SwipePlan = field(default_factory=plan.SwipePlan)
    #: Each standing favorite and its placement (U992).
    favoured: favourites.FavouritePlan = field(default_factory=favourites.FavouritePlan)
    finishing: tuple[plan.Planned, ...] = ()
    #: Each standing vocals answer and the tags it adds (U999).
    voiced: vocals.VocalPlan = field(default_factory=vocals.VocalPlan)
    #: Liked and Disliked (U1003).
    marked: marks.MarkPlan = field(default_factory=marks.MarkPlan)
    #: Each standing genre answer and ``tag set``'s plan for each genre chosen (U1000).
    genred: genres.GenrePlan = field(default_factory=genres.GenrePlan)
    #: Each standing energy answer and its band move (U1024).
    energised: energies.EnergyPlan = field(default_factory=energies.EnergyPlan)
    #: The removal session that took each finishing row, by arrival.
    sessions: Mapping[int, str] = field(default_factory=dict)
    #: U1002. Each row leaving that is a favourite as ``sync favorites`` reads one,
    #: recorded with its version so ``swipe unheart`` takes its heart off the account.
    leaving_favourites: frozenset[str] = frozenset()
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
        """Whether a row leaves the collection, a removed one is finished, a favourite or a
        vocals answer is applied, a genre chosen is written, a dislike is marked or Liked or
        Disliked changes: all a pass writes for. A favourite already placed, or a vocals answer
        that adds no tag, is still applied."""
        return bool(
            self.offered or self.finishing or self.favoured.placed or self.voiced.applied
            or self.genred.placed or self.energised.placed or self.marking or self.marked.writes
        )

    @property
    def answers(self) -> tuple[plan.Planned, ...]:
        """Every answer the pass shows: the swipe plan's, then each finishing one it does not hold."""
        held = {one.arrival for one in self.swiped.answers}
        return (
            self.swiped.answers
            + tuple(one for one in self.finishing if one.arrival not in held)
            + self.favoured.answers
            + self.voiced.answers
            + self.voiced.replaced
            + self.genred.answers
            + self.genred.replaced
            + self.energised.answers
            + self.energised.replaced
        )

    def action(self, one: plan.Planned) -> str:
        """The answer as the screen shows it."""
        return FINISH if one.arrival in self.sessions else one.answer


#: Why an answer writes nothing that holds for one pass alone: its row leaves on it, or its
#: genre is written on it.
THIS_PASS: frozenset[str] = frozenset({energies.GENRE_TOO, genres.DISLIKED, vocals.REMOVED_HERE})


_SWIPE_RESTS = frozenset({left.DATABASE, left.KEEP, left.RULE})

#: What each reason an answer is left or kept for rests on, the only things whose change
#: could let a pass act on it (U1230); one not here rests on everything.
RESTS: Mapping[str, frozenset[str]] = {
    plan.NOT_SHOWN: frozenset(),
    plan.TWO_ROWS: _SWIPE_RESTS, plan.NOT_ITS_FILE: _SWIPE_RESTS,
    plan.IN_YOURS: _SWIPE_RESTS, plan.UNMEASURED: _SWIPE_RESTS,
    genres.UNDECLARED: frozenset({left.TAXONOMY}),
    genres.MULTI_VALUED: frozenset({left.FILE}), genres.UNREADABLE: frozenset({left.FILE}),
    energies.UNREADABLE: frozenset({left.FILE}), energies.NO_GENRE: frozenset({left.FILE}),
    energies.NO_SPLIT: frozenset({left.FILE, left.TAXONOMY}),
    energies.NO_PEAK: frozenset({left.FILE, left.TAXONOMY}),
    energies.NO_LEVEL: frozenset({left.FILE, left.TAXONOMY}),
    vocals.TAKEN_OFF: frozenset({left.DATABASE}),
}


def _rests(why: str) -> frozenset[str]:
    """What ``why`` rests on, a reason that names more after it by its own words."""
    return next((rests for said, rests in RESTS.items() if why.startswith(said)), left.EVERYTHING)


def left_waiting(planned: ApplyPlan, history: Iterable[answers.Recorded]) -> dict[int, left.Left]:
    """Each waiting answer this plan writes nothing for, by arrival, and why (U1230): one left,
    kept or of no effect, and the other phones' same swipes of its row, which go with it.

    What the status leaves out of its count, since a review of it alone would open on
    nothing, and names beside the answer. One held back only by what THIS pass does to its
    row (:data:`THIS_PASS`) is not here: that work is itself what a review opens on, and an
    undo or a refusal of it leaves the answer to the next pass; :func:`left_by_removal`
    says it once the row has left.
    """
    found: dict[int, left.Left] = {}
    favouring = favourites.favouring_answers(history)
    for one in planned.answers:
        if planned.action(one) not in (plan.LEFT, plan.KEPT, plan.NO_EFFECT) or one.why in THIS_PASS:
            continue
        beside = (
            tuple(other.arrival for other in favouring.get(one.content_id, ()))
            if one.dealt.kind is answers.Kind.FAVORITE else one.joined
        )
        for arrival in (one.arrival, *beside):
            found[arrival] = left.Left(
                f"{one.answer}, {_reason(one)}",
                # R-3366: of the no effect reasons, a person's change in rekordbox ends this one alone.
                frozenset() if one.answer == plan.NO_EFFECT and one.why != vocals.TAKEN_OFF
                else _rests(one.why),
            )
    return found


def left_by_removal(
    planned: ApplyPlan, history: Iterable[answers.Recorded]
) -> dict[int, left.Left]:
    """Each answer still waiting of a row the pass that applied ``planned`` took out, which no
    pass writes for now (U1230): an unattended pass reads the swipes alone, so a genre, an
    energy or a vocals answer of the row would else wait for a person with nothing to do."""
    gone = {one.content_id for one in (*planned.offered, *planned.finishing)}
    return {
        one.arrival: left.Left(f"{plan.NO_EFFECT}, {plan.ALREADY_REMOVED}")
        for one in history
        if one.state is answers.State.WAITING and one.answer.content_id in gone
        and one.answer.kind in (answers.Kind.GENRE, answers.Kind.ENERGY, answers.Kind.VOCALS)
    }


def identity(planned: ApplyPlan) -> dict[str, Any]:
    """What the digest covers: the swipe plan's own, and each finishing answer with its session."""
    return {
        "kind": "swipe-apply",
        "plan": plan.identity(planned.swiped),
        "finishing": [
            {"arrival": one.arrival, "content_id": one.content_id, "session": planned.sessions[one.arrival]}
            for one in planned.finishing
        ],
        "favourites": favourites.identity(planned.favoured),
        "vocals": vocals.identity(planned.voiced),
        "marks": marks.identity(planned.marked),
        "genres": genres.identity(planned.genred),
        # Only where an energy answer is in play (U1024), so a pass with none
        # digests as before.
        **({"energies": energies.identity(planned.energised)}
           if planned.energised.answers or planned.energised.replaced else {}),
        "leaving_favourites": sorted(planned.leaving_favourites),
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


def files_removed(cfg: config.Config, records: Iterable[session.SessionRecord]) -> frozenset[str]:
    """Each file a recorded ``swipe apply`` removal took a row out for, as this machine spells it (R-2971).

    A path the prefix map does not reach names no file here, so it is left out.
    """
    rules = trees.prefix_rules(cfg)
    found = (
        locations.resolve_recorded_path(
            str((row.get("columns") or {}).get("FolderPath") or ""),
            root=cfg.library.root, prefix_map=rules,
        ).path
        for record in records
        if record.workflow == WORKFLOW
        for row in (record.detail.get(RECORDED_REMOVALS_KEY) or {}).get("rows") or ()
    )
    return frozenset(locations.norm_for_compare(path) for path in found if path)


def _gone(db: Any, content_id: str) -> bool:
    """Whether the row is out of the collection, as ``swipe plan`` reads it."""
    row = db.get_content(ID=content_id)
    return row is None or bool(trees.soft_delete_marker(row))


def favourites_among(
    db: Any, declared: taxonomy.Taxonomy, content_ids: Iterable[str], *, placing: Iterable[str] = ()
) -> frozenset[str]:
    """The rows among these whose heart comes off with them (U1002): each a favourite as
    ``sync favorites`` reads one, Pink, Blue or Purple or a member of All Favorites, named by a title that no
    favourite the library keeps shares under the same folded artist.

    EVERY DOUBT KEEPS THE HEART. A colour or a home that cannot be read names no
    favourite, and a favourite that stays under the same name may be the same
    recording, whose heart the account must keep. ``placing`` is the rows this
    pass makes favourites, which the handle does not show as such yet.
    """
    wanted = {str(one) for one in content_ids}
    if not wanted:
        return frozenset()
    from cratekit.favorites import colour  # noqa: PLC0415 - read only when a row leaves

    try:
        every = set(colour.favourite_content_ids(db))
    except CratekitError:
        every = set()
    try:
        home = placement.resolve_home(db, placement.source_name(declared)).source_id
    except CratekitError:
        home = ""
    if home:
        every.update(
            str(getattr(row, "ContentID", "") or "")
            for row in db.get_playlist_songs()
            if str(getattr(row, "PlaylistID", "") or "") == home
            and not rb_writer.membership_removed(row)
        )
    kept = {_named(db, one) for one in (every | {str(one) for one in placing}) - wanted} - {None}
    return frozenset(
        one for one in wanted & every if (name := _named(db, one)) is not None and name not in kept
    )


def _named(db: Any, content_id: str) -> tuple[str, str] | None:
    """A row's folded artist and title, or None when the title folds to nothing. An artist
    that folds to nothing is compared as nothing, so it agrees only with another row that
    names none."""
    from cratekit.acquire import match  # noqa: PLC0415

    row = db.get_content(ID=content_id) if content_id else None
    if row is None:
        return None
    artist = match.fold(str(getattr(row, "ArtistName", "") or ""))
    title = match.fold(str(getattr(row, "Title", "") or ""))
    return (artist, title) if title else None


def removed_favourites(records: Iterable[session.SessionRecord]) -> frozenset[int]:
    """Each arrival a recorded ``swipe apply`` removal names as a favourite when it left (U1002),
    so a row a stopped pass took out is recorded as one when the next pass finishes it."""
    return frozenset(
        row["arrival"]
        for record in records
        if record.workflow == WORKFLOW
        for row in (record.detail.get(RECORDED_REMOVALS_KEY) or {}).get("rows") or ()
        if isinstance(row.get("arrival"), int) and row.get("favourite") is True
    )


def plan_apply(
    cfg: config.Config,
    db: Any,
    *,
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    records: Sequence[session.SessionRecord],
    history: Sequence[answers.Recorded],
    context: rules.Context | None = None,
    remake: bool = False,
    mirror: bool = True,
) -> ApplyPlan:
    """The swipe plan over the standing dislikes, and the rows a stopped pass left to finish. Reads only.

    ``context`` is the settings, caps and recorded playlists as they stand now
    (U1003); none is the shipped values with no phone capped. ``mirror`` False
    plans no Liked or Disliked write, for an unattended pass, whose writes
    CLAUDE.md limits to removals and favourites: its marked dislikes settle,
    and the next pass with a person at the gate gives Disliked its rows.

    A ROW IS FINISHED BY THE ANSWER ITS REMOVAL NAMES, while that answer still
    waits and the row is still out of the collection, whatever answer now
    stands on the row: a later dislike from another phone is then no effect.
    """
    context = context or rules.Context()
    named = removed_by_swipe(records)
    swiped = plan.plan_swipe(
        cfg, db, dislikes=plan.waiting_dislikes(history), context=context,
        # A dislike a removal names is finished by its own answer, never joined (U1058).
        joined={
            arrival: kept for arrival, joined in plan.joined_dislikes(history).items()
            if (kept := tuple(one for one in joined if one not in named))
        },
    )
    standing = {one.arrival: one for one in swiped.answers}
    finishing = tuple(
        standing.get(one.arrival)
        or plan.Planned(arrival=one.arrival, dealt=one.answer, answer=plan.NO_EFFECT, why=plan.ALREADY_REMOVED)
        for one in history
        if one.state is answers.State.WAITING
        and named.get(one.arrival, ("",))[0] == one.answer.content_id
        and _gone(db, one.answer.content_id)
    )
    favoured = favourites.plan_favourites(
        cfg, db, declared=declared, favourites=favourites.waiting(history),
        history=history, context=context,
    )
    leaving = [one.content_id for one in (*swiped.offered, *finishing)]
    voiced = vocals.plan_vocals(cfg, db, history=history, removing=leaving)
    genred = genres.plan_genres(
        cfg, db, declared=declared, registry=registry, history=history, removing=leaving,
    )
    energised = energies.plan_energies(
        cfg, db, declared=declared, registry=registry, history=history, removing=leaving,
        genred=[one.content_id for one in genred.placed], voiced=voiced,
    )
    marked = marks.MarkPlan() if not mirror else marks.plan_marks(
        db, history=history, context=context,
        marking=[one.arrival for one in swiped.answers if one.answer == plan.MARKED],
        leaving=[one.content_id for one in (*swiped.offered, *finishing)],
        remake=remake,
    )
    unsigned = ApplyPlan(
        swiped=swiped,
        favoured=favoured,
        finishing=finishing,
        voiced=voiced,
        marked=marked,
        genred=genred,
        energised=energised,
        sessions={one.arrival: named[one.arrival][1] for one in finishing},
        leaving_favourites=favourites_among(
            db, declared, (one.content_id for one in swiped.offered),
            placing=(one.content_id for one in favoured.placed),
        )
        | {one.content_id for one in finishing if one.arrival in removed_favourites(records)},
    )
    return replace(unsigned, digest=digest_of(identity(unsigned)))


#: What an unattended pass plans (U994): the four swipes and an undo; never a
#: vocals answer, a genre chosen or an energy band chosen (U1024), which wait for
#: a person at the gate.
UNATTENDED_KINDS: frozenset[answers.Kind] = frozenset(answers.SWIPES | {answers.Kind.UNDO})


def unattended(history: Sequence[answers.Recorded]) -> tuple[answers.Recorded, ...]:
    """The answers an unattended pass may apply, in the order given (U994)."""
    return tuple(one for one in history if one.answer.kind in UNATTENDED_KINDS)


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
    """Whether a standing dislike, favorite, vocals answer, genre or energy band chosen waits, an answer a
    stopped pass's removal names still waits, or Liked or Disliked may need a change: one is
    recorded, or a standing answer would put a row in one (U1003). A verified genre alone never
    makes a pass."""
    named = removed_by_swipe(records)
    context = context or rules.Context()
    return (
        bool(
            plan.waiting_dislikes(history) or favourites.waiting(history) or vocals.standing(history)
            or genres.to_write(history) or energies.waiting(history)
        )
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
            # U1002. Read again by the pass that finishes this row, should this one stop.
            "favourite": one.content_id in planned.leaving_favourites,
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


def _place(
    cfg: config.Config,
    db: Any,
    planned: ApplyPlan,
    *,
    declared: taxonomy.Taxonomy,
    analysis_roots: Iterable[Path | str],
) -> backfill.Backfilled | None:
    """Step 0: the favourites placed through the backfill's writer on this handle, and read back.

    The backfill plans again on this handle and refuses a digest that moved.
    A placement that writes nothing, every row already placed, writes nothing here.
    """
    if not planned.favoured.writes:
        return None
    done = backfill.apply(
        cfg, db, planned.favoured.added.placed, source=placement.source_name(declared),
        analysis_roots=analysis_roots,
    )
    backfill.assert_read_back(done)
    return done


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
    #: The favourites applied, and the placement's write, None when nothing was written (U992).
    favoured: tuple[plan.Planned, ...] = ()
    placed: backfill.Backfilled | None = None
    #: The favourites plan, whose genre adds :func:`genre_half` makes.
    added: add.AddPlan | None = None
    #: The favourites placed whose answer an undo settled while the pass ran.
    unfavoured: tuple[plan.Planned, ...] = ()
    #: The vocals answers applied, and the tags written and already carried (U999).
    voiced: tuple[plan.Planned, ...] = ()
    tagged: Mapping[str, int] = field(default_factory=dict)
    #: The dislikes marked, and what Liked and Disliked gained and lost (U1003).
    marking: tuple[plan.Planned, ...] = ()
    mirrored: marks.Marked = field(default_factory=marks.Marked)
    #: What ``tag set``'s writer did with each genre chosen (U1000).
    genred: genres.GenresWritten = field(default_factory=genres.GenresWritten)
    #: What ``mirror-edits``' writer did with each energy band chosen (U1024).
    energised: energies.EnergiesWritten = field(default_factory=energies.EnergiesWritten)


def _reason(one: plan.Planned) -> str:
    return f"{one.why}: {', '.join(one.kept_by)}" if one.kept_by else one.why


def _with_joined(settled: Iterable[plan.Planned]) -> list[tuple[int, answers.State, str]]:
    """Each settled dislike's state and reason, and the same for every dislike joined to it (U1058)."""
    return [
        (arrival, answers.State(one.answer), _reason(one))
        for one in settled for arrival in (one.arrival, *one.joined)
    ]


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
    remake: bool = False,
    mirror: bool = True,
    by: tuple[str, str] | None = None,
    only_swipes: bool = False,
) -> Applied:
    """Plan again on this handle, refuse a moved digest, then remove, finish the files, and settle.

    THE PLAN IS TAKEN AGAIN ON THE WRITE HANDLE, over the phones' answers read
    again from the store, since the approved plan was read on a copy before the
    rehearsal: a moved digest refuses with nothing written. The deletion pass's
    own refusals are asked before a row leaves. With nothing to remove or
    finish, no favourite or vocals answer to apply, no genre chosen to write and
    nothing to mark or mirror into Liked or Disliked, nothing is written, the
    answers included. ``remake`` makes a recorded Liked or Disliked that is gone
    again (U1003).

    ``only_swipes`` replans over :func:`unattended`'s answers, as the approved
    plan was made (U994); ``by``, the run and its gate's actor, is kept beside
    each answer applied.
    """
    read = store.history(held)
    again = plan_apply(
        cfg, db, declared=declared, registry=registry, records=records,
        history=unattended(read) if only_swipes else read,
        context=store.read_context(held, cfg), remake=remake, mirror=mirror,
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
        # The Trash each leaving file would move into is asked here too (U1036).
        deletion_run.assert_files_answerable(
            cfg, db, content_ids=[one.content_id for one in done], home=home
        )
    tagged = vocals.apply_tags(cfg, db, again.voiced)
    placed = _place(cfg, db, again, declared=declared, analysis_roots=analysis_roots)
    try:
        genred = (
            genres.apply_genres(cfg, db, again.genred, declared=declared, analysis_roots=analysis_roots)
            if again.genred.writes
            else genres.GenresWritten()
        )
        energised = energies.apply_energies(
            cfg, db, again.energised, declared=declared, registry=registry
        )
        marked = marks.apply_marks(
            cfg, db, again.marked,
            made=lambda role, playlist_id: store.record_playlist(held, role, playlist_id, now=timestamp()),
        )
        removal = (
            _remove(cfg, db, again, declared=declared, registry=registry, analysis_roots=analysis_roots)
            if again.offered
            else None
        )
    except CratekitError as exc:
        if placed is None:
            raise
        raise _placed_then(exc.cause, placed, len(again.favoured.placed)) from exc
    sessions = {
        **again.sessions,
        **{one.arrival: removal.session_id for one in again.offered if removal is not None},
    }
    files = None
    if done:
        try:
            files = deletion_run.finish_removed(
                cfg, db, [one.content_id for one in done], actor=ACTOR, home=home,
                noting=file_steps.leaving(cfg, {one.content_id: sessions[one.arrival] for one in done}),
            )
        except CratekitError as exc:
            if removal is None:
                # Only finishing rows, but favourites placed: their session is named (U994).
                if placed is None:
                    raise
                raise _placed_then(exc.cause, placed, len(again.favoured.placed)) from exc
            raise _removed_then(exc.cause, removal, len(again.offered)) from exc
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
                favourite=one.content_id in again.leaving_favourites,
            )
            for one in done
        ],
        settled=[
            # U1058: each other dislike of a row, settled with the one that stands.
            *((arrival, answers.State.APPLIED, plan.JOINED_WHY) for one in done for arrival in one.joined),
            *_with_joined(again.settled),
            *((one.arrival, answers.State.APPLIED, "") for one in again.favoured.placed),
            # U1066: each other phone's favourite of a placed row, its person recorded with it.
            *((arrival, answers.State.APPLIED, favourites.JOINED_WHY)
              for one in again.favoured.placed for arrival in again.favoured.joined_of(one.content_id)),
            *((one.arrival, answers.State(one.answer), _reason(one)) for one in again.favoured.settled),
            *((one.arrival, answers.State.APPLIED, "") for one in again.voiced.applied),
            *((arrival, answers.State.KEPT, plan.MARKED_WHY)
              for one in again.marking for arrival in (one.arrival, *one.joined)),
            *((one.arrival, answers.State(one.answer), _reason(one)) for one in again.voiced.settled),
            *((one.arrival, answers.State.APPLIED, "") for one in genred.applied),
            *((one.arrival, answers.State(one.answer), one.why) for one in again.genred.settled),
            *((one.arrival, answers.State.APPLIED, "") for one in energised.applied),
            *((one.arrival, answers.State(one.answer), one.why) for one in again.energised.settled),
        ],
        now=timestamp(),
        by=by,
        favoured=[
            (one.arrival, one.content_id, again.favoured.people_of(one.content_id))
            for one in again.favoured.placed
        ],
    )
    return Applied(
        removal=removal, files=files, applied=done,
        settled=(
            again.settled + again.favoured.settled + again.voiced.settled + again.genred.settled
            + again.energised.settled
        ),
        finished=again.finishing,
        undone=tuple((one.dealt, sessions[one.arrival]) for one in done if one.arrival in moved),
        favoured=again.favoured.placed, placed=placed, added=again.favoured.added,
        unfavoured=tuple(one for one in again.favoured.placed if one.arrival in moved),
        voiced=again.voiced.applied, tagged=tagged, genred=genred, energised=energised,
        marking=again.marking,
        mirrored=marked,
    )


def genre_half(
    cfg: config.Config,
    done: Applied,
    *,
    declared: taxonomy.Taxonomy,
    analysis_roots: Iterable[Path | str],
) -> genre_favorites.AdditiveOutcome | None:
    """The genre folders' Favorites for the favourites placed, through a write handle of their
    own, ONCE THE PASS'S HANDLE IS CLOSED, as ``crate favorites add`` adds them, and read back.

    None when no favourite was applied or the plan said the genre half adds nothing.
    """
    if not done.favoured or done.added is None or not done.added.genre_runs:
        return None
    outcome = genre_favorites.refresh_additive(cfg, declared, analysis_roots=analysis_roots)
    if outcome.refreshed is not None:
        genre_favorites.assert_read_back(outcome.refreshed)
    return outcome


def _placed_then(inner: Any, placed: backfill.Backfilled, count: int) -> CratekitError:
    """A refusal met after the favourites were placed, said with the placement it followed."""
    return refuse(
        inner.reason,
        f"{count} swiped up track(s) placed as favourites (session {placed.session_id}), and "
        f"then the genres chosen could not be written or the disliked rows could not be "
        f"removed: {inner.message}; every answer still "
        f"waits, so running crate swipe apply again finishes them",
        remedy=inner.remediation.remedy,
        steps=inner.remediation.steps,
        origin=_ORIGIN,
        detail={**dict(inner.detail), "favourites_session": placed.session_id},
        inner=inner,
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
    remake: bool = False,
    mirror: bool = True,
) -> dict[str, Any]:
    """Plan on the area's copy, compare, remove there with the state redirected, check the copy."""
    db = rehearsal.open_copy(area)
    try:
        # THE LIVE CONFIGURATION PLANS, so the two plans differ only in the database.
        there = plan_apply(
            cfg, db, declared=declared, registry=registry, records=records, history=history,
            context=context, remake=remake, mirror=mirror,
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
            placed = _place(area.cfg, db, there, declared=declared, analysis_roots=analysis_roots)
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
        "favourites placed": len(there.favoured.added.placed.hearts) if placed is not None else 0,
        "vocal tags added": tagged["written"],
        "vocal tags taken off": tagged["removed"],
        "liked and disliked added": marked.added,
        "liked and disliked removed": marked.removed,
        "genres compared, not written there": len(there.genred.placed),
        "energy bands compared, not written there": len(there.energised.placed),
        "integrity": "ok",
    }


def rehearse(cfg: config.Config, run_id: str, live: ApplyPlan, **planned: Any) -> dict[str, Any]:
    """Apply the live plan's placement and removal to a scratch area's copy first; any failure or
    difference refuses.

    NOTHING LIVE IS WRITTEN, witnessed before and after. A pass that removes no
    row, places no favourite, adds or takes off no tag and writes no genre has nothing to
    rehearse and says so. A failure keeps the area and names it.
    """
    if not (
        live.offered or live.favoured.writes or live.voiced.writes or live.genred.writes
        or live.energised.writes or live.marked.writes
    ):
        return {
            "rehearsed": False,
            "why": (
                "no row leaves the collection, no favourite is written, no tag is added or taken "
                "off, no genre or energy band is written and Liked and Disliked stay as they are on this pass"
            ),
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
    "ACTOR", "Applied", "ApplyPlan", "FINISH", "STOPPED", "WORKFLOW", "apply", "files_removed",
    "genre_half", "UNATTENDED_KINDS", "identity", "left_by_removal", "left_waiting", "plan_apply", "rehearse", "removed_by_swipe", "unattended",
    "undone_after_removal", "waiting_work",
]
