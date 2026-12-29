"""``crate swipe record`` and ``crate swipe verdicts``: the answers phones gave.

``record`` reads a versioned batch file, the seam the phone service and the
tests both use, and records it whole or refuses it whole. ``verdicts`` lists the
answers by state. Neither opens a rekordbox database nor writes anything
outside the module's own store. ``plan`` (U990) answers each row's standing
dislike on a read only copy of the database and writes nothing to it; like
the other two it makes the answers store when there is none. ``plan`` is
imported where the verb runs, so the other two load nothing of rekordbox's.

Layer note: MODULES. It imports ``cratekit.cli.output`` (FOUNDATION by KTD25)
and nothing else of the command line layer.
"""

from __future__ import annotations

import argparse
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from cratekit.cli.output import Envelope, timestamp
from cratekit.core import active_taxonomy, config
from cratekit.core.cause import Outcome, refuse
from cratekit.swipe import answers, left, store

_ORIGIN = ("swipe", "cli")

#: The name both verbs give their review set: not a review queue, since nothing
#: here is a question for a person.
QUEUE = "swipe"


def build_record(parser: argparse.ArgumentParser, entry: Any) -> None:
    """Declare ``swipe record``. ``entry`` is the registry row, untyped by layer."""
    parser.add_argument("file", metavar="FILE", help="a batch of answers a phone sent, as JSON")
    parser.set_defaults(_handler=record)


def build_verdicts(parser: argparse.ArgumentParser, entry: Any) -> None:
    """Declare ``swipe verdicts``."""
    parser.add_argument(
        "--state", choices=[str(s) for s in answers.State], default=None,
        help="only the answers in this state",
    )
    parser.set_defaults(_handler=verdicts)


def _is_genre(cfg: config.Config, text: str):
    """The genre test ``tag set`` applies, its taxonomy loaded only when needed."""
    if not answers.genres_named(text):
        return lambda _genre: False
    from cratekit.tagging import suggest

    declared = active_taxonomy.load(cfg)
    return lambda genre: suggest.suggestable(declared, genre)


def _why_not(cfg: config.Config) -> answers.WhyNot:
    """What a genre that test turned down is refused with, read only on a refusal."""
    def why(genre: str):
        from cratekit.tagging import not_a_genre

        return not_a_genre.why_not(active_taxonomy.load(cfg), genre)

    return why


def record(ctx: Any) -> Envelope:
    path = Path(ctx.args.file)
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise refuse(
            "swipe-batch-invalid",
            f"the batch {path} could not be read ({exc}), so nothing was recorded",
            steps=("name the batch file the phone service wrote",),
            origin=_ORIGIN, detail={"path": str(path)},
        ) from exc
    cfg = config.load()
    parsed = answers.parse_batch(text, _is_genre(cfg, text), _why_not(cfg))
    with store.open_store(cfg) as held:
        replies = store.record(held, parsed, now=timestamp())
        waiting = len(store.history(held, state=answers.State.WAITING))
    # The review set surface: one reply per answer sent, and what still waits.
    return ctx.envelope(
        data={"queue": QUEUE, "items": [r.to_json() for r in replies], "unresolved": waiting}
    )


def _named(
    recorded: answers.Recorded, labels: Mapping[str, str], before: answers.Recorded | None
) -> dict[str, Any]:
    """U1058: the phone by the name it was paired with, and the swipe from another phone
    this one replaced as the row's standing answer, or None."""
    return {
        "label": labels.get(recorded.answer.phone),
        "reverses": None if before is None else {
            "phone": before.answer.phone, "label": labels.get(before.answer.phone),
            "id": before.answer.answer_id, "kind": str(before.answer.kind),
            "state": str(before.state),
        },
    }


def _shown(recorded: answers.Recorded, by: Any = None, waits: str | None = None) -> dict[str, Any]:
    answer = recorded.answer
    found = by.get(recorded.arrival) if by else None
    return {
        "arrival": recorded.arrival, "phone": answer.phone, "id": answer.answer_id,
        "content_id": answer.content_id, "artist": answer.artist, "title": answer.title,
        "location": answer.location, "kind": str(answer.kind), "value": answer.value,
        "phone_time": answer.phone_time, "state": str(recorded.state),
        "reason": recorded.reason, "retracts": recorded.retracts,
        "undone_by": recorded.undone_by,
        # U994: who applied it, on which run and when; why a waiting one waits.
        "applied_by": found.to_json() if found is not None else None,
        "waits": waits if recorded.state is answers.State.WAITING else None,
    }


def verdicts(ctx: Any) -> Envelope:
    """The answers by state, in the states' order and each state in arrival order;
    ``unresolved`` counts those still waiting, whatever ``--state`` shows."""
    cfg = config.load()
    wanted = answers.State(ctx.args.state) if ctx.args.state else None
    from cratekit.swipe import auto_apply, phones

    with store.open_store(cfg) as held:
        rows = store.history(held)
        by = store.applied_by(held)
        last = store.last_run(held)
        unacted = left.unacted(held.conn, cfg)
        labels = {one.phone: one.name for one in phones.listed(held)}
    replaced = answers.reversals(rows)
    on = cfg.swipe.auto_apply
    order = {state: index for index, state in enumerate(answers.State)}
    shown = sorted(
        (r for r in rows if wanted is None or r.state is wanted),
        key=lambda r: (order[r.state], r.arrival),
    )
    waiting = sum(1 for r in rows if r.state is answers.State.WAITING)
    return ctx.envelope(
        data={
            "queue": QUEUE,
            "items": [
                {
                    **_shown(r, by, auto_apply.said(
                        last, on=on, kind=str(r.answer.kind), unacted=unacted.get(r.arrival))),
                    **_named(r, labels, replaced.get(r.arrival)),
                }
                for r in shown
            ],
            "unresolved": waiting,
        }
    )


def build_plan(parser: argparse.ArgumentParser, entry: Any) -> None:
    """Declare ``swipe plan``."""
    parser.set_defaults(_handler=plan_verb)


def payload(planned: Any) -> dict[str, Any]:
    """The plan as the envelope carries it: one item per standing dislike, its answer the action."""
    from cratekit.swipe import plan

    return {
        "digest": planned.digest,
        "items": [{"action": one.answer, **one.identity()} for one in planned.answers],
        "totals": {
            "count": len(planned.answers),
            **{
                kind: planned.count(kind)
                for kind in (plan.OFFERED, plan.MARKED, plan.KEPT, plan.LEFT, plan.NO_EFFECT)
            },
            "memberships renumbered": planned.renumbered,
        },
        "chunk": None,
    }


def plan_verb(ctx: Any) -> Envelope:
    """Answer each waiting dislike on a read only copy of the database. Writes nothing."""
    from cratekit.core import rb_writer
    from cratekit.swipe import plan

    cfg = config.load()
    with store.open_store(cfg) as held:
        history = store.history(held)
        dislikes = plan.waiting_dislikes(history)
        context = store.read_context(held, cfg)
    if not dislikes:
        return ctx.envelope(data=payload(plan.digested(plan.SwipePlan())), outcome=Outcome.NO_OP)
    with rb_writer.read_only_copy(rb_writer.live_db_path(cfg), cfg=cfg) as db:
        planned = plan.plan_swipe(
            cfg, db, dislikes=dislikes, context=context, joined=plan.joined_dislikes(history),
        )
    return ctx.envelope(data=payload(planned))
