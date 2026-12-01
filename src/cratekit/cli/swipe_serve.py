"""``crate swipe serve``'s own layer: the dispatcher handed to the unattended apply (U994).

:mod:`cratekit.swipe.serve_cli` is the verb; the unattended run it starts
(:mod:`cratekit.swipe.auto_apply`) drives ``swipe apply`` and ``run decide``
through the dispatcher and reads the digest a run offered from the run's own
record, both of the command line's layer. A feature package may not import
them (KTD23), so this module, which may, hands them in. ``--apply-waiting``
(U1012) runs that same unattended run once, here, for the menu bar app when
rekordbox quits.

Layer: cli.
"""

from __future__ import annotations

import argparse
import io
from collections.abc import Sequence
from typing import Any

from cratekit.cli import gates
from cratekit.core import session


def dispatch(argv: Sequence[str]) -> Any:
    """One command line through the real dispatcher, in this process, its envelope back."""
    from cratekit import cli

    return cli.dispatch(list(argv), stderr=io.StringIO())


def offered(run_id: str, gate: str) -> str | None:
    """The digest ``gate`` offered on ``run_id``, read from the run's own record."""
    return gates.load(run_id).offers.get(gate)


def wiring() -> Any:
    """What the unattended apply is handed. The feature package is imported here,
    inside the function, so the command line builds with the module off."""
    from cratekit.swipe import auto_apply

    return auto_apply.Wiring(dispatch=dispatch, offered=offered, actor=session.APP_ACTOR)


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
    summary = {
        "run_id": done.run_id, "outcome": done.outcome, "reason": done.reason,
        "message": done.message, "started_at": done.started_at, "ended_at": done.ended_at,
    }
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


__all__ = ["apply_waiting", "build_serve", "dispatch", "offered", "serve", "wiring"]
