"""R-2998, R-3008: no set is recorded as taken over an old list, one that lacks a track or one that lacks none.

The list from before a change is as long as the count, served by a stand in for the
provider. D1 applies.
"""

from __future__ import annotations

from tests import test_set_proof as proof_of
from tests.label_fakes import OldList
from tests.test_intake_missing_search import Hit
from tests.test_organize import _platform_seams as _platform_seams  # noqa: PLC0414 - autouse
from tests.test_organize import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_organize import machine as machine  # noqa: PLC0414 - fixture
from tests.test_organize import seams as seams  # noqa: PLC0414 - fixture
from tests.test_outbound_workers import _less_work as _less_work  # noqa: PLC0414 - fixture
from tests.test_set_proof import silence as silence  # noqa: PLC0414 - fixture
from tests.test_set_proof import typed as typed  # noqa: PLC0414 - fixture


def _set_serving(typed, now, old=None) -> OldList:
    rows = {ref: Hit(ref, *proof_of.ROWS[int(ref[4:]) - 1]) for ref in (*proof_of.IDS, "tid-5")}
    served = OldList([rows[ref] for ref in now], [rows[ref] for ref in old] if old else None)
    typed.fake.playlists[typed.remote] = served
    return served


def test_a_set_is_not_recorded_as_taken_over_an_old_list_that_lacks_a_track(typed):
    """The library lacks tid-4, still on the playlist and missing from the old list alone."""
    typed.holds("tid-1", "tid-2", "tid-3", "tid-5")
    _set_serving(typed, proof_of.IDS, ("tid-5", "tid-1", "tid-2", "tid-3"))
    (item,) = typed.items()
    assert item["action"] == "waiting", item
    assert "declares 4 track(s) and served 4" in item["why"]
    assert "run crate organize again" in item["why"]
    assert typed.step()["state"] == "listed"
    assert proof_of._filed(typed) == ""


def test_a_set_is_asked_past_its_start_once_whether_or_not_an_added_track_is_missing(typed):
    typed.holds(*proof_of.IDS)
    served = _set_serving(typed, proof_of.IDS)
    assert typed.step()["state"] == "planned"
    assert served.asked == [0, 0, 1]
    served = _set_serving(typed, proof_of.IDS[:3])
    step = typed.step()
    assert step["state"] == "planned" and proof_of.set_proof.TAKEN_OFF in step["detail"]
    assert served.asked == [0, 1]


def test_a_set_with_a_track_swapped_by_hand_waits_though_the_old_list_lacks_nothing(typed):
    """The library holds the old four and not tid-5, put on by hand for tid-4."""
    typed.holds(*proof_of.IDS)
    now = (*proof_of.IDS[:3], "tid-5")
    served = _set_serving(typed, now, proof_of.IDS)
    (item,) = typed.items()
    assert item["action"] == "waiting", item
    assert "declares 4 track(s) and served 4" in item["why"]
    assert "run crate organize again" in item["why"]
    assert typed.step()["state"] == "listed"
    assert proof_of._filed(typed) == ""
    # CAUGHT UP, it waits for the track by name, asked about as today: tid-4 is missing.
    served.old = None
    (item,) = typed.items()
    assert item["action"] == "waiting" and "lacks 1" in item["why"]


def test_a_set_whose_second_read_is_right_from_its_start_is_judged_on_it(typed):
    """Served old once and caught up by the read made to ask, it waits for tid-5."""
    typed.holds(*proof_of.IDS)
    served = _set_serving(typed, (*proof_of.IDS[:3], "tid-5"), proof_of.IDS)
    real = served.tracks

    def once(limit=None, offset=0):
        page = real(limit, offset)
        served.old = None
        return page

    served.tracks = once
    (item,) = typed.items()
    assert item["action"] == "waiting" and "lacks 1" in item["why"], item


def test_a_set_still_waiting_asks_what_it_asked(typed):
    typed.holds(*proof_of.IDS[:3])
    served = _set_serving(typed, proof_of.IDS)
    (item,) = typed.items()
    assert item["action"] == "waiting", item
    assert served.asked == [0]


def test_a_set_past_a_hundred_is_asked_at_each_hundred(typed):
    """The swap is past the first page, which a read from the second track does not reach."""
    typed.holds(*proof_of.IDS)
    first = [Hit(f"tid-{100 + n}", *proof_of.ROWS[0]) for n in range(110)]
    four = [Hit(ref, *proof_of.ROWS[int(ref[4:]) - 1]) for ref in proof_of.IDS]
    by_hand = Hit("tid-5", *proof_of.ROWS[4])
    last = Hit("tid-900", *proof_of.ROWS[0])
    served = OldList([*first, *four, by_hand], [*first, *four, last])
    typed.fake.playlists[typed.remote] = served
    (item,) = typed.items()
    assert item["action"] == "waiting" and "served stale" in item["why"], item
    assert served.asked[-1] == 101
