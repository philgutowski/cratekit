"""What :func:`cratekit.write.filing.read` says a filing would write (U1194), over a fake
database that answers the three lookups it makes. D1 applies: every name is made up."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from cratekit.core import rb_writer
from cratekit.write import filing, numbers

ROOT = "root"


class _Db:
    """Two folders of one name, a playlist in each, and what each playlist holds."""

    def __init__(self, songs: dict[str, list[tuple[str, bool]]]) -> None:
        self.songs, self.reads = songs, []
        self.nodes = [
            SimpleNamespace(ID="f1", Name="Bucket", ParentID=ROOT, folder=True),
            SimpleNamespace(ID="f2", Name="Bucket", ParentID=ROOT, folder=True),
            SimpleNamespace(ID="f3", Name="Bucket", ParentID="elsewhere", folder=True),
            *(
                SimpleNamespace(ID=one, Name="Sub", ParentID=f"f{one[-1]}", folder=False)
                for one in songs
            ),
        ]

    def get_playlist(self, Name):  # noqa: N803 - the binding's own keyword
        return [one for one in self.nodes if one.Name == Name]

    def get_playlist_songs(self, PlaylistID):  # noqa: N803
        self.reads.append(PlaylistID)
        return [SimpleNamespace(ContentID=row, removed=gone) for row, gone in self.songs[PlaylistID]]


@pytest.fixture(autouse=True)
def seen(monkeypatch) -> list:
    asked: list = []
    monkeypatch.setattr(rb_writer, "is_folder", lambda row: row.folder)
    monkeypatch.setattr(rb_writer, "membership_removed", lambda song: song.removed)
    monkeypatch.setattr(numbers, "held_moves", lambda _db, into: asked.append(sorted(into)) or ())
    return asked


def _read(db: _Db, *wanted: tuple[str | None, str]) -> list[str]:
    found = filing.read(db, tree_id="tree", root_id=ROOT, wanted=[
        filing.Wanted("Bucket", "Sub", f"/x/{row}", row, why) for row, why in wanted
    ])
    return [line[3] for line in found.lines]


def test_a_row_every_playlist_holds_is_already_there_and_closes_no_gap(seen):
    db = _Db({"p1": [("a", False)], "p2": [("a", False)], "p3": []})
    assert _read(db, ("a", "")) == [filing.HELD]
    assert seen == [[]]


def test_a_row_one_twin_lacks_or_holds_removed_is_a_new_membership(seen):
    assert _read(_Db({"p1": [("a", False)], "p2": []}), ("a", "")) == [filing.ADDS]
    assert _read(_Db({"p1": [("a", True)]}), ("a", "")) == [filing.ADDS]
    assert seen == [["p1", "p2"], ["p1"]]


def test_a_file_with_no_row_says_why_and_each_playlist_is_read_once():
    db = _Db({"p1": [("a", False)]})
    assert _read(db, (None, "unmatched"), ("a", ""), ("b", ""), ("c", "")) == [
        "unmatched", filing.HELD, filing.ADDS, filing.ADDS,
    ]
    assert db.reads == ["p1"]
