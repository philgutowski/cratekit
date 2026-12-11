"""R-2650: ``crate sync removed`` offers only a person's removal, never the service's edit.

U1112's reading of a pair, shared with the removal offer: a removed track whose
row's ISRC a playlist it was taken off lists again was relinked by the service,
one whose release the catalogue no longer offers, or cannot say, was withdrawn,
and either is kept and named; a track the catalogue still offers is offered as
before. Driven end to end on ``tests/test_sync_removed.py``'s landed pass, with
the fake catalogue and the fake account, no live service. R-2653: a release kept
so on the catalogue's own answer is recorded and kept on every later run unasked.
"""

from __future__ import annotations

import dataclasses
import json

import pytest

from cratekit.acquire import match
from cratekit.core import config
from cratekit.core.cause import CratekitError, refuse
from cratekit.core.exit_codes import ExitCode
from cratekit.modules.outbound import account as outbound_account
from cratekit.sync import pair_read, removed, removed_cli, removed_withdrawn
from tests._sync_builders import failed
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
    # the answers its plan was read with and asks nothing again, and the
    # acting drive reads the withdrawal its first drive recorded (R-2653).
    assert sorted(account.remote.offers_asked) == ["tid-New1", "tid-New2", "tid-New2"]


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


# ---------------------------------------------------------------------------
# R-2653. What was kept as the service's edit is kept on every later run.
# ---------------------------------------------------------------------------


def _withdrawn_record() -> dict[str, removed_withdrawn.Kept]:
    return removed_withdrawn.WithdrawnRecord(config.load()).read()


def test_a_track_kept_withdrawn_stays_kept_unasked_once_the_catalogue_offers_it_again(
    five_landed, monkeypatch
):
    account = _both_off(monkeypatch)
    account.remote.withdrawn.add("tid-New1")

    first = _run()

    assert _by_title(first)["New1"]["why"] == removed.WITHDRAWN
    # The resumed drive reads the record its first drive wrote and asks nothing again.
    assert sorted(account.remote.offers_asked) == ["tid-New1", "tid-New2", "tid-New2"]
    entry = _withdrawn_record()["tid-New1"]
    assert (entry.reason, entry.playlists) == (removed_withdrawn.NOT_OFFERED, ("pl-a",))
    # The catalogue offers it again, the playlist still lacks it.
    again = _both_off(monkeypatch)

    out = _run()

    answers = _by_title(out)
    assert answers["New1"]["action"] == removed.KEPT
    assert answers["New1"]["why"] == removed.WITHDRAWN
    assert answers["New1"]["kept_by"] == ["tid-New1"]
    assert answers["New2"]["action"] == removed.OFFERED
    assert "tid-New1" not in again.remote.offers_asked
    assert "kept since a run on" in _warning(out, removed_cli.WITHDRAWN)


def test_a_track_kept_on_an_earlier_run_is_named_so_on_the_gate_and_the_apply_takes_the_rest(
    five_landed, monkeypatch
):
    cfg = five_landed
    account = _both_off(monkeypatch)
    account.remote.offer_unknown.add("tid-New1")
    _run()
    assert _withdrawn_record()["tid-New1"].reason == removed_withdrawn.UNTOLD
    _both_off(monkeypatch)

    acted, refused = _apply()

    (named,) = refused["cause"]["detail"]["shown"]["kept, the service's edit"]
    assert "New1" in named and "kept since a run on" in named
    assert _by_title(acted)["New1"]["why"] == removed.OFFER_UNTOLD
    assert acted["data"]["totals"]["removed"] == 1
    assert _query(cfg, "SELECT COUNT(*) FROM djmdContent WHERE ID = ?", _row(cfg, "New1")) == [(1,)]


def test_a_failed_read_records_nothing_and_the_next_run_asks_again(five_landed, monkeypatch):
    account = _both_off(monkeypatch)

    def failing(remote_id: str) -> bool:
        raise refuse("catalogue-unreachable", "the provider did not answer")

    monkeypatch.setattr(account.remote, "track_offered", failing)

    assert _by_title(_run())["New1"]["why"] == removed.OFFER_UNTOLD
    assert _withdrawn_record() == {}
    again = _both_off(monkeypatch)

    answers = _by_title(_run())

    assert answers["New1"]["action"] == removed.OFFERED
    assert "tid-New1" in again.remote.offers_asked


def test_a_recorded_track_listed_again_is_let_go_and_a_persons_later_removal_is_offered(
    five_landed, monkeypatch
):
    account = _both_off(monkeypatch)
    account.remote.withdrawn.add("tid-New1")
    _run()
    assert "tid-New1" in _withdrawn_record()
    # New1 is back on Sunset Warmup.
    sunset(monkeypatch, "Held1", "Held2", "Held3", "New1")

    back = _by_title(_run())

    assert "New1" not in back
    assert _withdrawn_record() == {}
    # A person takes it off again, and the catalogue offers it.
    again = _both_off(monkeypatch)

    answers = _by_title(_run())

    assert answers["New1"]["action"] == removed.OFFERED
    assert "tid-New1" in again.remote.offers_asked


def test_a_recorded_track_another_playlist_lists_is_not_let_go():
    kept = removed_withdrawn.Kept(
        release="111", reason=removed_withdrawn.NOT_OFFERED, playlists=("pl-a",), first="x"
    )
    reads = {
        "pl-a": removed.Listing(account="pl-a", name=SUNSET, state=removed.READ),
        "pl-b": removed.Listing(
            account="pl-b", name=DEEP, state=removed.READ, refs=frozenset({"111"})
        ),
        **{
            account: removed.Listing(
                account=account, name=account, state=state, refs=frozenset({"111"})
            )
            for account, state in (
                ("pl-c", removed.SHORT),
                ("pl-d", removed.GONE),
                ("pl-e", removed.WITHHELD),
                ("pl-f", removed.RETIRED),
            )
        },
    }

    assert removed.held_withdrawn({"111": kept}, reads) == {"111": kept}
    # Only a read whole of the playlist itself lets go: never one short, one
    # gone (its recorded contents always hold it), the hearts or one retired.
    for account in ("pl-c", "pl-d", "pl-e", "pl-f"):
        unread = {"111": dataclasses.replace(kept, playlists=(account,))}
        assert removed.held_withdrawn(unread, reads) == unread, account
    assert removed.held_withdrawn(
        {"111": dataclasses.replace(kept, playlists=("pl-a", "pl-b"))}, reads
    ) == {}


def test_an_unreadable_withdrawn_record_offers_nothing_and_asks_nothing(five_landed, monkeypatch):
    account = _both_off(monkeypatch)
    path = removed_withdrawn.WithdrawnRecord(config.load()).path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("not json", encoding="utf-8")

    out = failed(drive(VERB))

    assert out["cause"]["reason"] == removed_withdrawn.UNUSABLE, out
    assert account.fake.account_listings == 0
    assert account.remote.offers_asked == []


@pytest.mark.parametrize(
    "document",
    [
        [],
        {"version": 2, "releases": []},
        {"version": True, "releases": []},
        {"version": 1, "library_id": "another", "releases": []},
        {"version": 1, "releases": {}},
        {"version": 1, "releases": ["111"]},
        {"version": 1, "releases": [{"release": "", "reason": "withdrawn", "playlists": ["a"],
                                     "first": "2026-12-11T00:00:00+00:00"}]},
        {"version": 1, "releases": [{"release": "1", "reason": "gone", "playlists": ["a"],
                                     "first": "2026-12-11T00:00:00+00:00"}]},
        {"version": 1, "releases": [{"release": "1", "reason": "untold", "playlists": "a",
                                     "first": "2026-12-11T00:00:00+00:00"}]},
        {"version": 1, "releases": [{"release": "1", "reason": "untold", "playlists": [""],
                                     "first": "2026-12-11T00:00:00+00:00"}]},
        {"version": 1, "releases": [{"release": "1", "reason": "untold", "playlists": ["a"],
                                     "first": "2026-12-11T00:00:00"}]},
        {"version": 1, "releases": [{"release": "1", "reason": "untold", "playlists": ["a"],
                                     "first": "yesterday"}]},
        {"version": 1, "releases": [
            {"release": "1", "reason": "untold", "playlists": ["a"],
             "first": "2026-12-11T00:00:00+00:00"},
            {"release": "1", "reason": "withdrawn", "playlists": ["a"],
             "first": "2026-12-11T00:00:00+00:00"},
        ]},
    ],
)
def test_the_withdrawn_record_refuses_a_document_it_cannot_read(five_landed, document):
    record = removed_withdrawn.WithdrawnRecord(config.load())
    if isinstance(document, dict) and "library_id" not in document:
        document = {**document, "library_id": record.cfg.library.volume_id}
    record.path.parent.mkdir(parents=True, exist_ok=True)
    record.path.write_text(json.dumps(document), encoding="utf-8")

    with pytest.raises(CratekitError) as refused:
        record.read()

    assert refused.value.cause.reason == removed_withdrawn.UNUSABLE


def test_the_withdrawn_record_keeps_the_first_date_and_drops_what_is_let_go(five_landed):
    record = removed_withdrawn.WithdrawnRecord(config.load())
    first = removed_withdrawn.Kept(
        release="1", reason=removed_withdrawn.NOT_OFFERED, playlists=("a",),
        first="2026-12-01T00:00:00+00:00",
    )
    later = dataclasses.replace(first, first="2026-12-11T00:00:00+00:00")
    other = dataclasses.replace(first, release="2", reason=removed_withdrawn.UNTOLD)

    record.update({"1": first, "2": other})
    record.update({"1": later})
    assert record.read() == {"1": first, "2": other}
    record.update({"2": None})
    assert record.read() == {"1": first}


def test_offers_tells_the_catalogues_answer_from_a_failed_read():
    answers = iter([None, RuntimeError])

    class Remote:
        def track_offered(self, remote_id: str):
            answer = next(answers)
            if answer is RuntimeError:
                raise refuse("catalogue-unreachable", "down")
            return answer

    offers = removed.Offers(Remote)

    assert [offers("a"), offers("b"), offers("c")] == [None, None, None]
    assert [offers.told(one) for one in ("a", "b", "c", "d")] == [True, False, False, False]


def test_a_release_this_plan_heard_withdrawn_is_read_before_any_other_is_asked():
    asked: list[str] = []

    class Remote:
        def track_offered(self, remote_id: str) -> bool:
            asked.append(remote_id)
            if remote_id == "C":
                raise refuse("catalogue-unreachable", "down")
            return False

    offers = removed.Offers(Remote)
    assert offers("A") is False

    first = removed._by_the_service(
        None, OFFERED, _reached("C", "A"), reads={}, names={}, codes={}, offers=offers  # type: ignore[arg-type]
    )
    recorded = removed_withdrawn.Kept(
        release="A", reason=removed_withdrawn.NOT_OFFERED, playlists=("pl-a",), first="x"
    )
    resumed = removed._by_the_service(
        None,  # type: ignore[arg-type]
        OFFERED,
        _reached("C", "A"),
        reads={},
        names={},
        codes={},
        offers=removed.Offers(lambda: pytest.fail("a recorded release asks nothing")),
        before={"A": recorded},
    )

    # The drive that heard A and the drive that reads the record answer alike,
    # so a digest a gate was answered on holds, and C is never asked.
    assert (first.why, first.kept_by) == (resumed.why, resumed.kept_by) == (
        removed.WITHDRAWN,
        ("A",),
    )
    assert asked == ["A"]


def test_the_record_names_every_playlist_a_row_was_taken_off():
    offers, _asked = _asking({"111"})
    held = _reached("111", accounts=("pl-a", "pl-b", "pl-a"))
    answer = removed._by_the_service(
        None, OFFERED, held, reads={}, names={}, codes={}, offers=offers  # type: ignore[arg-type]
    )

    kept = removed._kept_off(answer, held, offers)

    assert kept == removed_withdrawn.Kept(
        release="111", reason=removed_withdrawn.NOT_OFFERED, playlists=("pl-a", "pl-b"), first=""
    )


def test_the_withdrawn_record_refuses_to_write_unlocked(five_landed, monkeypatch):
    record = removed_withdrawn.WithdrawnRecord(config.load())

    def unlockable(path):
        raise config.ConfigLockUnavailable(f"{path} is held")

    monkeypatch.setattr(config, "exclusive_lock", unlockable)
    kept = removed_withdrawn.Kept(
        release="1", reason=removed_withdrawn.UNTOLD, playlists=("a",),
        first="2026-12-11T00:00:00+00:00",
    )

    with pytest.raises(CratekitError) as refused:
        record.update({"1": kept})

    assert refused.value.cause.reason == removed_withdrawn.UNUSABLE
    assert not record.path.exists()


def test_a_release_this_plan_heard_untold_is_read_untold_before_any_other_is_asked():
    asked: list[str] = []

    class Remote:
        def track_offered(self, remote_id: str) -> bool | None:
            asked.append(remote_id)
            return None

    offers = removed.Offers(Remote)
    assert offers("A") is None

    answer = removed._by_the_service(
        None, OFFERED, _reached("C", "A"), reads={}, names={}, codes={}, offers=offers  # type: ignore[arg-type]
    )

    assert (answer.why, answer.kept_by) == (removed.OFFER_UNTOLD, ("A",))
    assert asked == ["A"]
