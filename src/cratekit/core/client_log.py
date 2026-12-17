"""The streaming provider client's own log records, kept off the terminal (U1130).

The client library logs through the ``tidalapi`` logger and its children. With no
handler of its own, Python's last resort handler prints every warning and error
it logs to stderr, ahead of Cratekit's own output: a not found ISRC, an ISRC the
provider would not take and the raw response it answered with. :func:`quiet`
gives that logger one handler of Cratekit's, with propagation off, once at the
command line boundary. Nothing it logs reaches the terminal. A record at error
level or above is kept, a bounded number and each text once, so a run that fails
can name what the client said (:func:`kept`); everything below it is dropped.

Layer: core.
"""

from __future__ import annotations

import logging

#: The client library's logger, the parent of every logger it makes.
LOGGER = "tidalapi"

#: How many distinct records one run's warning names; the rest are counted.
KEEP = 20

#: How many records one process holds at most; past it they are only counted.
HOLD = 500

_RECORDS: list[str] = []
_SEEN = 0


class _Keeper(logging.Handler):
    """Keeps each error record's text, up to :data:`HOLD`, and counts every one."""

    def emit(self, record: logging.LogRecord) -> None:
        global _SEEN
        try:
            text = f"{record.name}: {record.getMessage()}"
        except Exception:  # noqa: BLE001 - a bad format string is still a record
            text = f"{record.name}: {record.msg!r}"
        _SEEN += 1
        if len(_RECORDS) < HOLD:
            _RECORDS.append(text)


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
    distinct = tuple(dict.fromkeys(_RECORDS[since:]))[:KEEP]
    shown = sum(1 for text in _RECORDS[since:] if text in distinct)
    return distinct, max(0, (_SEEN - since) - shown)


__all__ = ["HOLD", "KEEP", "LOGGER", "kept", "mark", "quiet"]
