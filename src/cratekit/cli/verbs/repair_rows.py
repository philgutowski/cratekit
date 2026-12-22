"""The ``repair.rows`` verb: give a content row rekordbox's own defaults where it
lacks them, and its file's inode where the binding numbered it at random.

A verb (R-923, U115) because the only other way back for such a row is to
remove it in rekordbox and import again, dropping every membership. The
order is ``tag rows``'s: the backup acknowledgment before the plan and the
gate (R-733), the plan made on a read handle closed before the gate, the gate
asked even over an empty plan, and only ``apply`` over a plan that writes
opens the database to write. The second invocation rebuilds the plan, so a
row filled in between refuses ``decision-stale``. The gate takes no inline
answer (R34).

ON THE REHEARSAL RULE, ALWAYS REHEARSED (U1180): every row it writes is one
the library already holds, so a plan that writes is
refused ``rehearsal-required``, for every actor, until ``--rehearse`` wrote the
same plan on a copy with today's write code. The shell sits a layer above its
engine, :mod:`cratekit.write.row_defaults`, since the write layer sits below the
rehearsal area.
"""

from __future__ import annotations

from typing import Any

from cratekit.cli.output import Envelope, confirm_gate, load_config
from cratekit.core import analysis_store, config, locations, rb_writer, session
from cratekit.core.cause import Outcome
from cratekit.intake import rehearsal_ask, rehearsal_rule, rehearsal_verbs
from cratekit.write import row_defaults

#: The verb on the rehearsal rule, as its records and refusals name it.
#: This shell counts as its write code, as it did in the write package it left.
VERB = rehearsal_verbs.Verb(
    name="repair rows",
    rehearse="crate repair rows --rehearse",
    sources=(*rehearsal_verbs.WRITE_SOURCES, "cli/verbs/repair_rows.py"),
)

#: The explicit gate a write is asked behind.
CONFIRM_GATE = "repair.rows.confirm"

#: The plan writes nothing.
NOTHING_TO_WRITE = "rows-defaults-nothing-to-write"

#: What the apply wrote and read back.
DEFAULTS_WRITTEN = "rows-defaults-written"

#: The bound decides nothing (off APFS, or the inode counter past the binding's
#: range), so no file id is renumbered (U115).
BOUND_UNDECIDABLE = "rows-file-id-undecidable"

#: Rows above the bound whose file could not be read, so they keep their id.
UNRENUMBERED = "rows-file-id-unrenumbered"

#: The rows written on a copy and recorded.
REHEARSED = "rows-defaults-rehearsed"

_ORIGIN = ("cli", "repair_rows")


def build(parser, entry) -> None:
    """Declare the verb. The plan is every live row lacking a default, so no argument narrows it."""
    del entry
    rehearsal_ask.add_arguments(parser, writes="every row's defaults and file ids")
    parser.set_defaults(_handler=repair_rows)


def classify(plan: row_defaults.DefaultsPlan) -> rehearsal_rule.Classified | None:
    """Every row planned a change, a row the library holds written into; None when none is."""
    if not plan.items:
        return None
    changed = tuple(
        f"write the row {one.content_id}: "
        + ", ".join(
            [
                *(f"fill {column}" for column in one.columns),
                *(
                    [f"{row_defaults.FILE_ID} {one.file_id_was} to {one.file_id}"]
                    if one.renumbers
                    else []
                ),
            ]
        )
        for one in plan.items
    )
    return rehearsal_rule.Classified(adds=0, changes=len(changed), changed=changed)


def _payload(plan: row_defaults.DefaultsPlan) -> dict[str, Any]:
    """The plan as the gate digests it and the envelope carries it."""
    # ``plan/1`` IS CLOSED, so what is not an item lives inside ``totals``: the
    # bound the file ids were judged against and the rows left unrenumbered.
    return {
        "digest": plan.digest,
        "items": [item.to_json() for item in plan.items],
        "totals": {
            "count": len(plan.items),
            "rows": plan.rows,
            "fills": plan.fills,
            "renumbers": plan.renumbers,
            "written": 0,
            "read_back": 0,
            "renumbered": 0,
            "bound": plan.bound,
            "unrenumbered": [one.to_json() for one in plan.unrenumbered],
        },
        "chunk": None,
    }


def _facts(plan: row_defaults.DefaultsPlan) -> dict[str, Any]:
    """What the gate puts in front of the items: the counts and what is written."""
    facts: dict[str, Any] = {
        "live rows read": plan.rows,
        "rows to write": len(plan.items),
        "columns filled, by rows": {
            column: count for column, count in plan.by_column().items() if count
        },
        "value per column, when filled": {
            column: repr(value) for column, value in rb_writer.CONTENT_ROW_DEFAULTS.items()
        },
        "only into": "a column that is NULL; a value already present is never listed",
        f"rows given their file's inode as {row_defaults.FILE_ID}": plan.renumbers,
        "the volume's inode bound": plan.bound,
        "the volume's filesystem": plan.filesystem or "unknown",
        "file ids at or under the bound, left as they are": plan.within_bound,
        "file ids above the bound that are their file's inode, left as they are": (
            plan.matched
        ),
        "file ids of zero, left as they are": plan.zero,
        "file ids above the bound whose file cannot be read, left as they are": len(
            plan.unrenumbered
        ),
    }
    if plan.why_undecidable:
        facts["why no file id is renumbered"] = plan.why_undecidable
    return facts


def _nothing(plan: row_defaults.DefaultsPlan) -> dict[str, str]:
    return {
        "code": NOTHING_TO_WRITE,
        "message": (
            f"no row lacks a default and none carries a random file id: all "
            f"{plan.rows} live row(s) carry every column rekordbox fills on a row "
            f"it makes, and a file id at or under the volume's inode bound"
        ),
    }


def _undecidable(plan: row_defaults.DefaultsPlan) -> dict[str, str]:
    return {
        "code": BOUND_UNDECIDABLE,
        "message": f"no file id was judged random: {plan.why_undecidable}",
    }


def _unrenumbered(plan: row_defaults.DefaultsPlan) -> dict[str, str]:
    shown = row_defaults.named([f"{one.content_id} ({one.why})" for one in plan.unrenumbered])
    return {
        "code": UNRENUMBERED,
        "message": (
            f"{len(plan.unrenumbered)} row(s) carry a file id above the volume's "
            f"inode bound and keep it, since their file could not be read for an "
            f"inode on that volume: {shown}"
        ),
    }


def _notes(plan: row_defaults.DefaultsPlan) -> list[dict[str, str]]:
    """What the plan could not do, said on every envelope that carries it."""
    notes: list[dict[str, str]] = []
    if plan.undecidable:
        notes.append(_undecidable(plan))
    if plan.unrenumbered:
        notes.append(_unrenumbered(plan))
    return notes


def _written(written: row_defaults.Written) -> dict[str, str]:
    return {
        "code": DEFAULTS_WRITTEN,
        "message": (
            f"{written.written} row(s) now carry rekordbox's defaults, "
            f"{written.renumbered} of them their file's inode as "
            f"{row_defaults.FILE_ID}, and {written.read_back} read back from the "
            f"database as written, those columns and no other; undo with a restore "
            f"of session {written.session_id}"
        ),
    }


def _plan(cfg: config.Config) -> row_defaults.DefaultsPlan:
    """The plan over the library as it stands, through a handle opened to read.

    The bound is measured first, so the file it creates and removes is never
    inside a handle's lifetime.
    """
    bound = row_defaults.inode_bound(cfg)
    db = rb_writer.open_db(
        rb_writer.live_db_path(cfg), require_closed=False, check_app_version=False, cfg=cfg
    )
    try:
        return row_defaults.plan_rows(
            db,
            root=cfg.library.root,
            prefix_map=locations.prefix_rules(cfg.resolved_prefix_map()),
            bound=bound,
        )
    finally:
        rb_writer.close_db(db)


def _write(cfg: config.Config, plan: row_defaults.DefaultsPlan) -> row_defaults.Written:
    """Apply the plan through a handle of this function's own, opened to write."""
    db = rb_writer.open_db(rb_writer.live_db_path(cfg), require_closed=True, cfg=cfg)
    try:
        return row_defaults.apply_rows(
            cfg, db, plan, analysis_roots=analysis_store.watch_roots(cfg)
        )
    finally:
        rb_writer.close_db(db)


def _rehearse(ctx, cfg: config.Config, plan: row_defaults.DefaultsPlan, asked, data) -> Envelope:
    """``--rehearse``: the rows written on a copy, read back and recorded."""

    def write(area_cfg: config.Config, db: Any) -> dict[str, Any]:
        written = row_defaults.apply_rows(
            area_cfg, db, plan, analysis_roots=analysis_store.watch_roots(area_cfg)
        )
        row_defaults.assert_read_back(written)
        return {
            "written": written.written, "renumbered": written.renumbered,
            "read_back": written.read_back,
        }

    def done(facts) -> dict[str, str]:
        return {
            "code": REHEARSED,
            "message": (
                f"the row defaults were rehearsed on a copy: {facts['written']} row(s) written, "
                f"{facts['renumbered']} of them given a file id, {facts['read_back']} read back "
                f"and the copy checked; nothing in the library was written, so run "
                f"{rehearsal_ask.applies(asked.verb)} to apply it"
            ),
        }

    return rehearsal_ask.answer(
        ctx, cfg, asked, data=data, lines=[str(one) for one in data["items"]], write=write,
        nothing=_nothing(plan), done=done, notes=_notes(plan),
    )


def repair_rows(ctx) -> Envelope:
    """Plan every live row lacking a default, ask, then fill them and read them back."""
    cfg = load_config(_ORIGIN)
    spec = confirm_gate(ctx.entry, CONFIRM_GATE, origin=_ORIGIN)
    # BEFORE THE PLAN IS BUILT AND BEFORE THE GATE (R-733).
    session.assert_backup_acknowledged(cfg)

    plan = _plan(cfg)
    data = _payload(plan)
    asked = rehearsal_ask.judged(cfg, VERB, plan.digest, classify(plan))
    if rehearsal_ask.wanted(ctx.args):
        return _rehearse(ctx, cfg, plan, asked, data)
    if ctx.gate.require(spec, plan=data, context={**_facts(plan), **asked.facts()}) != "apply":
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=_notes(plan))
    if not plan.items:
        return ctx.envelope(
            data=data, outcome=Outcome.NO_OP, warnings=[_nothing(plan), *_notes(plan)]
        )
    # ANY ANSWER ONLY OVER AN EQUAL REHEARSAL, before a handle is opened to write.
    rehearsal_ask.assert_may_apply(ctx, spec, asked)

    written = _write(cfg, plan)
    row_defaults.assert_read_back(written)
    # PROVEN ONLY BY A WRITE THAT READ BACK (U1094).
    asked.prove(ctx.run.run_id)
    data["totals"] = {
        **data["totals"],
        "written": written.written,
        "read_back": written.read_back,
        "renumbered": written.renumbered,
    }
    return ctx.envelope(data=data, warnings=[_written(written), *_notes(plan)])


__all__ = [
    "BOUND_UNDECIDABLE", "CONFIRM_GATE", "DEFAULTS_WRITTEN", "NOTHING_TO_WRITE", "REHEARSED",
    "UNRENUMBERED", "VERB", "build", "classify", "repair_rows",
]
