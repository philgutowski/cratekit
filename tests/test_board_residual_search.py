"""`board.py residuals --search` finds a finding without printing the ledger (U196).

The search runs for real on a ledger the test writes, and across its archive
files in `docs/ledger/` (U314).
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from tests.test_board_reads import board as board  # noqa: PLC0414

LEDGER_TEXT = "# Residual findings\n" + "".join(
    f"\n## R-{n}. {title}\n\nFound: U{n}.\n"
    for n, title in (
        (7, "Label sync reads a failed listing as nothing new"),
        (12, "A tag retag that fails names only the last file"),
        (30, "LABEL SYNC go lands a refused track"),
        (31, "The mirror drops a heart"),
    )
)


@pytest.fixture
def ledger(tmp_path):
    path = tmp_path / "residual-findings.md"
    path.write_text(LEDGER_TEXT)
    return path


@pytest.mark.parametrize(
    ("words", "cap", "found", "more"),
    [
        (["label"], 25, [30, 7], 0),
        (["Sync", "REFUSED"], 25, [30], 0),
        (["bandcamp"], 25, [], 0),
        (["a"], 2, [31, 30], 2),
    ],
)
def test_every_word_must_appear_in_any_case_newest_first(board, ledger, words, cap, found, more):
    hits, rest = board.search_residuals(words, ledger, cap=cap)
    assert [number for number, _, _ in hits] == found
    assert {path for _, _, path in hits} <= {ledger}
    assert rest == more


def _search(board, monkeypatch, ledger, words):
    monkeypatch.setattr(board, "LEDGER", ledger)
    monkeypatch.setattr(board, "residual_file_problems", lambda: [])
    return board.cmd_residuals(SimpleNamespace(land=False, search=words))


def test_the_command_prints_hits_and_refuses_an_empty_search(board, ledger, monkeypatch, capsys):
    assert _search(board, monkeypatch, ledger, ["mirror"]) == 0
    out = capsys.readouterr().out
    assert f"R-31. The mirror drops a heart  ({ledger.relative_to(ledger.parent.parent)})" in out
    assert "R-7." not in out
    assert _search(board, monkeypatch, ledger, []) == 2


def test_a_missing_ledger_is_refused_never_read_as_no_match(board, tmp_path, monkeypatch, capsys):
    missing = tmp_path / "residual-findings.md"
    with pytest.raises(FileNotFoundError):
        board.search_residuals(["token"], missing)
    assert _search(board, monkeypatch, missing, ["token"]) == 2
    captured = capsys.readouterr()
    assert "cannot search" in captured.err
    assert "No ledger heading" not in captured.out


def _archived(tmp_path):
    """The oldest finding and a middle one in two archives, the newest in the working file."""
    archives = tmp_path / "docs" / "ledger"
    archives.mkdir(parents=True)
    for name, entries in (
        ("R-0001-R-0002.md", ((1, "The oldest token leak"), (2, "A heart is dropped"))),
        ("R-0003-R-0004.md", ((3, "A middle token expiry"), (4, "Sync reads nothing"))),
    ):
        (archives / name).write_text(
            "# Residual findings, archived\n"
            + "".join(f"\n---\n\n## R-{n}. {title}\n\nFound: U{n}.\n" for n, title in entries)
        )
    ledger = tmp_path / "docs" / "residual-findings.md"
    ledger.write_text("# Residual findings\n\n---\n\n## R-5. The newest token refresh\n\nBody.\n")
    return ledger


def test_a_search_reads_every_archive_and_says_where_each_hit_is(board, tmp_path, monkeypatch, capsys):
    ledger = _archived(tmp_path)
    hits, _ = board.search_residuals(["TOKEN"], ledger)
    assert [(number, path.name) for number, _, path in hits] == [
        (5, "residual-findings.md"), (3, "R-0003-R-0004.md"), (1, "R-0001-R-0002.md"),
    ]
    assert _search(board, monkeypatch, ledger, ["token"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "R-5. The newest token refresh  (docs/residual-findings.md)",
        "R-3. A middle token expiry  (docs/ledger/R-0003-R-0004.md)",
        "R-1. The oldest token leak  (docs/ledger/R-0001-R-0002.md)",
    ]
    assert board.residual_titles(ledger) == {
        1: "The oldest token leak", 2: "A heart is dropped", 3: "A middle token expiry",
        4: "Sync reads nothing", 5: "The newest token refresh",
    }


# U1191: a new residual naming what an open entry already names is warned on.


def _entry(number: int, body: str, closed: bool = False) -> str:
    shut = "**Closed 2026-12-20, by a later unit.** Done.\n\n" if closed else ""
    return f"\n---\n\n## R-{number}. Entry {number}\n\n**Found:** U{number}.\n\n{shut}{body}\n"


def _ledger(*entries: str) -> str:
    return "# Residual findings\n" + "".join(entries)


def _new(title: str, body: str) -> str:
    return f"---\ntitle: {title}\nfound: at a review, U1, 2026-12-22.\n---\n\n{body}\n"


def test_a_new_entry_naming_an_open_entrys_test_is_warned_once(board):
    test = "tests/test_x.py::test_y"
    ledger = _ledger(_entry(4, f"Kills `{test}` and `test_y`."), _entry(5, "Unrelated `a_b`."))
    rows = board.shared_identifiers([(9, _new("New", f"Names `{test}` and `test_y()`."))], [ledger])
    assert rows == [(9, "test_y", 4, "Entry 4"), (9, test, 4, "Entry 4")]
    lines = board.overlap_lines(rows, lambda key: f"R-{key}")
    assert lines == [f"R-9 names `test_y`, `{test}`, as R-4 does: Entry 4"]


def test_a_closed_entry_and_a_common_identifier_are_never_warned_on(board):
    closed = _ledger(_entry(4, "Names `mod.func`.", closed=True))
    assert board.shared_identifiers([(9, "Names `mod.func`.")], [closed]) == []
    six = _ledger(*(_entry(n, "Names `jobs.drive`.") for n in range(1, 7)))
    assert board.shared_identifiers([(9, "Names `jobs.drive`.")], [six]) == []
    five = _ledger(*(_entry(n, "Names `jobs.drive`.") for n in range(1, 6)))
    assert len(board.shared_identifiers([(9, "Names `jobs.drive`.")], [five])) == 5
    # Every file of the ledger counts toward the cap, the archives included.
    split = [_ledger(*(_entry(n, "`jobs.drive`") for n in range(1, 4))),
             _ledger(*(_entry(n, "`jobs.drive`") for n in range(4, 7)))]
    assert board.shared_identifiers([(9, "Names `jobs.drive`.")], split) == []


@pytest.mark.parametrize(
    ("span", "named"),
    [
        ("crate sync land", None),
        ("jobs.drive now", None),
        ("land_residuals --land", None),
        ("apply", None),
        ("README.md", None),
        ("docs/METHOD.md", None),
        ("--known-failures", None),
        ("v0.24.0", None),
        ("land_residuals()", "land_residuals"),
        ("Class.method", "Class.method"),
        ("_private", "_private"),
        ("test_thing", "test_thing"),
        ("scripts/board.py", "scripts/board.py"),
        ("src/cratekit/x.py::f", "src/cratekit/x.py::f"),
        ("tests/test_x.py", "tests/test_x.py"),
    ],
)
def test_only_a_whole_span_shaped_as_a_test_or_symbol_is_an_identifier(board, span, named):
    assert board.identifiers(f"See `{span}` here.") == (set() if named is None else {named})


def test_two_waiting_files_sharing_a_symbol_warn_on_each_other(board):
    rows = board.shared_identifiers(
        [("u1-a.md", _new("First", "In `pair.plan`.")), ("u1-b.md", _new("Second", "`pair.plan`"))],
        [_ledger(_entry(4, "Nothing named."))],
    )
    assert rows == [("u1-b.md", "pair.plan", "u1-a.md", "First")]


def _listing(board, monkeypatch, tmp_path, ledger_text, files):
    ledger = tmp_path / "residual-findings.md"
    if ledger_text is not None:
        ledger.write_text(ledger_text)
    folder = tmp_path / "residuals"
    folder.mkdir()
    for name, text in files.items():
        (folder / name).write_text(text)
    monkeypatch.setattr(board, "LEDGER", ledger)
    monkeypatch.setattr(board, "RESIDUALS_DIR", folder)
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    code = board.cmd_residuals(SimpleNamespace(land=False))
    assert {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()} == before
    return code


def test_the_listing_prints_the_warnings_and_writes_nothing(board, monkeypatch, tmp_path, capsys):
    files = {"u1-a.md": _new("A new one", "Kills `tests/test_x.py::test_y`.")}
    ledger = _ledger(_entry(4, "Kills `tests/test_x.py::test_y`."))
    assert _listing(board, monkeypatch, tmp_path, ledger, files) == 0
    out = capsys.readouterr().out
    assert "docs/residuals/u1-a.md names `tests/test_x.py::test_y`, as R-4 does: Entry 4" in out
    assert out.rstrip().endswith("before the merge.")


def test_a_listing_with_no_overlap_prints_no_warning(board, monkeypatch, tmp_path, capsys):
    files = {"u1-a.md": _new("A new one", "Kills `tests/test_z.py`.")}
    assert _listing(board, monkeypatch, tmp_path, _ledger(_entry(4, "`a.b`")), files) == 0
    assert "names" not in capsys.readouterr().out


def test_a_missing_or_unreadable_ledger_refuses_never_reads_as_no_overlap(
    board, monkeypatch, tmp_path, capsys
):
    gone = tmp_path / "gone"
    gone.mkdir()
    assert _listing(board, monkeypatch, gone, None, {"u1-a.md": _new("A new one", "`a.b`")}) == 2
    assert "no residual ledger at" in capsys.readouterr().err
    with pytest.raises(FileNotFoundError, match="no residual ledger"):
        board.ledger_texts(tmp_path / "nowhere.md")
    ledger = tmp_path / "residual-findings.md"
    ledger.write_text(_ledger())
    (tmp_path / "ledger").mkdir()
    (tmp_path / "ledger" / "R-0001-R-0002.md").write_bytes(b"\xff\xfe not text")
    with pytest.raises(OSError, match="R-0001-R-0002.md"):
        board.ledger_texts(ledger)
