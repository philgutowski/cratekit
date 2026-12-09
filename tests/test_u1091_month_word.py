"""U1091: a date Cratekit appends to a playlist name reads ``apr 26``, lower case.

The writer is :func:`batch_name.month_word`; every reader that finds a playlist
by recomputing its name finds one made in the old form too, and no reader that
reads a name back for its date loses it.
"""

from __future__ import annotations

import locale
from datetime import date

import pytest

from cratekit.core import jobs
from cratekit.core.taxonomy import default_taxonomy
from cratekit.export import set_common
from cratekit.intake import batch_name, set_playlist
from cratekit.intake import cli as intake_cli
from cratekit.modules.reports import aging
from cratekit.modules.reports.export import LibraryView, Playlist
from tests.test_inbox_rotate import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_inbox_rotate import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_inbox_rotate import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_inbox_rotate import machine as machine  # noqa: PLC0414
from tests.test_inbox_rotate import native_library as native_library  # noqa: PLC0414

WORDS = set_playlist.SetWords("Public Service NYC", "Live at Signal", date(2026, 2, 1))
POSTED = date(2026, 3, 25)


class _NoStrftime(date):
    """A day that refuses to be formatted by the locale."""

    def strftime(self, _fmt):
        raise AssertionError("month_word must not follow the locale")

    def __format__(self, _spec):
        raise AssertionError("month_word must not format the date itself")


def _job(frozen: str = "", created: str = "") -> jobs.Job:
    payload = {
        intake_cli.PAGE: {
            "title": "Public Service NYC - Live at Signal",
            "uploader": "Public Service NYC",
            "upload_date": "20260325",
        },
    }
    if frozen:
        payload[intake_cli.PLAYLIST_NAME] = frozen
    return jobs.Job(
        job_id="j-1", handler_key=set_playlist.SET_KEY, payload=payload,
        config_fingerprint="", config_toml="", library_id="", state=jobs.JobState.SUCCEEDED,
        created=created, updated="",
    )


def test_month_word_is_three_lower_case_letters_and_two_digits_for_every_month():
    said = [batch_name.month_word(date(2026, month, 28)) for month in range(1, 13)]
    assert said == [
        "jan 26", "feb 26", "mar 26", "apr 26", "may 26", "jun 26",
        "jul 26", "aug 26", "sep 26", "oct 26", "nov 26", "dec 26",
    ]
    assert [batch_name.month_word(date(2000 + year, 1, 1)) for year in range(10)] == [
        f"jan 0{year}" for year in range(10)
    ]
    assert batch_name.month_word(date(2005, 9, 30)) == "sep 05"
    assert batch_name.month_word(date(2100, 4, 1)) == "apr 00"


def test_month_word_never_follows_the_locale():
    assert batch_name.month_word(_NoStrftime(2026, 4, 27)) == "apr 26"
    before = locale.setlocale(locale.LC_TIME)
    try:
        for name in ("de_DE.UTF-8", "fr_FR.UTF-8", "C.UTF-8", "C"):
            try:
                locale.setlocale(locale.LC_TIME, name)
            except locale.Error:
                continue
            assert batch_name.month_word(date(2026, 5, 3)) == "may 26"
            assert batch_name.month_word(date(2026, 12, 9)) == "dec 26"
    finally:
        locale.setlocale(locale.LC_TIME, before)


def test_an_account_playlist_lands_in_inbox_under_the_month_and_twice_in_a_month_counts(
    monkeypatch,
):
    monkeypatch.setattr(batch_name, "today", lambda: date(2026, 12, 9))
    first = batch_name.inbox_names(["Melodic and Deep"], (), batch="2026-12-09 Tidal playlists")
    assert first == ("Melodic and Deep dec 26",)
    monkeypatch.setattr(batch_name, "today", lambda: date(2026, 12, 23))
    again = batch_name.inbox_names(["Melodic and Deep"], first, batch="2026-12-23 Tidal playlists")
    assert again == ("Melodic and Deep dec 26 2",)
    # A name INBOX holds in the old form is never renamed and takes nothing from the new.
    old = batch_name.inbox_names(["Melodic and Deep"], ("Melodic and Deep 2026-12-01",), batch="b")
    assert old == ("Melodic and Deep dec 26",)
    assert batch_name.dated("Lisa_10_27_26", date(2026, 10, 27)) == "Lisa_10_27_26 oct 26"


def test_a_batch_name_keeps_its_leading_iso_date(monkeypatch, tmp_path):
    monkeypatch.setattr(batch_name, "today", lambda: date(2026, 10, 3))
    monkeypatch.setattr(batch_name, "recorded_names", lambda _cfg: frozenset())
    monkeypatch.setattr(batch_name.landing, "target_dir", lambda _cfg, name: tmp_path / name)
    assert batch_name.free(None, "2026-10-03 Tidal playlists") == "2026-10-03 Tidal playlists"
    assert batch_name.is_default_shape("2026-10-03 Tidal playlists")
    assert not batch_name.is_default_shape("Melodic and Deep dec 26")


def test_a_set_playlist_ends_in_the_sets_month_word_and_its_old_form_is_kept_for_readers():
    named = "3_25_26 Public Service NYC Live at Signal feb 26"
    assert set_playlist.playlist_name(WORDS, on=POSTED) == named
    assert set_playlist.playlist_names(WORDS, on=POSTED) == (
        named, "3_25_26 Public Service NYC Live at Signal 2-26",
    )
    assert batch_name.old_set_month_word(date(2026, 5, 1)) == "5-26"


def test_a_set_job_frozen_in_the_old_form_keeps_landing_under_that_name():
    old = "3_25_26 Public Service NYC Live at Signal 2-26"
    job = _job(frozen=old)
    asked: list[str] = []
    assert set_playlist.name_found(job, WORDS, lambda one: asked.append(one) or False) == old
    assert asked == []
    assert set_common._names_for_job(job)[0] == old


def test_a_job_with_no_frozen_name_is_found_under_the_new_form_then_the_old(monkeypatch):
    monkeypatch.setattr(set_playlist, "today", lambda: POSTED)
    new, old = set_playlist.playlist_names(WORDS)
    job = _job()
    assert set_playlist.name_found(job, WORDS, {old}.__contains__) == old
    assert set_playlist.name_found(job, WORDS, {new, old}.__contains__) == new
    assert set_playlist.name_found(job, WORDS, set().__contains__) is None
    spelled = set_playlist.name_found(job, WORDS, {"X" + old}.__contains__, spell="X{}".format)
    assert spelled == "X" + old
    assert set_playlist.name_found(job, None, lambda _one: True) is None


def test_export_set_finds_a_set_playlist_in_the_new_form_and_in_the_old():
    job = _job(created="2026-10-09T12:00:00+00:00")
    words = set_playlist.words_for(job)
    assert words.month == date(2026, 3, 1)
    names = set_common._names_for_job(job)
    queued = date(2026, 10, 9)
    assert names == (
        "3_25_26 Public Service NYC Live at Signal mar 26",
        "10_09_26 Public Service NYC Live at Signal mar 26",
        "3_25_26 Public Service NYC Live at Signal 3-26",
        "10_09_26 Public Service NYC Live at Signal 3-26",
    )
    assert names[1::2] == set_playlist.playlist_names(words, on=queued)


def test_the_aging_report_dates_a_month_word_name_from_the_first_of_that_month():
    assert aging._MONTH_WORDS == batch_name.MONTH_WORDS
    first = date(2026, 12, 1)
    assert aging.parse_intake_date("Melodic and Deep dec 26") == first
    assert aging.parse_intake_date("Melodic and Deep dec 26 2") == first
    assert aging.intake_dating("Melodic and Deep dec 26") == (first, True)
    # Only the lower case Cratekit writes: a name typed ``Lisa Mar 22`` stays undated.
    assert aging.parse_intake_date("Melodic and Deep DEC 26") is None
    assert aging.parse_intake_date("Lisa Mar 22") is None
    # The month word dates the name ahead of a date the account's own name carries,
    # inside it or at its front.
    assert aging.intake_dating("Phil 9-30-26 dec 26") == (first, True)
    assert aging.intake_dating("Phil 10_8_26 dec 26 2") == (first, True)
    assert aging.parse_intake_date("jan 05") == date(2005, 1, 1)
    # The old forms read as before; a front date on or after the month word's month
    # (a set's posted day) wins, an earlier one does not.
    assert aging.parse_intake_date("Melodic and Deep 2026-12-09") == date(2026, 12, 9)
    assert aging.intake_dating("Lisa_10_27_26 oct 26") == (date(2026, 10, 1), True)
    assert aging.intake_dating("Phil 9-30-26") == (date(2026, 9, 30), False)
    assert aging.intake_dating("3_9_26_phil dec 26") == (first, True)
    assert aging.intake_dating("02_19_26 lisa dec 26 2") == (first, True)
    assert aging.intake_dating("12_05_26 lisa dec 26") == (date(2026, 12, 5), False)
    assert aging.intake_dating("3_9_26_phil") == (date(2026, 3, 9), False)
    assert aging.parse_intake_date("3_25_26 Public Service NYC Live at Signal feb 26") == date(
        2026, 3, 25
    )
    # Only at the end, and only a whole word.
    assert aging.parse_intake_date("Mar 22 Remixes") is None
    assert aging.parse_intake_date("Summer 26") is None
    assert aging.parse_intake_date("Melodic and Deep dec 2026") is None


@pytest.mark.parametrize(
    ("name", "band"),
    [("Melodic and Deep dec 26", "current"), ("Melodic and Deep oct 26", "expired")],
)
def test_the_aging_report_bands_a_new_form_inbox_playlist_as_it_banded_the_old(name, band):
    intake = default_taxonomy().intake
    view = LibraryView(
        entries=(),
        playlists=(Playlist(path=(intake.display, name), track_ids=("1",)),),
        folders=((intake.display,),),
    )
    report = aging.intake_aging(
        view,
        intake=intake,
        thresholds=aging.AgingThresholds(stale_days=14, expired_days=30),
        today=date(2026, 12, 9),
    )
    assert [one.display for one in getattr(report, band)] == [name]


@pytest.mark.parametrize("name", ["Sunset Warmup 2026-08-24", "Sunset Warmup aug 26"])
def test_inbox_rotation_recognises_and_ages_a_new_form_name_as_it_did_the_old(
        native_library, name):
    """Rotation ages an account playlist by its record, so the name's form changes nothing."""
    from datetime import timedelta

    from cratekit.intake import rotate
    from tests.test_inbox_rotate import TODAY, _node, _plan
    from tests.test_inbox_rotate_account_playlists import (
        BATCH,
        _batch_folder,
        _intake_record,
        _shown,
    )

    cfg, root_id = native_library
    _node(cfg, name, under=root_id, age=0)
    _batch_folder(cfg)
    _intake_record(cfg, TODAY - timedelta(days=40), [{"name": name, "batch": BATCH}])
    batch = _shown(_plan(cfg))[name]
    assert isinstance(batch, rotate.Batch)
    assert (batch.recognised_by, batch.aged_from) == (
        rotate.BY_RECORDED_NAME, rotate.AGED_FROM_RECORD,
    )
    assert (batch.age_days, batch.action) == (40, rotate.MOVE)


def test_a_set_landings_archive_finds_a_ledger_name_made_before_u1091(monkeypatch):
    """The archive plan of a set job with no frozen name asks the ledger under both forms."""
    from cratekit.export import set_cli
    from cratekit.intake import land_cli
    from cratekit.modules.outbound import ledger

    monkeypatch.setattr(set_playlist, "today", lambda: POSTED)
    new, old = set_playlist.playlist_names(WORDS)
    recorded: set[str] = {old}
    monkeypatch.setattr(ledger, "set_playlist", lambda _cfg, name: object() if name in recorded else None)
    planned: list[str] = []
    monkeypatch.setattr(
        set_cli, "plan_archive_named", lambda _cfg, name, *, pass_name: planned.append(name) or name
    )
    assert land_cli._plan_set_archive(None, set_job=_job(), words=WORDS, pass_name="p") == old
    recorded.add(new)
    assert land_cli._plan_set_archive(None, set_job=_job(), words=WORDS, pass_name="p") == new
    recorded.clear()
    assert land_cli._plan_set_archive(None, set_job=_job(), words=WORDS, pass_name="p") is None
    assert planned == [old, new]
