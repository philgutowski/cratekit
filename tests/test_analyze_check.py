"""U167: ``crate analyze check`` reads rekordbox's result for the landed rows.

The engine's pure parts on values built here, and the verb through the real
dispatcher on a disposable database with rekordbox's analysis simulated by its
columns, a byte built analysis file and a key. D1 applies.
"""

from __future__ import annotations

import builtins
import contextlib
import dataclasses
import io
import os
import sqlite3
import struct
import threading
from pathlib import Path

import pytest
from sqlalchemy import event

from cratekit.analysis import agreement
from cratekit.cli.output import digest_of
from cratekit.core import analysis_store, config, locations, rb_writer
from cratekit.core.exit_codes import ExitCode
from cratekit.core.naming import pad_camelot
from cratekit.intake import analyzed, check_cli, native
from cratekit.intake import rekordbox_check as rc
from tests.cli_drive import drive
from tests.test_inbox_analyzed import _analyze_id, _content_id, _land
from tests.test_inbox_refill import offline as offline  # noqa: PLC0414
from tests.test_intake_land_account_playlists_native import (
    pinned_day as pinned_day,  # noqa: PLC0414
)
from tests.test_intake_land_native import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_intake_land_native import _query, _stage
from tests.test_intake_land_native import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_intake_land_native import _two_acts as _land_acts
from tests.test_intake_land_native import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_intake_land_native import library as library  # noqa: PLC0414
from tests.test_intake_land_native import machine as machine  # noqa: PLC0414
from tests.test_intake_land_native import native_library as native_library  # noqa: PLC0414
from tests.test_intake_land_native import silence as silence  # noqa: PLC0414

VERB = ["analyze", "check"]
FIVE = ("Alpha", "Bravo", "Charlie", "Delta", "Echo")

def _tag(kind: bytes, header: bytes, body: bytes = b"") -> bytes:
    """One ANLZ tag: its kind, its header length, its whole length, then the rest."""
    return struct.pack(">4sII", kind, 12 + len(header), 12 + len(header) + len(body)) + header + body


def anlz(tempos: list[int] | None, *, before: bytes = b"") -> bytes:
    """An analysis file whose grid has one tick per tempo, in hundredths; ``None``
    writes no grid tag, ``before`` is a tag the walk must step over."""
    tags = before
    if tempos is not None:
        ticks = b"".join(
            struct.pack(">HHI", index % 4 + 1, tempo, 500 * index)
            for index, tempo in enumerate(tempos)
        )
        tags += _tag(b"PQTZ", struct.pack(">III", 0, 0x80000, len(tempos)), ticks)
    header_length = 28
    return struct.pack(">4sII", b"PMAI", header_length, header_length + len(tags)) + bytes(16) + tags


#: A tag the walk must step over: a path tag carrying a short UTF-16 path.
PATH_TAG = _tag(b"PPTH", struct.pack(">I", 8), "/a.mp3".encode("utf-16-be")[:8])

CONSTANT_GRID = [12400] * 64
VARIABLE_GRID = [12400] * 30 + [12650] * 4 + [11980] * 30


def test_the_fixture_is_a_file_pyrekordbox_itself_reads():
    """The bytes built here parse with the binding's own reader, grid and all."""
    from pyrekordbox.anlz import AnlzFile

    parsed = AnlzFile.parse(anlz(VARIABLE_GRID, before=PATH_TAG))
    assert list(parsed.get_tag("PQTZ").get_bpms()) == [t / 100 for t in VARIABLE_GRID]


def test_a_constant_grid_reads_constant(tmp_path):
    path = tmp_path / "ANLZ0000.DAT"
    path.write_bytes(anlz(CONSTANT_GRID, before=PATH_TAG))

    grid = rc.read_grid(path)

    assert grid.state == rc.CONSTANT
    assert (grid.beats, grid.low, grid.high, grid.span) == (64, 12400, 12400, 0.0)


def test_a_variable_grid_reads_variable_with_its_span(tmp_path):
    path = tmp_path / "ANLZ0000.DAT"
    path.write_bytes(anlz(VARIABLE_GRID))

    grid = rc.read_grid(path)

    assert grid.state == rc.VARIABLE
    assert (grid.low, grid.high) == (11980, 12650)
    assert grid.span == pytest.approx(6.7)
    shown = grid.as_dict()
    assert (shown["tempo_low"], shown["tempo_high"]) == (119.8, 126.5)


def test_a_file_with_no_grid_tag_reads_absent_never_constant(tmp_path):
    path = tmp_path / "ANLZ0000.DAT"
    path.write_bytes(anlz(None, before=PATH_TAG))
    assert rc.read_grid(path).state == rc.ABSENT
    path.write_bytes(anlz([]))
    assert rc.read_grid(path).state == rc.ABSENT


def test_a_missing_file_reads_missing(tmp_path):
    grid = rc.read_grid(tmp_path / "ANLZ0000.DAT")
    assert grid.state == rc.MISSING and "no analysis file" in grid.why
    assert rc.read_grid(None).state == rc.MISSING


@pytest.mark.parametrize(
    "damage",
    [
        pytest.param(lambda data: data[:-3], id="cut-off-mid-write"),
        pytest.param(lambda data: b"PMAX" + data[4:], id="not-an-analysis-file"),
        pytest.param(lambda data: data[:10], id="shorter-than-a-header"),
        pytest.param(
            lambda data: data[:28] + struct.pack(">4sII", b"PQTZ", 24, 4000) + data[40:],
            id="a-tag-that-overruns",
        ),
        pytest.param(
            lambda data: data[:28] + struct.pack(">4sII", b"PQTZ", 24, 4) + data[40:],
            id="a-tag-shorter-than-its-header",
        ),
        pytest.param(
            # A tag ahead of the grid declaring no length, which the length guard refuses.
            lambda data: data[:28] + struct.pack(">4sII", b"PPTH", 16, 0) + data[40:],
            id="a-tag-of-length-zero-before-the-grid",
        ),
        pytest.param(
            lambda data: data[:44] + struct.pack(">I", 0x70000) + data[48:],
            id="a-grid-tag-that-will-not-parse",
        ),
    ],
)
def test_a_damaged_file_reads_unreadable_never_absent(tmp_path, damage):
    path = tmp_path / "ANLZ0000.DAT"
    path.write_bytes(damage(anlz(CONSTANT_GRID)))

    # Read on a thread with a bound, so a walk in place for ever fails rather than hangs.
    answered: list[rc.Grid] = []
    reader = threading.Thread(target=lambda: answered.append(rc.read_grid(path)), daemon=True)
    reader.start()
    reader.join(timeout=10)
    assert answered, "the read did not return within ten seconds"
    (grid,) = answered

    assert grid.state == rc.UNREADABLE, grid
    assert str(path) in grid.why


@pytest.mark.parametrize(
    ("head", "reference", "relation"),
    [
        ("8A", "08A", rc.KEY_EQUAL),
        ("08A", "9A", rc.KEY_ONE_STEP),
        ("8A", "7A", rc.KEY_ONE_STEP),
        ("12B", "1B", rc.KEY_ONE_STEP),
        ("1A", "12A", rc.KEY_ONE_STEP),
        ("8A", "8B", rc.KEY_ONE_STEP),
        ("8A", "9B", rc.KEY_FAR),
        ("8A", "10A", rc.KEY_FAR),
        ("8A", "2A", rc.KEY_FAR),
        (None, "8A", rc.KEY_UNKEYED),
        ("8A", None, rc.KEY_UNKEYED),
        ("8A", "Am", rc.KEY_UNKEYED),
    ],
)
def test_the_title_key_is_equal_one_step_or_far_from_rekordbox_s(head, reference, relation):
    assert rc.key_relation(head, reference) == relation


def test_the_key_floor_is_gone_with_the_key_the_run_measured():
    """U343: the floor measured the detector's key against rekordbox's; the run
    measures no key, so nothing is held to it."""
    assert not hasattr(rc, "key_floor") and not hasattr(rc, "KEY_AGREEMENT_SIGMAS")
    summary = rc.Check(scope=rc.Scope(kind=rc.SCOPE_ANALYZE, name="s", content_ids=()), rows=()).summary()
    assert not {"key_suspect", "key_equal_floor"} & set(summary)


def _row(
    state: str = rc.ANALYSED,
    grid: str = rc.CONSTANT,
    *,
    relation: str = rc.KEY_EQUAL,
    dyn: bool = False,
    key: str | None = "08A",
    headed: bool = True,
) -> rc.Row:
    return rc.Row(
        content_id="c",
        title="t",
        state=state,
        grid=rc.Grid(state=grid if state == rc.ANALYSED else rc.NOT_READ),
        key=key,
        relation=relation,
        headed=headed,
        dyn=dyn,
    )


def _verdict(*rows: rc.Row) -> str:
    return rc.Check(scope=rc.Scope(kind=rc.SCOPE_ANALYZE, name="s", content_ids=()), rows=rows).verdict


def test_every_row_analysed_on_a_constant_grid_is_done():
    assert _verdict(_row(), _row(), _row(key=None, relation=rc.KEY_UNKEYED)) == rc.DONE


def test_a_row_not_analysed_is_waiting():
    assert _verdict(_row(), _row(state=rc.NOT_ANALYSED)) == rc.WAITING


@pytest.mark.parametrize("grid", [rc.VARIABLE, rc.ABSENT, rc.MISSING, rc.UNREADABLE])
def test_a_variable_or_unread_grid_is_suspect(grid):
    assert _verdict(_row(), _row(grid=grid)) == rc.SUSPECT


def test_a_variable_grid_on_a_row_marked_dyn_is_done():
    assert _verdict(_row(), _row(grid=rc.VARIABLE, dyn=True)) == rc.DONE


def test_an_unread_grid_on_a_row_marked_dyn_is_still_suspect():
    assert _verdict(_row(grid=rc.MISSING, dyn=True)) == rc.SUSPECT


def test_suspect_outranks_waiting():
    assert _verdict(_row(state=rc.NOT_ANALYSED), _row(grid=rc.VARIABLE)) == rc.SUSPECT


def test_keys_that_differ_are_reported_and_never_suspect():
    """U327: rekordbox's key is the one kept, so a title key that differs is a row for
    ``analyze adopt``, never a visit done wrong."""
    far = [_row(relation=rc.KEY_FAR) for _ in range(60)]
    low = rc.Check(scope=rc.Scope(kind=rc.SCOPE_ANALYZE, name="x", content_ids=()),
                   rows=(*far, *[_row() for _ in range(20)]))
    assert low.verdict == rc.DONE
    assert low.summary()["differs"] == 60
    assert low.summary()["key_agreement"][rc.KEY_FAR] == 60
    # 40 equal in 80 is 50 percent, inside the floor.
    assert _verdict(*far[:40], *[_row() for _ in range(40)]) == rc.DONE
    # One step and unkeyed rows count as compared and as not compared.
    steps = [_row(relation=rc.KEY_ONE_STEP) for _ in range(40)]
    unkeyed = [_row(relation=rc.KEY_UNKEYED, key=None) for _ in range(500)]
    assert _verdict(*steps, *[_row() for _ in range(40)], *unkeyed) == rc.DONE


def test_an_analysed_row_with_no_head_in_its_title_is_counted_for_adopt_and_never_suspect():
    """U343: every row a run lands carries no head until the visit's adopt stamps one."""
    bare = dataclasses.replace(_row(relation=rc.KEY_UNKEYED, headed=False), tempo=126)
    named = dataclasses.replace(bare, head_key="01A", head_tempo=124)
    unkeyed = dataclasses.replace(bare, key=None)
    untimed = dataclasses.replace(bare, tempo=None)
    found = rc.Check(
        scope=rc.Scope(kind=rc.SCOPE_ANALYZE, name="x", content_ids=()),
        rows=(bare, named, unkeyed, untimed, _row(),
              _row(state=rc.NOT_ANALYSED, headed=False)),
    )
    assert found.headless == (bare,), (
        "an unanalysed row, a headed file name, a half answer: none is adopt's to stamp"
    )
    summary = found.summary()
    assert summary["headless"] == 1 and summary["differs"] == 0
    assert summary["key_agreement"][rc.KEY_UNKEYED] == 4
    assert _verdict(bare, _row()) == rc.DONE


def test_no_row_or_only_gone_rows_is_nothing():
    assert _verdict() == rc.NOTHING
    assert _verdict(_row(state=rc.GONE)) == rc.NOTHING


def _execute(cfg: config.Config, sql: str, params=()) -> None:
    """One statement on the disposable database, committed."""
    conn = sqlite3.connect(cfg.library.db_path)
    with conn:
        conn.execute(sql, params)
    conn.close()


@pytest.fixture
def five(native_library, silence) -> config.Config:
    """The machine with FIVE landed into INBOX / Analyze, none analysed yet."""
    _land(native_library[0], silence, "2026-10-31_five", FIVE)
    return native_library[0]


def _key_id(cfg: config.Config, scale: str) -> str:
    """The djmdKey row naming ``scale``, made when absent, as rekordbox keeps them."""
    found = _query(cfg, "SELECT ID FROM djmdKey WHERE ScaleName = ?", scale)
    if found:
        return str(found[0][0])
    key_id = f"k-{scale}"
    _execute(
        cfg,
        "INSERT INTO djmdKey (ID, ScaleName, Seq, rb_local_deleted, created_at, updated_at) "
        "VALUES (?, ?, 1, 0, '2026-10-31', '2026-10-31')",
        (key_id, scale),
    )
    return key_id


def _visit(
    cfg: config.Config,
    stem: str,
    *,
    tempos: list[int] | None = CONSTANT_GRID,
    scale: str | None = "1A",
    write_file: bool = True,
) -> Path:
    """Simulate rekordbox analysing one row: its columns, its analysis file, its key."""
    content_id = _content_id(cfg, stem)
    stored = f"/PIONEER/USBANLZ/c0f/{content_id}/ANLZ0000.DAT"
    path = analysis_store.analysis_file(cfg, stored)
    assert path is not None
    if write_file:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(anlz(tempos, before=PATH_TAG))
    key_id = _key_id(cfg, scale) if scale else None
    _execute(
        cfg,
        "UPDATE djmdContent SET Analysed = 105, AnalysisDataPath = ?, KeyID = ? WHERE ID = ?",
        (stored, key_id, content_id),
    )
    return path


def _mark_dyn(cfg: config.Config, *stems: str) -> None:
    """Give each row the dyn My Tag value U157 will write."""
    conn = sqlite3.connect(cfg.library.db_path)
    with conn:
        conn.execute(
            "INSERT INTO djmdMyTag (ID, Seq, Name, Attribute, ParentID, rb_local_deleted, "
            "created_at, updated_at) VALUES ('t-dyn', 1, ?, 0, 't-root', 0, '2026-10-31', "
            "'2026-10-31')",
            (rc.DYN_VALUE,),
        )
        for index, stem in enumerate(stems):
            conn.execute(
                "INSERT INTO djmdSongMyTag (ID, MyTagID, ContentID, TrackNo, rb_local_deleted, "
                "created_at, updated_at) VALUES (?, 't-dyn', ?, 0, 0, '2026-10-31', "
                "'2026-10-31')",
                (f"sm-{index}", _content_id(cfg, stem)),
            )
    conn.close()


def _items(envelope: dict) -> dict[str, dict]:
    """Every row the check read, by its title's stem."""
    return {
        item["title"].rsplit(" - ", 1)[-1]: item for item in envelope["data"]["summary"]["items"]
    }


def test_rows_landed_and_not_yet_analysed_are_waiting_on_a_pending_action(five):
    cfg = five
    _visit(cfg, "Alpha")

    code, envelope = drive(VERB)

    assert code == int(ExitCode.PENDING_HUMAN), envelope
    assert envelope["outcome"] == "pending"
    assert envelope["pending_human_action"]["verify_verb"] == "analyze.check"
    summary = envelope["data"]["summary"]
    assert summary["verdict"] == rc.WAITING
    assert (summary["scope"], summary["rows"]) == (rc.SCOPE_ANALYZE, 5)
    assert (summary["analysed"], summary["not_analysed"]) == (1, 4)
    items = _items(envelope)
    assert items["Alpha"]["grid"] == rc.CONSTANT
    assert items["Bravo"]["state"] == rc.NOT_ANALYSED and items["Bravo"]["grid"] == rc.NOT_READ


def test_every_row_analysed_right_is_done_and_exits_zero(five):
    cfg = five
    for stem in FIVE:
        _visit(cfg, stem)

    code, envelope = drive(VERB)

    assert code == int(ExitCode.OK), envelope
    summary = envelope["data"]["summary"]
    assert summary["verdict"] == rc.DONE
    assert summary["grids"][rc.CONSTANT] == 5
    # The staged head is 01A and rekordbox said 1A: equal, every one.
    assert summary["key_agreement"][rc.KEY_EQUAL] == 5
    assert summary["key_filled"] == 5
    statuses = {check["key"]: check["status"] for check in envelope["data"]["checks"]}
    assert statuses == {
        "check.scope": "info",
        "check.analysed": "ok",
        "check.grids": "ok",
        "check.key_column": "ok",
        "check.key_agreement": "ok",
        "check.rekordbox_vocal": "info",
    }


def test_a_variable_grid_on_a_row_not_marked_dyn_is_suspect_and_exits_27(five):
    cfg = five
    for stem in FIVE:
        _visit(cfg, stem, tempos=VARIABLE_GRID if stem == "Charlie" else CONSTANT_GRID)

    code, envelope = drive(VERB)

    assert code == int(ExitCode.LIBRARY_PREREQUISITE), envelope
    assert envelope["cause"]["reason"] == "analysis-suspect"
    # The origin an envelope prints kept its name when the verb moved to intake (U331).
    assert envelope["cause"]["origin"] == ["analysis.check_cli", "cli"]
    assert "1 row(s) have variable grids" in envelope["cause"]["message"]
    assert envelope["data"]["summary"]["verdict"] == rc.SUSPECT
    charlie = _items(envelope)["Charlie"]
    assert (charlie["grid"], charlie["tempo_span"], charlie["suspect"]) == (rc.VARIABLE, 6.7, True)
    grids = [c for c in envelope["data"]["checks"] if c["key"] == "check.grids"]
    assert grids[0]["status"] == "fail" and "Charlie" in grids[0]["detail"]


def test_the_same_variable_grid_on_a_row_marked_dyn_is_done(five):
    cfg = five
    for stem in FIVE:
        _visit(cfg, stem, tempos=VARIABLE_GRID if stem == "Charlie" else CONSTANT_GRID)
    _mark_dyn(cfg, "Charlie")

    code, envelope = drive(VERB)

    assert code == int(ExitCode.OK), envelope
    assert _items(envelope)["Charlie"]["dyn"] is True


def test_an_analysed_row_whose_file_is_missing_is_suspect(five):
    cfg = five
    for stem in FIVE:
        _visit(cfg, stem, write_file=stem != "Delta")

    code, envelope = drive(VERB)

    assert code == int(ExitCode.LIBRARY_PREREQUISITE), envelope
    assert _items(envelope)["Delta"]["grid"] == rc.MISSING
    assert "could not read" in envelope["cause"]["message"]


def test_suspect_outranks_waiting_through_the_verb(five):
    cfg = five
    _visit(cfg, "Alpha", tempos=VARIABLE_GRID)

    code, envelope = drive(VERB)

    assert code == int(ExitCode.LIBRARY_PREREQUISITE), envelope
    assert envelope["data"]["summary"]["not_analysed"] == 4


def test_title_keys_are_classified_equal_one_step_and_far(native_library, silence):
    cfg, _root = native_library
    for name, head in (("Alpha", "01A - 124"), ("Bravo", "02A - 124"), ("Charlie", "07B - 124")):
        _stage(cfg, silence, f"{name}.flac", head=head)
    code, acted, _refused = _land_acts(["intake", "land", "--name", "2026-10-31_keys"])
    assert code == int(ExitCode.OK), acted
    for stem in ("Alpha", "Bravo", "Charlie"):
        _visit(cfg, stem, scale="1A")

    code, envelope = drive(VERB)

    assert code == int(ExitCode.OK), envelope
    items = _items(envelope)
    assert {stem: items[stem]["key_agreement"] for stem in items} == {
        "Alpha": rc.KEY_EQUAL,
        "Bravo": rc.KEY_ONE_STEP,
        "Charlie": rc.KEY_FAR,
    }
    assert items["Charlie"]["head_key"] == "07B" and items["Charlie"]["key"] == "01A"


def test_a_pass_names_its_landing_s_rows_over_the_playlist(five, silence):
    cfg = five
    for name in ("Foxtrot", "Golf"):
        _stage(cfg, silence, f"{name}.flac")
    code, acted, _refused = _land_acts(
        ["intake", "land", "--name", "2026-10-31_two", "--pass", "pass-two"]
    )
    assert code == int(ExitCode.OK), acted
    for stem in ("Foxtrot", "Golf"):
        _visit(cfg, stem)

    code, envelope = drive([*VERB, "--pass", "pass-two"])

    assert code == int(ExitCode.OK), envelope
    summary = envelope["data"]["summary"]
    assert (summary["scope"], summary["scope_name"]) == (rc.SCOPE_PASS, "pass-two")
    assert sorted(_items(envelope)) == ["Foxtrot", "Golf"]


def test_a_landing_s_session_names_its_rows(five):
    cfg = five
    (landing,) = [r.session_id for r in native_records(cfg)]
    _visit(cfg, "Alpha")

    code, envelope = drive([*VERB, "--session", landing])

    assert code == int(ExitCode.PENDING_HUMAN), envelope
    assert envelope["data"]["summary"]["scope"] == rc.SCOPE_SESSION
    assert sorted(_items(envelope)) == sorted(FIVE)


def native_records(cfg: config.Config):
    from cratekit.core import session

    return [r for r in session.records(cfg) if r.workflow == native.WORKFLOW]


@pytest.mark.parametrize("flag", ["--pass", "--session"])
def test_a_landing_nothing_recorded_refuses_rather_than_reading_empty(five, flag):

    code, envelope = drive([*VERB, flag, "no-such-landing"])

    assert code == int(ExitCode.PRECONDITION), envelope
    assert envelope["cause"]["reason"] == "analysis-check-landing-unknown"
    assert envelope["cause"]["origin"] == ["analysis.rekordbox_check", "cli"]
    # No landing recorded, said as that: it shares a slug with a landing whose rows went.
    assert "no closed landing is recorded" in envelope["cause"]["message"]


def test_an_empty_analyze_playlist_falls_to_every_row_not_analysed(native_library, silence):
    cfg, root_id = native_library
    _land(cfg, silence, "2026-10-31_five", FIVE)
    analyze = _query(
        cfg, "SELECT ID FROM djmdPlaylist WHERE Name = ? AND ParentID = ?", native.ANALYZE, root_id
    )[0][0]
    _execute(cfg, "UPDATE djmdSongPlaylist SET rb_local_deleted = 1 WHERE PlaylistID = ?", (analyze,))
    for stem in FIVE[:3]:
        _visit(cfg, stem)

    code, envelope = drive(VERB)

    assert code == int(ExitCode.PENDING_HUMAN), envelope
    summary = envelope["data"]["summary"]
    assert summary["scope"] == rc.SCOPE_UNANALYSED
    assert {"Delta", "Echo"} <= set(_items(envelope))
    assert not {"Alpha", "Bravo", "Charlie"} & set(_items(envelope))
    scope = [c for c in envelope["data"]["checks"] if c["key"] == "check.scope"][0]
    assert "holds no row" in scope["detail"]


def test_nothing_in_scope_ends_no_op_and_says_nothing_was_checked(native_library, silence, monkeypatch):
    cfg, _root = native_library
    monkeypatch.setattr(rc, "_unanalysed", lambda db: ())

    code, envelope = drive(VERB)

    assert code == int(ExitCode.OK), envelope
    assert envelope["outcome"] == "no_op"
    assert envelope["data"]["summary"]["verdict"] == rc.NOTHING
    assert [w["code"] for w in envelope["warnings"]] == [check_cli.NOTHING_CHECKED]


def test_with_rekordbox_running_the_check_refuses_as_every_reader_does(five, monkeypatch):
    monkeypatch.setattr(rb_writer, "rekordbox_running", lambda: True)

    code, envelope = drive(VERB)

    assert code == int(ExitCode.REKORDBOX_OPEN), envelope


def test_no_file_under_the_library_is_opened_for_writing(five):
    """Every open the check makes is watched: none writes, and no byte under the library moves."""
    cfg = five
    files = [_visit(cfg, stem) for stem in FIVE[:4]]
    _visit(cfg, "Echo", tempos=VARIABLE_GRID)
    library_root = Path(cfg.library.root)
    watched = [Path(cfg.library.db_path), *files, *analysis_store.watch_roots(cfg)]
    before = {
        path: path.read_bytes() for root in watched for path in ([root] if root.is_file() else root.rglob("*")) if path.is_file()
    }

    writes: list[tuple[str, str]] = []
    reads: list[str] = []
    real_open = io.open
    real_os_open = os.open

    def watching_open(file, mode="r", *args, **kwargs):
        if isinstance(file, (str, os.PathLike)):
            (writes if any(flag in mode for flag in "wax+") else reads).append(
                (str(file), mode) if any(flag in mode for flag in "wax+") else str(file)
            )
        return real_open(file, mode, *args, **kwargs)

    def watching_os_open(path, flags, *args, **kwargs):
        if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
            writes.append((str(path), f"flags {flags:#o}"))
        return real_os_open(path, flags, *args, **kwargs)

    # A watch of its own, undone when the drive ends, so the shared patches stay.
    with pytest.MonkeyPatch.context() as watch:
        watch.setattr(builtins, "open", watching_open)
        watch.setattr(io, "open", watching_open)
        watch.setattr(os, "open", watching_os_open)
        code, envelope = drive(VERB)

    assert code == int(ExitCode.LIBRARY_PREREQUISITE), envelope
    # The analysis files were opened, so the watch saw the reads it guards.
    assert {str(path) for path in files} <= set(reads)
    under_library = [
        (path, mode) for path, mode in writes if Path(path).resolve().is_relative_to(library_root.resolve())
    ]
    assert under_library == []
    after = {path: path.read_bytes() for path in before}
    assert after == before


def test_a_row_not_analysed_never_reads_suspect_whatever_grid_it_carries():
    """The state guard on ``suspect_grid``: only an analysed row's grid is judged."""
    waiting = rc.Row(
        content_id="c", title="t", state=rc.NOT_ANALYSED, grid=rc.Grid(state=rc.VARIABLE)
    )
    assert waiting.suspect_grid is False
    assert _verdict(_row(), waiting) == rc.WAITING


def test_a_pass_whose_playlists_hold_no_live_row_refuses_rather_than_reading_empty(
    native_library, silence
):
    cfg, _root = native_library
    for name in ("Foxtrot", "Golf"):
        _stage(cfg, silence, f"{name}.flac")
    code, acted, _refused = _land_acts(
        ["intake", "land", "--name", "2026-10-31_two", "--pass", "pass-two"]
    )
    assert code == int(ExitCode.OK), acted
    batch = _query(cfg, "SELECT ID FROM djmdPlaylist WHERE Name = '2026-10-31_two'")[0][0]
    _execute(cfg, "DELETE FROM djmdSongPlaylist WHERE PlaylistID = ?", (batch,))
    _execute(cfg, "DELETE FROM djmdPlaylist WHERE ID = ?", (batch,))

    code, envelope = drive([*VERB, "--pass", "pass-two"])

    assert code == int(ExitCode.PRECONDITION), envelope
    assert envelope["cause"]["reason"] == "analysis-check-landing-unknown"
    assert "hold no live row" in envelope["cause"]["message"]


def test_a_row_gone_from_the_collection_is_named_and_does_not_hold_the_visit(five):
    cfg = five
    for stem in FIVE[1:]:
        _visit(cfg, stem)
    _execute(cfg, "UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = ?", (_content_id(cfg, "Alpha"),))

    code, envelope = drive(VERB)

    assert code == int(ExitCode.OK), envelope
    summary = envelope["data"]["summary"]
    assert (summary["gone"], summary["analysed"], summary["not_analysed"]) == (1, 4, 0)
    (gone,) = [c for c in envelope["data"]["checks"] if c["key"] == "check.gone"]
    assert gone["status"] == "info" and "Alpha" in gone["detail"]


def test_an_intake_tree_not_cut_over_falls_to_every_row_not_analysed_and_says_why(acknowledged):
    """The playlist step is passed over with its refusal named, never read as an empty playlist."""
    code, envelope = drive(VERB)

    assert code == int(ExitCode.PENDING_HUMAN), envelope
    summary = envelope["data"]["summary"]
    assert summary["scope"] == rc.SCOPE_UNANALYSED and summary["not_analysed"] > 0
    (scope,) = [c for c in envelope["data"]["checks"] if c["key"] == "check.scope"]
    assert f"INBOX / {native.ANALYZE} was not read" in scope["detail"]


def test_a_named_landing_whose_every_row_left_the_collection_refuses(five):
    cfg = five
    (landing,) = [r.session_id for r in native_records(cfg)]
    for stem in FIVE:
        _execute(cfg, "UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = ?", (_content_id(cfg, stem),))

    code, envelope = drive([*VERB, "--session", landing])

    assert code == int(ExitCode.PRECONDITION), envelope
    assert envelope["cause"]["reason"] == "analysis-check-landing-unknown"
    assert "has left the collection" in envelope["cause"]["message"]


def test_a_removed_dyn_mark_does_not_excuse_a_variable_grid(five):
    cfg = five
    for stem in FIVE:
        _visit(cfg, stem, tempos=VARIABLE_GRID if stem == "Charlie" else CONSTANT_GRID)
    _mark_dyn(cfg, "Charlie")
    _execute(cfg, "UPDATE djmdSongMyTag SET rb_local_deleted = 1 WHERE MyTagID = 't-dyn'")

    code, envelope = drive(VERB)

    assert code == int(ExitCode.LIBRARY_PREREQUISITE), envelope
    assert _items(envelope)["Charlie"]["dyn"] is False


# U259: the collection read in a handful of statements, the answer unchanged
#
# The reference below is a verbatim copy of the per row reads the check made
# before U259, the answer the batched reads must equal. It reads through
# ``analyzed.member``, so it holds today's judgment of a row as well as its reads.


def _unanalysed_today(db):
    """``rekordbox_check._unanalysed`` before U259, its scope as a mapping with no rows."""
    waiting = []
    for content in db.get_content():
        one = analyzed.member(db, str(content.ID))
        if one.why == analyzed.NOT_ANALYSED or one.why == analyzed.NO_ANALYSIS_PATH:
            waiting.append(one.content_id)
    return dict.fromkeys(waiting)


def _read_row_today(cfg, db, content_id, *, keys, dyn, template, vox, rules):
    """``rekordbox_check.read_row`` before U259: three reads of the row by ID, with
    the two tempos U327 reads off the same row, and U971's vocal reading, level
    and tag on an analysed row."""
    one = analyzed.member(db, content_id)
    if one.why in (analyzed.NO_ROW, analyzed.ROW_REMOVED):
        return rc.Row(content_id=content_id, title=one.title, state=rc.GONE, why=one.why)
    content = db.get_content(ID=content_id)
    key_id = getattr(content, "KeyID", None)
    key = agreement.camelot_from_scale_name(keys.get(str(key_id))) if key_id else None
    head = rc.head_key(content, template=template)
    common = {
        "content_id": content_id,
        "title": one.title,
        "key": key,
        "head_key": None if head is None else pad_camelot(head),
        "relation": rc.key_relation(head, key),
        "tempo": rc.reference_tempo(getattr(content, "BPM", None)),
        "head_tempo": rc.head_tempo(content, template=template),
        "headed": rc._carries_head(content, template=template),
        "dyn": content_id in dyn,
    }
    if one.action != analyzed.CLEAR:
        return rc.Row(state=rc.NOT_ANALYSED, why=one.why, **common)
    level, level_why = rc.file_voxlevel(cfg, content, rules=rules)
    common.update(
        voxlevel=level, voxlevel_why=level_why, vox_tag=None if vox is None else content_id in vox
    )
    stored = str(getattr(content, "AnalysisDataPath", "") or "")
    try:
        path = analysis_store.analysis_file(cfg, stored)
    except ValueError as exc:
        unread = {"state": rc.UNREADABLE, "why": str(exc)}
        return rc.Row(
            state=rc.ANALYSED, grid=rc.Grid(**unread), vocal=rc.VocalReading(**unread), **common
        )
    return rc.Row(state=rc.ANALYSED, grid=rc.read_grid(path), vocal=rc.read_vocal(path), **common)


def _check_rows_today(cfg, db, scope, *, template):
    """``rekordbox_check.check_rows`` before U259, each row read by ID."""
    keys = {str(key.ID): key.ScaleName for key in db.get_key()}
    dyn = rc.dyn_marked(db)
    vox, vox_unread = rc.vox_marked(db)
    rules = locations.prefix_rules(cfg.resolved_prefix_map())
    rows = tuple(
        _read_row_today(
            cfg, db, content_id, keys=keys, dyn=dyn, template=template, vox=vox, rules=rules
        )
        for content_id in scope.content_ids
    )
    return rc.Check(scope=scope, rows=rows, vox_unread=vox_unread)


def _today(monkeypatch) -> None:
    """Put the per row reads back, for the reference drive."""
    monkeypatch.setattr(rc, "_unanalysed", _unanalysed_today)
    monkeypatch.setattr(rc, "check_rows", _check_rows_today)


def _answer(code: int, envelope: dict) -> dict:
    """Everything the verb answered that a second drive of it can equal: no run id, no clock."""
    pending = dict(envelope.get("pending_human_action") or {})
    pending.pop("id", None)
    cause = dict(envelope.get("cause") or {})
    if "detail" in cause:
        cause["detail"] = {k: v for k, v in cause["detail"].items() if k != "pending_id"}
    return {
        "code": code,
        "outcome": envelope.get("outcome"),
        "data": envelope.get("data"),
        "digest": digest_of(envelope.get("data")),
        "warnings": envelope.get("warnings"),
        "cause": cause,
        "pending": pending,
    }


def _both(monkeypatch, argv: list[str]) -> tuple[dict, dict]:
    """The verb's answer with the batched reads, then with today's per row reads."""
    batched = _answer(*drive(argv))
    with monkeypatch.context() as patched:
        _today(patched)
        per_row = _answer(*drive(argv))
    return batched, per_row


def _mixed(cfg: config.Config, silence: Path) -> None:
    """Every kind of row the check tells apart, landed into INBOX / Analyze.

    Alpha constant grid; Bravo variable, marked dyn; Charlie variable, unmarked;
    Delta not analysed; Echo no analysis path; Foxtrot file missing; Golf no key;
    Hotel removed by rekordbox; India deleted with its membership kept.
    """
    _land(cfg, silence, "2026-10-31_mixed", MIXED)
    _visit(cfg, "Alpha")
    _visit(cfg, "Bravo", tempos=VARIABLE_GRID, scale="2A")
    _visit(cfg, "Charlie", tempos=VARIABLE_GRID, scale="5B")
    _visit(cfg, "Foxtrot", write_file=False)
    _visit(cfg, "Golf", scale=None)
    _mark_dyn(cfg, "Bravo")
    echo, hotel, india = (_content_id(cfg, stem) for stem in ("Echo", "Hotel", "India"))
    _execute(cfg, "UPDATE djmdContent SET Analysed = 105, AnalysisDataPath = '' WHERE ID = ?", (echo,))
    _execute(cfg, "UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = ?", (hotel,))
    _execute(cfg, "DELETE FROM djmdContent WHERE ID = ?", (india,))


MIXED = ("Alpha", "Bravo", "Charlie", "Delta", "Echo", "Foxtrot", "Golf", "Hotel", "India")


def test_the_mixed_library_reads_as_the_per_row_reads_read_it_in_inbox_analyze(
    native_library, silence, monkeypatch
):
    cfg, _root = native_library
    _mixed(cfg, silence)

    batched, per_row = _both(monkeypatch, VERB)

    assert batched == per_row
    summary = batched["data"]["summary"]
    # The fixture is the mix it says, so the equality is over every kind of row.
    assert summary["scope"] == rc.SCOPE_ANALYZE and summary["verdict"] == rc.SUSPECT
    states = {stem: item["state"] for stem, item in _items(batched).items() if stem}
    assert states == {
        "Alpha": rc.ANALYSED,
        "Bravo": rc.ANALYSED,
        "Charlie": rc.ANALYSED,
        "Delta": rc.NOT_ANALYSED,
        "Echo": rc.NOT_ANALYSED,
        "Foxtrot": rc.ANALYSED,
        "Golf": rc.ANALYSED,
        "Hotel": rc.GONE,
    }
    # India left the collection, so its empty title reads as gone.
    gone = [item for item in summary["items"] if not item["title"]]
    assert [item["state"] for item in gone] == [rc.GONE]
    assert gone[0]["why"] == analyzed.NO_ROW


def test_the_mixed_library_reads_as_the_per_row_reads_read_it_over_every_row(
    native_library, silence, monkeypatch
):
    cfg, root_id = native_library
    _mixed(cfg, silence)
    _empty_analyze(cfg, root_id)

    batched, per_row = _both(monkeypatch, VERB)

    assert batched == per_row
    summary = batched["data"]["summary"]
    assert summary["scope"] == rc.SCOPE_UNANALYSED
    waiting = sorted(item["title"].rsplit(" - ", 1)[-1] for item in summary["items"])
    # Delta and Echo wait; nothing removed, gone or analysed is in scope.
    assert {"Delta", "Echo"} <= set(waiting)
    assert not {"Alpha", "Bravo", "Charlie", "Foxtrot", "Golf", "Hotel", "India"} & set(waiting)


def test_the_mixed_library_reads_as_the_per_row_reads_read_it_for_a_named_landing(
    native_library, silence, monkeypatch
):
    cfg, _root = native_library
    _mixed(cfg, silence)
    (landing,) = [r.session_id for r in native_records(cfg)]

    batched, per_row = _both(monkeypatch, [*VERB, "--session", landing])

    assert batched == per_row
    assert batched["data"]["summary"]["scope"] == rc.SCOPE_SESSION


def _empty_analyze(cfg: config.Config, root_id: str) -> None:
    """Remove every membership of INBOX / Analyze, so the scope falls to every row."""
    analyze = _analyze_id(cfg, root_id)
    _execute(cfg, "UPDATE djmdSongPlaylist SET rb_local_deleted = 1 WHERE PlaylistID = ?", (analyze,))


@pytest.mark.parametrize("scope", [rc.SCOPE_ANALYZE, rc.SCOPE_UNANALYSED])
def test_a_row_whose_removal_marker_cannot_be_read_refuses_as_it_did(
    native_library, silence, monkeypatch, scope
):
    """The first row in scope order that cannot say whether it was removed refuses,
    Bravo of two, with the same words as the per row read."""
    cfg, root_id = native_library
    _land(cfg, silence, "2026-10-31_five", FIVE)
    if scope == rc.SCOPE_UNANALYSED:
        _empty_analyze(cfg, root_id)
    bravo, delta = _content_id(cfg, "Bravo"), _content_id(cfg, "Delta")
    for content_id in (bravo, delta):
        _execute(cfg, "UPDATE djmdContent SET rb_local_deleted = NULL WHERE ID = ?", (content_id,))

    batched, per_row = _both(monkeypatch, VERB)

    assert batched == per_row
    assert batched["cause"]["reason"] == "soft-delete-marker-unreadable"
    assert batched["cause"]["detail"]["content_id"] == bravo


def test_a_row_the_binding_cannot_load_after_one_that_refuses_still_refuses_as_it_did(
    five, monkeypatch
):
    """An unparseable later row does not pre-empt an earlier row's refusal."""
    cfg = five
    _execute(cfg, "UPDATE djmdContent SET rb_local_deleted = NULL WHERE ID = ?", (_content_id(cfg, "Alpha"),))
    _execute(cfg, "UPDATE djmdContent SET created_at = 'garbage' WHERE ID = ?", (_content_id(cfg, "Delta"),))

    batched, per_row = _both(monkeypatch, VERB)

    assert batched == per_row
    assert batched["cause"]["reason"] == "soft-delete-marker-unreadable"


def test_a_row_whose_id_is_not_text_stays_out_of_every_row_as_it_did(
    native_library, silence, monkeypatch
):
    """A collection row whose ID is stored as bytes stays out of scope, as before."""
    cfg, root_id = native_library
    _land(cfg, silence, "2026-10-31_five", FIVE)
    _empty_analyze(cfg, root_id)
    delta = _content_id(cfg, "Delta")
    conn = sqlite3.connect(cfg.library.db_path)
    with conn:
        conn.execute("UPDATE djmdContent SET ID = CAST(ID AS BLOB) WHERE ID = ?", (delta,))
        (kind,) = conn.execute(
            "SELECT typeof(ID) FROM djmdContent WHERE Title LIKE '% - Delta'"
        ).fetchone()
    conn.close()
    assert kind == "blob"

    batched, per_row = _both(monkeypatch, VERB)

    assert batched == per_row
    assert "Delta" not in _items(batched)


def _redeclare_content_id(cfg: config.Config, declared: str) -> None:
    """Rebuild djmdContent with its ID column declared ``declared``, the rows kept."""
    conn = sqlite3.connect(cfg.library.db_path)
    (ddl,) = conn.execute("SELECT sql FROM sqlite_master WHERE name = 'djmdContent'").fetchone()
    assert '"ID" VARCHAR(255) NOT NULL' in ddl
    rebuilt = ddl.replace('"djmdContent"', '"djmdContent_new"', 1).replace(
        '"ID" VARCHAR(255) NOT NULL', f'"ID" {declared}', 1
    )
    with conn:
        conn.execute(rebuilt)
        conn.execute('INSERT INTO "djmdContent_new" SELECT * FROM "djmdContent"')
        conn.execute('DROP TABLE "djmdContent"')
        conn.execute('ALTER TABLE "djmdContent_new" RENAME TO "djmdContent"')
        kinds = {row[0] for row in conn.execute("SELECT typeof(ID) FROM djmdContent")}
    conn.close()
    assert kinds == {"integer"}, kinds


@pytest.mark.parametrize("scope", [rc.SCOPE_ANALYZE, rc.SCOPE_UNANALYSED])
def test_a_collection_whose_ids_are_stored_as_integers_reads_as_it_did(
    native_library, silence, monkeypatch, scope
):
    """An ID of integer affinity is in scope, as the read by its text found it; only
    an ID stored as bytes is left out."""
    cfg, root_id = native_library
    _land(cfg, silence, "2026-10-31_five", FIVE)
    _visit(cfg, "Alpha")
    if scope == rc.SCOPE_UNANALYSED:
        _empty_analyze(cfg, root_id)
    _redeclare_content_id(cfg, "INT")

    batched, per_row = _both(monkeypatch, VERB)

    assert batched == per_row
    summary = batched["data"]["summary"]
    assert summary["scope"] == scope and summary["verdict"] == rc.WAITING
    assert {"Bravo", "Charlie", "Delta", "Echo"} <= set(_items(batched))


def test_read_row_handed_no_row_reads_it_and_answers_as_handed_one(native_library, silence):
    """The one read by ID left in read_row, for a caller holding no row, answers alike."""
    cfg, root_id = native_library
    _mixed(cfg, silence)
    analyze = _analyze_id(cfg, root_id)
    template = check_cli.template_of(cfg)
    with rb_writer.read_only_copy(cfg.library.db_path, cfg=cfg) as db:
        keys = {str(key.ID): key.ScaleName for key in db.get_key()}
        dyn = rc.dyn_marked(db)
        members = analyzed.live_members(db, analyze)
        held = rc.rows_by_id(db, members)
        handed = [
            rc.read_row(cfg, db, one, keys=keys, dyn=dyn, template=template, content=held.get(one))
            for one in members
        ]
        read = [rc.read_row(cfg, db, one, keys=keys, dyn=dyn, template=template) for one in members]
    assert len(members) == len(MIXED)
    assert [row.as_dict() for row in read] == [row.as_dict() for row in handed]
    assert {row.state for row in read} == {rc.ANALYSED, rc.NOT_ANALYSED, rc.GONE}


def _clone(
    cfg: config.Config, stem: str, count: int, *, analyze: str | None, start: int = 0
) -> None:
    """``count`` more collection rows like ``stem``'s, each in INBOX / Analyze when named."""
    source = _content_id(cfg, stem)
    conn = sqlite3.connect(cfg.library.db_path)
    with conn:
        columns = [row[1] for row in conn.execute("PRAGMA table_info(djmdContent)")]
        member = conn.execute(
            "SELECT ID FROM djmdSongPlaylist WHERE ContentID = ? AND PlaylistID = ?", (source, analyze)
        ).fetchone()
        links = [row[1] for row in conn.execute("PRAGMA table_info(djmdSongPlaylist)")]
        for index in range(start, start + count):
            content_id = f"9{index:05d}"
            fresh = {"ID": content_id, "UUID": f"u259-{index}", "Title": f"Clone {index} - C{index}"}
            conn.execute(
                f"INSERT INTO djmdContent ({', '.join(columns)}) SELECT "
                + ", ".join("?" if name in fresh else name for name in columns)
                + " FROM djmdContent WHERE ID = ?",
                (*(fresh[name] for name in columns if name in fresh), source),
            )
            if analyze is None:
                continue
            link = {"ID": f"sp-u259-{index}", "UUID": f"spu-u259-{index}", "ContentID": content_id,
                    "TrackNo": 1000 + index}
            conn.execute(
                f"INSERT INTO djmdSongPlaylist ({', '.join(links)}) SELECT "
                + ", ".join("?" if name in link else name for name in links)
                + " FROM djmdSongPlaylist WHERE ID = ?",
                (*(link[name] for name in links if name in link), member[0]),
            )
    conn.close()


def _statements(monkeypatch, *, scope: str) -> tuple[int, int]:
    """The statements one check issues on its own handle, and the rows it read."""
    issued: list[str] = []
    opened = rb_writer.read_only_copy

    @contextlib.contextmanager
    def counted(source, *, cfg=None):
        with opened(source, cfg=cfg) as db:
            bind = db.session.get_bind()
            listener = lambda *args: issued.append(args[2])  # noqa: E731
            event.listen(bind, "before_cursor_execute", listener)
            try:
                yield db
            finally:
                event.remove(bind, "before_cursor_execute", listener)

    with monkeypatch.context() as patched:
        patched.setattr(rb_writer, "read_only_copy", counted)
        code, envelope = drive(VERB)
    assert code == int(ExitCode.PENDING_HUMAN), envelope
    summary = envelope["data"]["summary"]
    assert summary["scope"] == scope
    return len(issued), summary["rows"]


@pytest.mark.parametrize("scope", [rc.SCOPE_ANALYZE, rc.SCOPE_UNANALYSED])
def test_the_check_reads_the_collection_in_statements_that_do_not_grow_with_it(
    native_library, silence, monkeypatch, scope
):
    """The statements one check issues are the same at two sizes, and few (U259)."""
    cfg, root_id = native_library
    _land(cfg, silence, "2026-10-31_five", FIVE)
    analyze = _analyze_id(cfg, root_id) if scope == rc.SCOPE_ANALYZE else None
    if analyze is None:
        _empty_analyze(cfg, root_id)

    _clone(cfg, "Alpha", 10, analyze=analyze)
    small, small_rows = _statements(monkeypatch, scope=scope)
    _clone(cfg, "Alpha", 110, analyze=analyze, start=10)
    large, large_rows = _statements(monkeypatch, scope=scope)

    assert large_rows == small_rows + 110
    assert (small, large) == (_HANDFUL, _HANDFUL)


#: The statements one check issues whatever the library's size, measured at 6 on
#: 2026-11-12. Pinned exactly: a bound of 8 let rows be read twice. A new
#: statement with a reason of its own raises this with the reason: U971 read
#: which rows carry the vox My Tag: its category and its value, two statements
#: whatever the library's size, and one more per vox value a library holds, of
#: which these fixtures hold none. 8 on 2026-11-30.
_HANDFUL = 8


def test_a_scope_past_one_chunk_is_read_a_statement_a_500_and_answers_as_the_per_row_reads(
    native_library, silence, monkeypatch
):
    """1,015 rows, three chunks, with a row removed, deleted and analysed past the
    first: the answer is the per row reads' at two statements over one chunk's."""
    cfg, root_id = native_library
    _land(cfg, silence, "2026-10-31_five", FIVE)
    _clone(cfg, "Alpha", 1010, analyze=_analyze_id(cfg, root_id))
    _visit(cfg, "C900")
    _execute(cfg, "UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = ?", (_content_id(cfg, "C700"),))
    _execute(cfg, "DELETE FROM djmdContent WHERE ID = ?", (_content_id(cfg, "C800"),))

    count, rows = _statements(monkeypatch, scope=rc.SCOPE_ANALYZE)
    batched, per_row = _both(monkeypatch, VERB)

    assert rows == 1015
    assert count == _HANDFUL + 2
    assert batched == per_row
    summary = batched["data"]["summary"]
    assert (summary["analysed"], summary["gone"]) == (1, 2)


# U971: what rekordbox's own Vocal analysis heard, read from the PVDI section
# of the row's .2EX. The layout is the one measured on 7.2.x, built here, since
# no real analysis file is in the repository.


def pvdi(
    frames: bytes,
    *,
    header: int = 24,
    frame_samples: int = 1024,
    rate: int = 22050,
    count: int | None = None,
) -> bytes:
    """One PVDI section over ``frames``, each field overridable to damage it."""
    fields = struct.pack(">IHHI", frame_samples, rate, 1, len(frames) if count is None else count)
    pad = bytes(max(0, header - 24))
    return struct.pack(">4sII", b"PVDI", header, 12 + len(fields) + len(pad) + len(frames)) + fields + pad + frames


def extended(*tags: bytes) -> bytes:
    """A .2EX file: the PMAI header the .DAT carries, then ``tags``."""
    body = b"".join(tags)
    return struct.pack(">4sII", b"PMAI", 28, 28 + len(body)) + bytes(16) + body


#: A long waveform section the walk must step over, as a real .2EX carries before PVDI.
PWV7 = _tag(b"PWV7", struct.pack(">III", 3, 4000, 0x960000), bytes(12000))

#: 20 frames: 10 silent, then 4 at 1, 3 at 2, 2 at 3, 1 at 4.
FRAMES = bytes([0] * 10 + [1] * 4 + [2] * 3 + [3] * 2 + [4])


def _write_extended(tmp_path: Path, data: bytes) -> Path:
    """Write ``data`` as the .2EX beside a .DAT path, and answer the .DAT's path."""
    dat = tmp_path / "ANLZ0000.DAT"
    dat.with_suffix(".2EX").write_bytes(data)
    return dat


def test_a_section_of_known_frames_reads_its_count_seconds_and_four_shares(tmp_path):
    reading = rc.read_vocal(_write_extended(tmp_path, extended(PATH_TAG, pvdi(FRAMES))))
    assert reading.state == rc.READ, reading
    assert reading.frames == 20
    assert reading.shares == (50.0, 30.0, 15.0, 5.0)
    assert reading.seconds == pytest.approx(20 * 1024 / 22050)
    shown = reading.as_dict()
    assert shown["percent_at_or_above"] == {"1": 50.0, "2": 30.0, "3": 15.0, "4": 5.0}
    assert (shown["frames"], shown["seconds"]) == (20, 0.93)


def test_the_frame_count_gives_the_track_s_length_as_measured():
    """6,791 frames is the 315.4 second track the card measured."""
    reading = rc.VocalReading(state=rc.READ, frames=6791, shares=(0.0,) * 4)
    assert round(reading.seconds, 1) == 315.4


def test_an_all_zero_section_is_read_at_zero_never_absent(tmp_path):
    reading = rc.read_vocal(_write_extended(tmp_path, extended(pvdi(bytes(300)))))
    assert reading.state == rc.READ
    assert (reading.frames, reading.shares) == (300, (0.0, 0.0, 0.0, 0.0))


def test_a_2ex_with_other_sections_and_no_vocal_section_is_absent(tmp_path):
    reading = rc.read_vocal(_write_extended(tmp_path, extended(PATH_TAG, PWV7)))
    assert reading.state == rc.ABSENT
    assert "Vocal off" in reading.why
    assert reading.as_dict()["frames"] is None


def test_no_2ex_beside_the_analysis_file_is_missing(tmp_path):
    dat = tmp_path / "ANLZ0000.DAT"
    dat.write_bytes(anlz(CONSTANT_GRID))
    reading = rc.read_vocal(dat)
    assert reading.state == rc.MISSING
    assert "ANLZ0000.2EX" in reading.why
    assert rc.read_vocal(None).state == rc.MISSING


def test_the_section_is_read_from_the_2ex_and_never_the_dat(tmp_path):
    """The .DAT is not even there: the reading is the .2EX's alone."""
    dat = _write_extended(tmp_path, extended(pvdi(FRAMES)))
    assert not dat.exists()
    assert rc.read_vocal(dat).state == rc.READ
    dat.write_bytes(extended(pvdi(bytes([4] * 8))))
    assert rc.read_vocal(dat).shares == (50.0, 30.0, 15.0, 5.0)


def test_a_section_after_a_long_waveform_section_is_found(tmp_path):
    assert len(PWV7) > 10000
    reading = rc.read_vocal(_write_extended(tmp_path, extended(PATH_TAG, PWV7, pvdi(FRAMES))))
    assert (reading.state, reading.frames) == (rc.READ, 20)


@pytest.mark.parametrize(
    ("data", "why"),
    [
        pytest.param(b"PMAX" + extended(pvdi(FRAMES))[4:], "not b'PMAI'", id="not-pmai"),
        pytest.param(extended(pvdi(FRAMES))[:-3], "the header says", id="file-length"),
        pytest.param(
            struct.pack(">4sII", b"PMAI", 28, 28 + 40) + bytes(16) + pvdi(FRAMES)[:40],
            "does not fit",
            id="section-past-the-end",
        ),
        pytest.param(extended(pvdi(FRAMES, header=28)), "header is 28 bytes", id="header-length"),
        pytest.param(extended(pvdi(FRAMES, frame_samples=512)), "512 samples", id="frame-size"),
        pytest.param(extended(pvdi(FRAMES, rate=44100)), "rate is 44100", id="rate"),
        pytest.param(extended(pvdi(FRAMES, count=21)), "says 21 frames", id="frame-count"),
        pytest.param(extended(pvdi(FRAMES + bytes([5]))), "carries 5", id="byte-above-four"),
        pytest.param(extended(pvdi(b"")), "no frames", id="no-frames"),
        pytest.param(
            extended(struct.pack(">4sII", b"PVDI", 24, 20) + bytes(8)),
            "shorter than its own header",
            id="section-shorter-than-header",
        ),
    ],
)
def test_each_shape_off_the_measured_layout_is_unreadable_and_names_why(tmp_path, data, why):
    reading = rc.read_vocal(_write_extended(tmp_path, data))
    assert reading.state == rc.UNREADABLE, reading
    assert why in reading.why
    assert reading.as_dict()["percent_at_or_above"] is None


def test_a_2ex_that_cannot_be_opened_is_unreadable(tmp_path):
    dat = tmp_path / "ANLZ0000.DAT"
    dat.with_suffix(".2EX").mkdir()
    reading = rc.read_vocal(dat)
    assert reading.state == rc.UNREADABLE
    assert "could not be read" in reading.why


def test_the_grid_walk_is_the_vocal_walk_and_finds_its_own_tag_only():
    data = extended(PATH_TAG, PWV7, pvdi(FRAMES))
    assert rc.find_tag(data, b"PQTZ") is None
    offset, length = rc.find_tag(data, b"PVDI")
    assert data[offset : offset + 4] == b"PVDI" and offset + length == len(data)
    assert rc.grid_ticks(data) is None


def test_the_vocal_reading_never_moves_the_verdict():
    """Every reading on a done, a waiting and a suspect row leaves its verdict."""
    for state, grid, verdict in (
        (rc.ANALYSED, rc.CONSTANT, rc.DONE),
        (rc.NOT_ANALYSED, rc.CONSTANT, rc.WAITING),
        (rc.ANALYSED, rc.VARIABLE, rc.SUSPECT),
    ):
        for reading in (rc.READ, rc.ABSENT, rc.MISSING, rc.UNREADABLE):
            row = dataclasses.replace(_row(state, grid), vocal=rc.VocalReading(state=reading))
            assert _verdict(row) == verdict, (state, grid, reading)
            assert row.suspect_grid == (verdict == rc.SUSPECT)


def _vocal_check(*readings: str | None) -> rc.Check:
    rows = tuple(
        dataclasses.replace(_row(), vocal=rc.VocalReading(state=reading))
        if reading
        else _row(rc.NOT_ANALYSED)
        for reading in readings
    )
    return rc.Check(scope=rc.Scope(kind=rc.SCOPE_ANALYZE, name="s", content_ids=()), rows=rows)


def test_the_person_s_line_counts_who_carries_the_reading_in_one_sentence():
    found = _vocal_check(rc.READ, rc.READ, rc.ABSENT, rc.MISSING, rc.UNREADABLE, None)
    line = check_cli.vocal_line(found)
    assert line == (
        "2 of 5 analysed row(s) carry rekordbox's own vocal reading and 3 do not "
        "(1 analysed with Vocal off, 1 with no extended analysis file, 1 unreadable)"
    )
    assert line.count(".") == 0
    assert found.summary()["rekordbox_vocal"] == {
        rc.READ: 2, rc.ABSENT: 1, rc.MISSING: 1, rc.UNREADABLE: 1
    }
    assert check_cli.vocal_line(_vocal_check(rc.READ)) == (
        "1 of 1 analysed row(s) carry rekordbox's own vocal reading and 0 do not"
    )


def _visit_vocal(cfg: config.Config, stem: str, data: bytes) -> Path:
    """Write ``data`` as the .2EX beside the row's analysis file, as Analyze Tracks does with Vocal on."""
    path = analysis_store.analysis_file(
        cfg, f"/PIONEER/USBANLZ/c0f/{_content_id(cfg, stem)}/ANLZ0000.DAT"
    )
    assert path is not None
    target = rc.extended_file(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return target


def _file_of(cfg: config.Config, stem: str) -> Path:
    return Path(_query(cfg, "SELECT FolderPath FROM djmdContent WHERE ID = ?", _content_id(cfg, stem))[0][0])


def _tag_vox(cfg: config.Config, *stems: str) -> None:
    """Give each row the vox My Tag, a value under the Vocals category, as the landing writes it."""
    from cratekit.write import metadata_cli

    conn = sqlite3.connect(cfg.library.db_path)
    with conn:
        for tag_id, name, parent in (
            ("t-vocals", metadata_cli.CATEGORY, "root"),
            ("t-vox", metadata_cli.VALUE_VOX, "t-vocals"),
        ):
            conn.execute(
                "INSERT INTO djmdMyTag (ID, Seq, Name, Attribute, ParentID, rb_local_deleted, "
                "created_at, updated_at) VALUES (?, 1, ?, 0, ?, 0, '2026-11-30', '2026-11-30')",
                (tag_id, name, parent),
            )
        for index, stem in enumerate(stems):
            conn.execute(
                "INSERT INTO djmdSongMyTag (ID, MyTagID, ContentID, TrackNo, rb_local_deleted, "
                "created_at, updated_at) VALUES (?, 't-vox', ?, 0, 0, '2026-11-30', "
                "'2026-11-30')",
                (f"sv-{index}", _content_id(cfg, stem)),
            )
    conn.close()


def test_the_check_carries_each_analysed_row_s_reading_level_and_tag_and_counts_them(five):
    cfg = five
    for stem in FIVE[:4]:
        _visit(cfg, stem)
    _visit_vocal(cfg, "Alpha", extended(PATH_TAG, PWV7, pvdi(FRAMES)))
    _visit_vocal(cfg, "Bravo", extended(pvdi(bytes(40))))
    _visit_vocal(cfg, "Charlie", extended(PATH_TAG, PWV7))
    from cratekit.core import tags

    assert tags.write_tags(_file_of(cfg, "Alpha"), {"voxlevel": "2"})
    _tag_vox(cfg, "Bravo")

    code, envelope = drive(VERB)

    assert code == int(ExitCode.PENDING_HUMAN), envelope
    items = _items(envelope)
    assert items["Alpha"]["rekordbox_vocal"]["state"] == rc.READ
    assert items["Alpha"]["rekordbox_vocal"]["percent_at_or_above"]["1"] == 50.0
    assert (items["Alpha"]["voxlevel"], items["Alpha"]["vox_tag"]) == (2, False)
    assert items["Bravo"]["rekordbox_vocal"]["percent_at_or_above"] == {
        "1": 0.0, "2": 0.0, "3": 0.0, "4": 0.0
    }
    assert (items["Bravo"]["voxlevel"], items["Bravo"]["vox_tag"]) == (None, True)
    assert "voxlevel_why" not in items["Bravo"]
    assert items["Charlie"]["rekordbox_vocal"]["state"] == rc.ABSENT
    assert items["Delta"]["rekordbox_vocal"]["state"] == rc.MISSING
    # A row not analysed carries none of it.
    assert not {"rekordbox_vocal", "voxlevel", "vox_tag"} & set(items["Echo"])
    summary = envelope["data"]["summary"]
    assert summary["rekordbox_vocal"] == {rc.READ: 2, rc.ABSENT: 1, rc.MISSING: 1, rc.UNREADABLE: 0}
    line = {check["key"]: check for check in envelope["data"]["checks"]}["check.rekordbox_vocal"]
    assert line["status"] == "info"
    assert line["detail"].startswith(
        "2 of 4 analysed row(s) carry rekordbox's own vocal reading and 2 do not"
    )


def test_a_file_gone_from_this_machine_says_so_rather_than_reading_no_level(five):
    cfg = five
    _visit(cfg, "Alpha")
    _file_of(cfg, "Alpha").unlink()

    code, envelope = drive(VERB)

    item = _items(envelope)["Alpha"]
    assert item["voxlevel"] is None
    assert "no file at" in item["voxlevel_why"]
    assert code == int(ExitCode.PENDING_HUMAN), envelope


def _verdict_and_checks(envelope: dict) -> tuple:
    return (
        envelope["data"]["summary"]["verdict"],
        envelope["outcome"],
        [check for check in envelope["data"]["checks"] if check["key"] != "check.rekordbox_vocal"],
    )


@pytest.mark.parametrize("echo", [CONSTANT_GRID, VARIABLE_GRID], ids=["done", "suspect"])
def test_the_verdict_and_exit_status_are_equal_with_and_without_the_sections(five, echo):
    cfg = five
    for stem in FIVE[:4]:
        _visit(cfg, stem)
    _visit(cfg, "Echo", tempos=echo)
    before_code, before = drive(VERB)

    _visit_vocal(cfg, "Alpha", extended(pvdi(FRAMES)))
    _visit_vocal(cfg, "Bravo", extended(pvdi(FRAMES, rate=44100)))
    _visit_vocal(cfg, "Charlie", b"not an analysis file")
    _visit_vocal(cfg, "Delta", extended(PWV7))
    after_code, after = drive(VERB)

    assert after_code == before_code
    assert _verdict_and_checks(after) == _verdict_and_checks(before)
    assert after["data"]["summary"]["rekordbox_vocal"][rc.UNREADABLE] == 2


def test_a_vox_tag_the_library_will_not_answer_is_unknown_and_never_the_check_s_refusal(
    five, monkeypatch
):
    from cratekit.adopt import placements
    from cratekit.core.cause import refuse

    cfg = five
    for stem in FIVE:
        _visit(cfg, stem)

    def refusing(db):
        raise refuse(
            "soft-delete-marker-unreadable", "the vox My Tag cannot say whether it was removed"
        )

    monkeypatch.setattr(placements, "vox_tagged", refusing)
    code, envelope = drive(VERB)

    assert code == int(ExitCode.OK), envelope
    assert {item["vox_tag"] for item in _items(envelope).values()} == {None}
    assert "cannot say" in envelope["data"]["summary"]["vox_tag_unread"]


def _level_of(cfg: config.Config, folder: str) -> tuple[int | None, str]:
    """The file's voxlevel as the check reads it, for a row whose ``FolderPath`` is ``folder``."""
    content = dataclasses.make_dataclass("Content", [("FolderPath", str)])(folder)
    return rc.file_voxlevel(cfg, content, rules=())


def test_a_level_not_read_for_lack_of_a_path_tags_or_a_number_says_why(five):
    """Four of the reasons a level is not read; the stat and the missing file are tested beside."""
    cfg = five
    root = Path(cfg.library.root)
    assert _level_of(cfg, "") == (None, "the row names no file")
    assert "maps to no path on this machine" in _level_of(cfg, "/elsewhere/a.mp3")[1]
    assert "maps to no path on this machine" in _level_of(cfg, "streaming:track:1")[1]
    garbage = root / "garbage.flac"
    garbage.write_bytes(b"not a flac" * 50)
    level, why = _level_of(cfg, str(garbage))
    assert level is None and "could not be read" in why
    from cratekit.core import tags

    landed = _file_of(cfg, "Alpha")
    assert tags.write_tags(landed, {"voxlevel": "3.5"})
    level, why = _level_of(cfg, str(landed))
    assert level is None and "not a whole number" in why
    assert tags.write_tags(landed, {"voxlevel": "7"})
    assert _level_of(cfg, str(landed)) == (7, "")


def test_a_file_this_machine_cannot_stat_is_a_level_not_read_and_never_moves_the_exit(five):
    """A name past the filesystem's limit raises from ``is_file``: the review drove exit 1 here."""
    cfg = five
    for stem in FIVE:
        _visit(cfg, stem)
    too_long = str(Path(cfg.library.root) / ("x" * 300 + ".mp3"))
    assert "could not be read" in _level_of(cfg, too_long)[1]
    _execute(
        cfg, "UPDATE djmdContent SET FolderPath = ? WHERE ID = ?", (too_long, _content_id(cfg, "Alpha"))
    )

    code, envelope = drive(VERB)

    assert code == int(ExitCode.OK), envelope
    assert "could not be read" in _items(envelope)["Alpha"]["voxlevel_why"]


def test_a_stored_path_that_climbs_out_of_the_share_reads_the_vocal_unreadable(five):
    cfg = five
    _visit(cfg, "Alpha")
    _execute(
        cfg,
        "UPDATE djmdContent SET AnalysisDataPath = '/PIONEER/../../x/ANLZ0000.DAT' WHERE ID = ?",
        (_content_id(cfg, "Alpha"),),
    )

    code, envelope = drive(VERB)

    vocal = _items(envelope)["Alpha"]["rekordbox_vocal"]
    assert vocal["state"] == rc.UNREADABLE and "climbs out" in vocal["why"]
    assert code == int(ExitCode.LIBRARY_PREREQUISITE), envelope


def test_a_row_recorded_on_another_volume_reads_its_level_through_the_prefix_map(five):
    """The check hands the configured map to the level's reader: without it the row maps nowhere."""
    from cratekit.core import active_taxonomy
    from cratekit.core.config_schema import PrefixMapping

    cfg = five
    _visit(cfg, "Alpha")
    from cratekit.core import tags

    landed = _file_of(cfg, "Alpha")
    assert tags.write_tags(landed, {"voxlevel": "4"})
    elsewhere = "/recorded-elsewhere"
    recorded = elsewhere + "/" + landed.relative_to(cfg.library.root).as_posix()
    _execute(
        cfg, "UPDATE djmdContent SET FolderPath = ? WHERE ID = ?", (recorded, _content_id(cfg, "Alpha"))
    )
    mapped = dataclasses.replace(
        cfg,
        library=dataclasses.replace(
            cfg.library,
            location_prefix_map=(PrefixMapping(from_prefix=elsewhere, to_prefix="{library.root}"),),
        ),
    )

    def alpha(config_given):
        found = rc.check(
            config_given,
            declared=active_taxonomy.load(config_given),
            template=check_cli.template_of(config_given),
        )
        return next(row for row in found.rows if row.title.endswith("Alpha"))

    assert (alpha(mapped).voxlevel, alpha(mapped).voxlevel_why) == (4, "")
    assert "maps to no path on this machine" in alpha(cfg).voxlevel_why


def test_a_vox_tag_row_the_binding_cannot_load_is_unknown_and_never_the_check_s_failure(five):
    """A My Tag row whose date will not parse: the review drove exit 1 here where main exits 0."""
    cfg = five
    for stem in FIVE:
        _visit(cfg, stem)
    _tag_vox(cfg, "Alpha")
    _execute(cfg, "UPDATE djmdSongMyTag SET created_at = 'garbage' WHERE ID = 'sv-0'")

    code, envelope = drive(VERB)

    assert code == int(ExitCode.OK), envelope
    assert {item["vox_tag"] for item in _items(envelope).values()} == {None}
    assert "could not be read" in envelope["data"]["summary"]["vox_tag_unread"]


# U1154: a dyn row on a constant grid is named as owed a Dynamic run, never suspect.


def _dyn_constant(envelope: dict) -> list[dict]:
    return [w for w in envelope["warnings"] if w["code"] == check_cli.DYN_CONSTANT]


def test_a_dyn_row_on_a_constant_grid_is_named_and_the_check_still_exits_zero(five):
    cfg = five
    for stem in FIVE:
        _visit(cfg, stem)
    _mark_dyn(cfg, "Charlie")

    code, envelope = drive(VERB)

    assert code == int(ExitCode.OK), envelope
    summary = envelope["data"]["summary"]
    assert summary["verdict"] == rc.DONE
    charlie = _content_id(cfg, "Charlie")
    assert [one["content_id"] for one in summary["dyn_constant"]] == [charlie], summary
    assert summary["dyn_constant"][0]["title"].endswith(" - Charlie"), summary
    (warned,) = _dyn_constant(envelope)
    message = warned["message"]
    assert "1 row(s) marked dyn read a constant grid" in message, message
    assert f"Charlie ({charlie})" in message, message
    assert "a Dynamic run is owed for them unless the visit's record says one ran" in message
    assert "crate inbox analyzed --leave" in message, message
    # Only the marked row: the four unmarked constant grids are not named.
    for stem in ("Alpha", "Bravo", "Delta", "Echo"):
        assert stem not in message, message


def test_a_dyn_row_on_a_variable_grid_is_not_named(five):
    cfg = five
    for stem in FIVE:
        _visit(cfg, stem, tempos=VARIABLE_GRID if stem == "Charlie" else CONSTANT_GRID)
    _mark_dyn(cfg, "Charlie")

    code, envelope = drive(VERB)

    assert code == int(ExitCode.OK), envelope
    assert envelope["data"]["summary"]["dyn_constant"] == []
    assert _dyn_constant(envelope) == []


def test_a_dyn_row_on_a_constant_grid_is_named_while_others_wait_and_the_exit_is_unchanged(five):
    cfg = five
    _visit(cfg, "Alpha")
    _visit(cfg, "Bravo", tempos=VARIABLE_GRID)
    _mark_dyn(cfg, "Alpha", "Charlie")

    code, envelope = drive(VERB)

    # Bravo's variable grid is unmarked: suspect, 27, and the warning rides with it.
    assert code == int(ExitCode.LIBRARY_PREREQUISITE), envelope
    assert [one["content_id"] for one in envelope["data"]["summary"]["dyn_constant"]] == [
        _content_id(cfg, "Alpha")]
    (warned,) = _dyn_constant(envelope)
    # Charlie is marked and not analysed, so it has no grid to name.
    assert "Charlie" not in warned["message"], warned


def test_only_an_analysed_dyn_row_whose_grid_reads_constant_is_named():
    rows = (
        dataclasses.replace(_row(dyn=True), content_id="named"),
        dataclasses.replace(_row(grid=rc.VARIABLE, dyn=True), content_id="variable"),
        dataclasses.replace(_row(grid=rc.MISSING, dyn=True), content_id="missing"),
        dataclasses.replace(_row(state=rc.NOT_ANALYSED, dyn=True), content_id="waiting"),
        dataclasses.replace(_row(), content_id="unmarked"),
    )
    found = rc.Check(scope=rc.Scope(kind=rc.SCOPE_ANALYZE, name="s", content_ids=()), rows=rows)
    assert [row.content_id for row in found.dyn_constant] == ["named"]
    assert found.summary()["dyn_constant"] == [{"content_id": "named", "title": "t"}]
    # THE VERDICT IS NOT MOVED by a constant dyn row alone.
    alone = rc.Check(scope=found.scope, rows=rows[:1])
    assert alone.verdict == rc.DONE
    assert check_cli.warnings_of(alone)[0]["code"] == check_cli.DYN_CONSTANT
