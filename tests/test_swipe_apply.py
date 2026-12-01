"""U991: ``crate swipe apply`` takes disliked tracks out of the collection and into the Trash, with a tombstone.

Driven on U990's disposable database with the routing tree cut over, each row's
file made on disk under the library's Music folder and a Trash beside the
library's own home, never the live library. D1 applies."""

from __future__ import annotations

import ast
import dataclasses
import os
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from types import MappingProxyType

import pytest

from cratekit.core import config, rb_writer, session
from cratekit.core.exit_codes import ExitCode
from cratekit.deletion import run as deletion_run
from cratekit.deletion import stores, trash
from cratekit.intake import rehearsal
from cratekit.swipe import answers, apply_cli, plan, store
from cratekit.swipe import apply as engine
from tests.cli_drive import drive
from tests.test_genre_favorites import DECLARED, DEEP, _closed
from tests.test_swipe_plan import _batch, _hand_made
from tests.test_swipe_plan import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_swipe_plan import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_swipe_plan import cfg as cfg  # noqa: PLC0414
from tests.test_swipe_plan import db as db  # noqa: PLC0414
from tests.test_swipe_plan import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_swipe_plan import library as library  # noqa: PLC0414
from tests.test_swipe_plan import offline as offline  # noqa: PLC0414
from tests.test_swipe_plan import titled as titled  # noqa: PLC0414
from tests.test_swipe_plan import tree as tree  # noqa: PLC0414

VERB = ["swipe", "apply"]
GATE = apply_cli.CONFIRM_GATE


@pytest.fixture
def on(cfg, monkeypatch, tmp_path):
    """The swipe and deletion modules on, each row's file on disk, and a Trash for it."""
    explicit = MappingProxyType({**cfg.modules.explicit, "swipe": True, "deletion": True})
    switched = dataclasses.replace(cfg, modules=dataclasses.replace(cfg.modules, explicit=explicit))
    monkeypatch.setattr(config, "load", lambda *args, **kwargs: switched)
    music = Path(cfg.library.root) / "Music"
    music.mkdir(parents=True, exist_ok=True)
    for row in ("1", "2", "3"):
        (music / f"track {row}.flac").write_bytes(b"audio " + row.encode())
    home = tmp_path / "home"
    (home / ".Trash").mkdir(parents=True)
    monkeypatch.setattr("cratekit.deletion.trash.Path.home", lambda: home)
    monkeypatch.setenv("XDG_DATA_HOME", str(home / "share"))
    return switched


def _file(cfg, row: str) -> Path:
    return Path(cfg.library.root) / "Music" / f"track {row}.flac"


def _trashed(tmp_path, cfg, row: str) -> list[Path]:
    name = _file(cfg, row).name
    return [one for one in (tmp_path / "home").rglob(name)] + [
        one for one in Path(cfg.library.root).rglob(name) if "Trash" in str(one)
    ]


def _database(cfg) -> bytes:
    return Path(cfg.library.db_path).read_bytes()


def _rows(cfg) -> set[str]:
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        return {str(one[0]) for one in conn.execute("SELECT ID FROM djmdContent")}


def _states(cfg) -> dict[str, tuple[str, str]]:
    with store.open_store(cfg) as held:
        return {one.answer.content_id: (str(one.state), one.reason) for one in store.history(held)}


def _record(tmp_path, cfg, *rows: tuple[str, str]) -> None:
    code, out = drive(["swipe", "record", _batch(tmp_path, cfg, *rows)])
    assert code == int(ExitCode.OK), out


def _gated() -> dict:
    code, refused = drive(VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    detail = refused["cause"]["detail"]
    assert detail["gate"] == GATE and detail["explicit"] is True
    return refused


def _answer(refused: dict, answer: str = "apply") -> tuple[int, dict]:
    decided, envelope = drive(["run", "decide", refused["run_id"], GATE, answer, "--actor", "a-person"])
    assert decided == int(ExitCode.OK), envelope
    return drive(["--run", refused["run_id"], *VERB])


def _sized(cfg) -> None:
    """Each row records its file's size, as rekordbox does, so the deletion pass can prove it."""
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.executemany(
            "UPDATE djmdContent SET FileSize = ? WHERE ID = ?",
            [(_file(cfg, row).stat().st_size, row) for row in ("1", "2", "3")],
        )
        conn.commit()


def _ready(tree, db, tmp_path, cfg) -> None:
    """Row 1 only in its genre folder, row 2 also in a playlist of yours; both disliked."""
    tree.playlist(DEEP, "Med", "1", "2")
    _hand_made(db, "Warmup", "2")
    _closed(db)
    _sized(cfg)
    _record(tmp_path, cfg, ("1", "dislike"), ("2", "dislike"))


# The scenarios the brief names


def test_an_offered_row_leaves_for_the_trash_tombstoned_and_a_kept_row_is_untouched(
    tree, db, on, tmp_path, offline
):
    cfg = on
    _ready(tree, db, tmp_path, cfg)
    refused = _gated()
    shown = refused["cause"]["detail"]["shown"]
    assert shown["offered"] == [f" - track 1: {_file(cfg, '1')}"], shown
    assert any("Warmup" in one for one in shown["kept"]), shown
    assert shown["rehearsal"]["rehearsed"] is True and shown["rehearsal"]["integrity"] == "ok"
    code, out = _answer(refused)
    assert code == int(ExitCode.OK), out
    assert "1" not in _rows(cfg) and "2" in _rows(cfg)
    assert not _file(cfg, "1").exists() and _file(cfg, "2").exists()
    assert len(_trashed(tmp_path, cfg, "1")) == 1
    (tombstone,) = stores.list_tombstones(cfg)
    assert tombstone.payload["content_id"] == "1" and tombstone.payload["trashed_to"]
    states = _states(cfg)
    assert states["1"] == (str(answers.State.APPLIED), "")
    assert states["2"][0] == str(answers.State.KEPT) and "Warmup" in states["2"][1]
    with store.open_store(cfg) as held:
        (off,) = store.off_account(held)
    assert (off.content_id, off.title) == ("1", "track 1") and off.session_id
    assert [w["code"] for w in out["warnings"]] == [apply_cli.APPLIED]
