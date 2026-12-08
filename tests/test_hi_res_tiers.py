"""U1077: the hi res master when rekordbox exports its rate, CD quality otherwise.

rekordbox 7.3.0 exports FLAC, ALAC, WAV and AIFF only at 44.1, 48 and 96 kHz,
so a download reads the master's rate first and takes CD quality when it is
anything else, and nothing in Cratekit converts. Every client, stream and file
here is a stand in or a fixture; nothing reaches the provider.
"""

from __future__ import annotations

import json
import subprocess
import wave
from pathlib import Path
from types import SimpleNamespace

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
    InvocationOutcome,
    Offer,
    StreamRefused,
    TierChoice,
    TrackOutcome,
    TrackRequest,
    acquire_with_source,
)
from cratekit.core import config, jobs
from cratekit.core.config_schema import AcquisitionConfig
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import convert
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
        #: Answer this many lookups, then refuse every one with a 401, or None for all.
        self.lookups_answered: int | None = None

    def track(self, key: str) -> Track:
        self.looked_up.append(key)
        if self.lookups_answered is not None and len(self.looked_up) > self.lookups_answered:
            raise ProviderRefused(f"401 Client Error: Unauthorized for url: .../tracks/{key}")
        return Track(self, key)


class Downloader:
    """The tool's downloader, recording each ``item`` call's keywords and the session's
    quality during it, and landing a real 16 bit 44.1 kHz WAV."""

    calls: list[dict] = []
    #: Tracks whose download the provider refuses with a 401 (R-927).
    refused: set[str] = set()

    def __init__(self, *, tidal_obj=None, path_base, fn_logger, session=None, **_rest) -> None:
        self.path_base = Path(path_base)
        self.session = session

    def item(self, **kwargs):
        type(self).calls.append(dict(kwargs))
        quality = kwargs.get("quality_audio")
        if quality is not None:
            # As the tool's own ``adjust_quality_audio`` does, before its stream request.
            self.session.audio_quality = quality
        if kwargs["media_id"] in type(self).refused:
            raise unlicensed()
        return True, str(wav_at(self.path_base / f"{kwargs['media_id']}.wav", 44100, width=2))


def source_over(tmp_path: Path, streams: dict[str, object], quality: str = "hi_res"):
    settings = AdapterSettings(download_staging=tmp_path / "staging", quality=quality)
    session = Session(streams)
    Downloader.calls = []
    Downloader.refused = set()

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
    "answer", [ProviderRefused("503 Service Unavailable"), "not a number", None, 0, True],
    ids=["refused", "text", "none", "zero", "bool"],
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


def unlicensed() -> RuntimeError:
    """The provider's answer to a stream the account may not have, a dead session's 401."""
    return RuntimeError(
        "401 Client Error: Unauthorized for url: .../tracks/1/playbackinfopostpaywall"
    )


def test_a_refused_probe_with_no_lookup_before_it_ends_the_run(tmp_path):
    """Nothing on this source proved the session alive, so a 401 is the session's."""
    source, _session, settings = source_over(tmp_path, {"1": unlicensed()})
    with pytest.raises(AdapterAuthFailed):
        source.fetch(TrackRequest(key="1"), settings.download_staging)
    assert Downloader.calls == []


def test_a_hi_res_stream_refused_after_its_lookup_takes_cd_quality_and_says_why(tmp_path):
    """R-927 on the probe: the track lands at CD quality and the next at hi res."""
    source, _session, settings = source_over(tmp_path, {"1": unlicensed(), "2": 96000})
    assert fetched(source, settings, "1").is_file()
    assert fetched(source, settings, "2").is_file()
    first, second = Downloader.calls
    assert first["quality_audio"] is Quality.high_lossless
    assert second["quality_audio"] is Quality.hi_res_lossless
    assert source.tier_of("1") == TierChoice(
        CD_QUALITY, None, "the master's rate could not be read (the hi res stream was refused)"
    )
    assert source.tier_of("2") == TierChoice(HI_RES, 96000)


def test_a_track_refused_at_hi_res_and_again_at_cd_quality_is_declined(tmp_path):
    """R-2566: each refusal asks its own confirming lookup, so the session answering
    both declines the track, and the next lands at hi res."""
    source, session, settings = source_over(tmp_path, {"1": unlicensed(), "2": 96000})
    Downloader.refused = {"1"}
    source.offer(TrackRequest(key="1"))
    with pytest.raises(StreamRefused, match="may not stream it"):
        source.fetch(TrackRequest(key="1"), settings.download_staging)
    # The offer's lookup, then one confirming lookup for each refusal.
    assert session.looked_up == ["1", "1", "1"]
    assert fetched(source, settings, "2").is_file()
    assert source.tier_of("2") == TierChoice(HI_RES, 96000)


def test_a_second_refusal_whose_confirming_lookup_is_refused_is_a_dead_session(tmp_path):
    """R-2566: the session died between the probe and the download, so it is the session's."""
    source, session, settings = source_over(tmp_path, {"1": unlicensed()})
    Downloader.refused = {"1"}
    session.lookups_answered = 2
    source.offer(TrackRequest(key="1"))
    with pytest.raises(AdapterAuthFailed):
        source.fetch(TrackRequest(key="1"), settings.download_staging)
    assert session.looked_up == ["1", "1", "1"]
    # And the refusal is remembered: the next track asks nothing.
    with pytest.raises(AdapterAuthFailed):
        source.offer(TrackRequest(key="2"))
    assert session.looked_up == ["1", "1", "1"]


@pytest.mark.parametrize("quality", ["hi_res", "lossless"])
def test_one_refused_download_is_that_tracks_and_the_rest_of_the_run_lands(tmp_path, quality):
    """R-927 on the download: skipped as permanently unavailable, the run ends ok."""
    source, _session, settings = source_over(tmp_path, {"1": 96000, "2": 96000}, quality)
    Downloader.refused = {"1"}
    result = acquire_with_source(
        adapter="vendored", source=source, settings=settings,
        requests=[TrackRequest(key="1"), TrackRequest(key="2")],
    )
    assert result.outcome is InvocationOutcome.OK
    refused, landed = result.results
    assert refused.outcome is TrackOutcome.UNAVAILABLE_PERMANENT
    assert "may not stream it" in refused.detail and refused.remedy is None
    assert landed.outcome is TrackOutcome.ACQUIRED


def test_a_refused_hi_res_and_cd_stream_declines_the_track_and_the_run_lands(tmp_path):
    """R-2566 through the invocation: the track named as refused, the rest acquired."""
    source, _session, settings = source_over(tmp_path, {"1": unlicensed(), "2": 96000})
    Downloader.refused = {"1"}
    result = acquire_with_source(
        adapter="vendored", source=source, settings=settings, alternatives=("streamrip",),
        requests=[TrackRequest(key="1"), TrackRequest(key="2")],
    )
    assert result.outcome is InvocationOutcome.OK
    refused, landed = result.results
    assert refused.outcome is TrackOutcome.UNAVAILABLE_PERMANENT
    assert "may not stream it" in refused.detail and refused.remedy is None
    assert landed.outcome is TrackOutcome.ACQUIRED


def test_a_refused_hi_res_and_cd_stream_with_a_refused_lookup_is_auth_failed(tmp_path):
    source, session, settings = source_over(tmp_path, {"1": unlicensed(), "2": 96000})
    Downloader.refused = {"1"}
    session.lookups_answered = 2
    result = acquire_with_source(
        adapter="vendored", source=source, settings=settings, alternatives=("streamrip",),
        requests=[TrackRequest(key="1"), TrackRequest(key="2")],
    )
    assert result.outcome is InvocationOutcome.AUTH_FAILED
    assert result.results == ()


def test_a_defect_on_the_probe_is_raised_as_one_not_hidden_as_cd_quality(tmp_path):
    source, _session, settings = source_over(tmp_path, {"1": TypeError("a bug")})
    source.offer(TrackRequest(key="1"))
    with pytest.raises(AdapterBroken, match="defect"):
        source.fetch(TrackRequest(key="1"), settings.download_staging)


def test_a_refusal_of_this_products_own_on_the_probe_is_raised_not_hidden(tmp_path):
    """A cause this product raised (a binding, a gate) is never read as an unread rate."""
    from cratekit.core.cause import CratekitError, refuse

    ours = refuse("internal-error", "a refusal of the product's own", origin=("test",))
    source, _session, settings = source_over(tmp_path, {"1": ours})
    source.offer(TrackRequest(key="1"))
    with pytest.raises(CratekitError, match="the product's own"):
        source.fetch(TrackRequest(key="1"), settings.download_staging)
    assert Downloader.calls == []


class ParkingGate:
    """The provider gate after a park the client swallowed: asked again, it raises it."""

    def __init__(self, park: BaseException, *, at: int) -> None:
        self.park, self.at, self.asked = park, at, 0

    def raise_if_parked(self) -> None:
        self.asked += 1
        if self.asked >= self.at:
            raise self.park


@pytest.mark.parametrize(("answer", "at"), [(ProviderRefused("the gate tripped"), 1), (96000, 1)],
                         ids=["inside-the-failure", "after-an-answer"])
def test_a_park_met_by_the_probe_parks_the_track_rather_than_take_cd_quality(
    tmp_path, answer, at
):
    from cratekit.core.cause import CratekitError, refuse

    park = refuse("provider-blocked", "the provider is cooling down", origin=("test",))
    source, _session, settings = source_over(tmp_path, {"1": answer})
    source._gate = ParkingGate(park, at=at)
    source.offer(TrackRequest(key="1"))
    with pytest.raises(CratekitError, match="cooling down"):
        source.fetch(TrackRequest(key="1"), settings.download_staging)
    assert Downloader.calls == []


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


def test_the_report_counts_refused_hi_res_streams_among_cd_quality():
    refused = vendored.choose_tier(None, unread=vendored.PROBE_REFUSED).to_json()
    records = [{"tier": HI_RES}, refused, refused]
    assert acquire_cli.quality_sentence(records) == (
        "1 hi res, 2 at CD quality because the master's rate could not be read "
        "(the hi res stream was refused)"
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
    assert export_rates.held_rate(path) == expected


def test_a_flac_is_read_at_its_own_rate(tmp_path):
    path = synth_container(tmp_path, ".flac", rate=192000)
    assert export_rates.held_rate(path) == 192000
    assert export_rates.held_rate(synth_container(tmp_path, ".flac")) is None


def test_a_file_whose_rate_cannot_be_read_is_held_as_unread(tmp_path):
    """It cannot be shown exportable, so it does not land unasked (U1077)."""
    junk = tmp_path / "junk.flac"
    junk.write_bytes(b"not a flac stream at all")
    assert export_rates.file_rate(junk) is None
    assert export_rates.held_rate(junk) == export_rates.UNREAD
    said = export_rates.held_sentence(junk.name, export_rates.UNREAD)
    assert "junk.flac has a sample rate that could not be read" in said


def test_an_mp3_is_not_held_to_the_lossless_list(tmp_path):
    """The export dialog limits FLAC, ALAC, WAV and AIFF; the rate is not even read."""
    odd = wav_at(tmp_path / "a.wav", 32000)
    renamed = odd.rename(tmp_path / "a.mp3")
    assert export_rates.held_rate(renamed) is None


def test_an_aac_m4a_is_not_held_and_an_alac_one_is(tmp_path):
    aac = tmp_path / "aac.m4a"
    alac = tmp_path / "alac.m4a"
    for out, codec in ((aac, "aac"), (alac, "alac")):
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
             "anullsrc=r=32000:cl=stereo", "-t", "1", "-c:a", codec, str(out)],
            check=True,
        )
    assert export_rates.held_rate(aac) is None
    assert export_rates.held_rate(alac) == 32000


def test_the_held_sentence_names_the_file_its_rate_and_the_remedy():
    said = export_rates.held_sentence("Track.flac", 192000)
    assert "Track.flac is encoded at 192 kHz" in said
    assert "44.1 kHz, 48 kHz and 96 kHz" in said
    assert "could not be converted" in said and "left in staging" in said


# The last resort: a staged file with no other copy is converted at landing


def tone(path: Path, rate: int, *, codec: tuple[str, ...], seconds: float = 2.5) -> Path:
    """A real file of a tone at ``rate``, so a resampler has something to keep."""
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
         f"sine=frequency=440:sample_rate={rate}:duration={seconds}", "-ac", "2", *codec,
         str(path)],
        check=True,
    )
    return path


FLAC_24 = ("-c:a", "flac", "-sample_fmt", "s32")
WAV_24 = ("-c:a", "pcm_s24le")


def staging_cfg(tmp_path: Path) -> SimpleNamespace:
    """The two settings a conversion reads: download staging and the library root."""
    return SimpleNamespace(
        paths=SimpleNamespace(download_staging=str(tmp_path / "staging")),
        library=SimpleNamespace(root=str(tmp_path / "library")),
    )


def tagged_flac(path: Path, rate: int) -> Path:
    from mutagen.flac import FLAC, Picture

    tone(path, rate, codec=FLAC_24)
    handle = FLAC(path)
    handle["title"] = "Master"
    handle["artist"] = "Probe"
    handle["comment"] = ["first", "second"]
    picture = Picture()
    picture.type, picture.mime, picture.data = 3, "image/png", b"\x89PNG cover bytes"
    handle.add_picture(picture)
    handle.save()
    return path


@pytest.mark.parametrize(("rate", "target"), [
    (192000, 96000), (176400, 96000), (88200, 48000), (32000, 44100), (22050, 44100),
    (47000, 44100), (50000, 48000),
])
def test_a_file_is_converted_to_the_highest_exportable_rate_below_its_own(rate, target):
    assert convert.target_rate(rate) == target


def test_a_hand_dropped_192_khz_flac_becomes_96_khz_with_its_tags_pictures_and_length(
    tmp_path,
):
    from mutagen.flac import FLAC

    cfg = staging_cfg(tmp_path)
    staged = tagged_flac(tmp_path / "staging" / "Master.flac", 192000)
    before = FLAC(staged)
    tags, pictures, length = list(before.tags), before.pictures, before.info.length

    done = convert.convert_folder(staged.parent, cfg)

    (one,) = done.converted
    assert (one.from_rate, one.to_rate) == (192000, 96000) and done.failed == ()
    after = FLAC(staged)
    assert after.info.sample_rate == 96000 and after.info.bits_per_sample == 24
    assert list(after.tags) == tags
    assert [p.data for p in after.pictures] == [p.data for p in pictures]
    assert abs(after.info.length - length) <= 0.001
    # No tempo was written that was not there.
    assert not {key.lower() for key, _ in after.tags} & {"bpm", "tbpm", "tempo"}
    kept = tmp_path / "staging" / convert.ORIGINALS_DIRNAME / "Master.flac"
    assert one.original == kept and FLAC(kept).info.sample_rate == 192000
    assert "converted from 192 kHz to 96 kHz" in one.sentence()


def test_an_88_2_khz_file_becomes_48_khz(tmp_path):
    from mutagen.flac import FLAC

    staged = tone(tmp_path / "staging" / "Odd.flac", 88200, codec=FLAC_24)
    done = convert.convert_folder(staged.parent, staging_cfg(tmp_path))
    assert [(one.from_rate, one.to_rate) for one in done.converted] == [(88200, 48000)]
    assert FLAC(staged).info.sample_rate == 48000


def test_a_wav_keeps_its_container_and_every_id3_frame(tmp_path):
    from mutagen.id3 import APIC, TIT2, TXXX
    from mutagen.wave import WAVE

    staged = tone(tmp_path / "staging" / "Set.wav", 176400, codec=WAV_24)
    handle = WAVE(staged)
    handle.add_tags()
    handle.tags.add(TIT2(encoding=3, text="Set"))
    handle.tags.add(TXXX(encoding=3, desc="ENERGY", text="7"))
    handle.tags.add(APIC(encoding=3, mime="image/png", type=3, desc="cover", data=b"png"))
    handle.save(v2_version=3)
    frames = sorted(WAVE(staged).tags.keys())

    done = convert.convert_folder(staged.parent, staging_cfg(tmp_path))

    assert [one.to_rate for one in done.converted] == [96000]
    after = WAVE(staged)
    assert after.info.sample_rate == 96000 and after.info.bits_per_sample == 24
    assert sorted(after.tags.keys()) == frames
    assert after.tags.version[1] == 3


@pytest.mark.parametrize("rate", TAKEN)
def test_a_file_at_an_exportable_rate_is_left_byte_identical(tmp_path, rate):
    staged = tone(tmp_path / "staging" / "Kept.flac", rate, codec=FLAC_24)
    before = staged.read_bytes()
    done = convert.convert_folder(staged.parent, staging_cfg(tmp_path))
    assert not done
    assert staged.read_bytes() == before
    assert not (staged.parent / convert.ORIGINALS_DIRNAME).exists()


def test_a_tidal_track_taken_at_cd_quality_is_never_converted(tmp_path):
    """The download chose LOSSLESS for a 192 kHz master, so 44.1 kHz landed: nothing to do."""
    staged = wav_at(tmp_path / "staging" / "123.wav", 44100, width=2)
    before = staged.read_bytes()
    assert not convert.convert_folder(staged.parent, staging_cfg(tmp_path))
    assert staged.read_bytes() == before


class Failing:
    """An ffmpeg that fails, as one meeting a file it cannot decode."""

    def __call__(self, argv):
        return subprocess.CompletedProcess(argv, 1, "", "Invalid data found when processing input")


def test_a_failed_conversion_leaves_the_file_as_it_was_and_says_why(tmp_path):
    staged = tone(tmp_path / "staging" / "Master.flac", 192000, codec=FLAC_24)
    before = staged.read_bytes()
    done = convert.convert_folder(staged.parent, staging_cfg(tmp_path), runner=Failing())
    (left,) = done.failed
    assert "ffmpeg could not convert it" in left.why and "Invalid data" in left.why
    assert staged.read_bytes() == before
    assert sorted(p.name for p in staged.parent.iterdir()) == ["Master.flac"]
    (warning,) = done.warnings()
    assert warning["code"] == convert.NOT_CONVERTED_WARNING


def test_a_conversion_whose_tags_do_not_read_back_is_discarded(tmp_path, monkeypatch):
    staged = tagged_flac(tmp_path / "staging" / "Master.flac", 192000)
    before = staged.read_bytes()
    monkeypatch.setattr(convert, "_copy_tags", lambda _source, _target: None)
    (left,) = convert.convert_folder(staged.parent, staging_cfg(tmp_path)).failed
    assert "tags did not read back" in left.why
    assert staged.read_bytes() == before
    assert sorted(p.name for p in staged.parent.iterdir()) == ["Master.flac"]


def test_no_ffmpeg_leaves_the_file_and_names_it(tmp_path):
    from cratekit.core import binaries

    staged = tone(tmp_path / "staging" / "Master.flac", 192000, codec=FLAC_24)

    def missing(name):
        raise binaries.BinaryNotFound(
            f"{name} is not installed", binary=name, remedy=binaries.Remedy.INSTALL_BINARY
        )

    (left,) = convert.convert_folder(
        staged.parent, staging_cfg(tmp_path), resolve=missing
    ).failed
    assert "ffmpeg, which converts it, could not be found" in left.why


def test_an_original_already_kept_under_the_name_is_never_replaced(tmp_path):
    staged = tone(tmp_path / "staging" / "Master.flac", 192000, codec=FLAC_24)
    kept = staged.parent / convert.ORIGINALS_DIRNAME / "Master.flac"
    kept.parent.mkdir()
    kept.write_bytes(b"an earlier original")
    (left,) = convert.convert_folder(staged.parent, staging_cfg(tmp_path)).failed
    assert "already holds an original" in left.why
    assert kept.read_bytes() == b"an earlier original"


def test_an_alac_or_unreadable_file_is_left_and_said(tmp_path):
    alac = tmp_path / "staging" / "Alac.m4a"
    alac.parent.mkdir(parents=True)
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=192000:cl=stereo",
         "-t", "1", "-c:a", "alac", str(alac)],
        check=True,
    )
    (tmp_path / "staging" / "Junk.flac").write_bytes(b"not a flac stream at all")
    done = convert.convert_folder(alac.parent, staging_cfg(tmp_path))
    why = {one.name: one.why for one in done.failed}
    assert "not converted here" in why["Alac.m4a"]
    assert "could not be read" in why["Junk.flac"]


def test_a_folder_the_library_owns_is_never_converted_in(tmp_path):
    cfg = staging_cfg(tmp_path)
    owned = tone(tmp_path / "library" / "Music" / "Master.flac", 192000, codec=FLAC_24)
    before = owned.read_bytes()
    assert not convert.convert_folder(owned.parent, cfg)
    assert owned.read_bytes() == before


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


# Round two: what a conversion carries, and what its read back refuses


def test_a_wavs_riff_info_and_an_aiffs_text_chunks_are_carried_byte_for_byte(tmp_path):
    staged = tmp_path / "staging"
    tone(staged / "Info.wav", 192000, codec=("-metadata", "comment=hello", "-metadata",
                                            "copyright=me", *WAV_24))
    tone(staged / "Text.aiff", 192000, codec=("-metadata", "title=T", "-metadata",
                                             "comment=A", "-c:a", "pcm_s24be"))
    before = {name: convert._text_chunks(staged / name) for name in ("Info.wav", "Text.aiff")}
    assert all(before.values())

    done = convert.convert_folder(staged, staging_cfg(tmp_path))

    assert sorted(one.name for one in done.converted) == ["Info.wav", "Text.aiff"]
    for name, chunks in before.items():
        assert convert._text_chunks(staged / name) == chunks
        assert export_rates.file_rate(staged / name) == 96000


@pytest.mark.parametrize(("name", "codec", "said"), [
    ("Bext.wav", ("-write_bext", "1", "-metadata", "description=d", *WAV_24), "'bext'"),
    ("Lead.flac", FLAC_24, "an ID3 tag before its FLAC stream"),
])
def test_a_file_carrying_what_a_conversion_would_lose_is_left_and_said(
    tmp_path, name, codec, said
):
    staged = tone(tmp_path / "staging" / name, 192000, codec=codec)
    if name == "Lead.flac":
        staged.write_bytes(b"ID3\x04\x00\x00\x00\x00\x00\x00" + staged.read_bytes())
    before = staged.read_bytes()
    (left,) = convert.convert_folder(staged.parent, staging_cfg(tmp_path)).failed
    assert said in left.why and "would lose" in left.why
    assert staged.read_bytes() == before


class Rewriting:
    """A real ffmpeg run with one argument changed, as an encoder that misbehaves."""

    def __init__(self, change) -> None:
        self.change = change

    def __call__(self, argv):
        return convert._run(self.change(list(argv)))


def _rate(argv):
    at = argv.index("-ar")
    argv[at + 1] = "88200"
    return argv


def _short(argv):
    return [*argv[:-1], "-t", "1.2", argv[-1]]


def _fifty_ms_short(argv):
    """2.45 s of a 2.5 s file: past the millisecond, inside a looser tenth of a second."""
    return [*argv[:-1], "-t", "2.45", argv[-1]]


def _sixteen(argv):
    at = argv.index("-sample_fmt")
    return [*argv[:at], "-sample_fmt", "s16", *argv[at + 4:]]


@pytest.mark.parametrize(("change", "said"), [
    (_rate, "reads at 88200 Hz, not 96000"),
    (_short, "ms longer or shorter"),
    (_fifty_ms_short, "50.0 ms longer or shorter"),
    (_sixteen, "is 16 bit, not 24"),
], ids=["rate", "length", "fifty-ms", "bits"])
def test_a_conversion_that_does_not_read_back_as_asked_is_discarded(tmp_path, change, said):
    staged = tagged_flac(tmp_path / "staging" / "Master.flac", 192000)
    before = staged.read_bytes()
    done = convert.convert_folder(staged.parent, staging_cfg(tmp_path), runner=Rewriting(change))
    (left,) = done.failed
    assert said in left.why
    assert staged.read_bytes() == before
    assert sorted(p.name for p in staged.parent.iterdir()) == ["Master.flac"]


def test_the_resampler_is_the_filter_of_the_conversion_by_hand(tmp_path):
    seen = []

    def watching(argv):
        seen.append(list(argv))
        return convert._run(argv)

    staged = tone(tmp_path / "staging" / "Master.flac", 192000, codec=FLAC_24)
    convert.convert_folder(staged.parent, staging_cfg(tmp_path), runner=watching)
    (argv,) = seen
    assert argv[argv.index("-af") + 1] == (
        "aresample=filter_size=256:phase_shift=20:cutoff=0.97:dither_method=triangular"
    )
    assert argv[argv.index("-map_metadata") + 1] == "-1"


def test_an_original_put_aside_comes_back_when_the_last_step_fails(tmp_path, monkeypatch):
    staged = tone(tmp_path / "staging" / "Master.flac", 192000, codec=FLAC_24)
    before = staged.read_bytes()
    real = convert.os.replace
    calls = []

    def second_fails(src, dst):
        calls.append((src, dst))
        if len(calls) == 2:
            raise OSError("the disk said no")
        return real(src, dst)

    monkeypatch.setattr(convert.os, "replace", second_fails)
    (left,) = convert.convert_folder(staged.parent, staging_cfg(tmp_path)).failed
    monkeypatch.setattr(convert.os, "replace", real)
    assert "the disk said no" in left.why
    assert staged.read_bytes() == before
