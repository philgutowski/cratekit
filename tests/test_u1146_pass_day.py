"""U1146: a landing names by the day its pass began, so a gate left overnight applies in the morning.

A pass's name carries the instant it began, its run with the colons taken out.
That instant on the local calendar is the day the landing's batch, its filed
folder and its INBOX playlist are named by, in the rehearsal, the live plan, a
continuation of the landing's own run and a fresh plan of the pass alike. The
calendar is pinned through ``batch_name.calendar_today`` and the zone through
TZ, so one test reads two days: a pass begun at 01:08Z on the 18th began on the
evening of the 17th in New York."""

from __future__ import annotations

import os
import time
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from cratekit.core.exit_codes import ExitCode
from cratekit.intake import batch_name, missing_cli, shelve
from tests import test_intake_land_native as land
from tests.cli_drive import drive
from tests.test_intake_land_account_playlists_native import _stage, swept
from tests.test_intake_land_native import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_intake_land_native import _release_process_locks as _release_process_locks
from tests.test_intake_land_native import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_intake_land_native import library as library  # noqa: PLC0414
from tests.test_intake_land_native import machine as machine  # noqa: PLC0414
from tests.test_intake_land_native import native_library as native_library  # noqa: PLC0414
from tests.test_intake_land_native import silence as silence  # noqa: PLC0414

EVENING = date(2026, 12, 17)
MORNING = date(2026, 12, 18)
#: A pass begun at 20:08 on the 17th in New York, which is 01:08Z on the 18th.
RUN = "2026-12-18T01:08:00Z-ab12cd34ef56ab12"
PASS = missing_cli.synced_name(RUN)
#: What a pass with no intake job of its own names its batch, on its day.
BATCH = "2026-12-17 Downloads"
ZONE = "America/New_York"


@pytest.fixture
def new_york():
    """The local calendar is New York's for the test, put back after."""
    before = os.environ.get("TZ")
    os.environ["TZ"] = ZONE
    time.tzset()
    try:
        yield
    finally:
        if before is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = before
        time.tzset()


class Calendar:
    """The local calendar's day, which a test turns."""

    day = EVENING


@pytest.fixture
def calendar(monkeypatch) -> Calendar:
    held = Calendar()
    monkeypatch.setattr(batch_name, "calendar_today", lambda: held.day)
    return held


@pytest.fixture
def cfg(native_library, silence, new_york, calendar):
    """The native library with one file staged, on the evening of the 17th in New York."""
    cfg, _root = native_library
    land._stage(cfg, silence, "One.flac")
    return cfg


def _verb(pass_name: str = PASS) -> list[str]:
    return ["intake", "land", "--pass", pass_name]


def _filed(cfg, batch: str) -> Path:
    """The folder a native landing files ``batch`` in, by the date its name carries."""
    when, said = shelve.filed_parts(batch, on=date(1999, 1, 1))
    return shelve.processed_root(cfg) / f"{when.year}" / shelve.filed_name(when, said)


# Reading the day off the pass
def test_a_pass_name_gives_back_the_instant_it_began_and_its_local_day(new_york):
    began = datetime(2026, 12, 18, 1, 8, tzinfo=timezone.utc)
    assert batch_name.pass_started(PASS) == began
    assert batch_name.pass_day(PASS) == EVENING
    os.environ["TZ"] = "UTC"
    time.tzset()
    assert batch_name.pass_day(PASS) == MORNING


@pytest.mark.parametrize(
    "name",
    [
        None,
        "",
        RUN,
        RUN.replace(":", ""),
        "2026-12-17 Downloads",
        "hand-pass",
        "x" + PASS,
        PASS + "x",
        PASS.replace("ab12cd34", "AB12CD34"),
        "2026-13-18T010800Z-ab12_synced",
        "2026-12-18T250800Z-ab12_synced",
        "2026-12-18T01:08:00Z-ab12_synced",
        "2026-12-18T010800Z-_synced",
        "2026-12-18T010800-ab12_synced",
    ],
)
def test_a_name_that_is_not_a_pass_s_has_no_day(name):
    assert batch_name.pass_started(name) is None
    assert batch_name.pass_day(name) is None


def test_the_day_is_held_only_inside_the_landing(calendar):
    calendar.day = MORNING
    assert batch_name.today() == MORNING
    with batch_name.named_on(EVENING, PASS):
        assert batch_name.today() == EVENING
        assert batch_name.named_on_facts()[batch_name.NAMES_DATED].startswith("2026-12-17")
        with batch_name.named_on(None, None):
            assert batch_name.today() == MORNING and batch_name.named_on_facts() == {}
        assert batch_name.today() == EVENING
    assert batch_name.today() == MORNING
    assert batch_name.named_on_facts() == {}


# The landing
def test_a_gate_answered_after_the_day_turns_applies_on_the_evening_rehearsal(cfg, calendar):
    """The sitting's landing: rehearsed and asked on the evening, answered and applied next morning."""
    rehearsed = land._rehearse(_verb())
    asked = land._asked(_verb())
    shown, run_id = asked["cause"]["detail"]["shown"], asked["run_id"]
    assert shown["digest"] == rehearsed["data"]["digest"]
    assert shown["lands in"] == str(_filed(cfg, BATCH))
    assert batch_name.NAMES_DATED not in shown, "the evening's own day was called another"
    calendar.day = MORNING
    decided, envelope = drive(["run", "decide", run_id, land.GATE, "apply", "--actor", "a-person"])
    assert decided == int(ExitCode.OK), envelope
    code, acted = drive(["--run", run_id, *_verb()])
    assert code == int(ExitCode.OK), acted
    assert (_filed(cfg, BATCH) / "One.flac").is_file()
    assert not _filed(cfg, "2026-12-18 Downloads").exists()
    # U1162: the INBOX playlist reads the pass's month at the end; the folder, its day.
    query = "SELECT COUNT(*) FROM djmdPlaylist WHERE Name = ?"
    assert land._query(cfg, query, "Downloads dec 26") == [(1,)]
    assert land._query(cfg, query, BATCH) == [(0,)]
    assert land._staged_names(cfg) == []


def test_a_pass_continued_after_midnight_plans_by_its_first_day_and_says_so(cfg, calendar):
    """A fresh plan of the pass the next morning, as ``sync land --pass-run`` plans one."""
    evening = land._shown(_verb())
    calendar.day = MORNING
    morning = land._shown(_verb())
    assert morning["digest"] == evening["digest"]
    assert morning["lands in"] == evening["lands in"] == str(_filed(cfg, BATCH))
    said = morning[batch_name.NAMES_DATED]
    assert "2026-12-17" in said and PASS in said and "today is 2026-12-18" in said, said


def test_a_plan_that_differs_otherwise_is_still_stale_in_the_morning(cfg, calendar, silence):
    asked = land._asked(_verb())
    run_id = asked["run_id"]
    decided, envelope = drive(["run", "decide", run_id, land.GATE, "apply", "--actor", "a-person"])
    assert decided == int(ExitCode.OK), envelope
    land._stage(cfg, silence, "Two.flac")
    calendar.day = MORNING
    code, acted = drive(["--run", run_id, *_verb()])
    assert code != int(ExitCode.OK), acted
    assert acted["cause"]["reason"] == "decision-stale", acted["cause"]
    assert not _filed(cfg, BATCH).exists()


def test_a_new_pass_on_the_new_day_takes_its_own_day_and_a_free_name(cfg, calendar, silence):
    land._landed_ok(_verb())
    assert (_filed(cfg, BATCH) / "One.flac").is_file()
    calendar.day = MORNING
    land._stage(cfg, silence, "Two.flac")
    # Begun at 10:00 on the 18th in New York.
    morning = missing_cli.synced_name("2026-12-18T15:00:00Z-cd34ef56ab12cd34")
    shown = land._shown(_verb(morning))
    assert shown["lands in"] == str(_filed(cfg, "2026-12-18 Downloads"))
    assert batch_name.NAMES_DATED not in shown
    # Another pass begun on the 17th takes that day's next free name.
    late = missing_cli.synced_name("2026-12-17T23:00:00Z-ef56ab12cd34ef56")
    shown = land._shown(_verb(late))
    assert shown["lands in"] == str(_filed(cfg, f"{BATCH} 2"))
    assert "2026-12-17" in shown[batch_name.NAMES_DATED]


def test_a_landing_named_by_no_pass_names_by_today(cfg, calendar):
    calendar.day = MORNING
    for verb in (_verb("hand-pass"), ["intake", "land"]):
        shown = land._shown(verb)
        assert shown["lands in"] == str(_filed(cfg, "2026-12-18 Downloads")), verb
        assert batch_name.NAMES_DATED not in shown


def test_an_account_playlist_s_month_word_is_the_pass_s_across_a_month_s_turn(calendar):
    """A pass begun on the last evening of November names its account playlists ``nov 26``."""
    calendar.day = date(2026, 12, 1)
    assert batch_name.inbox_names(["Deep Cuts"], (), batch="b") == ("Deep Cuts dec 26",)
    with batch_name.named_on(date(2026, 11, 30), PASS):
        assert batch_name.inbox_names(["Deep Cuts"], (), batch="b") == ("Deep Cuts nov 26",)


def test_a_pass_across_new_year_makes_its_twin_in_the_calendar_s_year_and_reads_stale(
        native_library, silence, new_york, calendar):
    """The twins' year is the calendar's, as ``sync twins`` reads it, so the one plan that
    may still differ the next morning is a twin's across New Year: asked again, never written
    into the year the account's folder is not in."""
    cfg, _root = native_library
    began = missing_cli.synced_name("2027-01-01T01:08:00Z-ab12cd34ef56ab12")
    swept(cfg, {"pl-a": ("Sunset Warmup", ("One",))}, run_id="2027-01-01T01:08:00Z-ab12cd34ef56ab12")
    _stage(cfg, silence, "One")
    calendar.day = date(2026, 12, 31)
    verb = _verb(began)
    land._rehearse(verb)
    asked = land._asked(verb)
    assert "Custom Playlists 2026" in str(asked["cause"]["detail"]["shown"]["custom playlist twins"])
    calendar.day = date(2027, 1, 1)
    morning = land._shown(verb)
    assert "Custom Playlists 2027" in str(morning["custom playlist twins"])
    assert morning["lands in"] == asked["cause"]["detail"]["shown"]["lands in"]
    decided, envelope = drive(
        ["run", "decide", asked["run_id"], land.GATE, "apply", "--actor", "a-person"])
    assert decided == int(ExitCode.OK), envelope
    code, acted = drive(["--run", asked["run_id"], *verb])
    assert code != int(ExitCode.OK) and acted["cause"]["reason"] == "decision-stale", acted
