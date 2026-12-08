"""U1077: the hi res master when rekordbox exports its rate, CD quality otherwise.

rekordbox 7.3.0 exports FLAC, ALAC, WAV and AIFF only at 44.1, 48 and 96 kHz,
so a download reads the master's rate first and takes CD quality when it is
anything else, and nothing in Cratekit converts. Every client, stream and file
here is a stand in or a fixture; nothing reaches the provider.
"""

from __future__ import annotations

import json
import wave
from pathlib import Path

import pytest
from tidalapi.media import Quality

from cratekit import acquire
from cratekit.acquire import cli as acquire_cli
from cratekit.acquire import export_rates, streamrip, vendored
from cratekit.acquire.adapter import (
    CD_QUALITY,
    HI_RES,
    AdapterAuthFailed,
    AdapterBroken,
    AdapterSettings,
    Offer,
    TierChoice,
    TrackOutcome,
    TrackRequest,
    acquire_with_source,
)
from cratekit.core import config, jobs
from cratekit.core.config_schema import AcquisitionConfig
from cratekit.core.exit_codes import ExitCode
from tests._containers import synth_container
from tests.acquire_fakes import (
    FAKE_ADAPTER,
    FAKE_DECLARATION,
    FakeAdapter,
    FakeSource,
    Landing,
    Script,
    tidal_list,
)
from tests.cli_drive import drive
from tests.test_config import valid_data

#: The rates a master is found at, and the stream each takes.
TAKEN = (44100, 48000, 96000)
PASSED_OVER = (88200, 176400, 192000)


def wav_at(path: Path, rate: int, *, width: int = 3) -> Path:
    """A real WAV at ``rate`` hertz, 24 bit unless told otherwise."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(width)
        out.setframerate(rate)
        out.writeframes(b"\0" * width * 2 * 64)
    return path


# The rule


@pytest.mark.parametrize("rate", TAKEN)
def test_a_master_at_a_rate_rekordbox_exports_is_taken_at_hi_res(rate):
    assert vendored.choose_tier(rate) == TierChoice(tier=HI_RES, master_rate=rate)


@pytest.mark.parametrize(("rate", "said"), [(88200, "88.2 kHz"), (176400, "176.4 kHz"),
                                             (192000, "192 kHz")])
def test_a_master_at_any_other_rate_is_passed_over_for_cd_quality(rate, said):
    choice = vendored.choose_tier(rate)
    assert choice.tier == CD_QUALITY and choice.master_rate == rate
    assert choice.passed_over == f"the master was {said}"


def test_an_unread_rate_takes_cd_quality_and_says_why():
    choice = vendored.choose_tier(None, unread="the provider answered HTTPError: 500")
    assert choice == TierChoice(
        tier=CD_QUALITY,
        passed_over="the master's rate could not be read (the provider answered HTTPError: 500)",
    )


def test_a_choice_that_passes_the_master_over_must_say_why_and_only_then():
    with pytest.raises(ValueError, match="must say why"):
        TierChoice(tier=CD_QUALITY)
    with pytest.raises(ValueError, match="must say why"):
        TierChoice(tier=HI_RES, master_rate=96000, passed_over="no")
    with pytest.raises(ValueError, match="not a stream"):
        TierChoice(tier="lossy", passed_over="x")


def test_hi_res_is_the_default_quality_of_a_new_configuration():
    assert AcquisitionConfig().quality == "hi_res"


def test_streamrip_cannot_read_the_rate_first_so_hi_res_takes_cd_quality(tmp_path):
    settings = AdapterSettings(download_staging=tmp_path, quality="hi_res")
    assert streamrip.quality_tier(settings) == streamrip.QUALITY_TIERS["lossless"] == 2


# The vendored source, driven with a stand in client


class Stream:
    def __init__(self, rate) -> None:
        self.sample_rate = rate
        self.bit_depth = 24


class Track:
    def __init__(self, session: Session, key: str) -> None:
        self.session, self.key = session, key
        self.audio_quality = "HI_RES_LOSSLESS"

    def get_stream(self):
        session = self.session
        session.streamed_at.append(str(session.audio_quality))
        answer = session.streams[self.key]
        if isinstance(answer, BaseException):
            raise answer
        return Stream(answer)


class Session:
    """The client session: its quality, its tracks and every stream request."""

    def __init__(self, streams: dict[str, object]) -> None:
        self.streams = streams
        self.audio_quality = "HI_RES_LOSSLESS"
        self.streamed_at: list[str] = []
        self.looked_up: list[str] = []

    def track(self, key: str) -> Track:
        self.looked_up.append(key)
        return Track(self, key)


class Downloader:
    """The tool's downloader, recording each ``item`` call's keywords and the session's
    quality during it, and landing a real 16 bit 44.1 kHz WAV."""

    calls: list[dict] = []

    def __init__(self, *, tidal_obj=None, path_base, fn_logger, session=None, **_rest) -> None:
        self.path_base = Path(path_base)
        self.session = session

    def item(self, **kwargs):
        type(self).calls.append(dict(kwargs))
        quality = kwargs.get("quality_audio")
        if quality is not None:
            # As the tool's own ``adjust_quality_audio`` does, before its stream request.
            self.session.audio_quality = quality
        return True, str(wav_at(self.path_base / f"{kwargs['media_id']}.wav", 44100, width=2))


def source_over(tmp_path: Path, streams: dict[str, object], quality: str = "hi_res"):
    settings = AdapterSettings(download_staging=tmp_path / "staging", quality=quality)
    session = Session(streams)
    Downloader.calls = []

    def built(**kwargs):
        return Downloader(session=session, **kwargs)

    source = vendored._VendoredSource(
        settings, tmp_path / "token.json", session=session, downloader=built
    )
    return source, session, settings


def fetched(source, settings, key: str) -> Path:
    source.offer(TrackRequest(key=key))
    return source.fetch(TrackRequest(key=key), settings.download_staging)


@pytest.mark.parametrize("rate", TAKEN)
def test_a_master_rekordbox_exports_is_downloaded_at_hi_res(tmp_path, rate):
    source, session, settings = source_over(tmp_path, {"1": rate})
    fetched(source, settings, "1")
    (call,) = Downloader.calls
    assert call["quality_audio"] is Quality.hi_res_lossless
    assert session.streamed_at == ["HI_RES_LOSSLESS"]
    assert source.tier_of("1") == TierChoice(tier=HI_RES, master_rate=rate)


@pytest.mark.parametrize("rate", PASSED_OVER)
def test_a_master_rekordbox_cannot_export_is_downloaded_at_cd_quality(tmp_path, rate):
    source, session, settings = source_over(tmp_path, {"1": rate})
    fetched(source, settings, "1")
    (call,) = Downloader.calls
    assert call["quality_audio"] is Quality.high_lossless
    choice = source.tier_of("1")
    assert choice.tier == CD_QUALITY and choice.master_rate == rate


def test_the_probe_asks_the_offered_track_and_spends_one_stream_request(tmp_path):
    """One extra request a track: the offer's lookup is reused, not repeated."""
    source, session, settings = source_over(tmp_path, {"1": 96000})
    fetched(source, settings, "1")
    assert session.looked_up == ["1"]
    assert len(session.streamed_at) == 1


def test_the_session_keeps_its_own_quality_after_the_probe_and_the_download(tmp_path):
    """The session every fetch shares is put back, whichever stream was taken."""
    source, session, settings = source_over(tmp_path, {"1": 192000, "2": 96000})
    session.audio_quality = "SENTINEL"
    fetched(source, settings, "1")
    assert session.audio_quality == "SENTINEL"
    fetched(source, settings, "2")
    assert session.audio_quality == "SENTINEL"
    # And each stream request was asked at hi res, not at what stood before.
    assert session.streamed_at == ["HI_RES_LOSSLESS", "HI_RES_LOSSLESS"]


class ProviderRefused(Exception):
    """A provider answer that is neither a missing track nor a dead session."""


@pytest.mark.parametrize(
    "answer", [ProviderRefused("503 Service Unavailable"), "not a number", None, 0],
    ids=["refused", "text", "none", "zero"],
)
def test_a_stream_request_that_fails_falls_back_to_cd_quality_and_says_so(tmp_path, answer):
    source, _session, settings = source_over(tmp_path, {"1": answer})
    landed = fetched(source, settings, "1")
    assert landed.is_file(), "the track failed rather than falling back"
    (call,) = Downloader.calls
    assert call["quality_audio"] is Quality.high_lossless
    choice = source.tier_of("1")
    assert choice.tier == CD_QUALITY and choice.master_rate is None
    assert choice.passed_over.startswith("the master's rate could not be read (")


def test_a_rate_limit_on_the_probe_is_not_answered_with_a_second_request(tmp_path):
    """The pool's backoff owns a rate limit; a download at CD quality would be another call."""
    from tidalapi.exceptions import TooManyRequests

    source, _session, settings = source_over(tmp_path, {"1": TooManyRequests("429")})
    source.offer(TrackRequest(key="1"))
    with pytest.raises(TooManyRequests):
        source.fetch(TrackRequest(key="1"), settings.download_staging)
    assert Downloader.calls == []


def test_a_dead_session_on_the_probe_ends_the_run(tmp_path):
    source, _session, settings = source_over(
        tmp_path, {"1": RuntimeError("401 Unauthorized: the OAuth token is invalid")}
    )
    source.offer(TrackRequest(key="1"))
    with pytest.raises(AdapterAuthFailed):
        source.fetch(TrackRequest(key="1"), settings.download_staging)
    assert Downloader.calls == []


def test_a_defect_on_the_probe_is_raised_as_one_not_hidden_as_cd_quality(tmp_path):
    source, _session, settings = source_over(tmp_path, {"1": TypeError("a bug")})
    source.offer(TrackRequest(key="1"))
    with pytest.raises(AdapterBroken, match="defect"):
        source.fetch(TrackRequest(key="1"), settings.download_staging)


def test_lossless_calls_the_tool_exactly_as_before_and_asks_for_no_stream(tmp_path):
    source, session, settings = source_over(tmp_path, {}, quality="lossless")
    fetched(source, settings, "1")
    (call,) = Downloader.calls
    assert "quality_audio" not in call
    assert set(call) == {"file_template", "media_id", "media_type"}
    assert session.streamed_at == []
    assert source.tier_of("1") is None


def test_the_reference_loop_carries_the_choice_onto_the_result(tmp_path):
    source, _session, settings = source_over(tmp_path, {"1": 192000, "2": 48000})
    result = acquire_with_source(
        adapter="vendored", source=source, settings=settings,
        requests=[TrackRequest(key="1"), TrackRequest(key="2")],
    )
    tiers = {one.key: one.tier for one in result.results}
    assert tiers["1"] == TierChoice(CD_QUALITY, 192000, "the master was 192 kHz")
    assert tiers["2"] == TierChoice(HI_RES, 48000)
    assert {one.outcome for one in result.results} == {TrackOutcome.ACQUIRED}


def test_a_source_that_chooses_nothing_leaves_the_result_without_a_choice(tmp_path):
    class Plain:
        def authenticate(self):
            return None

        def offer(self, request):
            return Offer(lossless=True)

        def fetch(self, request, destination):
            return wav_at(destination / "x.wav", 44100)

    settings = AdapterSettings(download_staging=tmp_path)
    result = acquire_with_source(
        adapter="x", source=Plain(), settings=settings, requests=[TrackRequest(key="1")]
    )
    assert result.results[0].tier is None


# The record and the report


def test_the_report_counts_both_outcomes_and_why():
    records = [
        {"tier": HI_RES, "master_rate": 96000, "passed_over": ""},
        {"tier": HI_RES, "master_rate": 44100, "passed_over": ""},
        {"tier": CD_QUALITY, "master_rate": 192000, "passed_over": "the master was 192 kHz"},
        {"tier": CD_QUALITY, "master_rate": 192000, "passed_over": "the master was 192 kHz"},
        {"tier": CD_QUALITY, "master_rate": 88200, "passed_over": "the master was 88.2 kHz"},
    ]
    assert acquire_cli.quality_sentence(records) == (
        "2 hi res, 2 at CD quality because the master was 192 kHz, "
        "1 at CD quality because the master was 88.2 kHz"
    )


def test_a_run_that_chose_no_stream_says_nothing_and_an_unreadable_record_is_counted():
    assert acquire_cli.quality_sentence([]) == ""
    said = acquire_cli.quality_sentence([{"unreadable": "x"}, {"tier": HI_RES}])
    assert said == "1 hi res, 1 whose stream was recorded unreadably"


@pytest.fixture
def library(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "library"
    (root / "Music").mkdir(parents=True)
    (root / "db").mkdir(parents=True)
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(root))
    built = config.from_dict(
        valid_data(
            root, profile={"name": "full"},
            acquisition={"adapter": FAKE_ADAPTER, "pacing_delay_s": 0.0},
        )
    )
    config.save(built)
    config.reset_cache()
    return root


@pytest.fixture
def script(monkeypatch) -> Script:
    fresh = Script()
    monkeypatch.setitem(acquire.ADAPTERS, FAKE_ADAPTER, FAKE_DECLARATION)
    monkeypatch.setattr(FakeAdapter, "script", fresh)
    monkeypatch.setattr(acquire_cli, "_SLEEP", lambda _delay: None)
    return fresh


def test_a_download_records_each_tracks_stream_and_reports_the_sum(library, script, monkeypatch):
    """Driven through the verb: the choice is written per item and summed in the report."""
    chosen = {
        "1": TierChoice(HI_RES, 96000),
        "2": TierChoice(CD_QUALITY, 192000, "the master was 192 kHz"),
        "3": TierChoice(HI_RES, 44100),
    }
    monkeypatch.setattr(FakeSource, "tier_of", lambda _self, key: chosen[key], raising=False)
    script.landings = {key: Landing() for key in chosen}
    listed = library / "list.json"
    listed.write_text(tidal_list([(key, "A", f"T{key}") for key in chosen]))
    code, envelope = drive(["acquire", "download", str(listed)])
    assert code == int(ExitCode.OK), envelope
    job_id = envelope["data"]["job_id"]
    code, envelope = drive(["acquire", "download", "--job", job_id])
    assert code == int(ExitCode.OK), envelope
    said = "2 hi res, 1 at CD quality because the master was 192 kHz"
    assert envelope["data"]["progress"].get("quality") == said, envelope

    with jobs.open_store() as store:
        job = jobs.get(store, job_id)
        read = acquire_cli.read_download(store, job)
        held = jobs.items(store, job_id)
    assert acquire_cli.quality_sentence(read.quality) == said
    by_item = {record["item_id"]: record for record in read.quality}
    assert by_item["2"] == {
        "item_id": "2", "tier": CD_QUALITY, "master_rate": 192000,
        "passed_over": "the master was 192 kHz",
    }
    (two,) = [item for item in held if item.item_id == "2"]
    on_disk = json.loads(acquire_cli.quality_path(job_id, two.ordinal).read_text())
    assert on_disk["master_rate"] == 192000


def test_a_lossless_download_writes_no_record_and_reports_no_quality(library, script):
    script.landings = {"1": Landing()}
    listed = library / "list.json"
    listed.write_text(tidal_list([("1", "A", "T")]))
    _code, envelope = drive(["acquire", "download", str(listed)])
    job_id = envelope["data"]["job_id"]
    code, envelope = drive(["acquire", "download", "--job", job_id])
    assert code == int(ExitCode.OK), envelope
    assert "quality" not in envelope["data"]["progress"]
    assert not (config.state_path(acquire_cli.QUALITY_KEY) / job_id).exists()


def test_a_record_that_cannot_be_read_is_counted_not_dropped(tmp_path):
    job_id = "job-unreadable"
    item = jobs.Item(job_id=job_id, item_id="9", ordinal=3, state=jobs.ItemState.DONE)
    acquire_cli.write_quality(job_id, item, TierChoice(HI_RES, 96000))
    acquire_cli.quality_path(job_id, 3).write_text("{ not json")
    (record,) = acquire_cli.read_quality(job_id, [item])
    assert record["item_id"] == "9" and "unreadable" in record


# The rate a file is at, read off the file


@pytest.mark.parametrize("rate", (*TAKEN, *PASSED_OVER))
def test_a_wav_is_read_at_its_own_rate(tmp_path, rate):
    path = wav_at(tmp_path / f"a{rate}.wav", rate)
    assert export_rates.file_rate(path) == rate
    expected = None if rate in TAKEN else rate
    assert export_rates.unexportable_rate(path) == expected


def test_a_flac_is_read_at_its_own_rate(tmp_path):
    path = synth_container(tmp_path, ".flac", rate=192000)
    assert export_rates.unexportable_rate(path) == 192000
    assert export_rates.unexportable_rate(synth_container(tmp_path, ".flac")) is None


def test_a_file_whose_rate_cannot_be_read_is_not_held(tmp_path):
    junk = tmp_path / "junk.flac"
    junk.write_bytes(b"not a flac stream at all")
    assert export_rates.file_rate(junk) is None
    assert export_rates.unexportable_rate(junk) is None


def test_an_mp3_is_not_held_to_the_lossless_list(tmp_path):
    """The export dialog limits FLAC, ALAC, WAV and AIFF; the rate is not even read."""
    odd = wav_at(tmp_path / "a.wav", 32000)
    renamed = odd.rename(tmp_path / "a.mp3")
    assert export_rates.unexportable_rate(renamed) is None


def test_the_held_sentence_names_the_file_its_rate_and_the_remedy():
    said = export_rates.held_sentence("Track.flac", 192000)
    assert "Track.flac" in said and "192 kHz" in said
    assert "44.1 kHz, 48 kHz and 96 kHz" in said
    assert "left in staging" in said and "converts nothing" in said


def test_the_survey_names_each_stored_row_rekordbox_would_refuse():
    stored = export_rates.survey(
        [
            ("Kept", "/m/kept.flac", 96000),
            ("Hi", "/m/hi.flac", 192000),
            ("Odd", "/m/odd.aiff", 88200.0),
            ("Waiting", "/m/waiting.wav", 0),
            ("Unknown", "/m/unknown.m4a", None),
            ("Lossy", "/m/lossy.mp3", 22050),
            ("Edge", "/m/edge.wav", 44100),
        ]
    )
    assert stored.held == (("Hi", "/m/hi.flac", 192000), ("Odd", "/m/odd.aiff", 88200))
    assert stored.scanned == 6 and stored.unread == 2
