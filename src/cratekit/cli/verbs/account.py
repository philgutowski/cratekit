"""``crate account rebind``: a person releases a library from its streaming account (U976).

The one way a library's binding changes. It refuses while the library has an
open job that may open the account, naming each, adopted binding or not, since
that work was approved against the account bound now and would run on
whichever signs in next (R-2140). Once its gate is answered, it retires each
cancelled or retryably failed job of those kinds under a cause that is not
retryable, so no resume re-arms it on the next account. It refuses while the library holds any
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

#: The reason a rebind closes a library's resumable account work under for good:
#: the work is another account's now, the one the library was released from.
RETIRED = "provider-account-mismatch"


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


def _account_work(cfg) -> tuple[jobs.Job, ...] | None:
    """This library's jobs of the kinds that may open the account, None if unreadable.

    Read off the queue without writing it, so a library with no queue has
    none; an unknown state reads as open, as the store reads it.
    """
    try:
        found = jobs.read_jobs(jobs.queue_path(cfg))
    except (sqlite3.Error, OSError):
        return None
    return tuple(
        job
        for job in found
        if job.library_id == cfg.library.volume_id and job.handler_key not in OFF_ACCOUNT_JOBS
    )


def _named(job: jobs.Job) -> str:
    return f"job {job.job_id} ({job.handler_key}, {job.state})"


def account_jobs(cfg) -> tuple[str, ...]:
    """Each open job of this library that may open the account, named (R-2140).

    A queue that cannot be read is named as holding, since what it holds is
    not known.
    """
    work = _account_work(cfg)
    if work is None:
        return (QUEUE_UNREADABLE,)
    return tuple(_named(job) for job in work if job.is_open())


def resumable(cfg) -> tuple[jobs.Job, ...]:
    """This library's closed account work a resume would re-arm (R-2140).

    ``jobs.retry`` re-arms a cancelled job and a failed one whose cause is
    retryable or absent, so either would run on whichever account is bound
    when it is resumed.
    """
    return tuple(
        job
        for job in _account_work(cfg) or ()
        if job.state in (jobs.JobState.CANCELLED, jobs.JobState.FAILED)
        and (job.cause is None or job.cause.retryable)
    )


def _retire(cfg, closed: tuple[jobs.Job, ...], was: str) -> tuple[str, ...]:
    """Close each job for good under :data:`RETIRED`, so ``jobs.retry`` refuses it.

    Returns each job retired, named, for the run's report.
    """
    if not closed:
        return ()
    cause = refuse(
        RETIRED,
        f"this job was approved against the {was} and was retired by crate account "
        f"rebind before it released the library, so it never runs on another account",
        steps=("queue the work again under the account the library is bound to now",),
        scope=Scope.RUN,
    ).cause
    with jobs.open_store(jobs.queue_path(cfg)) as store:
        for job in closed:
            jobs.transition(store, job.job_id, job.state, cause=cause)
    return tuple(_named(job) for job in closed)


def _retired_check(retired: tuple[str, ...]) -> list[dict]:
    """The report line naming what the answer retired, none when it retired nothing."""
    if not retired:
        return []
    return [{
        "key": "account.work",
        "title": "the library's closed account work",
        "status": "ok",
        "detail": (
            f"retired for good, so no resume runs it on the next account: "
            f"{', '.join(retired)}; queue that work again once the new account is bound"
        ),
        "remedy": None,
    }]


def _refuse_open_work(cfg, record, *, bound: bool) -> None:
    work = account_jobs(cfg)
    if not work:
        return
    if work == (QUEUE_UNREADABLE,):
        message = (
            "this library's job queue cannot be read, so whether it holds account work "
            "that would run on whichever account signs in next is not known, and it "
            "was not rebound"
        )
        steps: tuple[str, ...] = (
            "make the job queue readable again, then run crate account rebind again",
        )
    else:
        whose = "the account it is bound to" if bound else "the account it was used with"
        message = (
            f"this library has account work still open ({', '.join(work)}), approved "
            f"against {whose}, which would run on whichever account signs in next, so "
            f"it was not rebound"
        )
        steps = (
            "finish each job with crate job resume, or stop it with crate job cancel",
            "then run crate account rebind again",
        )
    raise refuse(
        "provider-account-rebind-held",
        message,
        steps=steps,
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
        recorded, shown = None, "unreadable"
    # Before the question, so nobody is asked a rebinding that cannot happen.
    # The invocation that carries the answer runs this again, so work queued
    # while the question waited refuses it too.
    _refuse_open_work(cfg, place.record, bound=shown is not None)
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
        # Closed account work is shown, since the rebind retires it for good.
        context={
            "bound": shown, "holding": list(holding),
            "retiring": [_named(job) for job in resumable(cfg)],
        },
    )
    if option == "abort":
        return ctx.envelope(
            data={"checks": [], "summary": {"rebound": False, "aborted": True}},
            outcome=Outcome.NO_OP,
        )
    # Retired before the record goes, and the open work read again after, so
    # a job resumed while this ran is refused rather than rebound over.
    was_account = (
        f"{recorded.provider} account {recorded.account}"
        if recorded is not None
        else "account this library was used with" if shown is None
        else "account this library was bound to"
    )
    retired = _retire(cfg, resumable(cfg), was_account)
    _refuse_open_work(cfg, place.record, bound=shown is not None)
    removed, was = account_binding.unbind(cfg)
    if not removed:
        # A run that retired work wrote, so it is no no-op, and says what it closed.
        return ctx.envelope(
            data={
                "checks": _retired_check(retired),
                "summary": {"rebound": False, "bound": None, "retired": list(retired)},
            },
            outcome=Outcome.OK if retired else Outcome.NO_OP,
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
                },
                *_retired_check(retired),
            ],
            "summary": {
                "rebound": True, "released": was.to_json() if was is not None else "unreadable",
                "retired": list(retired),
            },
        }
    )

__all__ = [
    "GATE", "OFF_ACCOUNT_JOBS", "QUEUE_UNREADABLE", "RETIRED", "account_jobs", "build_rebind",
    "rebind", "resumable",
]
