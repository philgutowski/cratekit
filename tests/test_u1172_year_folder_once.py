"""U1172, R-2672: the first landing of a year beside an owned twin makes one year folder.

A pass's landing waits at its gate while its owned step (``cli/sync_owned_step.py``,
R-2667) leaves an owned whole playlist's twin waiting at ``sync.twins.approve``,
and no ``Custom Playlists <year>`` exists yet, so both plans would make it. Both
are real here, on one disposable database: the native landing of one swept
account playlist, and the twin of another the account lists with every track
owned. The gates are answered with ``run decide`` in both orders, and what the
second does is read off its own refusal or write: it refuses ``decision-stale``,
writing nothing, and planned again it writes into the folder the first made.
The calendar is pinned through ``batch_name.calendar_today``, the seam the
landing's twins and ``sync twins`` read their year from, and the zone through
TZ. Nothing here is real (D1).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest

from cratekit.cli import gates, sync_land, sync_owned_step
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import batch_name, missing_cli, rehearsal, rehearsal_rule
from cratekit.modules.outbound import pairs
from cratekit.sync import twins, twins_cli
from tests import test_intake_land_native as land
from tests._sync_builders import exited
from tests.cli_drive import drive
from tests.test_intake_land_account_playlists_native import _stage, swept
from tests.test_intake_land_native import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_intake_land_native import _release_process_locks as _release_process_locks
from tests.test_intake_land_native import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_intake_land_native import library as library  # noqa: PLC0414
from tests.test_intake_land_native import machine as machine  # noqa: PLC0414
from tests.test_intake_land_native import native_library as native_library  # noqa: PLC0414
from tests.test_intake_land_native import silence as silence  # noqa: PLC0414
from tests.test_outbound_workers import _less_work as _less_work  # noqa: PLC0414
from tests.test_owned_whole_twins import _job
from tests.test_sync_twins import World, isrc, remote
from tests.test_u1146_pass_day import new_york as new_york  # noqa: PLC0414

#: The day the pass begins and is answered on, unless a test turns it.
DAY = date(2027, 1, 2)
#: A pass begun at 10:15 on 2 January in New York.
RUN = "2027-01-02T15:15:00Z-cd34ef56ab12cd34"
#: A pass begun at 15:00 on New Year's Eve in New York.
EVE_RUN = "2026-12-31T20:00:00Z-ab12cd34ef56ab12"
#: The swept playlist the landing lands, which is its twin's name too.
LANDED = "Sunset Warmup"
#: The account playlist taken owned whole, whose twin the owned step plans.
OWNED = "acc-owned"
OWNED_NAME = "Instrumental Tracks"
#: The library rows the owned playlist's tracks are, matched by ISRC.
OWNED_ROWS = ("1", "2")
#: The landing's and the owned twin's names, each in the one year folder.
BOTH = [OWNED_NAME, LANDED]


class Calendar:
    """The local calendar's day, which a test turns."""

    day = DAY


@pytest.fixture
def calendar(monkeypatch) -> Calendar:
    held = Calendar()
    monkeypatch.setattr(batch_name, "calendar_today", lambda: held.day)
    return held


class Pass:
    """The landing and the owned twin of one pass, on one database."""

    def __init__(self, cfg, world: World, job_id: str, run: str) -> None:
        self.cfg = cfg
        self.world = world
        self.job_id = job_id
        self.verb = ["intake", "land", "--pass", missing_cli.synced_name(run)]
        self.row = {
            "playlist": OWNED, "name": OWNED_NAME, "job": job_id, "marked": True, "paired": False,
        }

    def landing_asked(self) -> str:
        """The landing rehearsed where the rule asks and brought to its gate, as the pass does."""
        code, rehearsed = drive([*self.verb, "--rehearse", "--if-required"])
        assert code == int(ExitCode.OK), rehearsed
        return land._asked(self.verb)["run_id"]

    def twin_asked(self) -> dict:
        """The owned step's twin planned to its gate, answering nothing."""
        chain = sync_land._report(None, pairs=True)
        (twin,) = sync_owned_step.plan_owned(chain, [self.row])
        return twin

    def answer_twin(self, twin: dict) -> tuple[int, dict]:
        """The app's Approve on the twin: actor app, bound to the digest shown, continued."""
        return _app(twin["run"], twins_cli.APPROVE_GATE, "approve")

    def answer_landing(self, run_id: str) -> tuple[int, dict]:
        """The app's Approve on the landing, bound to the digest its window shows now."""
        return _app(run_id, land.GATE, "apply")

    def folders(self, year: int) -> list[str]:
        """Every live top level folder of the year's name, by id."""
        return self.world.folder(str(year))

    def held(self, year: int) -> list[str]:
        """The names inside the one folder of the year's name, which there must be."""
        (folder,) = self.folders(year)
        return sorted(
            str(name) for (name,) in self.world.sql(
                "SELECT Name FROM djmdPlaylist WHERE ParentID = ? "
                "AND COALESCE(rb_local_deleted, 0) = 0", folder,
            )
        )

    def paired_in(self, year: int) -> None:
        """Both account playlists paired as twins, each with its twin in the year's one folder."""
        (folder,) = self.folders(year)
        held = pairs.PairStore(self.cfg).all()
        landed = next(key for key in held if key != OWNED)
        for key in (OWNED, landed):
            assert held[key].twin, key
            ((parent,),) = self.world.sql(
                "SELECT ParentID FROM djmdPlaylist WHERE ID = ?", held[key].rekordbox_id
            )
            assert str(parent) == folder, key


class _ASecondOn(datetime):
    """The clock a rehearsal is stamped from, one second on (R-3028)."""

    @classmethod
    def now(cls, tz=None):
        return datetime.now(tz) + timedelta(seconds=1)


def _app(run_id: str, gate: str, option: str) -> tuple[int, dict]:
    """``run decide`` as the menu bar app's Approve gives it, continued."""
    digest = gates.load(run_id).offers[gate]
    return drive([
        "run", "decide", run_id, gate, option, "--actor", "app", "--expect-digest", digest,
        "--continue",
    ])


def _stale(code: int, envelope: dict) -> dict:
    """The refusal of an answer bound to a plan that has changed since, nothing written."""
    assert code == int(ExitCode.DECISION_STALE), envelope
    cause = envelope["cause"]
    assert cause["reason"] == "decision-stale", cause
    return cause["detail"]


def _pass(native_library, silence, monkeypatch, run: str = RUN) -> Pass:
    cfg, _root = native_library
    world = World(cfg, monkeypatch)
    for one in OWNED_ROWS:
        land._execute(cfg, "UPDATE djmdContent SET ISRC = ? WHERE ID = ?", isrc(one), one)
    world.playlist(OWNED, OWNED_NAME, [remote(one) for one in OWNED_ROWS], folder="")
    job = _job(cfg, OWNED, {remote(one): "owned" for one in OWNED_ROWS}, monkeypatch)
    swept(cfg, {"pl-a": (LANDED, ("One",))}, run_id=run)
    _stage(cfg, silence, "One")
    return Pass(cfg, world, job.job_id, run)


@pytest.fixture
def both(native_library, silence, monkeypatch, new_york, calendar) -> Pass:
    return _pass(native_library, silence, monkeypatch)


# ---------------------------------------------------------------------------
# The brief's scenarios


def test_the_twin_approved_first_leaves_the_landing_stale_and_planned_again_into_its_folder(both):
    run_id = both.landing_asked()
    twin = both.twin_asked()
    assert twin["state"] == sync_owned_step.WAITING, twin
    exited(both.answer_twin(twin))
    assert both.held(2027) == [OWNED_NAME]
    planned = gates.load(run_id).offers[land.GATE]
    detail = _stale(*both.answer_landing(run_id))
    # NOTHING WRITTEN, and the plan is made again in place under the same run.
    assert both.held(2027) == [OWNED_NAME] and len(pairs.PairStore(both.cfg).all()) == 1
    # The refusal names the folder only as the plan always did, the same line before and
    # after (a residual of U1172's); what moved is the folder's row, made since the plan.
    assert detail["shown"]["custom playlist twins"] == f"{twins.folder_name(2027)} / {LANDED}"
    assert detail["expected"] == planned and detail["actual"] != planned
    assert gates.load(run_id).offers[land.GATE] == detail["actual"] != planned
    # The app may still apply it: a plan that only adds, its rehearsal skipped.
    assert detail["shown"]["rehearsal_verdict"]["verdict"] == "skipped"
    exited(both.answer_landing(run_id))
    assert both.held(2027) == BOTH, "a second folder, or a twin outside the first"
    both.paired_in(2027)


def test_the_landing_approved_first_leaves_the_twin_stale_and_planned_again_into_its_folder(both):
    run_id = both.landing_asked()
    twin = both.twin_asked()
    exited(both.answer_landing(run_id))
    assert both.held(2027) == [LANDED]
    _stale(*both.answer_twin(twin))
    assert both.held(2027) == [LANDED], "a stale twin was written"
    again = both.twin_asked()
    # The answered run is stale, so the step plans a fresh one and names the old to clear.
    assert again["state"] == sync_owned_step.WAITING and again["run"] != twin["run"], again
    assert [one["run"] for one in again["stale_runs"]] == [twin["run"]]
    exited(both.answer_twin(again))
    assert both.held(2027) == BOTH
    both.paired_in(2027)


def test_a_rehearsed_landing_after_the_twin_is_refused_to_the_app_until_rehearsed_again(
    both, monkeypatch
):
    """The landing the rule rehearses: its rehearsal saw no folder, so its plan now differs
    in what it writes, which the app never applies; rehearsed again, it lands in the one folder."""
    monkeypatch.setattr(rehearsal_rule, "threshold", lambda _cfg: 0)
    run_id = both.landing_asked()
    exited(both.answer_twin(both.twin_asked()))
    detail = _stale(*both.answer_landing(run_id))
    assert detail["shown"]["rehearsal_verdict"]["verdict"] == "differs-in-writes"
    assert "twins" in " ".join(detail["shown"]["rehearsal_verdict"]["fields"])
    code, refused = both.answer_landing(run_id)
    assert code != int(ExitCode.OK) and refused["cause"]["reason"] == "rehearsal-verdict-refused"
    assert both.held(2027) == [OWNED_NAME], "the app applied a write its rehearsal never saw"
    # A kept rehearsal's time is to the second, and two in one second tie (R-3028).
    monkeypatch.setattr(rehearsal, "datetime", _ASecondOn)
    both.landing_asked()
    exited(both.answer_landing(run_id))
    assert both.held(2027) == BOTH
    both.paired_in(2027)


def test_a_folder_made_by_hand_between_plan_and_answer_is_used_by_both_and_none_is_made(both):
    run_id = both.landing_asked()
    twin = both.twin_asked()
    made = both.world.make(twins.folder_name(2027), folder=True)
    _stale(*both.answer_landing(run_id))
    _stale(*both.answer_twin(twin))
    assert both.folders(2027) == [made] and both.held(2027) == []
    exited(both.answer_landing(run_id))
    exited(both.answer_twin(both.twin_asked()))
    assert both.folders(2027) == [made]
    assert both.held(2027) == BOTH
    both.paired_in(2027)


def test_two_folders_of_the_year_leave_both_twins_unplanned_and_make_nothing(both):
    first = both.world.make(twins.folder_name(2027), folder=True)
    second = both.world.make(twins.folder_name(2027), folder=True)
    run_id = both.landing_asked()
    twin = both.twin_asked()
    unplaceable = "rekordbox holds 2 top level folders named 'Custom Playlists 2027'"
    shown = land._shown(both.verb)["custom playlist twins"]
    assert shown.startswith(f"{LANDED} gets none: ") and unplaceable in shown, shown
    # THE OWNED STEP SAYS WHY, never that there was nothing to plan.
    assert twin["state"] == sync_owned_step.SAME and twin["run"] is None, twin
    assert unplaceable in twin["message"] and "made no twin" in twin["message"], twin
    code, verb = drive(["sync", "twins", "--job", both.job_id])
    assert code == int(ExitCode.OK) and verb["outcome"] == "no_op", verb
    (left,) = [one for one in verb["data"]["items"] if one["action"] == twins.LEFT]
    assert unplaceable in left["why"]
    (nothing,) = [one["message"] for one in verb["warnings"] if one["code"] == twins_cli.NOTHING]
    assert "has its twin already" not in nothing and "no twin can be made" in nothing, nothing
    exited(both.answer_landing(run_id))
    assert both.folders(2027) == [first, second]
    for folder in (first, second):
        assert both.world.sql("SELECT ID FROM djmdPlaylist WHERE ParentID = ?", folder) == []
    assert pairs.PairStore(both.cfg).all() == {}


def test_a_pass_begun_on_new_years_eve_answered_on_new_years_day(
    native_library, silence, monkeypatch, new_york, calendar
):
    """The batch is named by the pass's day (U1146); the twins, the landing's and the owned
    step's alike, go in the calendar's year folder when they are written."""
    calendar.day = date(2026, 12, 31)
    eve = _pass(native_library, silence, monkeypatch, run=EVE_RUN)
    run_id = eve.landing_asked()
    twin = eve.twin_asked()
    shown = land._shown(eve.verb)
    assert shown["custom playlist twins"] == f"{twins.folder_name(2026)} / {LANDED}"
    calendar.day = date(2027, 1, 1)
    # Each plan read 2026; the calendar reads 2027 now, so each is stale and planned again.
    _stale(*eve.answer_landing(run_id))
    _stale(*eve.answer_twin(twin))
    exited(eve.answer_landing(run_id))
    exited(eve.answer_twin(eve.twin_asked()))
    assert eve.held(2027) == BOTH and eve.folders(2026) == []
    eve.paired_in(2027)
    ((batch,),) = land._query(
        eve.cfg, "SELECT COUNT(*) FROM djmdContent WHERE FolderPath LIKE ?",
        "%/Processed_Tracks/2026/12_31_26 Tidal playlists/One.flac",
    )
    assert batch == 1, "the batch was not named by the pass's day"


def test_the_owned_steps_name_for_a_left_twin_is_the_verbs():
    assert sync_owned_step.TWINS_LEFT == twins_cli.LEFT


def test_a_twin_verb_with_nothing_left_still_says_the_twin_is_had():
    """A job whose playlist is paired already: the line that was there before U1172."""
    record = sync_owned_step.read(
        sync_owned_step.TWIN, "job-1", int(ExitCode.OK),
        {"outcome": "no_op", "warnings": [{"code": twins_cli.NOTHING, "message": "had"}]},
    )
    assert record["message"].endswith("had nothing to plan, so no gate waits"), record
    marked = sync_owned_step.read(
        sync_owned_step.MARK, "job-1", int(ExitCode.OK),
        {"outcome": "no_op", "warnings": [{"code": twins_cli.LEFT, "message": "not a mark's"}]},
    )
    assert "not a mark's" not in marked["message"], marked


def test_a_twin_left_unmade_while_its_run_waits_says_why_it_is_withdrawn(both):
    """Round one's fifth pattern: a waiting twin whose year folder now holds its name."""
    twin = both.twin_asked()
    folder = both.world.make(twins.folder_name(2027), folder=True)
    both.world.make(OWNED_NAME, parent=folder)
    again = both.twin_asked()
    assert again["state"] == sync_owned_step.WITHDRAWN and again["run"] == twin["run"], again
    why = again["message"].split("its offer withdrawn: ", 1)[1]
    assert f"already holds a playlist named '{OWNED_NAME}'" in why, again
