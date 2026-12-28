"""The streaming provider client's own log records, kept off the terminal (U1130).

The client library logs through the ``tidalapi`` logger and its children. With no
handler of its own, Python's last resort handler prints every warning and error
it logs to stderr, ahead of Cratekit's own output: a not found ISRC, an ISRC the
provider would not take and the raw response it answered with. :func:`quiet`
gives that logger one handler of Cratekit's, with propagation off, once at the
command line boundary. Nothing it logs reaches the terminal. A record at error
level or above is kept, the latest :data:`HOLD` of them, so the run's envelope
can name what the client said (:func:`kept`), an address in it without its
query (R-3149); everything below it is dropped.

Layer: core.
"""

from __future__ import annotations

import logging
from collections import deque

from cratekit.core.cause import without_credentials

#: The client library's logger, the parent of every logger it makes.
LOGGER = "tidalapi"

#: How many distinct records one run's warning names; the rest are counted.
KEEP = 20

#: How many of the latest records one process holds; older ones are only counted.
HOLD = 500

#: The latest records, each with its place in the process's count.
_RECORDS: deque[tuple[int, str]] = deque(maxlen=HOLD)
_SEEN = 0


class _Keeper(logging.Handler):
    """Keeps the latest :data:`HOLD` error records' texts, and counts every one."""

    def emit(self, record: logging.LogRecord) -> None:
        global _SEEN
        try:
            text = f"{record.name}: {record.getMessage()}"
        except Exception:  # noqa: BLE001 - a bad format string is still a record
            text = f"{record.name}: {record.msg!r}"
        _RECORDS.append((_SEEN, without_credentials(text, every_query=True)))
        _SEEN += 1


def quiet() -> None:
    """Route the client's records to Cratekit's keeper, once, whoever calls it again."""
    logger = logging.getLogger(LOGGER)
    if not any(isinstance(handler, _Keeper) for handler in logger.handlers):
        logger.addHandler(_Keeper(level=logging.ERROR))
    logger.propagate = False


def mark() -> int:
    """How many records this process has met so far, for :func:`kept` to read past."""
    return _SEEN


def kept(since: int = 0) -> tuple[tuple[str, ...], int]:
    """Each distinct record met after ``since`` (a :func:`mark`), at most :data:`KEEP`
    in the order first met, and how many records met since are not among them."""
    met = [text for place, text in _RECORDS if place >= since]
    distinct = tuple(dict.fromkeys(met))[:KEEP]
    shown = sum(1 for text in met if text in distinct)
    return distinct, max(0, (_SEEN - since) - shown)


__all__ = ["HOLD", "KEEP", "LOGGER", "kept", "mark", "quiet"]
