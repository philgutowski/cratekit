"""The tag write log and the read before write save (U1103).

Every writer in ``core.tags`` logs one row per write, a write that changes
nothing saves nothing, and ``crate report tag-writes`` ranks the files the log
says were rewritten. Fixtures are synthesized silence in every container the
writer claims; a missing ffmpeg fails, never skips.
"""

from __future__ import annotations

import io
import json
import os
import shutil
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from cratekit.core import backup_facts, config, tag_write_log, tags
from tests._containers import synth_container
from tests.cli_drive import drive
from tests.test_config import valid_data

CONTAINERS = [".flac", ".aiff", ".wav", ".mp3", ".m4a", ".ogg"]


@pytest.fixture(scope="module")
def _pristine(tmp_path_factory):
    made: dict[str, Path] = {}

    def get(suffix: str) -> Path:
        if suffix not in made:
            made[suffix] = synth_container(tmp_path_factory.mktemp("pristine"), suffix)
        return made[suffix]

    return get


@pytest.fixture
def container(tmp_path, _pristine):
    def make(suffix: str, name: str = "probe") -> Path:
        return Path(shutil.copyfile(_pristine(suffix), tmp_path / f"{name}{suffix}"))

    return make


@pytest.fixture
def isolated_config(tmp_path, monkeypatch) -> config.Config:
    """A saved config naming a library in this test's own directory."""
    root = tmp_path / "library"
    (root / "Music").mkdir(parents=True)
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(root))
    built = config.from_dict(valid_data(root))
    config.save(built)
    config.reset_cache()
    return built


def _rows() -> list[tag_write_log.Row]:
    return list(tag_write_log.read().rows)


def _aged(path: Path) -> tuple[bytes, int]:
    """Set ``path``'s mtime an hour back, so a rewrite cannot share its second."""
    stamp = path.stat().st_mtime - 3600
    os.utime(path, (stamp, stamp))
    return path.read_bytes(), path.stat().st_mtime_ns


# The no op: a write that changes nothing leaves the file alone


@pytest.mark.parametrize("suffix", CONTAINERS)
def test_a_write_of_the_value_already_there_leaves_bytes_and_time_and_logs_a_no_op(
    container, suffix
):
    probe = container(suffix)
    assert tags.write_tags(probe, {"genre": "House", "title": "One"})
    before, mtime = _aged(probe)

    assert tags.write_tags(probe, {"genre": "House"})

    assert probe.read_bytes() == before
    assert probe.stat().st_mtime_ns == mtime
    last = _rows()[-1]
    assert (last.no_op, last.fields, last.action) == (True, ("genre",), tag_write_log.WRITE)
    assert last.size_before == last.size_after == len(before)


@pytest.mark.parametrize("suffix", CONTAINERS)
def test_a_write_of_a_new_value_rewrites_and_logs_the_sizes(container, suffix):
    probe = container(suffix)
    size = probe.stat().st_size

    assert tags.write_tags(probe, {"genre": "Techno"})

    assert tags.read_tag(probe, "genre") == "Techno"
    (row,) = _rows()
    assert row.no_op is False
    assert (row.size_before, row.size_after) == (size, probe.stat().st_size)
    assert row.path == str(probe)


@pytest.mark.parametrize("suffix", CONTAINERS)
def test_one_changed_field_among_equal_ones_still_saves(container, suffix):
    probe = container(suffix)
    assert tags.write_tags(probe, {"genre": "House", "title": "One"})

    assert tags.write_tags(probe, {"genre": "House", "title": "Two"})

    assert tags.read_tag(probe, "title") == "Two"
    assert _rows()[-1].no_op is False


@pytest.mark.parametrize("suffix", CONTAINERS)
def test_an_exact_write_of_the_values_there_is_a_no_op(container, suffix):
    probe = container(suffix)
    assert tags.write_tag_values(probe, "genre", ["House", "Deep"])
    before, mtime = _aged(probe)

    assert tags.write_tag_values(probe, "genre", ["House", "Deep"])

    assert (probe.read_bytes(), probe.stat().st_mtime_ns) == (before, mtime)
    assert _rows()[-1].no_op is True


@pytest.mark.parametrize("suffix", CONTAINERS)
def test_an_exact_write_that_drops_one_value_saves(container, suffix):
    probe = container(suffix)
    assert tags.write_tag_values(probe, "genre", ["House", "Deep"])

    assert tags.write_tag_values(probe, "genre", ["House"])

    assert tags.read_tag_values(probe, "genre") == ("House",)
    assert _rows()[-1].no_op is False


@pytest.mark.parametrize("suffix", CONTAINERS)
def test_clearing_an_absent_field_is_a_logged_no_op(container, suffix):
    probe = container(suffix)
    assert tags.write_tags(probe, {"title": "One"})
    before, mtime = _aged(probe)

    assert tags.clear_tags(probe, ["genre"])

    assert (probe.read_bytes(), probe.stat().st_mtime_ns) == (before, mtime)
    last = _rows()[-1]
    assert (last.action, last.no_op, last.fields) == (tag_write_log.CLEAR, True, ("genre",))


@pytest.mark.parametrize("suffix", CONTAINERS)
def test_clearing_a_present_field_saves_and_logs_a_rewrite(container, suffix):
    probe = container(suffix)
    assert tags.write_tags(probe, {"genre": "House", "title": "One"})

    assert tags.clear_tags(probe, ["genre"])

    assert tags.read_tag(probe, "genre") is None
    last = _rows()[-1]
    assert (last.action, last.no_op) == (tag_write_log.CLEAR, False)


@pytest.mark.parametrize("suffix", CONTAINERS)
def test_stripping_logs_a_rewrite_then_a_no_op(container, suffix):
    probe = container(suffix)
    assert tags.write_tags(probe, {"genre": "House"})

    assert tags.strip_tags(probe)
    assert tags.read_tag(probe, "genre") is None
    # A container whose delete leaves an empty block (MP4) strips it again,
    # since an empty looking block is no proof it holds no tempo frame (R17).
    blockless = tags._open(probe).tags is None
    before, mtime = _aged(probe)
    assert tags.strip_tags(probe)

    if blockless:
        assert (probe.read_bytes(), probe.stat().st_mtime_ns) == (before, mtime)
    strip = [row for row in _rows() if row.action == tag_write_log.STRIP]
    assert [row.no_op for row in strip] == [False, blockless]


def test_two_fields_written_by_one_verb_make_one_save_and_one_row(container, monkeypatch):
    probe = container(".mp3")
    saves: list[Path] = []
    real = tags._save
    monkeypatch.setattr(tags, "_save", lambda path, handle: (saves.append(path), real(path, handle)))

    with tag_write_log.verb("tag.campaign"):
        assert tags.write_tags(probe, {"genre": "House", "title": "One"})

    assert saves == [probe]
    (row,) = _rows()
    assert (row.fields, row.verb) == (("genre", "title"), "tag campaign")


def test_a_write_that_fails_logs_nothing(container, monkeypatch):
    probe = container(".flac")

    def broken(path, handle):
        raise OSError("disk full")

    monkeypatch.setattr(tags, "_save", broken)

    assert tags.write_tags(probe, {"genre": "House"}) is False
    assert _rows() == []


def test_a_write_to_a_missing_file_logs_nothing(tmp_path):
    assert tags.write_tags(tmp_path / "gone.flac", {"genre": "House"}) is False
    assert tags.strip_tags(tmp_path / "gone.flac") is False
    assert _rows() == []


def test_a_log_that_cannot_be_written_never_fails_the_tag_write(container, monkeypatch):
    probe = container(".flac")

    def refused(row):
        raise PermissionError("read only state")

    monkeypatch.setattr(tag_write_log, "_append", refused)

    assert tags.write_tags(probe, {"genre": "House"})
    assert tags.read_tag(probe, "genre") == "House"


def test_a_tempo_field_is_never_among_the_fields_logged(container):
    probe = container(".mp3")
    with pytest.raises(ValueError):
        tags.write_tags(probe, {"bpm": 124})
    assert tags.write_tags(probe, dict.fromkeys(tags.FIELDS, "1"))

    logged = {field for row in _rows() for field in row.fields}
    assert logged == set(tags.FIELDS)
    assert not {"bpm", "tempo", "averagebpm", "TBPM", "tmpo"} & {f.lower() for f in logged}


# The verb a row names


def test_a_write_outside_any_verb_is_unattributed(container):
    assert tags.write_tags(container(".flac"), {"genre": "House"})
    assert _rows()[-1].verb == tag_write_log.UNATTRIBUTED


def test_the_verb_scope_ends_with_its_block(container):
    probe = container(".flac")
    with tag_write_log.verb("tag.campaign"):
        assert tags.write_tags(probe, {"genre": "House"})
    assert tags.write_tags(probe, {"genre": "Techno"})
    assert [row.verb for row in _rows()] == ["tag campaign", tag_write_log.UNATTRIBUTED]


def test_the_dispatcher_stamps_the_running_verb(monkeypatch):
    from cratekit import cli

    seen: list[str] = []
    real = cli._dispatched_in_scope

    def spy(args, argv, entry, *, progress):
        seen.append(tag_write_log.current_verb())
        return real(args, argv, entry, progress=progress)

    monkeypatch.setattr(cli, "_dispatched_in_scope", spy)
    drive(["report", "tag-writes"])

    assert seen == ["report tag-writes"]
    assert tag_write_log.current_verb() == tag_write_log.UNATTRIBUTED


# The log itself


def _row(path: str, verb: str, *, at: datetime, size: int | None = 100, no_op=False):
    return tag_write_log.Row(
        at=at, path=path, verb=verb, action=tag_write_log.WRITE, fields=("genre",),
        size_before=size, size_after=size, no_op=no_op,
    )


def _seed(*rows: tag_write_log.Row) -> None:
    target = tag_write_log.path_for()
    config.mkdir_private(target.parent)
    target.write_bytes(b"".join(tag_write_log._encode(one) for one in rows))


NOW = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)


def test_rows_older_than_the_retention_age_out_on_the_next_append():
    old = NOW - timedelta(days=tag_write_log.RETENTION_DAYS + 2)
    kept = NOW - timedelta(days=tag_write_log.RETENTION_DAYS - 1)
    _seed(_row("/m/a.flac", "x", at=old), _row("/m/b.flac", "x", at=kept))

    tag_write_log.record(
        Path("/m/c.flac"), action=tag_write_log.WRITE, fields=("genre",),
        size_before=1, size_after=2, no_op=False, now=NOW,
    )

    assert [row.path for row in _rows()] == ["/m/b.flac", "/m/c.flac"]


def test_a_fresh_log_is_appended_to_not_rewritten():
    _seed(_row("/m/a.flac", "x", at=NOW - timedelta(days=1)))
    inode = tag_write_log.path_for().stat().st_ino

    tag_write_log.record(
        Path("/m/b.flac"), action=tag_write_log.WRITE, fields=("genre",),
        size_before=1, size_after=2, no_op=False, now=NOW,
    )

    assert tag_write_log.path_for().stat().st_ino == inode
    assert [row.path for row in _rows()] == ["/m/a.flac", "/m/b.flac"]


def test_a_torn_line_is_counted_not_dropped():
    _seed(_row("/m/a.flac", "x", at=NOW))
    with tag_write_log.path_for().open("ab") as handle:
        handle.write(b'{"at": "2026-12')

    reading = tag_write_log.read()

    assert (len(reading.rows), reading.unreadable) == (1, 1)


def test_the_log_is_installation_state_never_on_the_music_volume():
    entry = config.state_file(tag_write_log.STATE_KEY)
    assert entry.root is config.StateRoot.INSTALLATION
    assert tag_write_log.path_for().is_relative_to(config.installation_state_dir())


def test_the_log_is_not_in_the_backup_mirror(isolated_config):
    from cratekit.modules.tools import backup

    cfg = config.load()
    assert not tag_write_log.path_for().is_relative_to(cfg.library.root)
    assert all("tag_writes" not in pattern for pattern in backup.mirror_excludes(cfg))


# The report


def _backed_up(at: datetime) -> None:
    backup_facts.record(
        config.load(), backup_facts.Portion.FILES, completed_at=at, destination="remote:x",
    )


def test_three_verbs_on_one_file_rank_it_first_and_its_bytes_are_its_size(
    container, isolated_config
):
    _backed_up(datetime.now(timezone.utc) - timedelta(hours=1))
    busy, quiet = container(".flac", "busy"), container(".mp3", "quiet")
    for name, genre in (("tag.campaign", "A"), ("vocals.tag", "B"), ("adopt.apply", "C")):
        with tag_write_log.verb(name):
            assert tags.write_tags(busy, {"genre": genre})
    with tag_write_log.verb("tag.campaign"):
        assert tags.write_tags(quiet, {"genre": "A"})
        assert tags.write_tags(quiet, {"genre": "A"})

    code, envelope = drive(["report", "tag-writes"])

    assert code == 0, envelope
    summary = envelope["data"]["summary"]
    assert summary["since_source"] == "last backup"
    assert [one["path"] for one in summary["files"]] == [str(busy), str(quiet)]
    assert summary["files"][0]["rewrites"] == 3
    assert sorted(summary["files"][0]["verbs"]) == ["adopt apply", "tag campaign", "vocals tag"]
    assert summary["bytes"] == busy.stat().st_size + quiet.stat().st_size
    assert summary["files"][0]["bytes"] == busy.stat().st_size
    assert (summary["rewrites"], summary["no_ops"]) == (4, 1)
    assert summary["rewritten_by_several_verbs"] == 1
    assert summary["verbs"][0] == {
        "verb": "tag campaign", "rewrites": 2, "files": 2, "no_ops": 1,
    }


def test_the_report_counts_only_writes_since_the_last_backup(isolated_config):
    _seed(
        _row("/m/before.flac", "x", at=NOW - timedelta(days=3)),
        _row("/m/after.flac", "x", at=NOW - timedelta(hours=1)),
    )
    _backed_up(NOW - timedelta(days=1))

    code, envelope = drive(["report", "tag-writes"])

    assert code == 0, envelope
    assert [one["path"] for one in envelope["data"]["summary"]["files"]] == ["/m/after.flac"]


def test_a_given_date_overrides_the_backup(isolated_config):
    _seed(
        _row("/m/before.flac", "x", at=NOW - timedelta(days=3)),
        _row("/m/after.flac", "x", at=NOW - timedelta(hours=1)),
    )
    _backed_up(NOW)

    code, envelope = drive(["report", "tag-writes", "--since", "2026-12-01"])

    summary = envelope["data"]["summary"]
    assert (code, summary["since_source"], summary["files_rewritten"]) == (0, "given", 2)


def test_no_backup_recorded_counts_every_row_and_says_so(isolated_config):
    _seed(_row("/m/a.flac", "x", at=NOW - timedelta(days=300)))

    code, envelope = drive(["report", "tag-writes"])

    summary = envelope["data"]["summary"]
    assert (code, summary["since_source"], summary["files_rewritten"]) == (
        0, "no backup recorded", 1,
    )


def test_an_unreadable_backup_record_is_a_failed_check_not_a_clean_window(isolated_config):
    _seed(_row("/m/a.flac", "x", at=NOW))
    target = backup_facts.path_for(config.load())
    config.mkdir_private(target.parent)
    target.write_text("{not json")

    code, envelope = drive(["report", "tag-writes"])

    checks = {one["key"]: one["status"] for one in envelope["data"]["checks"]}
    assert checks["window.backup-record"] == "fail"
    assert envelope["data"]["summary"]["since_source"] == "backup record unreadable"


def test_unreadable_log_lines_are_a_failed_check(isolated_config):
    _seed(_row("/m/a.flac", "x", at=NOW))
    with tag_write_log.path_for().open("ab") as handle:
        handle.write(b"garbage\n")

    code, envelope = drive(["report", "tag-writes", "--since", "2026-01-01"])

    checks = {one["key"]: one["status"] for one in envelope["data"]["checks"]}
    assert checks["log.unreadable"] == "fail"
    assert envelope["data"]["summary"]["unreadable_lines"] == 1


def test_a_since_that_is_not_a_date_is_refused():
    code, envelope = drive(["report", "tag-writes", "--since", "last week"])

    assert code != 0
    assert envelope["cause"]["reason"] == "report-as-of-invalid"


def test_no_ops_alone_rewrite_no_file_and_send_no_bytes():
    summary = tag_write_log.summarize(
        [_row("/m/a.flac", "x", at=NOW, no_op=True), _row("/m/a.flac", "y", at=NOW, no_op=True)]
    )
    assert (summary.files, summary.bytes, summary.no_ops) == ((), 0, 2)
    assert [(one.verb, one.rewrites, one.no_ops) for one in summary.verbs] == [
        ("x", 0, 1), ("y", 0, 1),
    ]


def test_the_bytes_are_the_latest_size_of_each_file_once():
    summary = tag_write_log.summarize(
        [
            _row("/m/a.flac", "x", at=NOW - timedelta(hours=2), size=100),
            _row("/m/a.flac", "y", at=NOW - timedelta(hours=1), size=130),
            _row("/m/b.flac", "x", at=NOW, size=None),
        ]
    )
    assert summary.bytes == 130
    assert summary.unsized == 1
    assert summary.files[0].size == 130


def test_a_row_round_trips_through_its_json():
    one = _row("/m/a.flac", "tag campaign", at=NOW, size=5)
    assert tag_write_log._row(json.dumps(one.to_json()).encode()) == one


# Round one of the review


def _encrypted_tempo(path: Path) -> None:
    """Prefix ``path`` with an ID3v2.4 tag holding one encrypted TBPM frame,
    which mutagen keeps as an unknown frame, not a field."""

    def synchsafe(n: int) -> bytes:
        return bytes([(n >> 21) & 0x7F, (n >> 14) & 0x7F, (n >> 7) & 0x7F, n & 0x7F])

    data = b"\x80" + b"\x03174"
    frame = b"TBPM" + synchsafe(len(data)) + b"\x00\x04" + data
    path.write_bytes(b"ID3\x04\x00\x00" + synchsafe(len(frame)) + frame + path.read_bytes())


def test_a_strip_removes_a_block_holding_only_a_frame_mutagen_could_not_parse(container):
    from mutagen.mp3 import MP3

    probe = container(".mp3")
    if MP3(probe).tags is not None:
        MP3(probe).delete()
    _encrypted_tempo(probe)
    assert MP3(probe).tags.unknown_frames

    assert tags.strip_tags(probe)

    assert b"TBPM" not in probe.read_bytes()[:4096]
    assert _rows()[-1].no_op is False


def test_cover_art_embedded_and_repaired_is_logged(container):
    from PIL import Image

    from cratekit.core import art

    for suffix in (".mp3", ".flac", ".m4a"):
        probe = container(suffix, f"art{suffix[1:]}")
        picture = io.BytesIO()
        Image.new("RGB", (64, 64), (200, 10, 10)).save(picture, "JPEG")
        size = probe.stat().st_size

        with tag_write_log.verb("tag.folder"):
            assert art.write_front_cover(probe, picture.getvalue())

        last = _rows()[-1]
        assert (last.action, last.verb, last.no_op) == (tag_write_log.ART, "tag folder", False)
        assert (last.size_before, last.size_after) == (size, probe.stat().st_size)


def test_a_flac_art_repair_is_logged(container):
    from mutagen.flac import FLAC, Picture
    from PIL import Image

    from cratekit.core import art

    probe = container(".flac")
    picture = io.BytesIO()
    Image.new("RGB", (64, 64), (10, 200, 10)).save(picture, "JPEG")
    handle = FLAC(probe)
    block = Picture()
    block.type, block.mime, block.data = 3, "image/jpeg", picture.getvalue()
    block.width = block.height = block.depth = 0
    handle.add_picture(block)
    handle.save()

    assert art.repair_in_place(probe).status == art.REPAIR_FIXED

    assert _rows()[-1].action == tag_write_log.ART


def test_a_field_both_written_and_cleared_is_refused(container):
    with pytest.raises(ValueError, match="both written and cleared"):
        tags.write_tags(container(".flac"), {"genre": "House"}, clear=["genre"])


@pytest.mark.parametrize("suffix", CONTAINERS)
def test_a_set_and_a_clear_on_one_file_are_one_save(container, suffix, monkeypatch):
    probe = container(suffix)
    assert tags.write_tags(probe, {"genre": "House", "secondgenre": "Deep"})
    saves: list[Path] = []
    real = tags._save
    monkeypatch.setattr(tags, "_save", lambda path, handle: (saves.append(path), real(path, handle)))

    assert tags.write_tags(probe, {"genre": "Techno"}, clear=["secondgenre"])

    assert saves == [probe]
    assert tags.read_tag(probe, "genre") == "Techno"
    assert tags.read_tag(probe, "secondgenre") is None
    assert _rows()[-1].fields == ("genre", "secondgenre")


def test_a_torn_tail_never_swallows_the_next_row():
    _seed(_row("/m/a.flac", "x", at=NOW))
    with tag_write_log.path_for().open("ab") as handle:
        handle.write(b'{"at": "2026-12')

    tag_write_log.record(
        Path("/m/b.flac"), action=tag_write_log.WRITE, fields=("genre",),
        size_before=1, size_after=2, no_op=False, now=NOW,
    )

    reading = tag_write_log.read()
    assert [row.path for row in reading.rows] == ["/m/a.flac", "/m/b.flac"]
    assert reading.unreadable == 1


def test_one_file_by_two_spellings_of_its_path_is_one_file(container, monkeypatch):
    probe = container(".flac")
    monkeypatch.chdir(probe.parent)
    assert tags.write_tags(Path(probe.name), {"genre": "A"})
    assert tags.write_tags(probe, {"genre": "B"})

    summary = tag_write_log.summarize(_rows())

    assert [(one.path, one.rewrites) for one in summary.files] == [(str(probe), 2)]


def test_a_log_just_past_its_retention_is_appended_to_not_rewritten():
    """The slack: a job run at one time each day does not rewrite the log each run."""
    _seed(_row("/m/a.flac", "x", at=NOW - timedelta(days=tag_write_log.RETENTION_DAYS, hours=1)))
    inode = tag_write_log.path_for().stat().st_ino

    tag_write_log.record(
        Path("/m/b.flac"), action=tag_write_log.WRITE, fields=("genre",),
        size_before=1, size_after=2, no_op=False, now=NOW,
    )

    assert tag_write_log.path_for().stat().st_ino == inode


def test_a_since_date_is_local_midnight(isolated_config):
    # A zone away from UTC, so a reading as UTC differs on a UTC host too. Set
    # and put back by hand, since the zone must be re-read after it is restored.
    held = os.environ.get("TZ")
    os.environ["TZ"] = "America/New_York"
    time.tzset()
    try:
        code, envelope = drive(["report", "tag-writes", "--since", "2026-12-01"])
        since = datetime.fromisoformat(envelope["data"]["summary"]["since"])
        assert since.utcoffset() == timedelta(hours=-5)
        assert since == datetime(2026, 12, 1, 5, tzinfo=timezone.utc)
    finally:
        if held is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = held
        time.tzset()


def test_the_window_is_said_in_the_checks(isolated_config):
    code, envelope = drive(["report", "tag-writes"])

    checks = {one["key"]: one["detail"] for one in envelope["data"]["checks"]}
    assert checks["window"] == "every logged write, no backup recorded"
