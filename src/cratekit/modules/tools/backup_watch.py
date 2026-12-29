"""The database portion stopped when rekordbox opens during it (U1102).

The menu bar app backs the database up when rekordbox quits, so rekordbox can
open again while the copy is on its way to the remote, and a copy read while
rekordbox writes opens cleanly and is torn. The portion therefore runs each of
its commands under :func:`watched_runner`, which scans the process table while
the command runs and stops it when rekordbox or its agent appears, and asks
:func:`reopened` before each command and after it: both processes still gone.
Otherwise the portion is refused ``rekordbox-running``. Before the identity marker
and after the last command :func:`changed` asks whether the database is still the
one the plan read, and one that is not refuses ``backup-database-changed`` (U1237).
Either way no record is kept and no
age is published, so nothing half written is counted as fresh. A copy stopped
before its marker is unmarked, so a restore's default walk steps over it; one
stopped after it holds a whole database, and its settings or share may be
partial, which the refusal says.

:mod:`cratekit.modules.tools.backup` imports this module last; import that one.
"""

from __future__ import annotations

import subprocess
import time

from cratekit.core import binaries
from cratekit.modules.tools import backup_record
from cratekit.modules.tools.backup import (
    Command,
    CommandResult,
    PortionPlan,
    ProcessLister,
    Runner,
    _not_confirmed_gone,
    subprocess_runner,
)

#: How often a running command's process table is read, in seconds.
WATCH_EVERY = 2.0

#: How long a stopped command has to exit before it is killed, in seconds.
STOP_GRACE = 10.0

#: What a command stopped by the watch says on standard error.
STOPPED = "stopped by cratekit: rekordbox or its agent opened while this ran"


def reopened(entry: PortionPlan) -> str:
    """Why the database portion must stop now, or "" when it may go on."""
    if _not_confirmed_gone(entry.lister):
        return "rekordbox or its agent opened while the database was being backed up"
    return ""


def changed(entry: PortionPlan, *, beside: bool = False) -> str:
    """Why the copy is not of the database the plan read, or "" when it is (U1237).

    ``beside`` asks the settings and the analysis share too, when the plan
    fingerprinted them.
    """
    if entry.database is not None:
        files, digest = entry.database
        if digest is None:
            return "the database could not be read to tell whether it changed while it was copied"
        if backup_record.database_fingerprint(files, ()) != digest:
            return "the database changed while it was copied"
    basis = entry.basis
    if beside and isinstance(basis, tuple):
        _key, fingerprint, fileset, folders, _lister = basis
        if backup_record.database_fingerprint(fileset, folders) != fingerprint:
            return "the database or a folder beside it changed while it was copied"
    return ""


def watched_runner(runner: Runner, lister: ProcessLister | None) -> Runner:
    """``runner``, with the real subprocess runner replaced by one that stops its
    command when rekordbox opens. A stand in runner is returned as it is."""
    if runner is not subprocess_runner:
        return runner

    def run(command: Command) -> CommandResult:
        return run_watched(command, lister)

    return run


def run_watched(
    command: Command, lister: ProcessLister | None, *, every: float | None = None
) -> CommandResult:
    """Run one command as :func:`subprocess_runner` does, stopping it when rekordbox opens.
    ``every`` is :data:`WATCH_EVERY` when None, read at call time."""
    every = WATCH_EVERY if every is None else every
    started = time.monotonic()
    process = subprocess.Popen(
        list(command.argv),
        stdin=subprocess.PIPE if command.feed is not None else subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        env=binaries.subprocess_env(),
    )
    # COMMUNICATE, NEVER WAIT: a command that fills a pipe while nothing reads it
    # never exits. A retried ``communicate`` loses no output.
    feed = command.feed
    stopped_at: float | None = None
    while True:
        try:
            stdout, stderr = process.communicate(input=feed, timeout=every)
            break
        except subprocess.TimeoutExpired:
            feed = None
            if stopped_at is None:
                if _not_confirmed_gone(lister):
                    stopped_at = time.monotonic()
                    process.terminate()
            elif time.monotonic() - stopped_at > STOP_GRACE:
                process.kill()
    stopped = stopped_at is not None
    if stopped:
        stderr = f"{stderr or ''}\n{STOPPED}".strip()
    returncode = process.returncode
    return CommandResult(
        returncode=returncode if returncode != 0 or not stopped else -15,
        stdout=stdout or "", stderr=stderr or "", elapsed=time.monotonic() - started,
    )


__all__ = ["STOPPED", "WATCH_EVERY", "changed", "reopened", "run_watched", "watched_runner"]
