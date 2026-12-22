"""A step another step of the same plan leaves stale, under ``organize --rehearse`` (U1194):
refused alone on the copy as it is live, never the end of the rehearsal. D1 applies."""

from __future__ import annotations

import pytest

from cratekit.adopt import collection
from cratekit.core.cause import CratekitError, refuse
from cratekit.core.exit_codes import ExitCode
from cratekit.organize import cli as organize_cli
from cratekit.organize import mirror_edits, rehearsed, rekordbox
from cratekit.organize.steps import Area, planned_step
from tests import _rehearse_witness as witness
from tests.cli_drive import drive
from tests.test_organize_mirror_edits_u204 import BATCH_A
from tests.test_organize_mirror_edits_u204 import _field_policies as _field_policies  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import _release_process_locks as _release_process_locks
from tests.test_organize_mirror_edits_u204 import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import configured as configured  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import library as library  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import world as world  # noqa: PLC0414
from tests.test_outbound_workers import bind

OK = int(ExitCode.OK)
VERB = ["organize", "--only", rekordbox.ROTATE, "--only", mirror_edits.KIND, "--as-of", "2026-11-20"]


def _drive(argv: list[str]) -> tuple[int, dict]:
    collection.reset_cache()
    return drive(argv)


def _parent(world, playlist_id: str) -> str:
    ((found,),) = world.sql("SELECT ParentID FROM djmdPlaylist WHERE ID = ?", playlist_id)
    return str(found)


def test_a_rotation_that_moves_an_edited_batch_is_rehearsed_and_applies(world, monkeypatch):
    bind(monkeypatch, world.account)
    world.put_in(f"INBOX {BATCH_A}", "r2")
    before = witness.live(world.cfg)

    code, done = _drive([*VERB, "--rehearse"])

    assert code == OK, done
    kept = done["data"]["summary"]["rehearsal"]
    assert kept["steps"][mirror_edits.KIND] == {"written": 0}, kept
    assert any(rehearsed.LEFT_STALE in one for one in kept[rehearsed.NOT_REHEARSED]), kept
    assert witness.live(world.cfg) == before and witness.areas_left(world.cfg) == []

    code, asked = _drive(VERB)
    shown = asked["cause"]["detail"]["shown"]
    assert shown["rehearsal_verdict"]["verdict"] == "equal", shown
    code, said = _drive(
        ["run", "decide", asked["run_id"], organize_cli.REKORDBOX_GATE, "approve",
         "--actor", "session", "--expect-digest", shown["digest"]]
    )
    assert code == OK, said
    code, applied = _drive(["--run", asked["run_id"], *VERB])
    # THE ROTATION LANDS AND THE EDIT IS REFUSED ALONE, as the copy did it.
    assert code != OK and applied["cause"]["reason"] == "decision-stale", applied
    assert _parent(world, world.batch_a) != str(world.inbox)
    assert world.members(world.batch_a) == {"1"}


def test_the_edits_taken_first_are_kept_when_the_batch_is_filed_away(world, monkeypatch):
    """The order the stale step's words advise, driven whole."""
    bind(monkeypatch, world.account)
    world.put_in(f"INBOX {BATCH_A}", "r2")
    for kind in (mirror_edits.KIND, rekordbox.ROTATE):
        argv = ["organize", "--only", kind, "--as-of", "2026-11-20"]
        code, done = _drive([*argv, "--rehearse"])
        assert code == OK, done
        code, asked = _drive(argv)
        code, said = _drive(
            ["run", "decide", asked["run_id"], organize_cli.REKORDBOX_GATE, "approve", "--actor", "session",
             "--expect-digest", asked["cause"]["detail"]["shown"]["digest"]]
        )
        assert code == OK, said
        code, applied = _drive(["--run", asked["run_id"], *argv])
        assert code == OK, applied
    assert world.members(world.batch_a) == {"1", "2"}
    assert _parent(world, world.batch_a) != str(world.inbox)


def _stale(_area_cfg):
    raise refuse("decision-stale", "the library moved", origin=("test",))


def _step(key: str, rehearse):
    return planned_step(key, key, True, "", apply=lambda _step: {}, rehearse=rehearse)


def test_a_stale_step_over_an_untouched_copy_still_ends_the_rehearsal(world):
    """Nothing before it wrote, so the refusal says the library moved, and none is recorded."""
    alone = Area(name=rekordbox.AREA, steps=[_step("a", _stale)], only=None)
    with pytest.raises(CratekitError):
        rehearsed.rehearse(alone, world.cfg, "a-run")
    after = Area(name=rekordbox.AREA, steps=[_step("b", lambda _cfg: {}), _step("a", _stale)], only=None)
    planned = _step("p", lambda _cfg: {})
    planned.unrehearsed = "it is planned there and not written"
    with pytest.raises(CratekitError):
        rehearsed.rehearse(
            Area(name=rekordbox.AREA, steps=[planned, _step("a", _stale)], only=None), world.cfg, "c-run"
        )
    kept = rehearsed.rehearse(after, world.cfg, "b-run")
    assert kept["steps"] == {"b": {}, "a": {"written": 0}}


def test_any_other_refusal_of_a_later_step_ends_the_rehearsal(world):
    def failing(_area_cfg):
        raise refuse("tree-unconverged", "the tree is not there", origin=("test",))

    area = Area(name=rekordbox.AREA, steps=[_step("b", lambda _cfg: {}), _step("a", failing)], only=None)
    with pytest.raises(CratekitError) as caught:
        rehearsed.rehearse(area, world.cfg, "a-run")
    assert caught.value.cause.reason == "tree-unconverged"
