"""R-2650: ``crate sync removed`` offers only a person's removal, never the service's edit.

U1112's reading of a pair, shared with the removal offer: a removed track whose
row's ISRC a playlist it was taken off lists again was relinked by the service,
one whose release the catalogue no longer offers, or cannot say, was withdrawn,
and either is kept and named; a track the catalogue still offers is offered as
before. Driven end to end on ``tests/test_sync_removed.py``'s landed pass, with
the fake catalogue and the fake account, no live service.
"""

from __future__ import annotations

import pytest

from cratekit.acquire import match
from cratekit.core.cause import refuse
from cratekit.core.exit_codes import ExitCode
from cratekit.modules.outbound import account as outbound_account
from cratekit.sync import pair_read, removed, removed_cli
from tests.cli_drive import drive
from tests.test_outbound_workers import _less_work as _less_work  # noqa: PLC0414
from tests.test_sync_removed import (
    DEEP,
    SUNSET,
    VERB,
    Account,
    _apply,
    _by_title,
    _query,
    _row,
    _run,
    _sql,
    isrc_of,
    sunset,
    track,
)
from tests.test_sync_removed import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_sync_removed import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_sync_removed import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_sync_removed import five_landed as five_landed  # noqa: PLC0414
from tests.test_sync_removed import fresh_cache as fresh_cache  # noqa: PLC0414
from tests.test_sync_removed import land as land  # noqa: PLC0414
from tests.test_sync_removed import library as library  # noqa: PLC0414
from tests.test_sync_removed import machine as machine  # noqa: PLC0414
from tests.test_sync_removed import native_library as native_library  # noqa: PLC0414
from tests.test_sync_removed import offline as offline  # noqa: PLC0414
from tests.test_sync_removed import pinned_day as pinned_day  # noqa: PLC0414
from tests.test_sync_removed import silence as silence  # noqa: PLC0414


def _warning(out: dict, code: str) -> str:
    (found,) = [one["message"] for one in out["warnings"] if one["code"] == code]
    return found


def _both_off(monkeypatch) -> Account:
    """New1 and New2 both taken off Sunset Warmup, each listed under its own id."""
    return sunset(monkeypatch, "Held1", "Held2", "Held3")


def test_a_reissue_under_a_new_id_carrying_the_rows_isrc_is_kept_relinked_and_asks_nothing(
    five_landed, monkeypatch
):
    cfg = five_landed
    code = isrc_of("New1")
    _sql(cfg, "UPDATE djmdContent SET ISRC = ? WHERE ID = ?", code, _row(cfg, "New1"))
    account = Account(monkeypatch)
    # The report carried no ISRC, and the new release is named otherwise, so
    # only the row's own ISRC tells the same recording.
    account.lists(
        "pl-a",
        SUNSET,
        [
            track("Held1"),
            track("Held2"),
            track("Held3"),
            track("New2"),
            # Listed hyphenated, which the one fold reads as the same code.
            track("Another Name", track_id="tid-reissue", code=f"{code[:2]}-{code[2:5]}-{code[5:]}"),
        ],
    )

    out = _run()

    answers = _by_title(out)
    assert answers["New1"]["action"] == removed.KEPT
    assert answers["New1"]["why"] == removed.RELINKED
    assert answers["New1"]["kept_by"] == [SUNSET]
    assert out["data"]["totals"][removed.OFFERED] == 0
    assert account.remote.offers_asked == []
    assert "New1" in _warning(out, removed_cli.RELINKED)


def test_a_reissue_is_relinked_by_the_files_isrc_when_the_row_carries_none(
    five_landed, monkeypatch
):
    cfg = five_landed
    code = isrc_of("New1")
    folder = _query(cfg, "SELECT FolderPath FROM djmdContent WHERE ID = ?", _row(cfg, "New1"))[0][0]
    read = pair_read.file_identity
    monkeypatch.setattr(
        pair_read,
        "file_identity",
        lambda config, recorded: (code, "") if recorded == folder else read(config, recorded),
    )
    account = Account(monkeypatch)
    account.lists(
        "pl-a",
        SUNSET,
        [track("Held1"), track("Held2"), track("Held3"), track("New2"),
         track("Another Name", track_id="tid-reissue", code=code)],
    )

    answers = _by_title(_run())

    assert answers["New1"]["why"] == removed.RELINKED
    assert account.remote.offers_asked == []


def test_a_rows_isrc_no_playlist_lists_relinks_nothing(five_landed, monkeypatch):
    cfg = five_landed
    _sql(cfg, "UPDATE djmdContent SET ISRC = ? WHERE ID = ?", isrc_of("New1"), _row(cfg, "New1"))
    account = _both_off(monkeypatch)

    answers = _by_title(_run())

    assert answers["New1"]["action"] == removed.OFFERED
    # Once by the plan, once by the drive the abort answers.
    assert sorted(account.remote.offers_asked) == ["tid-New1", "tid-New1", "tid-New2", "tid-New2"]


def test_a_withdrawn_track_is_kept_and_named_and_a_persons_removal_is_still_offered_and_applied(
    five_landed, monkeypatch
):
    cfg = five_landed
    account = _both_off(monkeypatch)
    account.remote.withdrawn.add("tid-New1")
    kept, taken = _row(cfg, "New1"), _row(cfg, "New2")

    acted, refused = _apply()

    shown = refused["cause"]["detail"]["shown"]
    assert [line for line in shown["offered"] if "New1" in line] == []
    assert any("New2" in line for line in shown["offered"]), shown
    (named,) = shown["kept, the service's edit"]
    assert "New1" in named and removed.WITHDRAWN in named
    answers = _by_title(acted)
    assert answers["New1"]["action"] == removed.KEPT
    assert answers["New1"]["why"] == removed.WITHDRAWN
    assert answers["New1"]["kept_by"] == ["tid-New1"]
    assert answers["New2"]["action"] == removed.OFFERED
    assert "New1" in _warning(acted, removed_cli.WITHDRAWN)
    assert acted["data"]["totals"]["removed"] == 1
    assert _query(cfg, "SELECT COUNT(*) FROM djmdContent WHERE ID = ?", taken) == [(0,)]
    assert _query(cfg, "SELECT COUNT(*) FROM djmdContent WHERE ID = ?", kept) == [(1,)]
    # Each release asked once by each drive's plan; the apply's replan reads
    # the answers its plan was read with and asks nothing again.
    assert sorted(account.remote.offers_asked) == ["tid-New1", "tid-New1", "tid-New2", "tid-New2"]


def test_an_offer_the_catalogue_cannot_tell_is_kept_untold(five_landed, monkeypatch):
    account = _both_off(monkeypatch)
    account.remote.offer_unknown.add("tid-New2")

    out = _run()

    answers = _by_title(out)
    assert answers["New1"]["action"] == removed.OFFERED
    assert answers["New2"]["action"] == removed.KEPT
    assert answers["New2"]["why"] == removed.OFFER_UNTOLD
    assert "New2" in _warning(out, removed_cli.WITHDRAWN)


def test_a_refused_account_offers_nothing_and_is_asked_once(five_landed, monkeypatch):
    _both_off(monkeypatch)
    opened: list[object] = []

    def refused(cfg):
        opened.append(cfg)
        raise refuse("credential-missing", "no streaming provider session is stored")

    monkeypatch.setattr(outbound_account, "resolve", refused)

    code, out = drive(VERB)

    assert code == int(ExitCode.OK), out
    answers = _by_title(out)
    assert {answers[title]["why"] for title in ("New1", "New2")} == {removed.OFFER_UNTOLD}
    assert out["data"]["totals"][removed.OFFERED] == 0
    assert len(opened) == 1
    assert "no streaming provider session is stored" in _warning(out, removed_cli.WITHDRAWN)


def test_a_failed_read_offers_nothing_and_asks_nothing_more(five_landed, monkeypatch):
    account = _both_off(monkeypatch)

    def failing(remote_id: str) -> bool:
        account.remote.offers_asked.append(remote_id)
        raise refuse("catalogue-unreachable", "the provider did not answer")

    monkeypatch.setattr(account.remote, "track_offered", failing)

    code, out = drive(VERB)

    assert code == int(ExitCode.OK), out
    answers = _by_title(out)
    assert {answers[title]["why"] for title in ("New1", "New2")} == {removed.OFFER_UNTOLD}
    assert account.remote.offers_asked == ["tid-New1"]
    assert "the provider did not answer" in _warning(out, removed_cli.WITHDRAWN)


def test_nothing_is_asked_while_a_synced_playlist_is_not_read_whole(five_landed, monkeypatch):
    account = Account(monkeypatch)
    account.lists(
        "pl-a", SUNSET, [track("Held1"), track("Held2"), track("Held3")], declared=9
    )

    out = _run()

    assert out["data"]["totals"]["partial"] is True
    assert account.remote.offers_asked == []


def test_a_removal_kept_by_a_partial_read_asks_nothing(land, monkeypatch):
    land(also={"pl-b": (DEEP, ("New3",))})
    account = Account(monkeypatch)
    account.remote.withdrawn.add("tid-New1")
    # New1 is off Sunset Warmup, read whole; Deep Cuts is short, so nothing is offered.
    account.lists("pl-a", SUNSET, [track("Held1"), track("Held2"), track("Held3"), track("New2")])
    account.lists("pl-b", DEEP, [track("New3")], declared=4)

    answers = _by_title(_run())

    assert answers["New1"]["why"] == removed.PARTIAL_READ
    assert account.remote.offers_asked == []


def test_a_track_never_listed_with_an_id_is_kept_untold_and_asks_nothing():
    offers = removed.Offers(lambda: pytest.fail("no account is opened for a track with no id"))
    held = removed._Reached(content_id="1", file="", artist="Probe", title="New1")
    held.wanted.append(match.Wanted(artist="Probe", title="New1"))
    offered = removed.Answer(answer=removed.OFFERED, why="", artist="Probe", title="New1")

    answer = removed._by_the_service(
        None, offered, held, reads={}, names={}, codes={}, offers=offers  # type: ignore[arg-type]
    )

    assert (answer.answer, answer.why, answer.kept_by) == (removed.KEPT, removed.OFFER_UNTOLD, ())


def test_offers_remembers_each_answer_and_reads_only_a_bool_as_an_answer():
    asked: list[str] = []

    class Remote:
        def track_offered(self, remote_id: str):
            asked.append(remote_id)
            return {"a": True, "b": False}.get(remote_id, "yes")

    opened: list[Remote] = []

    def opening() -> Remote:
        opened.append(Remote())
        return opened[-1]

    offers = removed.Offers(opening)

    assert [offers("a"), offers("b"), offers("c"), offers("a")] == [True, False, None, True]
    assert asked == ["a", "b", "c"]
    assert len(opened) == 1
    assert offers.failed == ""


def test_offers_after_a_failure_answers_none_without_asking():
    asked: list[str] = []

    class Remote:
        def track_offered(self, remote_id: str):
            asked.append(remote_id)
            raise refuse("catalogue-unreachable", "down")

    offers = removed.Offers(Remote)

    assert [offers("a"), offers("b")] == [None, None]
    assert asked == ["a"]
    assert offers.failed == "down"


def _reached(*refs: str, accounts: tuple[str, ...] = ("pl-a",)) -> removed._Reached:
    held = removed._Reached(content_id="1", file="", artist="Probe", title="New1")
    held.accounts.extend(accounts)
    held.wanted.extend(match.Wanted(artist="Probe", title="New1", ref=ref) for ref in refs)
    return held


def _asking(withdrawn: set[str]) -> tuple[removed.Offers, list[str]]:
    asked: list[str] = []

    class Remote:
        def track_offered(self, remote_id: str) -> bool:
            asked.append(remote_id)
            return remote_id not in withdrawn

    return removed.Offers(Remote), asked


OFFERED = removed.Answer(answer=removed.OFFERED, why="", artist="Probe", title="New1")


def test_a_row_reached_under_two_releases_is_kept_when_the_second_is_withdrawn():
    offers, asked = _asking({"222"})

    answer = removed._by_the_service(
        None, OFFERED, _reached("111", "222"), reads={}, names={}, codes={}, offers=offers  # type: ignore[arg-type]
    )

    assert (answer.answer, answer.why, answer.kept_by) == (removed.KEPT, removed.WITHDRAWN, ("222",))
    assert asked == ["111", "222"]


def test_a_relink_on_the_second_playlist_a_row_was_taken_off_keeps_it():
    code = isrc_of("New1")
    reads = {
        "pl-a": removed.Listing(account="pl-a", name=SUNSET, state=removed.READ),
        "pl-b": removed.Listing(
            account="pl-b", name="Deep Cuts", state=removed.READ, isrcs=frozenset({code})
        ),
    }
    offers, asked = _asking(set())

    answer = removed._by_the_service(
        None,  # type: ignore[arg-type]
        OFFERED,
        _reached("111", accounts=("pl-a", "pl-b")),
        reads=reads,
        names={},
        codes={"1": code},
        offers=offers,
    )

    assert (answer.answer, answer.why, answer.kept_by) == (
        removed.KEPT,
        removed.RELINKED,
        ("Deep Cuts",),
    )
    assert asked == []
