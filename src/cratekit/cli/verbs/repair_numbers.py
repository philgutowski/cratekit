"""The ``repair.numbers`` verb: every playlist under this product's nodes numbered 1 to N (U958).

rekordbox's Remove from Playlist takes out the row numbered as the selected
row's shown position, so a playlist whose live rows are not 1 to N loses the
wrong track to a removal by hand. The order is ``repair rows``'s: the backup
acknowledgment before the plan and the gate (R-733), the plan on a read handle
closed before the gate, the gate asked even over an empty plan, and only
``apply`` over a plan that writes opens the database to write, where the plan
is taken again and a moved digest refuses ``decision-stale``. The gate takes no
inline answer (R34).

ON THE REHEARSAL RULE, ALWAYS REHEARSED (U1180): each playlist planned has
rows it already holds renumbered, so a plan that writes is
refused ``rehearsal-required``, for every actor, until ``--rehearse`` wrote the
same plan on a copy with today's write code. The shell sits a layer above its
engine, :mod:`cratekit.write.numbers`, since the write layer sits below the
rehearsal area.
"""

from __future__ import annotations

from typing import Any

from cratekit.cli.output import Envelope, confirm_gate, load_config
from cratekit.core import active_taxonomy, analysis_store, config, rb_writer, session
from cratekit.core.cause import Outcome
from cratekit.intake import rehearsal_ask, rehearsal_rule, rehearsal_verbs
from cratekit.write import numbers

#: The verb on the rehearsal rule, as its records and refusals name it.
#: This shell counts as its write code, as it did in the write package it left.
VERB = rehearsal_verbs.Verb(
    name="repair numbers",
    rehearse="crate repair numbers --rehearse",
    sources=(*rehearsal_verbs.WRITE_SOURCES, "cli/verbs/repair_numbers.py"),
)

#: The explicit gate a write is asked behind.
CONFIRM_GATE = "repair.numbers.confirm"

#: Every playlist in scope already reads 1 to N.
NOTHING_TO_WRITE = "numbers-nothing-to-write"

#: What the apply wrote and read back.
NUMBERS_WRITTEN = "numbers-written"

#: Playlists in scope whose order cannot be read, never written.
NUMBERS_HELD = "numbers-held"

#: The numbering written on a copy and recorded.
REHEARSED = "numbers-rehearsed"

_ORIGIN = ("cli", "repair_numbers")


def build(parser, entry) -> None:
    """Declare the verb: the product's playlists, and any named with ``--playlist``."""
    del entry
    parser.add_argument(
        "--playlist",
        action="append",
        default=[],
        metavar="NAME",
        help=(
            "also number this playlist, named as rekordbox shows it, every live "
            "playlist of the name; may be given more than once"
        ),
    )
    rehearsal_ask.add_arguments(parser, writes="every playlist's numbering")
    parser.set_defaults(_handler=repair_numbers)


def classify(plan: numbers.NumbersPlan) -> rehearsal_rule.Classified | None:
    """Every playlist planned a change, its held rows renumbered; None when none is."""
    if not plan.writes:
        return None
    changed = tuple(
        f"number the {one.rows} live row(s) of {one.path} 1 to N, {len(one.moves)} row(s) moved"
        for one in plan.items
    )
    return rehearsal_rule.Classified(adds=0, changes=len(changed), changed=changed)


def _payload(plan: numbers.NumbersPlan) -> dict[str, Any]:
    """The plan as the gate digests it and the envelope carries it."""
    return {
        "digest": plan.digest,
        "items": [item.to_json() for item in plan.items],
        "totals": {**numbers.summary(plan), "written": 0, "read_back": 0},
        "chunk": None,
    }


def _facts(plan: numbers.NumbersPlan) -> dict[str, Any]:
    """What the gate puts in front of the items."""
    facts: dict[str, Any] = {
        "playlists read": plan.scanned,
        "playlists to number 1 to N": len(plan.items),
        "rows that move": sum(len(one.moves) for one in plan.items),
        "what moves": (
            "each live row's TrackNo, to its place in the order rekordbox shows now, "
            "and each removed row's to 0; no track joins or leaves a playlist"
        ),
    }
    if plan.named:
        facts["playlists named"] = list(plan.named)
    if plan.held:
        facts["held back, their order cannot be read"] = [one.path for one in plan.held]
    return facts


def _notes(plan: numbers.NumbersPlan) -> list[dict[str, str]]:
    if not plan.held:
        return []
    return [
        {
            "code": NUMBERS_HELD,
            "message": (
                f"{len(plan.held)} playlist(s) hold a row whose removal marker or "
                f"place cannot be read, so their order cannot be said and they were "
                f"not planned: " + ", ".join(repr(one.path) for one in plan.held[:5])
            ),
        }
    ]


def _plan(cfg: config.Config, named: list[str]) -> numbers.NumbersPlan:
    """The plan over the library as it stands, through a handle opened to read and closed."""
    declared = active_taxonomy.load(cfg)
    db = rb_writer.open_db(
        rb_writer.live_db_path(cfg), require_closed=False, check_app_version=False, cfg=cfg
    )
    try:
        return numbers.plan(db, declared, named=named)
    finally:
        rb_writer.close_db(db)


def _write(cfg: config.Config, plan: numbers.NumbersPlan) -> numbers.Written:
    """Apply the plan through a handle of this function's own, opened to write."""
    declared = active_taxonomy.load(cfg)
    db = rb_writer.open_db(rb_writer.live_db_path(cfg), require_closed=True, cfg=cfg)
    try:
        return numbers.apply(
            cfg, db, plan, declared=declared, analysis_roots=analysis_store.watch_roots(cfg)
        )
    finally:
        rb_writer.close_db(db)


def _nothing(plan: numbers.NumbersPlan) -> dict[str, str]:
    return {
        "code": NOTHING_TO_WRITE,
        "message": (
            f"all {plan.scanned} playlist(s) read already number their live rows "
            f"1 to N, so nothing was written"
        ),
    }


def _rehearse(ctx, cfg: config.Config, plan: numbers.NumbersPlan, asked, data) -> Envelope:
    """``--rehearse``: the numbering written on a copy, read back and recorded."""

    def write(area_cfg: config.Config, db: Any) -> dict[str, Any]:
        written = numbers.apply(
            area_cfg, db, plan, declared=active_taxonomy.load(area_cfg),
            analysis_roots=analysis_store.watch_roots(area_cfg),
        )
        numbers.assert_read_back(written)
        return {"playlists": written.playlists, "moved": written.moved}

    def done(facts) -> dict[str, str]:
        return {
            "code": REHEARSED,
            "message": (
                f"the numbering was rehearsed on a copy: {facts['playlists']} playlist(s), "
                f"{facts['moved']} row(s) moved, read back and checked; nothing in the "
                f"library was written, so run {rehearsal_ask.applies(asked.verb)} to apply it"
            ),
        }

    return rehearsal_ask.answer(
        ctx, cfg, asked, data=data, lines=[str(one) for one in data["items"]], write=write,
        nothing=_nothing(plan), done=done, notes=_notes(plan),
    )


def repair_numbers(ctx) -> Envelope:
    """Plan every playlist in scope that is not 1 to N, ask, then number them and read them back."""
    cfg = load_config(_ORIGIN)
    spec = confirm_gate(ctx.entry, CONFIRM_GATE, origin=_ORIGIN)
    # BEFORE THE PLAN IS BUILT AND BEFORE THE GATE (R-733).
    session.assert_backup_acknowledged(cfg)

    playlists = list(getattr(ctx.args, "playlist", None) or [])
    plan = _plan(cfg, playlists)
    data = _payload(plan)
    verb = rehearsal_ask.named(VERB, *(word for one in playlists for word in ("--playlist", one)))
    asked = rehearsal_ask.judged(cfg, verb, plan.digest, classify(plan))
    if rehearsal_ask.wanted(ctx.args):
        return _rehearse(ctx, cfg, plan, asked, data)
    if ctx.gate.require(spec, plan=data, context={**_facts(plan), **asked.facts()}) != "apply":
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=_notes(plan))
    if not plan.writes:
        return ctx.envelope(
            data=data, outcome=Outcome.NO_OP, warnings=[_nothing(plan), *_notes(plan)]
        )
    # ANY ANSWER ONLY OVER AN EQUAL REHEARSAL, before a handle is opened to write.
    rehearsal_ask.assert_may_apply(ctx, spec, asked)

    written = _write(cfg, plan)
    numbers.assert_read_back(written)
    # PROVEN ONLY BY A WRITE THAT READ BACK (U1094).
    asked.prove(ctx.run.run_id)
    data["totals"] = {**data["totals"], "written": written.moved, "read_back": written.playlists}
    done = {
        "code": NUMBERS_WRITTEN,
        "message": (
            f"{written.playlists} playlist(s) now number their live rows 1 to N, "
            f"{written.moved} row(s) moved, read back from the database; no track "
            f"joined or left a playlist; undo with a restore of session {written.session_id}"
        ),
    }
    return ctx.envelope(data=data, warnings=[done, *_notes(plan)])


__all__ = [
    "CONFIRM_GATE", "NOTHING_TO_WRITE", "NUMBERS_HELD", "NUMBERS_WRITTEN", "REHEARSED", "VERB",
    "build", "classify", "repair_numbers",
]
