"""A download the account's edits queue, under ``organize --rehearse`` (U1194): named as not
written, nothing queued, and still rehearsed before the live run queues it. D1 applies."""

from __future__ import annotations

from cratekit.intake import rehearsal_rule
from cratekit.organize import mirror_downloads, rehearsed, rekordbox
from cratekit.organize.steps import Area
from tests import _rehearse_witness as witness
from tests.test_organize_mirror_edits_u204 import SOURCE, _queued
from tests.test_organize_mirror_edits_u204 import _field_policies as _field_policies  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import _release_process_locks as _release_process_locks
from tests.test_organize_mirror_edits_u204 import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import configured as configured  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import library as library  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import world as world  # noqa: PLC0414


def test_a_download_a_plan_queues_is_named_queued_nowhere_and_still_asks_for_a_rehearsal(world, monkeypatch):
    world.put_in(SOURCE, "r3")
    _area, _step, queue, _shared = world.plan_all()
    assert queue.writes, queue
    area = Area(name=rekordbox.AREA, steps=[queue], only=(mirror_downloads.KIND,))
    before = witness.live(world.cfg)

    # PROVEN BY TODAY'S CODE, and with no change to count: the rule alone would ask for nothing.
    proven = {"fingerprint": rehearsal_rule.fingerprint(rehearsed.VERB.sources), "run_id": "r"}
    monkeypatch.setattr(rehearsal_rule, "last_proven", lambda verb: proven)
    needed = rehearsed.requirement(area, world.cfg)
    assert needed.required and list(needed.reasons) == [rehearsed.ALWAYS]
    kept = rehearsed.rehearse(area, world.cfg, "a-run")

    assert kept["steps"] == {mirror_downloads.KIND: {"written": 0}}
    (left,) = kept[rehearsed.NOT_REHEARSED]
    assert mirror_downloads.NOT_QUEUED in left
    assert _queued(world.cfg) == [] and witness.live(world.cfg) == before
    assert rehearsed.judged(area, world.cfg)[1]["verdict"] == "equal"
