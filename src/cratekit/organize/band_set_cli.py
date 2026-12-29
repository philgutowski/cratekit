"""``crate tag energy low|med|high ROW...``: put chosen tracks in an energy band by hand (U1244).

The engine is :mod:`cratekit.organize.band_set`. THE ORDER IS ``tag peak``'S:
the scope's shape and a taxonomy with no three bands refused first, then the
backup acknowledgment, then the plan on a read handle closed before the gate;
the explicit gate over the digest, taking no inline answer, AN EMPTY PLAN STILL
ASKS; only ``apply`` over a plan that writes opens the database to write, takes
the plan again on that handle and refuses ``decision-stale`` if it moved.
``--leave`` holds a row out, in the plan and its digest.

ON THE REHEARSAL RULE, EVERY WRITE (:mod:`cratekit.tagging.rehearsed`, the part
``tag set`` and its kind share): each writing row rewrites a file's tags or moves
a membership that was there. ``--rehearse`` takes the plan again on a copy of
the database and moves the memberships there, every file left as it is, and an
apply no equal rehearsal covers is refused for every actor.

Layer: modules. It names :mod:`cratekit.cli.output` and nothing else from the
command-line layer, for the reason ``adopt.apply_cli`` gives.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from cratekit.cli import output
from cratekit.cli.output import Envelope, confirm_gate, load_config
from cratekit.core import active_taxonomy, config, rb_writer, session, tree_registry
from cratekit.core.cause import Outcome, refuse
from cratekit.intake import rehearsal_verbs
from cratekit.organize import band_set
from cratekit.tagging import peak, plan_verbs, rehearsed
from cratekit.tagging.plan_verbs import counted, named, warning

#: The explicit gate a write is asked behind.
CONFIRM_GATE = "tag.energy.confirm"

#: The warnings: nothing to write, what was written and read back, rows left, places
#: beside the bands the tree lacks, and a rehearsal made.
NOTHING_TO_WRITE = "energy-nothing-to-write"
BAND_WRITTEN = "energy-written"
ROWS_LEFT = "energy-rows-left"
NOT_IN_TREE = "energy-place-not-in-tree"
REHEARSED = "energy-rehearsed"

#: The refusal over the files that did not take, after the rest landed.
UNWRITTEN = "tag-energy-unwritten"

#: The verb as the rehearsal rule records it. Its write is ``organize mirror-edits``'.
VERB = rehearsal_verbs.Verb(
    name="tag energy",
    rehearse="crate tag energy, the same band, rows and flags, with --rehearse",
    sources=(*rehearsed.SOURCES, "organize"),
)

#: What the majority refusal says cannot be done until a prefix rule exists.
_BLOCKED = "no named row's file can be read to carry the energy level"

_ORIGIN = ("organize", "band_set_cli")


def build(parser, entry) -> None:
    """Declare the verb: the band, the rows by identifier or playlist, and ``--rehearse``."""
    del entry
    parser.add_argument("band", choices=band_set.BANDS, help="the energy band to put the rows in")
    parser.add_argument(
        "rows", nargs="*", default=[], metavar="ROW",
        help="a row to put there, by content identifier; name as many as you like",
    )
    parser.add_argument(
        "--from-playlist", default=None, metavar="PATH",
        help="every row of this playlist, named by its path from the top of the tree, each "
        "name joined by ' / ', as 'Sets / Warm Up'; the playlist itself is only read",
    )
    parser.add_argument(
        "--leave", action="append", default=[], metavar="CONTENT_ID",
        help="leave this row as it is; repeat it for each row, and give the same rows "
        "again on the run that rehearses and the run that applies",
    )
    rehearsed.add_flag(parser)
    parser.set_defaults(_handler=tag_energy)


def named_rows(args) -> tuple[list[str], str]:
    """The identifiers named and the playlist path, refused before anything is opened when
    neither names a row."""
    rows = [text for one in args.rows if (text := str(one).strip())]
    playlist = str(args.from_playlist or "").strip()
    if rows or playlist:
        return rows, playlist
    raise refuse(
        "tag-energy-no-rows",
        "tag energy needs the rows to put in the band: name them by content identifier or "
        "with --from-playlist; nothing was read or written",
        steps=(f"name the rows, as crate tag energy {args.band} ROW... or --from-playlist PATH",),
        origin=_ORIGIN,
        detail={},
    )


def _words(args) -> list[str]:
    """The verb with this run's own flags, which a refusal names whole."""
    rows, playlist = named_rows(args)
    return [
        "tag", "energy", args.band, *rows,
        *rehearsed.flags("--from-playlist", [playlist] if playlist else ()),
        *rehearsed.flags("--leave", args.leave),
    ]


def _title(item: band_set.Item) -> str:
    return item.title or item.content_id


def _changes(plan: band_set.BandPlan) -> list[str]:
    """What each writing row changes, in words: every one is a change (U1092)."""
    return [
        f"{_title(item)}: " + ", ".join([
            *((f"its file's energy level to {item.level}, set by hand",) if item.file_writes else ()),
            *(("its Peak mark taken off",) if item.peak_was else ()),
            *(f"leaves {one}" for one in item.leaves),
            *(f"joins {one}" for one in item.joins),
        ])
        for item in plan.writes
    ]


def _facts(plan: band_set.BandPlan) -> dict[str, Any]:
    """What the gate puts in front of the items: the band, the counts, the playlist."""
    return {
        "asked": f"set by hand to {plan.band}",
        "rows": len(plan.items),
        "outcomes": dict(plan.counts),
        "Peak marks taken off": sum(1 for item in plan.writes if item.peak_was),
        **({"playlist": plan.playlist} if plan.playlist else {}),
    }


def _advisories(plan: band_set.BandPlan) -> list[dict[str, str]]:
    """On every path: the rows left and why, and each place beside the bands not in the tree."""
    left = [item for item in plan.items if item.action != band_set.SET]
    waits = [f"{_title(item)} ({', '.join(item.waits)})" for item in plan.writes if item.waits]
    found = []
    if left:
        found.append(warning(
            ROWS_LEFT,
            f"{len(left)} of {len(plan.items)} named row(s) are left as they are "
            f"({counted(plan.counts, band_set.LEFT)}): "
            + named([f"{_title(item)} ({item.reason})" for item in left]),
        ))
    if waits:
        found.append(warning(
            NOT_IN_TREE,
            f"{len(waits)} row(s) also file into a place beside the bands that is not in the "
            f"tree yet, which crate route resort makes: " + named(waits),
        ))
    return found


def _nothing(plan: band_set.BandPlan) -> dict[str, str]:
    return warning(
        NOTHING_TO_WRITE,
        f"nothing is to be written: {plan.counts[band_set.ALREADY]} of {len(plan.items)} named "
        f"row(s) are already in {plan.band}, set by hand, and the rest are left",
    )


def _said_written(plan: band_set.BandPlan, done: peak.Written) -> dict[str, str]:
    return warning(
        BAND_WRITTEN,
        f"{done.written} row(s) are in {plan.band}, set by hand, each file read back; "
        f"{done.joined} membership(s) joined and {done.left} left, read back from the database; "
        f"session {done.session_id} names each file with the level and marks it carried "
        f"before, and a restore of it puts them and the memberships back",
    )


def _unwritten_refusal(plan: band_set.BandPlan, done: peak.Written):
    """Refuse over the files that did not take, after the rest landed."""
    return refuse(
        UNWRITTEN,
        f"{done.written} row(s) are in {plan.band}, session {done.session_id or 'none'}; these "
        f"keep their level, their marks and their memberships, because their file did not take "
        f"the write: " + named(done.unwritten),
        steps=(
            "check each named file can be written and is not open elsewhere",
            "run the verb again, which plans what is left",
        ),
        origin=_ORIGIN,
        detail={"unwritten": list(done.unwritten), "session": done.session_id},
    )


def plan_on(cfg: config.Config, db: Any, declared, args) -> band_set.BandPlan:
    """The plan the arguments name, off ``db``."""
    rows, playlist = named_rows(args)
    return band_set.plan(
        cfg, db, declared, tree_registry.read(cfg), args.band,
        peak.chosen_rows(db, rows, playlist, unknown="tag-energy-playlist-unknown"),
        leave=args.leave, playlist=playlist,
    )


def read_plan(cfg: config.Config, declared, args) -> band_set.BandPlan:
    """The plan over the library as it stands, through a handle opened to read and closed
    before this returns. A library mostly under no prefix rule refuses first."""
    with plan_verbs.reading(cfg, _BLOCKED) as db:
        return plan_on(cfg, db, declared, args)


def apply_plan(
    cfg: config.Config, approved: band_set.BandPlan, declared, args, *, files: bool = True
) -> peak.Written:
    """Open the database to write, take the plan again on that handle, refuse if it moved, then
    write. ``files`` is False on a rehearsal's copy, whose rows name the library's own files."""
    db = rb_writer.open_db(rb_writer.live_db_path(cfg), require_closed=True, cfg=cfg)
    try:
        again = plan_on(cfg, db, declared, args)
        peak.assert_unchanged(
            approved, again, origin=_ORIGIN,
            where="the handle opened to write" if files else "the rehearsal's copy of the database",
        )
        return band_set.apply(
            cfg, db, again, declared=declared, registry=tree_registry.read(cfg), files=files
        )
    finally:
        rb_writer.close_db(db)


def _rehearse(ctx, cfg, plan: band_set.BandPlan, declared, data, stands) -> Envelope:
    """``--rehearse``: the plan taken again on a copy and its memberships moved there."""

    def write(area_cfg: config.Config) -> dict[str, Any]:
        done = apply_plan(area_cfg, plan, declared, ctx.args, files=False)
        return {
            "rows moved": done.written, "memberships joined": done.joined,
            "memberships left": done.left,
            "files not written there": sum(1 for one in plan.writes if one.file_writes),
        }

    return rehearsed.rehearse(
        ctx, cfg, stands, data, plan.writes, write=write, code=REHEARSED,
        said=lambda facts: (
            f"{facts['rows moved']} row(s) put in {plan.band} there, "
            f"{facts['memberships joined']} membership(s) joined and {facts['memberships left']} left"
        ),
        nothing=_nothing(plan), advisories=_advisories(plan),
    )


def tag_energy(ctx) -> Envelope:
    """Plan every named row, ask, then write the levels and the memberships and read them back."""
    cfg = load_config(_ORIGIN)
    declared = active_taxonomy.load(cfg)
    spec = confirm_gate(ctx.entry, CONFIRM_GATE, origin=_ORIGIN)
    # REFUSED BEFORE ANY READ: the scope's shape, and bands no taxonomy here names.
    named_rows(ctx.args)
    band_set.assert_bands_declared(declared)
    # BEFORE THE PLAN IS BUILT AND BEFORE THE GATE (R-733).
    session.assert_backup_acknowledged(cfg)

    plan = read_plan(cfg, declared, ctx.args)
    data = plan_verbs.payload(
        plan, rows=len(plan.items), band=plan.band, playlist=plan.playlist, outcomes=dict(plan.counts)
    )
    stands = rehearsed.standing(
        ctx, cfg, VERB, CONFIRM_GATE, _words(ctx.args), digest=plan.digest, said=_changes(plan)
    )
    if ctx.args.rehearse:
        return _rehearse(ctx, cfg, plan, declared, data, stands)
    if not stands.approved(ctx, spec, data, _facts(plan)):
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=_advisories(plan))
    results: list[peak.Written] = []

    def write() -> peak.Written:
        # REFUSED HERE, for every actor, with no equal rehearsal of today's write code.
        stands.assert_may_apply(ctx, spec)
        done = apply_plan(cfg, plan, declared, ctx.args)
        results.append(done)
        return stands.proven(ctx, done, whole=not done.unwritten)

    answered = plan_verbs.applied(
        ctx, plan, data, _advisories, nothing=_nothing, apply=write,
        said=lambda done: _said_written(plan, done),
    )
    if not results or not results[0].unwritten:
        return answered
    # A PARTIAL APPLY REFUSES, its counts and every advisory kept, as ``tag peak``'s does.
    cause = _unwritten_refusal(plan, results[0]).cause
    refused = output.from_cause(
        verb=ctx.entry.name, run_id=ctx.run.run_id, started=ctx.started, cause=cause,
        schema=ctx.entry.output_schema, data=answered.data,
    )
    return replace(refused, warnings=answered.warnings)


__all__ = [
    "BAND_WRITTEN", "CONFIRM_GATE", "NOTHING_TO_WRITE", "NOT_IN_TREE", "REHEARSED", "ROWS_LEFT",
    "UNWRITTEN", "VERB", "apply_plan", "build", "named_rows", "plan_on", "read_plan", "tag_energy",
]
