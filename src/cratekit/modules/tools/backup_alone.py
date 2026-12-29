"""The backup's half of the lock that keeps a write and a database copy apart (U1237).

:func:`held` is taken around a database portion's plan, copy and published age,
so what the plan fingerprinted is what is copied. It waits a bounded time for a
write under way, holding nothing a write asks for, and then says so with nothing
sent. The write's half, and why neither can wait for ever, is
:mod:`cratekit.core.backup_lock`.

Layer: modules.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from datetime import datetime, timezone

from cratekit.core import config, session
from cratekit.core.cause import CratekitError, refuse
from cratekit.core.exit_codes import Remedy

#: The declared state entry, ``core.backup_lock.STATE_KEY`` spelled here; a test pins them equal.
STATE_KEY = "database_backup_lock"

#: How long a backup waits for a write under way, and how often it asks, in seconds.
WAIT_SECONDS = 120.0
POLL_SECONDS = 1.0


def _still_held(cfg: config.Config, words: str) -> CratekitError:
    """The refusal after the wait. ``words`` are the lock's own, a backup's while one
    holds it, and a dead write's name can be left in the session lock: a write is named
    only where no backup's words stand beside it."""
    holder = None if words else session.read_lock_holder(session.lock_path(cfg))
    what = (
        f"a write to this library was still under way ({holder.describe()})"
        if holder is not None
        else "another backup of this database, or a write to it, was still under way"
    )
    return refuse(
        "session-lock-held",
        f"{what} after {WAIT_SECONDS:.0f} seconds, so the database was not backed up and nothing "
        f"of it was sent. The last backup's age stands. Back up again once it has finished",
        remedy=Remedy.WAIT_FOR_HOLDER,
        retryable=True,
        origin=("modules.tools.backup", "backup.cli"),
        detail={"holder": holder.to_json() if holder is not None else None},
    )


@contextmanager
def held(cfg: config.Config, *, job_id: str | None) -> Iterator[None]:
    """Keep every guarded write out while the database is copied, or say what is in the way."""
    if not cfg.library.root.is_dir():
        # No write session opens on a library that is not there, and no lock file is
        # made where its drive would mount. The portion says what is missing.
        yield
        return
    path = config.state_path(STATE_KEY, cfg)
    # Made here, so a folder this account cannot write says so and is never read as held.
    config.mkdir_private(path.parent)
    path.touch(mode=config.PRIVATE_FILE_MODE)
    with config.lock_within(
        path, wait_s=WAIT_SECONDS, poll_s=POLL_SECONDS, sleep=time.sleep
    ) as had:
        if not had:
            raise _still_held(cfg, path.read_text(encoding="utf-8"))
        said = {"job_id": job_id, "pid": os.getpid(),
                "acquired": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        # Written in place, never replaced: the lock is on this file, not its name.
        path.write_text(json.dumps(said), encoding="utf-8")
        try:
            yield
        finally:
            # So the next backup is never named as this one before it has written its own.
            with suppress(OSError):
                path.write_text("", encoding="utf-8")


__all__ = ["POLL_SECONDS", "STATE_KEY", "WAIT_SECONDS", "held"]
