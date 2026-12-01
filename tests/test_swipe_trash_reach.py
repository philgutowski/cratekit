"""U1036: a swipe removal whose Trash this process cannot write refuses before a row leaves.

The live case was the swipe service's login item, which macOS held out of the
library volume's Trash folder: the row left the collection and its file stayed.
Here an unwritable Trash is a real ``0o500`` directory, which the suite's
ordinary account (U1006) meets as the Mac's account does, on U990's disposable
database. D1 applies."""

from __future__ import annotations

import os
from pathlib import Path

from cratekit.cli import swipe_login
from cratekit.core.exit_codes import ExitCode
from cratekit.deletion import run as deletion_run
from cratekit.deletion import trash
from cratekit.swipe import auto_apply, store
from tests.cli_drive import drive
from tests.test_swipe_apply import (
    VERB,
    _answer,
    _database,
    _file,
    _gated,
    _ready,
    _trashed,
    _untouched,
)
from tests.test_swipe_apply import on as on  # noqa: PLC0414
from tests.test_swipe_plan import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_swipe_plan import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_swipe_plan import cfg as cfg  # noqa: PLC0414
from tests.test_swipe_plan import db as db  # noqa: PLC0414
from tests.test_swipe_plan import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_swipe_plan import library as library  # noqa: PLC0414
from tests.test_swipe_plan import offline as offline  # noqa: PLC0414
from tests.test_swipe_plan import titled as titled  # noqa: PLC0414
from tests.test_swipe_plan import tree as tree  # noqa: PLC0414

SEALED = 0o500


def seal_trash(cfg) -> Path:
    """The Trash a library file would move into, made and left unwritable."""
    files = trash.layout_for(_file(cfg, "1")).files
    files.mkdir(parents=True, exist_ok=True)
    files.chmod(SEALED)
    return files


# trash.reachable, the check itself


def _linux(tmp_path: Path) -> tuple[Path, Path]:
    home = tmp_path / "home"
    home.mkdir()
    track = tmp_path / "track.flac"
    track.write_bytes(b"audio")
    return home, track


def test_a_writable_trash_is_reachable(tmp_path, monkeypatch):
    home, track = _linux(tmp_path)
    monkeypatch.setenv("XDG_DATA_HOME", str(home / "share"))
    (home / "share" / "Trash" / "files").mkdir(parents=True)
    assert trash.reachable(track, home=home, platform="linux").usable


def test_an_unwritable_trash_is_not_reachable_and_says_so(tmp_path, monkeypatch):
    home, track = _linux(tmp_path)
    monkeypatch.setenv("XDG_DATA_HOME", str(home / "share"))
    files = home / "share" / "Trash" / "files"
    files.mkdir(parents=True)
    files.chmod(SEALED)
    assert not os.access(files, os.W_OK), "the suite's ordinary account must meet the seal"
    found = trash.reachable(track, home=home, platform="linux")
    assert not found.usable and "not writable by this account" in found.problem


def test_a_trash_not_made_yet_is_reachable_when_it_can_be_made_and_nothing_is_made(tmp_path, monkeypatch):
    home, track = _linux(tmp_path)
    monkeypatch.setenv("XDG_DATA_HOME", str(home / "share"))
    assert trash.reachable(track, home=home, platform="linux").usable
    assert not (home / "share").exists(), "the check writes nothing"


def test_a_trash_not_made_yet_under_an_unwritable_folder_is_not_reachable(tmp_path, monkeypatch):
    home, track = _linux(tmp_path)
    monkeypatch.setenv("XDG_DATA_HOME", str(home / "share"))
    (home / "share").mkdir()
    (home / "share").chmod(SEALED)
    found = trash.reachable(track, home=home, platform="linux")
    assert not found.usable and "cannot be made" in found.problem, found


# swipe apply, at a terminal and by the service


def test_an_unwritable_trash_refuses_before_the_gate_with_nothing_removed_and_names_the_fix(
    tree, db, on, tmp_path, offline
):
    cfg = on
    _ready(tree, db, tmp_path, cfg)
    sealed = seal_trash(cfg)
    before = _database(cfg)
    code, out = drive(VERB)
    assert code not in (int(ExitCode.OK), int(ExitCode.DECISION_REQUIRED)), out
    cause = out["cause"]
    assert cause["reason"] == "trash-unavailable", out
    assert cause["remediation"]["remedy"] == "grant-path-access", out
    assert "Nothing was removed" in cause["message"] and "Full Disk Access" in cause["message"]
    assert any("Full Disk Access" in step for step in cause["remediation"]["steps"]), out
    assert cause["detail"]["trash"] == str(sealed)
    _untouched(cfg, before)


def test_a_trash_sealed_after_the_gate_refuses_on_the_write_handle_with_nothing_removed(
    tree, db, on, tmp_path, offline
):
    cfg = on
    _ready(tree, db, tmp_path, cfg)
    refused = _gated()
    before = _database(cfg)
    seal_trash(cfg)
    code, out = _answer(refused)
    assert code != int(ExitCode.OK), out
    assert out["cause"]["reason"] == "trash-unavailable", out
    _untouched(cfg, before)


def test_a_writable_trash_still_takes_the_file(tree, db, on, tmp_path, offline):
    cfg = on
    _ready(tree, db, tmp_path, cfg)
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert not _file(cfg, "1").exists() and len(_trashed(tmp_path, cfg, "1")) == 1


def test_a_row_whose_file_is_already_gone_asks_no_trash(tree, db, on, tmp_path, offline):
    """Nothing to move, so a sealed Trash does not stop it; the pass settles the absence."""
    cfg = on
    _ready(tree, db, tmp_path, cfg)
    seal_trash(cfg)
    _file(cfg, "1").unlink()
    code, out = drive(VERB)
    assert out.get("cause", {}).get("reason") != "trash-unavailable", out


def test_the_wait_reason_is_spelled_as_the_login_item_reads_it():
    assert swipe_login.TRASH_REASON == auto_apply.TRASH
    assert auto_apply.classify(
        deletion_run.refuse("trash-unavailable", "sealed", origin=("test",)).cause
    ) == auto_apply.TRASH


# crate swipe serve --installed's Trash row


def _kept(cfg, run: store.UnattendedRun) -> None:
    with store.open_store(cfg) as held:
        store.record_run(held, run)


def test_installed_says_not_read_yet_before_the_service_runs(on):
    row = swipe_login.trash_row()
    assert row["status"] == "info" and "not read yet" in row["detail"], row


def test_installed_warns_with_the_fix_after_the_service_was_refused(on):
    _kept(on, store.UnattendedRun(
        run_id="r", outcome=auto_apply.WAITED, reason=auto_apply.TRASH,
        message="the Trash ... cannot be reached. To fix it, give Full Disk Access",
    ))
    row = swipe_login.trash_row()
    assert row["status"] == "warn" and "Full Disk Access" in row["detail"], row


def test_installed_reads_a_run_with_no_trash_refusal_as_no_refusal(on):
    _kept(on, store.UnattendedRun(run_id="r", outcome=auto_apply.APPLIED))
    row = swipe_login.trash_row()
    assert row["status"] == "info" and "no Trash refusal" in row["detail"], row


def test_installed_reads_another_wait_as_no_trash_refusal(on):
    _kept(on, store.UnattendedRun(run_id="r", outcome=auto_apply.WAITED, reason=auto_apply.BACKUP))
    assert swipe_login.trash_row()["status"] == "info"
