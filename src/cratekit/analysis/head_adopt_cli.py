"""``crate analyze adopt``: after the visit, a title whose key or tempo differs takes rekordbox's (U327).

A title with no head is given one built from rekordbox's key and tempo, planned
``stamped`` apart from the corrected rows, at the same gate (U342). A row it
gives ``vox`` is filed into its genre folder's ``with vox`` in the same write
(U1158), each place shown and counted at the gate, a place it cannot make left
and named.

The engine is :mod:`cratekit.analysis.head_adopt`. THE ORDER IS ``tag rows``'S:
the backup acknowledgment first; the plan on a read handle closed before the
gate; the explicit gate over the digest, taking no inline answer, AN EMPTY PLAN
STILL ASKS; only ``apply`` over a plan that writes opens the database to write,
takes the plan again on that handle and refuses ``decision-stale`` if it moved.
``--leave`` holds a row out, in the plan and its digest. ``--library`` takes every
active row of the collection as the scope (U1018), beside ``--pass`` and
``--session`` and never with either, and the screen counts what each action
changes before the gate. Every path says how
many rows were left and why, a partial apply's refusal included. An intake
tree that cannot be read refuses before the gate with its own reason, over
INBOX / Analyze, the default scope; ``--library`` reads no intake tree.

ON THE REHEARSAL RULE, ALWAYS REHEARSED (U1138): every row written rewrites a
title, a tag or a level that was there. The ``with vox`` places are in the
plan's digest, so a copy that would file otherwise is not an equal rehearsal. ``--rehearse`` plans on a copy of the
database in a scratch area of the run's own, with each scope row's analysis
folder copied beside it, a folder the copy does not hold refusing rather than
planning differently; it STOPS SHORT OF THE APPLY, since an apply on the copy
would write the real files' tags; it records the copy's plan digest under the
scope and removes the area. The gate shows ``equal`` or the lines that
differ, and an apply is refused ``rehearsal-required`` for every actor unless
an equal rehearsal of today's write code was kept.

Layer: modules. It names :mod:`cratekit.cli.output` and nothing else from the
command-line layer, for the reason ``adopt.apply_cli`` gives.
"""

from __future__ import annotations

import shlex
from dataclasses import replace
from typing import Any

from cratekit.analysis import head_adopt as ha
from cratekit.analysis import head_vocal, head_vox_filing
from cratekit.cli import output
from cratekit.cli.output import Envelope, approving_actor, confirm_gate, digest_of, load_config
from cratekit.core import active_taxonomy, analysis_store, config, rb_writer, session, tree_registry
from cratekit.core.cause import Outcome, refuse
from cratekit.core.naming import NameTemplate
from cratekit.intake import rehearsal, rehearsal_rule, rehearsal_scoped, rehearsal_verbs
from cratekit.intake import rekordbox_check as rc
from cratekit.intake.check_cli import template_of
from cratekit.tagging import plan_verbs
from cratekit.tagging.plan_verbs import counted, named, warning

#: The explicit gate a write is asked behind.
CONFIRM_GATE = "analyze.adopt.confirm"

#: The warnings: nothing to write, what was written and read back, rows left,
#: answers only half read, a ``--leave`` naming no row this plan writes, an
#: INBOX / Analyze absent or empty, and session records the log could not read,
#: said on every path (review rounds one and two).
NOTHING_TO_WRITE = "adopt-nothing-to-write"
HEADS_WRITTEN = "adopt-heads-written"
ROWS_LEFT = "adopt-rows-left"
HALF_READ = "adopt-answer-half-read"
LEAVE_UNMATCHED = "adopt-leave-unmatched"
SCOPE_EMPTY = "adopt-scope-empty"
RECORDS_UNREAD = "adopt-records-unread"
#: Rows the library scope could not read, said beside the rows it planned (U1018),
#: never as the empty scope's warning, which a reader takes for nothing planned.
ROWS_UNREAD = "adopt-rows-unread"

#: rekordbox's vocal reading (U973): rows whose reading was not read, named by
#: state; rows kept tagged ``vox`` under the cut; rows that clear the cut and do
#: not gain ``vox``, with why; the rows that gain it and are left out of their
#: genre folder's ``with vox``, with why (U1158); rows given ``vox`` that do not
#: read back carrying it; and ``with vox`` places made that do not read back.
VOCAL_UNREAD = "adopt-vocal-unread"
VOX_UNDER_CUT = "adopt-vox-under-cut"
VOX_NOT_GAINED = "adopt-vox-not-gained"
VOX_TO_FILE = "adopt-vox-to-file"
VOX_NOT_CARRIED = "adopt-vox-not-carried"
WITH_VOX_NOT_CARRIED = "adopt-with-vox-not-carried"
#: The verb that files a row left out of its genre folder's ``with vox`` once
#: the reason it was left is settled.
ROUTE_RESORT = "crate route resort"

#: The refusal over the files that did not take, after the rest landed.
UNWRITTEN = "analyze-adopt-unwritten"

#: The plan read on a copy and recorded (U1138).
REHEARSED = "adopt-rehearsed"

#: The verb on the rehearsal rule, as its records and refusals name it. Its
#: write code is the analysis package's too, where the adopt's engine lives.
VERB = rehearsal_verbs.Verb(
    name="analyze adopt", rehearse="crate analyze adopt --rehearse",
    sources=(*rehearsal_verbs.WRITE_SOURCES, "analysis"),
)

#: What the majority refusal says cannot be done until a prefix rule exists.
_BLOCKED = "no landed row's file can be read to carry rekordbox's key and tempo"

_ORIGIN = ("analysis", "head_adopt_cli")


def build(parser, entry) -> None:
    """Declare the verb: a pass, a landing's session or the whole library may name the
    rows, never two of them."""
    del entry
    named_scope = parser.add_mutually_exclusive_group()
    named_scope.add_argument(
        "--pass",
        dest="pass_name",
        default=None,
        help="adopt rekordbox's key and tempo on the rows the closed landings of this pass filed",
    )
    named_scope.add_argument(
        "--session",
        dest="session_id",
        default=None,
        help="adopt rekordbox's key and tempo on the rows one closed landing filed",
    )
    named_scope.add_argument(
        "--library",
        action="store_true",
        default=False,
        help=(
            "adopt rekordbox's key and tempo on every analysed row of the collection, "
            "for a title audit of the whole library, and rekordbox's vocal level on a "
            "row whose file, inside the library root, carries none"
        ),
    )
    parser.add_argument(
        "--leave",
        action="append",
        default=[],
        metavar="CONTENT_ID",
        help=(
            "leave this row's title, title tag, key tag, vocal level and vox My Tag "
            "as they are whatever rekordbox found; repeat it for each row, and give "
            "the same rows again on the run that applies"
        ),
    )
    parser.add_argument(
        "--rehearse", action="store_true",
        help=(
            "rehearse the adoption instead of asking to apply it: plan it on a copy of the "
            "database with each row's analysis folder copied beside it, in a scratch area "
            "of this run's own, record the plan's digest and remove the area; nothing is "
            "written, since an apply on the copy would write the real files' tags"
        ),
    )
    parser.set_defaults(_handler=analyze_adopt)


def classify(plan: ha.AdoptPlan) -> rehearsal_rule.Classified:
    """Every row the plan writes a change: a title, a tag or a level that was there;
    each ``with vox`` place an add (U1158)."""
    changed = tuple(
        f"write rekordbox's answer into {_title(item)} ({item.content_id})"
        for item in plan.writes
    )
    return rehearsal_rule.Classified(
        adds=len(plan.filing.adds), changes=len(changed), changed=changed
    )


def scope_key(plan: ha.AdoptPlan) -> dict[str, str]:
    """The scope a rehearsal is kept under: the scope's kind and name."""
    return {"scope": plan.scope.kind, "name": plan.scope.name}


def identity_lines(identity: dict[str, Any]) -> list[str]:
    """A plan's identity as lines, its items keyed by row, so a difference is named by row."""
    rows = {str(item["content_id"]): item for item in identity["items"]}
    return rehearsal.lines({**{k: v for k, v in identity.items() if k != "items"}, "rows": rows})


def plan_lines(plan: ha.AdoptPlan) -> list[str]:
    """The plan as lines, every value its digest covers."""
    return identity_lines(plan.identity())


def rehearse_command(args) -> str:
    """The command that rehearses this run's plan: the same scope and rows left."""
    words = ["crate", "analyze", "adopt"]
    if getattr(args, "pass_name", None) is not None:
        words += ["--pass", str(args.pass_name)]
    if getattr(args, "session_id", None) is not None:
        words += ["--session", str(args.session_id)]
    if getattr(args, "library", False):
        words.append("--library")
    for one in getattr(args, "leave", None) or ():
        words += ["--leave", str(one)]
    return shlex.join([*words, "--rehearse"])


def _verb(args) -> rehearsal_verbs.Verb:
    return replace(VERB, rehearse=rehearse_command(args))


def _rehearse(ctx, cfg: config.Config, plan: ha.AdoptPlan, data, *, declared, template, needed):
    """``--rehearse``: the plan read on a copy beside the rows' analysis folders, recorded."""
    if not plan.writes:
        return ctx.envelope(
            data=data, outcome=Outcome.NO_OP, warnings=[_nothing(plan), *_advisories(plan)]
        )
    args = ctx.args

    def body(area: rehearsal.Area) -> tuple[str, list[str], dict[str, Any]]:
        # THE COPY'S DATABASE AND ITS SHARE, the live library state and files
        # READ ONLY: an adopt plans, and the plan writes nothing.
        reading = replace(cfg, library=replace(cfg.library, db_path=area.database))
        with plan_verbs.reading(reading, _BLOCKED) as db:
            scope = ha.resolve_scope(
                reading, db, declared=declared, registry=tree_registry.read(reading),
                pass_name=getattr(args, "pass_name", None),
                session_id=getattr(args, "session_id", None),
                library=bool(getattr(args, "library", False)),
            )
            rows = dict(scope.read)
            rows.update(rc.rows_by_id(db, [one for one in scope.content_ids if one not in rows]))
            carried = rehearsal_scoped.carry_analysis(
                cfg, area, (getattr(row, "AnalysisDataPath", "") for row in rows.values())
            )
            copy = ha.plan_adopt(
                reading, db, scope, template=template, declared=declared,
                leave=list(getattr(args, "leave", None) or ()),
            )
        # THE COPY'S SHARE SPELLED AS THE LIVE ONE, so a reason naming the analysis
        # file it looked for digests as the live plan's does.
        identity = rehearsal.mapped(
            copy.identity(),
            ((str(analysis_store.share_root(reading)), str(analysis_store.share_root(cfg))),),
        )
        digest = digest_of(identity)
        lines = identity_lines(identity)
        return digest, lines, {
            **carried,
            "rows": copy.rows,
            "writes": len(copy.writes),
            "live plan": "equal" if digest == plan.digest else "differs",
            "differs from the live plan": rehearsal.differing(plan_lines(plan), lines)[
                : rehearsal_scoped.LINES_SHOWN
            ],
        }

    kept = rehearsal_scoped.rehearse(
        cfg, ctx.run.run_id, _verb(args), key=scope_key(plan), body=body, needed=needed,
    )
    said = (
        f"the adoption was rehearsed on a copy of "
        f"{rehearsal_scoped.copied_sentence(kept['copied'])}: {kept['writes']} of "
        f"{kept['rows']} row(s) planned to write, the plan "
        + ("equal to the live one" if kept["live plan"] == "equal" else
           "DIFFERENT FROM THE LIVE ONE, so the live gate will refuse it")
        + "; it stops short of the apply, which would write the real files' tags, and "
        + rehearsal_scoped.removal_said(kept) + "; nothing in the library was written, so run "
        + rehearse_command(args).removesuffix(" --rehearse") + " to apply it"
    )
    return ctx.envelope(
        data={**data, "totals": {**data["totals"], "rehearsal": kept}},
        warnings=[{"code": REHEARSED, "message": said}, *_advisories(plan)],
    )


def _payload(plan: ha.AdoptPlan) -> dict[str, Any]:
    return plan_verbs.payload(
        plan,
        rows=plan.rows,
        scope=plan.scope.kind,
        scope_name=plan.scope.name,
        outcomes=dict(plan.counts),
        notes=dict(plan.notes),
        key_agreement=plan.relations(),
        changes=_changes(plan),
        with_vox=plan.filing.digested(),
    )


def _changes(plan: ha.AdoptPlan) -> dict[str, Any]:
    """What the write changes, by action, and the rows left by reason (U1018)."""
    return {**plan.changes, "left": dict(plan.changes.get("left", {}))}


def _facts(plan: ha.AdoptPlan) -> dict[str, Any]:
    """What the gate puts in front of the items: the scope, the counts, the relations."""
    facts: dict[str, Any] = {
        "scope": plan.scope.name,
        "rows": plan.rows,
        "outcomes": dict(plan.counts),
        "notes": dict(plan.notes),
        "key_agreement": plan.relations(),
        # THE SIZE OF THE WRITE, read before it is approved (U1018).
        "changes": _changes(plan),
        # THE VOCAL READING'S FLOOR AND CUT, read before the gate (U973).
        "vocal": {"strength_floor": plan.vocal_floor, "cut": float(plan.vocal_cut)},
    }
    if plan.leave_unmatched:
        facts["leave_unmatched"] = list(plan.leave_unmatched)
    # WHAT THE SCOPE COULD NOT READ is shown at the gate too, so an empty plan is
    # never approved as a clean one (review round one).
    unread = [entry["message"] for entry in _unread(plan)]
    if unread:
        facts["unread"] = unread
    return facts


def _title(item: ha.Item) -> str:
    return item.title or item.content_id


def _left(plan: ha.AdoptPlan) -> list[dict[str, str]]:
    """The warning, on every path, naming the rows left alone and why."""
    left = [item for item in plan.items if item.reason]
    if not left:
        return []
    return [warning(
        ROWS_LEFT,
        f"{len(left)} of {plan.rows} row(s) were left alone "
        f"({counted(plan.counts, ha.LEFT)}): "
        + named([f"{_title(item)} ({_why_left(item)})" for item in left]),
    )]


def _why_left(item: ha.Item) -> str:
    """A row's reason, and for a title with no head, which half rekordbox did not give."""
    if item.reason == ha.NO_HEAD_UNANSWERED and item.notes:
        return f"{item.reason}: {', '.join(item.notes)}"
    return item.reason


def _half(plan: ha.AdoptPlan) -> list[dict[str, str]]:
    """The warning naming rows whose key or tempo rekordbox did not give."""
    noted = [item for item in plan.items if item.notes and not item.reason]
    if not noted:
        return []
    return [warning(
        HALF_READ,
        f"{len(noted)} row(s) took only half of rekordbox's answer "
        f"({counted(plan.notes, ha.NOTES)}), the other half left as the head has it: "
        + named([f"{_title(item)} ({', '.join(item.notes)})" for item in noted]),
    )]


def _unmatched(plan: ha.AdoptPlan) -> list[dict[str, str]]:
    if not plan.leave_unmatched:
        return []
    return [warning(
        LEAVE_UNMATCHED,
        f"--leave named {', '.join(plan.leave_unmatched)}, and no row this plan "
        f"writes has that content identifier, so nothing was held for it",
    )]


def _unread(plan: ha.AdoptPlan) -> list[dict[str, str]]:
    """Why the scope holds nothing, and what it could not read, so an empty plan
    says what it stands on."""
    said = []
    passed = "; ".join(why for why in plan.scope.passed_over if why)
    if passed and plan.scope.kind == rc.SCOPE_LIBRARY:
        # THE LIBRARY'S OWN WORDS: the empty scope's code only when nothing was planned.
        if plan.rows:
            said.append(warning(ROWS_UNREAD, f"{passed}, so they are not in this plan"))
        else:
            said.append(warning(SCOPE_EMPTY, f"{passed}, so no row was planned"))
    elif passed:
        said.append(warning(
            SCOPE_EMPTY,
            f"{passed}, so no row was planned; a landing already cleared from it is "
            f"named with --pass or --session",
        ))
    if plan.scope.unreadable_records:
        said.append(warning(
            RECORDS_UNREAD,
            f"{plan.scope.unreadable_records} session record(s) could not be read, so a "
            f"landing of {plan.scope.name} among them is not in this plan",
        ))
    return said


def _vocals(plan: ha.AdoptPlan, written: ha.Written | None = None) -> list[dict[str, str]]:
    """The vocal half's warnings (U973): what was not read, kept, not gained and owed.

    After an apply, only a row whose file read back gained ``vox`` (review round one)."""
    said = []
    unread = [item for item in plan.items if item.vocal.action in head_vocal.UNREAD]
    if unread:
        said.append(warning(
            VOCAL_UNREAD,
            f"{len(unread)} row(s) have no vocal reading of rekordbox's to take, so their "
            f"vocal level and vox My Tag are left as they are: "
            + named([f"{_title(item)} ({item.vocal.action})" for item in unread]),
        ))
    under = [item for item in plan.items if item.vocal.under_cut]
    if under:
        said.append(warning(
            VOX_UNDER_CUT,
            f"{len(under)} row(s) carry the vox My Tag and rekordbox's reading is under "
            f"the cut of {float(plan.vocal_cut):g}; each keeps its tag and its with vox "
            f"place, since adopt never takes one off: "
            + named([f"{_title(item)} ({item.vocal.new_voxlevel})" for item in under]),
        ))
    missed = [item for item in plan.items if item.vocal.no_vox]
    if missed:
        said.append(warning(
            VOX_NOT_GAINED,
            f"{len(missed)} row(s) clear rekordbox's vocal cut and are not given the vox "
            f"My Tag: " + named([f"{_title(item)} ({item.vocal.no_vox})" for item in missed]),
        ))
    unfiled = _unfiled(plan, written)
    if unfiled:
        rows = len({place.content_id for place in unfiled})
        said.append(warning(
            VOX_TO_FILE,
            f"{rows} row(s) gain the vox My Tag here and are left out of a genre "
            f"folder's with vox, each by its folder and for the reason named; "
            f"{ROUTE_RESORT} files one once its reason is settled: "
            + named([place.shown() for place in unfiled]),
        ))
    return said


def _unfiled(
    plan: ha.AdoptPlan, written: ha.Written | None
) -> list[head_vox_filing.Place]:
    """The places of rows gaining ``vox`` that are left, before the apply those it
    plans to leave, after it those it left or did not make (U1158).

    After an apply, only a row whose file read back gained ``vox``, so a row whose
    level did not take is named for that and not here."""
    landed = None if written is None else frozenset(written.files.read_back)
    gaining = {
        item.content_id
        for item in head_vox_filing.gaining(plan.items)
        if landed is None or item.content_id in landed
    }
    made = (
        frozenset() if written is None
        else frozenset((place.content_id, place.playlist_id) for place in written.placed)
    )
    out = []
    for place in plan.filing.places:
        if place.content_id not in gaining:
            continue
        if place.reason:
            out.append(place)
        elif written is not None and place.adds and (place.content_id, place.playlist_id) not in made:
            out.append(replace(place, reason=head_vox_filing.NOT_PLACED))
    return out


def _advisories(plan: ha.AdoptPlan, written: ha.Written | None = None) -> list[dict[str, str]]:
    return [
        *_unread(plan), *_left(plan), *_half(plan), *_unmatched(plan), *_vocals(plan, written),
    ]


def _nothing(plan: ha.AdoptPlan) -> dict[str, str]:
    if not plan.rows:
        return warning(
            NOTHING_TO_WRITE,
            f"no title is to be written: {plan.scope.name} holds no row in scope",
        )
    return warning(
        NOTHING_TO_WRITE,
        f"no title is to be written: {plan.counts[ha.AGREE]} of {plan.rows} row(s) of "
        f"{plan.scope.name} already carry rekordbox's key and tempo",
    )


def _written(plan: ha.AdoptPlan, written: ha.Written) -> dict[str, str]:
    files = written.files
    landed = frozenset(files.read_back)
    writes = [item for item in plan.writes if item.content_id in landed]
    stamped = sum(1 for item in writes if item.action == ha.STAMPED)
    heads = sum(1 for item in writes if item.writes_head)
    levels = sum(1 for item in writes if item.vocal.writes_file)
    return warning(
        HEADS_WRITTEN,
        f"{heads} file(s) carry rekordbox's key and tempo in their title "
        f"tag and key tag, read back, {stamped} of them a title that had no head, and "
        f"{written.written} row(s) in their title, "
        f"{written.read_back} read back from the database as written, the title and no "
        f"other column; {levels} file(s) carry rekordbox's vocal level, read back, and "
        f"{written.vox_written} row(s) gained the vox My Tag, and "
        f"{len(written.placed) - len(written.place_missing)} membership(s) were added to a "
        f"genre folder's with vox, read back; no file is renamed; a "
        f"restore of session {written.session_id} puts the rows back and each file's "
        f"old title tag and key tag, and its old vocal level, which its record keeps, "
        f"and the My Tags and those memberships with the rows",
    )


def _not_carried(plan: ha.AdoptPlan, written: ha.Written) -> list[dict[str, str]]:
    """The rows given ``vox`` that the read back does not find carrying it, and the
    ``with vox`` places made that do not read back holding their row (U1158)."""
    said = []
    if written.place_missing:
        said.append(warning(
            WITH_VOX_NOT_CARRIED,
            f"{len(written.place_missing)} membership(s) added to a genre folder's with vox "
            f"do not read back after the commit; check each playlist in rekordbox: "
            + named([place.shown() for place in written.place_missing]),
        ))
    return [*_vox_not_carried(plan, written), *said]


def _vox_not_carried(plan: ha.AdoptPlan, written: ha.Written) -> list[dict[str, str]]:
    """The rows given ``vox`` that the read back does not find carrying it."""
    titles = {item.content_id: _title(item) for item in plan.items}
    if written.vox_unread:
        return [warning(
            VOX_NOT_CARRIED,
            f"the vox My Tag could not be read back after the commit, so whether the rows "
            f"given it carry it is unknown ({written.vox_unread}); run crate analyze check "
            f"to read it again",
        )]
    if not written.vox_missing:
        return []
    return [warning(
        VOX_NOT_CARRIED,
        f"{len(written.vox_missing)} row(s) given the vox My Tag do not read back "
        f"carrying it, as adoption reads it, so {ROUTE_RESORT} will not file them; "
        f"check the Vocals category in rekordbox: "
        + named([titles.get(one, one) for one in written.vox_missing]),
    )]


def _unwritten(plan: ha.AdoptPlan, written: ha.Written) -> str:
    """The files that did not take, by title and by what each kept, as one clause, or empty.

    A row whose head was to change keeps its old title; one whose vocal answer
    was to be written keeps its old level and gains no ``vox`` (U973, review round one).
    """
    files = written.files
    items = {item.content_id: item for item in plan.items}

    def shown(content_id: str, *, written: bool = False) -> str:
        item = items.get(content_id)
        if item is None:
            return content_id
        # A FILE THAT READ BACK OTHERWISE WAS WRITTEN (review round two): its vocal
        # tags are what it now reads, never said to be the old ones.
        vocal = "no new vox, its vocal level as its file reads" if written else (
            "its old vocal level and no new vox"
        )
        kept = [
            what
            for what, writes in (("its old title", item.writes_title), (vocal, item.vocal.writes))
            if writes
        ]
        return f"{_title(item)} (keeps {' and '.join(kept) or 'its file as it was'})"

    parts = []
    if files.failed:
        parts.append(
            f"{len(files.failed)} could not be written: "
            + named([shown(one) for one in files.failed])
        )
    if files.wrong:
        parts.append(
            f"{len(files.wrong)} do not read back as written: "
            + named([shown(one, written=True) for one in files.wrong])
        )
    if not parts:
        return ""
    return "these rows keep what rekordbox had, because their file did not take the new: " + (
        "; ".join(parts)
    )


def _unwritten_refusal(plan: ha.AdoptPlan, written: ha.Written):
    """Refuse over the files that did not take, after the rest landed."""
    files = written.files
    return refuse(
        UNWRITTEN,
        f"{len(files.read_back)} file(s) took rekordbox's answer and {written.written} "
        f"row(s) its key and tempo in their title, session {written.session_id}; "
        + _unwritten(plan, written),
        steps=(
            "check each named file can be written and is not open elsewhere",
            "run the verb again, which plans what is left",
        ),
        origin=_ORIGIN,
        detail={
            "failed": list(files.failed),
            "wrong": list(files.wrong),
            "session": written.session_id,
        },
    )


def scope_and_plan(
    cfg: config.Config, db, args, *, declared, template: NameTemplate
) -> ha.AdoptPlan:
    """The scope the arguments name and the plan over it, off ``db``."""
    scope = ha.resolve_scope(
        cfg,
        db,
        declared=declared,
        registry=tree_registry.read(cfg),
        pass_name=getattr(args, "pass_name", None),
        session_id=getattr(args, "session_id", None),
        library=bool(getattr(args, "library", False)),
    )
    leave = list(getattr(args, "leave", None) or ())
    return ha.plan_adopt(cfg, db, scope, template=template, declared=declared, leave=leave)


def read_plan(cfg: config.Config, args, *, declared, template: NameTemplate) -> ha.AdoptPlan:
    """The plan over the library as it stands, through a handle opened to read and
    closed before this returns. A library mostly under no prefix rule refuses first."""
    with plan_verbs.reading(cfg, _BLOCKED) as db:
        return scope_and_plan(cfg, db, args, declared=declared, template=template)


def apply_plan(
    cfg: config.Config, approved: ha.AdoptPlan, args, *, declared, template: NameTemplate
) -> ha.Written:
    """Open the database to write, take the plan again on that handle, refuse if it
    moved, then write the files and the rows and read them back."""
    db = rb_writer.open_db(rb_writer.live_db_path(cfg), require_closed=True, cfg=cfg)
    try:
        again = scope_and_plan(cfg, db, args, declared=declared, template=template)
        ha.assert_plan_unchanged(approved, again)
        written = ha.apply_adopt(cfg, db, again, analysis_roots=analysis_store.watch_roots(cfg))
    finally:
        rb_writer.close_db(db)
    # THE READ BACK OUTRANKS THE FILES: a row wrong in the database is the worse
    # news. Files that did not take are the caller's to refuse, with its advisories.
    ha.assert_read_back(written)
    return written


def analyze_adopt(ctx) -> Envelope:
    """Plan every landed row against rekordbox's answer, ask, then write and read back."""
    cfg = load_config(_ORIGIN)
    declared = active_taxonomy.load(cfg)
    template = template_of(cfg)
    spec = confirm_gate(ctx.entry, CONFIRM_GATE, origin=_ORIGIN)
    # BEFORE THE PLAN IS BUILT AND BEFORE THE GATE (R-733).
    session.assert_backup_acknowledged(cfg)

    plan = read_plan(cfg, ctx.args, declared=declared, template=template)
    data = _payload(plan)
    needed = rehearsal_verbs.requirement(VERB, classify(plan), cfg) if plan.writes else None
    if getattr(ctx.args, "rehearse", False):
        return _rehearse(
            ctx, cfg, plan, data, declared=declared, template=template, needed=needed
        )
    shown = _facts(plan)
    found = None
    if needed is not None:
        found = rehearsal_scoped.verdict(
            VERB, scope_key(plan), digest=plan.digest, plan=plan_lines(plan), needed=needed
        )
        shown.update(rehearsal_scoped.facts(needed, found))
    if ctx.gate.require(spec, plan=data, context=shown) != "apply":
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=_advisories(plan))
    if needed is not None and found is not None:
        # ANY ANSWER ONLY OVER AN EQUAL REHEARSAL: every row written is a change.
        rehearsal_scoped.assert_may_apply(
            _verb(ctx.args), spec.name, found, needed, actor=approving_actor(ctx, spec)
        )
    held: dict[str, ha.Written] = {}

    def apply() -> ha.Written:
        held["written"] = apply_plan(cfg, plan, ctx.args, declared=declared, template=template)
        return held["written"]

    answered = plan_verbs.applied(
        ctx,
        plan,
        data,
        lambda planned: _advisories(planned, held.get("written")),
        nothing=_nothing,
        apply=apply,
        said=lambda written: _written(plan, written),
    )
    written = held.get("written")
    if written is not None and needed is not None and found is not None:
        rehearsal_verbs.prove(VERB, ctx.run.run_id, found, needed)
    if written is not None and (written.vox_missing or written.vox_unread or written.place_missing):
        answered = replace(answered, warnings=[*answered.warnings, *_not_carried(plan, written)])
    if written is None or not (written.files.failed or written.files.wrong):
        return answered
    # A PARTIAL APPLY REFUSES, THROUGH ``from_cause``, the one boundary where a
    # cause becomes a status, its counts and every advisory kept: a row left
    # because its file could not be read is named here as on every path.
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
    "CONFIRM_GATE", "HALF_READ", "REHEARSED", "VERB", "classify", "plan_lines",
    "rehearse_command", "scope_key", "HEADS_WRITTEN", "LEAVE_UNMATCHED", "NOTHING_TO_WRITE",
    "ROUTE_RESORT", "VOCAL_UNREAD", "VOX_NOT_CARRIED", "VOX_NOT_GAINED", "VOX_TO_FILE", "VOX_UNDER_CUT",
    "WITH_VOX_NOT_CARRIED",
    "RECORDS_UNREAD", "ROWS_LEFT", "ROWS_UNREAD", "SCOPE_EMPTY", "UNWRITTEN", "analyze_adopt",
    "apply_plan", "build", "read_plan", "scope_and_plan",
]
