"""R-3007: an old list one short of its count, its last track withheld, is asked past its start as a whole one is.

Each caller that doubts a list, driven through its verb or its plan over a stand in for the
provider: the count right, a withheld track holding its place, a read from the start served
from before a change. D1 applies.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from cratekit.acquire import listing
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import cli as intake_cli
from cratekit.modules.outbound import ledger
from cratekit.organize import root
from tests import test_label_heard as heard_of
from tests import test_old_list_left_behind as batch_of
from tests import test_old_list_readers as readers_of
from tests import test_old_list_vouchers as vouchers_of
from tests import test_organize_root as root_of
from tests import test_prune_stale_start as prune_of
from tests import test_set_proof as proof_of
from tests.cli_drive import drive
from tests.label_fakes import FakeCatalogue, OldList
from tests.test_intake_missing_search import Hit
from tests.test_label_playlists import kompakt as kompakt  # noqa: PLC0414 - fixture
from tests.test_label_workers import installed as installed  # noqa: PLC0414 - fixture
from tests.test_label_workers import one_parser as one_parser  # noqa: PLC0414 - fixture
from tests.test_old_list_left_behind import left as left  # noqa: PLC0414 - fixture
from tests.test_organize import machine as machine  # noqa: PLC0414 - fixture
from tests.test_organize import seams as seams  # noqa: PLC0414 - fixture
from tests.test_organize_mirror_edits_u204 import _field_policies as _field_policies  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import _release_process_locks as _release_process_locks
from tests.test_organize_mirror_edits_u204 import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import configured as configured  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import library as library  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import world as world  # noqa: PLC0414 - fixture
from tests.test_organize_root import world as rooted  # noqa: F401 - fixture
from tests.test_outbound_workers import _less_work as _less_work  # noqa: PLC0414 - fixture
from tests.test_prune import built as built  # noqa: PLC0414 - fixture
from tests.test_prune_stale_start import Before, _over
from tests.test_set_proof import silence as silence  # noqa: PLC0414 - fixture
from tests.test_set_proof import typed as typed  # noqa: PLC0414 - fixture
from tests.test_sync_removed import track

HID = "hid"


# ── the callers ─────────────────────────────────────────────────────────────


def test_a_debris_copy_holding_a_track_the_year_lost_stays(installed, rooted, monkeypatch):  # noqa: F811
    provider = vouchers_of._year(
        installed, rooted, monkeypatch, [*vouchers_of.YEAR_NOW, HID], [*root_of.CATALOGUE, HID]
    )
    provider.hidden = {HID}
    planned = rooted.kept(installed)
    row = root_of._rows(planned)["debris-1"]
    assert row.action == root.LEFT and "was served stale" in row.why
    assert "it declares 6 track(s) and served 5" in row.why
    root.apply(installed, rooted.account, planned)
    assert rooted.account.root_removed == []
    provider.old = None
    row = root_of._rows(rooted.kept(installed))["debris-1"]
    assert row.action == root.LEFT and "1 of its tracks are in no downloaded playlist" in row.why


def test_a_right_year_short_of_a_withheld_track_still_vouches(installed, rooted, monkeypatch):  # noqa: F811
    provider = vouchers_of._year(installed, rooted, monkeypatch, [*root_of.CATALOGUE, HID])
    provider.hidden = {HID}
    assert root_of._rows(rooted.kept(installed))["debris-1"].action == root.REMOVE


def test_a_batch_that_left_with_a_track_swapped_by_hand_stays(left, monkeypatch):
    """The withheld track was agreed, so the batch would go on the old list with the track put on by hand."""
    real = ledger.mirror_folders

    def agreed(cfg):
        found = real(cfg)
        inbox = found["INBOX"]
        entry = inbox.playlists[batch_of.A]
        held = {**inbox.playlists, batch_of.A: replace(entry, agreed=entry.agreed | {HID})}
        return {**found, "INBOX": replace(inbox, playlists=held)}

    monkeypatch.setattr(ledger, "mirror_folders", agreed)
    provider = batch_of._served(left, monkeypatch, ["r1", "by-hand", HID], ["r1", "r2", HID])
    provider.hidden = {HID}
    area, inbox, _step, _shared = batch_of._mirror_step(left)
    assert inbox.counts["remove playlist"] == 0 and area.deletes == []
    assert "served stale: it declares 3 track(s) and served 2" in inbox.detail
    assert "then run crate organize again" in inbox.detail
    # Right, and as agreed but for the withheld track, it goes.
    provider.old, provider.members[:] = None, ["r1", "r2", HID]
    _area, inbox, _step, _shared = batch_of._mirror_step(left)
    assert inbox.counts["remove playlist"] == 1


def test_a_set_is_not_taken_on_an_old_list_that_lacks_an_added_track(typed):
    """The library lacks tid-4, still on the playlist and missing from the old list alone."""
    typed.holds("tid-1", "tid-2", "tid-3", "tid-5")
    rows = {ref: Hit(ref, *proof_of.ROWS[int(ref[4:]) - 1]) for ref in (*proof_of.IDS, "tid-5")}
    gone = Hit(HID, "Nobody", "Withdrawn")
    old = [rows[ref] for ref in ("tid-5", "tid-1", "tid-2", "tid-3")]
    served = OldList([*(rows[ref] for ref in proof_of.IDS), gone], [*old, gone])
    served.hidden = {HID}
    typed.fake.playlists[typed.remote] = served
    (item,) = typed.items()
    assert item["action"] == "waiting", item
    assert "declares 5 track(s) and served 4" in item["why"]
    assert proof_of._filed(typed) == ""


def test_a_prune_calls_no_track_already_off(built, monkeypatch):
    provider = prune_of._year_behind(built, [*prune_of.OLD, HID], [*prune_of.NOW, HID])
    provider.hidden = {HID}
    before = prune_of._shape(built.cfg)
    code, refused = drive(["label", "prune", prune_of.LABEL])
    assert code == int(ExitCode.UPSTREAM_UNAVAILABLE), refused
    readers_of.said_stale(refused["cause"], prune_of.LABEL_AGAIN, declared=5, served=4)
    assert prune_of._shape(built.cfg) == before


def test_a_dated_playlist_keeps_a_track_the_old_year_alone_holds(kompakt, monkeypatch):
    cfg, account, _folder, provider = readers_of._dated(
        kompakt, monkeypatch, heard_of.YEAR, [*readers_of.NOW, HID], [*readers_of.OLD, HID]
    )
    provider.hidden = {HID}
    before = heard_of._state(cfg, account)
    code, refused = drive(heard_of.VERB)
    assert code == int(ExitCode.UPSTREAM_UNAVAILABLE), refused
    readers_of.said_stale(refused["cause"], readers_of.HEARD_AGAIN, declared=5, served=4)
    assert heard_of._state(cfg, account) == before


# ── the two readers ─────────────────────────────────────────────────────────


def _ids(count: int, *hidden: int) -> list[str]:
    return [f"{HID}-{at}" if at in hidden else f"a{at}" for at in range(count)]


def _judged(
    cfg, reader: str, now: list[str], old: list[str] | None = None, *, doubted: bool = True,
    count: int | None = None,
):
    """Whether ``reader`` tells the list stale where it doubts it, and where it asked."""
    hidden = {one for one in now if one.startswith(HID)}
    if reader == "account":
        provider = Before(list(now), old)
        provider.hidden = hidden
        provider.count = count or len(now)
        shown = _over(cfg, provider).playlist_listing("mine", removes=lambda _listed: doubted)
        return shown.stale, provider.reads
    rows = {one: track(one) for one in (*now, *(old or ()))}
    served = OldList([rows[one] for one in now], [rows[one] for one in old] if old else None)
    served.hidden = {f"tid-{one}" for one in hidden}
    served.num_tracks = count or len(now)
    try:
        intake_cli.list_playlist_readable(
            FakeCatalogue(playlists={"pl": served}), "pl",
            doubt=listing.lacking(["gone"] if doubted else []),
        )
    except CratekitError as exc:
        assert exc.cause.detail["problem"] == listing.READ_STALE
        return True, len(served.asked)
    return False, len(served.asked)


BOTH = pytest.mark.parametrize("reader", ["account", "label"])


@BOTH
@pytest.mark.parametrize(
    ("count", "hidden"),
    [
        (5, (0,)), (5, (2,)), (5, (4,)), (5, (0, 4)), (5, (3, 4)), (5, (0, 1, 2, 3, 4)), (1, (0,)),
        (250, (0,)), (250, (99,)), (250, (100,)), (250, (101,)), (250, (249,)), (250, (0, 120, 249)),
        (201, (200,)), (102, (0,)),
    ],
)
def test_a_right_list_with_a_withheld_track_anywhere_is_not_stale(installed, reader, count, hidden):
    assert _judged(installed, reader, _ids(count, *hidden))[0] is False


@pytest.mark.parametrize(
    ("reader", "dropped"),
    # The account's stand in serves each later page as it is now, so nothing past the first is old.
    [("account", 1), ("account", 99), *(("label", at) for at in (1, 40, 99, 100, 101, 180, 240, 248))],
)
def test_an_old_list_is_told_wherever_a_track_left_it(installed, reader, dropped):
    """One track taken off and one put on at the end, before the withheld one."""
    old = _ids(250, 249)
    now = [*(one for at, one in enumerate(old) if at not in (dropped, 249)), "new", old[-1]]
    assert _judged(installed, reader, now, old)[0] is True


@BOTH
def test_an_old_list_whose_last_track_a_withheld_one_replaced_is_told(installed, reader):
    """Every track served is the list's own, and one of the list's is served nowhere."""
    now, old = ["a", "b", f"{HID}-1", f"{HID}-2"], ["a", "b", "gone", f"{HID}-1"]
    assert _judged(installed, reader, now, old)[0] is True


@BOTH
@pytest.mark.parametrize(
    ("places", "count", "hidden", "asks"),
    [(102, 101, (2, 5), 6), (103, 101, (2, 5, 9), 6), (102, 101, (5, 6), 6), (202, 201, (2, 5), 9)],
)
def test_a_right_list_with_more_places_than_its_count_is_not_stale(
    installed, reader, places, count, hidden, asks
):
    """A video holds a place the count leaves out, and a count can be behind the playlist."""
    now = _ids(places, *hidden)
    assert _judged(installed, reader, now, count=count) == (False, asks)


def test_a_doubt_that_cannot_say_where_asks_a_short_list_too():
    """0 is a doubt of no known place, not no doubt."""
    a, b, c, d, hid = (track(one) for one in ("a", "b", "c", "d", HID))
    served = OldList([a, c, d, hid], [a, b, c, hid])
    served.hidden = {hid.id}
    read = intake_cli.list_playlist_readable(
        FakeCatalogue(playlists={"pl": served}), "pl", current=True, doubt=lambda _ids: 0
    )
    assert read.window == listing.WINDOW_STALE


@BOTH
def test_a_short_list_nobody_doubts_asks_what_it_asked(installed, reader):
    now = _ids(5, 4)
    assert _judged(installed, reader, now, doubted=False) == (False, 2), "its start and past its end"
    assert _judged(installed, reader, now) == (False, 3), "and from its second track where doubted"


@BOTH
def test_a_list_already_told_stale_is_asked_nothing_more(installed, reader):
    now, old = ["a", "b", "c", "d"], ["a", "x"]
    assert _judged(installed, reader, now, old) == (True, 2)
