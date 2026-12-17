"""U1125: a phone's Low, Med or High answer on a track a person marked Peak writes the level
and leaves the track in Peak, since the mark outranks the level; Sift's own Peak answer is the
next card's. On U1024's banded library. D1 applies.
"""

from __future__ import annotations

from cratekit.core import tags
from cratekit.core.exit_codes import ExitCode
from tests.test_genre_favorites import DECLARED, DEEP
from tests.test_swipe_apply import _answer, _file, _gated
from tests.test_swipe_apply import on as on  # noqa: PLC0414
from tests.test_swipe_apply_energy import _bands_of, _members, _record
from tests.test_swipe_apply_energy import banded as banded  # noqa: PLC0414
from tests.test_swipe_apply_genres import silence as silence  # noqa: PLC0414
from tests.test_swipe_plan import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_swipe_plan import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_swipe_plan import cfg as cfg  # noqa: PLC0414
from tests.test_swipe_plan import db as db  # noqa: PLC0414
from tests.test_swipe_plan import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_swipe_plan import library as library  # noqa: PLC0414
from tests.test_swipe_plan import offline as offline  # noqa: PLC0414
from tests.test_swipe_plan import titled as titled  # noqa: PLC0414
from tests.test_swipe_plan import tree as tree  # noqa: PLC0414

PEAK = DECLARED.energy.peak.display
MARKED = "2026-12-10"


def test_a_band_answer_on_a_marked_track_writes_the_level_and_keeps_it_out_of_that_band(
    banded, tmp_path, offline
):
    cfg, ids = banded
    assert tags.write_tags(_file(cfg, "1"), {"peakhand": MARKED})
    _record(tmp_path, cfg, ("1", "energy", "high"))

    code, out = _answer(_gated())

    assert code == int(ExitCode.OK), out
    assert tags.read_energy_from_file(_file(cfg, "1")) == 7, "the level the person chose is written"
    assert tags.read_tag(_file(cfg, "1"), "peakhand") == MARKED, "and the mark is kept"
    assert "1" not in _members(cfg, ids["High"]), "a marked track is not filed into its level's band"
    assert _bands_of(cfg, "1") == {PEAK}, "routing still files it Peak"
    assert {"2", "3"} <= _members(cfg, ids["Med"]), "no other row moved"
    assert tags.read_genre_from_file(_file(cfg, "1")) == DEEP.display
