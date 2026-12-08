"""U37: normalize, identify, single-file ingest, lossy policy, recognition gate."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from cratekit.acquire.adapter import LosslessPolicy
from cratekit.acquire.match import Wanted
from cratekit.core import config, naming, taxonomy
from cratekit.core.cause import CratekitError
from cratekit.core.naming import MarkerRule, NameSpec, NameTemplate
from cratekit.intake import normalize, pipeline, recognize
from cratekit.intake.ingest import decide_placement, read_meta
from tests._containers import synth_container
from tests.test_config import valid_data
from tests.xml_fixtures import _fresh_xml

#: The name template that marks a lossy file on all three surfaces.
LOSSY_MARKED = NameTemplate(markers=(MarkerRule(field="lossy", literal="[MP3]"),))


def _cfg(tmp_path: Path) -> config.Config:
    root = tmp_path / "library"
    root.mkdir()
    staging = tmp_path / "staging"
    staging.mkdir()
    data = valid_data(root)
    data["paths"] = {"download_staging": str(staging)}
    cfg = config.from_dict(data)
    config.save(cfg)
    config.reset_cache()
    return cfg


def _audio(cfg: config.Config) -> Path:
    """A real FLAC at 44.1 kHz, since a file whose rate cannot be read is refused (U1077)."""
    scratch = Path(cfg.library.root).parent / "scratch"
    scratch.mkdir(exist_ok=True)
    audio = Path(cfg.library.root) / "track.flac"
    shutil.copyfile(synth_container(scratch, ".flac"), audio)
    return audio


def test_a_tracklist_and_a_file_become_the_same_wanted_shape(tmp_path):
    rows = normalize.from_tracklist("Artist One - Title One\nArtist Two - Title Two\n")
    assert len(rows) == 2
    assert (rows[0].artist, rows[0].title) == ("Artist One", "Title One")
    audio = tmp_path / "song.flac"
    audio.write_bytes(b"fLaC")
    file_rows = normalize.from_audio_file(audio)
    assert len(file_rows) == 1
    assert file_rows[0].ref == str(audio.resolve())


def test_identification_only_downloads_nothing_and_writes_a_tracklist(tmp_path, monkeypatch):
    """A missing recognition key is reported before any spend, on both paths."""
    source = tmp_path / "set.mp3"
    source.write_bytes(b"ID3")
    called = []

    def fake_identifier(path: Path) -> tuple[Wanted, ...]:
        assert path == source
        called.append(path)
        return (Wanted(artist="A", title="One"), Wanted(artist="B", title="Two"))

    for identify in (pipeline.identify_only, recognize.identify):
        with pytest.raises(CratekitError) as excinfo:
            identify(source, identifier=fake_identifier)
        assert excinfo.value.cause.reason == "intake-recognition-unready"
    assert called == []
    monkeypatch.setattr(recognize.secrets, "exists", lambda name: True)
    # BOTH binaries, because the gate names both: ffmpeg carves and ffprobe
    # measures, and a build that could carve but not measure would spend
    # before it knew how much.
    monkeypatch.setattr(
        recognize.binaries,
        "find",
        lambda name: f"/usr/bin/{name}" if name in recognize.BINARIES else None,
    )
    result = pipeline.identify_only(source, identifier=fake_identifier)
    assert "A - One" in result.tracklist
    assert "B - Two" in result.tracklist
    assert result.rows[0].artist == "A"


def test_single_file_ingest_uses_no_network(tmp_path):
    cfg = _cfg(tmp_path)
    export = tmp_path / "fresh.xml"
    export.write_bytes(_fresh_xml())
    destination = Path(cfg.library.root) / "batch_inboxed.xml"
    result = pipeline.ingest_file(_audio(cfg), cfg=cfg, export=export, destination=destination)
    assert result.networked is False
    assert destination.is_file()
    body = destination.read_bytes()
    assert b"<TEMPO" not in body
    assert b'AverageBpm="0.00"' in body
    assert result.placed[0].location.startswith("file://localhost")


def test_slim_analysis_off_omits_key_and_bpm_from_the_name():
    rendered = naming.render_all(
        NameSpec(stem="Night Drive", suffix=".flac", title="Night Drive"), template=LOSSY_MARKED
    )
    assert rendered.filename == "Night Drive.flac"
    assert " - " not in rendered.filename
    assert rendered.title_tag == "Night Drive"
    assert rendered.library_name == rendered.title_tag


def test_strict_lossy_is_unacquired_and_lossy_allowed_requires_the_marker_on_all_three_surfaces():
    with pytest.raises(CratekitError) as excinfo:
        pipeline.acquire_lossy_or_refuse(policy=LosslessPolicy.STRICT, source_is_lossless=False)
    assert excinfo.value.cause.reason == "lossy-refused"
    marked = LosslessPolicy.ALLOW_LOSSY_MARKED
    assert pipeline.acquire_lossy_or_refuse(policy=marked, source_is_lossless=False) is True
    rendered = naming.render_all(
        NameSpec(stem="Title", suffix=".mp3", title="Title", lossy=True), template=LOSSY_MARKED
    )
    assert all("[MP3]" in name for name in (rendered.filename, rendered.title_tag, rendered.library_name))


def test_a_stub_export_is_refused(tmp_path):
    cfg = _cfg(tmp_path)
    stub = tmp_path / "run_synced.xml"
    stub.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\r\n<DJ_PLAYLISTS>\r\n  <COLLECTION>\r\n'
        '    <TRACK Name="identity"/>\r\n</COLLECTION>\r\n</DJ_PLAYLISTS>\r\n',
        encoding="utf-8",
    )
    with pytest.raises(CratekitError) as excinfo:
        pipeline.ingest_file(_audio(cfg), cfg=cfg, export=stub, destination=tmp_path / "out.xml")
    assert excinfo.value.cause.reason == "intake-export-is-stub"


def test_staging_files_are_refused(tmp_path):
    cfg = _cfg(tmp_path)
    trapped = Path(cfg.paths.download_staging) / "still-here.flac"
    trapped.write_bytes(b"fLaC")
    with pytest.raises(CratekitError) as excinfo:
        read_meta(trapped, cfg=cfg)
    assert excinfo.value.cause.reason == "intake-staging-refused"


def test_placement_uses_taxonomy_ids_not_display_names():
    placement = decide_placement({"genre": "", "energy": None}, taxonomy.default_taxonomy())
    assert placement is not None
    tree, bucket, sub = placement
    assert tree == "genre_energy" and bucket and sub
    assert "INBOX" not in (tree, bucket, sub)
