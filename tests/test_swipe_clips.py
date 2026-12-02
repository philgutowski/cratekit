"""U988: ``crate swipe clips`` cuts a clip and a cover for every track asked for.

The cutter on synthetic audio made here with ffmpeg, then the verb through the
real dispatcher on a disposable database whose rows name those files. Every
clip is read back for its length and for any tag, tempo or BPM it carries.
"""

from __future__ import annotations

import hashlib
import io
import json
import sqlite3
import subprocess
from contextlib import closing
from pathlib import Path

import pytest

from cratekit.core import art, binaries, config, preflight
from cratekit.core.exit_codes import ExitCode
from cratekit.swipe import clips, clips_cli
from tests import adopt_fixtures
from tests._containers import require_ffmpeg
from tests.cli_drive import drive
from tests.test_rb_writer_db import _row

#: How far a clip's measured length may stray from its 45 seconds: one AAC frame
#: of priming at each end is the encoder's, not the cut's.
LENGTH_SLACK = 0.1
#: Words no clip may carry in any field of any container, by the beat grid rule.
TEMPO_WORDS = ("bpm", "tempo", "tmpo", "tbpm")

_RENDERED: dict[tuple[str, float], bytes] = {}


def _tone(path: Path, *, seconds: float = 60.0, frequency: int = 220) -> Path:
    """A mono FLAC of a sine, rendered once per shape and copied after."""
    require_ffmpeg()
    key = (f"{frequency}", seconds)
    path.parent.mkdir(parents=True, exist_ok=True)
    if key not in _RENDERED:
        done = subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
             f"sine=f={frequency}:r=22050:d={seconds}", "-ac", "1", str(path)],
            capture_output=True, text=True, check=False,
        )
        assert done.returncode == 0, done.stderr[-300:]
        _RENDERED[key] = path.read_bytes()
    path.write_bytes(_RENDERED[key])
    return path


def _jpeg(colour: tuple[int, int, int] = (200, 40, 40)) -> bytes:
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (900, 900), colour).save(buffer, format="JPEG")
    return buffer.getvalue()


def _with_cover(path: Path) -> Path:
    assert art.write_front_cover(path, art.to_cdj_jpeg(_jpeg()).data)
    return path


def _duration(path: Path) -> float:
    done = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(done.stdout.strip())


def _probe(path: Path) -> dict:
    done = subprocess.run(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    )
    return json.loads(done.stdout)


def _tree_digest(folder: Path) -> str:
    """Every name and every byte under ``folder``, with each file's mtime."""
    digest = hashlib.sha256()
    for path in sorted(folder.rglob("*")):
        digest.update(str(path.relative_to(folder)).encode())
        if path.is_file():
            digest.update(path.read_bytes())
            digest.update(str(path.stat().st_mtime_ns).encode())
    return digest.hexdigest()


@pytest.fixture
def ffmpeg() -> str:
    return require_ffmpeg()


@pytest.fixture
def three(tmp_path: Path) -> list[clips.Source]:
    """Three synthetic tracks, the last with no cover."""
    music = tmp_path / "music"
    one = _with_cover(_tone(music / "one.flac"))
    two = _with_cover(_tone(music / "two.flac", frequency=330))
    three = _tone(music / "three.flac", frequency=440)
    return [clips.Source("11", one), clips.Source("12", two), clips.Source("13", three)]


# The cutter.


def test_three_tracks_give_three_45_second_clips_and_their_covers(tmp_path, three, ffmpeg):
    folder = tmp_path / "cache"
    report = clips.cut_all(three, folder, ffmpeg=ffmpeg)
    assert report.cut == ["11", "12", "13"]
    assert report.no_cover == ["13"]
    assert (report.failed, report.missing) == ([], [])
    index = clips.read_index(folder)
    for row in ("11", "12", "13"):
        clip = folder / f"{row}.m4a"
        assert abs(_duration(clip) - 45.0) <= LENGTH_SLACK
        assert index[row]["clip"] == f"{row}.m4a"
        assert index[row]["length"] == 45.0
        assert index[row]["rule"] in ("drop", "loudest")
    for row in ("11", "12"):
        from PIL import Image

        with Image.open(folder / f"{row}.jpg") as cover:
            assert (cover.format, cover.size) == ("JPEG", (clips.COVER_EDGE, clips.COVER_EDGE))
        assert index[row]["cover"] == f"{row}.jpg"
    assert index["13"]["cover"] is None
    assert not (folder / "13.jpg").exists()
    assert not list(folder.glob("*.part"))


def test_a_second_run_cuts_nothing(tmp_path, three, ffmpeg, monkeypatch):
    folder = tmp_path / "cache"
    clips.cut_all(three, folder, ffmpeg=ffmpeg)
    monkeypatch.setattr(clips, "cut", lambda *a, **k: pytest.fail("a current clip was cut again"))
    again = clips.cut_all(three, folder, ffmpeg=ffmpeg)
    assert (again.cut, again.current, again.no_cover) == ([], ["11", "12", "13"], ["13"])


def test_a_replaced_source_is_cut_again(tmp_path, three, ffmpeg):
    folder = tmp_path / "cache"
    clips.cut_all(three, folder, ffmpeg=ffmpeg)
    _tone(three[1].path, seconds=75.0, frequency=330)
    again = clips.cut_all(three, folder, ffmpeg=ffmpeg)
    assert (again.cut, again.current) == (["12"], ["11", "13"])
    size, mtime = clips.fingerprint(three[1].path)
    entry = clips.read_index(folder)["12"]
    assert (entry["size"], entry["mtime_ns"]) == (size, mtime)
    # The replaced file carries no cover now, so the old cover goes with it.
    assert entry["cover"] is None and not (folder / "12.jpg").exists()


def test_a_clip_whose_file_was_removed_from_the_cache_is_cut_again(tmp_path, three, ffmpeg):
    folder = tmp_path / "cache"
    clips.cut_all(three, folder, ffmpeg=ffmpeg)
    (folder / "11.m4a").unlink()
    assert clips.cut_all(three, folder, ffmpeg=ffmpeg).cut == ["11"]


def test_a_cover_removed_from_the_cache_is_cut_again(tmp_path, three, ffmpeg):
    folder = tmp_path / "cache"
    clips.cut_all(three, folder, ffmpeg=ffmpeg)
    (folder / "11.jpg").unlink()
    assert clips.cut_all(three, folder, ffmpeg=ffmpeg).cut == ["11"]
    assert (folder / "11.jpg").is_file()


def test_a_replaced_source_that_will_not_decode_loses_its_old_clip(tmp_path, three, ffmpeg):
    folder = tmp_path / "cache"
    clips.cut_all(three, folder, ffmpeg=ffmpeg)
    three[0].path.write_bytes(b"fLaC" + b"\x00" * 4000)
    report = clips.cut_all(three, folder, ffmpeg=ffmpeg)
    assert [row for row, _ in report.failed] == ["11"]
    assert "earlier clip" in report.failed[0][1]
    assert "11" not in clips.read_index(folder)
    assert not (folder / "11.m4a").exists() and not (folder / "11.jpg").exists()
    assert clips.status(folder)["clips"] == 2


def test_an_undecodable_file_is_reported_and_the_rest_are_cut(tmp_path, three, ffmpeg):
    broken = tmp_path / "music" / "broken.flac"
    broken.write_bytes(b"fLaC" + b"\x00" * 4000)
    said: list[str] = []
    report = clips.cut_all([three[0], clips.Source("99", broken), three[2]],
                           tmp_path / "cache", ffmpeg=ffmpeg, say=said.append)
    assert report.cut == ["11", "13"]
    assert [row for row, _ in report.failed] == ["99"]
    assert "99" not in clips.read_index(tmp_path / "cache")
    assert not (tmp_path / "cache" / "99.m4a").exists()
    assert any("99 could not be cut" in line for line in said)


def test_a_row_whose_file_is_not_here_is_listed_missing(tmp_path, three, ffmpeg):
    report = clips.cut_all([clips.Source("7", None), clips.Source("8", tmp_path / "gone.flac"),
                            three[0]], tmp_path / "cache", ffmpeg=ffmpeg)
    assert (report.missing, report.cut) == (["7", "8"], ["11"])


def test_the_source_tree_is_unchanged(tmp_path, three, ffmpeg):
    music = tmp_path / "music"
    before = _tree_digest(music)
    clips.cut_all(three, tmp_path / "cache", ffmpeg=ffmpeg)
    assert _tree_digest(music) == before


def test_the_clip_carries_no_tags_and_no_tempo(tmp_path, ffmpeg):
    """A source tagged with a BPM and a title gives a clip with neither."""
    from mutagen import File
    from mutagen.flac import FLAC

    source = _with_cover(_tone(tmp_path / "music" / "tagged.flac"))
    tagged = FLAC(source)
    tagged["BPM"] = "124"
    tagged["TITLE"] = "Probe"
    tagged.save()
    clips.cut_all([clips.Source("5", source)], tmp_path / "cache", ffmpeg=ffmpeg)
    clip = tmp_path / "cache" / "5.m4a"
    read = File(clip)
    assert read is not None and not read.tags
    probed = _probe(clip)
    # The only format tags are the MP4 file type box's brands, no metadata.
    assert set(probed["format"].get("tags", {})) <= {
        "major_brand", "minor_version", "compatible_brands"}
    assert [s["codec_type"] for s in probed["streams"]] == ["audio"]
    assert all(not s.get("tags") or set(s["tags"]) <= {"handler_name", "vendor_id", "language"}
               for s in probed["streams"])
    text = json.dumps(probed).lower()
    assert not any(word in text for word in TEMPO_WORDS)
    # Not a scan of the raw bytes: compressed audio spells "bpm" by chance
    # (U988's review found it in 2 of 30 clips). mutagen reads every MP4 tag atom.


def test_the_encode_copies_no_metadata_and_is_bit_exact():
    argv = clips.encode_argv(Path("a.flac"), Path("b.m4a"), 12.5, 30.0, "ffmpeg")
    joined = " ".join(argv)
    for option in ("-map_metadata -1", "-map_chapters -1", "-map 0:a:0", "-vn",
                   "-fflags +bitexact", "-c:a aac", "-f mp4"):
        assert option in joined
    assert argv[argv.index("-ss") + 1] == "12.500"
    assert argv[argv.index("-t") + 1] == "30.000"
    assert "afade=t=out:st=29.500:d=0.500" in joined


def test_a_stopped_run_resumes_where_it_left_off(tmp_path, three, ffmpeg, monkeypatch):
    folder = tmp_path / "cache"
    real = clips.cut
    calls: list[str] = []

    def stopping(source, into, name, **kwargs):
        calls.append(name)
        if len(calls) == 2:
            raise KeyboardInterrupt
        return real(source, into, name, **kwargs)

    monkeypatch.setattr(clips, "cut", stopping)
    with pytest.raises(KeyboardInterrupt):
        clips.cut_all(three, folder, ffmpeg=ffmpeg)
    assert list(clips.read_index(folder)) == ["11"]
    monkeypatch.setattr(clips, "cut", real)
    resumed = clips.cut_all(three, folder, ffmpeg=ffmpeg)
    assert (resumed.current, resumed.cut) == (["11"], ["12", "13"])


def test_prune_removes_only_clips_whose_row_is_gone(tmp_path, three, ffmpeg):
    folder = tmp_path / "cache"
    clips.cut_all(three, folder, ffmpeg=ffmpeg)
    assert clips.prune(folder, {"11", "12", "13", "40"}) == []
    assert clips.prune(folder, {"11", "13"}) == ["12"]
    assert sorted(p.name for p in folder.iterdir() if p.name != clips.INDEX_NAME) == [
        "11.jpg", "11.m4a", "13.m4a"]
    assert sorted(clips.read_index(folder)) == ["11", "13"]


def test_status_counts_and_sizes(tmp_path, three, ffmpeg):
    folder = tmp_path / "cache"
    assert clips.status(folder)["clips"] == 0
    clips.cut_all(three, folder, ffmpeg=ffmpeg)
    held = clips.status(folder)
    assert (held["clips"], held["covers"], held["no_cover"]) == (3, 2, 1)
    assert held["clip_bytes"] == sum((folder / f"{r}.m4a").stat().st_size for r in ("11", "12", "13"))
    assert held["cover_bytes"] == sum((folder / f"{r}.jpg").stat().st_size for r in ("11", "12"))


def _shorten(folder: Path, rows: tuple[str, ...], length: float = 30.0, rule: str = "drop") -> None:
    """Mark rows' entries as cut before U1049, at the old length, clips untouched."""
    entries = clips.read_index(folder)
    for row in rows:
        entries[row] = {**entries[row], "length": length, "rule": rule}
    clips.write_index(folder, entries)


def test_a_thirty_second_clip_is_kept_and_served_until_a_recut(tmp_path, three, ffmpeg, monkeypatch):
    """U1049: clips cut at the old length stay current; only ``recut`` cuts them again."""
    folder = tmp_path / "cache"
    clips.cut_all(three, folder, ffmpeg=ffmpeg)
    _shorten(folder, ("11", "12"))
    assert clips.status(folder)["short"] == 2
    with monkeypatch.context() as patched:
        patched.setattr(clips, "cut", lambda *a, **k: pytest.fail("a kept clip was cut again"))
        again = clips.cut_all(three, folder, ffmpeg=ffmpeg)
    assert again.current == ["11", "12", "13"]
    recut = clips.cut_all(three, folder, ffmpeg=ffmpeg, recut=True)
    assert (recut.cut, recut.current) == (["11", "12"], ["13"])
    assert clips.read_index(folder)["11"]["length"] == 45.0
    assert abs(_duration(folder / "11.m4a") - 45.0) <= LENGTH_SLACK
    assert clips.status(folder)["short"] == 0


def test_a_whole_short_track_is_never_short(tmp_path, ffmpeg, monkeypatch):
    """A track shorter than a clip is clipped whole and never recut."""
    source = _tone(tmp_path / "music" / "brief.flac", seconds=20.0)
    folder = tmp_path / "cache"
    made = clips.cut_all([clips.Source("5", source)], folder, ffmpeg=ffmpeg)
    assert made.cut == ["5"] and clips.read_index(folder)["5"]["rule"] == "whole"
    monkeypatch.setattr(clips, "cut", lambda *a, **k: pytest.fail("a whole track was recut"))
    assert clips.cut_all([clips.Source("5", source)], folder, ffmpeg=ffmpeg, recut=True).current == ["5"]
    assert clips.status(folder)["short"] == 0


def test_a_recut_that_fails_keeps_the_shorter_clip(tmp_path, three, ffmpeg, monkeypatch):
    """The shorter clip is this very file's, so a failed recut keeps it."""
    folder = tmp_path / "cache"
    clips.cut_all(three, folder, ffmpeg=ffmpeg)
    _shorten(folder, ("11",))

    def failing(*_a, **_k):
        raise clips.ClipFailed("no encoder today")

    monkeypatch.setattr(clips, "cut", failing)
    report = clips.cut_all(three[:1], folder, ffmpeg=ffmpeg, recut=True)
    assert report.failed == [("11", "no encoder today")]
    assert clips.read_index(folder)["11"]["length"] == 30.0
    assert (folder / "11.m4a").is_file()


def test_the_verb_recuts_only_when_asked(machine, ffmpeg):
    code, _document = drive(["swipe", "clips", "--playlist", PLAYLIST_ID])
    assert code == int(ExitCode.OK)
    folder = _folder(machine)
    _shorten(folder, tuple(clips.read_index(folder)))
    code, document = drive(["swipe", "clips", "--playlist", PLAYLIST_ID])
    assert document["data"]["summary"]["cut"] == 0
    assert document["data"]["summary"]["held_short"] == 2
    code, document = drive(["swipe", "clips", "--playlist", PLAYLIST_ID, "--recut"])
    assert code == int(ExitCode.OK), document
    assert (document["data"]["summary"]["cut"], document["data"]["summary"]["held_short"]) == (2, 0)


def test_an_unreadable_index_reads_empty():
    assert clips.read_index(Path("/nonexistent-u988")) == {}


def test_a_row_that_is_not_a_plain_identifier_is_digested():
    assert clips.stem("12345") == "12345"
    assert clips.stem("../x") != "../x" and "/" not in clips.stem("../x")


def test_the_cache_is_keyed_by_the_library_and_lives_in_installation_state(tmp_path):
    one = clips.cache_dir(tmp_path / "a", "VOL-1")
    assert one.parent == config.state_path(clips.STATE_KEY)
    assert one != clips.cache_dir(tmp_path / "b", "VOL-1")
    assert one != clips.cache_dir(tmp_path / "a", "VOL-2")
    from cratekit.core import state_files

    entry = state_files.state_file(clips.STATE_KEY)
    assert entry.root is state_files.StateRoot.INSTALLATION
    assert entry.fork is state_files.ForkAnswer.LEFT_BEHIND


# The verb.

PLAYLIST_ID = "701"


@pytest.fixture
def machine(tmp_path, monkeypatch):
    root = tmp_path / "library"
    (root / "db").mkdir(parents=True)
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(root))
    monkeypatch.setenv(config.ENV_CONFIG_DIR, str(tmp_path / "config"))
    cfg = config.from_dict({
        "schema_version": config.CURRENT_SCHEMA_VERSION,
        "library": {"root": str(root), "volume_id": "F1E2-D3C4",
                    "db_path": str(root / "db" / "master.db")},
        "paths": {"download_staging": str(tmp_path / "staging")},
        "profile": {"name": "full"},
    })
    config.save(cfg)
    config.reset_cache()
    tracks = tuple(adopt_fixtures.Track(row, f"{row}.flac", "") for row in ("21", "22", "23"))
    adopt_fixtures.build(cfg, tracks)
    for row in ("21", "22", "23"):
        _tone(root / "Music" / f"{row}.flac", frequency=200 + int(row))
    _with_cover(root / "Music" / "21.flac")
    _seed_playlist(cfg, ("21", "22"))
    monkeypatch.setattr(preflight, "default_identity_provider",
                        lambda: (lambda _path: cfg.library.volume_id))
    monkeypatch.setattr(preflight, "local_mount_points", lambda: ())
    return cfg


def _seed_playlist(cfg: config.Config, members: tuple[str, ...]) -> None:
    from pyrekordbox.db6 import tables
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    engine = create_engine(f"sqlite:///{cfg.library.db_path}")
    with Session(engine) as db_session:
        db_session.add(_row(tables.DjmdPlaylist, ID=PLAYLIST_ID, Seq=1, Name="Swipe",
                            Attribute=0, ParentID="root", rb_local_deleted=0))
        for number, content_id in enumerate(members, start=1):
            db_session.add(_row(tables.DjmdSongPlaylist, ID=f"9{number:02d}",
                                PlaylistID=PLAYLIST_ID, ContentID=content_id, TrackNo=number,
                                rb_local_deleted=0))
        db_session.commit()
    engine.dispose()


def _remove_row(cfg: config.Config, row: str) -> None:
    with closing(sqlite3.connect(cfg.library.db_path)) as conn, conn:
        conn.execute("UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = ?", (row,))


def _folder(cfg: config.Config) -> Path:
    return clips.cache_dir(cfg.library.root, cfg.library.volume_id)


def test_the_verb_cuts_a_playlist_and_reports_it(machine, ffmpeg):
    music = Path(machine.library.root) / "Music"
    before = _tree_digest(Path(machine.library.root))
    code, document = drive(["swipe", "clips", "--playlist", PLAYLIST_ID])
    assert code == int(ExitCode.OK), document
    summary = document["data"]["summary"]
    assert (summary["asked"], summary["cut"], summary["no_cover"]) == (2, 2, 1)
    folder = _folder(machine)
    assert sorted(p.name for p in folder.iterdir()) == ["21.jpg", "21.m4a", "22.m4a", "index.json"]
    assert [c["key"] for c in document["data"]["checks"]] == ["clip.22"]
    # Never on the DJ volume, never in the library's state folder; the library unchanged.
    assert not config.is_inside(folder, Path(machine.library.root))
    assert _tree_digest(Path(machine.library.root)) == before
    assert music.is_dir()


def test_the_run_counts_only_its_own_rows_with_no_cover(machine, ffmpeg):
    """Row 23, outside the playlist, has no cover either; the playlist's count is one."""
    drive(["swipe", "clips", "--all"])
    code, document = drive(["swipe", "clips", "--playlist", PLAYLIST_ID])
    assert code == int(ExitCode.OK), document
    summary = document["data"]["summary"]
    assert (summary["asked"], summary["current"], summary["no_cover"]) == (2, 2, 1)
    assert summary["held_no_cover"] == 2


@pytest.mark.parametrize(("node", "attribute", "named", "deleted"), [
    ("801", 1, "a folder", 0), ("802", 4, "a smart playlist", 0),
    ("999", None, "nothing live", 0), ("803", 0, "nothing live", 1),
    ("804", 0, "a plain playlist holding no live row", 0)])
def test_an_identifier_that_is_no_plain_playlist_is_named(
    machine, ffmpeg, node, attribute, named, deleted
):
    from pyrekordbox.db6 import tables
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    if attribute is not None:
        engine = create_engine(f"sqlite:///{machine.library.db_path}")
        with Session(engine) as db_session:
            db_session.add(_row(tables.DjmdPlaylist, ID=node, Seq=2, Name="Other",
                                Attribute=attribute, ParentID="root", rb_local_deleted=deleted))
            db_session.commit()
        engine.dispose()
    code, document = drive(["swipe", "clips", "--playlist", node])
    assert code == int(ExitCode.OK), document
    assert document["data"]["summary"]["asked"] == 0
    [warning] = document["warnings"]
    assert warning["code"] == "playlist-empty" and named in warning["message"]


def test_status_reads_the_cache_alone(machine, ffmpeg, monkeypatch):
    drive(["swipe", "clips", "--all"])

    def no_volume(_cfg, **_kw):
        pytest.fail("status asked for the volume")

    from cratekit.core import session

    monkeypatch.setattr(session, "assert_volume_identity", no_volume)
    code, document = drive(["swipe", "clips", "status"])
    assert code == int(ExitCode.OK), document
    summary = document["data"]["summary"]
    assert (summary["held_clips"], summary["held_covers"]) == (3, 1)


def test_a_removed_row_keeps_its_clip_until_prune_is_asked(machine, ffmpeg):
    first = drive(["swipe", "clips", "--all"])[1]["data"]["summary"]
    _remove_row(machine, "23")
    code, document = drive(["swipe", "clips", "--all"])
    assert code == int(ExitCode.OK)
    summary = document["data"]["summary"]
    assert (summary["asked"], summary["current"], summary["held_clips"]) == (
        first["asked"] - 1, 2, 3)
    assert (_folder(machine) / "23.m4a").is_file()
    code, document = drive(["swipe", "clips", "status", "--prune"])
    assert code == int(ExitCode.OK), document
    assert document["data"]["summary"]["pruned"] == 1
    assert not (_folder(machine) / "23.m4a").exists()
    assert sorted(clips.read_index(_folder(machine))) == ["21", "22"]


def test_the_volume_away_refuses_before_anything_is_made(machine, ffmpeg, monkeypatch):
    import shutil

    shutil.rmtree(machine.library.root)
    opened: list[str] = []
    monkeypatch.setattr(clips_cli, "read_rows", lambda *a: opened.append("read") or ([], set()))
    monkeypatch.setattr(clips_cli, "_ffmpeg", lambda: opened.append("ffmpeg") or "ffmpeg")
    code, document = drive(["swipe", "clips", "--all"])
    assert code == int(ExitCode.LIBRARY_UNAVAILABLE), document
    assert document["cause"]["reason"] == "library-volume-unmounted"
    assert opened == []
    assert not config.state_path(clips.STATE_KEY).exists()


def test_ffmpeg_absent_refuses_with_the_doctors_remedy(machine, monkeypatch):
    def absent(name):
        raise binaries.BinaryNotFound(f"{name} was not found.", binary=name,
                                      remedy=binaries.Remedy.INSTALL_BINARY)

    monkeypatch.setattr(binaries, "resolve", absent)
    code, document = drive(["swipe", "clips", "--all"])
    assert code == int(ExitCode.PRECONDITION), document
    assert document["cause"]["reason"] == "encoder-missing"
    assert document["cause"]["remediation"]["remedy"] == "install-binary"
    assert not config.state_path(clips.STATE_KEY).exists()


def test_a_scope_is_required_and_status_takes_none(machine):
    assert drive(["swipe", "clips"])[0] == int(ExitCode.USAGE)
    assert drive(["swipe", "clips", "status", "--all"])[0] == int(ExitCode.USAGE)


def test_progress_goes_out_as_json_events(machine, ffmpeg):
    from cratekit import cli

    out, err = io.StringIO(), io.StringIO()
    code = cli.run(["--output", "json", "--progress", "json", "swipe", "clips", "--playlist",
                    PLAYLIST_ID], stdout=out, stderr=err)
    assert code == int(ExitCode.OK)
    events = [json.loads(line) for line in err.getvalue().splitlines() if line.startswith("{")]
    lines = [e for e in events if e.get("kind") == "line"]
    assert any("cut 21" in e["text"] for e in lines)
