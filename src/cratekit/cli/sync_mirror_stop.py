"""The account mirror's last stop at its own call ceiling (R-2817).

A sync pass plans the account mirror last, under a ceiling of its own
(``[provider] mirror_calls``). A plan that stops at that ceiling keeps nothing,
so planning it again at the same ceiling spends the same calls and stops
again. The pass records the stop here, and the next pass at a ceiling no
higher plans nothing and says so; a plan that reaches its gate, or has
nothing to write, clears it. The file is the tool's own bookkeeping, never a
library, database or account fact.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cratekit.core import config

#: The declared state entry.
STATE_KEY = "mirror_stop"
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


def path() -> Path:
    return config.state_path(STATE_KEY)


def _whole(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def read(target: Path | None = None) -> tuple[Stop | None, str | None]:
    """The recorded stop or None, and why it could not be read, or None.

    NO FILE IS NO STOP; a file that cannot be understood is named, never read
    as no stop.
    """
    where = target if target is not None else path()
    try:
        data = json.loads(where.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None, None
    except OSError as exc:
        return None, f"{where.name} could not be read ({type(exc).__name__})"
    except ValueError:
        return None, f"{where.name} is not JSON"
    fields = data if isinstance(data, dict) else {}
    ceiling, calls, at = _whole(fields.get("ceiling")), _whole(fields.get("calls")), fields.get("at")
    if fields.get("schema") != SCHEMA or ceiling is None or calls is None or not isinstance(at, str):
        return None, f"{where.name} holds no stop this build reads"
    return Stop(ceiling=ceiling, calls=calls, at=at), None


def record(stop: Stop, target: Path | None = None) -> str | None:
    """Write ``stop``; why it could not be written, or None."""
    where = target if target is not None else path()
    payload = {"schema": SCHEMA, "ceiling": stop.ceiling, "calls": stop.calls, "at": stop.at}
    try:
        config.atomic_write_bytes((json.dumps(payload, sort_keys=True) + "\n").encode("utf-8"), where)
    except OSError as exc:
        return f"{where.name} could not be written ({type(exc).__name__})"
    return None


def clear(target: Path | None = None) -> str | None:
    """Remove the recorded stop; why it could not be removed, or None."""
    where = target if target is not None else path()
    try:
        where.unlink(missing_ok=True)
    except OSError as exc:
        return f"{where.name} could not be removed ({type(exc).__name__})"
    return None


__all__ = ["SCHEMA", "STATE_KEY", "Stop", "clear", "path", "read", "record"]
