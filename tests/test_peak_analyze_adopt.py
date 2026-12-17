"""U1125: ``crate analyze adopt`` rewrites a title tag and a key tag and leaves the Peak mark.

On the analyze adopt suite's landed and visited library. D1 applies.
"""

from __future__ import annotations

from cratekit.core import tags
from tests.test_analyze_adopt import AFTER, _applied, _file, _surfaces
from tests.test_analyze_adopt import _field_policies as _field_policies  # noqa: PLC0414
from tests.test_analyze_adopt import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_analyze_adopt import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_analyze_adopt import full_machine as full_machine  # noqa: PLC0414
from tests.test_analyze_adopt import library as library  # noqa: PLC0414
from tests.test_analyze_adopt import native_library as native_library  # noqa: PLC0414
from tests.test_analyze_adopt import offline as offline  # noqa: PLC0414
from tests.test_analyze_adopt import pinned_day as pinned_day  # noqa: PLC0414
from tests.test_analyze_adopt import silence as silence  # noqa: PLC0414
from tests.test_analyze_adopt import visited as visited  # noqa: PLC0414

MARKED = "2026-12-10"


def test_analyze_adopt_rewrites_the_head_and_leaves_the_peak_mark(visited):
    cfg = visited
    for stem in ("Alpha", "Charlie"):
        assert tags.write_tags(_file(cfg, stem), {"peakhand": MARKED})

    _applied()

    assert _surfaces(cfg, "Alpha")[1] == AFTER["Alpha"], "the title tag took rekordbox's key"
    for stem in ("Alpha", "Charlie"):
        assert tags.read_tag(_file(cfg, stem), "peakhand") == MARKED, stem
    assert tags.read_tag(_file(cfg, "Bravo"), "peakhand") is None, "and it marks nothing"
