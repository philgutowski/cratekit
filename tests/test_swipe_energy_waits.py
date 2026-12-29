"""U1225: a waiting energy answer is counted, so the phone offers Approve, and one nothing can
act on is not left waiting on a person for good once the plan has read it (U1230's count)."""

from __future__ import annotations

import pytest

from cratekit.core.exit_codes import ExitCode
from cratekit.swipe import answers, approve, status
from tests.test_swipe_shown import _count, _decide, _gated, _send, _sql
from tests.test_swipe_shown import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_swipe_shown import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_swipe_shown import cfg as cfg  # noqa: PLC0414
from tests.test_swipe_shown import db as db  # noqa: PLC0414
from tests.test_swipe_shown import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_swipe_shown import home as home  # noqa: PLC0414
from tests.test_swipe_shown import library as library  # noqa: PLC0414
from tests.test_swipe_shown import offline as offline  # noqa: PLC0414
from tests.test_swipe_shown import on as on  # noqa: PLC0414
from tests.test_swipe_shown import silence as silence  # noqa: PLC0414
from tests.test_swipe_shown import titled as titled  # noqa: PLC0414
from tests.test_swipe_shown import tree as tree  # noqa: PLC0414

K = answers.Kind


def test_an_energy_answer_alone_is_offered_applied_and_said(home, offline):
    cfg = home
    _send(cfg, ("1", K.ENERGY, "high", "track 1"))
    assert _count(cfg) == 1 and status.read(cfg)["reason"] == status.NEEDS_PERSON
    shown = approve.shown(cfg)
    assert shown["waiting"] and shown["counts"]["energy"] == 1
    assert _count(cfg) == 1, "the plan read it as one it would write"
    code, out = _decide(_gated())
    assert code == int(ExitCode.OK), out
    last = status.read(cfg)["last_apply"]
    assert (_count(cfg), last["energy"], last["vocals"], last["genres"]) == (0, 1, 0, 0)


@pytest.mark.parametrize("why", ["track deleted", "band applied before", "older answer arrives late"])
def test_an_energy_answer_nothing_can_act_on_stops_waiting(home, offline, why):
    cfg = home
    if why == "track deleted":
        _send(cfg, ("1", K.ENERGY, "high", "track 1"))
        _sql(cfg, "UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = '1'")
    else:
        _send(cfg, ("1", K.ENERGY, "high", "track 1", "phone-a", 5))
        code, out = _decide(_gated())
        assert code == int(ExitCode.OK), out
        late = why == "older answer arrives late"
        _send(cfg, ("1", K.ENERGY, "low" if late else "high", "track 1", "phone-b", 1 if late else 9))
    assert not approve.shown(cfg)["waiting"]
    found = status.read(cfg)
    assert (_count(cfg), found["reason"], found["blockers"]) == (0, status.NONE, [])
