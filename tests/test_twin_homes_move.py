"""U1133: a twin already in ``Custom Playlists <year>`` moves to the rekordbox folder its account folder names.

``crate sync twins`` plans the move beside the twins it makes, on the
rehearsal rule as a change, and the move keeps the twin's row, its pair, its
rows and their order. The home rule itself, and the account read that feeds
it, are driven here on the same disposable database. Nothing here is real (D1).
"""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import pytest

from cratekit.core import rb_writer
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import batch_name
from cratekit.modules.outbound import pairs
from cratekit.sync import twins, twins_cli
from tests import outbound_fakes
from tests._sync_builders import exited, failed
from tests.cli_drive import drive
from tests.test_sync_twins import (
    VERB,
    World,
    _codes,
    _decide,
    _tables,
    remote,
    sync_pair,
)
from tests.test_sync_twins import _less_work as _less_work  # noqa: PLC0414
from tests.test_sync_twins import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_sync_twins import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_sync_twins import cfg as cfg  # noqa: PLC0414
from tests.test_sync_twins import db as db  # noqa: PLC0414
from tests.test_sync_twins import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_sync_twins import library as library  # noqa: PLC0414
from tests.test_sync_twins import world as world  # noqa: PLC0414

PEAK = "acc-peak"
NAME = "Warm Up Grooves"
TOOL = "fold-tool"
#: The day the file is read on, in the year its folders are named for.
DAY = date(2026, 10, 3)
YEAR = twins.folder_name(DAY.year)
#: The twin's rows as it was landed, in the account's order.
ROWS = ["3", "1", "2"]


@pytest.fixture(autouse=True)
def pinned_day(monkeypatch):
    """The calendar pinned to ``DAY`` (R-2769), since a landing and ``sync twins`` name
    their twins' folder by the calendar's year, and this file asserts ``YEAR``."""
    monkeypatch.setattr(batch_name, "today", lambda: DAY)
    monkeypatch.setattr(batch_name, "calendar_today", lambda: DAY)


def _parent(w: World, playlist_id: str) -> str:
    ((parent,),) = w.sql("SELECT ParentID FROM djmdPlaylist WHERE ID = ?", playlist_id)
    return str(parent)


def _landed(w: World, cfg, *, home: bool = True, twin: bool = True) -> tuple[str, str]:
    """A twin a landing made in the year folder, paired, whose account playlist is in TOOLBOX.

    Answers the twin's row and rekordbox's TOOLBOX folder (empty when ``home`` is off).
    """
    year = w.make(YEAR, folder=True)
    made = w.make(NAME, parent=year)
    w.rekordbox_add(made, *ROWS)
    pairs.PairStore(cfg).mark(PEAK, made, name=NAME, twin=twin, on_hold={} if twin else None)
    w.account.folder_names[TOOL] = "TOOLBOX"
    w.playlist(PEAK, NAME, [remote(one) for one in ROWS], folder=TOOL)
    return made, (w.make("TOOLBOX", folder=True) if home else "")


def _moved(w: World) -> dict:
    """The move driven to its end: refused unrehearsed, rehearsed, then approved and applied."""
    asked = exited(drive(VERB), ExitCode.DECISION_REQUIRED)
    assert failed(_decide(asked))["cause"]["reason"] == "rehearsal-required"
    exited(drive([*VERB, "--rehearse"]))
    asked = exited(drive(VERB), ExitCode.DECISION_REQUIRED)
    assert asked["cause"]["detail"]["shown"]["rehearsal_verdict"]["verdict"] == "equal"
    return exited(_decide(asked))


# The brief's scenarios


def test_a_landed_twin_moves_to_its_home_keeping_its_pair_its_rows_and_their_order(world, cfg):
    twin, toolbox = _landed(world, cfg)
    asked = exited(drive(VERB), ExitCode.DECISION_REQUIRED)
    shown = asked["cause"]["detail"]["shown"]
    assert shown["moves"] == f"{YEAR} / {NAME} to TOOLBOX / {NAME}"
    # A MOVE IS A CHANGE, so the plan is rehearsed before it applies.
    assert shown["plan writes"] == {"adds": 0, "changes": 1}
    refused = failed(_decide(asked))
    assert refused["cause"]["reason"] == "rehearsal-required"
    assert _parent(world, twin) == world.folder()[0], "an unrehearsed move was applied"

    rehearsed = exited(drive([*VERB, "--rehearse"]))
    assert rehearsed["data"]["totals"]["rehearsal"]["moved"] == 1
    assert _parent(world, twin) == world.folder()[0], "the rehearsal moved the live twin"

    asked = exited(drive(VERB), ExitCode.DECISION_REQUIRED)
    assert asked["cause"]["detail"]["shown"]["rehearsal_verdict"]["verdict"] == "equal"
    landed = exited(_decide(asked))
    assert _parent(world, twin) == toolbox
    assert world.held(twin) == ROWS
    held = pairs.PairStore(cfg).get(PEAK)
    assert held is not None and held.twin and held.rekordbox_id == twin
    assert twins_cli.MOVED in _codes(landed)
    assert landed["data"]["totals"]["moved"] == 1
    assert [str(row[0]) for row in world.sql("SELECT ID FROM djmdPlaylist WHERE Name = ?", NAME)] == [
        twin
    ], "the move made a copy beside the twin"


def test_a_run_after_the_move_plans_nothing_and_asks_nothing(world, cfg):
    twin, toolbox = _landed(world, cfg)
    _moved(world)
    again = exited(drive(VERB))
    assert twins_cli.NOTHING in _codes(again)
    assert _parent(world, twin) == toolbox


def test_the_next_sync_pair_reads_the_moved_twin_as_the_same_pair(world, cfg):
    twin, toolbox = _landed(world, cfg)
    _moved(world)
    before = world.sql("SELECT COUNT(*) FROM djmdPlaylist WHERE COALESCE(rb_local_deleted, 0) = 0")
    exited(sync_pair())
    held = pairs.PairStore(cfg).all()
    assert sorted(held) == [PEAK] and held[PEAK].rekordbox_id == twin
    after = world.sql("SELECT COUNT(*) FROM djmdPlaylist WHERE COALESCE(rb_local_deleted, 0) = 0")
    assert after == before, "the sync made a playlist beside the moved twin"
    assert world.held(twin) == ROWS and _parent(world, twin) == toolbox
    assert world.account.playlists[PEAK] == [remote(one) for one in ROWS]
    # And the landing's rule reads it as paired, so it plans no second twin.
    with world.opened() as handle:
        assert twins.plan_landing(handle, [(PEAK, NAME)], year=2026, paired=held) == ()


def test_with_no_rekordbox_folder_of_its_name_the_twin_stays_and_nothing_is_asked(world, cfg):
    twin, _ = _landed(world, cfg, home=False)
    world.make("Toolbox", folder=True)  # case counts, as for the keep folders
    envelope = exited(drive(VERB))
    assert twins_cli.NOTHING in _codes(envelope)
    assert _parent(world, twin) == world.folder()[0]


def test_a_home_that_holds_the_twins_name_keeps_it_where_it_is_and_says_why(world, cfg):
    twin, toolbox = _landed(world, cfg)
    world.make(NAME, parent=toolbox)
    envelope = exited(drive(VERB))
    assert twins_cli.UNMOVED in _codes(envelope)
    said = next(one["message"] for one in envelope["warnings"] if one["code"] == twins_cli.UNMOVED)
    assert "already holds a playlist named" in said
    assert _parent(world, twin) == world.folder()[0]


def test_two_toolbox_folders_at_the_root_move_nothing_and_name_both(world, cfg):
    twin, toolbox = _landed(world, cfg)
    second = world.make("TOOLBOX", folder=True)
    envelope = exited(drive(VERB))
    said = next(one["message"] for one in envelope["warnings"] if one["code"] == twins_cli.UNMOVED)
    assert f"row {toolbox}" in said and f"row {second}" in said
    assert _parent(world, twin) == world.folder()[0]


def test_a_home_taken_after_the_plan_refuses_as_stale_and_moves_nothing(world, cfg):
    twin, toolbox = _landed(world, cfg)
    plan = twins_cli.planned(cfg)
    assert [one.playlist_id for one in plan.moved] == [twin]
    world.make(NAME, parent=toolbox)
    with pytest.raises(CratekitError) as refused:
        twins_cli.written(cfg, plan)
    assert refused.value.cause.reason == "decision-stale"
    assert _parent(world, twin) == world.folder()[0]


def test_a_twin_whose_rows_changed_after_the_plan_refuses_as_stale(world, cfg):
    twin, _toolbox = _landed(world, cfg)
    plan = twins_cli.planned(cfg)
    world.rekordbox_add(twin, "4")
    with pytest.raises(CratekitError) as refused:
        twins_cli.written(cfg, plan)
    assert refused.value.cause.reason == "decision-stale"
    assert _parent(world, twin) == world.folder()[0]


def test_a_pair_made_by_hand_in_a_year_folder_is_never_moved(world, cfg):
    twin, _toolbox = _landed(world, cfg, twin=False)
    assert twins_cli.NOTHING in _codes(exited(drive(VERB)))
    assert _parent(world, twin) == world.folder()[0]


# The home rule, on the same database


def _home(w: World, title: str, shut: twins.Shut | None = None):
    with w.opened() as handle:
        return twins.home_of(handle, title, shut=shut or twins.Shut(), year=2026)


def test_a_folder_named_as_the_account_folder_is_the_home(world):
    toolbox = world.make("TOOLBOX", folder=True)
    folder, why = _home(world, "TOOLBOX")
    assert why == "" and folder is not None
    assert (folder.name, folder.folder_id, folder.account_folder) == ("TOOLBOX", toolbox, "TOOLBOX")
    # The spaces around a name do not count, as for the keep folders.
    assert _home(world, " TOOLBOX ")[0] is not None


@pytest.mark.parametrize("title", ["2026", "", "   ", "Nowhere"])
def test_a_year_an_empty_name_or_a_name_the_root_lacks_is_no_home_and_says_nothing(world, title):
    world.make("2026", folder=True)
    assert _home(world, title) == (None, "")


def test_a_keep_folder_is_never_a_home_and_says_why(world):
    world.make("TOOLBOX", folder=True)
    folder, why = _home(world, "TOOLBOX", twins.Shut(keep=("TOOLBOX ",)))
    assert folder is None and "keep folder" in why


def test_a_cratekit_tree_by_row_or_by_name_is_never_a_home_and_says_why(world):
    toolbox = world.make("TOOLBOX", folder=True)
    for shut in (twins.Shut(roots=frozenset({toolbox})), twins.Shut(names=frozenset({"TOOLBOX"}))):
        folder, why = _home(world, "TOOLBOX", shut)
        assert folder is None and "Cratekit's trees" in why


def test_a_twins_year_folder_is_never_a_home(world):
    world.make(twins.folder_name(2025), folder=True)
    folder, why = _home(world, twins.folder_name(2025))
    assert folder is None and "twins' folder" in why


def test_a_root_playlist_of_the_name_is_no_home(world):
    world.make("TOOLBOX")
    folder, why = _home(world, "TOOLBOX")
    assert folder is None and "a playlist, not a folder" in why


def test_a_root_name_one_invisible_mark_away_is_not_the_folder(world):
    world.make("TOOL\u200bBOX", folder=True)
    folder, why = _home(world, "TOOLBOX")
    assert folder is None and "invisible mark" in why


def test_two_root_nodes_of_the_name_are_no_home_and_both_are_named(world):
    first = world.make("TOOLBOX", folder=True)
    second = world.make("TOOLBOX ", folder=True)
    folder, why = _home(world, "TOOLBOX")
    assert folder is None and f"row {first}" in why and f"row {second}" in why


# The account read


class Counting(outbound_fakes.FakeAccount):
    """The fake account, naming every folder whose playlists were listed."""

    def __init__(self) -> None:
        super().__init__({})
        self.listed: list[str] = []

    def folder_playlists(self, folder_id: str) -> dict[str, str]:
        self.listed.append(folder_id)
        return super().folder_playlists(folder_id)


def test_the_account_read_lists_only_a_root_folder_rekordbox_names_and_never_a_year():
    account = Counting()
    account.folder_names.update({"f-tool": "TOOLBOX", "f-year": "2026", "f-else": "Elsewhere"})
    account.placed.update({"p-a": "f-tool", "p-b": "f-year", "p-c": "f-else"})
    found = twins.places(account, {"TOOLBOX", "2026", "Mine"}, ["p-a", "p-b", "p-c"])
    assert dict(found.by_account) == {"p-a": "TOOLBOX"}
    assert account.listed == ["f-tool"]
    assert twins.places(account, {"TOOLBOX"}, []) == twins.Places()


def test_a_playlist_two_account_folders_list_is_twice_and_has_no_home(world, cfg):
    account = outbound_fakes.FakeAccount({})
    account.folder_names.update({"f-a": "TOOLBOX", "f-b": "WORKSHOP"})
    account.placed.update({"p-a": "f-a"})
    real = account.folder_playlists
    account.folder_playlists = lambda folder_id: {**real(folder_id), "p-a": "x"}  # type: ignore[method-assign]
    found = twins.places(account, {"TOOLBOX", "WORKSHOP"}, ["p-a"])
    assert dict(found.twice) == {"p-a": ("TOOLBOX", "WORKSHOP")} and not found.by_account
    world.make("TOOLBOX", folder=True)
    with world.opened() as handle:
        (planned,) = twins.plan_landing(handle, [("p-a", "Peak")], year=2026, paired=(), places=found)
    assert planned.folder.name == YEAR and "2 folders" in planned.home_why


# The SQL confinement of a move


MOVE_BEFORE = _tables(
    {
        "20": ("20", YEAR, "root", 1, 1, 0),
        "21": ("21", NAME, "20", 0, 1, 0),
        "22": ("22", "Other twin", "20", 0, 2, 0),
        "30": ("30", "TOOLBOX", "root", 1, 2, 0),
        "31": ("31", "Kept By Hand", "30", 0, 1, 0),
    },
    {"m1": ("m1", "21", "1", 0)},
)


def _move_after(**rows) -> object:
    playlists = dict(MOVE_BEFORE.playlists)
    playlists.update({"21": ("21", NAME, "30", 0, 2, 0), "22": ("22", "Other twin", "20", 0, 1, 0)})
    playlists.update(rows)
    return _tables(playlists, dict(MOVE_BEFORE.memberships))


def test_the_confinement_admits_a_move_and_its_old_siblings_closing_up():
    assert twins.addition_violations(
        MOVE_BEFORE, _move_after(), folders={}, playlists={}, moved={"21": "30"}
    ) == []


@pytest.mark.parametrize(
    "rows",
    [
        {"21": ("21", "Renamed", "30", 0, 2, 0)},
        {"21": ("21", NAME, "20", 0, 1, 0)},
        {"21": ("21", NAME, "31", 0, 2, 0)},
        {"21": ("21", NAME, "30", 0, 2, 1)},
        {"21": ("21", NAME, "30", 1, 2, 0)},
        {"30": ("30", "TOOLBOX renamed", "root", 1, 2, 0)},
        {"31": ("31", "Kept By Hand", "20", 0, 1, 0)},
    ],
)
def test_the_confinement_refuses_what_the_move_does_not_explain(rows):
    assert twins.addition_violations(
        MOVE_BEFORE, _move_after(**rows), folders={}, playlists={}, moved={"21": "30"}
    )


def test_a_move_no_plan_names_is_refused():
    assert twins.addition_violations(MOVE_BEFORE, _move_after(), folders={}, playlists={})


# Round one's findings, each pinned


def test_a_moved_twin_whose_account_playlist_is_deleted_never_returns_to_the_account(world, cfg):
    """A twin in its home is an ordinary playlist to discovery, so a forgotten one is released."""
    twin, _toolbox = _landed(world, cfg)
    _moved(world)
    world.delete(PEAK)
    exited(sync_pair())
    assert pairs.PairStore(cfg).all() == {}
    assert twin in pairs.PairStore(cfg).released().rekordbox
    made_before = set(world.account.playlists)
    exited(sync_pair())
    assert set(world.account.playlists) == made_before, "the deleted playlist came back"
    assert pairs.PairStore(cfg).all() == {}
    assert _parent(world, twin) == _toolbox and world.held(twin) == ROWS


def test_nothing_moved_says_no_twin_can_move_beside_the_one_it_names(world, cfg):
    _twin, toolbox = _landed(world, cfg)
    world.make(NAME, parent=toolbox)
    envelope = exited(drive(VERB))
    said = next(one["message"] for one in envelope["warnings"] if one["code"] == twins_cli.NOTHING)
    assert "no twin can move to its home" in said


def test_another_apps_folder_is_never_a_home(world):
    world.make("DEADCA7", folder=True)
    folder, why = _home(world, "DEADCA7")
    assert folder is None and "another app's folder" in why


def test_a_move_that_reads_back_elsewhere_or_with_other_rows_is_refused_after_the_commit(world, cfg):
    _twin, _toolbox = _landed(world, cfg)
    plan = twins_cli.planned(cfg)
    done = twins_cli.written(cfg, plan)
    twins.assert_read_back(plan, done)
    (moved,) = done.moved
    for wrong in (replace(moved, parent_id="elsewhere"), replace(moved, read_back=moved.read_back[1:])):
        with pytest.raises(CratekitError) as refused:
            twins.assert_read_back(plan, replace(done, moved=(wrong,)))
        assert refused.value.cause.reason == "session-committed-unverified"


def test_a_twin_a_job_names_is_made_in_its_home(world, cfg):
    from cratekit.label import catalogue

    toolbox = world.make("TOOLBOX", folder=True)
    world.account.folder_names[TOOL] = "TOOLBOX"
    world.playlist(PEAK, NAME, [remote(one) for one in ROWS], folder=TOOL)
    with world.opened() as handle:
        plan = twins.plan_backfill(
            cfg, handle, remote=None, found=catalogue.resolve(cfg), own={PEAK: NAME},
            excluded=(), paired=(), named=[("2026", PEAK, NAME)],
            places=twins.Places(by_account={PEAK: "TOOLBOX"}), shut=twins.Shut(),
        )
    (made,) = plan.made
    assert made.folder.folder_id == toolbox
    done = twins_cli.written(cfg, plan)
    twins.assert_read_back(plan, done)
    (twin,) = done.twins
    assert _parent(world, twin.playlist_id) == toolbox and world.held(twin.playlist_id) == ROWS
    assert world.folder() == [], "a year folder was made for a twin that has a home"


# Round two's finding, and the class one file over


def _owned_job(world, cfg, monkeypatch, playlist_id: str, folder: str):
    from tests.test_owned_whole_twins import _job

    world.playlist(playlist_id, f"Owned {playlist_id}", [remote(one) for one in ROWS], folder=folder)
    return _job(cfg, playlist_id, {remote(one): "owned" for one in ROWS}, monkeypatch)


def _by_jobs(*job_ids: str):
    from tests.test_owned_whole_twins import _by_twin_job

    return _by_twin_job(*job_ids)


def test_a_job_names_a_twin_made_in_its_home_through_the_verb(world, cfg, monkeypatch):
    toolbox = world.make("TOOLBOX", folder=True)
    world.account.folder_names[TOOL] = "TOOLBOX"
    job = _owned_job(world, cfg, monkeypatch, "acc-own", TOOL)
    done = exited(_by_jobs(job.job_id))
    assert done["data"]["totals"]["made"] == 1
    twin = pairs.PairStore(cfg).get("acc-own").rekordbox_id
    assert _parent(world, twin) == toolbox and world.held(twin) == ROWS
    assert world.folder() == []


def test_a_home_holding_a_jobs_twin_name_makes_it_in_the_year_folder_and_says_why(
    world, cfg, monkeypatch
):
    toolbox = world.make("TOOLBOX", folder=True)
    world.make("Owned acc-own", parent=toolbox)
    world.account.folder_names[TOOL] = "TOOLBOX"
    job = _owned_job(world, cfg, monkeypatch, "acc-own", TOOL)
    asked = exited(drive(["sync", "twins", "--job", job.job_id]), ExitCode.DECISION_REQUIRED)
    assert "'TOOLBOX' already holds a playlist named 'Owned acc-own'" in (
        asked["cause"]["detail"]["shown"]["twins"]
    )
    done = exited(_by_jobs(job.job_id))
    assert done["data"]["totals"]["made"] == 1
    twin = pairs.PairStore(cfg).get("acc-own").rekordbox_id
    assert _parent(world, twin) == world.folder()[0] and world.held(twin) == ROWS


def test_two_jobs_one_homed_and_one_not_each_land_in_their_own_folder(world, cfg, monkeypatch):
    toolbox = world.make("TOOLBOX", folder=True)
    world.account.folder_names[TOOL] = "TOOLBOX"
    homed = _owned_job(world, cfg, monkeypatch, "acc-home", TOOL)
    rooted = _owned_job(world, cfg, monkeypatch, "acc-root", "")
    exited(_by_jobs(homed.job_id, rooted.job_id))
    held = pairs.PairStore(cfg).all()
    assert _parent(world, held["acc-home"].rekordbox_id) == toolbox
    assert _parent(world, held["acc-root"].rekordbox_id) == world.folder()[0]


def test_a_made_twin_that_reads_back_in_another_folder_is_refused(world, cfg, monkeypatch):
    toolbox = world.make("TOOLBOX", folder=True)
    world.account.folder_names[TOOL] = "TOOLBOX"
    world.playlist(PEAK, NAME, [remote(one) for one in ROWS], folder=TOOL)
    from cratekit.label import catalogue

    with world.opened() as handle:
        plan = twins.plan_backfill(
            cfg, handle, remote=None, found=catalogue.resolve(cfg), own={PEAK: NAME},
            excluded=(), paired=(), named=[("2026", PEAK, NAME)],
            places=twins.Places(by_account={PEAK: "TOOLBOX"}), shut=twins.Shut(),
        )
    done = twins_cli.written(cfg, plan)
    (made,) = done.twins
    assert made.parent_id == toolbox
    with pytest.raises(CratekitError) as refused:
        twins.assert_read_back(plan, replace(done, twins=(replace(made, parent_id="elsewhere"),)))
    assert refused.value.cause.reason == "session-committed-unverified"


# The second layers, each reached on its own (the table's zeros)


def test_the_landings_own_recheck_refuses_a_home_doubled_or_taken_since_its_plan(world):
    toolbox = world.make("TOOLBOX", folder=True)
    where = twins.Places(by_account={"p-a": "TOOLBOX"})
    with world.opened() as handle:
        planned = twins.plan_landing(handle, [("p-a", "Quiet Tools")], year=2026, paired=(),
                                     places=where)
    assert planned[0].folder.folder_id == toolbox
    second = world.make("TOOLBOX", folder=True)
    with world.opened() as handle, pytest.raises(CratekitError) as refused:
        twins.recheck_landing(handle, planned)
    assert refused.value.cause.reason == "decision-stale"
    world.write("UPDATE djmdPlaylist SET rb_local_deleted = 1 WHERE ID = ?", second)
    with world.opened() as handle:
        twins.recheck_landing(handle, planned)
    world.make("Quiet Tools", parent=toolbox)
    with world.opened() as handle, pytest.raises(CratekitError) as refused:
        twins.recheck_landing(handle, planned)
    assert refused.value.cause.reason == "decision-stale"


def test_the_move_planner_itself_passes_over_a_pair_not_marked_twin(world, cfg):
    twin, _toolbox = _landed(world, cfg, twin=False)
    held = pairs.PairStore(cfg).all()
    assert not held[PEAK].twin
    with world.opened() as handle:
        planned = twins.plan_moves(
            handle, held, twins.Places(by_account={PEAK: "TOOLBOX"}), twins.Shut()
        )
    assert planned == ()


def test_the_confinement_refuses_a_moved_row_changing_any_column_its_move_does_not_name():
    columns = ("ID", "Name", "ParentID", "Attribute", "Seq", "SmartList", rb_writer.SOFT_DELETE_COLUMN)
    before = rb_writer.NodeTables(
        playlist_columns=columns,
        playlists={
            "20": ("20", YEAR, "root", 1, 1, "", 0),
            "21": ("21", NAME, "20", 0, 1, "", 0),
            "30": ("30", "TOOLBOX", "root", 1, 2, "", 0),
        },
        membership_columns=MOVE_BEFORE.membership_columns,
        memberships=dict(MOVE_BEFORE.memberships),
        content=dict(MOVE_BEFORE.content),
    )
    after = replace(before, playlists={**before.playlists, "21": ("21", NAME, "30", 0, 1, "", 0)})
    assert twins.addition_violations(before, after, folders={}, playlists={}, moved={"21": "30"}) == []
    smart = replace(before, playlists={**before.playlists, "21": ("21", NAME, "30", 0, 1, "x", 0)})
    (said,) = twins.addition_violations(before, smart, folders={}, playlists={}, moved={"21": "30"})
    assert "SmartList" in said and "its move does not explain" in said


def test_a_root_folder_of_the_name_in_another_case_is_no_home_by_the_rule_itself(world):
    """The rule alone, not only the account read before it: case counts, as for the keep folders."""
    world.make("Toolbox", folder=True)
    assert _home(world, "TOOLBOX") == (None, "")
    with world.opened() as handle:
        (planned,) = twins.plan_landing(
            handle, [("p-a", "Quiet Tools")], year=2026, paired=(),
            places=twins.Places(by_account={"p-a": "TOOLBOX"}),
        )
    assert planned.folder.name == YEAR and planned.home_why == ""
