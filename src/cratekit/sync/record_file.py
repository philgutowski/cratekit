"""The one read of a sync record kept as a JSON document (U1088).

Shared by :mod:`cratekit.sync.unavailable` and :mod:`cratekit.sync.leftovers`:
an absent document is None, which each reads as holding nothing, and one
that cannot be opened or is not JSON is the caller's own refusal, never read
as empty.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from cratekit.core.cause import CratekitError


def read_json(path: Path, unusable: Callable[[str], CratekitError]) -> Any | None:
    """The document at ``path``, None when there is none, or ``unusable``'s refusal."""
    try:
        return json.loads(path.read_bytes())
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise unusable("it could not be opened") from exc
    except ValueError as exc:
        # Not UTF-8 is a ``ValueError`` too, and as unreadable.
        raise unusable("it is not JSON") from exc


__all__ = ["read_json"]
