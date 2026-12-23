"""U1206: ``crate sync twins`` finds a track that landed natively, on a disposable database.

A native landing leaves its row's ISRC column empty, and only the file carries
the code, which the intake job's check reads and the twin plan did not. The
rows here are that shape: each ISRC column emptied and a real file on the
row's path. The job's own readings are in tests/test_owned_whole_twins.py.
"""

from __future__ import annotations

import unicodedata
from pathlib import Path

import pytest

from cratekit.acquire import match, match_cli
from cratekit.cli import gates
from cratekit.core import review
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import native_plan
from cratekit.modules.outbound import ledger, pairs
from cratekit.sync import mark_cli, track_rows, twins, twins_cli
from tests import test_owned_whole_twins as owned
from tests._sync_builders import exited, silent_flac
from tests.cli_drive import drive
from tests.test_owned_whole_twins import INSTRUMENTAL, _asked, _by_twin_job, _warned, _year
from tests.test_sync_twins import PHIL, PHIL_NAME, VERB, World, backfill, isrc, sync_pair
from tests.test_sync_twins import _less_work as _less_work  # noqa: PLC0414 - autouse
from tests.test_sync_twins import _platform_seams as _platform_seams  # noqa: PLC0414 - autouse
from tests.test_sync_twins import (  # noqa: PLC0414 - autouse
    _release_process_locks as _release_process_locks,
)
from tests.test_sync_twins import cfg as cfg  # noqa: PLC0414 - the fixture
from tests.test_sync_twins import db as db  # noqa: PLC0414 - the fixture
from tests.test_sync_twins import gates_pass as gates_pass  # noqa: PLC0414 - the fixture
from tests.test_sync_twins import library as library  # noqa: PLC0414 - the fixture
from tests.test_sync_twins import world as world  # noqa: PLC0414 - the fixture


def _music(cfg) -> Path:
    return Path(cfg.library.root) / cfg.library.music_dir


def _file(cfg, stem: str, *, title: str, artist: str, code: str = "") -> Path:
    """A real file in the music folder, tagged as a landing leaves one."""
    from mutagen.flac import FLAC

    path = _music(cfg) / f"{stem}.flac"
    path.write_bytes(silent_flac())
    handle = FLAC(path)
    handle["title"], handle["artist"] = title, artist
    if code:
        handle["isrc"] = code
    handle.save()
    return path


def _native(world: World, *rows: str, code: bool = True, artist: str = "Somebody Else") -> None:
    """``rows`` as a native landing leaves them: no ISRC in the column, one in the file.

    The file credits another artist than the account does, so only its ISRC
    says which track it is; with ``code`` False it says it by its words alone.
    """
    for row in rows:
        world.write("UPDATE djmdContent SET ISRC = '' WHERE ID = ?", row)
        _file(
            world.cfg, row, title=f"Title t{row}", artist=artist if code else f"Artist t{row}",
            code=isrc(row) if code else "",
        )


def _row(world: World, content_id: str, path: Path) -> None:
    """One more live row, its ISRC column empty, on ``path``."""
    world.write(
        "INSERT INTO djmdContent (ID, Title, FolderPath, ISRC, rb_local_deleted, created_at, "
        "updated_at) VALUES (?, 'Another', ?, '', 0, '2026-01-01', '2026-01-01')",
        content_id, str(path),
    )


def _hand_job(world: World, monkeypatch, states: dict[str, str], tracks=None, run=None):
    """A job over Instrumental Tracks whose tracks are spelled as the account lists them."""
    world.playlist("acc-inst", INSTRUMENTAL, tracks or list(states), folder="")
    # AS THE JOB FROZE THEM, whatever the account says afterwards.
    codes = dict(world.codes)
    monkeypatch.setattr(
        owned, "_wanted",
        lambda ref: match.Wanted(
            artist=f"Artist {ref}", title=f"Title {ref}", ref=ref, isrc=codes.get(ref),
            origin=match.TIDAL,
        ),
    )
    return owned._job(world.cfg, "acc-inst", states, monkeypatch, run=run)


def _never_read(monkeypatch) -> None:
    def tripwire(self, cfg):
        raise AssertionError("the music files were read")

    monkeypatch.setattr(mark_cli.OwnedNow, "__init__", tripwire)


def _missing(envelope) -> list[tuple[str, str]]:
    return [
        (one["remote_id"], one["why"])
        for one in envelope["data"]["items"] if one["action"] == "missing"
    ]


# A job by hand whose tracks landed natively


def test_a_hand_jobs_twin_holds_the_rows_its_landing_made_with_no_isrc_in_the_column(
    world, cfg, monkeypatch
):
    _native(world, "1", "2")
    job = _hand_job(world, monkeypatch, {"t3": "owned", "t1": "missing", "t2": "missing"})
    done = exited(_by_twin_job(job.job_id))
    assert world.held(world.twin(INSTRUMENTAL, _year())) == ["3", "1", "2"]
    assert done["data"]["totals"]["missing"] == 0
    assert dict(pairs.PairStore(cfg).get("acc-inst").links) == {"t3": "3", "t1": "1", "t2": "2"}
    # THE FIXTURE IS WHAT A LANDING LEAVES, and the twin wrote no ISRC into it.
    assert world.sql("SELECT ID, ISRC FROM djmdContent WHERE ID IN ('1', '2') ORDER BY ID") == [
        ("1", ""), ("2", "")]


def test_a_file_with_no_isrc_is_found_by_the_words_the_check_reads(world, monkeypatch):
    _native(world, "1", code=False)
    job = _hand_job(world, monkeypatch, {"t3": "owned", "t1": "missing"})
    exited(_by_twin_job(job.job_id))
    assert world.held(world.twin(INSTRUMENTAL, _year())) == ["3", "1"]


@pytest.mark.parametrize("disk, stored", [("NFD", "NFC"), ("NFC", "NFD")])
def test_a_file_whose_accents_the_disk_spells_another_way_is_still_its_row(
    world, cfg, monkeypatch, disk, stored
):
    """A landing stores the path composed; a file copied from a Mac may be decomposed."""
    world.write("UPDATE djmdContent SET ISRC = '' WHERE ID = '1'")
    stem = "Caf\u00e9 T\u00eate"
    path = _file(
        cfg, unicodedata.normalize(disk, stem), title="Title t1", artist="Artist t1", code=isrc("1")
    )
    world.write(
        "UPDATE djmdContent SET FolderPath = ? WHERE ID = '1'",
        str(path.with_name(unicodedata.normalize(stored, f"{stem}.flac"))),
    )
    job = _hand_job(world, monkeypatch, {"t3": "owned", "t1": "missing"})
    exited(_by_twin_job(job.job_id))
    assert world.held(world.twin(INSTRUMENTAL, _year())) == ["3", "1"]


def test_a_row_two_file_names_end_in_is_one_row_not_two(world, cfg):
    longer, shorter = _music(cfg) / "Blue Dawn.flac", _music(cfg) / "Dawn.flac"
    _row(world, "43", longer)
    with world.opened() as handle:
        # Read twice it would be two rows on one path, which this reader leaves out.
        assert native_plan.single_rows_for(handle, cfg, [shorter, longer]) == {str(longer): "43"}


@pytest.mark.parametrize("state", ["owned", "missing"])
def test_a_track_the_account_retitled_since_is_found_by_the_words_the_job_read(
    world, monkeypatch, state
):
    _native(world, "1")
    job = _hand_job(world, monkeypatch, {"t3": "owned", "t1": state})
    world.names["t1"] = "Another Name Entirely"
    exited(_by_twin_job(job.job_id))
    assert world.held(world.twin(INSTRUMENTAL, _year())) == ["3", "1"]


@pytest.mark.parametrize(
    "title, code",
    [("Title t1 (Someone Remix)", isrc("1")), ("Title t1 (Live)", ""),
     ("Another Name Entirely", "USZZZ2600077")],
    ids=["remix", "live", "another-recording"],
)
def test_another_version_the_account_lists_now_is_never_the_row_the_job_read(
    world, monkeypatch, title, code
):
    _native(world, "1", code=False)
    job = _hand_job(world, monkeypatch, {"t3": "owned", "t1": "owned"})
    world.names["t1"], world.codes["t1"] = title, code
    refused = exited(_by_twin_job(job.job_id), ExitCode.PRECONDITION)
    assert refused["cause"]["detail"]["unplaced"] == ["t1"]
    assert world.folder(_year()) == []


def test_two_jobs_of_one_playlist_each_give_the_words_they_read(world, monkeypatch):
    _native(world, "1", "2")
    first = _hand_job(world, monkeypatch, {"t3": "owned", "t1": "owned"}, tracks=["t3", "t1", "t2"])
    second = owned._job(
        world.cfg, "acc-inst", {"t3": "owned", "t2": "owned"}, monkeypatch, run=None)
    world.names["t1"], world.names["t2"] = "Another Name Entirely", "Some Other Words"
    exited(_by_twin_job(first.job_id, second.job_id))
    assert world.held(world.twin(INSTRUMENTAL, _year())) == ["3", "1", "2"]


def test_a_version_a_person_accepted_is_the_row_on_its_file(world, cfg, monkeypatch):
    job = _hand_job(world, monkeypatch, {"t3": "owned", "t20": "missing"})
    _row(world, "40", _file(cfg, "40", title="Title t20 (Someone Remix)", artist="Artist t20"))
    item = _asked(cfg, "t20")
    exited(drive(["review", "resolve", item, "--verdict", "accepted", "--actor", "a-person"]))
    exited(_by_twin_job(job.job_id))
    assert world.held(world.twin(INSTRUMENTAL, _year())) == ["3", "40"]


def test_a_version_nobody_answered_for_is_left_off_and_its_row_never_taken(world, cfg, monkeypatch):
    job = _hand_job(world, monkeypatch, {"t3": "owned", "t20": "missing"})
    _row(world, "40", _file(cfg, "40", title="Title t20 (Someone Remix)", artist="Artist t20"))
    _asked(cfg, "t20")
    done = exited(_by_twin_job(job.job_id))
    assert world.held(world.twin(INSTRUMENTAL, _year())) == ["3"]
    assert _missing(done) == [("t20", twins.NOT_OWNED)]


def test_a_job_owned_by_the_mirrors_link_alone_gets_its_twin_and_no_file_is_read(
    world, cfg, monkeypatch
):
    world.write("UPDATE djmdContent SET ISRC = ''")
    ledger.record_mirror_links(cfg, {"4": ("t1", ""), "5": ("t2", "")})
    job = _hand_job(world, monkeypatch, {"t2": "owned", "t1": "owned"})
    _never_read(monkeypatch)
    exited(_by_twin_job(job.job_id))
    assert world.held(world.twin(INSTRUMENTAL, _year())) == ["5", "4"]


@pytest.mark.parametrize("one_path", [False, True], ids=["two-files", "one-path"])
def test_two_rows_of_one_recording_are_named_and_neither_is_guessed(
    world, cfg, monkeypatch, one_path
):
    _native(world, "1")
    path = _music(cfg) / "1.flac"
    if not one_path:
        path = _file(cfg, "41", title="Title t1", artist="Somebody Else", code=isrc("1"))
    _row(world, "41", path)
    job = _hand_job(world, monkeypatch, {"t3": "owned", "t1": "missing"})
    done = exited(_by_twin_job(job.job_id))
    assert world.held(world.twin(INSTRUMENTAL, _year())) == ["3"]
    assert _missing(done) == [("t1", twins.AMBIGUOUS)]


# The job and the plan can never both stand


@pytest.mark.parametrize("run", [None, owned.PASS_RUN], ids=["by-hand", "of-a-pass"])
def test_a_track_owned_by_its_file_whose_row_was_removed_refuses_and_names_it(
    world, cfg, monkeypatch, run
):
    _native(world, "1")
    world.write("UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = '1'")
    state = "missing" if run is None else "owned"
    job = _hand_job(world, monkeypatch, {"t3": "owned", "t1": state}, run=run)
    refused = exited(_by_twin_job(job.job_id), ExitCode.PRECONDITION)
    message = refused["cause"]["message"]
    assert "reads 1 track(s)" in message and "no twin was planned" in message
    assert f"Artist t1 - Title t1 ({track_rows.NO_ROW})" in message
    assert "Title t3" not in message, "a track with its row named as lost"
    assert refused["cause"]["detail"]["unplaced"] == ["t1"]
    steps = " ".join(refused["cause"]["remediation"]["steps"])
    assert f"crate sync twins --job {job.job_id} again" in steps
    assert world.folder(_year()) == [] and pairs.PairStore(cfg).get("acc-inst") is None


def test_a_track_the_job_reported_owned_and_nothing_finds_refuses(world, monkeypatch):
    job = _hand_job(world, monkeypatch, {"t3": "owned", "t20": "owned"})
    refused = exited(_by_twin_job(job.job_id), ExitCode.PRECONDITION)
    assert f"Artist t20 - Title t20 ({twins.NOT_OWNED})" in refused["cause"]["message"]
    assert world.folder(_year()) == []


def test_a_run_left_waiting_that_now_refuses_offers_no_twin(world, monkeypatch):
    """The pass plans a waiting run again in place, so a refusal takes its stale offer away."""
    _native(world, "1")
    job = _hand_job(
        world, monkeypatch, {"t3": "owned", "t1": "owned"}, run=owned.PASS_RUN)
    argv = ["sync", "twins", "--job", job.job_id]
    run = exited(drive(argv), ExitCode.DECISION_REQUIRED)["run_id"]
    assert gates.waiting(gates.load(run)) is not None
    world.write("UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = '1'")
    exited(drive(["--run", run, *argv]), ExitCode.PRECONDITION)
    assert gates.waiting(gates.load(run)) is None
    assert twins_cli.APPROVE_GATE not in gates.load(run).offers


def test_a_run_waiting_while_the_volume_is_away_keeps_its_offer(world, cfg, monkeypatch):
    """The volume comes back; a job that lost a row does not, so only that one is withdrawn."""
    _native(world, "1")
    job = _hand_job(
        world, monkeypatch, {"t3": "owned", "t1": "owned"}, run=owned.PASS_RUN)
    argv = ["sync", "twins", "--job", job.job_id]
    run = exited(drive(argv), ExitCode.DECISION_REQUIRED)["run_id"]
    _music(cfg).rename(_music(cfg).with_name("Away"))
    exited(drive(["--run", run, *argv]), ExitCode.LIBRARY_UNAVAILABLE)
    assert gates.waiting(gates.load(run)) is not None


def test_a_fresh_run_refused_keeps_no_record(world, monkeypatch):
    job = _hand_job(world, monkeypatch, {"t3": "owned", "t20": "owned"})
    refused = exited(_by_twin_job(job.job_id), ExitCode.PRECONDITION)
    assert not gates.run_path(refused["run_id"]).exists()


def _two_jobs(world, monkeypatch, second: list[str]):
    """Two jobs, each over a playlist of its own: t3 and t20 owned, then ``second`` owned."""
    first = _hand_job(world, monkeypatch, {"t3": "owned", "t20": "owned"}, tracks=["t3"])
    world.playlist("acc-two", "Second Hand", ["t2", "t20"], folder="")
    other = owned._job(
        world.cfg, "acc-two", dict.fromkeys(second, "owned"), monkeypatch, run=None)
    return first, other


def test_the_second_job_named_refuses_for_a_track_of_its_own(world, monkeypatch):
    first, other = _two_jobs(world, monkeypatch, ["t2", "t20"])
    refused = exited(_by_twin_job(first.job_id, other.job_id), ExitCode.PRECONDITION)
    assert refused["cause"]["detail"]["playlist"] == "acc-two"
    assert world.folder(_year()) == []


def test_a_job_answers_for_its_own_playlist_alone(world, monkeypatch):
    first, other = _two_jobs(world, monkeypatch, ["t2"])
    exited(_by_twin_job(first.job_id, other.job_id))
    assert world.held(world.twin(INSTRUMENTAL, _year())) == ["3"]
    assert world.held(world.twin("Second Hand", _year())) == ["2"]


def test_a_track_deleted_on_purpose_since_is_left_off_and_named_not_refused(
    world, cfg, monkeypatch
):
    review.DecisionStore(match_cli.TOMBSTONE_STORE, cfg).record(
        kind=match.TOMBSTONE_KIND,
        identity=match.version_identity(artist="Artist t20", title="Title t20"),
        actor="a-person",
    )
    job = _hand_job(world, monkeypatch, {"t3": "owned", "t20": "owned"})
    done = exited(_by_twin_job(job.job_id))
    assert world.held(world.twin(INSTRUMENTAL, _year())) == ["3"]
    assert _missing(done) == [("t20", track_rows.DELETED)]


def test_a_track_the_account_added_after_the_job_is_named_missing_not_refused(world, monkeypatch):
    job = _hand_job(world, monkeypatch, {"t3": "owned"}, tracks=["t3", "t20"])
    done = exited(_by_twin_job(job.job_id))
    assert world.held(world.twin(INSTRUMENTAL, _year())) == ["3"]
    assert _missing(done) == [("t20", twins.NOT_OWNED)]


# A twin of no track reaches no gate


def test_a_job_whose_every_track_is_left_off_plans_no_twin_and_opens_no_gate(world, monkeypatch):
    world.write(
        "INSERT INTO djmdContent (ID, Title, ISRC, rb_local_deleted, created_at, updated_at) "
        "VALUES ('42', 'Title t1', ?, 0, '2026-01-01', '2026-01-01')", isrc("1"),
    )
    job = _hand_job(world, monkeypatch, {"t1": "owned"})
    code, envelope = drive(["sync", "twins", "--job", job.job_id])
    assert code == int(ExitCode.OK) and envelope["outcome"] == "no_op", envelope
    (said,) = _warned(envelope, twins_cli.LEFT)
    assert f"{twins.EMPTY}: Artist t1 - Title t1 ({twins.AMBIGUOUS})" in said
    assert _missing(envelope) == [("t1", twins.AMBIGUOUS)]
    assert world.folder(_year()) == []


def test_an_empty_twin_says_the_account_lists_nothing_or_its_first_misses(world):
    world.playlist("acc-a", "DOWNLOADED Bare", [])
    world.playlist("acc-b", "DOWNLOADED Lacking", ["t20", "t21", "t22", "t23", "t24"])
    envelope = exited(drive(VERB))
    (said,) = _warned(envelope, twins_cli.LEFT)
    assert f"Bare: {twins.EMPTY}, since the account lists none on the playlist" in said
    assert f"Lacking: {twins.EMPTY}: Artist t20 - Title t20 ({twins.NOT_OWNED})" in said
    assert "Title t22" in said and "Title t23" not in said and "; and 2 more" in said


def test_an_empty_twin_of_a_withheld_listing_is_not_called_an_empty_playlist(world):
    world.playlist("acc-a", "DOWNLOADED Bare", [])
    world.short.add("acc-a")
    (said,) = _warned(exited(drive(VERB)), twins_cli.LEFT)
    assert "the account withheld the playlist's tracks this time" in said
    assert "lists none" not in said


def test_the_backfill_leaves_a_playlist_of_no_owned_track_and_makes_the_other(world, cfg):
    # OF ONE NAME: the one left takes no name from the one made after it.
    world.playlist("acc-a", PHIL_NAME, ["t20", "t21"])
    world.playlist(PHIL, PHIL_NAME, ["t3"])
    done = exited(backfill())
    assert done["data"]["totals"]["twins"] == 1 and done["data"]["totals"]["left"] == 1
    assert twins.EMPTY in " ".join(_warned(done, twins_cli.LEFT))
    assert world.held(world.twin("Phil 9-30-26")) == ["3"]
    assert pairs.PairStore(cfg).get("acc-a") is None


# The full backfill, on a library of native rows




def test_the_backfill_finds_native_rows_the_database_alone_finds_none_of(world, cfg, monkeypatch):
    """Two playlists of eight native rows and one the library lacks: 0 tracks before, 8 after."""
    _native(world, *(str(one) for one in range(1, 9)))
    world.playlist(PHIL, PHIL_NAME, ["t3", "t1", "t20", "t2"])
    world.playlist("acc-b", "DOWNLOADED Phil 10-7-26", ["t4", "t5", "t6", "t7", "t8"])
    with monkeypatch.context() as before:
        before.setattr(track_rows.TrackRows, "find", lambda self, said, **_: ((), ""))
        code, envelope = drive(VERB)
        assert code == int(ExitCode.OK) and envelope["data"]["totals"]["twins"] == 0
        assert envelope["data"]["totals"]["left"] == 2
    done = exited(backfill())
    totals = done["data"]["totals"]
    assert (totals["made"], totals["added"], totals["missing"]) == (2, 8, 1)
    assert world.held(world.twin("Phil 9-30-26")) == ["3", "1", "2"]
    assert world.held(world.twin("Phil 10-7-26")) == ["4", "5", "6", "7", "8"]
    assert _missing(done) == [("t20", twins.NOT_OWNED)]


def test_a_native_twin_and_its_playlist_read_as_one_list_at_the_next_pair_sync(world, cfg):
    _native(world, "1")
    _native(world, "2", code=False)
    world.playlist(PHIL, PHIL_NAME, ["t3", "t1", "t2"])
    exited(backfill())
    held = world.held(world.twin("Phil 9-30-26"))
    code, envelope = sync_pair()
    assert code == int(ExitCode.OK), envelope
    assert world.held(world.twin("Phil 9-30-26")) == held == ["3", "1", "2"]
    assert world.account.playlists[PHIL] == ["t3", "t1", "t2"]


def test_the_reading_of_the_files_is_closed_once_the_plan_is_made(world, monkeypatch):
    opened, closed = [], []
    first, last = mark_cli.OwnedNow.__init__, mark_cli.OwnedNow.close
    monkeypatch.setattr(
        mark_cli.OwnedNow, "__init__", lambda self, cfg: (opened.append(self), first(self, cfg))[0]
    )
    monkeypatch.setattr(
        mark_cli.OwnedNow, "close", lambda self: (closed.append(self), last(self))[0]
    )
    world.playlist(PHIL, PHIL_NAME, ["t3", "t20", "t21"])
    exited(drive(VERB), ExitCode.DECISION_REQUIRED)
    assert len(opened) == 1, "read once however many tracks ask"
    assert closed == opened


def test_an_untitled_track_is_found_by_the_isrc_its_file_carries(world):
    _native(world, "1")
    world.names["t1"] = ""
    world.playlist(PHIL, PHIL_NAME, ["t3", "t1"])
    exited(backfill())
    assert world.held(world.twin("Phil 9-30-26")) == ["3", "1"]


def test_a_backfill_the_database_answers_whole_reads_no_file_and_needs_no_volume(
    world, cfg, monkeypatch
):
    world.playlist(PHIL, PHIL_NAME, ["t3", "t1", "t2"])
    _never_read(monkeypatch)
    _music(cfg).rmdir()
    exited(backfill())
    assert world.held(world.twin("Phil 9-30-26")) == ["3", "1", "2"]


def test_with_the_music_folder_gone_a_track_to_look_for_refuses_rather_than_reads_missing(
    world, cfg
):
    world.playlist(PHIL, PHIL_NAME, ["t3", "t20"])
    _music(cfg).rmdir()
    refused = exited(drive(VERB), ExitCode.LIBRARY_UNAVAILABLE)
    assert refused["cause"]["reason"] == "library-volume-unmounted"
    assert track_rows.UNREADABLE in refused["cause"]["message"]
    assert not world.folder()
