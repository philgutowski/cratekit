"""R-740: a landed track's library Name carries the head its file carries."""

from __future__ import annotations

import html
import re
import shutil
from pathlib import Path

import pytest

from cratekit.core import config, tags
from cratekit.core.cause import CratekitError
from cratekit.intake import ingest, landing, pipeline
from tests._containers import synth_container
from tests.test_landing import cfg as cfg
from tests.test_landing import silence as silence
from tests.xml_fixtures import _fresh_xml

HEADED = "01A - 112 - Ain't Gonna Hurt Nobody"


def _land(
    cfg: config.Config,
    silence: Path,
    tmp_path: Path,
    filename: str,
    *,
    batch: str = "2026-09-29_acquired",
    **fields: object,
) -> tuple[str, bytes, Path]:
    """Land one file, return its Name as written, the intake file, the target."""
    staged = Path(cfg.paths.download_staging) / filename
    shutil.copyfile(silence, staged)
    if fields:
        written = {"artist": "Probe", "genre": "Deep House", "energylevel": 7, **fields}
        assert tags.write_tags(staged, written) is True
    export = tmp_path / f"{batch}_fresh.xml"
    export.write_bytes(_fresh_xml())
    destination = Path(cfg.library.root) / f"{batch}_inboxed.xml"
    result = landing.apply(
        landing.plan(Path(cfg.paths.download_staging), cfg, batch),
        cfg=cfg,
        export=export,
        destination=destination,
    )
    assert len(result.placed) == 1
    body = destination.read_bytes()
    names = re.findall(rb'<TRACK TrackID="\d+" Name="([^"]*)"', body)
    assert len(names) == 1
    return html.unescape(names[0].decode()), body, result.moved[0].target


def _no_tempo(body: bytes) -> None:
    assert b"<TEMPO" not in body
    rows = re.findall(rb"<TRACK TrackID=[^>]*>", body)
    assert rows
    for row in rows:
        assert b'AverageBpm="0.00"' in row


@pytest.mark.parametrize(
    ("filename", "fields", "named", "tonality"),
    [
        (f"{HEADED}.flac", {"title": HEADED, "initialkey": "01A"}, HEADED, None),
        ("Body.flac", {"title": "08A - 124 - Body"}, "08A - 124 - Body", None),
        # The Name is what Reload Tags reads, so the title's head wins over the key tag.
        ("Body.flac", {"title": "08A - 124 - Body", "initialkey": "3B"}, "08A - 124 - Body", "3B"),
        ("Body.flac", {"title": "08A - 124 - Body", "initialkey": "Am"}, "08A - 124 - Body", "Am"),
        ("05B - 98 - Probe - Body.flac", {"title": "Body"}, "05B - 98 - Body", None),
        # With no head in the title the filename's is the file's head, kept whole.
        (
            "05B - 98 - Probe - Body.flac",
            {"title": "Body", "initialkey": "8A"},
            "05B - 98 - Body",
            "8A",
        ),
        ("Body.flac", {"title": "Body", "initialkey": "08A"}, "Body", None),
        # An acquired marker at the END of the stem is not doubled into a head.
        ("Body [MP3].flac", {"title": "Body"}, "Body", None),
        # A lossy file keeps its marker on all three surfaces.
        ("08A - 124 - [MP3] Body.flac", {"title": "08A - 124 - [MP3] Body"}, "08A - 124 - [MP3] Body", None),
    ],
)
def test_the_name_carries_the_head_and_nothing_invents_a_tempo(
    cfg, silence, tmp_path, filename, fields, named, tonality
):
    name, body, target = _land(cfg, silence, tmp_path, filename, **fields)
    assert name == named
    _no_tempo(body)
    if tonality:
        assert f'Tonality="{tonality}"'.encode() in body
    # The file is not touched: the head was read as text, never written back.
    assert target.name == filename
    assert tags.read_tag(target, "title") == fields["title"]


def test_a_second_landing_of_the_same_file_renders_the_same_name(cfg, silence, tmp_path):
    """A landed file carries its head everywhere; again, it is neither doubled nor lost."""
    first, _, target = _land(
        cfg, silence, tmp_path, "Body.flac", title="08A - 124 - Body", initialkey="08A"
    )
    second, body, _ = _land(
        cfg, target, tmp_path, "08A - 124 - Body.flac", batch="2026-09-30_acquired"
    )
    assert second == first == "08A - 124 - Body"
    _no_tempo(body)


def test_intake_file_names_its_track_from_the_same_head(cfg, silence, tmp_path):
    """``intake file`` reaches the same ``read_meta`` through ``ingest_file``."""
    audio = Path(cfg.library.root) / f"{HEADED}.flac"
    shutil.copyfile(silence, audio)
    assert tags.write_tags(audio, {"title": HEADED, "genre": "Deep House"}) is True
    export = tmp_path / "fresh.xml"
    export.write_bytes(_fresh_xml())
    destination = Path(cfg.library.root) / "one_inboxed.xml"
    pipeline.ingest_file(audio, cfg=cfg, export=export, destination=destination)
    body = destination.read_bytes()
    names = re.findall(rb'<TRACK TrackID="\d+" Name="([^"]*)"', body)
    assert [html.unescape(n.decode()) for n in names] == [HEADED]
    _no_tempo(body)


def test_intake_file_refuses_a_192_khz_flac_before_any_intake_file(cfg, tmp_path):
    """U1077: the one file is refused, naming itself and its rate; nothing is written."""
    (tmp_path / "hi").mkdir()
    audio = Path(cfg.library.root) / "Master.flac"
    shutil.copyfile(synth_container(tmp_path / "hi", ".flac", rate=192000), audio)
    export = tmp_path / "fresh.xml"
    export.write_bytes(_fresh_xml())
    destination = Path(cfg.library.root) / "one_inboxed.xml"
    with pytest.raises(CratekitError) as caught:
        pipeline.ingest_file(audio, cfg=cfg, export=export, destination=destination)
    cause = caught.value.cause
    assert cause.reason == "intake-list-unusable"
    assert "Master.flac" in cause.message and "192 kHz" in cause.message
    assert "not added to an intake file" in cause.message
    assert "intake file converts nothing" in cause.message
    assert not destination.exists()


def test_the_lossy_flag_reported_is_the_one_the_name_was_rendered_from(cfg, silence, tmp_path):
    headed = "08A - 124 - [MP3] Body"
    audio = Path(cfg.library.root) / f"{headed}.flac"
    shutil.copyfile(silence, audio)
    assert tags.write_tags(audio, {"title": headed}) is True
    meta = ingest.read_meta(audio, cfg=cfg)
    assert meta["name"] == headed
    assert meta["lossy"] is True
    bare = Path(cfg.library.root) / "Plain.flac"
    shutil.copyfile(silence, bare)
    assert tags.write_tags(bare, {"title": "08A - 124 - Plain"}) is True
    assert ingest.read_meta(bare, cfg=cfg)["lossy"] is False


#: What ``analyze run`` leaves on a file since U343: its measures and its mark,
#: and no head, title or key.
MEASURED = {"analyzed": "1", "energylevel": 6, "drift": "steady", "driftlevel": "0.4"}


@pytest.mark.parametrize(
    ("filename", "fields", "named"),
    [
        pytest.param("Probe - Body.flac", {"title": "Body", **MEASURED}, "Body", id="titled"),
        pytest.param("Probe - Body.flac", MEASURED, "Probe - Body", id="no-title-tag"),
        pytest.param(
            "Probe - Body.flac", {"title": "Body", "initialkey": "08A", **MEASURED}, "Body",
            id="a-provider-key-tag",
        ),
    ],
)
def test_a_title_analyze_run_measured_lands_as_its_title_tag_gives_it_with_no_head(
    cfg, silence, tmp_path, filename, fields, named
):
    """U343: the landing lands the title as the file's title tag gives it, the stem
    where there is none, with no head, as for any headless title; the key column is
    the key tag's alone, empty without one, until rekordbox analyses the row."""
    name, body, target = _land(cfg, silence, tmp_path, filename, **fields)
    assert name == named
    _no_tempo(body)
    assert target.name == filename
    meta = ingest.file_meta(target, cfg=cfg)
    assert meta["name"] == named
    assert meta["tonality"] == (fields.get("initialkey") or "")
