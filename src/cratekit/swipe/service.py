"""``crate swipe serve``: the Mac's side of the swipe app, for paired phones.

Version 1 of the routes U995 wrote into ``web/contract.json`` beside this file,
implemented exactly: the pairing exchange, the playlist tree, a deal of tracks
that have a clip, a clip, a cover, the active taxonomy's genre folders, a batch of
answers in, this phone's history and the Mac's status (U1009), read by
:func:`cratekit.swipe.status.facts`, the function ``crate status``'s glance
reads, and changing nothing; and since U1010 the counts of what waits at the
apply gate and the phone's Approve of them, :mod:`cratekit.swipe.approve`; and since U1058 each phone's
share of the work beside all phones', :func:`cratekit.swipe.status.shares`; and since U1187 the
landing waiting at its gate and a phone's Approve of it, :mod:`cratekit.swipe.landing`, for a
phone the Mac turned landing approval on for. Every reply is JSON carrying the version,
but a clip and a cover. The app's own files are served from the package.

**Who may ask.** Every route under the prefix but the pairing exchange needs a
paired phone's token, compared in constant time, and a missing, wrong or
revoked token gets one answer, 401, the same bytes for each.

**Applying on its own** (U994). With ``swipe.auto_apply`` on, each batch
recorded asks :class:`cratekit.swipe.auto_apply.Runner` for a run, which starts
once the answers have stopped coming for a minute (U1229) and runs
``crate swipe apply --unattended`` and answers its gate as ``app``,
within ``swipe.auto_apply_max_removals`` (U1235), one run at a time. The history says beside each waiting answer why
it waits, and beside each applied one who applied it, on which run and when. Wrong pairing
codes are counted twice: in the store, where five spend a code, and here, where
ten in ten minutes answer 429 to every exchange until the window passes.

**Where it listens.** The loopback address and nothing else: there is no
option to listen anywhere else, and Tailscale's own HTTPS front is what a phone
reaches. **What it touches.** The answers store, the clip cache read only, and
the database through a read only copy, by way of the deal verbs' engine. Its
routes open no database for writing; only the unattended run and a phone's
Approve do, through ``swipe apply``'s own write handle, and a phone's Approve of a
landing, through the landing verb's own (U1187), one at a time. It starts or stops no rekordbox process,
and calls no outside service. A clip or cover is the file the cache's
index names, served only if it resolves to a file directly in the cache folder.

``App.handle`` is the whole of it, a request in and a ``Response`` out, so the
tests drive it with no socket; ``make_server`` is the thin adapter.

Layer: modules.
"""

from __future__ import annotations

import json
import re
import sys
import threading
import time
from collections import deque
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from cratekit.cli.output import timestamp
from cratekit.core import active_taxonomy, config
from cratekit.core.cause import CratekitError
from cratekit.swipe import (
    answers,
    approve,
    auto_apply,
    clips,
    deck,
    landing,
    left,
    phones,
    rules,
    status,
    store,
)

#: The routes' version and the prefix every route but the app's files is under.
VERSION = 1
PREFIX = "/api/v1"

#: The only address the service listens on. Not a setting, and no flag moves it.
LOOPBACK = "127.0.0.1"
DEFAULT_PORT = 8473

#: The largest body a request may carry, and the bounds the contract puts on
#: a deal's count and the history's length.
MAX_BODY = 1 << 20
DEAL_MAX = 50
DEAL_DEFAULT = 6
HISTORY_MAX = 200
#: The most rows one deal may name as let go by the phone (U1027, U1045), a
#: generous bound on what one deal's room making or one switch can let go.
RELEASED_MAX = 1000
#: The most deals made at once (U1229), since each opens a copy of the database,
#: and the seconds one more waits for a place before it is told to try again.
DEALS_AT_ONCE = 2
DEAL_WAIT_SECONDS = 5.0
HISTORY_DEFAULT = 50

#: Wrong pairing codes this process takes in a window before it answers 429.
PAIR_FAILURES = 10
PAIR_WINDOW_SECONDS = 600.0

#: The app's own files: a flat name in ``web/`` with one of these suffixes.
WEB_ROOT = Path(__file__).resolve().parent / "web"
_WEB_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}")
_WEB_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json",
    ".webmanifest": "application/manifest+json",
    ".png": "image/png",
    ".svg": "image/svg+xml",
}
#: What the app's own files carry beside every reply's headers: no page may
#: frame them, which the page's own meta element cannot say (the contract).
_WEB_HEADERS = {"Content-Security-Policy": "frame-ancestors 'none'"}
_MEDIA = {clips.CLIP_SUFFIX: "audio/mp4", clips.COVER_SUFFIX: "image/jpeg"}

#: A row id a clip's address may carry, as rekordbox's are. A row whose id is
#: anything else is not dealt, so no address is ever escaped or unescaped.
_PLAIN_ROW = re.compile(r"[0-9A-Za-z_-]{1,64}")

#: The error codes a reply carries; a refusal from an engine carries its own.
TOKEN_REFUSED = "swipe-token-refused"
PAIR_REFUSED = "swipe-pair-refused"
PAIR_LIMITED = "swipe-pair-limited"
NOT_FOUND = "swipe-not-found"
REQUEST_INVALID = "swipe-request-invalid"
SERVICE_FAILED = "swipe-service-failed"
DEAL_BUSY = "swipe-deal-busy"

_JSON = "application/json"
_AUTH_PREFIX = "bearer "


@dataclass(frozen=True, slots=True)
class Response:
    """One reply: a status, a media type and the bytes."""

    status: int
    body: bytes
    content_type: str = _JSON
    headers: Mapping[str, str] = field(default_factory=dict)

    def json(self) -> Any:
        return json.loads(self.body)


def _reply(status: int, payload: Mapping[str, Any]) -> Response:
    data = {"version": VERSION, **payload}
    return Response(status, json.dumps(data, sort_keys=True).encode("utf-8"))


def _error(status: int, code: str, message: str) -> Response:
    return _reply(status, {"error": {"code": code, "message": message}})


_REFUSED = _error(401, TOKEN_REFUSED, "this phone is not paired with this library; pair it again")


class _Refused(Exception):
    """A request answered with an error, raised from inside a route."""

    def __init__(self, response: Response) -> None:
        super().__init__(response.status)
        self.response = response


def _bad(message: str, code: str = REQUEST_INVALID) -> _Refused:
    return _Refused(_error(400, code, message))


def swipes(context: rules.Context, phone: str) -> dict[str, str]:
    """What this phone's like and dislike do now, for the app to say on the card (U1003).
    Read only: no route changes a cap or a setting."""
    cap = context.cap(phone)
    return {
        "like": rules.does(answers.Kind.LIKE, context.settings, cap),
        "dislike": rules.does(answers.Kind.DISLIKE, context.settings, cap),
    }


def _whole(query: Mapping[str, list[str]], name: str, default: int, top: int) -> int:
    """A query's whole number from 1 to ``top``, or its default when absent."""
    given = query.get(name)
    if not given:
        return default
    text = given[-1]
    if not (text.isascii() and text.isdigit() and len(text) <= 6) or not 1 <= int(text) <= top:
        raise _bad(f"{name} must be a whole number from 1 to {top}, not {text!r}")
    return int(text)


def _released(query: Mapping[str, list[str]]) -> tuple[str, ...]:
    """The rows a deal names as let go, each a plain row id, or none when absent."""
    given = query.get("released")
    if not given or not given[-1]:
        return ()
    named = given[-1].split(",")
    if len(named) > RELEASED_MAX or not all(_PLAIN_ROW.fullmatch(one) for one in named):
        raise _bad(f"released names at most {RELEASED_MAX} row ids, separated by commas")
    return tuple(named)


def _named(index: Mapping[str, Mapping[str, Any]], content_id: str, which: str) -> str | None:
    """The clip or cover the index names for a row, a plain file name or None; no file
    is looked for (U1229)."""
    if not _PLAIN_ROW.fullmatch(content_id):
        return None
    entry = index.get(content_id)
    named = entry.get(which) if entry else None
    if not isinstance(named, str) or not named or Path(named).name != named:
        return None
    return named


def cached(folder: Path, content_id: str, which: str,
           index: Mapping[str, Mapping[str, Any]] | None = None) -> Path | None:
    """The clip or cover the cache's index names for a row, or None.

    Only the file the index names, and only when it resolves to a file directly
    inside the cache folder: never a path made from the row or the address, and
    never one a separator, a parent hop or a link takes anywhere else. A row
    whose id is not plain has none. ``index``, when given, is the index already
    read, so a deal reads it once.
    """
    named = _named(clips.read_index(folder) if index is None else index, content_id, which)
    if named is None:
        return None
    try:
        root = folder.resolve(strict=True)
        target = (root / named).resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    if target.parent != root or not target.is_file():
        return None
    return target


class _Limit:
    """Wrong pairing codes in a sliding window, shared by every request thread."""

    def __init__(self, clock: Callable[[], float]) -> None:
        self._clock = clock
        self._failures: deque[float] = deque()
        self._lock = threading.Lock()

    def _trim(self) -> None:
        edge = self._clock() - PAIR_WINDOW_SECONDS
        while self._failures and self._failures[0] <= edge:
            self._failures.popleft()

    def exceeded(self) -> bool:
        with self._lock:
            self._trim()
            return len(self._failures) >= PAIR_FAILURES

    def failed(self) -> None:
        with self._lock:
            self._failures.append(self._clock())


class App:
    """The routes, a request in and a ``Response`` out."""

    def __init__(
        self, cfg: config.Config, *, web_root: Path | None = None,
        now: Callable[[], datetime] | None = None, clock: Callable[[], float] | None = None,
        runner: auto_apply.Runner | None = None, wiring: auto_apply.Wiring | None = None,
    ) -> None:
        self.cfg = cfg
        self.web_root = web_root or WEB_ROOT
        self.folder = clips.cache_dir(cfg.library.root, cfg.library.volume_id)
        self._now = now or (lambda: datetime.now(timezone.utc))
        self._limit = _Limit(clock or time.monotonic)
        self.served = 0
        #: The unattended applier, read from the setting when the service starts
        #: (U994), wired to the dispatcher by the verb's own layer.
        self.runner = runner if runner is not None else (
            auto_apply.Runner(cfg, partial(auto_apply.run_once, wiring=wiring))
            if cfg.swipe.auto_apply and wiring is not None else None
        )
        #: What a phone's Approve drives (U1010), and the one lock every apply holds.
        self.wiring = wiring
        self._one_apply = self.runner.guard if self.runner is not None else threading.Lock()
        #: U1058. Each digest a phone's Approve applied, to that phone, held under the lock.
        self._applied: dict[str, str] = {}
        #: U1187. Each landing, by run and digest, a phone's Approve landed, to that phone.
        self._landed: dict[tuple[str, str], str] = {}
        #: U1229. A place for each deal under way.
        self._deals = threading.BoundedSemaphore(DEALS_AT_ONCE)

    # ── the one entry point ──────────────────────────────────────────────────

    def handle(self, method: str, target: str, headers: Mapping[str, str],
               body: bytes = b"") -> Response:
        self.served += 1
        try:
            parts = urlsplit(target)
        except ValueError:
            return _error(400, REQUEST_INVALID, "the request's address could not be read")
        path, query = parts.path, parse_qs(parts.query, keep_blank_values=True)
        try:
            if path != PREFIX and not path.startswith(PREFIX + "/"):
                return self._web(method, path)
            if path == PREFIX + "/pair":
                return self._pair(method, body)
            phone = self._phone(headers)
            if phone is None:
                return _REFUSED
            return self._route(method, path[len(PREFIX):], query, body, phone)
        except _Refused as refused:
            return refused.response
        except CratekitError as exc:
            cause = exc.cause
            status = 404 if cause.reason == "swipe-playlist-unknown" else (
                400 if cause.reason == "swipe-batch-invalid" else 503)
            return _error(status, cause.reason, cause.message)
        except Exception as exc:  # noqa: BLE001 - one failed request never stops the service
            print(f"crate swipe serve: {method} {path} failed: {exc!r}", file=sys.stderr)
            return _error(500, SERVICE_FAILED, "the Mac could not answer this request")

    def _phone(self, headers: Mapping[str, str]) -> str | None:
        given = ""
        for name, value in headers.items():
            if name.lower() == "authorization":
                given = value
        token = given[len(_AUTH_PREFIX):].strip() if given.lower().startswith(_AUTH_PREFIX) else ""
        with store.open_store(self.cfg) as held:
            found = phones.phone_for(held, token)
        return found if token else None

    def _route(self, method: str, path: str, query: Mapping[str, list[str]], body: bytes,
               phone: str) -> Response:
        for name, verb, handler in (
            ("/playlists", "GET", self._playlists), ("/deal", "GET", self._deal),
            ("/genres", "GET", self._genres), ("/answers", "POST", self._answers),
            ("/history", "GET", self._history), ("/status", "GET", self._status),
            ("/approval", "GET", self._approval), ("/approve", "POST", self._approve),
            ("/shares", "GET", self._shares),
            ("/landing", "GET", self._landing), ("/land", "POST", self._land),
        ):
            if path == name:
                if method != verb:
                    return _error(405, REQUEST_INVALID, f"{path} takes {verb} only")
                return handler(phone=phone, query=query, body=body)
        for name, which in (("/clip/", "clip"), ("/cover/", "cover")):
            if path.startswith(name):
                if method != "GET":
                    return _error(405, REQUEST_INVALID, f"{name} takes GET only")
                return self._file(path[len(name):], which)
        return _error(404, NOT_FOUND, f"there is no route {PREFIX}{path}")

    # ── the routes ───────────────────────────────────────────────────────────

    def _pair(self, method: str, body: bytes) -> Response:
        if method != "POST":
            return _error(405, REQUEST_INVALID, "pairing takes POST only")
        if self._limit.exceeded():
            return _error(429, PAIR_LIMITED,
                          "too many wrong codes; wait ten minutes and show a new code")
        sent = self._json(body)
        if not isinstance(sent, dict):
            raise _bad("a pairing request is a JSON object with a code")
        with store.open_store(self.cfg) as held:
            paired = phones.exchange(held, sent.get("code"), sent.get("name"), self._now())
        if paired is None:
            self._limit.failed()
            return _error(403, PAIR_REFUSED,
                          "that code is wrong, used or expired; run crate swipe pair for a new one")
        phone, token = paired
        return _reply(200, {"phone": phone, "token": token})

    def _playlists(self, **_ignored: Any) -> Response:
        from cratekit.swipe import deal_cli

        index = clips.read_index(self.folder)
        # Counted by the deal's own test, so a track with no clip is not promised.
        return _reply(200, {"items": deal_cli.tree(self.cfg, members=True),
                            "new": deal_cli.new_downloads(
                                self.cfg, keep=lambda row: cached(self.folder, row, "clip", index) is not None)})

    def _deal(self, *, phone: str, query: Mapping[str, list[str]], **_ignored: Any) -> Response:
        from cratekit.swipe import deal_cli

        count = _whole(query, "count", DEAL_DEFAULT, DEAL_MAX)
        released = _released(query)
        order = query.get("order", [None])[-1]
        if order is not None and order not in deck.ORDERS:
            raise _bad(f"order is one of {', '.join(deck.ORDERS)}, not {order!r}")
        playlist = query.get("playlist", [None])[-1]
        if playlist is not None and not playlist.strip():
            raise _bad("playlist names a playlist id, or is left out")
        source = query.get("source", [None])[-1]
        if source is not None and source not in deck.SOURCES:
            raise _bad(f"source is {' or '.join(deck.SOURCES)}, or is left out, not {source!r}")
        if source is not None and playlist is not None:
            raise _bad("a deal names a playlist or a source, not both")
        if not self._deals.acquire(timeout=DEAL_WAIT_SECONDS):
            # Before anything is read, let go or recorded, so the same deal can be asked again.
            return _error(503, DEAL_BUSY, "the Mac is busy dealing tracks; try again in a moment")
        try:
            index = clips.read_index(self.folder)
            # A row is in the deal by the index alone; its file is looked for only as
            # the row is about to be dealt (U1229).
            items, left = deal_cli.deal_items(
                self.cfg, phone, count=count, playlist=playlist, seed=None,
                keep=lambda content_id: _named(index, content_id, "clip") is not None,
                present=lambda content_id: cached(self.folder, content_id, "clip", index) is not None,
                released=released, order=order, source=source,
            )
        finally:
            self._deals.release()
        tracks = []
        for item in items:
            row = item["content_id"]
            cover = cached(self.folder, row, "cover", index)
            tracks.append({
                **item,
                "clip": f"{PREFIX}/clip/{row}",
                "cover": f"{PREFIX}/cover/{row}" if cover else None,
            })
        with store.open_store(self.cfg) as held:
            context = store.read_context(held, self.cfg)
        return _reply(200, {"left": left, "tracks": tracks, "swipes": swipes(context, phone)})

    def _file(self, content_id: str, which: str) -> Response:
        found = cached(self.folder, content_id, which)
        if found is None:
            return _error(404, NOT_FOUND, f"there is no {which} for that track")
        return Response(200, found.read_bytes(), _MEDIA.get(found.suffix, "application/octet-stream"))

    def _genres(self, **_ignored: Any) -> Response:
        from cratekit.swipe import genres

        # EVERY GENRE FOLDER A WORD FILES INTO (U1065), non electronic ones
        # included; ``genres`` keeps its shape for an older phone, the words alone.
        offered = genres.folders(active_taxonomy.load(self.cfg))
        return _reply(200, {
            "taxonomy": self.cfg.taxonomy.template,
            "genres": [one.genre for one in offered],
            "folders": [one.to_json() for one in offered],
        })

    def _answers(self, *, phone: str, body: bytes, **_ignored: Any) -> Response:
        from cratekit.swipe.cli import _is_genre, _why_not

        try:
            text = body.decode("utf-8")
        except UnicodeDecodeError:
            raise _bad("the batch is not UTF-8 text, so none of it was recorded",
                       "swipe-batch-invalid") from None
        try:
            parsed = answers.parse_batch(text, _is_genre(self.cfg, text), _why_not(self.cfg))
        except RecursionError:
            raise _bad("the batch is nested too deeply to read, so none of it was recorded",
                       "swipe-batch-invalid") from None
        # No phone speaks for another: a batch naming any phone but the one the
        # token is refused whole, as the contract says. The phone then sends each
        # answer alone and keeps one refused in its History (U995).
        if any(a.phone != phone for a in parsed):
            raise _bad("the batch names another phone, so none of it was recorded",
                       "swipe-batch-invalid")
        with store.open_store(self.cfg) as held:
            replies = store.record(held, parsed, now=timestamp())
        if self.runner is not None:
            # After the batch is recorded, never before: the run reads it from the store.
            # One resent with nothing new asks for a run too, and puts none off (U1229).
            self.runner.kick(new=any(r.outcome != store.ALREADY_RECORDED for r in replies))
        return _reply(200, {"results": [r.to_json() for r in replies]})

    def _history(self, *, phone: str, query: Mapping[str, list[str]], **_ignored: Any) -> Response:
        limit = _whole(query, "limit", HISTORY_DEFAULT, HISTORY_MAX)
        with store.open_store(self.cfg) as held:
            rows = store.phone_history(held, phone, limit)
            last = None if status.lifted(held.conn) else store.last_run(held)
            by = store.applied_by(held)
            unacted = left.unacted(held.conn, self.cfg)
        shown = [{
            "id": r.answer.answer_id, "content_id": r.answer.content_id,
            "artist": r.answer.artist, "title": r.answer.title, "kind": str(r.answer.kind),
            "value": r.answer.value, "phone_time": r.answer.phone_time,
            "state": str(r.state), "reason": self._reason(r, last, by, unacted.get(r.arrival)),
        } for r in rows]
        return _reply(200, {"answers": shown})

    def _status(self, *, phone: str, **_ignored: Any) -> Response:
        """Why answers wait, the last apply, and how many of this phone's wait (U1009)."""
        with store.open_store(self.cfg) as held:
            found = status.facts(
                held.conn, cfg=self.cfg, on=self.runner is not None, holding=lambda: status.blockers(self.cfg))
        return _reply(200, {
            "reason": found["reason"], "last_apply": found["last_apply"],
            # U1080: every blocker holding answers now, read live, beside the last run's reason.
            "blockers": found["blockers"],
            # U1235: what the last run would have removed, over the limit with nobody at the gate.
            "over_limit": found["over_limit"],
            "waiting": found["waiting"].get(phone, 0),
            # A run the last batch started may still be under way, or a phone's
            # Approve: the phone says so and reads again, never showing the run
            # before it as now.
            # A run that only waits for the answers to stop (U1229) is said where nothing
            # holds it. Where anything does, or the last run waited, the phone says that,
            # and may offer its Approve, which waits for nothing.
            "applying": self._one_apply.locked() or (
                self.runner is not None and self.runner.busy
                and not (self.runner.waiting
                         and (found["reason"] != status.NONE or found["blockers"]))),
            "starts_in": None if self.runner is None else self.runner.starts_in(),
        })

    def _shares(self, *, phone: str, **_ignored: Any) -> Response:
        """This phone's share of the work and all phones' together (U1058); changes nothing."""
        from cratekit.swipe import deal_cli

        with store.open_store(self.cfg) as held:
            found = status.shares(held.conn, cfg=self.cfg, now=self._now(), waits=deal_cli.waits(self.cfg))
        return _reply(200, {
            "phone": found["phones"].get(phone, dict.fromkeys(status.SHARES, 0)),
            "phones": found["all"],
        })

    def _approval(self, *, phone: str, **_ignored: Any) -> Response:
        """The counts of what waits at the apply gate and their digest (U1010), and whether
        this phone may approve a removal (U1053); changes nothing of the library or an answer."""
        return _reply(200, {**approve.shown(self.cfg), "may_remove": approve.may_remove(self.cfg, phone)})

    def _approve(self, *, phone: str, body: bytes, **_ignored: Any) -> Response:
        """Apply the plan the phone was shown, as the phone, under the Mac's rules (U1010)."""
        sent = self._json(body)
        if not isinstance(sent, dict):
            raise _bad("an approval is an object naming the digest it was shown")
        if self.wiring is None:
            return _error(503, SERVICE_FAILED, "this service cannot apply, so nothing was approved")
        done = approve.approve(self.cfg, phone, sent.get("digest"), wiring=self.wiring,
                               lock=self._one_apply, applied=self._applied,
                               by_hand=sent.get("by_hand") is True)
        if done.outcome == approve.REVOKED:
            return _REFUSED
        if done.outcome in approve.HTTP:
            code, reason = approve.HTTP[done.outcome]
            if done.applied_by:
                # Another phone's Approve applied it first (U1058): the same refusal, naming it.
                return _reply(code, {"error": {"code": reason, "message": done.message},
                                     "applied_by": done.applied_by})
            return _error(code, reason, done.message)
        found = done.run
        if done.outcome in (auto_apply.WAITED, auto_apply.PARTLY) and found is not None:
            # The Mac's rules refused: the phone says why on its status line until it
            # next reads the status, since with the setting off nothing lifts it here.
            message = found.message or auto_apply.SAID.get(found.reason, "")
            if found.reason == auto_apply.BACKING_UP and self.runner is not None:
                # U1237: what a run with nobody at the gate may apply is tried again on its own.
                self.runner.kick(new=False)
            return _reply(409, {"error": {"code": approve.WAITS, "message": message},
                                "reason": approve.status_code(found.reason)})
        return _reply(200, {"outcome": done.outcome, "run_id": "" if found is None else found.run_id})

    def _landing(self, *, phone: str, **_ignored: Any) -> Response:
        """The one landing waiting at its gate, for a phone with landing approval on (U1187);
        nothing of it for any other phone. Changes nothing."""
        return _reply(200, landing.shown(self.cfg, phone, self.wiring))

    def _land(self, *, phone: str, body: bytes, **_ignored: Any) -> Response:
        """Approve the landing the phone was shown, as the phone, under the app's rule (U1187)."""
        sent = self._json(body)
        if not isinstance(sent, dict):
            raise _bad("an approval of a landing is an object naming its run and digest")
        if self.wiring is None:
            return _error(503, SERVICE_FAILED, "this service cannot land, so nothing was approved")
        done = landing.approve(self.cfg, phone, sent.get("run_id"), sent.get("digest"),
                               wiring=self.wiring, lock=self._one_apply, applied=self._landed)
        if done.outcome == landing.REVOKED:
            return _REFUSED
        if done.outcome == landing.APPLIED:
            return _reply(200, {"outcome": done.outcome, "run_id": done.run_id})
        code, reason = landing.HTTP[done.outcome]
        error: dict[str, Any] = {"error": {"code": reason, "message": done.message}}
        if done.applied_by:
            error["applied_by"] = done.applied_by
        if done.outcome == landing.WAITS:
            error["reason"] = done.reason
        return _reply(code, error)

    def _reason(self, row: answers.Recorded, last: store.UnattendedRun | None,
                by: Mapping[int, store.AppliedBy], unacted: str | None = None) -> str:
        """The store's reason, or for a waiting answer why it waits, and for an applied
        one who applied it, on which run and when (U994)."""
        if row.state is answers.State.WAITING:
            waits = auto_apply.said(
                last, on=self.runner is not None, kind=str(row.answer.kind), unacted=unacted)
            if waits == auto_apply.NEXT_SYNC and self.runner is not None and self.runner.waiting:
                waits = auto_apply.SOON
            return row.reason if waits is None else waits
        found = by.get(row.arrival)
        if row.state is answers.State.APPLIED and found is not None:
            return f"applied by {found.actor} on run {found.run_id} at {found.applied_at}"
        return row.reason

    # ── the app's own files ──────────────────────────────────────────────────

    def _web(self, method: str, path: str) -> Response:
        if method != "GET":
            return _error(405, REQUEST_INVALID, "the app's files take GET only")
        name = "index.html" if path == "/" else path[1:]
        kind = _WEB_TYPES.get(Path(name).suffix) if _WEB_NAME.fullmatch(name) else None
        if kind is None:
            return _error(404, NOT_FOUND, "there is no such file")
        try:
            root = self.web_root.resolve(strict=True)
            target = (root / name).resolve(strict=True)
        except (OSError, RuntimeError):
            return _error(404, NOT_FOUND, "there is no such file")
        if target.parent != root or not target.is_file():
            return _error(404, NOT_FOUND, "there is no such file")
        return Response(200, target.read_bytes(), kind, headers=_WEB_HEADERS)

    @staticmethod
    def _json(body: bytes) -> Any:
        try:
            return json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, ValueError, RecursionError):
            raise _bad("the request is not JSON") from None


# ── the socket ─────────────────────────────────────────────────────────────────

class _Handler(BaseHTTPRequestHandler):
    """The thin adapter: read the request, hand it to the app, write the reply."""

    server_version = "cratekit"
    sys_version = ""
    #: Seconds a connection may sit idle before it is dropped, so a client that
    #: never finishes a request cannot hold a thread for ever.
    timeout = 30

    def _dispatch(self, method: str) -> None:
        app: App = self.server.app  # type: ignore[attr-defined]
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY:
            reply = _error(413, REQUEST_INVALID, f"a request body is at most {MAX_BODY} bytes")
        else:
            body = self.rfile.read(length) if length else b""
            reply = app.handle(method, self.path, dict(self.headers.items()), body)
        self.send_response(reply.status)
        self.send_header("Content-Type", reply.content_type)
        self.send_header("Content-Length", str(len(reply.body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for name, value in reply.headers.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(reply.body)

    def do_GET(self) -> None:  # noqa: N802 - the standard library's name
        self._dispatch("GET")

    def do_POST(self) -> None:  # noqa: N802
        self._dispatch("POST")

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        """Quiet: a request's address can name a track, and nobody reads the log."""


class _Server(ThreadingHTTPServer):
    #: The standard library's reuse of an address in TIME_WAIT is kept, so a
    #: restart right after a served request binds at once; two live servers
    #: still cannot share the port.
    daemon_threads = True

    def __init__(self, app: App, port: int) -> None:
        super().__init__((LOOPBACK, port), _Handler)
        self.app = app


def make_server(app: App, port: int) -> ThreadingHTTPServer:
    """The service bound to the loopback address at ``port``; 0 takes a free one."""
    return _Server(app, port)


__all__ = [
    "DEFAULT_PORT", "LOOPBACK", "PREFIX", "VERSION", "WEB_ROOT", "App", "Response",
    "cached", "make_server",
]
