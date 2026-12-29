"""``crate status --owed``: what Cratekit still owes, each with the command that clears it (U1188).

A projection of readers other verbs already own, as the glance is (U960): one
small function per kind, each answering its entries, or one entry
``{kind, unreadable}`` when its source could not be read, so a source nobody
could read is never shown as zero or as nothing owed. A kind whose source
reads empty answers no entry.

READS ONLY. The job and review queues are opened by
:func:`cratekit.core.private_store.read_only`, so a queue never made stays
unmade and a write through one is refused by SQLite; no job is started, no
network service is called and no run record is kept (the entry's
``records_run=False``). Imported only inside the ``--owed`` branch of
:func:`cratekit.cli.status.status`, so plain status, which the menu bar app
polls every minute, loads none of it.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from contextlib import nullcontext
from typing import Any

from cratekit.cli import status_glance
from cratekit.cli.status import PAIR_ACCOUNT_GATE, PAIR_REKORDBOX_GATE
from cratekit.core import config, convergence, jobs, preflight, profiles, review

#: The kinds, in the order the list carries them.
PAIRS_WAITING = "pairs-waiting"
RESORT_DUE = "resort-due"
REVIEW_OPEN = "review-open"
HELD_BACK = "held-back"
LABEL_HELD = "label-held"
KINDS: tuple[str, ...] = (
    PAIRS_WAITING, jobs.APPROVED_NOT_RUN, RESORT_DUE, REVIEW_OPEN, HELD_BACK, LABEL_HELD,
)

#: The key a source that could not be read carries, the glance's own word.
UNREADABLE = status_glance.UNREADABLE

#: The module ``label-held`` belongs to, read only while it is on.
LABELS_MODULE = "labels"

#: The gates a pair run waits at.
PAIR_GATES: frozenset[str] = frozenset({PAIR_REKORDBOX_GATE, PAIR_ACCOUNT_GATE})

Entry = dict[str, Any]


def _entry(kind: str, count: int, detail: str, command: str) -> Entry:
    return {"kind": kind, "count": count, "detail": detail, "command": command}


def _unreadable(kind: str, exc: BaseException) -> Entry:
    return {"kind": kind, UNREADABLE: f"{type(exc).__name__}: {exc}"}


def is_unreadable(entry: Any) -> bool:
    return isinstance(entry, dict) and UNREADABLE in entry


def pairs_waiting(runs: list[status_glance.LoadedRun] | Exception) -> list[Entry]:
    """One entry per ``sync pair`` run waiting at either of its gates, from the run records.

    A record that will not load could be a pair run, so it is an unreadable
    entry of its own, never left out; a directory that cannot be listed makes
    the kind unreadable.
    """
    if isinstance(runs, Exception):
        return [_unreadable(PAIRS_WAITING, runs)]
    found: list[Entry] = []
    for path, state in runs:
        if isinstance(state, Exception):
            found.append(_unreadable(
                PAIRS_WAITING, RuntimeError(f"the run record {path.stem} could not be read: {state}")
            ))
            continue
        if state.open_gate not in PAIR_GATES:
            continue
        found.append(_entry(
            PAIRS_WAITING, 1,
            f"run {state.run_id} waits at {state.open_gate}, started {state.created}",
            f"crate run show {state.run_id}",
        ))
    return found


def approved_not_run(cfg: config.Config) -> list[Entry]:
    """One entry per job of this library an approval queued and nobody has run (U1213).

    The approval is the run a job froze under :data:`cratekit.core.jobs.GATE_RUN_KEY`,
    and the command is its verb's own resume builder's, the one its queueing
    envelope warned with. An intake job is never named: a set freezes the run
    that answered for its account playlist, and waits for the next pass by
    design. A job whose command cannot be built is unreadable, never left out.
    """
    from cratekit.cli import jobs as cli_jobs  # noqa: PLC0415 - the resume builders

    kind = jobs.APPROVED_NOT_RUN
    try:
        store = jobs.read_store()
        if store is None:
            return []
        with store:
            queued = jobs.list_jobs(store, states=(jobs.JobState.QUEUED,))
    except Exception as exc:  # noqa: BLE001 - every failure to read is said, never folded
        return [_unreadable(kind, exc)]
    found: list[Entry] = []
    for job in queued:
        run = (job.payload or {}).get(jobs.GATE_RUN_KEY)
        if not run or job.library_id != cfg.library.volume_id:
            continue
        if job.handler_key in cli_jobs.INTAKE_HANDLERS:
            continue
        try:
            command = jobs.command_line(cli_jobs.argv_for(job))
        except Exception as exc:  # noqa: BLE001 - as above, the job is still named
            found.append(_unreadable(
                kind, RuntimeError(f"the command that runs job {job.job_id} could not be read: {exc}")
            ))
            continue
        since = (
            f"started {job.attempts} time(s) and not finished"
            if job.attempts else "never run, so nothing it approved is written"
        )
        found.append(_entry(
            kind, 1,
            f"{job.handler_key} job {job.job_id}, approved in run {run} and queued on "
            f"{job.created[:10]}, {since}; drop it with crate job cancel {job.job_id}, "
            f"or finish it",
            command,
        ))
    return found


def resort_due(cfg: config.Config) -> list[Entry]:
    """The trees the convergence record marks blocking, which ``route resort`` converges."""
    try:
        blocking = convergence.read(cfg).blocking_trees()
    except Exception as exc:  # noqa: BLE001 - every failure to read is said, never folded
        return [_unreadable(RESORT_DUE, exc)]
    if not blocking:
        return []
    return [_entry(
        RESORT_DUE, len(blocking),
        f"{len(blocking)} tree(s) a resort still owes: {', '.join(blocking)}",
        "crate route resort",
    )]


def review_open(cfg: config.Config) -> list[Entry]:
    """Unresolved review items, one entry per declared queue that holds any.

    Items in a queue this build does not declare are counted against the
    whole and given an entry of their own, so they are never lost between the
    per queue counts. A queue never made holds nothing and is not created.
    """
    try:
        store = review.read_store(cfg)
        if store is None:
            return []
        with store:
            total = review.count_unresolved(store)
            counts = [(str(queue), review.count_unresolved(store, queue=str(queue)))
                      for queue in review.Queue]
    except Exception as exc:  # noqa: BLE001 - every failure to read is said, never folded
        return [_unreadable(REVIEW_OPEN, exc)]
    found = [
        _entry(REVIEW_OPEN, count, f"{count} open item(s) in the {queue} queue",
               f"crate review list --queue {queue}")
        for queue, count in counts if count
    ]
    rest = total - sum(count for _queue, count in counts)
    if rest:
        found.append(_entry(
            REVIEW_OPEN, rest,
            f"{rest} open item(s) in queues this build does not declare", "crate review list",
        ))
    return found


def held_back(cfg: config.Config) -> list[Entry]:
    """The rows taken playlists an earlier pass could not mark still owe (U1113).

    The listing's own reading, :func:`cratekit.intake.missing_cli.held_back`,
    on queues opened for reading alone. The next pass's listing joins them, so
    ``crate sync land`` clears them. A job whose reports could not be read is
    unreadable, since what it owes is not counted.
    """
    from cratekit.intake import missing_cli  # noqa: PLC0415 - the listing's own reading

    try:
        store = jobs.read_store()
        if store is None:
            return []
        with store:
            found = missing_cli.held_back(
                store, read_review=lambda: review.read_store(cfg) or nullcontext()
            )
    except Exception as exc:  # noqa: BLE001 - every failure to read is said, never folded
        return [_unreadable(HELD_BACK, exc)]
    entries: list[Entry] = []
    if found.rows:
        playlists = len({origin for origin, _row in found.rows})
        entries.append(_entry(
            HELD_BACK, len(found.rows),
            f"{len(found.rows)} track(s) {playlists} playlist(s) taken by earlier passes "
            f"still owe, held unmarked; the next pass lists, downloads and lands them",
            "crate sync land",
        ))
    entries += [
        _unreadable(HELD_BACK, RuntimeError(f"the reports of job {job.job_id} could not be read: {why}"))
        for job, why in found.unread
    ]
    return entries


def label_held(cfg: config.Config) -> list[Entry]:
    """Releases the label genre gate holds, as ``crate label held`` lists them."""
    try:
        store = review.read_store(cfg)
        if store is None:
            return []
        with store:
            held = review.holds(store, queue=str(review.Queue.LABEL_RELEASE))
    except Exception as exc:  # noqa: BLE001 - every failure to read is said, never folded
        return [_unreadable(LABEL_HELD, exc)]
    if not held:
        return []
    return [_entry(
        LABEL_HELD, len(held), f"{len(held)} release(s) the label genre gate holds back",
        "crate label held",
    )]


def _modules(cfg: config.Config) -> frozenset[str]:
    return frozenset(profiles.resolve(cfg.profile.name, dict(cfg.modules.explicit)).modules)


def _volume_unread(cfg: config.Config) -> str | None:
    """Why the library volume's records cannot be believed, or None when they can.

    The convergence record, the review queue and the records a held back
    reading asks live on the library volume, where a missing file and a
    missing volume look the same, so they are read only when
    ``core.preflight``'s rule says the volume's state may be believed, as the
    glance's backup ages are. Otherwise each is unreadable, never nothing owed.
    """
    try:
        mount = preflight.resolve_mount_state(cfg.library.root, cfg.library.volume_id)
    except Exception as exc:  # noqa: BLE001 - every failure to read is said, never folded
        return f"the library volume's state could not be read: {type(exc).__name__}: {exc}"
    if preflight.library_state_is_readable(mount):
        return None
    return (
        f"this kind is read from the library volume, and this run could not establish "
        f"that the volume is there ({mount.state.value}), so nothing at the configured "
        f"root was read"
    )


def owed(
    cfg: config.Config, *, runs: list[status_glance.LoadedRun] | Exception
) -> list[Entry]:
    """Every entry, kind by kind; a module that is off is never read.

    The run records and the job queue are this account's; every other kind
    waits on the volume.
    """
    on_volume: list[tuple[str, Callable[[], list[Entry]]]] = [
        (RESORT_DUE, lambda: resort_due(cfg)),
        (REVIEW_OPEN, lambda: review_open(cfg)),
        (HELD_BACK, lambda: held_back(cfg)),
        *([(LABEL_HELD, lambda: label_held(cfg))] if LABELS_MODULE in _modules(cfg) else []),
    ]
    found: list[Entry] = [*pairs_waiting(runs), *approved_not_run(cfg)]
    away = _volume_unread(cfg)
    for kind, read in on_volume:
        found += [{"kind": kind, UNREADABLE: away}] if away is not None else read()
    return found


def unreadable_kinds(found: Sequence[Entry]) -> list[str]:
    """The kinds with an entry that could not be read, once each, in list order."""
    return list(dict.fromkeys(entry["kind"] for entry in found if is_unreadable(entry)))


__all__ = [
    "HELD_BACK", "KINDS", "LABELS_MODULE", "LABEL_HELD", "PAIRS_WAITING", "PAIR_GATES",
    "RESORT_DUE", "REVIEW_OPEN", "UNREADABLE", "approved_not_run", "held_back", "is_unreadable", "label_held",
    "owed", "pairs_waiting", "resort_due", "review_open", "unreadable_kinds",
]
