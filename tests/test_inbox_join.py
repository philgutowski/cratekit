"""U1217: a later landing of an account playlist joins the INBOX playlist it has.

Every scenario the brief names, driven through ``crate intake land`` on a
disposable library, and the finder and its records read on their own. D1 applies.
"""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from cratekit.core import config, rb_writer, session
from cratekit.core.cause import CratekitError, refuse
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import (
    account_playlists,
    batch_name,
    inbox_join,
    inbox_order,
    ingest,
    land_native,
    missing_cli,
    native,
    rotate,
)
from tests import cutover_fixtures
from tests import test_intake_land_account_playlists_native as acct
from tests import test_intake_land_native as land
from tests.cli_drive import drive

_platform_seams = acct._platform_seams
_release_process_locks = acct._release_process_locks
acknowledged, library, machine = acct.acknowledged, acct.library, acct.machine
native_library, pinned_day, silence = acct.native_library, acct.pinned_day, acct.silence

ARCHIVE = inbox_order.archive_display(land.DECLARED)
RUNS = (
    "2026-10-03T101500Z-aa01", "2026-10-10T101500Z-aa02", "2026-10-17T101500Z-aa03",
    "2026-10-24T101500Z-aa04",
)


class Inbox:
    """A native library whose passes land one after another, each its own run."""

    def __init__(self, cfg: config.Config, root_id: str, silence: Path) -> None:
        self.cfg, self.root_id, self.silence = cfg, root_id, silence
        self.passes = iter(RUNS)

    def pass_of(self, listed: dict[str, tuple[str, tuple[str, ...]]], *files: str) -> list[str]:
        """A pass swept and its files staged, nothing landed. Answers its landing."""
        run = next(self.passes)
        acct.swept(self.cfg, listed, run_id=run)
        acct._staged(self.cfg, self.silence, *files)
        return acct._land(missing_cli.synced_name(run))

    def lands(self, listed: dict[str, tuple[str, tuple[str, ...]]], *files: str) -> tuple[dict, dict]:
        """A pass swept and landed through both acts: the envelope and the gate's facts."""
        return self.land(self.pass_of(listed, *files))

    def land(self, verb: list[str]) -> tuple[dict, dict]:
        code, acted, refused = land._two_acts(verb)
        assert code == int(ExitCode.OK), acted
        return acted, refused["cause"]["detail"]["shown"]

    def reads(self) -> dict[str, list[str]]:
        """Every live playlist directly under INBOX and its live titles, but Analyze."""
        return acct._inbox(self.cfg, self.root_id)

    def id_of(self, name: str) -> str:
        ((found,),) = land._query(
            self.cfg, "SELECT ID FROM djmdPlaylist WHERE Name = ? AND rb_local_deleted = 0", name
        )
        return str(found)

    def content(self, title: str) -> str:
        ((found,),) = land._query(self.cfg, "SELECT ID FROM djmdContent WHERE Title = ?", title)
        return str(found)

    def entries(self) -> list[dict]:
        """Every account playlist entry a landing recorded, oldest first."""
        records = sorted(session.records(self.cfg), key=lambda one: (one.started, one.session_id))
        return [e for r in records for e in r.detail.get(native.INBOX_PLAYLISTS_KEY) or ()]

    def takes_off(self, playlist: str, title: str) -> None:
        """A person takes ``title`` off, as the writer marks a removed membership."""
        with acct._opened(self.cfg) as db:
            rb_writer.remove_memberships(
                db, db.get_playlist(ID=self.id_of(playlist)), [self.content(title)]
            )
            rb_writer.commit_guarded(db, removals=(rb_writer.MEMBERSHIP_TABLE,))

    def moves(self, playlist: str, folder_id: str) -> None:
        with acct._opened(self.cfg) as db:
            db.move_playlist(
                db.get_playlist(ID=self.id_of(playlist)), parent=db.get_playlist(ID=folder_id)
            )
            db.session.commit()

    def renames(self, playlist: str, name: str) -> None:
        with acct._opened(self.cfg) as db:
            db.rename_playlist(db.get_playlist(ID=self.id_of(playlist)), name)
            db.session.commit()

    def folder(self, *names: str) -> str:
        """A folder under INBOX, or a folder's folder, made when absent."""
        under = self.root_id
        for name in names:
            held = land._query(
                self.cfg, "SELECT ID FROM djmdPlaylist WHERE Name = ? AND ParentID = ?", name, under
            )
            under = str(held[0][0]) if held else cutover_fixtures.add_folder(
                self.cfg, name, under=under
            )
        return under


@pytest.fixture
def inbox(native_library, silence) -> Inbox:
    cfg, root_id = native_library
    return Inbox(cfg, root_id, silence)


def _line(shown: dict) -> str:
    (line,) = shown["account playlists"]
    return line


A = "pl-a"
WARMUP = "Sunset Warmup oct 26"


def _first(inbox: Inbox, *titles: str) -> str:
    """The first landing of ``Sunset Warmup``, and the playlist it made."""
    inbox.lands({A: ("Sunset Warmup", titles)}, *titles)
    assert inbox.reads() == {WARMUP: list(titles)}
    return inbox.id_of(WARMUP)


# A later landing joins

def test_two_new_tracks_join_mid_list_in_the_accounts_order_and_no_second_playlist_is_made(inbox):
    made = _first(inbox, "One", "Two", "Three")
    acted, shown = inbox.lands(
        {A: ("Sunset Warmup", ("One", "Four", "Two", "Five", "Three"))}, "Four", "Five"
    )
    assert inbox.reads() == {WARMUP: ["One", "Four", "Two", "Five", "Three"]}
    assert inbox.id_of(WARMUP) == made
    assert _line(shown) == (
        f"{WARMUP} (3 track(s) before, 2 added, 5 after), the account's Sunset Warmup"
    )
    (written,) = [item for item in acted["data"]["items"] if item.get("account") == A]
    assert (written["id"], written["count"], written["added"]) == (made, 5, 2)
    assert acted["data"]["totals"]["memberships"] == 2 and not acct._left(acted)
    # Its numbers run 1 to N, every membership it held still the row it was.
    numbers = land._query(
        inbox.cfg, "SELECT TrackNo FROM djmdSongPlaylist WHERE PlaylistID = ? ORDER BY TrackNo", made
    )
    assert [int(one) for (one,) in numbers] == [1, 2, 3, 4, 5]


def test_the_next_months_landing_joins_and_the_name_keeps_its_first_month(inbox, monkeypatch):
    _first(inbox, "One")
    monkeypatch.setattr(batch_name, "today", lambda: date(2026, 11, 2))
    inbox.lands({A: ("Sunset Warmup", ("Two", "One"))}, "Two")
    assert inbox.reads() == {WARMUP: ["Two", "One"]}


def test_the_record_names_the_joined_playlist_and_the_rows_this_landing_added(inbox):
    made = _first(inbox, "One")
    inbox.lands({A: ("Sunset Warmup", ("Two", "One"))}, "Two")
    first, second = inbox.entries()
    assert set(first) == {"id", "name", "account", "pass"}
    assert second == {
        "id": made, "name": WARMUP, "account": A, "pass": missing_cli.synced_name(RUNS[1]),
        "joined": True, "added": [inbox.content("Two")],
    }


def test_a_track_the_account_dropped_is_kept_after_the_listed_ones(inbox):
    _first(inbox, "One", "Two", "Three")
    inbox.lands({A: ("Sunset Warmup", ("Three", "Four", "One"))}, "Four")
    assert inbox.reads() == {WARMUP: ["Three", "Four", "One", "Two"]}


def test_a_track_taken_off_by_hand_stays_off_and_is_named(inbox):
    _first(inbox, "One", "Two", "Three")
    inbox.takes_off(WARMUP, "Two")
    acted, shown = inbox.lands({A: ("Sunset Warmup", ("One", "Two", "Three", "Four"))}, "Four")
    live = land._query(
        inbox.cfg, "SELECT c.Title FROM djmdSongPlaylist s JOIN djmdContent c ON c.ID = s.ContentID "
        "WHERE s.PlaylistID = ? AND COALESCE(s.rb_local_deleted, 0) = 0 ORDER BY s.TrackNo",
        inbox.id_of(WARMUP))
    assert [title for (title,) in live] == ["One", "Three", "Four"]
    assert "2 track(s) before, 1 added, 3 after" in _line(shown)
    (warning,) = acct._left(acted)
    assert "2. Probe - Two" in warning["message"]
    assert inbox_join.TAKEN_OFF in warning["message"]


def test_a_track_the_library_already_held_joins_when_no_earlier_landing_listed_it(inbox):
    """The other side of the hand removed rule: newly listed and owned is newly added."""
    acct._owned(inbox.cfg, inbox.silence, ("Held",))
    _join_after_owned(inbox)


def _join_after_owned(inbox: Inbox) -> None:
    inbox.lands({A: ("Sunset Warmup", ("One",))}, "One")
    inbox.lands({A: ("Sunset Warmup", ("Held", "One", "Two"))}, "Two")
    assert inbox.reads()[WARMUP] == ["Held", "One", "Two"]


def test_an_earlier_job_that_cannot_be_read_adds_only_the_landings_files_and_says_so(
        inbox, monkeypatch):
    acct._owned(inbox.cfg, inbox.silence, ("Held",))
    inbox.lands({A: ("Sunset Warmup", ("One",))}, "One")
    verb = inbox.pass_of({A: ("Sunset Warmup", ("Held", "One", "Two"))}, "Two")
    read = missing_cli.job_reports
    first = next(job for job in _jobs(inbox.cfg) if missing_cli.in_pass(job, missing_cli.synced_name(RUNS[0])))

    def damaged(store, job):
        if job.job_id == first.job_id:
            raise missing_cli._unusable("its reports are damaged", "queue it again")
        return read(store, job)

    monkeypatch.setattr(missing_cli, "job_reports", damaged)
    acted, shown = inbox.land(verb)
    assert inbox.reads()[WARMUP] == ["One", "Two"]
    assert "only this landing's files are added" in _line(shown)
    assert "its reports are damaged" in _line(shown)
    (warning,) = acct._left(acted)
    assert inbox_join.EARLIER_UNREAD in warning["message"]


def _jobs(cfg: config.Config):
    from cratekit.core import jobs
    with jobs.open_store() as store:
        return batch_name.succeeded_intake_jobs(store, cfg)


# Its name

def test_a_renamed_account_playlist_renames_the_joined_one_and_keeps_its_month(inbox, monkeypatch):
    made = _first(inbox, "One")
    monkeypatch.setattr(batch_name, "today", lambda: date(2026, 11, 2))
    _acted, shown = inbox.lands({A: ("Late Warmup", ("One", "Two"))}, "Two")
    assert inbox.reads() == {"Late Warmup oct 26": ["One", "Two"]}
    assert inbox.id_of("Late Warmup oct 26") == made
    assert f"renamed from {WARMUP}" in _line(shown)
    # And again: the record's name is the one it was given, so it renames once more.
    inbox.lands({A: ("Early Warmup", ("One", "Two", "Three"))}, "Three")
    assert inbox.reads() == {"Early Warmup oct 26": ["One", "Two", "Three"]}


def test_a_name_a_person_gave_it_stays_through_every_later_landing(inbox):
    _first(inbox, "One")
    inbox.renames(WARMUP, "Peak Hour Picks")
    inbox.lands({A: ("Late Warmup", ("One", "Two"))}, "Two")
    assert inbox.reads() == {"Peak Hour Picks": ["One", "Two"]}
    assert inbox.entries()[-1]["given"] == WARMUP
    inbox.lands({A: ("Early Warmup", ("One", "Two", "Three"))}, "Three")
    assert inbox.reads() == {"Peak Hour Picks": ["One", "Two", "Three"]}


def test_a_new_name_another_playlist_holds_is_counted_past_it(inbox):
    _first(inbox, "One")
    acct._made(inbox.cfg, inbox.root_id, "Late Warmup oct 26")
    inbox.lands({A: ("Late Warmup", ("One", "Two"))}, "Two")
    assert inbox.reads() == {
        "Late Warmup oct 26": [], "Late Warmup oct 26 2": ["One", "Two"]
    }


@pytest.mark.parametrize(
    ("was", "given", "account", "said"),
    [
        # The name kept: unchanged, counted, undated from before U175, and redated by the verb.
        ("Deep Cuts oct 26", "Deep Cuts oct 26", "Deep Cuts", "Deep Cuts oct 26"),
        ("Deep Cuts oct 26 2", "Deep Cuts oct 26 2", "Deep Cuts", "Deep Cuts oct 26 2"),
        ("Deep Cuts", "Deep Cuts", "Deep Cuts", "Deep Cuts"),
        ("Deep Cuts 2", "Deep Cuts 2", "Deep Cuts", "Deep Cuts 2"),
        ("Deep Cuts oct 26", "Deep Cuts 2026-10-03", "Deep Cuts", "Deep Cuts oct 26"),
        # Renamed on the account: the month stays, whichever form was given.
        ("Deep Cuts oct 26", "Deep Cuts 2026-10-03", "Slow Cuts", "Slow Cuts oct 26"),
        ("Deep Cuts sep 26 2", "Deep Cuts sep 26 2", "Slow Cuts", "Slow Cuts sep 26"),
        ("Deep Cuts", "Deep Cuts", "Slow Cuts", "Slow Cuts aug 26"),
        # An account name that itself ends in a month is not taken apart.
        ("Best of oct 26", "Best of oct 26", "Best of oct 26", "Best of oct 26"),
        # A person's.
        ("Mine", "Deep Cuts oct 26", "Slow Cuts", "Mine"),
        ("Deep Cuts nov 26", "Deep Cuts oct 26", "Slow Cuts", "Deep Cuts nov 26"),
        ("Deep Cuts oct 26", "Deep Cuts oct 26 2", "Slow Cuts", "Deep Cuts oct 26"),
    ],
)
def test_the_name_a_joined_playlist_takes(was, given, account, said):
    known = inbox_join.Recorded("5", given, "2026-08-09T12:00:00Z")
    name, _given = batch_name.joined_name(inbox_join.Found(known, was, "1"), account, [was, given])
    assert name == said


# Archived, deleted, moved

def test_an_archived_one_comes_back_to_inbox_and_is_joined_there(inbox):
    made = _first(inbox, "One")
    inbox.moves(WARMUP, inbox.folder(ARCHIVE, "2026"))
    assert inbox.reads().get(WARMUP) is None
    _acted, shown = inbox.lands({A: ("Sunset Warmup", ("One", "Two"))}, "Two")
    assert inbox.reads()[WARMUP] == ["One", "Two"] and inbox.id_of(WARMUP) == made
    assert f"back from {ARCHIVE} / 2026" in _line(shown)
    assert next(iter(inbox.reads())) == WARMUP


def test_an_archived_one_that_gains_nothing_stays_archived(inbox):
    inbox.lands({A: ("Sunset Warmup", ("One",)), "pl-b": ("Deep Cuts", ("Two",))}, "One", "Two")
    inbox.moves(WARMUP, inbox.folder(ARCHIVE, "2026"))
    _acted, shown = inbox.lands(
        {A: ("Late Warmup", ("One",)), "pl-b": ("Deep Cuts", ("Two", "Three"))}, "Three")
    assert WARMUP not in inbox.reads() and inbox.id_of(WARMUP)
    assert f"stays in {ARCHIVE} / 2026" in shown["account playlists"][0]
    assert [one["account"] for one in inbox.entries()] == [A, "pl-b", "pl-b"]


def _deletes(inbox: Inbox, playlist: str) -> str:
    """A person deletes ``playlist`` in rekordbox, which marks its row. Answers the row."""
    made = inbox.id_of(playlist)
    land._execute(
        inbox.cfg, f"UPDATE djmdPlaylist SET {rb_writer.SOFT_DELETE_COLUMN} = 1 WHERE ID = ?", made)
    return made


def _session(inbox: Inbox, workflow: str, *, detail: dict | None = None, **stamps) -> None:
    """A standing session record of another verb, begun and ended now unless given."""
    now = datetime.now().astimezone()
    stamps = {"started": now, "ended": now, **stamps}
    record = session.SessionRecord(
        session_id=f"{now:%Y-%m-%dT%H%M%S}Z-{workflow}", workflow=workflow,
        state=session.SessionState.CLOSED, detail=detail or {},
        **{key: one.isoformat() for key, one in stamps.items()})
    session.write_record(record, inbox.cfg)


def test_one_a_person_deleted_is_never_made_again_and_its_track_is_in_no_batch(inbox):
    _first(inbox, "One")
    _deletes(inbox, WARMUP)
    acted, shown = inbox.lands({A: ("Sunset Warmup", ("One", "Two"))}, "Two", "Loose")
    # The one file no account playlist lists is all the batch playlist holds.
    assert list(inbox.reads().values()) == [["Loose"]]
    assert shown["INBOX playlists you deleted"] == [
        "Sunset Warmup (none is made again; 1 new track(s): Probe - Two)"]
    assert shown["account playlists"] == []
    (warning,) = [w for w in acted["warnings"] if w["code"] == land_native.INBOX_DELETED]
    assert "Sunset Warmup" in warning["message"] and "Probe - Two" in warning["message"]
    # It still joined the collection and Analyze.
    analyze = inbox.id_of(native.ANALYZE)
    assert inbox.content("Two") in land._members(inbox.cfg, analyze)
    newest = max(session.records(inbox.cfg), key=lambda one: one.started)
    assert newest.detail[inbox_join.DELETED_KEY] == [
        {"account": A, "name": "Sunset Warmup", "added": [inbox.content("Two")]}]
    assert native.INBOX_PLAYLISTS_KEY not in newest.detail
    # And the landing after it reads the same.
    inbox.lands({A: ("Late Warmup", ("One", "Two", "Three"))}, "Three")
    assert not [name for name in inbox.reads() if "Warmup" in name]


def test_a_deleted_ones_track_still_reaches_its_twin_and_another_playlist_that_lists_it(inbox):
    from cratekit.sync import twins

    _first(inbox, "One")
    _deletes(inbox, WARMUP)
    _acted, shown = inbox.lands(
        {A: ("Sunset Warmup", ("One", "Two")), "pl-b": ("Deep Cuts", ("Two", "Three"))},
        "Two", "Three")
    assert inbox.reads() == {"Deep Cuts oct 26": ["Two", "Three"]}
    assert "batch playlist holds" in shown and "nothing" in shown["batch playlist holds"]
    # The first landing paired its twin, which ``sync pair`` keeps, so none is made twice.
    held = land._query(
        inbox.cfg, "SELECT p.Name FROM djmdPlaylist p JOIN djmdPlaylist f ON p.ParentID = f.ID "
        "WHERE f.Name LIKE ? ORDER BY p.Name", f"{twins.FOLDER_PREFIX} %")
    assert [name for (name,) in held] == ["Deep Cuts", "Sunset Warmup"]


def _comes_back(inbox: Inbox) -> None:
    _acted, shown = inbox.lands({A: ("Sunset Warmup", ("One", "Two"))}, "Two")
    held = {name: tracks for name, tracks in inbox.reads().items() if name != ARCHIVE}
    assert held == {WARMUP: ["One", "Two"]}
    assert "INBOX playlists you deleted" not in shown


def test_one_a_merge_removed_is_no_persons_deletion(inbox):
    made = _first(inbox, "One")
    _deletes(inbox, WARMUP)
    _session(inbox, "inbox-merge-once", detail={
        "inbox_merge": {"groups": [{"keep": "999", "pieces": ["999", made]}]}})
    _comes_back(inbox)


@pytest.mark.parametrize("held", [True, False])
def test_one_the_rotation_removed_from_the_archive_gets_a_new_playlist(inbox, held):
    """U1232, U1217: gone for its copy elsewhere or for its age, a new track makes it a new one."""
    from cratekit.core import tree_registry

    made = _first(inbox, "One")
    inbox.moves(WARMUP, inbox.folder(ARCHIVE, "2026"))
    if not held:
        # Its permanent copy gone, so its age alone removes it.
        land._execute(
            inbox.cfg, "UPDATE djmdPlaylist SET rb_local_deleted = 1 WHERE Name = 'Sunset Warmup'")
    later = date.today() + timedelta(days=0 if held else 200)
    with acct._opened(inbox.cfg, require_closed=True) as db:
        plan = rotate.plan_rotation(
            inbox.cfg, db, declared=land.DECLARED, registry=tree_registry.read(inbox.cfg), today=later)
        (one,) = plan.removals
        assert (one.playlist_id, one.holder is not None) == (made, held)
        assert not held or one.holder.name == "Sunset Warmup"
        rotate.apply_rotation(
            inbox.cfg, db, plan, declared=land.DECLARED,
            analysis_roots=[Path(inbox.cfg.library.root)])
    # Known by its identifier alone, whatever time its row carries.
    land._execute(
        inbox.cfg, "UPDATE djmdPlaylist SET updated_at = '2020-01-01 00:00:00.000 +00:00' "
        "WHERE ID = ?", made)
    _comes_back(inbox)
    assert inbox.id_of(WARMUP) != made


@pytest.mark.parametrize("stopped", ["_record_rotation_commit", "_read_back"])
def test_a_rotation_stopped_after_its_commit_still_reads_as_cratekits_removal(
        inbox, monkeypatch, stopped):
    """U1232: killed before its record, or stopped after it, what it named is no person's deletion."""
    from cratekit.core import tree_registry

    made = _first(inbox, "One")
    inbox.moves(WARMUP, inbox.folder(ARCHIVE, "2026"))

    def killed(*_args, **_kwargs):
        raise KeyboardInterrupt
    with acct._opened(inbox.cfg, require_closed=True) as db, monkeypatch.context() as at:
        plan = rotate.plan_rotation(
            inbox.cfg, db, declared=land.DECLARED, registry=tree_registry.read(inbox.cfg),
            today=date.today())
        assert [one.playlist_id for one in plan.removals] == [made]
        at.setattr(rotate, stopped, killed)
        with pytest.raises(KeyboardInterrupt):
            rotate.apply_rotation(
                inbox.cfg, db, plan, declared=land.DECLARED,
                analysis_roots=[Path(inbox.cfg.library.root)])
    (record,) = [r for r in session.records(inbox.cfg) if r.workflow == rotate.WORKFLOW]
    assert record.state == session.SessionState.ABANDONED
    land._execute(
        inbox.cfg, "UPDATE djmdPlaylist SET updated_at = '2020-01-01 00:00:00.000 +00:00' "
        "WHERE ID = ?", made)
    _comes_back(inbox)


def test_one_the_old_rotation_removed_for_its_age_is_no_persons_deletion(inbox):
    made = _first(inbox, "One")
    began = datetime.now().astimezone()
    with acct._opened(inbox.cfg) as db:
        rb_writer.remove_playlist_node(db, db.get_playlist(ID=made))
        rb_writer.commit_guarded(
            db, removals=(rb_writer.PLAYLIST_TABLE, rb_writer.MEMBERSHIP_TABLE))
    _session(inbox, "inbox-rotate", started=began, ended=datetime.now().astimezone())
    _comes_back(inbox)


def test_one_gone_since_an_older_library_was_put_back_is_no_persons_deletion(inbox):
    made = _first(inbox, "One")
    for table, column in (("djmdSongPlaylist", "PlaylistID"), ("djmdPlaylist", "ID")):
        land._execute(inbox.cfg, f"DELETE FROM {table} WHERE {column} = ?", made)
    later = datetime.now().astimezone() + timedelta(seconds=5)
    _session(inbox, "backup-restore", started=later, ended=later)
    _comes_back(inbox)


def test_one_whose_landing_was_undone_is_no_persons_deletion(inbox, monkeypatch, tmp_path):
    from cratekit.intake import unland_cli
    from tests.test_intake_unland import _deletion_on, _keep_folders

    _first(inbox, "One")
    _deletion_on(inbox.cfg, monkeypatch)
    _keep_folders(inbox.cfg)
    rows = tmp_path / "rows.txt"
    rows.write_text(inbox.content("One") + "\n")
    code, done, _shown = land._two_acts(
        ["intake", "unland", "--rows", str(rows)], unland_cli.CONFIRM_GATE)
    assert code == int(ExitCode.OK), done
    made = _deletes(inbox, WARMUP)
    read = inbox_join.read(batch_name.records(inbox.cfg))
    assert read.removals.undone == {made}
    _acted, shown = inbox.lands({A: ("Sunset Warmup", ("One", "Two"))}, "Two")
    assert inbox.reads() == {WARMUP: ["Two"]}
    assert "INBOX playlists you deleted" not in shown


def test_one_in_a_folder_a_person_deleted_is_deleted(inbox):
    _first(inbox, "One")
    folder = inbox.folder(ARCHIVE, "2026")
    inbox.moves(WARMUP, folder)
    land._execute(
        inbox.cfg,
        f"UPDATE djmdPlaylist SET {rb_writer.SOFT_DELETE_COLUMN} = 1 WHERE ID = ?", folder)
    _acted, shown = inbox.lands({A: ("Sunset Warmup", ("One", "Two"))}, "Two")
    assert WARMUP not in inbox.reads() and len(shown["INBOX playlists you deleted"]) == 1


def test_the_syncs_own_report_names_the_deleted_playlist_and_what_it_gained(inbox):
    """The pass stops at the landing's gate, so it reports only what that screen warns."""
    from cratekit.cli import tail

    _first(inbox, "One")
    _deletes(inbox, WARMUP)
    verb = inbox.pass_of({A: ("Sunset Warmup", ("One", "Two"))}, "Two")
    chain = tail.Chain(None, "sync.land", "sync land", ("land",), ("sync",), "again")
    with pytest.raises(tail.Attend):
        tail.land(chain, Path(inbox.cfg.paths.download_staging), verb[2:])
    (said,) = [w["message"] for w in chain.warnings if w["code"] == land_native.INBOX_DELETED]
    assert "Sunset Warmup" in said and "1 new track(s): Probe - Two" in said


def test_a_deleted_ones_name_is_free_and_its_missing_track_is_still_named(inbox):
    """A playlist made by hand under the account's own name takes nothing from the landing."""
    _first(inbox, "One")
    _deletes(inbox, WARMUP)
    inbox.lands({"pl-b": ("Deep Cuts", ("Three",))}, "Three")
    inbox.renames("Deep Cuts oct 26", "Sunset Warmup")
    verb = inbox.pass_of({A: ("Sunset Warmup", ("One", "Two", "Miss"))}, "Two")
    acted, _shown = inbox.land(verb)
    assert inbox.reads() == {"Sunset Warmup": ["Three"]}
    (left,) = acct._left(acted)
    assert "Probe - Miss" in left["message"]
    # What it made is the pass's to check, though no INBOX playlist holds it.
    from cratekit.intake import rekordbox_check
    newest = max(session.records(inbox.cfg), key=lambda one: one.started)
    assert rekordbox_check._joined_rows(newest) == [inbox.content("Two")]


def test_a_deletion_is_in_the_plans_digest():
    one = native.PlaylistPlan(name="Sunset Warmup", account=A, account_name="Sunset Warmup", members=())
    assert native._playlist_identity(replace(one, deleted=True)) == {
        **native._playlist_identity(one), "deleted": True}


def test_one_asked_for_by_name_is_made_again_once(inbox):
    from cratekit.cli import gates

    _first(inbox, "One")
    _deletes(inbox, WARMUP)
    gates.save(gates.RunState(
        run_id=RUNS[1], verb="sync all", created="now", argv=("sync", "all", "--only", A)))
    _comes_back(inbox)
    # Deleted again, that same pass landing a late file is no second asking.
    _deletes(inbox, WARMUP)
    acct._staged(inbox.cfg, inbox.silence, "Three")
    known = inbox_join.read(batch_name.records(inbox.cfg)).by_account[A]
    (job,) = [j for j in _jobs(inbox.cfg) if missing_cli.in_pass(j, missing_cli.synced_name(RUNS[1]))]
    pass_name = missing_cli.synced_name(RUNS[1])
    assert not account_playlists.asked_by_name(job.job_id, pass_name, known)
    # Before that landing it was, and only by a run that can be read.
    assert account_playlists.asked_by_name(job.job_id, pass_name, [])
    gates.run_path(RUNS[1]).write_text("[]")
    assert not account_playlists.asked_by_name(job.job_id, pass_name, [])


def test_what_proves_a_persons_deletion():
    def one(key: str, at: str = "2026-10-03T10:00:00Z") -> inbox_join.Recorded:
        return inbox_join.Recorded(key, "Name", at, (), at)

    class Library:
        def __init__(self, **rows) -> None:
            self.rows = rows

        def get_playlist(self, *, ID):  # noqa: N803 - the binding's own name
            found = self.rows.get(f"p{ID}")
            return None if found is None else SimpleNamespace(
                ID=ID, rb_local_deleted=found, updated_at=datetime(2026, 10, 9, 12), Attribute=0)

    none = inbox_join.Removals()
    both = [one("7"), one("8")]
    assert inbox_join.deleted(Library(), both, none)
    assert inbox_join.deleted(Library(p7=1, p8=1), both, none)
    assert not inbox_join.deleted(Library(p7=1, p8=0), both, none)
    assert not inbox_join.deleted(Library(), [], none)
    # A merge's piece is Cratekit's, and the one it kept is the person's to delete.
    merged = inbox_join.removals([_other({"inbox_merge": [{"keep": 8, "pieces": [{"id": "7"}, 8]}]})])
    assert merged.merged == {"7"}
    assert inbox_join.deleted(Library(p7=1, p8=1), both, merged)
    assert not inbox_join.deleted(Library(p7=1), [one("7")], merged)
    # The clear out was at the person's word, so it is theirs.
    cleared = inbox_join.removals([_other({"playlist_clear_out": {"removed": ["7"]}})])
    assert inbox_join.deleted(Library(p7=1), [one("7")], cleared)
    # A merge that cannot be read proves nothing.
    for shape in ({}, None, [{"keep": "", "pieces": ["7"]}], [{"keep": "8", "pieces": [{}]}]):
        unread = inbox_join.removals([_other({"inbox_merge": shape})])
        assert unread.unread and not inbox_join.deleted(Library(), both, unread), shape
    # The rotation's own shape (U1232): one kept elsewhere, and one gone for its age.
    rotated = inbox_join.removals([_other({"inbox_merge": {"groups": [
        {"keep": "9", "pieces": [{"id": "7", "name": "Name"}]},
        {"keep": None, "expired": True, "pieces": [{"id": "8", "name": "Name"}]}]}})])
    assert rotated.merged == {"7", "8"} and not rotated.unread
    assert not inbox_join.deleted(Library(p7=1, p8=1), both, rotated)
    # One that names what it removed, killed and swept days later, explains no other deletion.
    swept = _other({"inbox_merge": {"groups": [
        {"keep": "9", "pieces": [{"id": "7", "name": "Name"}]}]}})
    swept.workflow, swept.state = "inbox-rotate", session.SessionState.ABANDONED
    swept.started, swept.ended = "2026-10-08T10:00:00Z", "2026-10-12T10:00:00Z"
    killed = inbox_join.removals([swept])
    assert killed.merged == {"7"} and not killed.rotated
    assert inbox_join.deleted(Library(p7=1, p8=1), both, killed)
    # Only a library put back after its newest landing explains one not there at all.
    after, before = datetime(2030, 1, 1), datetime(2020, 1, 1)
    assert not inbox_join.deleted(Library(), both, inbox_join.Removals(recovered=(after,)))
    assert inbox_join.deleted(Library(), both, inbox_join.Removals(recovered=(before,)))
    assert inbox_join.deleted(Library(p7=1), [one("7")], inbox_join.Removals(recovered=(after,)))


def _other(detail: dict) -> session.SessionRecord:
    return session.SessionRecord(
        session_id="s", workflow="once", started="2026-10-09T10:00:00Z",
        state=session.SessionState.CLOSED, detail=detail)


def test_one_moved_out_of_inbox_by_hand_is_left_alone_and_a_new_one_is_made(inbox):
    made = _first(inbox, "One")
    inbox.moves(WARMUP, cutover_fixtures.add_folder(inbox.cfg, "WIP"))
    inbox.lands({A: ("Sunset Warmup", ("One", "Two"))}, "Two")
    assert inbox.reads() == {WARMUP: ["One", "Two"]}
    assert len(land._members(inbox.cfg, made)) == 1


def test_one_a_person_filed_in_a_folder_of_their_own_under_inbox_is_left_alone(inbox):
    _first(inbox, "One")
    inbox.moves(WARMUP, inbox.folder("Mine"))
    inbox.lands({A: ("Sunset Warmup", ("One", "Two"))}, "Two")
    # The name is still held under INBOX, so the new one counts past it.
    assert inbox.reads()["Sunset Warmup oct 26 2"] == ["One", "Two"]
    assert land._members(inbox.cfg, inbox.id_of(WARMUP)) == [inbox.content("One")]


# Two of them

def _two_pieces(inbox: Inbox) -> tuple[str, str]:
    """One account playlist in two INBOX playlists, as a landing before U1217 left it."""
    first = _first(inbox, "One")
    inbox.lands({"pl-old": ("Sunset Warmup", ("Two",))}, "Two")
    # The second piece's record names the first's account playlist, as it did then.
    for path in session.log_dir(inbox.cfg).glob("*.json"):
        path.write_text(path.read_text().replace("pl-old", A))
    return first, inbox.id_of("Sunset Warmup oct 26 2")


def test_of_two_live_pieces_the_earliest_landed_is_joined_and_the_gate_names_the_other(
        inbox, monkeypatch):
    first, second = _two_pieces(inbox)
    # The second piece's job is not this account's, so its list is never asked for.
    acted, shown = inbox.lands({A: ("Sunset Warmup", ("One", "Two", "Three"))}, "Three")
    assert inbox.reads() == {
        WARMUP: ["One", "Two", "Three"], "Sunset Warmup oct 26 2": ["Two"]
    }
    assert f"beside Sunset Warmup oct 26 2 (row {second}), left as they are" in _line(shown)
    (written,) = [item for item in acted["data"]["items"] if item.get("account") == A]
    assert written["id"] == first


def test_two_account_playlists_of_one_name_keep_two_inbox_playlists(inbox):
    both = {A: ("Warmup", ("One",)), "pl-b": ("Warmup", ("Two",))}
    inbox.lands(both, "One", "Two")
    assert inbox.reads() == {"Warmup oct 26": ["One"], "Warmup oct 26 2": ["Two"]}
    inbox.lands({A: ("Warmup", ("One", "Three")), "pl-b": ("Warmup", ("Four", "Two"))}, "Three", "Four")
    assert inbox.reads() == {"Warmup oct 26": ["One", "Three"], "Warmup oct 26 2": ["Four", "Two"]}


def test_a_joined_and_a_new_playlist_in_one_landing_never_share_a_name(inbox):
    _first(inbox, "One")
    inbox.lands(
        {A: ("Late Warmup", ("One", "Two")), "pl-b": ("Late Warmup", ("Three",))}, "Two", "Three")
    assert inbox.reads() == {
        "Late Warmup oct 26": ["One", "Two"], "Late Warmup oct 26 2": ["Three"]
    }


# What is never trusted

def test_a_session_record_that_cannot_be_read_refuses_and_nothing_is_joined_by_name(inbox):
    _first(inbox, "One")
    (session.log_dir(inbox.cfg) / "9999-damaged.json").write_text("{")
    verb = inbox.pass_of({A: ("Sunset Warmup", ("One", "Two"))}, "Two")
    code, said = drive(verb)
    assert code != int(ExitCode.OK) and said["cause"]["reason"] == "internal-error", said
    assert inbox.reads() == {WARMUP: ["One"]}
    assert (Path(inbox.cfg.paths.download_staging) / "Two.flac").is_file()


def test_the_finder_itself_refuses_a_record_it_cannot_read_unless_it_joins_nothing(inbox):
    _first(inbox, "One")
    (session.log_dir(inbox.cfg) / "9999-damaged.json").write_text("{")
    with pytest.raises(CratekitError) as refused:
        inbox_join.read(batch_name.records(inbox.cfg))
    assert refused.value.cause.reason == "internal-error"
    assert set(inbox_join.read(session.scan_log(inbox.cfg)[0]).by_account) == {A}


def test_a_playlist_of_the_name_no_record_names_is_never_joined(inbox):
    acct._made(inbox.cfg, inbox.root_id, WARMUP)
    inbox.lands({A: ("Sunset Warmup", ("One",))}, "One")
    assert inbox.reads() == {WARMUP: [], "Sunset Warmup oct 26 2": ["One"]}


@pytest.mark.parametrize("stale", ["a track", "the name", "the folder", "the playlist"])
def test_a_joined_playlist_changed_since_the_plan_refuses_before_anything_is_written(inbox, stale):
    _first(inbox, "One", "Two")
    with acct._opened(inbox.cfg) as db:
        known = inbox_join.read(batch_name.records(inbox.cfg)).by_account[A]
        found = inbox_join.find(db, known, rotate.places(db, inbox.root_id, ARCHIVE))
        claimed = account_playlists.Claimed(WARMUP, "Sunset Warmup", A)
        _claimed, joined = account_playlists.joining(
            inbox.cfg, db, found, claimed, (), listed=(frozenset(), ""), landing={}, given=WARMUP,
            template=None)
        inbox_join.recheck(db, [joined])
    if stale == "a track":
        inbox.takes_off(WARMUP, "Two")
    elif stale == "the name":
        inbox.renames(WARMUP, "Peak Hour Picks")
    elif stale == "the folder":
        inbox.moves(WARMUP, inbox.folder("Mine"))
    else:
        land._execute(inbox.cfg, "UPDATE djmdPlaylist SET rb_local_deleted = 1 WHERE Name = ?", WARMUP)
    with acct._opened(inbox.cfg) as db, pytest.raises(CratekitError) as refused:
        inbox_join.recheck(db, [joined])
    assert refused.value.cause.reason == "decision-stale"


def test_an_answer_is_stale_once_the_joined_playlist_changed(inbox):
    _first(inbox, "One", "Two")
    verb = inbox.pass_of({A: ("Sunset Warmup", ("One", "Two", "Three"))}, "Three")
    land._rehearse(verb)
    _refused, run_id = land._answered(verb)
    inbox.takes_off(WARMUP, "Two")
    code, acted = drive(["--run", run_id, *verb])
    assert code != int(ExitCode.OK), acted
    assert (Path(inbox.cfg.paths.download_staging) / "Three.flac").is_file()
    assert len(inbox.entries()) == 1


# The gate, the digest and the rehearsal rule

def _planned(settle, name=WARMUP, **joined) -> native.PlaylistPlan:
    one = inbox_join.Joined(
        "7", was=WARMUP, given=name, parent_id="1", before=(("11", "a"), ("12", "b")), **joined)
    members = tuple(native.PlaylistMember(content_id=key) for key in settle)
    return native.PlaylistPlan(name, A, members, "Sunset Warmup", joined=one)


def test_every_difference_of_a_join_is_in_the_digest_and_a_change_to_the_rule():
    seen = {}
    for said, one, changes in (
        ("nothing", _planned(("11", "12")), 0),
        ("an add", _planned(("11", "12", "13")), 1),
        ("a new order", _planned(("12", "11")), 1),
        ("a rename", _planned(("11", "12"), "Late Warmup oct 26"), 1),
        ("a return", _planned(("11", "12", "13"), place="Archive / 2026"), 2),
        ("one archived that gains nothing", _planned(("12", "11"), "New oct 26", place="Archive / 2026"), 0),
        ("another piece", _planned(("11", "12"), others=(("9", "Beside", ""),)), 0),
        ("a row left off", _planned(("11", "12", "14"), off=("14",)), 0),
        ("an unread list", _planned(("11", "12"), unread="damaged"), 0),
    ):
        seen[said] = json.dumps(native._playlist_identity(one), sort_keys=True)
        found = one.joined.changes(one.settled())
        assert len(found) == changes, said
        assert one.settled().writes == bool(changes), said
    assert len(set(seen.values())) == len(seen)
    # A plan that joins nothing carries no key of a join.
    bare = native.PlaylistPlan(WARMUP, A, (native.PlaylistMember(content_id="11"),))
    assert "joined" not in native._playlist_identity(bare)


def test_a_join_is_a_change_the_landings_classification_counts():
    found = land_native.classify(
        SimpleNamespace(
            rows=(), favorites=None, gaps=(), playlists=(_planned(("11", "12", "13")),)))
    assert found.changes == 1 and "gains 1 track(s)" in found.changed[0]


def test_a_join_is_rehearsed_and_its_plan_equals_the_live_one(inbox):
    _first(inbox, "One", "Two")
    verb = inbox.pass_of({A: ("Late Warmup", ("Three", "One", "Two"))}, "Three")
    code, said = drive([*verb, "--rehearse", "--if-required"])
    assert code == int(ExitCode.OK), said
    assert said["data"]["totals"]["rehearsal"]["added"] == 1
    # The copy alone was written.
    assert inbox.reads() == {WARMUP: ["One", "Two"]}
    shown = land._shown(verb)
    assert "equal to this plan's" in shown["rehearsal"], shown["rehearsal"]
    _acted, _shown = inbox.land(verb)
    assert inbox.reads() == {"Late Warmup oct 26": ["Three", "One", "Two"]}


# The order and the rotation read one date

def test_a_joined_playlist_goes_to_the_top_and_a_rotation_leaves_it_there(inbox):
    inbox.lands({A: ("Sunset Warmup", ("One",)), "pl-b": ("Deep Cuts", ("Two",))}, "One", "Two")
    assert list(inbox.reads()) == ["Deep Cuts oct 26", WARMUP]
    inbox.lands({A: ("Sunset Warmup", ("One", "Three"))}, "Three")
    assert list(inbox.reads()) == [WARMUP, "Deep Cuts oct 26"]
    (plan,) = acct._plans(inbox.cfg, date.today())
    assert not [one for one in plan.orders if one.key == plan.root_id and one.repositioned]


def _aged(inbox: Inbox, days: int) -> None:
    """Every landing so far, and the playlists it made, ``days`` older."""
    for path in session.log_dir(inbox.cfg).glob("*.json"):
        said = json.loads(path.read_text())
        moment = datetime.fromisoformat(said["started"].replace("Z", "+00:00"))
        said["started"] = (moment - timedelta(days=days)).isoformat().replace("+00:00", "Z")
        path.write_text(json.dumps(said))
    with acct._opened(inbox.cfg) as db:
        for row in db.get_playlist(ParentID=inbox.root_id):
            row.created_at = row.created_at - timedelta(days=days)
        db.session.commit()


def test_its_age_counts_from_the_newest_landing_that_added_to_it(inbox):
    inbox.lands({A: ("Sunset Warmup", ("One",)), "pl-b": ("Deep Cuts", ("Two",))}, "One", "Two")
    _aged(inbox, inbox.cfg.reports.intake_stale_days + 5)
    inbox.lands({A: ("Sunset Warmup", ("One", "Three")), "pl-b": ("Late Cuts", ("Two",))}, "Three")
    (plan,) = acct._plans(inbox.cfg, date.today())
    # The rename alone brought Deep Cuts no track, so it is as old as it was.
    assert acct._actions(plan)[WARMUP] == rotate.KEEP
    assert acct._actions(plan)["Late Cuts oct 26"] == rotate.MOVE


def test_raised_reads_the_newest_landing_that_added_and_skips_one_that_did_not():
    def record(started: str, **entry) -> session.SessionRecord:
        return session.SessionRecord(
            session_id=started, workflow=ingest.INTAKE_WORKFLOW, started=started,
            state=session.SessionState.CLOSED,
            detail={ingest.INBOX_PLAYLISTS_KEY: [{"id": "7", "name": WARMUP, "account": A, **entry}]})
    first = record("2026-10-03T10:00:00Z")
    joined = record("2026-10-10T10:00:00Z", joined=True, added=["12"])
    only_ordered = record("2026-10-17T10:00:00Z", joined=True, added=[])
    assert inbox_join.raised([first]) == {}
    assert inbox_join.raised([only_ordered, joined, first]) == {
        "7": inbox_join.local_moment("2026-10-10T10:00:00Z")
    }
    joined.state = session.SessionState.ABANDONED
    assert inbox_join.raised([first, joined]) == {}


# The finder's records half

def _entry(account: str, key: str, **more) -> dict:
    return {"id": key, "name": f"Name {key}", "account": account, "pass": "p", **more}


def _landing(at: int, *entries: dict, state=session.SessionState.CLOSED, workflow=None):
    started = f"2026-10-{at:02d}T10:00:00Z"
    return session.SessionRecord(
        session_id=started, workflow=workflow or ingest.INTAKE_WORKFLOW, started=started, state=state,
        detail={ingest.INBOX_PLAYLISTS_KEY: list(entries)})


def test_recorded_reads_every_pass_by_account_the_earliest_landed_first():
    found = inbox_join.recorded([
        _landing(9, _entry(A, "8")),
        _landing(3, _entry(A, "7"), _entry("pl-b", "5")),
        _landing(12, _entry(A, "7", name="New", **{"pass": "", "job": "j1"})),
    ])
    assert [one.playlist_id for one in found[A]] == ["7", "8"]
    seven = found[A][0]
    assert (seven.given, seven.started) == ("New", "2026-10-03T10:00:00Z")
    assert seven.landings == (("p", ""), ("", "j1"))
    assert [one.playlist_id for one in found["pl-b"]] == ["5"]


@pytest.mark.parametrize("record", [
    _landing(3, _entry(A, "7"), state=session.SessionState.ABANDONED),
    _landing(3, _entry(A, "7"), workflow="inbox-refill"),
    _landing(3, {"name": "Bridge", "account": A, "pass": "p"}),
    _landing(3, {"id": "7", "name": "Before U128"}),
], ids=["abandoned", "another verb's", "the bridge's", "no account"])
def test_an_entry_that_does_not_name_a_live_landings_playlist_is_nobodys(record):
    assert inbox_join.recorded([record]) == {}


def test_the_analysis_check_of_a_landing_that_joined_reads_only_the_rows_it_added(inbox):
    from cratekit.core import tree_registry
    from cratekit.intake import rekordbox_check

    _first(inbox, "One")
    inbox.lands({A: ("Sunset Warmup", ("Two", "One"))}, "Two")
    with acct._opened(inbox.cfg) as db:
        scope = rekordbox_check.resolve_scope(
            inbox.cfg, db, declared=land.DECLARED, registry=tree_registry.read(inbox.cfg),
            pass_name=missing_cli.synced_name(RUNS[1]))
    assert scope.content_ids == (inbox.content("Two"),)


# Undoing it

def test_undoing_a_landing_that_joined_takes_out_only_what_it_added(inbox, monkeypatch, tmp_path):
    from cratekit.intake import unland_cli
    from tests.test_intake_unland import _deletion_on, _keep_folders

    made = _first(inbox, "One", "Two")
    inbox.lands({A: ("Sunset Warmup", ("One", "Three", "Two"))}, "Three")
    _deletion_on(inbox.cfg, monkeypatch)
    _keep_folders(inbox.cfg)
    (added,) = inbox.entries()[-1]["added"]
    rows = tmp_path / "rows.txt"
    rows.write_text(f"{added}\n")
    code, done, _asked = land._two_acts(
        ["intake", "unland", "--rows", str(rows)], unland_cli.CONFIRM_GATE)
    assert code == int(ExitCode.OK), done
    assert inbox.id_of(WARMUP) == made and inbox.reads() == {WARMUP: ["One", "Two"]}


def test_an_owned_track_that_joined_is_recorded_apart_from_the_rows_the_landing_made(inbox):
    """Undoing the landing takes the rows it made out of the collection, never one it found."""
    _first(inbox, "One")
    inbox.lands({"pl-b": ("Deep Cuts", ("Late",))}, "Late")
    inbox.lands({A: ("Sunset Warmup", ("One", "Late", "Two"))}, "Two")
    entry = inbox.entries()[-1]
    assert entry["added"] == [inbox.content("Late"), inbox.content("Two")]
    assert entry["owned"] == [inbox.content("Late")]


# Jobs named outright

def test_two_jobs_of_one_account_playlist_are_one_claim_of_the_newest_list():
    def claim(job: str, *members: account_playlists.Member) -> account_playlists.Claim:
        source = account_playlists.Source(A, "Warmup", job, rows=(None, None))  # type: ignore[arg-type]
        return account_playlists.Claim(source, members)
    file = lambda at, name: account_playlists.Member(at, file=Path(name))  # noqa: E731
    older = claim("j1", file(1, "One"), file(2, "Two"), account_playlists.Member(3, paths=("x",)))
    newer = claim("j2", file(1, "Three"), file(2, "One"))
    (one,) = account_playlists.one_each([older, newer])
    assert one.source.job_id == "j2"
    assert [(m.position, m.file.name) for m in one.members] == [(1, "Three"), (2, "One"), (3, "Two")]


def test_a_track_the_playlist_holds_twice_keeps_both_with_the_dropped_after_the_listed(inbox):
    made = _first(inbox, "One", "Two", "Three")
    one = inbox.content("One")
    with acct._opened(inbox.cfg) as db:
        # A second membership, between Two and Three, as a person's drag leaves one.
        db.add_to_playlist(db.get_playlist(ID=made), one, track_no=3)
        db.session.commit()
    assert land._members(inbox.cfg, made).count(one) == 2
    inbox.lands({A: ("Sunset Warmup", ("Four", "Two", "One"))}, "Four")
    assert land._members(inbox.cfg, made) == [
        inbox.content("Four"), inbox.content("Two"), one, one, inbox.content("Three")]


def test_two_jobs_of_one_account_playlist_landed_together_make_one_playlist_and_join_it(inbox):
    from tests.test_inbox_split import _hand_jobs

    older = _hand_jobs(inbox.cfg, {A: ("Sunset Warmup", ("One", "Two"))})
    newer = _hand_jobs(inbox.cfg, {A: ("Sunset Warmup", ("Three", "One"))})
    acct._staged(inbox.cfg, inbox.silence, "One", "Two", "Three")
    inbox.land(["intake", "land", "--jobs", *older, *newer])
    assert inbox.reads() == {WARMUP: ["Three", "One", "Two"]}
    third = _hand_jobs(inbox.cfg, {A: ("Sunset Warmup", ("Four", "One"))})
    acct._staged(inbox.cfg, inbox.silence, "Four")
    inbox.land(["intake", "land", "--jobs", *third])
    assert inbox.reads() == {WARMUP: ["Four", "One", "Three", "Two"]}
    assert inbox.entries()[-1]["job"] == third[0]


# The write itself

def test_the_landing_asks_again_before_it_writes_and_a_stale_answer_writes_nothing(
        inbox, monkeypatch):
    made = _first(inbox, "One")
    verb = inbox.pass_of({A: ("Sunset Warmup", ("One", "Two"))}, "Two")
    land._rehearse(verb)
    _refused, run_id = land._answered(verb)
    asked = []

    def stale(_db, joins) -> None:
        asked.extend(one.playlist_id for one in joins)
        raise refuse("decision-stale", "the playlist moved", origin=("t",))

    monkeypatch.setattr(inbox_join, "recheck", stale)
    code, acted = drive(["--run", run_id, *verb])
    assert code != int(ExitCode.OK) and asked == [made], acted
    assert inbox.reads() == {WARMUP: ["One"]} and len(inbox.entries()) == 1


def test_a_rename_and_a_new_order_are_counted_as_updates_on_the_session(inbox):
    _first(inbox, "One", "Two")
    inbox.lands({A: ("Late Warmup", ("Two", "Three", "One"))}, "Three")
    newest = max(session.records(inbox.cfg), key=lambda one: one.started)
    (change,) = [one for one in newest.change.trees if one.tree == land.DECLARED.intake.id]
    assert change.updated == 2


def test_a_pass_landing_again_with_no_new_file_of_a_playlist_leaves_it_alone(inbox):
    verb = inbox.pass_of({A: ("Sunset Warmup", ("One", "Two"))}, "One")
    inbox.land(verb)
    acct._staged(inbox.cfg, inbox.silence, "Loose")
    _acted, shown = inbox.land(verb)
    assert "account playlists" not in shown and len(inbox.entries()) == 1


def test_the_verbs_that_explain_a_playlist_gone_are_the_ones_that_run():
    from cratekit.core import restore
    from cratekit.intake import unland
    from cratekit.modules.tools import backup
    from cratekit.write import rebuild

    assert inbox_join._ROTATED == rotate.WORKFLOW
    assert inbox_join._UNLANDED == unland.WORKFLOW
    assert inbox_join._REMOVED_ROWS == rb_writer.RECORDED_REMOVALS_KEY
    assert inbox_join._LANDED_ROWS == native.LANDED_ROWS_KEY
    assert inbox_join._RECOVERIES == {
        backup.RESTORE_WORKFLOW, restore.CAPTURE_RESTORE_WORKFLOW, restore.BARE_METAL_WORKFLOW,
        rebuild.REBUILD_WORKFLOW,
    }
