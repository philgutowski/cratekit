"""U206: an ISRC the provider already answered is not asked again, driven through the
account's ``match_track`` and the catalogue's ``tracks_for_isrc`` over a counting client.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path
from types import SimpleNamespace

import pytest
import tidalapi
from tidalapi.exceptions import InvalidISRC, ObjectNotFound, TooManyRequests

from cratekit.acquire import isrc_cache, match
from cratekit.core import config
from cratekit.core.cause import CratekitError
from cratekit.label import tidal_catalogue
from cratekit.modules.outbound import tidal_account
from tests.test_config import valid_data

ONE = "QZAAA2600001"
TWO = "QZAAA2600002"
#: A day in seconds, written out so a wrong day in the module fails here.
DAY = 86_400
SRC_ROOT = Path(isrc_cache.__file__).resolve().parents[2]


class Artist:
    def __init__(self, name: str) -> None:
        self.name = name


class Album:
    def __init__(self, name: str) -> None:
        self.name = name


class Track:
    """A provider track in the client's own shape."""

    def __init__(
            self, track_id: str, name: str = "", version: str | None = None,
            artists: tuple[str, ...] = (), album: str = "") -> None:
        self.id = int(track_id)
        self.name = name
        self.title = name
        self.version = version
        self.artists = [Artist(one) for one in artists]
        self.artist = self.artists[0] if self.artists else None
        self.album = Album(album) if album else None
        self.available = True


class Response:
    def __init__(self, status_code: int) -> None:
        self.status_code = status_code


class HTTPFailure(Exception):
    def __init__(self, status_code: int) -> None:
        super().__init__(f"HTTP {status_code}")
        self.response = Response(status_code)


class Client:
    """Answers ``get_tracks_by_isrc`` from ``answers``, raising ``failures`` first."""

    def __init__(self, answers: dict | None = None, *, country: str | None = "GB") -> None:
        self.answers = dict(answers or {})
        self.failures: list[BaseException] = []
        self.asked: list[str] = []
        if country is not None:
            self.country_code = country

    def get_tracks_by_isrc(self, isrc: str):
        self.asked.append(isrc)
        if self.failures:
            raise self.failures.pop(0)
        answer = self.answers.get(isrc, ObjectNotFound)
        raised = isinstance(answer, type) and issubclass(answer, BaseException)
        if isinstance(answer, BaseException) or raised:
            raise answer() if isinstance(answer, type) else answer
        return list(answer)


class Clock:
    def __init__(self, now: float = 1_800_000_000.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock() -> Clock:
    return Clock()


def cache(clock: Clock, days: int = 30) -> isrc_cache.Cache:
    return isrc_cache.Cache(days=days, clock=clock, sleep=lambda _: None)


def account(client: Client, made: isrc_cache.Cache) -> tidal_account.TidalAccount:
    return tidal_account.TidalAccount(client, sleep=lambda _: None, cache=made)


def catalogue(client: Client, made: isrc_cache.Cache, monkeypatch) -> tidal_catalogue.TidalCatalogue:
    monkeypatch.setattr(tidal_catalogue, "_pause", lambda _: None)
    return tidal_catalogue.TidalCatalogue(client, cache=made)


def single(track_id: str = "9001") -> list[Track]:
    return [Track(track_id, "Sun Path", artists=("Aurora Bloom",), album="Sun Path EP")]


def stored() -> dict:
    return json.loads(config.state_path(isrc_cache.STATE_KEY).read_text(encoding="utf-8"))


def _cache_file(text: str) -> Path:
    path = config.state_path(isrc_cache.STATE_KEY)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _refusing(path: Path):
    """``Path.read_text`` refusing ``path`` as an unreadable file, and reading the rest."""
    real = Path.read_text

    def read_text(self, *args, **kwargs):
        if self == path:
            raise PermissionError(13, "Permission denied", str(self))
        return real(self, *args, **kwargs)
    return read_text


def test_a_second_account_over_a_fresh_client_asks_nothing_for_an_answered_isrc(clock):
    first = Client({ONE: single()})
    assert account(first, cache(clock)).match_track(identity="1", isrc=ONE) == "9001"
    second = Client({ONE: single()})
    assert account(second, cache(clock)).match_track(identity="1", isrc=ONE) == "9001"
    assert first.asked == [ONE]
    assert second.asked == []


def test_the_cache_file_sits_beside_the_provider_gate_not_under_the_library():
    assert config.state_file(isrc_cache.STATE_KEY).root is config.StateRoot.INSTALLATION
    assert config.state_file(isrc_cache.LOCK_KEY).root is config.StateRoot.INSTALLATION
    gate = config.state_path("provider_gate")
    assert config.state_path(isrc_cache.STATE_KEY).parent == gate.parent


def test_a_choice_among_several_releases_is_made_from_a_remembered_answer_with_no_call(clock):
    """``_among`` chooses from the remembered tracks as it chose from the live ones."""
    answer = [
        Track("9001", "Sun Path", artists=("Aurora Bloom",)),
        Track("9002", "Sun Path", version="Extended Mix", artists=("Aurora Bloom",)),
    ]
    live = Client({ONE: answer})
    row = {"identity": "1", "isrc": ONE, "title": "Sun Path (Extended Mix)", "artist": "Aurora Bloom"}
    assert account(live, cache(clock)).match_track(**row) == "9002"
    again = Client({ONE: answer})
    assert account(again, cache(clock)).match_track(**row) == "9002"
    assert again.asked == []


def test_a_tie_remembered_is_still_refused_with_its_reason(clock):
    answer = [
        Track("9001", "Sun Path", artists=("Aurora Bloom",), album="One"),
        Track("9002", "Sun Path", artists=("Aurora Bloom",), album="Two"),
    ]
    live = account(Client({ONE: answer}), cache(clock))
    live._hearts = set()
    row = {"identity": "1", "isrc": ONE, "title": "Sun Path", "artist": "Aurora Bloom"}
    assert live.match_track(**row) is None
    said = live.unmatched_reason("1")
    again = account(Client({ONE: answer}), cache(clock))
    again._hearts = set()
    assert again.match_track(**row) is None
    assert again.unmatched_reason("1") == said
    assert again._session.asked == []


def test_the_catalogue_and_the_account_share_one_answer(clock, monkeypatch):
    client = Client({ONE: single()})
    found = catalogue(client, cache(clock), monkeypatch).tracks_for_isrc(ONE)
    assert [str(track.id) for track in found] == ["9001"]
    later = Client({ONE: single()})
    assert account(later, cache(clock)).match_track(identity="1", isrc=ONE) == "9001"
    assert later.asked == []


def test_the_catalogue_answers_a_remembered_isrc_with_no_call(clock, monkeypatch):
    catalogue(Client({ONE: single()}), cache(clock), monkeypatch).tracks_for_isrc(ONE)
    again = Client({ONE: single()})
    found = catalogue(again, cache(clock), monkeypatch).tracks_for_isrc(ONE)
    assert [track.id for track in found] == ["9001"]
    assert again.asked == []


def test_a_different_country_is_a_different_key(clock):
    account(Client({ONE: single()}, country="GB"), cache(clock)).match_track(identity="1", isrc=ONE)
    elsewhere = Client({ONE: single()}, country="US")
    account(elsewhere, cache(clock)).match_track(identity="1", isrc=ONE)
    assert elsewhere.asked == [ONE]
    assert sorted(stored()["entries"]) == [f"{ONE}|GB", f"{ONE}|US"]


def test_a_spelling_that_is_not_its_own_fold_is_asked_folded_once_and_kept_folded(clock):
    """U1130 replaced asking the spelling as given: the provider is asked the fold."""
    lower = ONE.lower()
    client = Client({ONE: single()})
    made = cache(clock)
    assert account(client, made).match_track(identity="1", isrc=lower) == "9001"
    assert account(client, made).match_track(identity="1", isrc=lower) == "9001"
    assert client.asked == [ONE]
    assert sorted(stored()["entries"]) == [f"{ONE}|GB"]


@pytest.mark.parametrize(
    ("answers", "days", "lives"),
    [({}, 30, 7), ({ONE: single()}, 3, 3), ({ONE: single()}, None, 30), ({}, 2, 2)],
    ids=[
        "not-found-seven-days", "found-the-configured-days", "found-thirty-days-unless-set",
        "not-found-no-longer-than-a-shorter-setting",
    ])
def test_an_answer_is_kept_for_its_lifetime_and_asked_again_after_it(clock, answers, days, lives):
    """A not found lives seven days, a found answer the configured days, thirty unset."""
    client = Client(answers)
    made = isrc_cache.Cache(clock=clock) if days is None else cache(clock, days=days)
    found = "9001" if answers else None
    assert account(client, made).match_track(identity="1", isrc=ONE) == found
    clock.now += lives * DAY - 1
    assert account(client, made).match_track(identity="1", isrc=ONE) == found
    assert client.asked == [ONE]
    clock.now += 1
    account(client, made).match_track(identity="1", isrc=ONE)
    assert client.asked == [ONE, ONE]


def test_the_catalogue_keeps_a_not_found_too(clock, monkeypatch):
    client = Client({})
    made = cache(clock)
    assert catalogue(client, made, monkeypatch).tracks_for_isrc(ONE) == ()
    assert catalogue(client, made, monkeypatch).tracks_for_isrc(ONE) == ()
    assert client.asked == [ONE]


def test_an_expired_answer_is_replaced_by_the_new_one(clock):
    made = cache(clock, days=1)
    account(Client({ONE: single("9001")}), made).match_track(identity="1", isrc=ONE)
    clock.now += DAY
    account(Client({ONE: single("9002")}), made).match_track(identity="1", isrc=ONE)
    again = Client({ONE: single("9003")})
    assert account(again, made).match_track(identity="1", isrc=ONE) == "9002"
    assert again.asked == []


def test_an_answer_stamped_later_than_now_is_asked_again(clock):
    client = Client({ONE: single()})
    made = cache(clock)
    account(client, made).match_track(identity="1", isrc=ONE)
    clock.now -= 60
    account(client, made).match_track(identity="1", isrc=ONE)
    assert client.asked == [ONE, ONE]


def test_answers_kept_before_the_cache_was_turned_off_answer_nothing(clock):
    account(Client({ONE: single()}), cache(clock)).match_track(identity="1", isrc=ONE)
    off = Client({ONE: single()})
    account(off, cache(clock, days=0)).match_track(identity="1", isrc=ONE)
    assert off.asked == [ONE]


def test_zero_days_asks_every_time_and_writes_nothing(clock, monkeypatch):
    client = Client({ONE: single()})
    made = cache(clock, days=0)
    for _ in range(3):
        account(client, made).match_track(identity="1", isrc=ONE)
    catalogue(client, made, monkeypatch).tracks_for_isrc(ONE)
    assert client.asked == [ONE] * 4
    assert not config.state_path(isrc_cache.STATE_KEY).exists()


def _ask(seam: str, client: Client, made: isrc_cache.Cache, monkeypatch):
    if seam == "account":
        return account(client, made).match_track(identity="1", isrc=ONE)
    return catalogue(client, made, monkeypatch).tracks_for_isrc(ONE)


#: Per seam: how many failures exhaust its ladder, what it raises, and what it answers after.
#: The catalogue's ladder re-raises the client's own failure.
SEAMS = {"account": (6, CratekitError, "9001"), "catalogue": (10, Exception, None)}


@pytest.mark.parametrize("seam", list(SEAMS))
@pytest.mark.parametrize(
    "failure", [HTTPFailure(500), HTTPFailure(401), TooManyRequests("slow down")],
    ids=["outage", "rejected-session", "rate-limit"])
def test_a_failed_lookup_is_never_kept_and_the_next_one_asks(clock, monkeypatch, seam, failure):
    exhausted, raised, answered = SEAMS[seam]
    client = Client({ONE: single()})
    client.failures = [failure] * exhausted
    made = cache(clock)
    with pytest.raises(raised):
        _ask(seam, client, made, monkeypatch)
    client.failures = []
    asked_before = len(client.asked)
    found = _ask(seam, client, made, monkeypatch)
    if answered is not None:
        assert found == answered
    assert len(client.asked) == asked_before + 1


def test_an_invalid_isrc_the_account_reads_as_no_match_is_never_kept(clock):
    """The client raises ``InvalidISRC`` for an outage too, so that no match is not kept."""
    client = Client({ONE: InvalidISRC})
    made = cache(clock)
    assert account(client, made).match_track(identity="1", isrc=ONE) is None
    client.answers[ONE] = single()
    assert account(client, made).match_track(identity="1", isrc=ONE) == "9001"
    assert client.asked == [ONE, ONE]


def test_an_invalid_isrc_on_the_catalogue_is_raised_and_never_kept(clock, monkeypatch):
    client = Client({ONE: InvalidISRC})
    made = cache(clock)
    with pytest.raises(InvalidISRC):
        catalogue(client, made, monkeypatch).tracks_for_isrc(ONE)
    client.answers[ONE] = single()
    asked_before = len(client.asked)
    assert [t.id for t in catalogue(client, made, monkeypatch).tracks_for_isrc(ONE)] == [9001]
    assert len(client.asked) == asked_before + 1


def test_an_outage_then_a_not_found_on_the_retry_keeps_the_not_found(clock):
    client = Client({})
    client.failures = [HTTPFailure(500)]
    made = cache(clock)
    assert account(client, made).match_track(identity="1", isrc=ONE) is None
    account(client, made).match_track(identity="1", isrc=ONE)
    assert client.asked == [ONE, ONE], "the retry's not found was not kept"


def test_an_outage_then_an_invalid_isrc_on_the_retry_keeps_nothing(clock):
    """The attempt before a retry's ``InvalidISRC`` decides nothing about keeping it."""
    client = Client({ONE: InvalidISRC})
    client.failures = [HTTPFailure(503)]
    made = cache(clock)
    account(client, made).match_track(identity="1", isrc=ONE)
    account(client, made).match_track(identity="1", isrc=ONE)
    assert client.asked == [ONE, ONE, ONE]


def test_a_corrupt_file_is_set_aside_and_the_lookup_succeeds(clock):
    _cache_file("{ not json")
    client = Client({ONE: single()})
    made = cache(clock)
    assert account(client, made).match_track(identity="1", isrc=ONE) == "9001"
    aside = made.set_aside()
    assert len(aside) == 1 and aside[0].read_text(encoding="utf-8") == "{ not json"
    assert list(stored()["entries"]) == [f"{ONE}|GB"]


def test_a_file_of_another_shape_is_set_aside_too(clock):
    _cache_file(json.dumps({"schema": 99, "entries": {}}))
    made = cache(clock)
    account(Client({ONE: single()}), made).match_track(identity="1", isrc=ONE)
    assert len(made.set_aside()) == 1


def test_a_file_that_cannot_be_read_answers_nothing_and_is_left_alone(clock, monkeypatch):
    path = _cache_file("{}")
    client = Client({ONE: single()})
    made = cache(clock)
    with monkeypatch.context() as scoped:
        scoped.setattr(Path, "read_text", _refusing(path))
        assert account(client, made).match_track(identity="1", isrc=ONE) == "9001"
        assert account(client, made).match_track(identity="1", isrc=ONE) == "9001"
    assert client.asked == [ONE, ONE]
    assert path.read_text(encoding="utf-8") == "{}"
    assert made.set_aside() == ()


def test_another_processs_answer_written_since_this_one_read_survives(clock):
    mine = cache(clock)
    theirs = cache(clock)
    account(Client({ONE: single("9001")}), mine).match_track(identity="1", isrc=ONE)
    account(Client({TWO: single("9002")}), theirs).match_track(identity="2", isrc=TWO)
    account(Client({}), mine).match_track(identity="3", isrc="QZAAA2600003")
    assert sorted(stored()["entries"]) == [f"{ONE}|GB", f"{TWO}|GB", "QZAAA2600003|GB"]


WRITER = textwrap.dedent(
    """
    import sys
    from pathlib import Path
    from cratekit.acquire import isrc_cache

    class Track:
        def __init__(self, track_id):
            self.id = track_id
            self.name = "Sun Path"
            self.artist = "Aurora Bloom"
            self.artists = []

    path, lock, first, count = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
    made = isrc_cache.Cache(days=30, path=path, lock_path=lock)
    for index in range(first, first + count):
        code = f"QZAAA26{index:05d}"
        assert made.remember(code, "GB", [Track(str(index))]), code
    """
)


def test_two_writer_processes_leave_one_readable_file_holding_both(tmp_path):
    script = tmp_path / "writer.py"
    script.write_text(WRITER, encoding="utf-8")
    path, lock = tmp_path / "isrc_cache.json", tmp_path / "isrc_cache.lock"
    env = {"PYTHONPATH": str(SRC_ROOT), "PYTHONDONTWRITEBYTECODE": "1"}
    children = [
        subprocess.Popen(
            [sys.executable, str(script), str(path), str(lock), str(first), "40"],
            env={**os.environ, **env}, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        for first in (1, 101)
    ]
    for child in children:
        _out, err = child.communicate(timeout=120)
        assert child.returncode == 0, err
    entries = json.loads(path.read_text(encoding="utf-8"))["entries"]
    assert len(entries) == 80
    assert isrc_cache.Cache(days=30, path=path, lock_path=lock).count() == 80


def _client_track(**fields) -> tidalapi.media.Track:
    """A real client track built offline, since constructing a ``Session`` makes no request."""
    session = tidalapi.Session()
    payload = {
        "id": 9001, "title": "Sun Path", "duration": 300, "allowStreaming": True,
        "streamReady": True, "isrc": ONE, "version": "Extended Mix", "trackNumber": 1,
        "volumeNumber": 1, "artist": {"id": 1, "name": "Aurora Bloom", "type": "MAIN"},
        "artists": [
            {"id": 1, "name": "Aurora Bloom", "type": "MAIN"},
            {"id": 2, "name": "Nova Reef", "type": "FEATURED"},
        ],
        "album": {"id": 77, "title": "Sun Path EP", "cover": None, "videoCover": None}, **fields,
    }

    class Missing(dict):
        def __missing__(self, key):
            return None
    return tidalapi.media.Track(session).parse_track(Missing(payload))


@pytest.mark.parametrize("available", [True, False], ids=["streamable", "withdrawn"])
def test_a_remembered_client_track_reads_as_the_client_track_does(clock, available):
    live = _client_track(allowStreaming=available, streamReady=available)
    made = cache(clock)
    made.remember(ONE, "GB", [live])
    (kept,) = made.recall(ONE, "GB")

    def read(track):
        return match.read_row(track, origin=match.TIDAL, position=1)
    assert read(kept) == read(live)
    assert str(kept.id) == str(live.id)
    assert tidal_account._streamable(kept) == tidal_account._streamable(live)
    assert tidal_account._album_name(kept) == tidal_account._album_name(live)
    assert tidal_account._artist_names(kept) == tidal_account._artist_names(live)
    assert tidal_account._shown_artist(kept) == tidal_account._shown_artist(live)
    for row in ("Sun Path (Extended Mix)", "Sun Path"):
        wanted = tidal_account._row_of(row, "Aurora Bloom, Nova Reef")
        assert tidal_account._agrees(wanted, kept) == tidal_account._agrees(wanted, live)


def test_the_setting_reaches_the_cache_both_openers_build(tmp_path, monkeypatch):
    from cratekit.acquire import provider_session
    root = tmp_path / "library"
    built = config.from_dict(valid_data(root, provider={"isrc_cache_days": 4}))
    # U261: both openers take the held session.
    held = SimpleNamespace(client=Client({}))
    monkeypatch.setattr(provider_session, "session_for", lambda cfg=None: held)
    assert tidal_account.open_account(built)._cache.days == 4
    assert tidal_catalogue.open_catalogue(built)._cache.days == 4
    assert tidal_account.open_account()._cache.days == config.DEFAULT_PROVIDER_ISRC_CACHE_DAYS


@pytest.mark.parametrize("value", [-1, 1.5, True, "30"])
def test_a_days_value_that_is_not_a_whole_number_of_days_is_refused(tmp_path, value):
    problems = config.validate(valid_data(tmp_path / "library", provider={"isrc_cache_days": value}))
    assert len(problems) == 1
    assert "provider.isrc_cache_days" in problems[0]


def test_zero_days_is_a_valid_setting(tmp_path):
    assert config.validate(valid_data(tmp_path / "library", provider={"isrc_cache_days": 0})) == []


def test_the_process_counts_say_what_the_cache_settled_and_what_was_asked(clock):
    before = isrc_cache.process_lookups()
    made = cache(clock)
    account(Client({ONE: single()}), made).match_track(identity="1", isrc=ONE)
    account(Client({ONE: single()}), made).match_track(identity="1", isrc=ONE)
    account(Client({ONE: single()}), made).match_track(identity="1", isrc=ONE)
    after = isrc_cache.process_lookups()
    assert (after.remembered - before.remembered, after.asked - before.asked) == (2, 1)


def _doctor_note(cfg=None):
    from cratekit.cli import doctor
    from cratekit.cli.doctor import Probes
    inputs = doctor._Inputs(cfg, None, Probes())
    check = next(c for c in doctor.CHECKS if c.key == doctor.ISRC_CACHE_CHECK)
    return doctor.answer(check, inputs)


def test_doctor_names_a_set_aside_file_and_never_fails():
    import time
    clock = Clock(time.time())
    path = _cache_file("{ not json")
    account(Client({ONE: single()}), cache(clock)).match_track(identity="1", isrc=ONE)
    finding = _doctor_note()
    assert finding.status.name == "INFO", finding
    assert "1 ISRC answer kept" in finding.detail
    assert "1 file that could not be parsed" in finding.detail
    assert f"{path.name}{isrc_cache.SET_ASIDE}" in finding.detail


def test_doctor_says_when_the_cache_is_off(tmp_path):
    built = config.from_dict(valid_data(tmp_path / "library", provider={"isrc_cache_days": 0}))
    finding = _doctor_note(built)
    assert finding.status.name == "INFO"
    assert "isrc_cache_days is 0" in finding.detail


@pytest.mark.parametrize(
    "gap",
    [Track("9002", "", artists=("Aurora Bloom",)), Track("9002", "Sun Path"), Track("0", "Sun Path", artists=("Aurora Bloom",))],
    ids=["no-title", "no-artist", "no-identifier"])
def test_an_answer_holding_a_track_that_cannot_be_read_is_asked_again(clock, monkeypatch, gap):
    client = Client({ONE: [*single(), gap]})
    made = cache(clock)
    catalogue(client, made, monkeypatch).tracks_for_isrc(ONE)
    catalogue(client, made, monkeypatch).tracks_for_isrc(ONE)
    assert client.asked == [ONE, ONE]
    assert not config.state_path(isrc_cache.STATE_KEY).exists()


def test_a_copy_run_redirecting_installation_state_shares_answers_through_the_override(
        clock, tmp_path, monkeypatch):
    live_dir = config.state_path(isrc_cache.STATE_KEY).parent
    account(Client({ONE: single()}), cache(clock)).match_track(identity="1", isrc=ONE)
    monkeypatch.setenv(config.ENV_STATE_DIR, str(tmp_path / "copy-run-state"))
    config.reset_cache()
    stranded = Client({ONE: single()})
    account(stranded, cache(clock)).match_track(identity="1", isrc=ONE)
    assert stranded.asked == [ONE], "without the override the copy run is on its own"
    monkeypatch.setenv(config.ENV_ISRC_CACHE_DIR, str(live_dir))
    shared = Client({ONE: single()})
    assert account(shared, cache(clock)).match_track(identity="1", isrc=ONE) == "9001"
    assert shared.asked == []


def test_a_rehearsal_keeps_the_live_isrc_cache_and_restores_the_environment(tmp_path, monkeypatch):
    from cratekit.intake import rehearsal
    live = config.state_path(isrc_cache.STATE_KEY)
    area = rehearsal.Area(
        run_id="r1", volume=tmp_path / "volume", local=tmp_path / "local",
        database=tmp_path / "volume" / "db" / "master.db", cfg=None)
    assert config.ENV_ISRC_CACHE_DIR not in os.environ
    with rehearsal.redirected(area):
        # U278: the provider gate stays live, so a rehearsal spends the account's allowance.
        assert config.installation_state_dir() == tmp_path / "local" / "state"
        assert config.state_path("provider_gate").parent != tmp_path / "local" / "state"
        assert isrc_cache.Cache().path == live
    assert config.ENV_ISRC_CACHE_DIR not in os.environ
    assert isrc_cache.Cache().path == live


@pytest.mark.parametrize(
    "failure", [FileNotFoundError, ModuleNotFoundError], ids=["file", "module"])
def test_the_catalogue_answers_a_class_named_not_found_as_before_and_keeps_nothing(
        clock, monkeypatch, failure):
    """``_gone`` answers a class named for a not found as empty; the cache keeps only its own."""
    client = Client({ONE: failure("not the provider's answer")})
    made = cache(clock)
    assert catalogue(client, made, monkeypatch).tracks_for_isrc(ONE) == ()
    client.answers[ONE] = single()
    assert [t.id for t in catalogue(client, made, monkeypatch).tracks_for_isrc(ONE)] == [9001]
    assert client.asked == [ONE, ONE]


@pytest.mark.parametrize("seam", ["account", "catalogue"])
def test_a_404_status_is_kept_as_a_not_found_at_either_seam(clock, monkeypatch, seam):
    client = Client({ONE: HTTPFailure(404)})
    made = cache(clock)
    _ask(seam, client, made, monkeypatch)
    asked = len(client.asked)
    _ask(seam, client, made, monkeypatch)
    assert len(client.asked) == asked
    assert stored()["entries"][f"{ONE}|GB"]["tracks"] == []


@pytest.mark.parametrize(
    "failure",
    [ObjectNotFound("gone"), HTTPFailure(404), InvalidISRC("hid"), HTTPFailure(500), FileNotFoundError()],
    ids=["client-not-found", "404", "invalid-isrc", "500", "file-not-found"])
def test_said_not_found_is_the_clients_own_class_or_a_404_and_nothing_else(failure):
    response = getattr(failure, "response", None)
    kept = isinstance(failure, ObjectNotFound) or getattr(response, "status_code", None) == 404
    assert isrc_cache.said_not_found(failure) is kept


def test_doctor_tells_a_file_that_does_not_parse_from_one_that_cannot_be_read(monkeypatch):
    path = _cache_file("{ not json")
    unparsed = _doctor_note()
    assert "does not parse" in unparsed.detail and "nothing to do" in unparsed.detail
    with monkeypatch.context() as scoped:
        scoped.setattr(Path, "read_text", _refusing(path))
        unreadable = _doctor_note()
    assert "could not be read" in unreadable.detail


# U1130: a code that cannot be an ISRC is never asked, and a valid one is asked folded

NOT_AN_ISRC = "ZZQX1701111209602998"  # twenty characters, as a recognition service can answer
HYPHENATED = "QZ-AAA-26-00001"


def _skipped_since(before: isrc_cache.Lookups) -> tuple[str, ...]:
    return isrc_cache.process_lookups().skipped[len(before.skipped):]


@pytest.mark.parametrize("code", [NOT_AN_ISRC, "QZAAA260001", "1ZAAA2600001", "QZAAA26A0001", "QZ_AA2600001"])
def test_a_code_that_cannot_be_an_isrc_is_no_match_with_no_call_and_nothing_kept(clock, code):
    client = Client({code: single()})
    before = isrc_cache.process_lookups()
    assert account(client, cache(clock)).match_track(identity="1", isrc=code) is None
    assert client.asked == []
    assert isrc_cache.process_lookups().asked == before.asked
    assert _skipped_since(before) == (code,)
    assert not config.state_path(isrc_cache.STATE_KEY).exists()


def test_the_catalogue_answers_a_code_that_cannot_be_an_isrc_as_not_found_with_no_call(clock, monkeypatch):
    client = Client({NOT_AN_ISRC: single()})
    before = isrc_cache.process_lookups()
    assert catalogue(client, cache(clock), monkeypatch).tracks_for_isrc(NOT_AN_ISRC) == ()
    assert account(client, cache(clock)).match_track(identity="1", isrc=NOT_AN_ISRC) is None
    assert client.asked == []
    assert isrc_cache.process_lookups().asked == before.asked
    assert _skipped_since(before) == (NOT_AN_ISRC, NOT_AN_ISRC)
    assert not config.state_path(isrc_cache.STATE_KEY).exists()


@pytest.mark.parametrize("given", [HYPHENATED, ONE.lower(), f" {ONE[:2]} {ONE[2:]} "])
def test_a_valid_code_is_asked_once_in_its_folded_form_at_both_lookups(clock, monkeypatch, given):
    client = Client({ONE: single()})
    made = cache(clock)
    before = isrc_cache.process_lookups()
    assert account(client, made).match_track(identity="1", isrc=given) == "9001"
    found = catalogue(client, made, monkeypatch).tracks_for_isrc(given)
    assert [track.id for track in found] == ["9001"]
    assert client.asked == [ONE]
    assert isrc_cache.process_lookups().asked == before.asked + 1
    assert _skipped_since(before) == ()


def test_the_shape_is_the_standards_and_an_unusual_code_still_passes():
    assert isrc_cache.shaped("US-RC1-76-07839") == "USRC17607839"
    assert isrc_cache.shaped("usrc17607839") == "USRC17607839"
    # Letters in the registrant field and a year of 00 are unusual, never malformed.
    assert isrc_cache.shaped("QMZZZ0000000") == "QMZZZ0000000"
    for malformed in ("", "USRC1760783", "USRC176078390", "U1RC17607839", "USRC1A607839", "USRC17607839X"):
        assert isrc_cache.shaped(malformed) == "", malformed
