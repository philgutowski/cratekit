"""The one read of a sync record kept as a JSON document (U1088).

Shared by :mod:`cratekit.sync.unavailable` and :mod:`cratekit.sync.leftovers`:
an absent document is None, which each reads as holding nothing, and one
that cannot be opened or is not JSON is the caller's own refusal, never read
as empty.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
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


def entries(
    raw: Any,
    *,
    version: int,
    library_id: str,
    key: str,
    unusable: Callable[[str], CratekitError],
) -> Any:
    """The document's ``key`` once its shape, version and library are this build's and
    this library's, or ``unusable``'s refusal (U320, R-2653). The list itself is the
    caller's to check.
    """
    if not isinstance(raw, Mapping):
        raise unusable(f"the document is a {type(raw).__name__}, not a record")
    said = raw.get("version")
    if isinstance(said, bool) or said != version:
        raise unusable(f"it says version {said!r} and this build reads {version}")
    if raw.get("library_id") != library_id:
        raise unusable(
            f"it was written for library {raw.get('library_id')!r} and this library "
            f"is {library_id}"
        )
    return raw.get(key)


__all__ = ["entries", "read_json"]
