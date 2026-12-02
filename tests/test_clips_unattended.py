"""U1040: new music reaches Sift with no hand run of ``crate swipe clips``.

``clips_cli.cut_for`` on synthetic audio made with ffmpeg, its reasons for
cutting nothing, then its two callers: an applied native landing cuts the rows
it added, and ``crate sync night`` cuts the live rows with no clip, at most
``swipe.night_clips`` a firing. Neither caller's own outcome moves with the cut.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from cratekit.core import binaries, config
from cratekit.core.cause import refuse
from cratekit.core.exit_codes import ExitCode, Remedy
from cratekit.intake import land_cli
from cratekit.swipe import clips, clips_cli
from tests import test_sync_night as night
from tests.cli_drive import drive
from tests.test_config import valid_data
from tests.test_swipe_clips import _tone, _tree_digest, _with_cover
from tests.test_sync_night import _status

#: The night suite's own clock, library and stand in pass, bound here as this module's fixtures.
at_night = night.at_night
plain = night.plain
one_pass = night.one_pass


@pytest.fixture
def full(tmp_path, monkeypatch) -> config.Config:
    """A configured library with every module on, the swipe feature among them."""
    root = tmp_path / "library"
    (root / "Music").mkdir(parents=True)
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(root))
    built = config.from_dict(valid_data(root, profile={"name": "full"}))
    config.save(built)
    config.reset_cache()
    return built


@pytest.fixture
def ready(monkeypatch, ffmpeg_path):
    """The module, the encoder and the volume all present."""
    monkeypatch.setattr(clips_cli, "_ready", lambda cfg: (None, ffmpeg_path))


@pytest.fixture
def ffmpeg_path() -> str:
    from tests._containers import require_ffmpeg

    return require_ffmpeg()


@pytest.fixture
def four(tmp_path) -> list[clips.Source]:
    music = tmp_path / "music"
    return [
        clips.Source(str(row), _with_cover(_tone(music / f"{row}.flac", frequency=200 + row)))
        for row in (31, 32, 33, 34)
    ]


def _folder(cfg: config.Config) -> Path:
    return clips.cache_dir(cfg.library.root, cfg.library.volume_id)


# cut_for


def test_the_rows_given_are_cut_and_no_others(full, ready, four):
    done = clips_cli.cut_for(full, four[:2])
    assert (done.skipped, done.stopped, done.cut, done.remaining) == (None, None, ["31", "32"], 0)
    assert sorted(clips.read_index(_folder(full))) == ["31", "32"]


def test_the_cap_cuts_so_many_and_counts_the_rest_then_a_full_cut_cuts_nothing(full, ready, four):
    first = clips_cli.cut_for(full, four, cap=3)
    assert (first.cut, first.remaining) == (["31", "32", "33"], 1)
    second = clips_cli.cut_for(full, four, cap=3)
    assert (second.cut, second.remaining) == (["34"], 0)
    third = clips_cli.cut_for(full, four, cap=3)
    assert (third.cut, third.remaining, third.fields()) == (
        [], 0, {"cut": 0, "failed": 0, "missing": 0, "remaining": 0})


def test_no_rows_given_reads_every_live_row(full, ready, four, monkeypatch):
    monkeypatch.setattr(clips_cli, "read_rows", lambda cfg, playlist: (four, set(), None))
    assert clips_cli.cut_for(full).cut == ["31", "32", "33", "34"]


def test_a_row_with_no_file_is_missing_and_not_counted_remaining(full, ready, four, tmp_path):
    gone = clips.Source("39", tmp_path / "gone.flac")
    done = clips_cli.cut_for(full, [gone, four[0]], cap=1)
    assert (done.cut, done.missing, done.remaining) == (["31"], ["39"], 0)
    assert done.fields()["missing"] == 1 and "1 with no file found" in done.words()


def test_a_row_the_system_will_not_stat_is_missing_and_the_rest_are_cut(
    full, ready, four, monkeypatch
):
    real = clips.is_current

    def refusing(entry, source, folder):
        if source.name == "32.flac":
            raise OSError(36, "File name too long")
        return real(entry, source, folder)

    monkeypatch.setattr(clips, "is_current", refusing)
    done = clips_cli.cut_for(full, four)
    assert (done.cut, done.missing, done.stopped) == (["31", "33", "34"], ["32"], None)


def test_a_cut_beside_a_hand_run_cuts_nothing_and_says_why(full, ready, four):
    with clips.holding(_folder(full)):
        done = clips_cli.cut_for(full, four)
    assert done.skipped == "another cut of the clips is running"
    assert clips.read_index(_folder(full)) == {}
    assert clips_cli.cut_for(full, four).cut == ["31", "32", "33", "34"]


def test_the_cutting_lock_sits_beside_the_cache_not_in_it(full, four, ffmpeg_path):
    folder = _folder(full)
    clips.cut_all(four[:1], folder, ffmpeg=ffmpeg_path)
    assert sorted(p.name for p in folder.iterdir()) == ["31.jpg", "31.m4a", clips.INDEX_NAME]
    assert folder.with_name(folder.name + clips.LOCK_SUFFIX).is_file()


def test_a_cut_stopped_by_the_file_system_keeps_the_index_and_the_next_run_resumes(
    full, ready, four, monkeypatch
):
    real = clips.cut
    calls: list[str] = []

    def stopping(source, into, name, **kwargs):
        calls.append(name)
        if len(calls) == 2:
            raise OSError("the volume went away")
        return real(source, into, name, **kwargs)

    monkeypatch.setattr(clips, "cut", stopping)
    done = clips_cli.cut_for(full, four)
    assert done.stopped == "the volume went away"
    assert (done.cut, done.remaining) == (["31"], 3)
    assert "1 clip(s) cut for the phone, 3 left for the next night, stopped: the volume went away" \
        == done.words()
    assert list(clips.read_index(_folder(full))) == ["31"]
    monkeypatch.setattr(clips, "cut", real)
    assert clips_cli.cut_for(full, four).cut == ["32", "33", "34"]


def test_no_source_file_is_written(full, ready, four, tmp_path):
    before = _tree_digest(tmp_path / "music")
    clips_cli.cut_for(full, four)
    assert _tree_digest(tmp_path / "music") == before


# Why nothing is cut


def test_the_swipe_feature_off_cuts_nothing(plain, four, monkeypatch):
    monkeypatch.setattr(clips, "cut_all", lambda *a, **k: pytest.fail("cut with swipe off"))
    done = clips_cli.cut_for(plain, four)
    assert done.skipped == "the swipe feature is off"
    assert done.fields() == {"skipped": "the swipe feature is off"}


def test_no_encoder_cuts_nothing(full, four, monkeypatch):
    def missing(name):
        raise binaries.BinaryNotFound("no ffmpeg", binary=name, remedy=Remedy.INSTALL_BINARY)

    monkeypatch.setattr(binaries, "resolve", missing)
    assert clips_cli.cut_for(full, four).skipped == "ffmpeg was not found"


def test_no_volume_cuts_nothing(full, four, monkeypatch, ffmpeg_path):
    from cratekit.core import session

    def away(cfg, **kwargs):
        raise refuse("library-volume-not-mounted", "not mounted", remedy=Remedy.MOUNT_LIBRARY_VOLUME,
                     origin=("test",))

    monkeypatch.setattr(binaries, "resolve", lambda name: ffmpeg_path)
    monkeypatch.setattr(session, "assert_volume_identity", away)
    done = clips_cli.cut_for(full, four)
    assert done.skipped == "the DJ volume could not be confirmed"
    assert not _folder(full).exists()


# The landing


def _added(sources: list[clips.Source]) -> tuple:
    return tuple(SimpleNamespace(content_id=s.row, target=s.path) for s in sources)


def test_a_landing_cuts_exactly_the_rows_it_added(full, ready, four):
    said: list[str] = []
    ctx = SimpleNamespace(progress=said.append)
    assert land_cli._cut_landed(ctx, full, _added(four[1:3])) == []
    assert sorted(clips.read_index(_folder(full))) == ["32", "33"]
    assert said[-1] == "swipe clips: 2 clip(s) cut for the phone"


def test_a_landing_with_no_encoder_says_the_cut_was_skipped(full, four, monkeypatch):
    def missing(name):
        raise binaries.BinaryNotFound("no ffmpeg", binary=name, remedy=Remedy.INSTALL_BINARY)

    monkeypatch.setattr(binaries, "resolve", missing)
    warnings = land_cli._cut_landed(SimpleNamespace(progress=None), full, _added(four))
    assert [w["code"] for w in warnings] == [land_cli.CLIPS_WARNING]
    assert "no clips cut: ffmpeg was not found" in warnings[0]["message"]


def test_a_landing_with_the_swipe_feature_off_cuts_nothing_and_warns_of_nothing(plain, four):
    assert land_cli._cut_landed(SimpleNamespace(progress=None), plain, _added(four)) == []
    assert not _folder(plain).exists()


def test_a_landing_whose_file_is_not_found_warns(full, ready, tmp_path):
    warnings = land_cli._cut_landed(
        SimpleNamespace(progress=None), full, _added([clips.Source("41", tmp_path / "gone.flac")]))
    assert "1 with no file found" in warnings[0]["message"]


def test_a_landing_whose_cut_raises_still_lands_with_a_warning(full, four, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("index unreadable")

    monkeypatch.setattr(clips_cli, "cut_for", broken)
    warnings = land_cli._cut_landed(SimpleNamespace(progress=None), full, _added(four))
    assert "the cut failed: index unreadable" in warnings[0]["message"]


def test_a_landing_whose_cut_stopped_warns(full, monkeypatch, four):
    monkeypatch.setattr(clips_cli, "cut_for",
                        lambda *a, **k: clips_cli.Unattended(cut=["31"], stopped="gone"))
    warnings = land_cli._cut_landed(SimpleNamespace(progress=None), full, _added(four))
    assert "stopped: gone" in warnings[0]["message"]


def test_a_landing_that_added_nothing_cuts_nothing(full, monkeypatch):
    monkeypatch.setattr(clips_cli, "cut_for", lambda *a, **k: pytest.fail("cut for no rows"))
    assert land_cli._cut_landed(SimpleNamespace(progress=None), full, ()) == []


def test_a_landing_whose_file_would_not_cut_warns(full, ready, tmp_path):
    bad = tmp_path / "music" / "bad.flac"
    bad.parent.mkdir(parents=True, exist_ok=True)
    bad.write_bytes(b"not audio")
    warnings = land_cli._cut_landed(
        SimpleNamespace(progress=None), full, _added([clips.Source("40", bad)]))
    assert "1 would not cut" in warnings[0]["message"]


# The night


def test_the_night_says_it_cut_nothing_with_the_swipe_feature_off(plain, one_pass):
    code, envelope = drive(["sync", "night"])
    assert code == int(ExitCode.OK), envelope
    record = _status()
    assert record["clips"] == {"skipped": "the swipe feature is off"}
    assert "no clips cut: the swipe feature is off" in record["line"]


def test_the_night_cuts_at_its_cap_and_says_what_remains(plain, one_pass, monkeypatch):
    asked: list[int | None] = []

    def cut(cfg, sources=None, *, cap=None, say=None):
        asked.append(cap)
        return clips_cli.Unattended(cut=["1", "2"], remaining=3)

    monkeypatch.setattr(clips_cli, "cut_for", cut)
    drive(["sync", "night"])
    record = _status()
    assert asked == [plain.swipe.night_clips]
    assert record["clips"] == {"cut": 2, "failed": 0, "missing": 0, "remaining": 3}
    assert "2 clip(s) cut for the phone, 3 remain" in record["line"]


def test_the_night_line_says_what_would_not_cut_was_missing_or_stopped(
    plain, one_pass, monkeypatch
):
    monkeypatch.setattr(clips_cli, "cut_for", lambda *a, **k: clips_cli.Unattended(
        cut=["1"], failed=[("2", "bad")], missing=["3", "4"], remaining=5, stopped="gone"))
    drive(["sync", "night"])
    assert ("1 clip(s) cut for the phone, 5 remain, 1 would not cut, 2 with no file found, "
            "the cut stopped: gone") in _status()["line"]


def test_the_night_writes_its_record_before_it_cuts(plain, one_pass, monkeypatch):
    seen: list[dict] = []

    def cut(*args, **kwargs):
        from cratekit.cli import sync_night

        seen.append(sync_night.read_status())
        raise KeyboardInterrupt

    monkeypatch.setattr(clips_cli, "cut_for", cut)
    with pytest.raises(KeyboardInterrupt):
        drive(["sync", "night"])
    assert seen[0]["outcome"] == "nothing-new" and "clips" not in seen[0]
    assert _status()["outcome"] == "nothing-new"


def test_a_cut_that_raises_leaves_the_night_its_own_outcome(plain, one_pass, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("index unreadable")

    monkeypatch.setattr(clips_cli, "cut_for", broken)
    code, envelope = drive(["sync", "night"])
    assert code == int(ExitCode.OK) and envelope["outcome"] == "no_op", envelope
    assert _status()["clips"] == {"skipped": "the cut failed: index unreadable"}


# The configuration


def test_the_night_cap_takes_its_bounds(tmp_path):
    from cratekit.core import config_validate

    for value in (1, 50_000):
        data = valid_data(tmp_path, profile={"name": "full"})
        data["swipe"] = {"night_clips": value}
        assert config_validate._validate_swipe(data) == []


@pytest.mark.parametrize("value", [0, -1, True, "500", 50_001])
def test_a_night_cap_out_of_range_is_refused(tmp_path, value):
    from cratekit.core import config_validate

    data = valid_data(tmp_path, profile={"name": "full"})
    data["swipe"] = {"night_clips": value}
    assert any("swipe.night_clips" in p for p in config_validate._validate_swipe(data))


def test_the_night_cap_defaults_to_five_hundred(tmp_path):
    built = config.from_dict(valid_data(tmp_path, profile={"name": "full"}))
    assert built.swipe.night_clips == 500


def test_a_stopped_pass_still_cuts_and_keeps_what_it_owes(plain, monkeypatch):
    from cratekit.cli import sync_night
    from cratekit.core import provider_gate
    from tests._sync_builders import exited

    night._standing(monkeypatch, night._stopped_by(provider_gate.NIGHT))
    monkeypatch.setattr(clips_cli, "cut_for",
                        lambda *a, **k: clips_cli.Unattended(cut=["1"], remaining=0))
    exited(drive(["sync", "night"]), ExitCode.REFUSED_BY_POLICY)
    record = _status()
    assert record["outcome"] == sync_night.STOPPED and record["continue_pass"] == "pass-1"
    assert record["clips"]["cut"] == 1


def test_the_night_cuts_under_the_staging_lock(plain, one_pass, monkeypatch):
    from cratekit.core import staging_lock

    held: list[bool] = []

    def cut(*args, **kwargs):
        held.append(staging_lock._HOLDER is not None
                    and staging_lock._HOLDER["verb"] == "crate sync night")
        return clips_cli.Unattended()

    monkeypatch.setattr(clips_cli, "cut_for", cut)
    drive(["sync", "night"])
    assert held == [True]


def test_a_hand_cut_says_it_waits_and_cuts_once_the_other_finishes(full, four, ffmpeg_path):
    import threading
    import time

    folder = _folder(full)
    taken, release = threading.Event(), threading.Event()

    def other():
        with clips.holding(folder):
            taken.set()
            release.wait(10)

    holder = threading.Thread(target=other)
    holder.start()
    taken.wait(10)
    said: list[str] = []
    threading.Timer(0.3, release.set).start()
    started = time.monotonic()
    report = clips.cut_all(four[:1], folder, ffmpeg=ffmpeg_path, say=said.append)
    holder.join(10)
    assert time.monotonic() - started >= 0.3
    assert said[0] == "swipe clips: waiting for another cut of the clips to finish"
    assert report.cut == ["31"]


def test_prune_holds_the_cache_lock(full, four, ffmpeg_path, monkeypatch):
    held: list[bool] = []
    real = clips._prune

    def watching(folder, live):
        try:
            with clips.holding(folder, wait=False):
                held.append(False)
        except clips.CacheBusy:
            held.append(True)
        return real(folder, live)

    clips.cut_all(four[:1], _folder(full), ffmpeg=ffmpeg_path)
    monkeypatch.setattr(clips, "_prune", watching)
    assert clips.prune(_folder(full), set()) == ["31"]
    assert held == [True]
