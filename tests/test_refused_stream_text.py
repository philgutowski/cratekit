"""R-3149: no credential of the streaming account is kept or printed with a refused download.

A provider's HTTP error ends in the whole address it asked for, the account's
session identifier in its query. Every address, identifier and token here is
made up, and nothing reaches a provider.
"""

from __future__ import annotations

import json
import logging
from types import SimpleNamespace

import pytest
import requests

from cratekit.acquire import cli as acquire_cli
from cratekit.acquire import provider_session, streamrip, vendored
from cratekit.acquire.adapter import (
    AdapterAuthFailed,
    AdapterSettings,
    InvocationOutcome,
    InvocationResult,
    Remedy,
    StreamRefused,
    TrackOutcome,
    TrackRequest,
    TrackResult,
    acquire_with_source,
)
from cratekit.core import client_log, jobs
from cratekit.core.cause import Cause, refuse, without_credentials
from cratekit.sync import leftovers, run
from tests._sync_builders import exited
from tests.test_hi_res_tiers import Downloader, fetched, source_over
from tests.test_sync_leftovers import _downloaded, _land, _listed, _log, _one
from tests.test_sync_mark import _answered
from tests.test_sync_mark import fresh_cache as fresh_cache  # noqa: PLC0414 - autouse, re-exported
from tests.test_sync_mark import slim as slim  # noqa: PLC0414 - the fixture, re-exported

#: Made up, and no form a real identifier takes.
IDENTIFIER = "made-up-session-0001"
STREAM = "https://api.example.invalid/v1/tracks/1/playbackinfopostpaywall"
SIGNED = f"{STREAM}?sessionId={IDENTIFIER}&countryCode=ZZ"


def _http(address: str, status: int = 401, reason: str = "Unauthorized") -> requests.HTTPError:
    """The error ``requests`` raises for an answer of ``status`` from ``address``."""
    response = requests.Response()
    response.status_code, response.reason, response.url = status, reason, address
    with pytest.raises(requests.HTTPError) as caught:
        response.raise_for_status()
    return caught.value


# 1. The one cleaning function


@pytest.mark.parametrize(("said", "kept"), [
    (f"401 for url: {SIGNED}", f"401 for url: {STREAM}"),
    (f"401 for url: {STREAM}?countryCode=ZZ&sessionId={IDENTIFIER}", f"401 for url: {STREAM}"),
    (f"refused (401 for url: {SIGNED}); it stays queued", f"refused (401 for url: {STREAM}); it stays queued"),
    (f"url='{SIGNED}', retried", f"url='{STREAM}', retried"),
    (f"Max retries exceeded with url: /v1/tracks/1?sessionId={IDENTIFIER} (Caused by X)",
     "Max retries exceeded with url: /v1/tracks/1 (Caused by X)"),
    (f"{STREAM}#access_token={IDENTIFIER}.", f"{STREAM}."),
    (f"https://example.invalid/in?next=%2Fx%3FsessionId%3D{IDENTIFIER}", "https://example.invalid/in"),
    (f"two: {SIGNED} and {SIGNED}", f"two: {STREAM} and {STREAM}"),
    (f"{STREAM}?q=it's&sessionId={IDENTIFIER}", STREAM),
    (f"{STREAM}?a=1\\u0026sessionId={IDENTIFIER}", STREAM),
    (f"https://example.invalid/it's?sessionId={IDENTIFIER}", "https://example.invalid/it's"),
], ids=["session", "second-value", "in-brackets", "quoted", "bare-path", "fragment", "encoded",
        "every-one", "apostrophe", "escaped", "in-the-path"])
@pytest.mark.parametrize("every_query", [False, True], ids=["kept-text", "error-text"])
def test_an_address_naming_a_credential_keeps_only_its_endpoint(said, kept, every_query):
    assert without_credentials(said, every_query=every_query) == kept


@pytest.mark.parametrize("name", [
    "sessionId", "SESSIONID", "session_id", "sid", "token", "access_token", "refreshToken",
    "client_secret", "api_key", "apikey", "password", "X-Amz-Signature", "sig", "fsig",
    "X-Amz-Credential", "auth", "Authorization",
])
def test_a_query_value_named_for_a_credential_is_one(name):
    assert without_credentials(f"at {STREAM}?a=1&{name}={IDENTIFIER}") == f"at {STREAM}"


@pytest.mark.parametrize("text", [
    "the provider refused the stream of 1, no address named",
    "listen at https://example.invalid/watch?v=abc123&t=9 (a mix)",
    "by https://example.invalid/list?author=Someone&design=2#top",
    "was it refused? the token = none",
    "/music/A?token=b/track.flac and Who Is It? #session=2.json could not be read",
    "",
])
def test_text_with_no_credential_in_an_address_is_kept_as_it_was(text):
    assert without_credentials(text) == text


def test_an_http_errors_own_address_keeps_no_query_at_all():
    """A refusal names the endpoint, so a value no rule knows is not in it either."""
    said = f"404 Client Error for url: {STREAM}?countryCode=ZZ; see /help?topic=1"
    assert without_credentials(said) == said
    assert without_credentials(said, every_query=True) == (
        f"404 Client Error for url: {STREAM}; see /help?topic=1"
    )


# 2. Where the acquire path makes a message


@pytest.mark.parametrize("address", [SIGNED, f"{STREAM}?countryCode=ZZ", STREAM],
                         ids=["session", "another-value", "no-query"])
@pytest.mark.parametrize("quality", ["hi_res", "lossless"])
def test_a_refused_stream_names_the_track_the_status_and_the_endpoint(
    tmp_path, monkeypatch, address, quality
):
    source, _session, settings = source_over(tmp_path, {"1": 96000}, quality)
    refusal = _http(address)

    def refused(self, **_kwargs):
        raise refusal

    monkeypatch.setattr(Downloader, "item", refused)
    source.offer(TrackRequest(key="1"))
    with pytest.raises(StreamRefused) as caught:
        source.fetch(TrackRequest(key="1"), settings.download_staging)
    said = str(caught.value)
    assert "the stream of 1 " in said
    assert said.endswith(f"(401 Client Error: Unauthorized for url: {STREAM})")
    (result,) = acquire_with_source(
        adapter="vendored", source=source, settings=settings, requests=[TrackRequest(key="1")],
    ).results
    assert result.outcome is TrackOutcome.UNAVAILABLE_PERMANENT and result.detail == said


def test_a_session_that_died_mid_run_is_said_without_its_identifier():
    with pytest.raises(AdapterAuthFailed) as caught:
        vendored.raise_if_session_dead(_http(SIGNED))
    assert str(caught.value) == (
        "the provider rejected the session mid-run "
        f"(401 Client Error: Unauthorized for url: {STREAM})"
    )


def test_a_swallowed_cause_and_the_reason_a_tier_records_hold_no_identifier(tmp_path):
    """The tier's reason is a job item's result, which no cause carries."""
    error = _http(SIGNED, 500, "Oops").args[0]
    assert vendored.describe_cause(f"failed: {error}") == (
        f"the downloader logged 'failed: 500 Server Error: Oops for url: {STREAM}'"
    )
    source, _session, settings = source_over(tmp_path, {"1": _http(SIGNED, 500, "Oops")})
    fetched(source, settings, "1")
    assert source.tier_of("1").passed_over == (
        "the master's rate could not be read (the provider answered HTTPError: "
        f"500 Server Error: Oops for url: {STREAM})"
    )


@pytest.mark.parametrize(("status", "raised"), [
    (401, AdapterAuthFailed), (500, provider_session.ProviderUnavailable),
])
def test_a_login_the_provider_refused_is_said_without_its_identifier(
    tmp_path, monkeypatch, status, raised
):
    class Client:
        def load_oauth_session(self, *_args, **_kwargs):
            raise _http(SIGNED, status, "No")

    stored = tmp_path / "session.json"
    stored.write_text(json.dumps({"access_token": "made-up"}), encoding="utf-8")
    monkeypatch.setattr(provider_session, "CLIENT_FACTORY", Client)
    gate = SimpleNamespace(attach=lambda _client: None)
    with pytest.raises(raised) as caught:
        provider_session._open(SimpleNamespace(path=stored), gate)
    assert IDENTIFIER not in str(caught.value) and f"for url: {STREAM})" in str(caught.value)


def test_the_downloaders_own_login_is_refused_without_its_identifier(tmp_path, monkeypatch):
    from cratekit._vendor.downloader import config as tool

    class Tidal:
        def __init__(self, _settings) -> None:
            self.session, self.data = SimpleNamespace(), SimpleNamespace()

        def read(self, _path) -> bool:
            return True

        def login_token(self, **_kwargs):
            raise _http(SIGNED)

    # The tool's settings are one object a process, which writes a file of its own.
    monkeypatch.setattr(tool, "Settings", lambda: SimpleNamespace(data=None))
    monkeypatch.setattr(vendored, "apply_settings", lambda *_args: None)
    monkeypatch.setattr(tool, "Tidal", Tidal)
    monkeypatch.setattr(vendored, "login_mode", lambda *_args, **_kwargs: None)
    settings = AdapterSettings(download_staging=tmp_path)
    source = vendored._VendoredSource(settings, tmp_path / "token.json")
    source._gate = SimpleNamespace(assert_open=lambda: None, attach=lambda _session: None)
    with pytest.raises(AdapterAuthFailed) as caught:
        source.authenticate()
    assert str(caught.value) == (
        "the provider rejected the stored session "
        f"(401 Client Error: Unauthorized for url: {STREAM})"
    )


def test_the_alternatives_login_is_refused_without_the_identifier(tmp_path, monkeypatch):
    def refused():
        raise _http(SIGNED)

    module = SimpleNamespace(
        Config=type("Config", (), {"defaults": staticmethod(refused)}),
        client=SimpleNamespace(TidalClient=lambda _config: None),
    )
    stored = tmp_path / "session.toml"
    stored.write_text('access_token = "made-up"\n', encoding="utf-8")
    source = streamrip._StreamripSource(AdapterSettings(download_staging=tmp_path), stored)
    monkeypatch.setattr(source, "_load", lambda: module)
    with pytest.raises(AdapterAuthFailed) as caught:
        source.authenticate()
    assert f"(401 Client Error: Unauthorized for url: {STREAM})" in str(caught.value)


def test_any_adapters_result_keeps_no_query_of_an_error_it_quotes():
    said = str(_http(SIGNED, 500, "Oops"))
    track = TrackResult(key="1", outcome=TrackOutcome.UNAVAILABLE_TRANSIENT, detail=said)
    run = InvocationResult(
        adapter="other", outcome=InvocationOutcome.ADAPTER_BROKEN, detail=said,
        remedy=Remedy.SWITCH_ADAPTER,
    )
    assert track.detail == run.detail == f"500 Server Error: Oops for url: {STREAM}"


# 3. Job records and envelopes


def test_an_older_downloads_quality_record_is_read_without_the_identifier(slim):
    job = _downloaded(slim, "p_synced", **{"101": None})
    path = acquire_cli.quality_path(job.job_id, 0)
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"tier": "lossless", "passed_over": f'unread "{SIGNED}"'}))
    with jobs.open_store() as store:
        (record,) = acquire_cli.read_quality(job.job_id, jobs.items(store, job.job_id))
    assert record == {"item_id": "101", "tier": "lossless", "passed_over": f'unread "{STREAM}"'}
    assert IDENTIFIER not in acquire_cli.quality_sentence([record])


def test_a_cause_never_holds_the_identifier_and_one_already_kept_is_read_without_it():
    cause = refuse("unavailable-permanent", f"refused ({SIGNED})", origin=("test",)).cause
    assert cause.message == f"refused ({STREAM})"
    older = {**cause.to_json(), "message": f"refused ({SIGNED})"}
    older["inner"] = dict(older)
    read = Cause.from_json(json.loads(json.dumps(older)))
    assert IDENTIFIER not in read.to_text() and read.inner.message == f"refused ({STREAM})"


def test_what_a_cause_details_leaves_without_the_identifier():
    detail = {"unread": [{"reason": SIGNED}], "steps": (SIGNED, 2), "at": "/music/a?b", "n": None}
    cause = refuse("internal-error", "unread", origin=("test",), detail=detail).cause
    assert cause.to_json()["detail"] == {
        "unread": [{"reason": STREAM}], "steps": (STREAM, 2), "at": "/music/a?b", "n": None,
    }


def test_a_source_s_item_error_is_reported_without_the_identifier(tmp_path):
    class Offered:
        id = "made-up"

        def list_recent(self, _limit):
            return [run.Candidate(identity="1", recency="2026-01-01")]

        def process(self, *_args):
            raise _http(SIGNED, 500, "Oops")

    result = run.increment(
        Offered(), owned=(), limit=1, watermarks=None, artifacts=None, run_id="r",
        staging=tmp_path,
    )
    assert result.errors == (f"1: 500 Server Error: Oops for url: {STREAM}",)
    assert result.shortfall == result.errors[0]


def test_the_clients_own_error_record_is_kept_without_the_query():
    client_log.quiet()
    before = client_log.mark()
    logging.getLogger("tidalapi.request").error("answered %s", _http(SIGNED))
    (text,), _beyond = client_log.kept(before)
    assert text == (
        f"tidalapi.request: answered 401 Client Error: Unauthorized for url: {STREAM}"
    )


# 4. The leftovers log

_WHY = "the pass's download refused it for good: the provider refused the stream of 102 ({})"


def _stored(cfg) -> list[dict]:
    return json.loads(leftovers.path_of(cfg).read_text(encoding="utf-8"))["tracks"]


def _older_log(cfg, **whys: str) -> list[dict]:
    """The log as a build before this one wrote it: each reason as given, by track."""
    entries = [
        {
            "pass_name": "p_synced", "playlist_id": "pl-old", "playlist": "Warmup",
            "track_id": track, "artist": "Made Up", "title": f"Song? {track}", "version": "",
            "kind": "refused", "reason": "unavailable-permanent", "why": why, "item_id": "",
            "at": "2026-12-09T00:00:00+00:00", "track": {"ref": track},
        }
        for track, why in sorted(whys.items())
    ]
    path = leftovers.path_of(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "version": 1, "library_id": cfg.library.volume_id, "tracks": entries,
    }), encoding="utf-8")
    return entries


def test_an_older_log_is_listed_without_the_identifier_and_left_unwritten(slim):
    _older_log(slim, **{"102": _WHY.format(SIGNED)})
    before = leftovers.path_of(slim).read_bytes()
    listed = _listed()
    assert IDENTIFIER not in json.dumps(listed)
    (track,) = listed["data"]["summary"]["playlists"][0]["tracks"]
    assert track["why"] == _WHY.format(STREAM)
    assert leftovers.path_of(slim).read_bytes() == before


def test_the_next_write_takes_it_out_of_every_entry_and_changes_no_other_word(slim):
    ordinary = "see https://example.invalid/watch?v=abc123&t=9 (a mix), refused"
    older = _older_log(slim, **{"102": _WHY.format(SIGNED), "103": ordinary, "104": _WHY.format(SIGNED)})
    leftovers.LeftoversLog(slim).drop_playlists(["pl-another"])
    assert IDENTIFIER not in leftovers.path_of(slim).read_text(encoding="utf-8")
    assert _stored(slim) == [
        {**one, "why": one["why"].replace(SIGNED, STREAM)} for one in older
    ]
    assert _stored(slim)[1]["why"] == ordinary


def test_an_update_that_changes_nothing_in_a_clean_log_writes_nothing(slim):
    _older_log(slim, **{"103": "see https://example.invalid/watch?v=abc123, refused"})
    before = leftovers.path_of(slim).read_bytes()
    leftovers.LeftoversLog(slim).drop_playlists(["pl-another"])
    assert leftovers.path_of(slim).read_bytes() == before


def test_an_entry_handed_over_uncleaned_is_written_clean(slim):
    entry = leftovers.Leftover(
        pass_name="p", playlist_id="pl-a", playlist="Warmup", track_id="102", artist="A",
        title="T", version="", kind="refused", reason="lossy-refused", why=_WHY.format(SIGNED),
        item_id="", at="2026-12-09T00:00:00+00:00",
    )
    after = leftovers.LeftoversLog(slim).settle({"pl-a": [entry]})
    (written,) = _stored(slim)
    assert written["why"] == after[entry.key].why == _WHY.format(STREAM)


def test_a_mark_over_a_download_an_older_build_settled_logs_no_identifier(slim, monkeypatch):
    """The whole path: the job row an older build wrote, the mark, the log and the listing."""
    name = _one(monkeypatch, "101", "102")
    job = _downloaded(slim, name, **{"101": None, "102": ("unavailable-permanent", "MESSAGE")})
    with jobs.open_store() as store, store.immediate() as conn:
        conn.execute(
            "UPDATE job_items SET cause = replace(cause, 'MESSAGE', ?) WHERE item_id = '102'",
            (f"the provider refused the stream of 102 ({SIGNED})",),
        )
    with jobs.open_store() as store:
        kept = {item.item_id: item for item in jobs.items(store, job.job_id)}["102"]
    assert kept.cause.message == f"the provider refused the stream of 102 ({STREAM})"
    exited(_answered(_land(slim, name, "101")))
    assert _log(slim)[("pl-a", "102")].why == _WHY.format(STREAM)
    assert IDENTIFIER not in leftovers.path_of(slim).read_text(encoding="utf-8")
    assert IDENTIFIER not in json.dumps(_listed())
