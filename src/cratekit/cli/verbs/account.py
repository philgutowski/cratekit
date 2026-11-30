"""``crate account rebind``: a person releases a library from its streaming account (U976).

The one way a library's binding changes. It refuses while the library has an
open job that may open the account, naming each, adopted binding or not, since
that work was approved against the account bound now and would run on
whichever signs in next (R-2140). It refuses while the library holds any
account state, naming what holds it, unless the binding adopted that state
when it was taken (``account_binding.assert_unheld``), and refuses without a controlling
terminal, since a rebinding nobody sat at is the swap the binding exists to
stop. Its gate is explicit, so the invocation that raises it cannot answer it.
It removes the record and opens no account: the next account verb binds the
library to the account the stored session signs in as, and says so.

Beside ``crate login``, the other verb about the streaming account's session.
"""

from __future__ import annotations

import sqlite3

from cratekit.acquire import account_binding
from cratekit.cli.output import Envelope, load_config
from cratekit.core import jobs, session
from cratekit.core.cause import CratekitError, Outcome, Scope, refuse
from cratekit.core.exit_codes import Remedy

#: The gate this verb asks, by name.
GATE = "account.rebind.confirm"

#: The job kinds that never open the streaming account, by handler key. Every
#: other open job of the library is account work a rebind refuses over, a key
#: this build does not know included, so a worker added later counts until it
#: is declared here (R-2140).
OFF_ACCOUNT_JOBS: frozenset[str] = frozenset({
    "adopt.apply", "adopt.move", "adopt.scan", "analyze.restamp", "analyze.run",
    "analyze.vocals", "backup.run", "master", "rebuild", "route.resort", "tag.retag",
})

#: How a job queue that cannot be read is named, since what it holds is not known.
QUEUE_UNREADABLE = "the job queue (unreadable)"


def build_rebind(parser, entry) -> None:
    """Declare the verb's arguments, which are none, and no ``--yes``."""
    del entry
    parser.set_defaults(_handler=rebind)


def _gate(entry):
    for spec in entry.gates:
        if spec.name == GATE:
            return spec
    raise refuse(
        "internal-error",
        f"{entry.name} declares no gate called {GATE!r}, so there is no question to ask",
        remedy=Remedy.REPORT_DEFECT,
    )


def account_jobs(cfg) -> tuple[str, ...]:
    """Each open job of this library that may open the account, named (R-2140).

    Read off the queue without writing it, so a library with no queue has
    none. A queue that cannot be read is named as holding; an unknown state
    reads as open, as the store reads it.
    """
    try:
        found = jobs.read_jobs(jobs.queue_path(cfg))
    except (sqlite3.Error, OSError):
        return (QUEUE_UNREADABLE,)
    return tuple(
        f"job {job.job_id} ({job.handler_key}, {job.state})"
        for job in found
        if job.is_open()
        and job.library_id == cfg.library.volume_id
        and job.handler_key not in OFF_ACCOUNT_JOBS
    )


def _refuse_open_work(cfg, record) -> None:
    work = account_jobs(cfg)
    if work:
        raise refuse(
            "provider-account-rebind-held",
            f"this library has account work still open ({', '.join(work)}), approved "
            f"against the account it is bound to, which would run on whichever account "
            f"signs in next, so it was not rebound",
            steps=(
                "finish each job with crate job resume, or stop it with crate job cancel",
                "then run crate account rebind again",
            ),
            scope=Scope.RUN,
            detail={"jobs": list(work), "record": str(record)},
        )


def rebind(ctx, *, terminal=None) -> Envelope:
    """Refuse over held account state, show the binding, ask, and remove it.

    ``terminal`` is a test seam, not an override.
    """
    cfg = load_config(("cli", "verbs", "account"))
    place = account_binding.where(cfg)
    assert place is not None
    # An unreadable record is shown as such and may be removed: a person at a
    # terminal repairing it is what this verb is for.
    try:
        recorded = account_binding.read(place.record)
        shown: object = recorded.to_json() if recorded is not None else None
    except CratekitError:
        shown = "unreadable"
    # Before the question, so nobody is asked a rebinding that cannot happen.
    # The invocation that carries the answer runs this again, so work queued
    # while the question waited refuses it too.
    _refuse_open_work(cfg, place.record)
    holding = account_binding.assert_unheld(cfg)
    probe = terminal or session.has_controlling_terminal
    if not probe():
        raise refuse(
            "provider-account-rebind-no-terminal",
            "this invocation has no controlling terminal, so there is nobody here to "
            "rebind this library to another streaming account; a rebinding is a "
            "person's act at a terminal",
            steps=("run crate account rebind from a terminal",),
            scope=Scope.RUN,
            detail={"record": str(place.record)},
        )
    option = ctx.gate.require(
        _gate(ctx.entry),
        # What an adopted binding leaves held is shown, since releasing it lets
        # the next login take that state as its account's.
        context={"bound": shown, "holding": list(holding)},
    )
    if option == "abort":
        return ctx.envelope(
            data={"checks": [], "summary": {"rebound": False, "aborted": True}},
            outcome=Outcome.NO_OP,
        )
    removed, was = account_binding.unbind(cfg)
    if not removed:
        return ctx.envelope(
            data={"checks": [], "summary": {"rebound": False, "bound": None}},
            outcome=Outcome.NO_OP,
        )
    released = (
        f"released from the {was.provider} account {was.account}"
        if was is not None
        else "its unreadable binding record removed"
    )
    return ctx.envelope(
        data={
            "checks": [
                {
                    "key": "account.binding",
                    "title": "the library's streaming account",
                    "status": "ok",
                    "detail": (
                        f"{released}; the next account verb binds the account the stored "
                        f"session signs in as"
                    ),
                    "remedy": None,
                }
            ],
            "summary": {
                "rebound": True, "released": was.to_json() if was is not None else "unreadable",
            },
        }
    )

__all__ = ["GATE", "build_rebind", "rebind"]
