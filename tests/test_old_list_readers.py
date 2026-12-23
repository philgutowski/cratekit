"""R-2991: no playlist is removed, and no track called off by a person, on an old list as long as the count.

Each reader's own verb, or its plan and its apply, with the one playlist it doubts read
through the real adapter over a stand in for the provider. D1 applies.
"""

from __future__ import annotations

import dataclasses

import pytest

from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.modules.outbound import kinds, ledger, whole
from cratekit.organize import root
from tests import test_export_set as sets_of
from tests import test_label_heard as heard_of
from tests import test_organize_root as root_of
from tests import test_setbuild_from_sets as pairs_of
from tests.cli_drive import drive
from tests.test_export_set import account as account  # noqa: PLC0414 - fixture
from tests.test_export_set import built as built  # noqa: PLC0414 - fixture
from tests.test_label_playlists import kompakt as kompakt  # noqa: PLC0414 - fixture
from tests.test_label_workers import installed as installed  # noqa: PLC0414 - fixture
from tests.test_label_workers import one_parser as one_parser  # noqa: PLC0414 - fixture
from tests.test_organize_root import world as world  # noqa: PLC0414 - fixture
from tests.test_outbound_stale_count import said_stale
from tests.test_prune_stale_start import Before, _behind, _over
from tests.test_setbuild_from_sets import world as pairing  # noqa: F401 - fixture

READ = ("playlist_listing", "playlist_tracks", "track_names", "remembers")
HEARD_AGAIN = "run crate label heard again"
OLD = ["t4", "t5", "t6", "t7"]
#: One of the four taken off and one put on by hand, as many as before.
NOW = ["t4", "t5", "t6", "by-hand"]


# ── label heard ─────────────────────────────────────────────────────────────


def _dated(kompakt, monkeypatch, which: str, now=NOW, old=None):
    """The dated playlist of four and its year, ``which`` of them served by the stand in."""
    cfg, _fake, account, folder_id = heard_of._on_dated(kompakt, "r3", "r4")
    remote_id = heard_of._ids(account, folder_id)[which]
    account.playlists[remote_id] = list(now)
    return cfg, account, folder_id, _behind(
        cfg, monkeypatch, account, remote_id, list(now), old, (*READ, "remove_tracks")
    )


def _heard_refuses(code: int, refused: dict, name: str) -> None:
    assert code == int(ExitCode.UPSTREAM_UNAVAILABLE), refused
    said_stale(refused["cause"], HEARD_AGAIN, declared=4, served=4)
    assert repr(name) in refused["cause"]["message"]


def test_a_dated_playlist_with_a_track_put_on_by_hand_is_not_removed_on_the_old_four(
    kompakt, monkeypatch
):
    cfg, account, folder_id, provider = _dated(kompakt, monkeypatch, heard_of.DATED, old=OLD)
    before = heard_of._state(cfg, account)
    _heard_refuses(*drive(heard_of.VERB), heard_of.DATED)
    assert heard_of._state(cfg, account) == before
    assert heard_of.DATED in heard_of._ids(account, folder_id)
    # The provider caught up: the track put on by hand goes in the year first.
    provider.old = None
    heard_of._exits(ExitCode.OK, heard_of._two_acts(heard_of.VERB))
    assert heard_of.DATED not in heard_of._ids(account, folder_id)
    assert "by-hand" in heard_of._years(account, folder_id)[heard_of.YEAR]


def test_a_dated_playlist_old_from_the_approved_act_on_is_not_removed(kompakt, monkeypatch):
    cfg, account, folder_id, provider = _dated(kompakt, monkeypatch, heard_of.DATED, now=OLD)
    run_id = drive(heard_of.VERB)[1]["run_id"]
    drive(["run", "decide", run_id, heard_of.GATE, "apply", "--actor", "a-person"])
    # The same four the gate showed, so its digest still answers for them.
    provider.members[:], provider.old = NOW, OLD
    before = heard_of._state(cfg, account)
    _heard_refuses(*drive(["--run", run_id, *heard_of.VERB]), heard_of.DATED)
    assert heard_of._state(cfg, account) == before
    assert heard_of.DATED in heard_of._ids(account, folder_id)


def test_a_right_list_is_removed_for_one_more_request(kompakt, monkeypatch):
    _cfg, account, folder_id, provider = _dated(kompakt, monkeypatch, heard_of.DATED)
    assert drive(heard_of.VERB)[1]["cause"]["detail"]["gate"] == heard_of.GATE
    assert (provider.opened, provider.reads) == (1, 2)
    heard_of._exits(ExitCode.OK, heard_of._two_acts(heard_of.VERB))
    assert heard_of.DATED not in heard_of._ids(account, folder_id)


@pytest.mark.parametrize("release", ["r3", "r4"])
def test_a_dated_playlist_that_stays_is_asked_what_it_was_asked(kompakt, monkeypatch, release):
    """One release still unheard: its tracks come off, or none is on it, and it stays."""
    _cfg, _account, _folder, provider = _dated(
        kompakt, monkeypatch, heard_of.DATED, now=["t4", "t5"]
    )
    _code, asked = drive([*heard_of.VERB, "--release", release])
    assert asked["cause"]["detail"]["gate"] == heard_of.GATE, asked
    assert (provider.opened, provider.reads) == (1, 1)


@pytest.mark.parametrize("named", [(), ("--release", "r4")], ids=["removed", "taken-off"])
def test_a_year_served_from_before_a_track_left_it_loses_that_track_nowhere(
    kompakt, monkeypatch, named
):
    """The old year holds t7, taken off it since, so t7 would leave the dated one and be on neither."""
    cfg, account, folder_id, provider = _dated(kompakt, monkeypatch, heard_of.YEAR, old=OLD)
    before = heard_of._state(cfg, account)
    _heard_refuses(*drive([*heard_of.VERB, *named]), heard_of.YEAR)
    assert heard_of._state(cfg, account) == before
    provider.old = None
    _code, asked = drive([*heard_of.VERB, *named])
    (added,) = [
        one for one in asked["cause"]["detail"]["shown"]["items"] if one["action"] == "add"
    ]
    assert added["add"] == 1


def test_a_year_that_says_no_track_is_kept_is_asked_what_it_was_asked(kompakt, monkeypatch):
    _cfg, _account, _folder, provider = _dated(
        kompakt, monkeypatch, heard_of.YEAR, now=["other-1", "other-2"]
    )
    assert drive(heard_of.VERB)[1]["cause"]["detail"]["gate"] == heard_of.GATE
    assert (provider.opened, provider.reads) == (1, 1)


def test_a_dated_playlist_kept_for_a_track_withheld_asks_its_year_once(kompakt, monkeypatch):
    """Nothing leaves it, so what the year holds decides an add and no removal."""
    cfg, account, folder_id, provider = _dated(kompakt, monkeypatch, heard_of.YEAR, now=OLD)
    account.hidden[heard_of._ids(account, folder_id)[heard_of.DATED]] = ("t7",)
    assert drive(heard_of.VERB)[1]["cause"]["detail"]["gate"] == heard_of.GATE
    assert (provider.opened, provider.reads) == (1, 1)


# ── organize's debris step ──────────────────────────────────────────────────


def _debris(installed, world, monkeypatch, now, old=None) -> Before:
    world.label_folder()
    world.playlist("debris-1", root_of.DEBRIS, now)
    return _behind(installed, monkeypatch, world.account, "debris-1", list(now), old, READ)


def _planned(world, installed) -> tuple[root.RootPlan, root.RootRow]:
    planned = world.kept(installed)
    return planned, root_of._rows(planned)["debris-1"]


def test_a_debris_copy_with_a_track_put_on_by_hand_is_left_on_the_old_list(
    installed, world, monkeypatch
):
    provider = _debris(installed, world, monkeypatch, ["t1", "by-hand"], ["t1", "t2"])
    planned, row = _planned(world, installed)
    assert row.action == root.LEFT
    assert "was served stale: it declares 2 track(s) and served 2" in row.why
    assert "then run crate organize again" in row.why
    root.apply(installed, world.account, planned)
    assert world.account.root_removed == []
    provider.old = None
    assert "in no downloaded playlist" in _planned(world, installed)[1].why


def test_a_debris_copy_old_since_the_gate_is_kept(installed, world, monkeypatch):
    provider = _debris(installed, world, monkeypatch, ["t1", "t2"])
    planned, row = _planned(world, installed)
    assert row.action == root.REMOVE
    provider.members[:], provider.old = ["t1", "by-hand"], ["t1", "t2"]
    done = root.apply(installed, world.account, planned)
    assert world.account.root_removed == []
    ((kind, target, _name, why),) = done.kept
    assert (kind, target) == (kinds.DEBRIS, "debris-1")
    assert why.startswith("it was served stale: it listed 2 track(s) and declares 2")


def test_a_right_debris_copy_is_removed_for_one_more_request_at_each_act(
    installed, world, monkeypatch
):
    provider = _debris(installed, world, monkeypatch, ["t1", "t2"])
    planned, row = _planned(world, installed)
    assert (row.action, provider.opened, provider.reads) == (root.REMOVE, 1, 2)
    root.apply(installed, world.account, planned)
    assert world.account.root_removed == [("debris-1", kinds.DEBRIS)]
    assert (provider.opened, provider.reads) == (2, 4)


def test_a_debris_copy_that_is_left_is_asked_what_it_was_asked(installed, world, monkeypatch):
    provider = _debris(installed, world, monkeypatch, ["t1", "elsewhere"])
    assert _planned(world, installed)[1].action == root.LEFT
    assert (provider.opened, provider.reads) == (2, 2), "its own read, and the names it is left for"


# ── what a person is said to have taken off ─────────────────────────────────


@pytest.mark.parametrize("extra", [(), ("--prune",)], ids=["plain", "prune"])
def test_export_set_never_says_a_track_was_taken_off_from_an_old_list(built, monkeypatch, extra):
    cfg, _fake, held = built
    now = list(held.playlists["pl-1"])
    provider = _behind(
        cfg, monkeypatch, held, "pl-1", now, ["gone-1", *now[:3]], (*READ, "remove_tracks")
    )
    before = (list(held.added), ledger.set_playlist(cfg, sets_of.NAME))
    argv = ["export", "set", str(sets_of._tracklist(cfg)), *extra]
    code, refused = drive(argv)
    assert code == int(ExitCode.UPSTREAM_UNAVAILABLE), refused
    said_stale(refused["cause"], "run crate export set again", declared=4, served=4)
    assert (held.added, ledger.set_playlist(cfg, sets_of.NAME)) == before
    # Nothing missing asks what it asked, and one a person did take off is still said, for one more.
    provider.old = None
    provider.opened = provider.reads = 0
    sets_of._asked(argv)
    assert (provider.opened, provider.reads) == (1, 1)
    provider.members.remove("tid-2")
    provider.count, provider.reads = 3, 0
    rows = sets_of._tracks(sets_of._built(sets_of._tracklist(cfg), "abort", *extra))
    assert [row["action"] for row in rows].count(sets_of.set_cli.TAKEN_OFF) == 1
    assert provider.reads == 4, "two acts, each one read and one from past the start"


def test_a_set_track_no_row_names_is_doubted_only_where_a_prune_counts_it(built, monkeypatch):
    """The fourth row left the tracklist: only ``--prune`` says its track is already off."""
    cfg, _fake, held = built
    now = [one for one in held.playlists["pl-1"] if one != "tid-4"]
    provider = _behind(cfg, monkeypatch, held, "pl-1", now, None, (*READ, "remove_tracks"))
    argv = ["export", "set", str(sets_of._tracklist(cfg, rows=sets_of.ROWS[:3]))]
    sets_of._asked(argv)
    assert provider.reads == 1
    provider.reads = 0
    sets_of._asked([*argv, "--prune"])
    assert provider.reads == 2


@pytest.mark.parametrize("remote_id", ["pl-1", "pl-2"])
def test_the_set_builder_never_says_a_track_was_taken_off_from_an_old_list(
    pairing, monkeypatch, remote_id  # noqa: F811 - the fixture
):
    pairs_of.two_acts()
    held = pairing.account
    now = list(held.playlists[remote_id])
    provider = _behind(
        pairing.cfg, monkeypatch, held, remote_id, now, ["gone-1", *now[:-1]], READ
    )
    before = list(held.added)
    code, refused = drive(pairs_of.ARGV)
    assert code == int(ExitCode.UPSTREAM_UNAVAILABLE), refused
    said_stale(
        refused["cause"], "run crate setbuild --from-sets again",
        declared=len(now), served=len(now),
    )
    assert held.added == before
    provider.old, provider.reads = None, 0
    pairs_of._asked(pairs_of.ARGV)
    assert provider.reads == 1


# ── the shared reader ───────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "doubt", [{"leaving": ("b",)}, {"removes": lambda _listed: True}], ids=["leaving", "removes"]
)
def test_a_remembered_list_is_read_again_where_it_is_doubted(installed, doubt):
    provider = Before(["a", "b"], ["x", "a"])
    account = _over(installed, provider)
    asked = (account, "mine", "A List", "run it again")
    assert whole.whole(*asked, origin=("test",)) == ("x", "a")
    assert account.remembers("mine")
    with pytest.raises(CratekitError) as refused:
        whole.whole(*asked, origin=("test",), **doubt)
    assert refused.value.cause.detail["problem"] == "read-stale"


def test_a_list_short_of_its_count_is_judged_as_before_where_it_is_doubted(installed):
    withheld = Before(["hid", "a", "b"])
    withheld.hidden = {"hid"}
    listing = _over(installed, withheld).playlist_listing("mine", removes=lambda _listed: True)
    assert dataclasses.asdict(listing)["stale"] is False and listing.short
