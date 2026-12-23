"""The file half of a genre write, held off while a rehearsal writes its row half (U1179).

A rehearsal of ``tag rows``, ``tag suggest``, ``tag set`` or ``tag campaign``
(U1195) writes a disposable copy of the database, WHOSE ROWS NAME THE LIBRARY'S
OWN MUSIC FILES, so a file written there is a live file written (R-1810,
R-1927). Each apply is told to leave its file half out (``files=False``). This is the guard behind that
switch: while a rehearsal holds the file half, every function that writes a
music file for these verbs refuses before it touches one, so a rehearsal whose
switch was lost refuses rather than writes.

Layer: modules. It reads nothing and names no verb.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from cratekit.core.cause import refuse
from cratekit.core.exit_codes import Remedy

_ORIGIN = ("tagging", "file_half")

_HELD: ContextVar[bool] = ContextVar("cratekit_tagging_file_half_held", default=False)


@contextmanager
def held() -> Iterator[None]:
    """Hold the file half off for the body, a rehearsal's write on its copy."""
    token = _HELD.set(True)
    try:
        yield
    finally:
        _HELD.reset(token)


def assert_free(count: int) -> None:
    """Refuse, before the first of ``count`` files, when a rehearsal holds the file half."""
    if not _HELD.get():
        return
    raise refuse(
        "internal-error",
        f"a rehearsal reached the write of {count} music file(s), and its copy's rows name "
        f"the library's own files, so no file was written; this is a defect, report it",
        remedy=Remedy.REPORT_DEFECT,
        origin=_ORIGIN,
        detail={"files": count},
    )


__all__ = ["assert_free", "held"]
