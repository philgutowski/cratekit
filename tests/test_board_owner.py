"""`scripts/board.py` reads the owner's comments and the owner's cards, and no others (U1221).

Who wrote a row is the field GitHub sends on it, so each case serves one text
twice, the owner's and another's, and expects two answers. Names are made up.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from tests.test_board_cloud import _mine, _theirs, _wire
from tests.test_board_reads import RESIDUAL, _fake_gh, issue
from tests.test_board_reads import board as board  # noqa: PLC0414

OTHERS = ("NONE", "CONTRIBUTOR", "COLLABORATOR", "MEMBER", "owner", None)


def _by(comment: dict, association: str | None) -> dict:
    """The same comment as another account wrote it."""
    return {**comment, "author_association": association}


def _cloud(board, monkeypatch, capsys, comments, issues=None) -> str:
    _wire(board, monkeypatch, issues or [issue(1, "U1: a card")], {1: comments})
    assert board.cmd_cloud(SimpleNamespace(lanes=None)) == 0
    return capsys.readouterr().out


@pytest.mark.parametrize("other", OTHERS)
@pytest.mark.parametrize(
    ("earlier", "last", "owners", "without"),
    [
        ([], _mine("## Started", 1), "underway", "ready"),
        ([_mine("## Brainstorm", 3)], _theirs("B, please", 1), "answered", "waiting-on-phillip"),
        ([_mine("## Brainstorm", 3)], _mine("## Answer from Phillip", 1), "answered",
         "waiting-on-phillip"),
        ([_mine("## Started", 3)], _mine("## Landed", 1), "landed-open", "underway"),
    ],
)
def test_one_text_under_two_authors_gives_two_answers(
    board, monkeypatch, capsys, earlier, last, owners, without, other
):
    assert f"#1    {owners} " in _cloud(board, monkeypatch, capsys, [*earlier, last]) + " "
    out = _cloud(board, monkeypatch, capsys, [*earlier, _by(last, other)])
    assert f"#1    {without} " in out, out
    assert "Comments set aside" in out and "#1 (1)" in out, out


def test_a_comment_with_no_author_field_is_set_aside(board, monkeypatch):
    bare = {k: v for k, v in _mine("## Started", 1).items() if k != "author_association"}
    _wire(board, monkeypatch, [], {1: [bare]})
    assert board.load_comments(1) == ([], 1)


def test_comments_past_the_first_page_are_read_and_counted(board, monkeypatch):
    rows = [_mine("## Progress", 300 - n) for n in range(204)] + [_mine("## Landed", 1)]
    rows[150] = _by(rows[150], "NONE")
    fake = _wire(board, monkeypatch, [], {1: rows})
    kept, aside = board.load_comments(1)
    assert (len(kept), aside) == (204, 1)
    assert board.comment_heading(kept[-1]["body"]) == "landed"
    pages = [call[1] for call in fake.calls if "/comments" in call[1]]
    assert [page.split("?")[1] for page in pages] == [f"per_page=100&page={n}" for n in (1, 2, 3)]


def test_a_card_with_only_others_comments_is_ready_and_says_so(board, monkeypatch, capsys):
    out = _cloud(board, monkeypatch, capsys,
                 [_by(_mine("## Started", 2), "NONE"), _by(_theirs("hello", 1), None)])
    assert "#1    ready " in out and "#1 (2)" in out, out


def test_the_queue_says_nothing_of_comments_set_aside_when_there_are_none(
    board, monkeypatch, capsys
):
    assert "Comments set aside" not in _cloud(board, monkeypatch, capsys, [_mine("## Progress", 1)])


def test_comments_prints_the_owners_oldest_first_and_counts_the_rest(board, monkeypatch, capsys):
    newer, older = _theirs("the newer note", 1), _mine("## Started", 5)
    _wire(board, monkeypatch, [], {7: [newer, _by(_theirs("Phillip says B", 3), "NONE"), older]})
    monkeypatch.setattr("sys.argv", ["board.py", "comments", "7"])
    assert board.main() == 0
    out = capsys.readouterr().out
    assert out.index(f"--- {older['created_at']}\n## Started") < out.index(
        f"--- {newer['created_at']}\nthe newer note")
    assert "Phillip says B" not in out
    assert out.endswith("#7: 2 comment(s) by the repository's owner, 1 set aside.\n"), out


@pytest.mark.parametrize("label", ["unit", RESIDUAL])
def test_a_card_someone_else_opened_is_listed_with_why_and_never_offered(
    board, monkeypatch, capsys, label
):
    cards = [issue(1, "U1: someone else's", labels=(label,), by="sam-example"),
             issue(2, "U2: the owner's", labels=(label,))]
    out = _cloud(board, monkeypatch, capsys, [], cards)
    assert "#1    not-owners " in out and board.NOT_OWNERS in out, out
    assert "The cloud may take (1):" in out and "Take #2 (ready)" in out, out


def test_a_card_with_no_author_field_is_nobodys_to_take(board, monkeypatch, capsys):
    bare = {k: v for k, v in issue(1, "U1: bare").items() if k != "author_association"}
    out = _cloud(board, monkeypatch, capsys, [], [bare])
    assert "#1    not-owners " in out and "Nothing for the cloud to take" in out, out


def test_someone_elses_attended_card_and_one_with_no_mark_are_not_the_owners(board):
    others = issue(1, "U1: a", labels=("unit", "attended"), by="sam-example")
    bare = {k: v for k, v in issue(2, "U2: b").items() if k != "owners"}
    graph = board.build_graph([others, bare])
    assert [board.cloud_state(graph[n], [])[0] for n in (1, 2)] == ["not-owners"] * 2


def _local(board, monkeypatch, issues):
    """The other read, `gh issue list`, which names the opener by login."""
    monkeypatch.setattr(board, "gh", _fake_gh(issues, []))


def test_the_other_read_tells_the_owner_by_login(board, monkeypatch):
    rows = [issue(1, "U1: a", by="owner"), issue(2, "U2: b", by="Owner"),
            issue(3, "U3: c", by="sam-example"), {**issue(4, "U4: d"), "author": None}]
    _local(board, monkeypatch, rows)
    assert [row["owners"] for row in board.load_issues()] == [True, True, False, False]


def test_next_start_show_and_local_leave_someone_elses_card_alone(board, monkeypatch, capsys):
    rows = [issue(1, "U1: someone else's", by="sam-example", body="**Depends on:** none\n\nDo it."),
            issue(2, "U2: the owner's", body="**Depends on:** none\n\nThe brief."),
            issue(3, "A3: someone else's", labels=("attended",), by="sam-example")]
    _local(board, monkeypatch, rows)
    assert board.cmd_next(None) == 0
    out = capsys.readouterr().out
    assert "Take #2." in out and "(1 units)" in out, out
    assert board.NOT_OWNERS in out and "  #1 " in out, out
    with pytest.raises(board.Fail, match="not opened by the repository's owner"):
        board.cmd_start(SimpleNamespace(number=1))
    assert board.cmd_show(SimpleNamespace(number=1)) == 1
    out = capsys.readouterr().out
    assert "Do it." not in out and board.NOT_OWNERS in out, out
    assert board.cmd_show(SimpleNamespace(number=2)) == 0
    assert "The brief." in capsys.readouterr().out
    assert board.cmd_local(None) == 0
    out = capsys.readouterr().out
    assert "#3" in out and board.NOT_OWNERS in out and "Nothing waits on your Mac." in out, out
