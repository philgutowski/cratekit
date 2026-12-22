"""``crate tag rows``: write a row's genre from its file where the two disagree.

A verb of its own (R-816): ``tag retag`` owns the file and asks a catalogue;
this owns the row, asks nobody and reads the whole collection.

THE ORDER IS ``adopt move``'S: the backup acknowledgment first (R-733); the plan
on a read handle closed before the gate, refusing a library it cannot read
(R-372); the gate over the digest, AN EMPTY PLAN STILL ASKS; only ``apply``
over a plan that writes opens the database to write, checking each row is as
planned. ``--leave`` holds a row out, in the plan and its digest. The second
invocation rebuilds the plan, so a changed file refuses ``decision-stale``. The
gate takes no inline answer (R34). Every path says how many differing rows
were left and why.

ON THE REHEARSAL RULE, EVERY WRITE (U1179, :mod:`cratekit.tagging.rehearsed`):
each written row's genre, and each file a hand row's word is copied to, was
there before, so ``--rehearse`` writes the rows on a copy with no file touched,
and an apply no equal rehearsal covers is refused for every actor. The refusal
is :func:`tag_rows`'s, not :func:`apply_plan`'s, which ``tag campaign`` calls.

Layer: modules. It names :mod:`cratekit.cli.output` and nothing else from the
command-line layer, for the reason ``adopt.apply_cli`` gives.
"""

from __future__ import annotations

from typing import Any

from cratekit.adopt import placements
from cratekit.cli.output import Envelope, confirm_gate, load_config
from cratekit.core import active_taxonomy, analysis_store, config, rb_writer, session
from cratekit.core.cause import Outcome
from cratekit.intake import rehearsal_verbs
from cratekit.tagging import plan_verbs, rehearsed, rows
from cratekit.tagging.plan_verbs import counted, warning
from cratekit.write import row_baseline

#: The explicit gate a write is asked behind.
CONFIRM_GATE = "tag.rows.confirm"

#: The warnings: a file's genre not learned, nothing to write, what was written
#: and read back, differing rows left, a ``--leave`` naming no differing row,
#: rows changed by hand kept, writes not judged for a hand change, and a plan rehearsed.
FILES_NOT_READ = "rows-file-not-read"
NOTHING_TO_WRITE = "rows-nothing-to-write"
GENRES_WRITTEN = "rows-genre-written"
ROWS_LEFT = "rows-left-alone"
LEAVE_UNMATCHED = "rows-leave-unmatched"
CHANGED_BY_HAND = "rows-changed-by-hand"
UNJUDGED = "rows-not-judged-for-hand-changes"
REHEARSED = "rows-rehearsed"

#: The verb as the rehearsal rule records it (U1179).
VERB = rehearsal_verbs.Verb(
    name="tag rows", rehearse="crate tag rows --rehearse", sources=rehearsed.SOURCES
)

#: What the majority refusal says cannot be done until a prefix rule exists.
_BLOCKED = "no row's genre can be compared with its file"

_ORIGIN = ("tagging", "rows_cli")


def build(parser, entry) -> None:
    """Declare the verb. It reads the whole collection, less the rows held out."""
    del entry
    parser.add_argument(
        "--leave",
        action="append",
        default=[],
        metavar="CONTENT_ID",
        help=(
            "leave this row's genre as it is whatever its file says; a genre "
            "changed by hand in rekordbox after a run that read the row is kept "
            "without it, and a row held out is never read; repeat it for each "
            "row, and give the same rows again on the run that applies"
        ),
    )
    rehearsed.add_flag(parser)
    parser.set_defaults(_handler=tag_rows)


def _payload(plan: rows.RowsPlan) -> dict[str, Any]:
    return plan_verbs.payload(
        plan, rows=plan.rows, outcomes=dict(plan.counts), pairs=plan.pairs(),
        copies=len(plan.copies), unjudged=plan.unjudged,
    )


def _facts(plan: rows.RowsPlan) -> dict[str, Any]:
    """What the gate puts in front of the items: the counts, the pairs, the
    copies and the writes not judged for a hand change."""
    facts: dict[str, Any] = {
        "rows": plan.rows, "outcomes": dict(plan.counts), "pairs": plan.pairs(),
        "copies": len(plan.copies), "unjudged": plan.unjudged,
    }
    if plan.leave_unmatched:
        facts["leave_unmatched"] = list(plan.leave_unmatched)
    return facts


def _word(value: str) -> str:
    return repr(value) if value else "a blank genre"


def _not_read(plan: rows.RowsPlan) -> list[dict[str, str]]:
    """The warning a run carries when a file's genre could not be learned."""
    if not plan.unread:
        return []
    return [warning(
        FILES_NOT_READ,
        f"{plan.unread} of {plan.rows} row(s) were left alone because "
        f"their file's genre could not be read ({counted(plan.counts, rows.UNREAD)}); "
        f"a volume that is not mounted reads as {rows.FILE_MISSING}, and "
        f"nothing here says those rows agree with their files",
    )]


def _left(plan: rows.RowsPlan) -> list[dict[str, str]]:
    """The warning, on every path, of differing rows left, naming the act for a
    word with no lookup row, which this verb never makes."""
    count = sum(plan.counts[name] for name in rows.LEFT)
    if not count:
        return []
    message = (
        f"{count} row(s) differ from their file and were left alone "
        f"({counted(plan.counts, rows.LEFT)}), each listed with its reason"
    )
    unknown = plan.unknown_words()
    if unknown:
        named = ", ".join(f"{word!r} on {held}" for word, held in unknown)
        message += (
            f"; the library has no genre row for {named}, and this verb links a "
            f"genre row and never makes one: give one track that genre in "
            f"rekordbox, which makes the row, then run this again"
        )
    return [warning(ROWS_LEFT, message)]


def _unmatched(plan: rows.RowsPlan) -> list[dict[str, str]]:
    """The warning a run carries when ``--leave`` named a row that does not differ."""
    if not plan.leave_unmatched:
        return []
    return [warning(
        LEAVE_UNMATCHED,
        f"--leave named {', '.join(plan.leave_unmatched)}, and no row "
        f"with that content identifier differs from its file, so nothing "
        f"was held for it; a mistyped identifier is a row this plan writes",
    )]


def _by_hand(plan: rows.RowsPlan) -> list[dict[str, str]]:
    """The warning of rows changed by hand in rekordbox, which are kept (U1026)."""
    count = plan.counts[rows.CHANGED_BY_HAND]
    if not count:
        return []
    copies = len(plan.copies)
    message = (
        f"{count} row(s) were changed by hand in rekordbox since Cratekit last "
        f"read them, so their genre is kept and never written over"
    )
    if copies:
        message += (
            f"; {copies} of them have their word copied to their file and marked "
            f"as set by hand, so no later pass changes it"
        )
    if count > copies:
        message += (
            f"; {count - copies} made blank by hand, or whose file holds several "
            f"genres, are left as they are"
        )
    return [warning(CHANGED_BY_HAND, message)]


def _unjudged(plan: rows.RowsPlan) -> list[dict[str, str]]:
    """The warning of writes with no baseline to judge a hand change by (U1026)."""
    if not plan.unjudged:
        return []
    return [warning(
        UNJUDGED,
        f"{plan.unjudged} of {len(plan.writes)} row(s) to be written had no "
        f"record of the genre Cratekit last left on them, so whether a person "
        f"changed them by hand in rekordbox could not be judged and they are "
        f"written from their file as before; a hand change made after this run "
        f"is kept",
    )]


def _advisories(plan: rows.RowsPlan) -> list[dict[str, str]]:
    return [*_by_hand(plan), *_left(plan), *_unmatched(plan), *_unjudged(plan), *_not_read(plan)]


def _nothing(plan: rows.RowsPlan) -> dict[str, str]:
    return warning(
        NOTHING_TO_WRITE,
        f"no row's genre is to be written: {plan.counts[rows.AGREE]} of "
        f"{plan.rows} row(s) agree with their file",
    )


def _written(plan: rows.RowsPlan, written: rows.Written) -> dict[str, str]:
    pairs = "; ".join(
        f"{_word(pair['row'])} to {_word(pair['file'])}, {pair['rows']}" for pair in plan.pairs()
    )
    message = (
        f"{written.written} row(s) now carry their file's genre and "
        f"{written.read_back} read back from the database as written, the "
        f"genre and no other column"
    )
    if pairs:
        message += f"; the most common: {pairs}"
    if plan.copies:
        message += (
            f"; {len(written.copied)} of {len(plan.copies)} file(s) of rows changed by "
            f"hand now carry the row's genre and the hand mark, read back"
        )
    if written.not_copied:
        message += (
            f"; {len(written.not_copied)} were not, each row keeping its genre to "
            f"be kept again on the next run: {plan_verbs.named(list(written.not_copied))}"
        )
    return warning(GENRES_WRITTEN, f"{message}; undo with a restore of session {written.session_id}")


def read_plan(
    cfg: config.Config, declared, leave: list[str], *, record: bool = True
) -> rows.RowsPlan:
    """The plan over the library as it stands, through a handle opened to read.

    ``require_closed`` is left False, as the collection reader leaves it, so the
    plan can be read with rekordbox open. The handle is closed before this returns.

    A library it cannot read refuses before any file is opened (R-372). The path
    survey is :func:`cratekit.write.metadata_cli.resolution_totals`, so the
    refusal matches the vocal tag verb's and doctor's ``library.paths_resolved``,
    and it reads no tag, so a drive renamed with no prefix rule opens no file.
    The rows the plan saw agreeing or left are recorded as the baseline a hand
    change is told by (U1026), which judges no row of this plan otherwise;
    ``record`` is False for a rehearsal alone, which writes nothing live (U1179).
    """
    with plan_verbs.reading(cfg, _BLOCKED) as db:
        # THE TREE, through its own read handle: the folder each row leaves (U1117).
        held = placements.read_placements(cfg, declared)
        plan = rows.plan_rows(cfg, db, declared, leave=leave, held=held)
        if record:
            row_baseline.record(cfg, db, row_baseline.GENRE, plan.seen)
        return plan


def apply_plan(
    cfg: config.Config, plan: rows.RowsPlan, *, files: bool = True
) -> rows.Written:
    """Apply the plan on a handle opened to write, refusing over what does not
    read back. The one apply path, the verb's and ``tag campaign``'s (U294);
    ``files`` is False for a rehearsal alone (U1179)."""
    db = rb_writer.open_db(rb_writer.live_db_path(cfg), require_closed=True, cfg=cfg)
    try:
        written = rows.apply_rows(
            cfg, db, plan, analysis_roots=analysis_store.watch_roots(cfg), files=files
        )
    finally:
        rb_writer.close_db(db)
    rows.assert_read_back(written)
    return written


def _acting(plan: rows.RowsPlan) -> tuple[rows.Item, ...]:
    """Every item the plan writes: a row's genre, or a hand row's file."""
    return (*plan.writes, *plan.copies)


def _changes(plan: rows.RowsPlan) -> list[str]:
    """What each written item changes, as the rule names it."""
    return [
        *(f"row {one.content_id}: {_word(one.row)} to {_word(one.file)}" for one in plan.writes),
        *(
            f"row {one.content_id}'s file: {_word(one.file)} to {_word(one.row)}, set by hand"
            for one in plan.copies
        ),
    ]


def _rehearse(
    ctx, cfg: config.Config, plan: rows.RowsPlan, data: dict[str, Any], stands: rehearsed.Standing
) -> Envelope:
    """``--rehearse``: the rows written on a copy, no hand row's word copied to its file."""

    def write(area_cfg: config.Config) -> dict[str, Any]:
        done = apply_plan(area_cfg, plan, files=False)
        return {
            "rows written": done.written, "rows read back": done.read_back,
            "files not written there": len(plan.copies),
        }

    return rehearsed.rehearse(
        ctx, cfg, stands, data, _acting(plan), write=write, code=REHEARSED,
        said=lambda facts: f"{facts['rows written']} row(s) took their file's genre there",
        nothing=_nothing(plan), advisories=_advisories(plan),
    )


def tag_rows(ctx) -> Envelope:
    """Plan every row against its file, ask, then write the genre and read it back."""
    cfg = load_config(("tagging.rows_cli",))
    declared = active_taxonomy.load(cfg)
    spec = confirm_gate(ctx.entry, CONFIRM_GATE, origin=_ORIGIN)
    # BEFORE THE PLAN IS BUILT AND BEFORE THE GATE (R-733).
    session.assert_backup_acknowledged(cfg)

    leave = list(getattr(ctx.args, "leave", None) or ())
    rehearsing = bool(getattr(ctx.args, "rehearse", False))
    plan = read_plan(cfg, declared, leave, record=not rehearsing)
    data = _payload(plan)
    stands = rehearsed.standing(
        ctx, cfg, VERB, CONFIRM_GATE, ["tag", "rows", *rehearsed.flags("--leave", leave)],
        digest=plan.digest, said=_changes(plan),
    )
    if rehearsing:
        return _rehearse(ctx, cfg, plan, data, stands)
    if not stands.approved(ctx, spec, data, _facts(plan)):
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=_advisories(plan))

    def apply() -> rows.Written:
        stands.assert_may_apply(ctx, spec)
        written = apply_plan(cfg, plan)
        return stands.proven(ctx, written, whole=not written.not_copied)

    return plan_verbs.applied(
        ctx,
        plan,
        data,
        _advisories,
        nothing=_nothing,
        apply=apply,
        said=lambda written: _written(plan, written),
        acts=bool(_acting(plan)),
    )


__all__ = [
    "CHANGED_BY_HAND", "CONFIRM_GATE", "FILES_NOT_READ", "UNJUDGED", "GENRES_WRITTEN", "LEAVE_UNMATCHED", "NOTHING_TO_WRITE",
    "REHEARSED", "ROWS_LEFT", "VERB", "apply_plan", "build", "read_plan", "tag_rows",
]
