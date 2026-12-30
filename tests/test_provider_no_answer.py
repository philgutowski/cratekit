"""U1223: a provider call that meets only silence ends with a reason, and lets the lock go.

Driven against a listener on this machine, through the installed HTTP library and provider
client, with limits under a second.
"""

from __future__ import annotations

import fcntl
import json
import os
import socket
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import requests
import tidalapi
from tidalapi.playlist import UserPlaylist

from cratekit.acquire import listing, provider_session, vendored
from cratekit.acquire.adapter import AdapterSettings, TrackOutcome, classify_unavailable
from cratekit.cli import faults
from cratekit.core import config, jobs, jobs_drive, provider_gate
from cratekit.core.cause import CratekitError, ProviderNoAnswer, Scope, refuse
from cratekit.core.exit_codes import ExitCode
from cratekit.core.provider_gate import Gate, GateSettings
from cratekit.modules.outbound import account, tidal_account
from tests.test_provider_gate import _config_data, _record_session

#: What the listener does with a request instead of answering it.
SILENT, HALF, SLOW = "silent", "half", "slow"

CONNECT_S, READ_S = 0.3, 0.4
#: The slow answer: longer in all than the limit, and never silent for near as long.
PIECES, GAP_S = 16, 0.05
#: The most connections asked of a queue that is full after one on macOS and two on Linux.
FILLERS = 8


class Listener:
    """A provider on this machine. ``answers`` says what it does with each request."""

    def __init__(self) -> None:
        self.asked: list[tuple[str, str]] = []
        self.sent: list[str] = []
        self.answers: Callable[[str, str], Any] = lambda _method, _path: {}
        self.over = threading.Event()
        listener = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def _serve(self) -> None:
                path = self.path.partition("?")[0]
                length = int(self.headers.get("Content-Length") or 0)
                listener.sent.append(self.rfile.read(length).decode())
                listener.asked.append((self.command, path))
                said = listener.answers(self.command, path)
                if said is SILENT:
                    listener.over.wait(20)
                    self.close_connection = True
                    return
                self.send_response(200)
                self.send_header("ETag", "1")
                if said is SLOW:
                    self.send_header("Content-Length", str(PIECES))
                    self.end_headers()
                    for _ in range(PIECES):
                        self.wfile.write(b"x")
                        self.wfile.flush()
                        time.sleep(GAP_S)
                    return
                body = json.dumps(said).encode()
                self.send_header("Content-Length", str(len(body) + (50 if said is HALF else 0)))
                self.end_headers()
                self.wfile.write(body)
                self.wfile.flush()
                if said is HALF:
                    listener.over.wait(20)
                    self.close_connection = True

            do_GET = do_POST = do_PUT = do_DELETE = _serve  # noqa: N815 - the server's names

            def log_message(self, *_args: object) -> None:
                return None

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True).start()

    def close(self) -> None:
        self.over.set()
        self.server.shutdown()
        self.server.server_close()

    def count(self, method: str) -> int:
        return sum(1 for asked, _path in self.asked if asked == method)


@pytest.fixture
def listener():
    with closing(Listener()) as made:
        yield made


@pytest.fixture
def gate(tmp_path) -> Gate:
    return Gate(
        GateSettings(min_interval_s=0.001, connect_timeout_s=CONNECT_S, read_timeout_s=READ_S),
        path=tmp_path / "gate.json", lock_path=tmp_path / "gate.lock",
    )


@pytest.fixture
def web(gate) -> requests.Session:
    session = requests.Session()
    session.trust_env = False
    gate.attach(SimpleNamespace(request_session=session))
    return session


@pytest.fixture
def client(gate, listener) -> tidalapi.Session:
    """The installed client, signed in to the listener, behind the gate."""
    session = tidalapi.Session()
    session.request_session.trust_env = False
    session.config.api_v1_location = session.config.api_v2_location = f"{listener.url}/"
    session.config.api_oauth2_token = f"{listener.url}/oauth2/token"
    session.session_id, session.country_code = "FAKE-session", "US"
    gate.attach(session)
    return session


def playlist_body(count: int = 3) -> dict[str, Any]:
    return {
        "uuid": "mine", "title": "Mine", "image": "", "squareImage": "", "duration": 1,
        "numberOfTracks": count, "numberOfVideos": 0, "description": "", "type": "USER",
        "publicPlaylist": False, "popularity": 0, "promotedArtists": None, "creator": {"id": 1},
    }


def lock_is_free(gate: Gate) -> bool:
    fd = os.open(gate.lock_path, os.O_RDWR)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    finally:
        os.close(fd)
    return True


def silence(action: Callable[[], Any]) -> ProviderNoAnswer:
    """The silence ``action`` must end in, well before the listener would let go."""
    began = time.monotonic()
    with pytest.raises(ProviderNoAnswer) as caught:
        action()
    assert time.monotonic() - began < 10
    assert str(caught.value).startswith("Tidal did not answer in time")
    return caught.value


@contextmanager
def full_queue(backlog: int = 1) -> Iterator[str]:
    """The address of a listener seen to take no more connections, or the test fails.

    A backlog of 1 and never 0, which macOS reads as its longest, 128 (U1250). What is seen
    is two connections in a row left waiting for longer than the call under test will wait,
    since one alone may only have been lost."""
    with closing(socket.socket()) as full:
        full.bind(("127.0.0.1", 0))
        full.listen(backlog)
        fillers: list[socket.socket] = []
        try:
            waiting = 0
            while waiting < 2:
                if len(fillers) == FILLERS:
                    pytest.fail(f"the listener's queue is not full after {FILLERS} connections")
                fillers.append(socket.socket())
                fillers[-1].settimeout(2 * CONNECT_S)
                try:
                    fillers[-1].connect(full.getsockname())
                    waiting = 0
                except TimeoutError:
                    waiting += 1
            yield f"http://127.0.0.1:{full.getsockname()[1]}"
        finally:
            for one in fillers:
                one.close()


# ── The limit ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("how", [SILENT, HALF])
def test_a_call_that_meets_silence_ends_and_the_next_can_start(listener, gate, web, how):
    """Never a word, or half an answer and then none: the lock is free and the next call goes."""
    listener.answers = lambda _method, path: how if path == "/first" else {}
    met = silence(lambda: web.get(f"{listener.url}/first"))
    assert "nothing more came" in str(met) and not met.unknown
    assert lock_is_free(gate)
    assert web.get(f"{listener.url}/second").status_code == 200


def test_the_lock_is_held_while_the_call_waits(listener, gate, web):
    """So a free lock afterwards is the limit's doing."""
    listener.answers = lambda _method, _path: SILENT
    ended: list[ProviderNoAnswer] = []
    waiting = threading.Thread(target=lambda: ended.append(silence(lambda: web.get(listener.url))))
    waiting.start()
    while not listener.asked:
        time.sleep(0.005)
    assert not lock_is_free(gate)
    waiting.join(10)
    assert ended and lock_is_free(gate)


def test_a_provider_that_takes_no_connection_ends_at_the_other_limit(web):
    """A listener whose queue is full, as a dead route looks from here."""
    with full_queue() as url:
        met = silence(lambda: web.post(f"{url}/x"))
    assert "no connection was made" in str(met)
    assert not met.unknown, "a request never sent changed nothing"


def test_a_queue_with_room_left_is_said_to_be_not_full():
    """The ground of the test above fails by its own name, never as the wrong words (U1250)."""
    with pytest.raises(pytest.fail.Exception, match="queue is not full"):
        with full_queue(backlog=2 * FILLERS):
            pass


def test_a_slow_answer_that_keeps_coming_is_never_cut_off(listener, web):
    listener.answers = lambda _method, _path: SLOW
    began = time.monotonic()
    assert web.get(listener.url).content == b"x" * PIECES
    assert time.monotonic() - began > READ_S * 1.5, "the answer was not longer than the limit"


def test_a_callers_own_limit_is_kept_and_every_other_call_gets_the_gates(gate):
    given: list[Any] = []
    transport = SimpleNamespace(
        request=lambda *args, **kwargs: given.append(kwargs.get("timeout", args[8:]))
    )
    gate.attach(SimpleNamespace(request_session=transport))
    transport.request("GET", "u")
    transport.request("GET", "u", timeout=None)
    transport.request("GET", "u", timeout=5)
    transport.request("GET", "u", None, None, None, None, None, None, 7)
    assert given == [(CONNECT_S, READ_S), (CONNECT_S, READ_S), 5, (7,)]


def test_a_callers_own_shorter_limit_ends_the_call(listener, web):
    listener.answers = lambda _method, _path: SILENT
    began = time.monotonic()
    silence(lambda: web.get(listener.url, timeout=0.05))
    assert time.monotonic() - began < READ_S


def test_a_connection_refused_or_reset_is_not_silence(gate, web):
    """And one met while handling a silence stays its own failure."""
    with closing(socket.socket()) as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    try:
        raise ProviderNoAnswer("an earlier call")
    except ProviderNoAnswer:
        with pytest.raises(requests.ConnectionError):
            web.get(f"http://127.0.0.1:{port}/")
    assert lock_is_free(gate)
    gate.raise_if_unanswered()


def test_a_silence_is_forgotten_once_the_provider_answers(listener, gate, web):
    listener.answers = lambda _method, path: SILENT if path == "/first" else {}
    silence(lambda: web.get(f"{listener.url}/first"))
    with pytest.raises(jobs.Parked):
        gate.raise_if_unanswered()
    web.get(f"{listener.url}/second")
    gate.raise_if_unanswered()


# ── A read, and what the words are read as ───────────────────────────────

def test_a_read_is_asked_again_only_on_the_ladder_it_had(listener, gate, web):
    listener.answers = lambda _method, _path: SILENT if len(listener.asked) < 3 else {}
    slept: list[float] = []
    answer = listing.fetch_with_retry(
        lambda _limit, _offset: web.get(listener.url), limit=0, offset=0, max_retries=2,
        sleep=slept.append,
    )
    assert answer.status_code == 200
    assert (listener.count("GET"), gate.calls, len(slept)) == (3, 3, 2)


def test_a_silence_is_neither_a_refusal_nor_a_signed_out_account(listener, client):
    """Through the readers that judge a failure by its words, with nothing of the session quoted."""
    listener.answers = lambda _method, _path: SILENT
    met = silence(lambda: client.playlist("mine"))
    assert "FAKE" not in str(met) and "127.0.0.1" not in str(met)
    vendored.raise_if_session_dead(met)
    assert not vendored.is_rate_limit(met) and not provider_session._rejected(met)
    assert classify_unavailable(met) is TrackOutcome.UNAVAILABLE_TRANSIENT
    assert vendored.describe_cause(met) == str(met)
    cause = account.provider_failure(met, "open the playlist mine").cause
    assert cause.reason == "unavailable-transient" and str(met) in cause.message
    assert cause.message.endswith("resume the job to retry this item")


# ── A write whose answer is lost ─────────────────────────────────────────

ASKS = {
    "add": ("POST", lambda one: one.add(["7"])),
    "removal": ("DELETE", lambda one: one.remove_by_indices([0])),
    "move": ("POST", lambda one: one.move_by_indices([2], 0)),
}


@pytest.mark.parametrize("kind", ASKS)
def test_a_write_with_no_answer_says_it_may_have_been_made(listener, client, kind):
    method, ask = ASKS[kind]
    listener.answers = lambda asked, _path: SILENT if asked == method else playlist_body()
    opened = UserPlaylist(client, "mine")
    met = silence(lambda: ask(opened))
    assert met.unknown and "whether the change was made is not known" in str(met)
    assert listener.count(method) == 1


@pytest.fixture
def remote(client, monkeypatch) -> tidal_account.TidalAccount:
    """The adapter over the installed client, the playlist's reading known."""
    made = tidal_account.TidalAccount(client, sleep=lambda _seconds: None)
    parser = client.playlist
    monkeypatch.setattr(
        client, "playlist", lambda where=None: UserPlaylist(client, where) if where else parser()
    )
    monkeypatch.setattr(made, "_vouched", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(
        made, "_settled",
        lambda where, *_args, **_kwargs: (UserPlaylist(client, where), ["1", "2", "3"], False),
    )
    monkeypatch.setattr(listing, "unpaged_start_is_stale", lambda *_args, **_kwargs: False)
    made._members["mine"] = ["1", "2", "3"]
    return made


def lost(listener: Listener, method: str, *, after: bool, action: Callable[[], Any]) -> CratekitError:
    """What the adapter raises when ``method`` meets silence, or is answered and the client's read
    ``after`` it does."""

    def answers(asked: str, _path: str) -> Any:
        if asked == method:
            return {"addedItemIds": []} if after else SILENT
        return SILENT if after and listener.count(method) else playlist_body()

    listener.answers = answers
    with pytest.raises(CratekitError) as caught:
        action()
    cause = caught.value.cause
    assert (cause.reason, cause.scope) == ("unavailable-transient", Scope.ITEM)
    assert "Tidal did not answer in time" in cause.message
    return caught.value


@pytest.mark.parametrize("after", [False, True], ids=["the-write", "the-read-after-it"])
@pytest.mark.parametrize("kind", ["removal", "move"])
def test_a_removal_or_a_move_with_no_answer_is_sent_once_and_said_as_not_known(
    listener, remote, kind, after
):
    action = {
        "removal": lambda: remote.remove_tracks("mine", ("1",)),
        "move": lambda: remote.order_tracks("mine", ("3", "1", "2")),
    }[kind]
    said = lost(listener, ASKS[kind][0], after=after, action=action).cause.message
    assert listener.count(ASKS[kind][0]) == 1
    assert "it may have been done all the same" in said and "resume the job" not in said


def test_a_create_with_no_answer_is_sent_once_and_said_as_not_known(listener, client, remote):
    client.user = SimpleNamespace(
        create_playlist=lambda name, _about: client.request.request("PUT", "create", {"name": name})
    )
    said = lost(listener, "PUT", after=False, action=lambda: remote.create_playlist("Mine"))
    assert listener.count("PUT") == 1
    assert "it may have been done all the same" in said.cause.message


@pytest.mark.parametrize("after", [False, True], ids=["the-write", "the-read-after-it"])
def test_an_add_with_no_answer_is_kept_as_may_have_landed(listener, remote, after):
    """Its one retry, as before, asks Tidal to skip what it holds."""
    said = lost(
        listener, "POST", after=after, action=lambda: remote.add_tracks("mine", ("3", "7", "8"))
    ).cause.message
    # A read after an answered add leaves nothing to look for: the retry skips what is there.
    assert ("it may have been done all the same" in said) is not after
    assert remote.unanswered("mine") == ("7", "8")
    posts = [body for body in listener.sent if body]
    assert listener.count("POST") == len(posts) <= 1 + tidal_account.WRITE_RETRIES
    assert posts and all("onDupes=SKIP" in body for body in posts)


# ── The sign in ──────────────────────────────────────────────────────────

def test_a_login_with_no_answer_is_an_outage_and_not_a_rejected_session(
    listener, client, gate, monkeypatch
):
    listener.answers = lambda _method, _path: SILENT
    monkeypatch.setattr(provider_session, "CLIENT_FACTORY", lambda: client)
    _record_session()
    with pytest.raises(provider_session.ProviderUnavailable) as caught:
        provider_session.client_session(gate=gate)
    assert "Tidal did not answer in time" in str(caught.value)


def test_a_silent_token_refresh_is_not_said_as_a_change(listener, client):
    listener.answers = lambda _method, _path: SILENT
    assert not silence(lambda: client.token_refresh("FAKE-value")).unknown


def _downloader(tmp_path: Path, gate: Gate, **kwargs: Any) -> vendored._VendoredSource:
    settings = AdapterSettings(download_staging=tmp_path, gate=gate.settings)
    source = vendored._VendoredSource(settings, tmp_path / "token.json", **kwargs)
    source._gate = gate
    return source


@pytest.mark.parametrize("how", ["silent", "refused"])
def test_the_downloaders_login_with_no_answer_parks_and_a_refused_one_still_asks_for_a_sign_in(
    listener, client, gate, tmp_path, monkeypatch, how
):
    """The tool answers "no" over every failure, its own login driven here."""
    import cratekit._vendor.downloader.config as tool

    listener.answers = lambda _method, _path: SILENT if how == "silent" else {"not": "a session"}
    data = SimpleNamespace(
        token_type="Bearer", access_token="FAKE-value-1", refresh_token="FAKE-value-2",
        expiry_time=0.0, is_pkce=True,
    )

    class Tidal:
        login_token = tool.Tidal.login_token

        def __init__(self, _settings: Any) -> None:
            self.session, self.data = client, data
            self.file_path = str(tmp_path / "none")

        def read(self, _path: str) -> bool:
            return True

    monkeypatch.setattr(tool, "Settings", lambda: SimpleNamespace(data=SimpleNamespace()))
    monkeypatch.setattr(tool, "Tidal", Tidal)
    monkeypatch.setattr(vendored, "apply_settings", lambda *_args: None)
    source = _downloader(tmp_path, gate)
    if how == "refused":
        with pytest.raises(vendored.AdapterAuthFailed):
            source.authenticate()
        return
    with pytest.raises(jobs.Parked) as caught:
        source.authenticate()
    assert caught.value.cause.reason == "provider-no-answer"


def test_a_confirming_lookup_with_no_answer_is_not_a_dead_session(listener, gate, client, tmp_path):
    """A refused stream asks one more lookup whether the session lives; silence says neither."""
    session = SimpleNamespace(
        track=lambda key: client.request.request("GET", f"tracks/{key}"),
        request_session=client.request_session,
    )
    source = _downloader(tmp_path, gate, session=session)
    source._looked_up.add("5")
    listener.answers = lambda _method, _path: SILENT
    refused = RuntimeError(f"401 for {vendored.STREAM_ENDPOINT}")
    silence(lambda: source._judge_stream(refused, "5"))
    assert source._refused is None


# ── Where nothing nearer said so ─────────────────────────────────────────

@pytest.mark.parametrize("unknown", [False, True])
def test_a_silence_nothing_translated_has_its_own_reason_at_a_verb_and_at_an_item(unknown):
    met = ProviderNoAnswer("Tidal did not answer in time", unknown=unknown)
    wrapped = RuntimeError("the read failed")
    wrapped.__cause__ = met
    item = jobs_drive._internal_item_cause(SimpleNamespace(item_id="one"), wrapped)
    verb = faults.cause_of(met, "run", kept=False)
    for cause in (item, verb):
        assert (cause.reason, cause.code) == ("provider-no-answer", ExitCode.UPSTREAM_UNAVAILABLE)
        assert cause.message == str(met) and cause.retryable is not unknown
        assert any("whether the change was made" in step for step in cause.remediation.steps) is unknown
    assert (item.scope, verb.scope) == (Scope.ITEM, Scope.RUN)
    handled = refuse("internal-error", "a defect met while handling it")
    handled.__context__ = met
    assert faults.cause_of(handled, "run", kept=False).reason == "internal-error"


# ── The settings ─────────────────────────────────────────────────────────

KEYS = ("connect_timeout_s", "read_timeout_s")


def test_the_limits_are_ten_and_sixty_unless_a_setting_says_otherwise(tmp_path):
    assert [getattr(GateSettings(), key) for key in KEYS] == [10, 60]
    cfg = config.from_dict(_config_data(tmp_path, provider=dict(zip(KEYS, (3, 20)))))
    settings = GateSettings.from_config(cfg)
    assert [getattr(settings, key) for key in KEYS] == [3, 20]


@pytest.mark.parametrize("key", KEYS)
@pytest.mark.parametrize("value", [0, -1, 121, 1.5, True, "10"])
def test_a_limit_that_is_not_a_whole_number_from_1_to_120_is_refused(tmp_path, key, value):
    data = _config_data(tmp_path, provider={key: value})
    [problem] = config.validate(data)
    assert f"provider.{key}" in problem and "no value that switches the limit off" in problem
    with pytest.raises(config.ConfigError):
        config.from_dict(data)


@pytest.mark.parametrize("value", [1, 120])
def test_the_ends_of_the_range_are_taken(tmp_path, value):
    assert config.validate(_config_data(tmp_path, provider=dict.fromkeys(KEYS, value))) == []


def test_the_longest_either_limit_may_be_is_the_wait_another_command_gives_the_lock():
    assert provider_gate.LOCK_WAIT_S == 120
