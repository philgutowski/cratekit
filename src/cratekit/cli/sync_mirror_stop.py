"""The account mirror's last stop at its own call ceiling (R-2817).

A sync pass plans the account mirror last, under a ceiling of its own
(``[provider] mirror_calls``). A plan that stops at that ceiling keeps nothing,
so planning it again at the same ceiling spends the same calls and stops
again. The pass records the stop here, and the next pass at a ceiling no
higher plans nothing and says so; a plan that reaches its gate, or has
nothing to write, clears it. The file is the tool's own bookkeeping, never a
library, database or account fact.

Beside it, the calls the last whole plan spent (R-2826): a plan that reached
its gate, had nothing to write or was withdrawn, with no folder refused. Under
a night pass whose line is too small for it, the mirror's ceiling held to the
night's hour or the night's remainder below it, the mirror is not planned, so
a firing spends nothing on a plan its ceiling or the night cannot finish. What
the hour has left after the pass's own work is not weighed, so the hour's line
can still stop a plan (R-2828). Until a whole plan is recorded nothing is
skipped.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cratekit.core import config

#: The declared state entry.
STATE_KEY = "mirror_stop"
#: R-2826. The declared state entry of the last whole plan's calls.
WHOLE_KEY = "mirror_whole"
#: The shape this build writes and reads.
SCHEMA = 1


@dataclass(frozen=True, slots=True)
class Stop:
    """A plan that stopped at its own ``ceiling`` after ``calls``, at ``at`` (UTC, ISO)."""

    ceiling: int
    calls: int
    at: str

    def blocks(self, ceiling: int) -> bool:
        """Whether a plan at ``ceiling`` would stop again: one no higher than the stop's."""
        return int(ceiling) <= self.ceiling


@dataclass(frozen=True, slots=True)
class Whole:
    """The last whole plan: ``calls`` spent on it, at ``at`` (UTC, ISO) (R-2826)."""

    calls: int
    at: str


def path() -> Path:
    return config.state_path(STATE_KEY)


def whole_path() -> Path:
    return config.state_path(WHOLE_KEY)


def _whole(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def _load(where: Path) -> tuple[dict[str, Any] | None, str | None]:
    """The file's fields, or None and why it could not be read, None for no file."""
    try:
        data = json.loads(where.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None, None
    except OSError as exc:
        return None, f"{where.name} could not be read ({type(exc).__name__})"
    except ValueError:
        return None, f"{where.name} is not JSON"
    return (data if isinstance(data, dict) else {}), None


def _save(payload: dict[str, Any], where: Path) -> str | None:
    """Write ``payload`` with the schema; why it could not be written, or None."""
    try:
        text = json.dumps({"schema": SCHEMA, **payload}, sort_keys=True) + "\n"
        config.atomic_write_bytes(text.encode("utf-8"), where)
    except OSError as exc:
        return f"{where.name} could not be written ({type(exc).__name__})"
    return None


def read(target: Path | None = None) -> tuple[Stop | None, str | None]:
    """The recorded stop or None, and why it could not be read, or None.

    NO FILE IS NO STOP; a file that cannot be understood is named, never read
    as no stop.
    """
    where = target if target is not None else path()
    fields, why = _load(where)
    if fields is None:
        return None, why
    ceiling, calls, at = _whole(fields.get("ceiling")), _whole(fields.get("calls")), fields.get("at")
    if fields.get("schema") != SCHEMA or ceiling is None or calls is None or not isinstance(at, str):
        return None, f"{where.name} holds no stop this build reads"
    return Stop(ceiling=ceiling, calls=calls, at=at), None


def record(stop: Stop, target: Path | None = None) -> str | None:
    """Write ``stop``; why it could not be written, or None."""
    where = target if target is not None else path()
    return _save({"ceiling": stop.ceiling, "calls": stop.calls, "at": stop.at}, where)


def read_whole(target: Path | None = None) -> tuple[Whole | None, str | None]:
    """The last whole plan or None, and why it could not be read, or None (R-2826).

    NO FILE IS NO PLAN YET; a file that cannot be understood is named, never
    read as none.
    """
    where = target if target is not None else whole_path()
    fields, why = _load(where)
    if fields is None:
        return None, why
    calls, at = _whole(fields.get("calls")), fields.get("at")
    if fields.get("schema") != SCHEMA or calls is None or not isinstance(at, str):
        return None, f"{where.name} holds no plan this build reads"
    return Whole(calls=calls, at=at), None


def record_whole(whole: Whole, target: Path | None = None) -> str | None:
    """Write ``whole``; why it could not be written, or None (R-2826)."""
    where = target if target is not None else whole_path()
    return _save({"calls": whole.calls, "at": whole.at}, where)


def clear(target: Path | None = None) -> str | None:
    """Remove the recorded stop; why it could not be removed, or None."""
    where = target if target is not None else path()
    try:
        where.unlink(missing_ok=True)
    except OSError as exc:
        return f"{where.name} could not be removed ({type(exc).__name__})"
    return None


__all__ = [
    "SCHEMA", "STATE_KEY", "WHOLE_KEY", "Stop", "Whole", "clear", "path", "read", "read_whole",
    "record", "record_whole", "whole_path",
]
