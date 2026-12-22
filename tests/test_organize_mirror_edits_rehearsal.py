"""An account edit under ``organize --rehearse`` (U1194): planned again on the copy, written
there only when it is peak moves alone, and otherwise named as not written. D1 applies."""

from __future__ import annotations

import pytest

from cratekit.adopt import collection
from cratekit.core import active_taxonomy, tags, tree_registry
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.organize import cli as organize_cli
from cratekit.organize import mirror_edits, rehearsed, rekordbox
from cratekit.organize.steps import Area
from tests import _rehearse_witness as witness
from tests.cli_drive import drive
from tests.test_organize_mirror_edits import _field_policies as _field_policies  # noqa: PLC0414
from tests.test_organize_mirror_edits import machine as machine  # noqa: PLC0414 - fixture
from tests.test_outbound_workers import bind
from tests.test_routing_workers import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_routing_workers import _release_process_locks as _release_process_locks
from tests.test_routing_workers import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_routing_workers import configured as configured  # noqa: PLC0414
from tests.test_routing_workers import library as library  # noqa: PLC0414

OK = int(ExitCode.OK)
VERB = ["organize", "--only", mirror_edits.KIND]
DEEP, PEAK = "Deep House", "Peak"


def _files(machine) -> dict[str, bytes]:
    return {one: path.read_bytes() for one, path in machine.files.items()}


def _drive(argv: list[str]) -> tuple[int, dict]:
    collection.reset_cache()
    return drive(argv)


def test_an_edit_that_retags_is_planned_on_the_copy_named_as_not_written_and_then_applies(
        machine, monkeypatch):
    bind(monkeypatch, machine.account)
    machine.take_off("Deep House Low", "r1")
    machine.put_in("Tech House Med", "r1")
    before, files = witness.live(machine.cfg), _files(machine)

    code, done = _drive([*VERB, "--rehearse"])

    assert code == OK, done
    kept = done["data"]["summary"]["rehearsal"]
    assert kept["steps"][mirror_edits.KIND] == {"planned again": 1, "written": 0}, kept
    (left,) = kept[rehearsed.NOT_REHEARSED]
    assert mirror_edits.NOT_WRITTEN in left
    (said,) = [w for w in done["warnings"] if w["code"] == organize_cli.REHEARSED]
    assert "not written there" in said["message"] and mirror_edits.NOT_WRITTEN in said["message"]
    assert witness.live(machine.cfg) == before and _files(machine) == files

    code, asked = _drive(VERB)
    shown = asked["cause"]["detail"]["shown"]
    assert shown[rehearsed.NOT_REHEARSED] == [left]
    assert shown["rehearsal_verdict"]["verdict"] == "equal", shown
    code, said = _drive(
        ["run", "decide", asked["run_id"], organize_cli.REKORDBOX_GATE, "approve", "--actor", "session",
         "--expect-digest", shown["digest"]]
    )
    assert code == OK, said
    code, applied = _drive(["--run", asked["run_id"], *VERB])
    assert code == OK, applied
    assert tags.read_genre_from_file(machine.files["1"]) == "Tech House"
    assert machine.places("1") == {("Tech House", "Med")}


def test_an_unrehearsed_edit_is_refused_and_touches_no_file(machine, monkeypatch):
    bind(monkeypatch, machine.account)
    machine.move_on_account()
    code, asked = _drive(VERB)
    code, _said = _drive(
        ["run", "decide", asked["run_id"], organize_cli.REKORDBOX_GATE, "approve", "--actor", "app",
         "--expect-digest", asked["cause"]["detail"]["shown"]["digest"]]
    )
    files = _files(machine)
    code, out = _drive(["--run", asked["run_id"], *VERB])
    assert code != OK and out["cause"]["reason"] == "rehearsal-required", out
    assert _files(machine) == files and machine.places("1") == {(DEEP, "Low")}


@pytest.fixture
def peak_alone(machine, monkeypatch):
    """The step over a plan that is one peak move alone, the kind that writes with no file."""
    declared = active_taxonomy.load(machine.cfg)
    from cratekit.write import rebuild

    def planned(cfg, db, taxonomy_, registry, decided, threshold):
        move = mirror_edits.PeakMove(
            "1", "Track 1", machine.files["1"], rebuild.read_truth(machine.files["1"]),
            True, "2026-12-10",
        )
        found = mirror_edits.plan_peak_moves(db, declared, registry, [move])
        return mirror_edits.Planned(changes=tuple(found.values()))

    monkeypatch.setattr(mirror_edits, "plan", planned)
    step = mirror_edits.add_step(
        machine.cfg, declared, tree_registry.read(machine.cfg), machine.shared()
    )
    return Area(name=rekordbox.AREA, steps=[step], only=(mirror_edits.KIND,))


def test_a_peak_move_alone_is_written_on_the_copy_with_no_file_touched(machine, peak_alone):
    before, files = witness.live(machine.cfg), _files(machine)
    assert rehearsed.unwritten(peak_alone) == []

    kept = rehearsed.rehearse(peak_alone, machine.cfg, "a-run")

    assert kept["steps"][mirror_edits.KIND]["written"] == 1, kept
    assert witness.live(machine.cfg) == before and _files(machine) == files
    assert tags.read_tag(machine.files["1"], "peakhand") is None


def test_an_edit_the_copy_plans_otherwise_stops_the_rehearsal(machine, peak_alone, monkeypatch):
    monkeypatch.setattr(mirror_edits, "plan", lambda *a: mirror_edits.Planned(changes=()))
    with pytest.raises(CratekitError):
        rehearsed.rehearse(peak_alone, machine.cfg, "a-run")
    assert witness.areas_left(machine.cfg) == []
