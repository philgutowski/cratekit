"""``crate intake shelve`` on the rehearsal rule, always rehearsed (U1194).

A rehearsal writes the row half on a copy and never a folder; the file half is
off for a rehearsal alone, which a live handle cannot ask for.
"""

from __future__ import annotations

import contextlib
import sqlite3
from pathlib import Path

import pytest

from cratekit.core import analysis_store, config
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import rehearsal, rehearsal_rule, shelve, shelve_cli
from tests import _rehearse_witness as witness
from tests import test_intake_shelve as suite
from tests.cli_drive import drive
from tests.test_intake_land_hearts_native import cfg as cfg  # noqa: PLC0414 - the fixture
from tests.test_intake_land_native import BATCH
from tests.test_intake_land_native import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_intake_land_native import _release_process_locks as _release_process_locks
from tests.test_intake_land_native import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_intake_land_native import library as library  # noqa: PLC0414
from tests.test_intake_land_native import machine as machine  # noqa: PLC0414
from tests.test_intake_land_native import native_library as native_library  # noqa: PLC0414
from tests.test_intake_land_native import silence as silence  # noqa: PLC0414

OK = int(ExitCode.OK)
GATE = suite.GATE


@pytest.fixture
def landed(cfg, silence) -> config.Config:
    suite._land_three(cfg, silence)
    return cfg


def _tree(cfg: config.Config) -> dict[str, tuple[int, int]]:
    """Every path under the library root but its state, with its size and time; the
    database's own folder, where a read leaves its lock files, by name alone."""
    root, state = Path(cfg.library.root), config.library_state_dir(cfg)
    database = Path(cfg.library.db_path).parent
    return {
        str(one.relative_to(root)): (one.stat().st_size, one.stat().st_mtime_ns)
        for one in sorted(root.rglob("*"))
        if not one.is_relative_to(state) and not state.is_relative_to(one) and one != database
    }


def _answered(verb: list[str], actor: str) -> tuple[int, dict]:
    code, asked = drive(verb)
    assert code == int(ExitCode.DECISION_REQUIRED), asked
    digest = asked["cause"]["detail"]["shown"]["digest"]
    code, said = drive(["run", "decide", asked["run_id"], GATE, "apply", "--actor", actor,
                        "--expect-digest", digest])
    assert code == OK, said
    return drive(["--run", asked["run_id"], *verb])


@pytest.mark.parametrize("actor", ["session", "app"])
def test_an_unrehearsed_shelve_is_refused_and_moves_nothing(landed, actor):
    before, tree, rows = witness.live(landed), _tree(landed), suite._rows(landed)
    code, out = _answered(suite._shelve(BATCH, "--as", "Friday warmup"), actor)
    assert code != OK and out["cause"]["reason"] == "rehearsal-required", out
    command = f"crate intake shelve {BATCH} --as 'Friday warmup' --rehearse"
    assert f"rehearse it with {command}, then" in out["cause"]["message"], out["cause"]["message"]
    assert out["cause"]["detail"]["actor"] == actor
    assert witness.live(landed) == before and _tree(landed) == tree and suite._rows(landed) == rows


@pytest.mark.rehearsal_unproven
def test_a_rehearsal_rewrites_the_copys_rows_and_moves_no_folder_then_the_apply_does_both(
        landed, monkeypatch):
    before, tree = witness.live(landed), _tree(landed)
    seen: list[str] = []
    real = rehearsal.assert_copy_sound

    def looked(database, **kwargs):
        with contextlib.closing(sqlite3.connect(database)) as conn:
            seen.extend(
                row[0] for row in conn.execute(
                    "SELECT FolderPath FROM djmdContent WHERE Title LIKE '01A - 124 - %'"
                )
            )
        return real(database, **kwargs)

    monkeypatch.setattr(rehearsal, "assert_copy_sound", looked)
    code, done = drive(suite._shelve(BATCH, "--rehearse"))
    assert code == OK, done
    target = suite._processed(landed) / "2026" / suite.FILED
    assert sorted(seen) == sorted(str(target / name) for name in suite.FILES)
    assert witness.live(landed) == before and _tree(landed) == tree
    assert (suite._music(landed) / BATCH).is_dir() and not target.exists()
    kept = done["data"]["totals"]["rehearsal"]
    assert kept["folders renamed"] == 0 and kept["not rehearsed"] == shelve_cli.FOLDERS_NOT_REHEARSED
    (said,) = [w for w in done["warnings"] if w["code"] == shelve_cli.REHEARSED]
    assert shelve_cli.FOLDERS_NOT_REHEARSED in said["message"]
    assert rehearsal_rule.last_proven(shelve_cli.VERB.name) is None

    code, acted = _answered(suite._shelve(BATCH), "session")
    assert code == OK, acted
    assert not (suite._music(landed) / BATCH).exists()
    assert sorted(one.name for one in target.iterdir()) == sorted(suite.FILES)
    assert sorted(row[1] for row in suite._rows(landed)) == sorted(
        str(target / name) for name in suite.FILES
    )
    assert rehearsal_rule.last_proven(shelve_cli.VERB.name) is not None


def test_another_batchs_rehearsal_or_other_write_code_is_no_rehearsal_of_this(landed, monkeypatch):
    code, done = drive(suite._shelve(BATCH, "--as", "Friday warmup", "--rehearse"))
    assert code == OK, done
    code, out = _answered(suite._shelve(BATCH), "session")
    assert out["cause"]["reason"] == "rehearsal-required", out
    assert out["cause"]["detail"]["rehearsal_verdict"]["verdict"] == "none"
    code, done = drive(suite._shelve(BATCH, "--rehearse"))
    assert code == OK, done
    real = rehearsal_rule.fingerprint
    monkeypatch.setattr(rehearsal_rule, "fingerprint", lambda sources: real(sources) + "-changed")
    code, out = _answered(suite._shelve(BATCH), "session")
    assert out["cause"]["reason"] == "rehearsal-required", out
    assert out["cause"]["detail"]["rehearsal_verdict"]["verdict"] == "differs-in-writes"
    assert (suite._music(landed) / BATCH).is_dir()


def test_a_live_handle_cannot_turn_the_file_half_off(landed):
    """Off, a live apply would point rows at a folder that was never renamed."""
    rows = suite._rows(landed)
    with suite._open(landed) as db:
        planned = shelve.plan(landed, db, [BATCH])
        with pytest.raises(CratekitError) as caught:
            shelve.apply(
                landed, db, planned, analysis_roots=analysis_store.watch_roots(landed), files=False
            )
    assert caught.value.cause.reason == "internal-error"
    assert suite._rows(landed) == rows and (suite._music(landed) / BATCH).is_dir()


def test_a_report_asks_nothing_and_goes_with_no_rehearsal(landed, capsys):
    code, done = drive(suite._shelve("--report", BATCH))
    assert code == OK and "rehearsal" not in done["data"]["totals"], done
