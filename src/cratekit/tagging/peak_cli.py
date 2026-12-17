"""``crate tag peak ROW...``: mark chosen tracks Peak by hand, or clear the mark (U1125).

The engine is :mod:`cratekit.tagging.peak`. THE ORDER IS ``tag set``'S: the
scope's shape and a taxonomy with no Peak band refused first, then the backup
acknowledgment, then the plan on a read handle closed before the gate; the
explicit gate over the digest, taking no inline answer, AN EMPTY PLAN STILL
ASKS; only ``apply`` over a plan that writes opens the database to write, takes
the plan again on that handle and refuses ``decision-stale`` if it moved.
``--leave`` holds a row out, in the plan and its digest.

ON THE REHEARSAL RULE (U1092), EVERY WRITE. Each writing row rewrites a file's
tag and moves a membership that was there, so every plan that writes is a
change and needs an equal rehearsal of today's write code: ``--rehearse`` takes
the plan again on a copy of the database in a scratch area of the run's own,
refuses if it is not the live plan, moves the memberships there with every file
left as it is (the copy's rows name the library's own files), checks the copy
and records the digest. The gate shows the requirement and the verdict, and an
apply with no equal rehearsal is refused ``rehearsal-required`` for every actor.

Layer: modules. It names :mod:`cratekit.cli.output` and nothing else from the
command-line layer, for the reason ``adopt.apply_cli`` gives.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from cratekit.cli import output
from cratekit.cli.output import Envelope, approving_actor, confirm_gate, load_config
from cratekit.core import active_taxonomy, config, rb_writer, session, tree_registry
from cratekit.core.cause import Outcome, refuse
from cratekit.intake import rehearsal_rule, rehearsal_verbs
from cratekit.tagging import peak, plan_verbs
from cratekit.tagging.plan_verbs import counted, named, warning

#: The explicit gate a write is asked behind.
CONFIRM_GATE = "tag.peak.confirm"

#: The warnings: nothing to write, what was written and read back, rows left, a
#: place the tree does not hold yet, and a rehearsal made.
NOTHING_TO_WRITE = "peak-nothing-to-write"
PEAK_WRITTEN = "peak-written"
ROWS_LEFT = "peak-rows-left"
NOT_IN_TREE = "peak-not-in-tree"
REHEARSED = "peak-rehearsed"

#: The refusal over the files that did not take, after the rest landed.
UNWRITTEN = "tag-peak-unwritten"

#: The verb as the rehearsal rule records it. Its write is ``organize
#: mirror-edits``' and this package's, beside every package the rule's verbs share.
VERB = rehearsal_verbs.Verb(
    name="tag peak",
    rehearse="crate tag peak, the same rows and flags, with --rehearse",
    sources=(*rehearsal_verbs.WRITE_SOURCES, "organize", "tagging"),
)

#: What the majority refusal says cannot be done until a prefix rule exists.
_BLOCKED = "no named row's file can be read to carry the mark"

_ORIGIN = ("tagging", "peak_cli")


def build(parser, entry) -> None:
    """Declare the verb: the rows by identifier or playlist, ``--clear``, and ``--rehearse``."""
    del entry
    parser.add_argument(
        "rows", nargs="*", default=[], metavar="ROW",
        help="a row to mark Peak, by content identifier; name as many as you like",
    )
    parser.add_argument(
        "--from-playlist", default=None, metavar="PATH",
        help="mark every row of this playlist, named by its path from the top of the "
        "tree, each name joined by ' / ', as 'Sets / Peak Time'; the playlist itself "
        "is only read",
    )
    parser.add_argument(
        "--clear", action="store_true",
        help="take the mark off instead, which returns each row to the band its "
        "energy level names",
    )
    parser.add_argument(
        "--leave", action="append", default=[], metavar="CONTENT_ID",
        help="leave this row as it is; repeat it for each row, and give the same rows "
        "again on the run that rehearses and the run that applies",
    )
    parser.add_argument(
        "--rehearse", action="store_true",
        help="rehearse the plan instead of asking to apply it: take it again on a copy "
        "of the database in a scratch area of this run's own, move the memberships "
        "there, check the copy and record the plan's digest; no file and nothing in "
        "the library is written",
    )
    parser.set_defaults(_handler=tag_peak)


def named_rows(args) -> tuple[list[str], str]:
    """The identifiers named and the playlist path, refused before anything is opened when
    neither names a row."""
    found = [str(one).strip() for one in getattr(args, "rows", None) or () if str(one).strip()]
    playlist = str(getattr(args, "from_playlist", None) or "").strip()
    if not found and not playlist:
        raise refuse(
            "tag-peak-no-rows",
            "tag peak needs the rows to mark: name them by content identifier or with "
            "--from-playlist; nothing was read or written",
            steps=("name the rows, as crate tag peak ROW... or --from-playlist PATH",),
            origin=_ORIGIN,
            detail={},
        )
    return found, playlist


def _payload(plan: peak.PeakPlan) -> dict[str, Any]:
    return plan_verbs.payload(
        plan,
        rows=len(plan.items),
        clear=plan.clear,
        playlist=plan.playlist,
        outcomes=dict(plan.counts),
    )


def _facts(plan: peak.PeakPlan) -> dict[str, Any]:
    """What the gate puts in front of the items: what is asked, the counts, the playlist."""
    facts: dict[str, Any] = {
        "asked": "clear the Peak mark" if plan.clear else "mark Peak",
        "rows": len(plan.items),
        "outcomes": dict(plan.counts),
        "energy levels written": 0,
    }
    if plan.playlist:
        facts["playlist"] = plan.playlist
    return facts


def classify(plan: peak.PeakPlan) -> rehearsal_rule.Classified:
    """Every writing row a change: its file's tag is rewritten or a membership it held moves."""
    said = tuple(
        f"{item.title or item.content_id}: "
        + ", ".join(
            [
                *(("its file's Peak mark",) if item.file_writes else ()),
                *(f"leaves {one}" for one in item.leaves),
                *(f"joins {one}" for one in (*item.joins, *item.makes)),
            ]
        )
        for item in plan.writes
    )
    return rehearsal_rule.Classified(adds=0, changes=len(said), changed=said)


def _title(item: peak.Item) -> str:
    return item.title or item.content_id


def _left(plan: peak.PeakPlan) -> list[dict[str, str]]:
    """The warning, on every path, naming the rows left and why."""
    left = [item for item in plan.items if item.action in peak.LEFT]
    if not left:
        return []
    return [warning(
        ROWS_LEFT,
        f"{len(left)} of {len(plan.items)} named row(s) were left as they are "
        f"({counted(plan.counts, peak.LEFT)}): "
        + named([f"{_title(item)} ({item.reason})" for item in left]),
    )]


def _waiting(plan: peak.PeakPlan) -> list[dict[str, str]]:
    """The warning naming each place routing files a written row into that the tree lacks."""
    waits = [f"{_title(item)}: {', '.join(item.waits)}" for item in plan.writes if item.waits]
    if not waits:
        return []
    return [warning(
        NOT_IN_TREE,
        f"{len(waits)} row(s) file into a place this write cannot reach, a genre folder "
        f"the tree does not hold yet or a playlist name two playlists there share, so "
        f"each keeps the memberships it has in that folder and crate route resort files "
        f"it once the folder is there: " + named(waits),
    )]


def _advisories(plan: peak.PeakPlan) -> list[dict[str, str]]:
    return [*_left(plan), *_waiting(plan)]


def _nothing(plan: peak.PeakPlan) -> dict[str, str]:
    already = plan.counts[peak.NOT_MARKED if plan.clear else peak.ALREADY]
    return warning(
        NOTHING_TO_WRITE,
        f"no mark is to be written: {already} of {len(plan.items)} named row(s) are "
        f"already {'unmarked' if plan.clear else 'marked Peak'} and filed so, and the "
        f"rest are left",
    )


def _written(plan: peak.PeakPlan, written: peak.Written) -> dict[str, str]:
    did = "took the Peak mark off" if plan.clear else "carry the Peak mark, set by hand,"
    made = f", {len(written.made)} playlist(s) made ({', '.join(written.made)})" if written.made else ""
    return warning(
        PEAK_WRITTEN,
        f"{written.written} row(s) {did} read back from each file, no energy level "
        f"written; {written.joined} membership(s) joined and {written.left} left{made}, "
        f"read back from the database; session {written.session_id} names each file "
        f"with the mark it carried before, and a restore of it puts the memberships "
        f"and each file's mark back",
    )


def _unwritten_refusal(plan: peak.PeakPlan, written: peak.Written):
    """Refuse over the files that did not take, after the rest landed."""
    return refuse(
        UNWRITTEN,
        f"{written.written} row(s) were written, session {written.session_id}; these keep "
        f"their mark and their memberships as they were, because their file did not take "
        f"the write: " + named(list(written.unwritten)),
        steps=(
            "check each named file can be written and is not open elsewhere",
            "run the verb again, which plans what is left",
        ),
        origin=_ORIGIN,
        detail={"unwritten": list(written.unwritten), "session": written.session_id},
    )


def plan_on(cfg: config.Config, db, declared, args, registry=None) -> peak.PeakPlan:
    """The plan the arguments name, off ``db``."""
    found, playlist = named_rows(args)
    return peak.plan(
        cfg,
        db,
        declared,
        tree_registry.read(cfg) if registry is None else registry,
        peak.chosen_rows(db, found, playlist),
        clear=bool(getattr(args, "clear", False)),
        leave=list(getattr(args, "leave", None) or ()),
        playlist=playlist,
    )


def read_plan(cfg: config.Config, declared, args) -> peak.PeakPlan:
    """The plan over the library as it stands, through a handle opened to read and
    closed before this returns. A library mostly under no prefix rule refuses first."""
    with plan_verbs.reading(cfg, _BLOCKED) as db:
        return plan_on(cfg, db, declared, args)


def assert_unchanged(approved: peak.PeakPlan, again: peak.PeakPlan, *, where: str) -> None:
    """Refuse ``decision-stale`` when the plan taken again on ``where`` is not the approved one."""
    if again.digest == approved.digest:
        return
    from cratekit.intake import rehearsal  # noqa: PLC0415 - only to name the lines that differ

    differ = rehearsal.differing(
        rehearsal.lines(peak.identity(again)), rehearsal.lines(peak.identity(approved))
    )
    raise refuse(
        "decision-stale",
        f"the plan taken again on {where} is not the plan the gate showed in "
        f"{len(differ)} line(s), so nothing was written; a line only the new plan has is "
        f"marked -, one only the shown plan has +: " + "; ".join(differ[:5]),
        steps=("run the verb again, read its plan, and answer its gate",),
        origin=_ORIGIN,
        detail={"shown": approved.digest, "now": again.digest, "differs": differ},
    )


def apply_plan(cfg: config.Config, approved: peak.PeakPlan, declared, args) -> peak.Written:
    """Open the database to write, take the plan again on that handle, refuse if it
    moved, then write the files and the memberships and read them back."""
    db = rb_writer.open_db(rb_writer.live_db_path(cfg), require_closed=True, cfg=cfg)
    try:
        again = plan_on(cfg, db, declared, args)
        assert_unchanged(approved, again, where="the handle opened to write")
        return peak.apply(cfg, db, again, declared=declared, registry=tree_registry.read(cfg))
    finally:
        rb_writer.close_db(db)


def _rehearsed_write(approved: peak.PeakPlan, declared, args):
    """The plan's write on a rehearsal's copy: taken again there, compared, the memberships
    moved, no file touched."""

    def write(area_cfg: config.Config, db: Any) -> dict[str, Any]:
        registry = tree_registry.read(area_cfg)
        again = plan_on(area_cfg, db, declared, args, registry)
        assert_unchanged(approved, again, where="the rehearsal's copy of the database")
        done = peak.apply(area_cfg, db, again, declared=declared, registry=registry, files=False)
        return {
            "rows moved": done.written,
            "memberships joined": done.joined,
            "memberships left": done.left,
            "playlists made": list(done.made),
            "file marks compared, not written there": sum(
                1 for item in again.writes if item.file_writes
            ),
        }

    return write


def _rehearse(ctx, cfg: config.Config, plan: peak.PeakPlan, data, declared) -> Envelope:
    """``--rehearse``: the plan moved on a copy and recorded; an idle plan rehearses nothing."""
    if not plan.writes:
        return ctx.envelope(
            data=data, outcome=Outcome.NO_OP, warnings=[_nothing(plan), *_advisories(plan)]
        )
    needed = rehearsal_verbs.requirement(VERB, classify(plan), cfg)
    facts = rehearsal_verbs.rehearse(
        cfg, ctx.run.run_id, VERB, digest=plan.digest,
        plan=[str(item) for item in data["items"]], needed=needed,
        write=_rehearsed_write(plan, declared, ctx.args),
    )
    return ctx.envelope(
        data={**data, "totals": {**data["totals"], "rehearsal": facts}},
        warnings=[
            warning(
                REHEARSED,
                f"the plan was rehearsed on a copy: {facts['rows moved']} row(s) moved, "
                f"{facts['memberships joined']} membership(s) joined and "
                f"{facts['memberships left']} left, read back and the copy checked; no "
                f"file and nothing in the library was written, so run crate tag peak "
                f"again, the same rows and flags without --rehearse, to write it",
            ),
            *_advisories(plan),
        ],
    )


def tag_peak(ctx) -> Envelope:
    """Plan every named row, ask, then write the marks and the memberships and read them back."""
    cfg = load_config(_ORIGIN)
    declared = active_taxonomy.load(cfg)
    spec = confirm_gate(ctx.entry, CONFIRM_GATE, origin=_ORIGIN)
    # REFUSED BEFORE ANY READ: the scope's shape, and a mark no band could file.
    named_rows(ctx.args)
    if not getattr(ctx.args, "clear", False):
        peak.assert_band_declared(declared)
    # BEFORE THE PLAN IS BUILT AND BEFORE THE GATE (R-733).
    session.assert_backup_acknowledged(cfg)

    plan = read_plan(cfg, declared, ctx.args)
    data = _payload(plan)
    if getattr(ctx.args, "rehearse", False):
        return _rehearse(ctx, cfg, plan, data, declared)
    needed = rehearsal_verbs.requirement(VERB, classify(plan), cfg)
    found = rehearsal_verbs.verdict(VERB, plan.digest, needed)
    shown = {**_facts(plan), **rehearsal_verbs.facts(needed, found)}
    if ctx.gate.require(spec, plan=data, context=shown) != "apply":
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=_advisories(plan))
    if not plan.writes:
        return ctx.envelope(
            data=data, outcome=Outcome.NO_OP, warnings=[_nothing(plan), *_advisories(plan)]
        )
    rehearsal_verbs.assert_may_apply(
        VERB, CONFIRM_GATE, found, needed, actor=approving_actor(ctx, spec)
    )
    written = apply_plan(cfg, plan, declared, ctx.args)
    rehearsal_verbs.prove(VERB, ctx.run.run_id, found, needed)
    data["totals"] = {
        **data["totals"], "written": written.written, "read_back": written.read_back,
        "joined": written.joined, "left": written.left, "made": list(written.made),
    }
    answered = ctx.envelope(data=data, warnings=[_written(plan, written), *_advisories(plan)])
    if not written.unwritten:
        return answered
    # A PARTIAL APPLY REFUSES, THROUGH ``from_cause``, its counts and every
    # advisory kept, as ``tag set``'s does.
    refused = output.from_cause(
        verb=ctx.entry.name,
        run_id=ctx.run.run_id,
        started=ctx.started,
        cause=_unwritten_refusal(plan, written).cause,
        schema=ctx.entry.output_schema,
        data=answered.data,
    )
    return replace(refused, warnings=answered.warnings)


__all__ = [
    "CONFIRM_GATE", "NOTHING_TO_WRITE", "NOT_IN_TREE", "PEAK_WRITTEN", "REHEARSED", "ROWS_LEFT",
    "UNWRITTEN", "VERB", "apply_plan", "assert_unchanged", "build", "classify", "named_rows",
    "plan_on", "read_plan", "tag_peak",
]
