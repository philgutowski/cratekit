"""``crate swipe serve``'s own layer: the dispatcher handed to the unattended apply (U994).

:mod:`cratekit.swipe.serve_cli` is the verb; the unattended run it starts
(:mod:`cratekit.swipe.auto_apply`) drives ``swipe apply`` and ``run decide``
through the dispatcher and reads the digest a run offered from the run's own
record, both of the command line's layer. A feature package may not import
them (KTD23), so this module, which may, hands them in. ``--apply-waiting``
(U1012) runs that same unattended run once, here, for the menu bar app when
rekordbox quits, and ``--review-waiting`` (U1078) brings a person's apply to
its gate for the app's gate window.

Layer: cli.
"""

from __future__ import annotations

import argparse
import contextlib
import dataclasses
import io
from collections.abc import Sequence
from typing import Any

from cratekit.cli import gates
from cratekit.core import session
from cratekit.core.backup_lock import held_by_write

#: What records an answer that writes: ``run decide RUN GATE apply``.
_ANSWERS = ("run", "decide")
_APPLY = "apply"


def dispatch(argv: Sequence[str]) -> Any:
    """One command line through the real dispatcher, in this process, its envelope back.

    Refused while a backup copies the database (U1237), before a plan is rehearsed
    or an answer recorded. An answer that applies keeps a backup from starting
    until its write ends, so none is recorded and then refused for one; a plan
    lets go at once, since the write asks again. An answer of no writes nothing
    and is not asked.
    """
    from cratekit import cli
    from cratekit.cli.output import load_config

    line = list(argv)
    answers = tuple(line[:2]) == _ANSWERS
    applies = answers and line[4:5] == [_APPLY]
    with contextlib.ExitStack() as held:
        if applies or not answers:
            held.enter_context(held_by_write(load_config(("swipe", "serve"))))
        if not applies:
            held.close()
        return cli.dispatch(line, stderr=io.StringIO())


def offered(run_id: str, gate: str) -> str | None:
    """The digest ``gate`` offered on ``run_id``, read from the run's own record."""
    return gates.load(run_id).offers.get(gate)


def landings() -> tuple[list[dict[str, Any]], list[str]]:
    """Every run waiting at a gate, read off its kept screen, and each record unread (U1187).

    For a phone's Approve of a landing, which keeps only a run waiting at the
    landing's own gate. A gate with no current screen is listed with no digest
    and no facts, so it is never read as a landing with nothing to land; a
    record that cannot be read is named, never skipped.
    """
    found: list[dict[str, Any]] = []
    unreadable: list[str] = []
    try:
        records = sorted(gates.run_dir().glob("*.json"))
    except OSError:
        return [], ["the run records"]
    for path in records:
        try:
            state = gates.load(path.stem)
            waits = gates.waiting(state)
        except Exception:  # noqa: BLE001 - an unread record is said, never skipped
            unreadable.append(path.stem)
            continue
        if waits is None:
            continue
        screen = waits.screen
        found.append({
            "run_id": state.run_id, "verb": state.verb, "gate": waits.gate,
            # An answer recorded there that no longer fits the plan still waits (U1235).
            "answered": waits.gate in state.decisions,
            "digest": screen.digest if screen is not None else None,
            "shown": screen.shown if screen is not None else None,
        })
    return found, unreadable


def wiring() -> Any:
    """What the unattended apply is handed. The feature package is imported here,
    inside the function, so the command line builds with the module off."""
    from cratekit.swipe import auto_apply

    return auto_apply.Wiring(
        dispatch=dispatch, offered=offered, actor=session.APP_ACTOR, landings=landings)


def apply_waiting(ctx: Any) -> Any:
    """One unattended run under U994's rule, kept as a phone's sync keeps one (U1012).

    :func:`auto_apply.run_once` decides everything: the setting read again and
    off runs nothing, the acknowledgment is minted as ``app`` by the ages rule,
    and ``swipe apply --unattended`` is driven to its gate and answered as
    ``app`` over the digest it offered, every refusal a wait that is kept. So
    the glance's ``swipe.reason`` reads what this run found.
    """
    from cratekit.cli.output import load_config
    from cratekit.swipe import auto_apply

    done = auto_apply.run_once(load_config(("swipe", "serve")), wiring=wiring())
    return ctx.envelope(data={"checks": [], "summary": _summary(done)})


def _summary(done: Any) -> dict[str, Any]:
    return {
        "run_id": done.run_id, "outcome": done.outcome, "reason": done.reason,
        "message": done.message, "started_at": done.started_at, "ended_at": done.ended_at,
    }


def review_waiting(ctx: Any) -> Any:
    """Bring a person's ``swipe apply`` to its gate and hand back the run (U1078).

    The menu bar app's Review swipes action. :func:`auto_apply.attempt` drives
    it as a phone's Approve does: the acknowledgment minted as ``app`` by the
    ages rule, every kind of answer planned on a copy and rehearsed, then the
    gate left unanswered. The app opens its gate window on the run, where a
    person's answer is recorded as ``app`` bound to the digest shown; nothing
    is applied here. The setting is not read, since a person asks, and no run
    is kept, since the glance's reason is the unattended run's.
    """
    from cratekit.cli.output import load_config, timestamp
    from cratekit.swipe import apply_cli, approve, auto_apply

    started = timestamp()
    cfg = load_config(("swipe", "serve"))
    done = auto_apply.attempt(cfg, wiring(), verb=approve.VERB, answer=False, limit=None)
    if done.outcome == auto_apply.NOTHING:
        # U1230: never a bare nothing while an answer waits that no review can act on.
        done = dataclasses.replace(done, message=apply_cli.left_said(cfg))
    summary = _summary(dataclasses.replace(done, started_at=started, ended_at=timestamp()))
    if done.outcome == auto_apply.AT_GATE:
        summary["gate"] = auto_apply.GATE
    return ctx.envelope(data={"checks": [], "summary": summary})


def build_serve(parser: argparse.ArgumentParser, entry: Any) -> None:
    """Declare ``swipe serve``, as :mod:`cratekit.swipe.serve_cli` declares it."""
    from cratekit.swipe import serve_cli

    serve_cli.build_serve(parser, entry)
    parser.set_defaults(_handler=serve)


def serve(ctx: Any) -> Any:
    """Serve, with the dispatcher wired for the unattended apply."""
    from cratekit.swipe import serve_cli

    return serve_cli.serve(ctx, wiring=wiring())


__all__ = ["apply_waiting", "build_serve", "dispatch", "offered", "review_waiting", "serve", "wiring"]
