"""``crate swipe record`` and ``crate swipe verdicts``: the answers phones gave.

``record`` reads a versioned batch file, the seam the phone service and the
tests both use, and records it whole or refuses it whole. ``verdicts`` lists the
answers by state. Neither opens a rekordbox database nor writes anything
outside the module's own store.

Layer note: MODULES. It imports ``cratekit.cli.output`` (FOUNDATION by KTD25)
and nothing else of the command line layer.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from cratekit.cli.output import Envelope, timestamp
from cratekit.core import active_taxonomy, config
from cratekit.core.cause import refuse
from cratekit.swipe import answers, store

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
    parsed = answers.parse_batch(text, _is_genre(cfg, text))
    with store.open_store(cfg) as held:
        replies = store.record(held, parsed, now=timestamp())
        waiting = len(store.history(held, state=answers.State.WAITING))
    # The review set surface: one reply per answer sent, and what still waits.
    return ctx.envelope(
        data={"queue": QUEUE, "items": [r.to_json() for r in replies], "unresolved": waiting}
    )


def _shown(recorded: answers.Recorded) -> dict[str, Any]:
    answer = recorded.answer
    return {
        "arrival": recorded.arrival, "phone": answer.phone, "id": answer.answer_id,
        "content_id": answer.content_id, "artist": answer.artist, "title": answer.title,
        "location": answer.location, "kind": str(answer.kind), "value": answer.value,
        "phone_time": answer.phone_time, "state": str(recorded.state),
        "reason": recorded.reason, "retracts": recorded.retracts,
        "undone_by": recorded.undone_by,
    }


def verdicts(ctx: Any) -> Envelope:
    """The answers by state, in the states' order and each state in arrival order;
    ``unresolved`` counts those still waiting, whatever ``--state`` shows."""
    cfg = config.load()
    wanted = answers.State(ctx.args.state) if ctx.args.state else None
    with store.open_store(cfg) as held:
        rows = store.history(held)
    order = {state: index for index, state in enumerate(answers.State)}
    shown = sorted(
        (r for r in rows if wanted is None or r.state is wanted),
        key=lambda r: (order[r.state], r.arrival),
    )
    waiting = sum(1 for r in rows if r.state is answers.State.WAITING)
    return ctx.envelope(
        data={"queue": QUEUE, "items": [_shown(r) for r in shown], "unresolved": waiting}
    )
