"""No write to the live database beside a backup that is copying it (U1237).

A database backup takes minutes, and it starts when rekordbox quits, which is
when a session or a phone is free to write. A copy read across a write opens
cleanly and is a mix of before and after.

ONE ADVISORY LOCK, HELD TWO WAYS. A backup holds it alone around its database
portion, plan, copy and age alike (:mod:`cratekit.modules.tools.backup_alone`).
A guarded write holds it shared for its whole session, taken by
``session.assert_gates``. The kernel grants one or the other, so there is no
moment at which each has looked and neither has seen the other.

NEITHER WAITS ON THE OTHER FOR EVER. A write never waits: it is refused, and
what it holds is let go. A backup waits a bounded time and holds nothing a
write asks for while it does. A holder that dies lets go with its process, so
no crashed job is ever cleared by hand. The job written inside is for the
refusal's words and is never the liveness test.

A RECOVERY IS NEVER REFUSED HERE. It holds the lock when it can, so a backup
that starts later waits for it, and goes on without it when it cannot; the
backup then finds its database changed and publishes no age.

Beside the library and not per installation, so a rehearsal, whose copy has a
state folder of its own, has a lock of its own. A files portion takes nothing.

Layer: core.
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from typing import Any

from cratekit.core import config
from cratekit.core.cause import CratekitError, refuse
from cratekit.core.exit_codes import Remedy

#: The declared state entry the lock is kept in.
STATE_KEY = "database_backup_lock"

#: The reason a write refuses with, declared in ``cause.REASONS``.
RUNNING = "database-backup-running"


def _holder(text: str) -> Mapping[str, Any]:
    """What the backup wrote inside, or nothing where it cannot be read."""
    try:
        found = json.loads(text)
    except ValueError:
        return {}
    return found if isinstance(found, Mapping) else {}


def _running(cfg: config.Config, holder: Mapping[str, Any]) -> CratekitError:
    job = holder.get("job_id")
    since = holder.get("acquired")
    who = (f"job {job}" if job else "its job could not be read") + (f", since {since}" if since else "")
    return refuse(
        RUNNING,
        f"a backup is copying this library's rekordbox database ({who}), and a write now would "
        f"leave the copy a mix of before and after, so nothing was written. Run this again once "
        f"the backup has finished, usually within a few minutes"
        + (f"; crate job show {job} says how far it is" if job else ""),
        remedy=Remedy.WAIT_FOR_HOLDER,
        retryable=True,
        origin=("backup_lock",),
        detail={"job_id": job, "lock": str(config.state_path(STATE_KEY, cfg))},
    )


@contextmanager
def held_by_write(cfg: config.Config, *, recovery: bool = False) -> Iterator[None]:
    """Hold off a database backup for one guarded session, or refuse beside a running one.

    ``recovery`` is never refused, whatever the lock answers. Shared, so a caller
    that records something before its write may hold it around that write's own. A
    library that is not there gains no folder where its drive would mount; the
    write's own gates say what is missing.
    """
    if not cfg.library.root.is_dir():
        yield
        return
    handle = None
    try:
        try:
            handle, had = config.lock_now(config.state_path(STATE_KEY, cfg), shared=True)
        except OSError:
            if not recovery:
                raise
            had = True
        if not had and not recovery:
            handle.seek(0)
            raise _running(cfg, _holder(handle.read()))
        yield
    finally:
        if handle is not None:
            handle.close()  # closing the descriptor releases the lock; the file stays


__all__ = ["RUNNING", "STATE_KEY", "held_by_write"]
