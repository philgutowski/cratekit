"""Folder-level run: the wide light measure, and no vocal model since U974.

A track's vocal level comes from rekordbox after the visit, through ``analyze
adopt`` (U973); ``analyze vocals`` is the one verb that still runs the model.

RESUME IS A TAG ON THE FILE (U343): ``analyze run`` writes :data:`MARK_FIELD`
in the same write as the values it measured, so a kill leaves a file either
marked and finished or unmarked and owed, with no sidecar. A file carrying a
head on its NAME was measured by a run before U343, which named it, and reads
as measured too.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable

from cratekit.analysis import light
from cratekit.core import tags
from cratekit.core.naming import NameTemplate, has_head

_RESUME_TEMPLATE = NameTemplate()

#: The tag ``analyze run`` writes on every file it measured, and its value.
#: Any value but an empty one reads as marked, so a later build may write another.
MARK_FIELD = "analyzed"
MARK_VALUE = "1"


@dataclass(frozen=True)
class Result:
    path: Path
    status: str
    bpm: int | None = None
    energy: int | None = None
    #: Why ``energy`` is what it is: calibrated, uncalibrated, or unmeasurable.
    #: None only on a terminal result that never reached the energy step.
    energy_status: str | None = None
    #: How far the tempo moves, a percent, and its verdict (U157). None and
    #: None from a detector that measures no drift, a test's fake above all.
    drift: float | None = None
    drift_verdict: str | None = None


def marked(path: Path) -> bool:
    """Whether ``path`` carries the mark ``analyze run`` writes on a file it measured.

    A file whose tags cannot be read reads as unmarked, so it is measured
    again: the safe direction, since the run then refuses its write by name.
    ``tags.read_tag`` already reads a blank value as absent (review round one).
    """
    return tags.read_tag(path, MARK_FIELD) is not None


def already_analyzed(path: Path, *, template: NameTemplate = _RESUME_TEMPLATE) -> bool:
    """True when ``path`` is marked, or its name carries a complete key and tempo head.

    The name is the marker a run before U343 left, so a file it measured is
    never measured again; asked first, since it reads no file.
    """
    return has_head(path.name, template=template) or marked(path)


def _as_result(payload: dict[str, Any]) -> Result:
    path = Path(payload["path"])
    terminal = payload.get("terminal")
    status = terminal or "analyzed"
    return Result(
        path=path,
        status=status,
        bpm=payload.get("bpm", payload.get("rate")),
        energy=payload.get("energy"),
        energy_status=payload.get("energy_status"),
        drift=payload.get("drift"),
        drift_verdict=payload.get("drift_verdict"),
    )


def run_batch(
    paths: Iterable[Path],
    *,
    detect: Callable[[Path], dict[str, Any] | None] | None = None,
) -> list[Result]:
    """Analyse paths in the light pool alone. A file already analysed is the resume skip.

    NO VOCAL POOL (U974): the run asks the model nothing, so it needs no torch
    and keeps back no model's memory.
    """
    ordered = [Path(path) for path in paths]
    skipped = [path for path in ordered if already_analyzed(path)]
    pending = [path for path in ordered if not already_analyzed(path)]
    results = [
        Result(path=path, status="skipped-prefixed") for path in skipped
    ]
    if not pending:
        return results

    light.bind_detect(detect)
    partials = light.run([str(path) for path in pending])
    results.extend(_as_result(item) for item in partials)
    results.sort(key=lambda item: item.path.name)
    return results
