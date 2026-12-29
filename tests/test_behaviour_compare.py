"""Tests for ``scripts/behaviour_compare.py`` and the stage under ``tests/behaviour`` (U297).

A comparison that misses a changed byte certifies a behaviour change as none,
so each kind of difference is planted alone in a small capture, each refusal is
driven, and one test runs the real capture twice over every shipped scenario.
"""

from __future__ import annotations

import datetime
import importlib.util
import json
import os
import secrets
import sqlite3
import subprocess
import sys
import time
import uuid
from pathlib import Path

import pytest

from tests import behaviour
from tests.behaviour import conftest as stage_fixtures

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "behaviour_compare.py"

#: The script as the stage loaded it, so a refusal raised there is the class caught here.
compare = stage_fixtures.compare

#: The directory the temporary one sits in, so outside it wherever the checkout
#: is. Never created; the refusals only resolve it.
OUTSIDE = compare.temporary_directory().parent / "cratekit-outside-the-temporary-directory"

#: The two words a capture's process is known by: its id and when it started.
FIRST_PROCESS = ["3409", "1795265299.040"]
SECOND_PROCESS = ["3467", "1795265311.350"]


# Building a capture small enough to read


def _database(path: Path, rows: list[tuple[int, str]], *, tables: tuple[str, ...] = ("tracks",)):
    connection = sqlite3.connect(path)
    for table in tables:
        connection.execute(f"CREATE TABLE {table} (id INTEGER, title TEXT)")
    connection.executemany("INSERT INTO tracks VALUES (?, ?)", rows)
    connection.commit()
    connection.close()


def _world(root: Path, *, pid: str = FIRST_PROCESS[0]) -> Path:
    """One scenario's directory as a verb might leave it."""
    (root / "library" / "db").mkdir(parents=True)
    (root / "state" / "empty").mkdir(parents=True)
    (root / "library" / "routed.xml").write_text("<NODE Name='Low'/>\n", encoding="utf-8")
    (root / "library" / "audio.flac").write_bytes(b"fLaC\x00\xff\x00\x01tag=Deep House")
    (root / "state" / "lock.json").write_text(f'{{"pid": {pid}, "bytes": 8430}}', encoding="utf-8")
    _database(root / "library" / "db" / "master.db", [(1, "a track"), (2, "another track")])
    return root


def _commands(pid: str = FIRST_PROCESS[0]) -> list[dict]:
    return [
        {
            "argv": ["route", "--help"],
            "exit": 0,
            "stdout": "usage: crate route [-h]\n\nroute commands\n",
            "stderr": "",
        },
        {
            "argv": ["route", "inbox"],
            "exit": 0,
            "stdout": f"routed 3 tracks, held by process {pid}\n",
            "stderr": "",
        },
    ]


def _capture(
    folder: Path,
    *,
    root: Path | None = None,
    process: list[str] = FIRST_PROCESS,
    commands: list[dict] | None = None,
    change=None,
    name: str = "write/route",
) -> Path:
    """A finished capture of one scenario, written by the script's own recorder."""
    world = _world(folder / "world", pid=process[0])
    if change is not None:
        change(world)
    out = folder / "capture"
    compare.record_scenario(
        out, name, _commands(process[0]) if commands is None else commands, world, process
    )
    compare.write_manifest(
        out, root=root or Path("/tmp/a-root"), source="the working tree", checkout="", only=""
    )
    return out


def _pair(tmp_path: Path, before=None, **second) -> tuple[Path, Path]:
    """Two captures by two processes; ``before`` changes the first world, ``second`` the second."""
    first = _capture(tmp_path / "first", change=before)
    return first, _capture(tmp_path / "second", process=SECOND_PROCESS, **second)


def _compare(first: Path, second: Path, *extra: str) -> int:
    return compare.main(["behaviour_compare.py", "compare", str(first), str(second), *extra])


def _compared(capsys, first: Path, second: Path, *extra: str, code: int) -> str:
    assert _compare(first, second, *extra) == code
    return capsys.readouterr().out


def _differences(first: Path, second: Path) -> list[str]:
    found, _ = compare.compare_captures(first, second)
    return [line for line in found if not line.startswith("    ")]


# compare: equal, and each difference alone


def test_two_captures_of_one_world_are_equal_though_two_processes_took_them(tmp_path, capsys):
    """The process id is in a file and in a line of output, and it is each capture's own."""
    first, second = _pair(tmp_path)
    assert json.loads((first / "write/route/process.json").read_text()) == FIRST_PROCESS
    out = _compared(capsys, first, second, code=0)
    assert "1 scenarios, 2 commands, 8 files and 1 databases compared" in out
    assert out.rstrip().endswith("no difference")


def test_one_changed_byte_in_a_written_file_is_reported_with_its_offset(tmp_path, capsys):
    def flip(world: Path) -> None:
        path = world / "library" / "audio.flac"
        data = bytearray(path.read_bytes())
        data[7] ^= 0x01
        path.write_bytes(bytes(data))

    first, second = _pair(tmp_path, change=flip)
    out = _compared(capsys, first, second, code=1)
    assert (
        "write/route: file library/audio.flac: bytes differ, first at offset 7 "
        "(22 bytes and 22)" in out
    )
    assert out.rstrip().endswith("1 difference(s)")


def test_a_changed_text_file_shows_the_line_that_changed(tmp_path, capsys):
    def reword(world: Path) -> None:
        (world / "library" / "routed.xml").write_text("<NODE Name='Med'/>\n", encoding="utf-8")

    first, second = _pair(tmp_path, change=reword)
    out = _compared(capsys, first, second, code=1)
    assert "file library/routed.xml: bytes differ, first at offset 12" in out
    assert "    -<NODE Name='Low'/>" in out and "    +<NODE Name='Med'/>" in out


def test_one_changed_character_of_help_is_reported(tmp_path, capsys):
    commands = _commands(SECOND_PROCESS[0])
    commands[0]["stdout"] = commands[0]["stdout"].replace("route commands", "route command")
    first, second = _pair(tmp_path, commands=commands)
    out = _compared(capsys, first, second, code=1)
    assert "write/route: command 1, `crate route --help`: stdout differs" in out
    assert "    -route commands" in out and "    +route command" in out
    assert out.rstrip().endswith("1 difference(s)")


def test_a_missing_final_newline_is_a_difference_and_says_how_the_texts_end(tmp_path, capsys):
    commands = _commands(SECOND_PROCESS[0])
    commands[0]["stdout"] = commands[0]["stdout"].rstrip("\n")
    first, second = _pair(tmp_path, commands=commands)
    out = _compared(capsys, first, second, code=1)
    assert "stdout differs" in out and "second ends" in out


def test_one_changed_exit_code_is_reported(tmp_path, capsys):
    commands = _commands(SECOND_PROCESS[0])
    commands[1]["exit"] = 21
    first, second = _pair(tmp_path, commands=commands)
    out = _compared(capsys, first, second, code=1)
    assert "write/route: command 2, `crate route inbox`: exit code 0 became 21" in out


def test_a_changed_line_of_standard_error_is_reported(tmp_path):
    commands = _commands(SECOND_PROCESS[0])
    commands[1]["stderr"] = "warning: one track held\n"
    first, second = _pair(tmp_path, commands=commands)
    assert _differences(first, second) == [
        "write/route: command 2, `crate route inbox`: stderr differs"
    ]


def test_one_extra_file_is_reported_and_so_is_one_that_is_gone(tmp_path):
    def extra(world: Path) -> None:
        (world / "state" / "left-behind.tmp").write_text("x", encoding="utf-8")
        (world / "library" / "routed.xml").unlink()

    first, second = _pair(tmp_path, change=extra)
    assert _differences(first, second) == [
        "write/route: file library/routed.xml: only in the first capture",
        "write/route: file state/left-behind.tmp: only in the second capture",
    ]


def test_a_private_file_written_world_readable_is_reported(tmp_path, capsys):
    """The review's finding: 64 files went from 0600 to 0644 and nothing was said."""

    def private(mode: int):
        def change(world: Path) -> None:
            (world / "state" / "lock.json").chmod(mode)
            (world / "state" / "empty").chmod(0o700 if mode == 0o600 else 0o755)

        return change

    first, second = _pair(tmp_path, private(0o600), change=private(0o644))
    assert _differences(first, second) == [
        "write/route: file state/empty: mode 0700 became 0755",
        "write/route: file state/lock.json: mode 0600 became 0644",
    ]
    assert _compared(capsys, first, second, code=1).rstrip().endswith("2 difference(s)")
    again = _capture(tmp_path / "third", process=SECOND_PROCESS, change=private(0o600))
    assert _differences(first, again) == []


def test_an_empty_directory_a_verb_made_is_an_entry_of_its_own(tmp_path):
    first, second = _pair(tmp_path, change=lambda world: (world / "state" / "empty").rmdir())
    assert _differences(first, second) == [
        "write/route: file state/empty: only in the first capture"
    ]


def test_a_file_that_became_a_directory_and_a_link_that_moved_are_reported(tmp_path):
    def reshape(world: Path) -> None:
        (world / "state" / "lock.json").unlink()
        (world / "state" / "lock.json").mkdir()
        (world / "library" / "current").unlink()
        (world / "library" / "current").symlink_to("audio.flac")

    first, second = _pair(
        tmp_path,
        lambda world: (world / "library" / "current").symlink_to("routed.xml"),
        change=lambda world: ((world / "library" / "current").symlink_to("routed.xml"), reshape(world)),
    )
    assert _differences(first, second) == [
        "write/route: file library/current: the link to routed.xml now points to audio.flac",
        "write/route: file state/lock.json: a file became a directory",
    ]


def test_one_missing_row_in_the_dump_is_reported_with_the_row(tmp_path, capsys):
    def drop(world: Path) -> None:
        path = world / "library" / "db" / "master.db"
        path.unlink()
        _database(path, [(1, "a track")])

    first, second = _pair(tmp_path, change=drop)
    out = _compared(capsys, first, second, code=1)
    assert (
        "write/route: database library/db/master.db: table tracks: 1 row(s) only in the "
        "first capture" in out
    )
    assert '    {"id": 2, "title": "another track"}' in out
    assert out.rstrip().endswith("1 difference(s)")


def test_a_changed_cell_is_a_row_gone_and_a_row_come(tmp_path):
    def retitle(world: Path) -> None:
        connection = sqlite3.connect(world / "library" / "db" / "master.db")
        connection.execute("UPDATE tracks SET title = 'a trick' WHERE id = 1")
        connection.commit()
        connection.close()

    first, second = _pair(tmp_path, change=retitle)
    found, _ = compare.compare_captures(first, second)
    assert found == [
        "write/route: database library/db/master.db: table tracks: 1 row(s) only in the "
        "first capture",
        '    {"id": 1, "title": "a track"}',
        "write/route: database library/db/master.db: table tracks: 1 row(s) only in the "
        "second capture",
        '    {"id": 1, "title": "a trick"}',
    ]


def test_a_table_in_one_dump_only_is_reported(tmp_path):
    def more(world: Path) -> None:
        path = world / "library" / "db" / "master.db"
        path.unlink()
        _database(path, [(1, "a track"), (2, "another track")], tables=("tracks", "playlists"))

    first, second = _pair(tmp_path, change=more)
    assert _differences(first, second) == [
        "write/route: database library/db/master.db: schema: 1 declaration(s) only in the "
        "second capture",
        "write/route: database library/db/master.db: table playlists is only in the "
        "second capture",
    ]


def _rebuilt(statements: list[str]):
    """A change that builds the world's database again from these statements, same rows."""

    def change(world: Path) -> None:
        path = world / "library" / "db" / "master.db"
        path.unlink()
        connection = sqlite3.connect(path)
        for statement in statements:
            connection.execute(statement)
        connection.executemany(
            "INSERT INTO tracks VALUES (?, ?)", [(1, "a track"), (2, "another track")]
        )
        connection.commit()
        connection.close()

    return change


KEYED = "CREATE TABLE tracks (id INTEGER NOT NULL, title TEXT, PRIMARY KEY (id))"
INDEXED = "CREATE INDEX tracks_by_title ON tracks (title)"


@pytest.mark.parametrize(
    "base, changed, said",
    [
        # A primary key and a NOT NULL dropped: the same rows, another table.
        (
            [KEYED],
            ["CREATE TABLE tracks (id INTEGER, title TEXT)"],
            ["schema: 1 declaration(s) only in the first capture",
             "schema: 1 declaration(s) only in the second capture"],
        ),
        # An index dropped.
        ([KEYED, INDEXED], [KEYED], ["schema: 1 declaration(s) only in the first capture"]),
        # A view and a trigger added.
        (
            [KEYED],
            [KEYED, "CREATE VIEW titles AS SELECT title FROM tracks",
             "CREATE TRIGGER seen AFTER INSERT ON tracks BEGIN SELECT 1; END"],
            ["schema: 2 declaration(s) only in the second capture"],
        ),
        # A column added to a table: its rows read the same until one is written.
        (
            [KEYED],
            ["CREATE TABLE tracks (id INTEGER NOT NULL, title TEXT, PRIMARY KEY (id))",
             "CREATE TABLE empty (a INTEGER, b TEXT)"],
            ["schema: 1 declaration(s) only in the second capture",
             "table empty is only in the second capture"],
        ),
        ([KEYED], [KEYED, "PRAGMA user_version = 3"], ["user_version 0 became 3"]),
        ([KEYED], [KEYED, "PRAGMA application_id = 7"], ["application_id 0 became 7"]),
        ([KEYED], ["PRAGMA journal_mode = WAL", KEYED], ["journal_mode 'delete' became 'wal'"]),
    ],
)
def test_a_database_that_holds_the_same_rows_another_way_is_reported(
    tmp_path, base, changed, said
):
    """The review's finding: a dropped key, constraint and index compared as no difference."""
    first, second = _pair(tmp_path, _rebuilt(base), change=_rebuilt(changed))
    assert _differences(first, second) == [
        f"write/route: database library/db/master.db: {line}" for line in said
    ]
    assert _differences(first, _capture(tmp_path / "third", change=_rebuilt(base))) == []


TABLE = (
    'CREATE TABLE "t" (\n\t"ID" VARCHAR(255) NOT NULL, \n\t"Name" VARCHAR(255) DEFAULT \'a, b\','
    ' \n\tPRIMARY KEY ("ID"), \n\tFOREIGN KEY("Name") REFERENCES "u" ("ID", "Other"),'
    ' \n\tFOREIGN KEY("ID") REFERENCES "v" ("ID")\n)'
)


def test_a_tables_constraints_are_read_in_one_order_and_its_columns_as_written():
    """The suite's own database builder writes its foreign keys in an order that changes."""
    other = TABLE.replace(
        'FOREIGN KEY("Name") REFERENCES "u" ("ID", "Other"), \n\tFOREIGN KEY("ID") REFERENCES "v" ("ID")',
        'FOREIGN KEY("ID") REFERENCES "v" ("ID"), \n\tFOREIGN KEY("Name") REFERENCES "u" ("ID", "Other")',
    )
    assert other != TABLE
    canonical = compare.canonical_declaration("table", TABLE)
    assert canonical == compare.canonical_declaration("table", other)
    assert canonical == (
        'CREATE TABLE "t" (\n\t"ID" VARCHAR(255) NOT NULL, \n\t"Name" VARCHAR(255) DEFAULT \'a, b\','
        ' FOREIGN KEY("ID") REFERENCES "v" ("ID"), FOREIGN KEY("Name") REFERENCES "u" ("ID", "Other"),'
        ' PRIMARY KEY ("ID"))'
    )


@pytest.mark.parametrize(
    "changed",
    [
        # A constraint dropped, a column's constraint dropped, the columns in another order.
        TABLE.replace(' \n\tPRIMARY KEY ("ID"),', ""),
        TABLE.replace(" NOT NULL", ""),
        TABLE.replace(
            '"ID" VARCHAR(255) NOT NULL, \n\t"Name" VARCHAR(255) DEFAULT \'a, b\'',
            '"Name" VARCHAR(255) DEFAULT \'a, b\', \n\t"ID" VARCHAR(255) NOT NULL',
        ),
        TABLE.replace('REFERENCES "v" ("ID")', 'REFERENCES "w" ("ID")'),
    ],
)
def test_one_order_for_the_constraints_hides_nothing_else(changed):
    assert changed != TABLE
    assert compare.canonical_declaration("table", changed) != compare.canonical_declaration(
        "table", TABLE
    )


NAMED_LIKE = "CREATE TABLE t (a INTEGER, checksum TEXT, unique_key TEXT, PRIMARY KEY (a), UNIQUE (a))"


def test_a_column_named_like_a_constraint_is_a_column_and_keeps_its_place():
    """``checksum`` and ``unique_key`` are columns, so swapping two is a difference."""
    swapped = NAMED_LIKE.replace("checksum TEXT, unique_key TEXT", "unique_key TEXT, checksum TEXT")
    canonical = compare.canonical_declaration("table", NAMED_LIKE)
    assert canonical != compare.canonical_declaration("table", swapped)
    assert canonical == "CREATE TABLE t (a INTEGER, checksum TEXT, unique_key TEXT, PRIMARY KEY (a), UNIQUE (a))"
    reordered = NAMED_LIKE.replace("PRIMARY KEY (a), UNIQUE (a)", "UNIQUE (a), PRIMARY KEY (a)")
    assert compare.canonical_declaration("table", reordered) == canonical


@pytest.mark.parametrize(
    "item, constraint",
    [
        (' \n\tPRIMARY KEY ("ID")', True),
        ("primary  key(a)", True),
        ("CONSTRAINT fk FOREIGN KEY (a) REFERENCES u (a)", True),
        ("FOREIGN KEY(a) REFERENCES u (a)", True),
        ("UNIQUE (a, b)", True),
        ("check (a > 0)", True),
        ("checksum TEXT", False),
        ("unique_key TEXT UNIQUE", False),
        ("constraint_name TEXT", False),
        ("primary_key INTEGER PRIMARY KEY", False),
        ('"check" TEXT', False),
    ],
)
def test_a_constraint_is_told_from_a_column_by_what_follows_its_keyword(item, constraint):
    assert bool(compare.TABLE_CONSTRAINT.match(item)) is constraint


def test_a_declaration_is_split_at_its_own_commas_only():
    sql = "CREATE TABLE \"t,x\" (a TEXT DEFAULT 'p, q', b NUMERIC(10, 2), [c,d] TEXT, CHECK (a IN ('x', 'y'))) STRICT"
    head, items, tail = compare.split_declaration(sql)
    assert head == 'CREATE TABLE "t,x" ('
    assert items == [
        "a TEXT DEFAULT 'p, q'", " b NUMERIC(10, 2)", " [c,d] TEXT", " CHECK (a IN ('x', 'y'))"
    ]
    assert tail == ") STRICT"
    assert compare.split_declaration("CREATE TABLE t") is None
    assert compare.split_declaration("CREATE TABLE t (a, b") is None


@pytest.mark.parametrize(
    "kind, sql",
    [
        ("index", "CREATE INDEX i ON t (a, b)"),
        ("table", None),
        ("table", "CREATE TABLE t (a INTEGER, PRIMARY KEY (a))"),
        ("table", "CREATE TABLE t (a INTEGER, CHECK (a > 0), UNIQUE (a"),
        ("table", "CREATE VIRTUAL TABLE t USING fts5"),
    ],
)
def test_a_declaration_that_is_no_table_or_has_one_constraint_or_none_is_left_as_written(
    kind, sql
):
    assert compare.canonical_declaration(kind, sql) == sql


def _broken(junk: bytes):
    def change(world: Path) -> None:
        (world / "library" / "db" / "master.db").write_bytes(compare.SQLITE_HEADER + junk)

    return change


def test_a_database_neither_capture_can_dump_is_compared_by_its_bytes(tmp_path, capsys):
    """The review's finding: two unreadable databases with one error text compared clean."""
    first, same = _pair(tmp_path, _broken(b"not pages at all"), change=_broken(b"not pages at all"))
    other = _capture(tmp_path / "third", process=SECOND_PROCESS, change=_broken(b"other bytes here"))
    dump = json.loads((first / "write/route/databases.json").read_text())
    assert "unreadable" in dump["library/db/master.db"]
    assert _differences(first, same) == []
    [found] = _differences(first, other)
    assert found.startswith(
        "write/route: file library/db/master.db: the database could not be dumped ("
    )
    assert found.endswith("and its bytes differ (32 bytes and 32)")
    # One side readable and the other not: the bytes differ, and that is said.
    readable = _capture(tmp_path / "fourth", process=SECOND_PROCESS)
    [found] = _differences(first, readable)
    assert "could not be dumped" in found and "its bytes differ" in found
    assert _compared(capsys, first, other, code=1).rstrip().endswith("1 difference(s)")


def test_a_database_is_compared_by_its_rows_and_not_by_its_bytes(tmp_path):
    """The same rows written in the other order: other bytes, the same dump, no difference."""

    def reorder(world: Path) -> None:
        path = world / "library" / "db" / "master.db"
        path.unlink()
        _database(path, [(2, "another track"), (1, "a track")])

    first, second = _pair(tmp_path, change=reorder)
    listed = [json.loads((one / "write/route/files.json").read_text()) for one in (first, second)]
    assert listed[0]["library/db/master.db"]["kind"] == "database"
    assert listed[0]["library/db/master.db"]["sha256"] != listed[1]["library/db/master.db"]["sha256"]
    assert _differences(first, second) == []


def test_the_dump_reads_rows_still_in_the_wal_and_a_sidecars_bytes_are_not_compared(tmp_path):
    """A connection left open keeps its rows in the WAL, which is salted at random."""
    kept = []

    def leave_open(world: Path) -> None:
        connection = sqlite3.connect(world / "library" / "db" / "master.db")
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("INSERT INTO tracks VALUES (3, 'in the wal')")
        connection.commit()
        kept.append(connection)

    first, second = _pair(tmp_path, leave_open, change=leave_open)
    listing = json.loads((first / "write/route/files.json").read_text())
    assert listing["library/db/master.db-wal"]["kind"] == "database sidecar"
    assert listing["library/db/master.db-shm"]["kind"] == "database sidecar"
    dump = json.loads((first / "write/route/databases.json").read_text())
    assert '{"id": 3, "title": "in the wal"}' in dump["library/db/master.db"]["tables"]["tracks"]
    assert (first / "write/route/tree/library/db/master.db-wal").read_bytes() != (
        second / "write/route/tree/library/db/master.db-wal"
    ).read_bytes()
    assert _differences(first, second) == []
    for connection in kept:
        connection.close()


def test_a_file_that_only_ends_like_a_sidecar_is_compared_as_a_file(tmp_path):
    """Beside nothing, and beside a file that is not a database: its bytes are compared."""

    def stray(text: str):
        def change(world: Path) -> None:
            (world / "state" / "notes-wal").write_text("x", encoding="utf-8")
            (world / "state" / "plain").write_text("not a database", encoding="utf-8")
            (world / "state" / "plain-wal").write_text(text, encoding="utf-8")

        return change

    first, second = _pair(tmp_path, stray("one"), change=stray("two"))
    listing = json.loads((first / "write/route/files.json").read_text())
    assert listing["state/notes-wal"]["kind"] == "file"
    assert listing["state/plain-wal"]["kind"] == "file"
    [found] = _differences(first, second)
    assert found.startswith("write/route: file state/plain-wal: bytes differ")


def test_a_scenario_in_one_capture_only_is_reported(tmp_path):
    first, second = _pair(tmp_path, name="write/other")
    assert _differences(first, second) == [
        "write/other: the scenario is only in the second capture",
        "write/route: the scenario is only in the first capture",
    ]


def test_one_command_more_is_reported_once_and_the_rest_are_still_compared(tmp_path):
    """A new verb's help in the middle must not turn every later command into noise."""
    commands = _commands(SECOND_PROCESS[0])
    commands.insert(
        1, {"argv": ["route", "new", "--help"], "exit": 0, "stdout": "usage\n", "stderr": ""}
    )
    commands[2]["exit"] = 3
    first, second = _pair(tmp_path, commands=commands)
    assert _differences(first, second) == [
        "write/route: command 2, `crate route new --help`: only in the second capture",
        "write/route: command 2, `crate route inbox`: exit code 0 became 3",
    ]


def test_a_long_difference_is_cut_unless_asked_for_whole(tmp_path, capsys):
    commands = _commands(SECOND_PROCESS[0])
    commands[0]["stdout"] = "".join(f"line {n}\n" for n in range(200))
    first, second = _pair(tmp_path, commands=commands)
    cut = _compared(capsys, first, second, code=1)
    assert "more lines" in cut and "+line 199" not in cut
    assert "+line 199" in _compared(capsys, first, second, "--full", code=1)


# The one declared equivalence: a capture's own words

WORDS = [("3409", "3467"), ("1795265299.040", "1795265311.350")]


@pytest.mark.parametrize(
    "first, second, same",
    [
        ("pid 3409", "pid 3467", True),
        ("pid 3409 started 1795265299.040", "pid 3467 started 1795265311.350", True),
        # A number that merely equals the first capture's process id is the same in both.
        ("3409 bytes, pid 3409", "3409 bytes, pid 3467", True),
        # The same number changed anywhere else is a difference.
        ("8430 bytes, pid 3409", "8431 bytes, pid 3467", False),
        # The second capture's word where the first held none is a difference.
        ("pid none", "pid 3467", False),
        # A word of one kind where the other kind stood is a difference.
        ("started 1795265299.040", "started 3467", False),
        ("pid 3409\n", "pid 3467", False),
        ("", "", True),
        # The review's finding: a word inside a longer token is that token.
        ("wrote 134091 bytes", "wrote 134671 bytes", False),
        ("sha 9f3409c", "sha 9f3467c", False),
        ("lock_3409", "lock_3467", False),
        # Each end alone: only what precedes it, then only what follows it.
        ("pid 13409", "pid 13467", False),
        ("pid 34091", "pid 34671", False),
        ("pid x3409", "pid x3467", False),
        ("pid 3409x", "pid 3467x", False),
        # Whole, against punctuation, a path or the end of a sentence, it is the word.
        ("process 3409.", "process 3467.", True),
        ("/proc/3409/stat", "/proc/3467/stat", True),
        ('{"pid": 3409, "started": "1795265299.040"}', '{"pid": 3467, "started": "1795265311.350"}', True),
        ("3409", "3467", True),
    ],
)
def test_two_texts_are_the_same_only_where_each_holds_its_own_word(first, second, same):
    assert compare.same_but_for(first, second, WORDS) is same


def test_a_word_that_stands_for_two_things_keeps_both_counterparts():
    """A process id that is also some file's inode, in the first capture only."""
    words = [("3409", "3467"), ("3409", "650001")]
    assert compare.same_but_for("pid 3409, inode 3409", "pid 3467, inode 650001", words) is True
    assert compare.same_but_for("pid 3409", "pid 3468", words) is False


def test_with_no_words_only_equal_texts_are_the_same():
    assert compare.same_but_for("pid 3409", "pid 3409", []) is True
    assert compare.same_but_for("pid 3409", "pid 3467", []) is False
    assert compare.same_but_for("pid 3409", "pid 3467", [("3409", "3409")]) is False


def test_a_files_inode_written_into_a_row_is_read_past_by_path(tmp_path):
    """rekordbox loads a row by its file's inode, which is whatever the disk handed out."""

    def record_inode(world: Path) -> None:
        inode = (world / "library" / "audio.flac").stat().st_ino
        other = (world / "library" / "routed.xml").stat().st_ino
        connection = sqlite3.connect(world / "library" / "db" / "master.db")
        connection.execute("INSERT INTO tracks VALUES (?, 'the landed file')", (inode,))
        connection.commit()
        connection.close()
        (world / "state" / "inode.txt").write_text(f"{inode} and not {other}", encoding="utf-8")

    first, second = _pair(tmp_path, record_inode, change=record_inode)
    one = (tmp_path / "first/world/library/audio.flac").stat().st_ino
    two = (tmp_path / "second/world/library/audio.flac").stat().st_ino
    assert one != two, "the two worlds were handed one inode, so this proves nothing"
    assert _differences(first, second) == []


def test_another_files_inode_in_that_row_is_a_difference(tmp_path):
    def record(name: str):
        def change(world: Path) -> None:
            inode = (world / "library" / name).stat().st_ino
            (world / "state" / "inode.txt").write_text(f"row file {inode}", encoding="utf-8")

        return change

    first, second = _pair(tmp_path, record("audio.flac"), change=record("routed.xml"))
    [found] = _differences(first, second)
    assert found.startswith("write/route: file state/inode.txt: bytes differ, first at offset ")


#: A holder's two words, before and after the container's process ids wrapped (R-2816).
WRAPPED_FIRST = ["24450", "1795265299.040"]
WRAPPED_SECOND = ["527", "1795265311.350"]


def _rehearsed(process: list[str], off: int = 0):
    """A world whose rehearsal record counts the bytes of a state holding the holder's words."""

    def change(world: Path) -> None:
        sessions = world / "state" / "sessions"
        sessions.mkdir()
        (sessions / "resort.json").write_text(
            json.dumps({"detail": {"holder": {"pid": int(process[0]), "started": process[1]}}}),
            encoding="utf-8",
        )
        state = sum(one.stat().st_size for one in (world / "state").rglob("*") if one.is_file())
        record = {"database bytes": 1000, "library state bytes": state + off}
        record["total bytes"] = 1000 + state + off
        (world / "state" / "rehearsal.json").write_text(json.dumps(record, indent=2), encoding="utf-8")

    return change


def _wrapped_pair(tmp_path: Path, off: int = 0) -> tuple[Path, Path]:
    first = _capture(tmp_path / "first", process=WRAPPED_FIRST, change=_rehearsed(WRAPPED_FIRST))
    second = _capture(
        tmp_path / "second", process=WRAPPED_SECOND, change=_rehearsed(WRAPPED_SECOND, off)
    )
    return first, second


def test_a_rehearsal_record_counting_a_holders_wrapped_pid_compares_equal(tmp_path):
    """The holder's pid of five digits against three moves both byte counts, and only that (U1173)."""
    first, second = _wrapped_pair(tmp_path)
    one = (first / "write/route" / compare.TREE / "state/rehearsal.json").read_text()
    two = (second / "write/route" / compare.TREE / "state/rehearsal.json").read_text()
    assert one != two and not compare.same_but_for(one, two, PROCESS_PAIRS)
    assert _differences(first, second) == []


def test_a_byte_count_off_by_one_more_than_the_pid_moves_it_is_a_difference(tmp_path):
    first, second = _wrapped_pair(tmp_path, off=-1)
    [found] = _differences(first, second)
    assert found.startswith("write/route: file state/rehearsal.json: bytes differ")


def _counted_elsewhere(process: list[str], off: int = 0):
    """The counts a rehearsal derives, as a command prints them and a job's row holds them."""
    counted = 374580 + (len(process[0]) - len(WRAPPED_FIRST[0])) + off
    printed = json.dumps({"rehearsal": {"library state bytes": counted, "pid": int(process[0])}})

    def change(world: Path) -> None:
        connection = sqlite3.connect(world / "library" / "db" / "master.db")
        connection.execute("INSERT INTO tracks VALUES (3, ?)", (printed,))
        connection.commit()
        connection.close()

    commands = [{"argv": ["route", "resort", "--rehearse"], "exit": 0, "stdout": printed + "\n", "stderr": ""}]
    return change, commands


@pytest.mark.parametrize(("off", "found"), [(0, []), (-1, ["stdout", "tracks: 1 row(s) only in the first", "tracks: 1 row(s) only in the second"])])
def test_a_byte_count_a_command_prints_and_a_row_holds_moves_only_by_the_pid(tmp_path, off, found):
    """The resort's printed rehearsal and the job's state carry the same counts as its record."""
    change, commands = _counted_elsewhere(WRAPPED_FIRST)
    first = _capture(tmp_path / "first", process=WRAPPED_FIRST, change=change, commands=commands)
    change, commands = _counted_elsewhere(WRAPPED_SECOND, off)
    second = _capture(tmp_path / "second", process=WRAPPED_SECOND, change=change, commands=commands)
    differences = _differences(first, second)
    assert len(differences) == len(found)
    for line, where in zip(differences, found):
        assert line.startswith("write/route: ") and where in line


#: The holder's two words paired, the pid five digits against three.
PROCESS_PAIRS = [("24450", "527"), ("1795265299.040", "1795265311.350")]


@pytest.mark.parametrize(
    ("first", "second", "process", "same"),
    [
        # Moved by the pid's length change, once and twice.
        ('{"total bytes": 374580}', '{"total bytes": 374578}', PROCESS_PAIRS, True),
        ('{"total bytes": 374580}', '{"total bytes": 374576}', PROCESS_PAIRS, True),
        # Off by one more, or the wrong way.
        ('{"total bytes": 374580}', '{"total bytes": 374577}', PROCESS_PAIRS, False),
        ('{"total bytes": 374580}', '{"total bytes": 374582}', PROCESS_PAIRS, False),
        # No word changed length, so no count may move.
        ('{"total bytes": 374580}', '{"total bytes": 374578}', [("3409", "3467")], False),
        # A number not under a key ending in bytes is read by the words alone.
        ('{"total": 374580}', '{"total": 374578}', PROCESS_PAIRS, False),
        ('{"tracks": 374580}', '{"tracks": 374578}', PROCESS_PAIRS, False),
        # The key must be the same, and every other character agree.
        ('{"total bytes": 374580}', '{"state bytes": 374578}', PROCESS_PAIRS, False),
        ('{"total bytes": 374580, "x": 1}', '{"total bytes": 374578, "x": 2}', PROCESS_PAIRS, False),
        # One file holding a count the other lacks.
        ('{"a bytes": 5, "b bytes": 6}', '{"a bytes": 5}', PROCESS_PAIRS, False),
        # A count beside the words themselves: both read past.
        ('{"pid": 24450, "total bytes": 90}', '{"pid": 527, "total bytes": 88}', PROCESS_PAIRS, True),
        # The words held four times at most: a pid growing a digit moves a count by 4, not 5.
        ('{"total bytes": 900000}', '{"total bytes": 890000}', PROCESS_PAIRS, False),
        ('{"bytes": 5000}', '{"bytes": 5004}', [("1910", "10002")], True),
        ('{"bytes": 5000}', '{"bytes": 5005}', [("1910", "10002")], False),
        ('{"bytes": 5000}', '{"bytes": 5037}', [("1910", "10002")], False),
        ('{"total bytes": 374580}', '{"total bytes": 374572}', PROCESS_PAIRS, True),
        ('{"total bytes": 374580}', '{"total bytes": 374570}', PROCESS_PAIRS, False),
    ],
)
def test_a_byte_count_moves_only_by_the_process_words_lengths(first, second, process, same):
    assert compare.same_but_for_counts(first, second, PROCESS_PAIRS, process) is same


def test_lengths_that_change_both_ways_explain_what_their_sums_make():
    assert compare.explained_by_lengths(0, []) is True
    assert compare.explained_by_lengths(-3, [("24450", "527"), ("1.5", "1.25")]) is True
    assert compare.explained_by_lengths(1, [("24450", "527"), ("1.5", "1.25")]) is True
    assert compare.explained_by_lengths(1, [("24450", "527")]) is False
    assert compare.explained_by_lengths(-2, []) is False


# compare: what it will not read


def test_captures_taken_under_two_roots_are_refused(tmp_path, capsys):
    first, second = _pair(tmp_path, root=Path("/tmp/another-root"))
    assert _compare(first, second) == 2
    assert "taken under different roots" in capsys.readouterr().err


def test_a_directory_with_no_manifest_is_not_a_capture(tmp_path, capsys):
    first = _capture(tmp_path / "first")
    unfinished = _capture(tmp_path / "second")
    (unfinished / compare.MANIFEST).unlink()
    assert _compare(first, unfinished) == 2
    assert "holds no manifest, so it is not a finished capture" in capsys.readouterr().err
    assert _compare(unfinished, first) == 2


@pytest.mark.parametrize(
    "manifest, why",
    [
        ({"format": 99, "scenarios": [], "root": "/tmp/a-root"}, "is not a capture this script"),
        ({"format": 1, "root": "/tmp/a-root"}, "names no scenarios or no root"),
        ({"format": 1, "scenarios": []}, "names no scenarios or no root"),
        ([1], "is not a capture this script"),
    ],
)
def test_a_manifest_of_another_form_is_refused(tmp_path, capsys, manifest, why):
    first = _capture(tmp_path / "first")
    other = _capture(tmp_path / "second")
    (other / compare.MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")
    assert _compare(first, other) == 2
    assert why in capsys.readouterr().err


def test_two_scenarios_of_one_name_are_refused_rather_than_merged(tmp_path):
    out = _capture(tmp_path / "first")
    with pytest.raises(compare.Refusal, match="two scenarios share a name"):
        compare.record_scenario(out, "write/route", [], tmp_path / "first" / "world", [])


@pytest.mark.parametrize(
    "key, value, said, unsaid",
    [
        ("only", "help", ["the second capture is partial, taken with --only help"],
         ["first capture is partial"]),
        ("python", "3.99.0", ["taken with Python", "3.99.0"], []),
    ],
    ids=["partial", "another-python"],
)
def test_a_capture_partial_or_taken_with_another_python_says_so(tmp_path, key, value, said, unsaid):
    first, second = _pair(tmp_path)
    manifest = json.loads((second / compare.MANIFEST).read_text())
    manifest[key] = value
    (second / compare.MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")
    _, summary = compare.compare_captures(first, second)
    assert all(line in summary for line in said)
    assert not any(line in summary for line in unsaid)


# capture: what it refuses before anything runs


@pytest.fixture
def no_run(monkeypatch):
    def refused(*args, **kwargs):
        raise AssertionError(f"the capture started a process: {args}")

    monkeypatch.setattr(compare.subprocess, "run", refused)


def _capture_main(*argv: str) -> int:
    return compare.main(["behaviour_compare.py", "capture", *argv])


def _checkout(tmp_path: Path, *scenario_files: str) -> Path:
    """A checkout with these scenario files and an empty source, for a run that is faked."""
    root = tmp_path / "checkout"
    (root / "src").mkdir(parents=True, exist_ok=True)
    (root / "tests" / "behaviour").mkdir(parents=True, exist_ok=True)
    for name in ("conftest.py", "__init__.py", *scenario_files):
        (root / "tests" / "behaviour" / name).write_text("", encoding="utf-8")
    return root


def _capture_in(checkout: Path, *argv: str) -> int:
    return compare.main(["behaviour_compare.py", "--repo-root", str(checkout), "capture", *argv])


def test_a_root_outside_the_temporary_directory_is_refused_before_anything_runs(
    tmp_path, capsys, no_run
):
    """The one thing between a capture and somebody's library is where its root is."""
    outside = OUTSIDE / "root"
    assert _capture_main("--out", str(tmp_path / "out"), "--root", str(outside)) == 2
    err = capsys.readouterr().err
    assert "the capture root is" in err and "not inside the temporary directory" in err
    assert not outside.exists() and not (tmp_path / "out").exists()


def test_the_temporary_directory_itself_is_no_root(tmp_path, capsys, no_run):
    whole = compare.temporary_directory()
    assert _capture_main("--out", str(tmp_path / "out"), "--root", str(whole)) == 2
    assert "not inside the temporary directory" in capsys.readouterr().err


def test_a_link_inside_the_temporary_directory_that_leads_out_of_it_is_refused(tmp_path):
    link = tmp_path / "looks-temporary"
    link.symlink_to(compare.temporary_directory().parent)
    with pytest.raises(compare.Refusal, match="not inside the temporary directory"):
        compare.refuse_outside_temporary(link / OUTSIDE.name, "the capture root")
    compare.refuse_outside_temporary(tmp_path / "plain", "the capture root")


@pytest.mark.parametrize("where", ["", "-source/out", "/out"])
def test_an_out_directory_the_run_would_empty_is_refused(tmp_path, capsys, no_run, where):
    root = tmp_path / "root"
    out = Path(str(root) + where)
    assert _capture_main("--out", str(out), "--root", str(root)) == 2
    assert "is inside the capture's own root" in capsys.readouterr().err


def test_an_out_directory_that_already_holds_something_is_refused(tmp_path, capsys, no_run):
    out = tmp_path / "out"
    out.mkdir()
    (out / "earlier").write_text("x", encoding="utf-8")
    assert _capture_main("--out", str(out), "--root", str(tmp_path / "root")) == 2
    assert "is not empty" in capsys.readouterr().err
    assert (out / "earlier").read_text(encoding="utf-8") == "x"


def test_a_root_a_running_capture_holds_is_refused_and_a_dead_ones_is_taken(tmp_path):
    root = tmp_path / "root"
    holder = root.with_name("root-holder")
    holder.write_text(f"{os.getppid()}\n", encoding="utf-8")
    with pytest.raises(compare.Refusal, match=f"still running, process {os.getppid()}"):
        compare.take_root(root)
    assert holder.read_text(encoding="utf-8") == f"{os.getppid()}\n"

    gone = subprocess.Popen([sys.executable, "-c", "pass"])
    gone.wait()
    holder.write_text(f"{gone.pid}\n", encoding="utf-8")
    assert compare.take_root(root) == holder
    assert holder.read_text(encoding="utf-8") == f"{os.getpid()}\n"


def test_a_root_that_holds_somebodys_files_is_refused_and_left_alone(tmp_path, capsys, no_run):
    """The review's finding: a directory named as the root was emptied without a word."""
    root = tmp_path / "somebodys"
    root.mkdir()
    (root / "notes.txt").write_text("kept", encoding="utf-8")
    assert _capture_main("--out", str(tmp_path / "out"), "--root", str(root)) == 2
    assert "holds files no capture left there" in capsys.readouterr().err
    assert (root / "notes.txt").read_text(encoding="utf-8") == "kept"
    assert not root.with_name("somebodys-holder").exists()


def test_a_root_a_capture_left_is_taken_again(tmp_path):
    """A capture's own mark, or the holder of a capture that died, says whose it is."""
    marked = tmp_path / "marked"
    marked.mkdir()
    (marked / "leftover").write_text("x", encoding="utf-8")
    (marked / compare.LEFT_BY_A_CAPTURE).write_text("", encoding="utf-8")
    assert compare.take_root(marked).name == "marked-holder"

    died = tmp_path / "died"
    died.mkdir()
    (died / "leftover").write_text("x", encoding="utf-8")
    gone = subprocess.Popen([sys.executable, "-c", "pass"])
    gone.wait()
    died.with_name("died-holder").write_text(f"{gone.pid}\n", encoding="utf-8")
    assert compare.take_root(died).read_text(encoding="utf-8") == f"{os.getpid()}\n"

    empty = tmp_path / "empty"
    empty.mkdir()
    assert compare.take_root(empty).name == "empty-holder"


def test_a_file_that_is_only_named_like_a_holder_vouches_for_nothing(tmp_path):
    """The review's finding: any file of that name made a directory a capture's to empty."""
    root = tmp_path / "theirs"
    root.mkdir()
    (root / "notes.txt").write_text("kept", encoding="utf-8")
    root.with_name("theirs-holder").write_text("somebody's own file", encoding="utf-8")
    with pytest.raises(compare.Refusal, match="holds files no capture left there"):
        compare.take_root(root)
    assert (root / "notes.txt").read_text(encoding="utf-8") == "kept"
    assert root.with_name("theirs-holder").read_text(encoding="utf-8") == "somebody's own file"


def test_the_directory_beside_the_root_is_not_emptied_either(tmp_path, capsys, no_run):
    """The review's finding, one directory over: the source's place held somebody's files."""
    root = tmp_path / "root"
    beside = compare.source_directory(root)
    beside.mkdir()
    (beside / "theirs.txt").write_text("kept", encoding="utf-8")
    assert _capture_main("--out", str(tmp_path / "out"), "--root", str(root)) == 2
    assert f"{beside} holds files no capture left there" in capsys.readouterr().err
    assert (beside / "theirs.txt").read_text(encoding="utf-8") == "kept"


def test_the_source_a_capture_places_is_marked_as_its_own(checkout, tmp_path):
    target = tmp_path / "placed"
    compare.place_source(checkout, None, target)
    assert compare.left_by_a_capture(target, tmp_path / "no-holder")
    compare.place_source(checkout, "HEAD", target)
    assert (target / compare.LEFT_BY_A_CAPTURE).is_file()


def _failed(command, **_):
    return subprocess.CompletedProcess(command, 1, "1 failed", "")


def _hung(command, *, timeout, **_):
    raise subprocess.TimeoutExpired(command, timeout)


@pytest.mark.parametrize("ending", [_failed, _hung], ids=["failed", "stopped-at-its-timeout"])
def test_a_run_that_failed_or_hung_marks_the_root_it_leaves_for_the_next_capture(
    tmp_path, monkeypatch, capsys, ending
):
    """The review's finding on the refusal: it fired on a root a capture itself left."""
    root = tmp_path / "root"

    def run(command, **kwargs):
        (root / "test_a_scenario0").mkdir(parents=True)
        return ending(command, **kwargs)

    monkeypatch.setattr(compare.subprocess, "run", run)
    assert _capture_main("--out", str(tmp_path / "out"), "--root", str(root)) == 1
    assert (root / compare.LEFT_BY_A_CAPTURE).is_file()
    assert f"is left under {root} for reading" in capsys.readouterr().out
    assert compare.take_root(root).name == "root-holder"


def test_a_kept_capture_leaves_a_root_and_a_source_the_next_capture_may_take(
    tmp_path, monkeypatch
):
    out = tmp_path / "out"
    root = tmp_path / "root"
    checkout = _checkout(tmp_path, "write.py")
    passing = _passing_run(out, tmp_path, ["write/route"])

    def run(command, **kwargs):
        if command[0] != "git":
            (root / "test_a_scenario0").mkdir(parents=True)
        return passing(command, **kwargs)

    monkeypatch.setattr(compare.subprocess, "run", run)
    assert _capture_in(checkout, "--out", str(out), "--root", str(root), "--keep") == 0
    assert (root / "test_a_scenario0").is_dir() and compare.source_directory(root).is_dir()
    holder = compare.take_root(root)
    assert holder.name == "root-holder"


def test_a_holder_that_names_no_process_is_taken_over(tmp_path):
    root = tmp_path / "root"
    root.with_name("root-holder").write_text("not a pid", encoding="utf-8")
    assert compare.take_root(root).read_text(encoding="utf-8") == f"{os.getpid()}\n"


@pytest.mark.parametrize(
    "exit_code, stdout", [(1, "a scenario failed"), (0, "")], ids=["run-failed", "run-passed"]
)
def test_a_run_that_records_nothing_is_no_capture_and_releases_its_root(
    tmp_path, monkeypatch, capsys, exit_code, stdout
):
    """No manifest, and the next capture may start."""
    monkeypatch.setattr(
        compare.subprocess,
        "run",
        lambda command, **_: subprocess.CompletedProcess(command, exit_code, stdout, ""),
    )
    root = tmp_path / "root"
    out = tmp_path / "out"
    assert _capture_main("--out", str(out), "--root", str(root)) == 1
    said = capsys.readouterr().out
    assert f"exited {exit_code} with 0 scenarios recorded" in said and stdout in said
    assert not (out / compare.MANIFEST).exists()
    assert not root.with_name("root-holder").exists()
    assert not compare.source_directory(root).exists()


def test_a_run_that_failed_after_recording_a_scenario_is_not_a_capture(
    tmp_path, monkeypatch, capsys
):
    """One scenario recorded, the next failed: what is there must not read as finished."""
    out = tmp_path / "out"

    def half(command, **_):
        compare.record_scenario(out, "write/route", _commands(), _world(tmp_path / "w"), [])
        return subprocess.CompletedProcess(command, 1, "1 failed, 1 passed", "")

    monkeypatch.setattr(compare.subprocess, "run", half)
    assert _capture_main("--out", str(out), "--root", str(tmp_path / "root")) == 1
    assert "exited 1 with 1 scenarios recorded" in capsys.readouterr().out
    assert not (out / compare.MANIFEST).exists()
    assert _compare(out, out) == 2


def _passing_run(out: Path, tmp_path: Path, expected):
    """A scenario run that exits 0, records one scenario and lists ``expected``."""

    def run(command, **_):
        if command[0] == "git":  # the manifest's reading of the checkout's commit
            return subprocess.CompletedProcess(command, 0, b"", b"")
        compare.record_scenario(out, "write/route", _commands(), _world(tmp_path / "w"), [])
        if expected is not None:
            compare.write_json(out / compare.EXPECTED, expected)
        return subprocess.CompletedProcess(command, 0, "1 passed, 1 skipped", "")

    return run


def _capture_passing(monkeypatch, tmp_path: Path, expected, *files: str, extra=()) -> int:
    out = tmp_path / "out"
    monkeypatch.setattr(compare.subprocess, "run", _passing_run(out, tmp_path, expected))
    argv = ("--out", str(out), "--root", str(tmp_path / "root"), *extra)
    return _capture_in(_checkout(tmp_path, *files), *argv)


@pytest.mark.parametrize(
    "expected, files, said",
    [
        (["write/route", "write/skipped"], ["write.py"],
         "exited 0 with 1 scenarios recorded; write/skipped left no record"),
        (["write/route"], ["write.py", "analysis.py"],
         "every scenario of tests/behaviour/analysis.py (none of it was collected or "
         "recorded) left no record"),
        (None, ["write.py"], "every scenario (the run"),
        ({"write/route": True}, ["write.py"], "every scenario (the run"),
    ],
    ids=["a-scenario-left-no-record", "a-file-collected-nothing", "no-list", "not-a-list"],
)
def test_a_run_that_cannot_show_every_scenario_recorded_keeps_the_capture_open(
    tmp_path, monkeypatch, capsys, expected, files, said
):
    """The review's finding: a skipped scenario passed the run and the capture closed short.
    A file skipped as it was imported collects nothing; with no list of what was collected,
    or one that is not a list, the scenarios cannot be counted, which is not all."""
    assert _capture_passing(monkeypatch, tmp_path, expected, *files) == 1
    assert said in capsys.readouterr().out
    assert not (tmp_path / "out" / compare.MANIFEST).exists()


def test_a_capture_asked_for_part_of_the_scenarios_owes_no_record_for_the_other_files(
    tmp_path, monkeypatch
):
    only = ("--only", "route")
    assert _capture_passing(monkeypatch, tmp_path, ["write/route"], "write.py", "analysis.py", extra=only) == 0
    assert json.loads((tmp_path / "out" / compare.MANIFEST).read_text())["only"] == "route"


def test_a_run_that_recorded_everything_it_collected_is_closed(tmp_path, monkeypatch, capsys):
    assert _capture_passing(monkeypatch, tmp_path, ["write/route"], "write.py") == 0
    assert "captured 1 scenarios and 2 commands from the working tree" in capsys.readouterr().out
    assert json.loads((tmp_path / "out" / compare.MANIFEST).read_text())["scenarios"] == ["write/route"]


def test_the_scenario_run_is_handed_a_clean_environment_and_one_hash_seed(
    tmp_path, monkeypatch
):
    """A capture started inside a parallel worker must not hand its child that worker."""
    seen = {}

    def run(command, *, env, timeout, **_):
        seen.update(env=env, timeout=timeout)
        return subprocess.CompletedProcess(command, 1, "", "")

    monkeypatch.setattr(compare.subprocess, "run", run)
    monkeypatch.setenv("PYTEST_ADDOPTS", "-x")
    monkeypatch.setenv("PYTEST_XDIST_WORKER", "gw0")
    root, out = tmp_path / "root", tmp_path / "out"
    assert _capture_main("--out", str(out), "--root", str(root), "--timeout", "77") == 1
    env = seen["env"]
    assert not {"PYTEST_ADDOPTS", "PYTEST_XDIST_WORKER", "PYTEST_CURRENT_TEST"} & set(env)
    assert env["PYTHONHASHSEED"] == "0" and env["PYTHONDONTWRITEBYTECODE"] == "1"
    assert env[compare.ENV_OUT] == str(out)
    assert env[compare.ENV_SOURCE] == str(compare.source_directory(root.resolve()) / "src")
    assert seen["timeout"] == 77


def test_a_scenario_run_that_never_ends_is_stopped_and_is_no_capture(
    tmp_path, monkeypatch, capsys
):
    """The duration clocks stand still while a scenario runs, so a wait cannot time out alone."""

    def run(command, *, timeout, **_):
        raise subprocess.TimeoutExpired(command, timeout)

    monkeypatch.setattr(compare.subprocess, "run", run)
    out = tmp_path / "out"
    assert _capture_main("--out", str(out), "--root", str(tmp_path / "root"), "--timeout", "5") == 1
    assert "passed 5 seconds and was stopped" in capsys.readouterr().out
    assert not (out / compare.MANIFEST).exists()
    assert not (tmp_path / "root-holder").exists()


def test_a_checkout_with_no_scenario_files_is_refused(tmp_path, capsys, no_run):
    (tmp_path / "checkout" / "tests" / "behaviour").mkdir(parents=True)
    (tmp_path / "checkout" / "tests" / "behaviour" / "conftest.py").write_text("", encoding="utf-8")
    code = compare.main(
        ["behaviour_compare.py", "--repo-root", str(tmp_path / "checkout"), "capture",
         "--out", str(tmp_path / "out"), "--root", str(tmp_path / "root")]
    )
    assert code == 2
    assert "no scenario files under" in capsys.readouterr().err


def test_a_run_that_failed_with_every_record_written_is_not_a_capture(
    tmp_path, monkeypatch, capsys
):
    """Every scenario recorded, and the run still exited 1, as a fixture failing at
    teardown does: the exit code alone says it (U297)."""
    out = tmp_path / "out"
    passing = _passing_run(out, tmp_path, ["write/route"])

    def failed_late(command, **kwargs):
        done = passing(command, **kwargs)
        if command[0] == "git":
            return done
        return subprocess.CompletedProcess(command, 1, "1 passed, 1 error", "")

    monkeypatch.setattr(compare.subprocess, "run", failed_late)
    checkout = _checkout(tmp_path, "write.py")
    assert _capture_in(checkout, "--out", str(out), "--root", str(tmp_path / "root")) == 1
    said = capsys.readouterr().out
    assert "exited 1 with 1 scenarios recorded, so" in said and "left no record" not in said
    assert not (out / compare.MANIFEST).exists()
    assert compare.unrecorded(out, compare.recorded_scenarios(out), ["tests/behaviour/write.py"]) == []


def test_the_scenario_run_is_serial_in_the_root_and_imports_the_placed_source(tmp_path):
    root, source = tmp_path / "root", tmp_path / "root-source"
    command = compare.capture_command(["tests/behaviour/cli.py"], root, source, "help")
    assert command[:4] == [sys.executable, "-m", "pytest", "tests/behaviour/cli.py"]
    joined = " ".join(command)
    assert f"--basetemp {root}" in joined
    assert "-o addopts= " in joined + " "
    assert f"-o pythonpath={source / 'src'}" in joined
    assert command[-2:] == ["-k", "help"]
    assert "-k" not in compare.capture_command(["x.py"], root, source, None)


def test_the_scenario_files_are_every_module_but_the_harness_own_two():
    files = compare.scenario_files(REPO_ROOT)
    assert files == sorted(files)
    assert {"tests/behaviour/cli.py", "tests/behaviour/write.py", "tests/behaviour/intake.py",
            "tests/behaviour/backup.py", "tests/behaviour/tagging.py"} <= set(files)
    assert not {"tests/behaviour/conftest.py", "tests/behaviour/__init__.py"} & set(files)


def test_the_suite_does_not_collect_a_scenario_file():
    """A scenario runs when a capture asks, so the suite's time does not grow with them."""
    for name in compare.scenario_files(REPO_ROOT):
        stem = Path(name).name
        assert not stem.startswith("test_") and not stem.endswith("_test.py"), name


# The source a capture runs against


def _git(root: Path, *args: str) -> None:
    done = subprocess.run(
        ["git", "-c", "user.email=capture@test", "-c", "user.name=capture", *args],
        cwd=root, capture_output=True, check=False,
    )
    assert done.returncode == 0, done.stderr.decode()


@pytest.fixture
def checkout(tmp_path) -> Path:
    """A repository whose committed source and working tree differ."""
    root = tmp_path / "checkout"
    (root / "src" / "pkg" / "__pycache__").mkdir(parents=True)
    (root / "src" / "pkg" / "verb.py").write_text("HELP = 'committed'\n", encoding="utf-8")
    (root / "notes.md").write_text("not source\n", encoding="utf-8")
    _git(root, "init", "-q", "-b", "main")
    _git(root, "add", "src/pkg/verb.py", "notes.md")
    _git(root, "commit", "-q", "-m", "base")
    (root / "src" / "pkg" / "verb.py").write_text("HELP = 'edited'\n", encoding="utf-8")
    (root / "src" / "pkg" / "__pycache__" / "verb.pyc").write_bytes(b"\x00")
    return root


def test_the_working_trees_source_is_placed_as_it_stands(checkout, tmp_path):
    target = tmp_path / "placed"
    (target / "stale").mkdir(parents=True)
    assert compare.place_source(checkout, None, target) == "the working tree"
    assert (target / "src/pkg/verb.py").read_text(encoding="utf-8") == "HELP = 'edited'\n"
    assert not (target / "src/pkg/__pycache__").exists()
    assert not (target / "stale").exists()


def test_a_revisions_source_is_placed_as_git_holds_it_and_git_is_only_read(checkout, tmp_path):
    target = tmp_path / "placed"
    described = compare.place_source(checkout, "HEAD", target)
    assert described.startswith("commit ") and len(described) == len("commit ") + 40
    assert (target / "src/pkg/verb.py").read_text(encoding="utf-8") == "HELP = 'committed'\n"
    assert sorted(path.name for path in target.iterdir()) == [compare.LEFT_BY_A_CAPTURE, "src"]
    # The checkout still holds the edit: nothing was checked out over it.
    assert (checkout / "src/pkg/verb.py").read_text(encoding="utf-8") == "HELP = 'edited'\n"


def test_a_revision_git_does_not_know_is_refused(checkout, tmp_path):
    with pytest.raises(compare.Refusal, match="git knows no commit 'no-such-branch'"):
        compare.place_source(checkout, "no-such-branch", tmp_path / "placed")


# The stage: roots, pins and the refusal inside the run


@pytest.mark.parametrize(
    "variable, outside, leaf, refused",
    [
        ("ENV_CONFIG_DIR", True, "a-real-config", "the configuration directory is .*a-real-config"),
        ("ENV_STATE_DIR", True, "a-real-state", "the state directory is .*a-real-state"),
        ("ENV_CONFIG_DIR", False, "config", "not inside the scenario's own directory"),
    ],
    ids=["config-outside-temporary", "state-outside-temporary", "in-another-tests-directory"],
)
def test_a_root_outside_the_scenarios_own_directory_is_refused(
    monkeypatch, tmp_path, variable, outside, leaf, refused
):
    """Asked of the product's own resolver, so it is where a write would land. Temporary is
    not enough: a scenario writes only under its own directory."""
    from cratekit.core import config

    scenario = tmp_path / "scenario"
    monkeypatch.setenv(config.ENV_CONFIG_DIR, str(scenario / "config"))
    monkeypatch.setenv(config.ENV_STATE_DIR, str(scenario / "state"))
    stage_fixtures.refuse_a_root_outside(scenario)

    elsewhere = OUTSIDE if outside else tmp_path / "elsewhere"
    monkeypatch.setenv(getattr(config, variable), str(elsewhere / leaf))
    with pytest.raises(compare.Refusal, match=refused):
        stage_fixtures.refuse_a_root_outside(scenario)


def test_a_scenario_that_does_not_take_the_stage_is_refused():
    stage_fixtures.refuse_a_scenario_without_a_stage(["tmp_path", "stage"])
    with pytest.raises(compare.Refusal, match="would pass and leave no record"):
        stage_fixtures.refuse_a_scenario_without_a_stage(["tmp_path", "machine"])


WIRED_SCENARIOS = '''
import pytest


def test_takes_the_stage(stage):
    assert stage.crate("--version").code == 0


def test_takes_no_stage():
    pass


@pytest.mark.skip(reason="not today")
def test_is_skipped(stage):
    stage.crate("--version")


@pytest.mark.xfail(strict=False)
def test_is_expected_to_fail(stage):
    stage.crate("--version")
    assert False


def test_fails_after_a_command(stage):
    stage.crate("--version")
    assert False
'''


def _wired_run(tmp_path: Path, **env: str) -> subprocess.CompletedProcess:
    """The stage's fixtures around a scratch scenario file outside the repository,
    in a run of their own with both conftests as plugins."""
    scenarios = tmp_path / "scenarios"
    scenarios.mkdir(exist_ok=True)
    (scenarios / "wired.py").write_text(WIRED_SCENARIOS, encoding="utf-8")
    environment = {
        name: value for name, value in os.environ.items() if name not in compare.SCRUBBED_ENV
    }
    environment.update({compare.ENV_OUT: str(tmp_path / "out"), **env})
    return subprocess.run(
        [sys.executable, "-m", "pytest", str(scenarios / "wired.py"), "-p", "tests.conftest",
         "-p", "tests.behaviour.conftest", "--basetemp", str(tmp_path / "root"),
         "-p", "no:cacheprovider", "--tb=line", "-o", "addopts="],
        capture_output=True, text=True, check=False, cwd=REPO_ROOT, env=environment,
    )


def test_in_a_real_run_only_a_scenario_that_took_the_stage_and_passed_is_recorded(tmp_path):
    """The fixtures call each refusal: of five scenarios one records, and all five
    are listed as collected, so the capture sees the four that are missing."""
    done = _wired_run(tmp_path)
    assert done.returncode == 1, done.stdout[-2000:]
    assert "would pass and leave no record" in done.stdout
    out = tmp_path / "out"
    assert compare.recorded_scenarios(out) == ["wired/takes_the_stage"]
    assert json.loads((out / compare.EXPECTED).read_text()) == [
        "wired/takes_the_stage",
        "wired/takes_no_stage",
        "wired/is_skipped",
        "wired/is_expected_to_fail",
        "wired/fails_after_a_command",
    ]
    assert compare.unrecorded(out, compare.recorded_scenarios(out), []) == [
        "wired/fails_after_a_command",
        "wired/is_expected_to_fail",
        "wired/is_skipped",
        "wired/takes_no_stage",
    ]
    ran = json.loads((out / "wired/takes_the_stage/commands.json").read_text())
    assert [one["argv"] for one in ran] == [["--version"]]
    # The roots it ran under were its own directory's, moved there by the fixture.
    listed = json.loads((out / "wired/takes_the_stage/files.json").read_text())
    assert {"home", "config", "state", "library"} <= set(listed)


def test_in_a_real_run_a_product_imported_from_elsewhere_stops_every_scenario(tmp_path):
    done = _wired_run(tmp_path, **{compare.ENV_SOURCE: str(tmp_path / "placed" / "src")})
    assert done.returncode == 1, done.stdout[-2000:]
    assert "not from the source the capture placed" in done.stdout
    assert compare.recorded_scenarios(tmp_path / "out") == []


def test_a_stage_refuses_before_it_runs_a_command(tmp_path):
    def refuse() -> None:
        raise compare.Refusal("outside")

    stage = behaviour.Stage(name="x/y", root=tmp_path, refuse_outside=refuse)
    with pytest.raises(compare.Refusal, match="outside"):
        stage.crate("--version")
    assert stage.commands == []


def test_the_product_must_come_from_the_source_the_capture_placed(monkeypatch, tmp_path):
    monkeypatch.delenv(compare.ENV_SOURCE, raising=False)
    stage_fixtures.refuse_another_source()
    monkeypatch.setenv(compare.ENV_SOURCE, str(REPO_ROOT / "src"))
    stage_fixtures.refuse_another_source()
    monkeypatch.setenv(compare.ENV_SOURCE, str(tmp_path / "placed" / "src"))
    with pytest.raises(compare.Refusal, match="imported cratekit from .* not from the source"):
        stage_fixtures.refuse_another_source()


def test_a_stage_keeps_each_command_with_its_streams_and_its_exit_code(tmp_path):
    stage = behaviour.Stage(name="x/y", root=tmp_path, refuse_outside=lambda: None)
    version = stage.crate("--version")
    unknown = stage.crate("no-such-verb")
    assert version.code == 0 and version.stdout.strip()
    assert unknown.code == 2 and "invalid choice" in unknown.stderr
    assert stage.commands == [
        {"argv": ["--version"], "exit": 0, "stdout": version.stdout, "stderr": ""},
        {"argv": ["no-such-verb"], "exit": 2, "stdout": "", "stderr": unknown.stderr},
    ]


def test_settling_gives_every_file_and_directory_the_pinned_instant(tmp_path):
    (tmp_path / "deep" / "er").mkdir(parents=True)
    (tmp_path / "deep" / "er" / "file").write_text("x", encoding="utf-8")
    (tmp_path / "link").symlink_to("nowhere")
    behaviour.Stage(name="x/y", root=tmp_path, refuse_outside=lambda: None).settle()
    stamp = behaviour.INSTANT.timestamp()
    for path in (tmp_path / "deep", tmp_path / "deep" / "er", tmp_path / "deep" / "er" / "file"):
        assert path.stat().st_mtime == stamp, path
    assert (tmp_path / "link").lstat().st_mtime == stamp


def test_the_pins_hold_the_clock_and_count_the_ids_and_come_off_again():
    real_now, real_uuid4, real_time = datetime.datetime.now, uuid.uuid4, time.time
    with pytest.MonkeyPatch.context() as patch:
        unpin = behaviour.pin(patch)
        try:
            # Read through this module's own name for the class, which the sweep re-pointed.
            now = datetime.datetime.now(datetime.timezone.utc)
            assert now == behaviour.INSTANT and type(now) is behaviour._REAL_DATETIME
            assert datetime.datetime.utcnow() == behaviour.INSTANT.replace(tzinfo=None)
            assert datetime.date.today() == behaviour.INSTANT.astimezone().date()
            assert time.time() == behaviour.INSTANT.timestamp()
            assert time.time_ns() == int(behaviour.INSTANT.timestamp()) * 1_000_000_000
            assert time.monotonic() == time.perf_counter() == 0.0
            # A date built or parsed through the pinned class is the real type's.
            built = datetime.datetime(2026, 1, 2, 3, 4, 5)
            assert type(built) is behaviour._REAL_DATETIME
            assert isinstance(built, datetime.datetime)
            assert isinstance(datetime.date(2026, 1, 2), datetime.date)
            assert issubclass(behaviour._REAL_DATETIME, datetime.date)
            assert datetime.datetime.fromisoformat("2026-01-02T03:04:05") == built
            ids = [uuid.uuid4() for _ in range(3)] + [secrets.token_hex(8), secrets.token_hex(8)]
            assert len(set(ids)) == 5 and ids[0].version == 4
            assert len(secrets.token_hex(8)) == 16 and len(secrets.token_bytes(4)) == 4
        finally:
            unpin()
        first = ids
    with pytest.MonkeyPatch.context() as patch:
        unpin = behaviour.pin(patch)
        again = [uuid.uuid4() for _ in range(3)] + [secrets.token_hex(8), secrets.token_hex(8)]
        unpin()
    assert again == first, "the nth id of a scenario is not the nth id of the next"
    assert datetime.datetime.now == real_now and uuid.uuid4 is real_uuid4
    assert time.time is real_time


def test_a_reference_that_outlives_the_pins_is_the_real_thing_again():
    """A default argument bound while pinned does not keep the pinned clock: each
    pinned name asks whether the pins are on every call."""
    with pytest.MonkeyPatch.context() as patch:
        unpin = behaviour.pin(patch)

        def gate(clock=time.time, mint=uuid.uuid4, token=secrets.token_hex):
            return clock(), mint(), token(4)

        kept_class = datetime.datetime
        assert gate()[0] == behaviour.INSTANT.timestamp()
        pinned_ids = gate()[1:]
        unpin()
    assert kept_class is behaviour.PinnedDatetime
    now, minted, token = gate()
    assert abs(now - time.time()) < 60 and abs(now - behaviour.INSTANT.timestamp()) > 1
    assert (minted, token) != pinned_ids and gate()[1] != minted
    real = kept_class.now(datetime.timezone.utc)
    assert abs((real - datetime.datetime.now(datetime.timezone.utc)).total_seconds()) < 60
    assert abs((kept_class.utcnow() - real.replace(tzinfo=None)).total_seconds()) < 60
    assert behaviour.PinnedDate.today() == datetime.date.today()


def test_the_pins_go_on_once_at_a_time():
    with pytest.MonkeyPatch.context() as patch:
        unpin = behaviour.pin(patch)
        try:
            with pytest.raises(RuntimeError, match="already on"):
                behaviour.pin(patch)
        finally:
            unpin()
    with pytest.MonkeyPatch.context() as patch:
        behaviour.pin(patch)()


def test_a_note_reads_the_times_of_its_own_writes_counted_and_then_the_real_ones(tmp_path):
    from cratekit.intake import file_steps

    song = tmp_path / "Song.flac"
    song.write_bytes(b"one")
    settled = int(behaviour.INSTANT.timestamp()) * 1_000_000_000
    with pytest.MonkeyPatch.context() as patch:
        unpin = behaviour.pin(patch)
        try:
            read = []
            for written in (settled, settled + 9_000_000_000, settled + 5_000_000_000):
                os.utime(song, ns=(written, written))
                read.append(file_steps._stamp(song))
            assert file_steps._stamp(song) == read[-1]
            assert file_steps._stamp(tmp_path / "gone.flac") is None
        finally:
            unpin()
        assert file_steps._stamp(song)[1] == settled + 5_000_000_000
    assert [one[1] - settled for one in read] == [0, 1, 2]
    assert {(one[0], one[2]) for one in read} == {(3, song.stat().st_ino)}


def test_two_files_a_note_reads_in_one_tick_are_counted_apart(tmp_path):
    """Whether two writes share a tick is the machine's own, so it may not move the count."""
    from cratekit.intake import file_steps

    settled = int(behaviour.INSTANT.timestamp()) * 1_000_000_000

    def read(times):
        with pytest.MonkeyPatch.context() as patch:
            unpin = behaviour.pin(patch)
            try:
                found = []
                for name, written in zip(("one", "two"), times, strict=True):
                    (tmp_path / name).write_bytes(b"1")
                    os.utime(tmp_path / name, ns=(written, written))
                    found.append(file_steps._stamp(tmp_path / name)[1] - settled)
                return found
            finally:
                unpin()

    assert read((settled + 9, settled + 9)) == read((settled + 9, settled + 70)) == [1, 2]


def test_a_session_records_size_is_left_out_and_then_read(tmp_path):
    """It names the process that wrote it, whose id is no length two captures share."""
    from cratekit.core import state_files
    from cratekit.intake import file_steps

    assert Path(state_files.state_file("session_log").relative).name == "sessions"
    record = tmp_path / "sessions" / "made-up.json"
    record.parent.mkdir()
    with pytest.MonkeyPatch.context() as patch:
        for held in (b"1", b"22"):
            record.write_bytes(held)
            unpin = behaviour.pin(patch)
            assert file_steps._stamp(record)[0] == 0
            unpin()
            patch.undo()
            assert file_steps._stamp(record)[0] == len(held)


def test_a_snapshots_digest_leaves_its_times_out_and_then_reads_them(tmp_path):
    from cratekit.intake import file_steps

    held = tmp_path / "held" / "coupled"
    held.mkdir(parents=True)
    real, pinned = [], []
    with pytest.MonkeyPatch.context() as patch:
        for size, written in ((1, 5), (1, 7), (2, 7)):
            (held / "state.json").write_bytes(b"1" * size)
            os.utime(held / "state.json", ns=(written, written))
            real.append(file_steps.held_in(tmp_path / "held"))
            unpin = behaviour.pin(patch)
            pinned.append(file_steps.held_in(tmp_path / "held"))
            assert file_steps.held_in(tmp_path / "gone") == ""
            unpin()
            patch.undo()
            assert file_steps.held_in(tmp_path / "held") == real[-1]
    assert len(set(real)) == 3
    assert pinned[0] == pinned[1] != pinned[2]


def test_the_binding_stamps_a_row_with_the_pinned_instant_and_then_with_the_real_one():
    from pyrekordbox.db6 import tables

    column = tables.DjmdContent.__table__.c.updated_at
    with pytest.MonkeyPatch.context() as patch:
        unpin = behaviour.pin(patch)
        pinned = behaviour.INSTANT.astimezone().replace(tzinfo=None)
        assert column.default.arg(None) == pinned
        assert column.onupdate.arg(None) == pinned
        unpin()
    assert abs((column.default.arg(None) - datetime.datetime.now()).total_seconds()) < 60


def test_a_swept_module_holding_a_pinned_name_reads_the_pins_and_then_the_real_one():
    """The pins reach a name a product module took at import, and only that module's."""
    real_now, real_uuid4, real_token = datetime.datetime, uuid.uuid4, secrets.token_hex
    holder = type(sys)("tests._u336_swept_holder")
    holder.stamp, holder.mint, holder.token, holder.other = real_now, real_uuid4, real_token, 7
    sys.modules[holder.__name__] = holder
    try:
        with pytest.MonkeyPatch.context() as patch:
            unpin = behaviour.pin(patch)
            try:
                assert holder.stamp is behaviour.PinnedDatetime
                assert holder.mint is uuid.uuid4 is not real_uuid4
                assert holder.token is secrets.token_hex is not real_token
                assert holder.other == 7
            finally:
                unpin()
        assert (holder.stamp, holder.mint, holder.token) == (real_now, real_uuid4, real_token)
    finally:
        sys.modules.pop(holder.__name__, None)


def test_a_module_imported_while_pinned_gets_the_real_clock_back(tmp_path, monkeypatch):
    """Undoing the patch does not reach a name a module took while it was set."""
    (tmp_path / "late_import_probe.py").write_text(
        "from datetime import date, datetime\nfrom uuid import uuid4\n", encoding="utf-8"
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    real_uuid4 = uuid.uuid4
    with pytest.MonkeyPatch.context() as patch:
        unpin = behaviour.pin(patch)
        probe = importlib.import_module("late_import_probe")
        assert probe.datetime is behaviour.PinnedDatetime and probe.uuid4 is not real_uuid4
        # Left pinned on purpose: the patch is undone here and the probe is not.
    assert probe.datetime is behaviour.PinnedDatetime
    unpin()
    assert probe.datetime is behaviour._REAL_DATETIME and probe.date is behaviour._REAL_DATE
    assert probe.uuid4 is real_uuid4 is uuid.uuid4
    sys.modules.pop("late_import_probe", None)


def test_a_scenario_is_named_for_its_file_and_its_function():
    path = Path("tests/behaviour/write.py")
    assert behaviour.scenario_name(path, "test_xml_splice") == "write/xml_splice"


def test_the_process_is_known_by_its_id_and_its_start_as_the_product_spells_them():
    from cratekit.core import session

    assert behaviour.process_identity() == [
        str(os.getpid()),
        session.process_started(os.getpid()),
    ]


#: Where the battery keeps its own files, ignored by git. It runs with ``--tb=no``.
KEPT = REPO_ROOT / ".cloud-battery" / "behaviour-difference.txt"


def _kept(said: str, where: Path = KEPT) -> str:
    """A failed comparison on one line, the scenario, the file and its first differing lines,
    and whole in the battery's folder where there is one (R-2947), under its commit and time,
    since a run that passes leaves the last failure's there."""
    lines = said.splitlines()
    if where.parent.is_dir():
        at = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        commit = compare.head_commit(REPO_ROOT)
        where.write_text(f"found at {at}, on commit {commit}\n{said}", encoding="utf-8")
        lines.insert(0, f"kept in {where.relative_to(where.parent.parent)}")
    return " | ".join(line.strip() for line in lines[:12])


def test_a_failed_comparison_says_what_differed_on_one_line_and_keeps_it_whole(tmp_path, capsys):
    first, second = _pair(
        tmp_path, lambda root: (root / "library/routed.xml").write_text("<OTHER/>\n", encoding="utf-8")
    )
    said = _compared(capsys, first, second, code=1)
    bare = _kept(said, tmp_path / "none" / "difference.txt")
    assert "library/routed.xml" in bare and "<OTHER/>" in bare and "\n" not in bare
    folder = tmp_path / "battery"
    folder.mkdir()
    line = _kept(said, folder / "difference.txt")
    assert line.startswith("kept in battery/difference.txt | ")
    stamp, _, kept = (folder / "difference.txt").read_text(encoding="utf-8").partition("\n")
    assert stamp.endswith(f"on commit {compare.head_commit(REPO_ROOT)}") and kept == said


#: Loaded beside the stage's own fixtures: the disk's inode numbers, handed out from a chosen
#: start in the order the files are first asked about.
NUMBERED_INODES = """
import os

def pytest_collection_finish():
    from cratekit.adopt import revert, revert_record

    real, seen = revert_record.identity_of, {}

    def identity_of(path):
        found = real(path)
        number = seen.setdefault(found, int(os.environ["FIRST_INODE"]) + len(seen))
        return f"{found.partition(':')[0]}:1:{number}"

    revert.identity_of = revert_record.identity_of = identity_of
"""

REVERTED = "adopt/revert_after_an_apply_that_wrote_tags"


def _reverted_capture(tmp_path: Path, first_inode: int) -> Path:
    """The shipped revert scenario's own capture, on a disk that numbers from ``first_inode``."""
    (tmp_path / "numbered_inodes.py").write_text(NUMBERED_INODES, encoding="utf-8")
    out, root = tmp_path / f"from-{first_inode}", tmp_path / "root"
    environment = {
        name: value for name, value in os.environ.items() if name not in compare.SCRUBBED_ENV
    }
    environment.update({
        compare.ENV_OUT: str(out), "FIRST_INODE": str(first_inode),
        "PYTHONPATH": str(tmp_path), "PYTHONHASHSEED": "0",
    })
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/behaviour/adopt.py", "-k", REVERTED.partition("/")[2],
         "-p", "numbered_inodes", "--basetemp", str(root),
         "-p", "no:cacheprovider", "--tb=short", "-o", "addopts="],
        capture_output=True, text=True, check=False, cwd=REPO_ROOT, env=environment,
    )
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-1000:]
    compare.write_manifest(out, root=root, source="here", checkout="here", only=REVERTED)
    return out


def test_the_inodes_a_disk_gives_out_do_not_order_a_revert_and_its_log_is_still_compared(tmp_path):
    """R-2947: a revert takes its records in the order of their inodes as text, so files
    numbered from 7, past 9 to 10, were restored and logged in another order than from 1."""
    captures = [_reverted_capture(tmp_path, start) for start in (1, 7)]
    first = captures[0]
    assert _differences(*captures) == []

    # The log's order and its words are compared as before.
    held = f"{REVERTED}/tree/state/cratekit/tag_writes.jsonl"
    lines = (first / held).read_text(encoding="utf-8").splitlines(keepends=True)
    assert lines[-3] != lines[-2] and '"clear"' in lines[-3] and '"clear"' in lines[-2]
    for changed in (
        [*lines[:-3], lines[-2], lines[-3], lines[-1]],
        [*lines[:-1], lines[-1].replace('"clear"', '"write"')],
    ):
        text = "".join(changed)
        (captures[1] / held).write_text(text, encoding="utf-8")
        listing = captures[1] / REVERTED / compare.LISTING
        listed = json.loads(listing.read_text(encoding="utf-8"))
        listed["state/cratekit/tag_writes.jsonl"]["sha256"] = compare.sha256(captures[1] / held)
        listing.write_text(json.dumps(listed), encoding="utf-8")
        [found] = _differences(first, captures[1])
        assert "tag_writes.jsonl: bytes differ" in found


# The real thing: every shipped scenario, captured twice


def test_two_captures_of_one_commit_are_equal(tmp_path, capsys):
    """Every shipped scenario, run twice by the script in two processes under one
    root: a capture depends on nothing but the tree it ran."""
    root = tmp_path / "root"
    captures = []
    for name in ("first", "second"):
        out = tmp_path / name
        done = subprocess.run(
            [sys.executable, str(SCRIPT), "capture", "--out", str(out), "--root", str(root)],
            capture_output=True, text=True, check=False, cwd=REPO_ROOT,
        )
        assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-1000:]
        captures.append(out)

    manifest = json.loads((captures[0] / compare.MANIFEST).read_text(encoding="utf-8"))
    assert manifest["scenarios"] == [
        "acquire/a_tombstone_withholds_a_deleted_record",
        "acquire/acquire_audit_and_the_refusals",
        "acquire/match_verdicts_over_three_readers",
        "acquire_bandcamp/bandcamp_plan_and_fetch",
        "acquire_bandcamp/bandcamp_without_a_session",
        "acquire_download/a_drive_lands_every_track",
        "acquire_download/a_missing_session_parks",
        "acquire_download/a_refused_login_and_a_withdrawn_session_park",
        "acquire_fallback/fallback_offers_and_accepts",
        "acquire_fallback/fallback_without_its_downloader_and_with_a_broken_override",
        "acquire_fallback_fetch/fallback_fetch_lands_marked",
        "acquire_fallback_fetch/fallback_fetch_refused_when_strict",
        "adopt/genre_report",
        "adopt/move_job_queued_driven_and_reported",
        "adopt/revert_after_an_apply_that_wrote_tags",
        "adopt/scan_and_apply_jobs_queued_driven_and_reported",
        "analysis/calibrate_by_hand_and_by_fit",
        "analysis/calibrate_over_the_library_and_what_it_will_not_fit",
        "analysis/restamp_rescores_a_folder_and_then_finds_it_unchanged",
        "analysis/run_analyses_a_folder_and_then_skips_it",
        "analysis/run_queued_then_driven_with_a_keyless_file_and_a_gone_one",
        "analysis/run_with_nothing_bound_refuses_its_item",
        "analysis/validate_says_nothing_was_scored",
        "analysis_check/every_row_not_analysed_when_the_tree_is_not_cut_over",
        "analysis_check/nothing_in_scope_and_the_refusals",
        "analysis_check/suspect_analysis",
        "analysis_check/waiting_on_the_visit",
        "backup/a_backup_refuses_while_rekordbox_or_its_agent_runs",
        "backup/a_rehearsal_copies_nothing",
        "backup/a_second_capture_and_a_full_check",
        "backup/backup_capture_and_the_restore_plan",
        "cli/a_config_no_verb_can_use",
        "cli/a_gate_shown_answered_stale_and_not_reached",
        "cli/doctor_and_status_on_each_machine",
        "cli/every_toggle_off_and_a_missing_extra",
        "cli/help_of_every_verb",
        "cli/setup_answered_by_flags_and_refused",
        "cli/the_registry_value_for_value",
        "config/each_config_the_loader_turns_away",
        "config/the_config_written_shown_and_changed",
        "config/the_taxonomies_and_the_tables_dump_equal",
        "config/the_taxonomy_verbs_write_the_active_copy",
        "core_facts/pool_gate_preflight_and_tags_answers",
        "core_gates/a_plan_that_moved_after_its_gate",
        "core_gates/a_rekordbox_version_recorded_by_accept",
        "core_gates/an_application_version_off_its_pin",
        "core_jobs/jobs_driven_to_each_end_and_read_back",
        "core_rb_writer/an_expired_backup_acknowledgment",
        "core_rb_writer/cloud_library_sync_on",
        "core_rb_writer/no_backup_acknowledgment",
        "core_rb_writer/rekordbox_running_at_open",
        "core_rb_writer/rekordbox_started_before_the_commit",
        "core_rb_writer/the_agent_running_at_open",
        "core_rb_writer/the_session_lock_held_elsewhere",
        "core_restore/a_session_snapshot_restored",
        "core_review/review_queue_offered_resolved_withheld_exported_and_imported",
        "deletion/review_aborted_at_the_gate_moves_nothing",
        "deletion/review_offers_declines_trashes_and_lists_tombstones",
        "deletion/review_puts_the_file_back_when_its_tombstone_cannot_be_written",
        "deletion/review_refuses_a_decision_whose_digest_moved",
        "deletion/review_refuses_a_held_file_and_an_unidentifiable_row",
        "export/a_rename_onto_a_name_the_ledger_already_holds_is_refused",
        "export/a_renamed_inspiration_playlist_renames_the_sets_account_playlist",
        "export/a_set_archived_into_its_years_downloaded_sets_folder",
        "export/a_set_made_on_the_account_with_its_unmatched_row_named",
        "export/a_set_with_no_stored_account_session_is_refused",
        "export/the_archive_backfill_files_every_set_its_intake_file_proves",
        "export/the_set_backfill_makes_a_playlist_for_each_inspiration_set",
        "favorites/favorites_put_in_order_behind_the_gate",
        "favorites_backfill/backfill_refused_without_its_acknowledgment",
        "favorites_backfill/owned_hearts_placed_behind_the_gate",
        "favorites_refresh/genre_favorites_refreshed_behind_the_gate",
        "favorites_split/quarters_split_into_months_behind_the_gate",
        "intake/a_batch_is_shelved_into_the_processed_tree",
        "intake/a_calibrated_landing_tags_the_rows_that_clear_the_cut",
        "intake/a_file_already_landed_staged_again_is_refused_at_the_move",
        "intake/a_landing_tags_the_rows_whose_drift_reads_variable",
        "intake/a_manifest_and_a_label_file_the_landed_rows",
        "intake/a_shelve_of_nothing_refuses_before_a_gate",
        "intake/an_answer_whose_plan_moved_is_stale_and_writes_nothing",
        "intake/no_acknowledgment_refuses_before_the_gate",
        "intake/rehearsal_and_the_gate_it_feeds",
        "intake/what_refuses_before_the_gate_and_writes_nothing",
        "intake_bridge/a_bridge_landing_and_the_import_that_verifies_it",
        "intake_bridge/a_bridge_landing_refuses_a_stale_answer_and_an_absent_folder",
        "intake_file/a_native_file_is_one_row_and_one_playlist",
        "intake_file/an_answer_over_one_title_is_stale_once_the_file_is_retagged",
        "intake_file/on_the_bridge_an_export_is_spliced_and_none_is_a_plan",
        "intake_inspiration/a_set_lands_under_inspiration_and_a_second_part_joins_its_inbox_playlist",
        "intake_inspiration/the_backfill_adds_the_set_playlist_once",
        "intake_inspiration/the_backfill_with_no_acknowledgment_refuses_before_its_gate",
        "intake_missing/a_pass_lists_its_playlists_once",
        "intake_missing/a_playlist_job_and_the_list_of_what_it_found_missing",
        "intake_missing/a_track_already_staged_is_named_staged_and_not_listed",
        "intake_missing/an_open_job_is_refused_and_nothing_is_written",
        "intake_missing_isrc/a_provider_outage_refuses_and_writes_nothing",
        "intake_missing_isrc/one_isrc_is_listed_and_the_rest_handed_on",
        "intake_missing_search/a_near_miss_is_offered_then_listed_once_accepted",
        "intake_missing_search/a_provider_that_cannot_search_refuses_and_writes_nothing",
        "intake_pass/account_playlists_land_as_their_own_inbox_playlists",
        "intake_pass/an_emptied_account_playlist_is_refilled_from_its_pass",
        "intake_pass/hearts_downloaded_and_owned_join_all_favorites_and_their_months",
        "intake_pass/the_analysed_rows_are_cleared_from_analyze",
        "intake_repair/a_dark_row_under_a_proposed_name_refuses_the_repair",
        "intake_repair/an_accepted_proposal_is_renamed_and_an_open_one_is_not",
        "intake_rotate/an_inbox_changed_after_the_answer_is_stale_and_writes_nothing",
        "intake_rotate/no_acknowledgment_refuses_before_the_gate",
        "intake_rotate/stale_batches_move_into_archives_years_and_go_on_the_next_run_once_old",
        "intake_set/a_mix_address_is_fetched_identified_and_removed",
        "intake_set/a_mix_address_with_no_downloader_is_refused_with_the_install_hint",
        "intake_set/a_month_over_its_bound_refuses_identify_and_set_and_queues_nothing",
        "intake_set/a_provider_quota_mid_run_refuses_and_queues_nothing",
        "intake_set/a_set_stops_at_the_account_gate_and_makes_the_account_playlist",
        "intake_set/a_set_with_no_recognition_key_is_refused_before_any_seam",
        "intake_set/identify_then_set_then_the_resume_that_resolves_each_track",
        "label/every_registry_action_and_its_refusals",
        "label/registry_document_written_read_back_and_refused",
        "label_approved/accepted_releases_listed_for_download",
        "label_artists/an_address_given_its_artist",
        "label_genre_gate/a_sweep_holds_what_the_gate_judges_and_held_returns_it",
        "label_genre_gate/judge_holds_a_waiting_release_of_another_kind",
        "label_playlists/a_dated_playlist_heard_into_its_year",
        "label_playlists/a_native_pass_marks_the_years_its_landing_filed",
        "label_playlists/year_playlists_built_and_marked_from_a_landed_file",
        "label_prune/held_and_unconfirmed_tracks_taken_off",
        "label_sweep/a_sweep_offers_each_labels_releases",
        "label_sweep/harvest_offers_the_labels_behind_a_playlist",
        "label_sync/a_question_nobody_answers_and_an_empty_registry_refuse",
        "label_sync/labels_in_each_state_asked_answered_and_refused",
        "label_sync_go/answers_summarised_gated_and_downloaded",
        "master/a_mastered_night_is_split_into_sets",
        "master/a_recording_is_mastered_through_the_queue",
        "master/mastering_refuses_outside_its_loudness_range_and_without_its_probe",
        "master/mastering_refuses_over_an_existing_master",
        "master/mastering_refuses_without_its_encoder",
        "organize/a_genre_two_root_folders_on_the_account_carry_is_refused_by_the_mirror",
        "organize/a_mirror_pass_after_a_full_apply_and_a_rerun_that_plans_nothing",
        "organize/an_account_with_no_stored_session_refuses_the_account_steps",
        "organize/the_account_side_makes_the_label_folder_and_archives_the_set",
        "organize/the_filing_step_alone_files_a_marked_playlist_in_its_year",
        "organize/the_rekordbox_side_files_the_tracks_and_rotates_the_batch",
        "organize/the_root_step_alone_removes_debris_and_then_the_emptied_legacy_folder",
        "organize/with_the_export_module_off_organize_plans_and_says_what_it_left_out",
        "organize_mirror_edits/a_track_moved_on_the_account_is_retagged_and_refiled_in_the_library",
        "outbound/a_label_year_pruned_of_a_held_release",
        "outbound/a_playlist_exported_through_its_confirm_and_the_jobs_resume",
        "outbound/a_prune_whose_removal_the_accounts_window_lags_is_refused",
        "outbound/an_exported_playlist_pruned_of_the_track_its_library_playlist_lost",
        "reports/a_report_refuses_an_export_it_cannot_read",
        "reports/coverage_lists_what_the_tree_does_not_file",
        "reports/duplicates_offer_a_pair_into_the_review_queue",
        "reports/the_aging_report_bands_each_grouping",
        "reports/the_library_report_names_its_genres_and_gaps",
        "session/restore_bare_metal_onto_a_replacement",
        "session/restore_bare_metal_refused_while_the_library_is_mounted",
        "session/restore_run_puts_the_snapshot_back",
        "session/restore_run_with_nothing_to_restore",
        "session/session_ack_through_its_gate",
        "session/session_release_through_its_gate",
        "setbuilder/a_set_is_built_around_an_owned_anchor",
        "setbuilder/a_set_is_built_around_an_unowned_anchor",
        "setbuilder/the_set_builder_refuses_a_key_or_tempo_beside_an_owned_anchor",
        "setbuilder/the_set_builder_refuses_an_anchor_it_cannot_place",
        "skills/the_default_directory_is_under_home",
        "skills/the_shipped_skills_are_installed_and_refreshed",
        "sync/collection_removal",
        "sync_marks/a_collision_is_refused_and_named_and_the_rest_strip",
        "sync_marks/a_missing_intake_file_refuses_the_verb_before_anything_is_listed",
        "sync_marks/a_pass_that_marked_three_plans_three_renames_back_and_applies_them",
        "sync_marks/a_playlist_renamed_after_the_plan_was_shown_is_skipped_and_said",
        "sync_marks/the_migration_records_every_prefix_and_standing_mark_once_and_says_how_many",
        "sync_pair/a_label_playlist_is_not_a_pair",
        "sync_pair/a_rekordbox_change_between_the_gates_and_the_write_refuses_as_stale",
        "sync_pair/a_short_account_listing_reads_nothing_as_removed",
        "sync_pair/a_skipped_account_side_is_finished_by_the_next_sync",
        "sync_pair/a_track_removed_in_rekordbox_is_taken_off_the_account",
        "sync_pair/an_account_track_the_library_lacks_is_queued_once_and_never_written_as_a_row",
        "sync_pair/answers_continued_in_later_commands_ask_nothing_when_nothing_moved",
        "sync_pair/the_first_sync_marks_the_pair_and_adds_only",
        "sync_pair/when_rekordbox_alone_reorders_the_account_follows",
        "sync_pair/with_no_acknowledgment_the_verb_refuses_before_the_gate",
        "sync_pair_every/a_gig_ready_playlist_is_made_on_the_account_in_its_folder_and_filled",
        "sync_pair_every/a_late_order_finishes_in_the_next_run_with_no_rekordbox_write_between",
        "sync_pair_every/a_made_pair_whose_rekordbox_playlist_is_deleted_releases_its_account_playlist",
        "sync_pair_every/a_named_pair_whose_window_lags_refuses_as_itself",
        "sync_pair_every/a_stop_part_way_then_a_continue_sends_no_move_again",
        "sync_pair_every/the_adoption_records_what_the_folder_held",
        "sync_pair_every/two_playlists_taking_one_title_refuse_that_title_only",
        "sync_twins/a_name_that_is_no_twin_is_refused_and_nothing_is_planned",
        "sync_twins/an_abort_writes_nothing_and_pairs_nothing",
        "sync_twins/an_untitled_track_never_stops_its_pair_and_the_rest_syncs_both_ways",
        "sync_twins/releasing_the_twin_queues_its_three_at_the_next_sync",
        "sync_twins/the_backfill_makes_the_folder_and_twin_in_the_accounts_order_and_pairs_it",
        "tagging/tag_write_to_an_audio_file",
        "tagging_folder/a_folder_swept_through_the_record_shops",
        "tagging_folder/a_sweep_that_asks_discogs_first",
        "tagging_retag/a_folder_retagged_behind_its_gate",
        "tagging_retag/the_zeroes_and_the_refusals",
        "tagging_rows/row_genres_written_from_their_files",
        "tagging_suggest/backlog_empty_and_refused",
        "tagging_suggest/backlog_sorted_by_cause_and_the_catalogue_kept",
        "tagging_suggest/guess_over_a_library_that_cannot_be_read",
        "tagging_suggest/guess_reported_written_and_then_nothing_left",
        "tagging_suggest/suggest_asks_the_catalogue_once_across_the_two_acts",
        "tagging_suggest/suggest_refusals",
        "tagging_suggest/suggest_written_behind_its_gate_and_then_nothing_left",
        "vocals/a_folder_scored_and_then_unchanged",
        "vocals/a_tree_an_oversize_file_and_the_refusals",
        "write/guarded_tree_write",
        "write/xml_splice",
        "write_link/an_unknown_row_refuses_before_any_gate",
        "write_link/three_probe_values_written_behind_the_gate",
        "write_link/without_the_acknowledgment_the_probe_refuses_before_its_gate",
        "write_metadata/an_unreadable_calibration_refuses_and_writes_nothing",
        "write_metadata/vocal_tags_planned_then_written_then_already_there",
        "write_naming/a_rename_onto_a_name_another_file_holds_overwrites_nothing",
        "write_naming/a_rename_planned_and_applied_beside_a_referenced_file",
        "write_naming/a_row_under_an_unmapped_volume_refuses_and_renames_nothing",
        "write_pending/route_pending_after_a_native_landing",
        "write_resort/a_resort_planned_queued_and_run_by_its_worker",
        "write_resort/an_answer_over_a_copy_does_not_approve_the_live_file",
        "write_rows/an_inline_answer_is_refused_and_nothing_is_filled",
        "write_rows/bare_rows_given_their_defaults_behind_the_gate",
        "write_rows/without_the_acknowledgment_the_repair_refuses_before_its_gate",
    ]
    assert manifest["root"] == str(root.resolve()) and manifest["source"] == "the working tree"
    # The run cleaned up after itself, and held nothing back.
    assert not root.exists() and not compare.source_directory(root).exists()
    assert not root.with_name("root-holder").exists()

    code = _compare(*captures)
    summary = capsys.readouterr().out
    assert code == 0, _kept(summary)
    assert f"{len(manifest['scenarios'])} scenarios" in summary and "no difference" in summary

    # And the two are equal for a reason: each holds real commands, files and rows.
    helped = json.loads((captures[0] / "cli/help_of_every_verb/commands.json").read_text())
    assert len(helped) > 100 and all(one["exit"] == 0 for one in helped)
    landed = json.loads(
        (captures[0] / "intake/rehearsal_and_the_gate_it_feeds/databases.json").read_text()
    )
    rows = landed["library/db/master.db"]["tables"]["djmdContent"]
    assert sum("One.flac" in row or "Two.flac" in row for row in rows) == 2
    # The roots moved into the scenario's own directory, so the job queue is captured.
    written = json.loads((captures[0] / "write/guarded_tree_write/files.json").read_text())
    assert written["state/cratekit/jobs/queue.db"]["kind"] == "database"
    assert written["library/db/master.db"]["kind"] == "database"
    assert written["config/config.toml"]["kind"] == "file"
    assert written["state/cratekit/jobs/queue.db"]["mode"] == "0600"
    queue = json.loads(
        (captures[0] / "write/guarded_tree_write/databases.json").read_text()
    )["state/cratekit/jobs/queue.db"]
    assert queue["settings"]["journal_mode"] == "wal"
    assert any('"type": "index"' in one for one in queue["schema"])
    assert sorted(json.loads((captures[0] / compare.EXPECTED).read_text())) == manifest["scenarios"]
    words = [
        json.loads((one / "write/guarded_tree_write/process.json").read_text()) for one in captures
    ]
    assert words[0] != words[1], "one process took both captures, so nothing was read past"
