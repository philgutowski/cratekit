"""U1166: ``intake missing --list`` on a tracklist offers only the rows ``export set`` left out.

Through the real dispatcher, with the catalogue and the account faked as the
export set suite fakes them; nothing reaches a provider.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from cratekit.acquire import listdoc, match
from cratekit.core import review
from cratekit.core.exit_codes import ExitCode
from cratekit.export import set_left_out
from cratekit.intake import candidates
from cratekit.modules.outbound import account as account_module
from cratekit.modules.outbound import ledger
from tests.cli_drive import drive
from tests.test_export_set import FIVE, NAME, ROWS, _built, _tracklist, _tracks
from tests.test_export_set import account as account  # noqa: PLC0414 - fixture
from tests.test_intake_missing_search import Hit
from tests.test_label_workers import installed as installed  # noqa: PLC0414 - fixture
from tests.test_outbound_stale_count import lagged, said_stale


def _missing(path: Path, *extra: str) -> dict:
    code, envelope = drive(["intake", "missing", "--list", str(path), *extra])
    assert code == int(ExitCode.OK), envelope
    return envelope


def _summary(envelope: dict) -> dict:
    return envelope["data"]["summary"]


def _check(envelope: dict, key: str) -> dict:
    (found,) = [c for c in envelope["data"]["checks"] if c["key"].endswith(f".{key}")]
    return found


def _listed(summary: dict) -> list[str]:
    if not summary["list"]:
        return []
    return [t["id"] for t in json.loads(Path(summary["list"]).read_text())["tracks"]]


def _two_exact(row: tuple[str, str], *ids: str) -> list[Hit]:
    return [Hit(one, *row) for one in ids]


def _open_item(cfg, row: tuple[str, str], *ids: str) -> str:
    """An item an earlier ``intake missing`` opened for ``row``, offering ``ids``."""
    (wanted,) = match.read_text_lines(f"{row[0]} - {row[1]}\n")
    answer = candidates.read_answer(wanted, tuple(_two_exact(row, *ids)))
    with review.open_store(cfg) as items:
        offered = candidates.propose(items, wanted, answer, handler_key="intake.missing")
    assert offered.state == candidates.OFFERED, offered
    return offered.item_id


def _item(cfg, item_id: str) -> review.Item:
    with review.open_store(cfg) as items:
        return review.get(items, item_id)


def _playlist(held) -> list[str]:
    (playlist,) = held.playlists
    return held.playlists[playlist]


@pytest.fixture
def built(account):
    """The five row set built: four matched, recorded and on the playlist, the fifth unmatched."""
    cfg, fake, held = account
    path = _tracklist(cfg)
    _built(path)
    assert _playlist(held) == ["tid-1", "tid-2", "tid-3", "tid-4"]
    fake.searched_for.clear()
    return cfg, fake, held, path


def test_three_recorded_on_the_playlist_are_skipped_and_two_offered(built):
    cfg, fake, held, path = built
    _playlist(held).remove("tid-4")
    fake.searches[ROWS[3]] = _two_exact(ROWS[3], "tid-4", "tid-4b")
    fake.searches[FIVE] = _two_exact(FIVE, "tid-5a", "tid-5b")
    envelope = _missing(path)
    summary = _summary(envelope)
    assert (summary["on_set"], summary["candidates_offered"], summary["written"]) == (3, 2, 0)
    offered = [(one["title"], one["state"]) for one in summary["rows"]]
    assert offered == [("Title Four", candidates.OFFERED), ("Title Five", candidates.OFFERED)]
    said = _check(envelope, "on-set")
    assert said["status"] == "info"
    assert f"3 row(s) {NAME!r} already holds" in said["detail"]
    assert summary["on_set_name"] == NAME


def test_a_recorded_track_taken_off_by_hand_is_offered_again(built):
    cfg, _fake, held, path = built
    _playlist(held).remove("tid-2")
    summary = _summary(_missing(path))
    assert summary["on_set"] == 3
    assert _listed(summary) == ["tid-2"]


def test_a_track_on_the_playlist_the_set_never_recorded_is_not_skipped(built):
    cfg, fake, held, path = built
    # The fifth row's track was put there by hand: never this set's match.
    _playlist(held).append("tid-5")
    fake.searches[FIVE] = [Hit("tid-5", *FIVE)]
    summary = _summary(_missing(path))
    assert summary["on_set"] == 4
    assert _listed(summary) == ["tid-5"]


def test_an_old_open_item_for_a_matched_row_is_closed_as_that_match(built):
    cfg, fake, held, path = built
    item_id = _open_item(cfg, ROWS[0], "tid-1", "tid-1x")
    fake.searches[FIVE] = [Hit("tid-5", *FIVE)]
    summary = _summary(_missing(path))
    assert summary["on_set"] == 4 and summary["on_set_closed"] == [item_id]
    closed = _item(cfg, item_id)
    assert (closed.verdict, closed.option, closed.actor) == (
        review.Verdict.ACCEPTED, "tid-1", set_left_out.ACTOR)
    # The set's next run reads the row as the same track, not as waiting.
    rerun = _tracks(_built(path, "abort"))
    assert (rerun[0]["id"], rerun[0]["how"], rerun[0]["action"]) == ("tid-1", "accepted", "already")


def test_an_open_item_not_offering_the_matched_track_is_left_open_and_said(built):
    cfg, fake, held, path = built
    item_id = _open_item(cfg, ROWS[0], "tid-1x", "tid-1y")
    fake.searches[FIVE] = [Hit("tid-5", *FIVE)]
    envelope = _missing(path)
    summary = _summary(envelope)
    assert summary["on_set"] == 4 and summary["on_set_left_open"] == [item_id]
    assert summary["on_set_closed"] == []
    assert _item(cfg, item_id).verdict is None
    assert item_id in _check(envelope, "on-set")["detail"]


def test_a_rejected_row_is_offered_as_before(built):
    cfg, fake, held, path = built
    item_id = _open_item(cfg, ROWS[0], "tid-1", "tid-1x")
    with review.open_store(cfg) as items:
        review.resolve(items, item_id, review.Verdict.REJECTED, actor="a-person")
    fake.searches[FIVE] = [Hit("tid-5", *FIVE)]
    summary = _summary(_missing(path))
    assert summary["on_set"] == 3
    assert [one["state"] for one in summary["rows"]] == [candidates.REJECTED, candidates.LISTED]


def test_a_tracklist_with_no_recorded_set_asks_the_account_nothing(account, monkeypatch):
    cfg, fake, _held = account

    def never(cfg):
        raise AssertionError("no recorded set, so the account is never asked")

    monkeypatch.setattr(account_module, "resolve", never)
    path = _tracklist(cfg)
    envelope = _missing(path)
    summary = _summary(envelope)
    assert (summary["on_set"], summary["written"], summary["unfound"]) == (0, 4, 1)
    assert _listed(summary) == ["tid-1", "tid-2", "tid-3", "tid-4"]
    assert fake.searched_for == list(ROWS)
    assert ledger.set_playlist(cfg, NAME) is None
    assert _check(envelope, "on-set")["detail"] == f"no set playlist is recorded under {NAME!r}"


def test_a_set_made_under_another_name_is_read_by_set(account):
    cfg, fake, held = account
    path = _tracklist(cfg, name="typed tracklist.txt")
    _built(path, "apply", "--name", NAME)
    fake.searches[FIVE] = [Hit("tid-5", *FIVE)]
    assert _summary(_missing(path))["on_set"] == 0
    summary = _summary(_missing(path, "--set", NAME))
    assert summary["on_set"] == 4 and summary["on_set_name"] == NAME


def test_the_ledger_is_read_and_never_written(built):
    cfg, fake, held, path = built
    _open_item(cfg, ROWS[0], "tid-1", "tid-1x")
    fake.searches[FIVE] = [Hit("tid-5", *FIVE)]
    before = ledger._load(cfg)
    _missing(path)
    assert ledger._load(cfg) == before


def test_a_row_answered_in_review_with_the_sets_track_is_skipped_and_left_as_answered(built):
    cfg, fake, held, path = built
    item_id = _open_item(cfg, ROWS[0], "tid-1", "tid-1x")
    with review.open_store(cfg) as items:
        review.resolve(items, item_id, review.Verdict.ACCEPTED, option="tid-1", actor="a-person")
    fake.searches[FIVE] = [Hit("tid-5", *FIVE)]
    summary = _summary(_missing(path))
    assert summary["on_set"] == 4 and summary["on_set_closed"] == []
    assert _item(cfg, item_id).actor == "a-person"


def test_export_set_alone_still_reads_an_open_item_as_waiting(built):
    cfg, fake, held, path = built
    _open_item(cfg, ROWS[0], "tid-1", "tid-1x")
    first = _tracks(_built(path, "abort"))[0]
    assert first["action"] == "unmatched" and first["id"] in (None, "")


def test_the_rows_a_set_left_out_with_no_route_still_say_the_skip(built):
    # The fifth row has no search hit, as when export set left it out.
    cfg, _fake, _held, path = built
    item_id = _open_item(cfg, ROWS[0], "tid-1", "tid-1x")
    envelope = _missing(path)
    summary = _summary(envelope)
    assert (summary["on_set"], summary["written"], summary["unfound"]) == (4, 0, 1)
    assert summary["on_set_closed"] == [item_id]
    assert envelope["outcome"] == "no_op"
    assert _check(envelope, "unfound")["status"] == "fail"
    assert "4 missing track(s) of this list are on the set playlist" in _check(
        envelope, "written")["detail"]


def test_a_bad_out_is_refused_before_the_account_and_closes_nothing(built, monkeypatch, tmp_path):
    cfg, fake, _held, path = built
    item_id = _open_item(cfg, ROWS[0], "tid-1", "tid-1x")

    def never(cfg):
        raise AssertionError("a bad --out spends no lookup")

    monkeypatch.setattr(account_module, "resolve", never)
    blocked = tmp_path / "a-file"
    blocked.write_text("", encoding="utf-8")
    code, _envelope = drive(["intake", "missing", "--list", str(path), "--out", str(blocked)])
    assert code != int(ExitCode.OK)
    assert fake.searched_for == [] and _item(cfg, item_id).verdict is None


def test_a_later_search_failure_closes_no_item(built):
    cfg, fake, _held, path = built
    item_id = _open_item(cfg, ROWS[0], "tid-1", "tid-1x")
    fake.searches[FIVE] = [Hit("tid-5", *FIVE)]
    real = fake.search_tracks

    def failing(artist, title, **kwargs):
        if fake.searched_for.count(FIVE) >= 1 and (artist, title) == FIVE:
            raise RuntimeError("the provider went away")
        return real(artist, title, **kwargs)

    fake.search_tracks = failing
    code, _envelope = drive(["intake", "missing", "--list", str(path)])
    assert code != int(ExitCode.OK)
    assert _item(cfg, item_id).verdict is None


def test_a_set_name_that_names_no_recorded_set_is_refused(built):
    _cfg, _fake, _held, path = built
    code, envelope = drive(["intake", "missing", "--list", str(path), "--set", "No Such Set"])
    assert code == int(ExitCode.PRECONDITION), envelope
    assert "No Such Set" in envelope["cause"]["message"]


def test_set_without_list_is_refused(built):
    code, envelope = drive(["intake", "missing", "--job", "J1", "--set", NAME])
    assert code == int(ExitCode.PRECONDITION), envelope
    assert "--set" in envelope["cause"]["message"]


def test_an_account_whose_playlist_cannot_be_read_refuses_with_nothing_written(built):
    cfg, fake, held, path = built
    item_id = _open_item(cfg, ROWS[0], "tid-1", "tid-1x")

    def unreadable(playlist_id):
        raise RuntimeError("the account went away")

    held.playlist_tracks = unreadable
    code, envelope = drive(["intake", "missing", "--list", str(path)])
    assert code != int(ExitCode.OK), envelope
    assert envelope["cause"]["detail"]["name"] == NAME
    assert _item(cfg, item_id).verdict is None


def test_a_list_that_cannot_be_written_closes_no_item(built, monkeypatch):
    cfg, fake, _held, path = built
    item_id = _open_item(cfg, ROWS[0], "tid-1", "tid-1x")
    fake.searches[FIVE] = [Hit("tid-5", *FIVE)]

    def full(*args, **kwargs):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(listdoc, "write", full)
    code, _envelope = drive(["intake", "missing", "--list", str(path)])
    assert code != int(ExitCode.OK)
    assert _item(cfg, item_id).verdict is None


def test_a_set_playlist_served_stale_offers_nothing_and_names_this_verb(built, monkeypatch):
    """R-2966. A row the set holds is not offered again from a read that left it out."""
    cfg, _fake, held, path = built
    lagged(cfg, monkeypatch, held, "pl-1", before=58 - len(_playlist(held)))
    code, refused = drive(["intake", "missing", "--list", str(path)])
    assert code == int(ExitCode.UPSTREAM_UNAVAILABLE), refused
    said_stale(refused["cause"], "run crate intake missing again")
    with review.open_store(cfg) as items:
        assert not list(review.list_items(items))
