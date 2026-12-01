"""A stand in for the streamrip 2.1.0 distribution, shaped like its real API (R-2168).

Read from the 2.1.0 wheel, never installed: ``streamrip.Config`` with a
``defaults()`` constructor and ``session.tidal`` / ``session.downloads`` sections;
``streamrip.client.TidalClient(config)`` with coroutine ``login``,
``get_metadata`` and ``get_downloadable``, and a static coroutine ``get_session``
that makes its aiohttp session. The login is a transcription of 2.1.0's: with
more than a day left on the token it asks the sessions endpoint and refuses an
answer naming another account than the configured one; within a day it only
refreshes the token. No network: the provider is a table of token to account.
"""

from __future__ import annotations

import time
import types
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
from typing import Any

SESSIONS = "https://api.tidal.com/v1/sessions"


class NonStreamableError(Exception):
    """streamrip's own not found, raised as 2.1.0 raises it on a 404."""


@dataclass
class Provider:
    """What the provider answers, and every call it was asked."""

    #: The account each access token belongs to; a token absent is refused.
    accounts: dict[str, Any] = field(default_factory=dict)
    calls: list[tuple[str, Any]] = field(default_factory=list)
    clients: list[Any] = field(default_factory=list)
    sessions_closed: int = 0

    def answer(self, token: str) -> dict:
        if token not in self.accounts:
            return {"status": 401, "userMessage": "the token is not valid"}
        return {"userId": self.accounts[token], "countryCode": "GB"}


class _Response:
    def __init__(self, body: Any) -> None:
        self._body = body

    async def __aenter__(self) -> _Response:
        return self

    async def __aexit__(self, *exc: object) -> None:
        return None

    async def json(self) -> Any:
        return self._body


class _Session:
    """aiohttp's ``ClientSession`` as far as streamrip and the adapter use it."""

    def __init__(self, provider: Provider) -> None:
        self._provider = provider
        self.headers: dict[str, str] = {}

    def get(self, url: str, headers: dict | None = None, **_: Any) -> _Response:
        token = (headers or self.headers).get("authorization", "").removeprefix("Bearer ")
        self._provider.calls.append(("GET", url))
        assert url == SESSIONS, url
        return _Response(self._provider.answer(token))

    async def close(self) -> None:
        self._provider.sessions_closed += 1


class _Downloadable:
    def __init__(self, provider: Provider, extension: str) -> None:
        self._provider = provider
        self.extension = extension

    async def download(self, path: str, callback: Any) -> None:
        self._provider.calls.append(("download", path))
        Path(path).write_bytes(b"audio")
        callback(5)


def module(provider: Provider) -> types.ModuleType:
    """The ``streamrip`` module, its ``client`` subpackage bound as 2.1.0 binds it."""

    class Config:
        def __init__(self) -> None:
            tidal = SimpleNamespace(
                user_id="", country_code="", access_token="", refresh_token="",
                token_expiry="", quality=3, download_videos=True,
            )
            downloads = SimpleNamespace(verify_ssl=True, requests_per_minute=60)
            self.session = SimpleNamespace(tidal=tidal, downloads=downloads)

        @classmethod
        def defaults(cls) -> Config:
            return cls()

    class TidalClient:
        source = "tidal"
        max_quality = 3

        def __init__(self, config: Config) -> None:
            self.logged_in = False
            self.global_config = config
            self.config = config.session.tidal
            provider.clients.append(self)

        @staticmethod
        async def get_session(headers: dict | None = None, verify_ssl: bool = True) -> _Session:
            del headers, verify_ssl
            return _Session(provider)

        async def login(self) -> None:
            self.session = await self.get_session(
                verify_ssl=self.global_config.session.downloads.verify_ssl
            )
            c = self.config
            if not c.access_token:
                raise Exception("Access token not found in config.")
            if float(c.token_expiry) - time.time() < 86400:
                provider.calls.append(("refresh", c.refresh_token))
                c.access_token = "refreshed"
            else:
                async with self.session.get(
                    SESSIONS, headers={"authorization": f"Bearer {c.access_token}"}
                ) as response:
                    resp = await response.json()
                if resp.get("status", 200) != 200:
                    raise Exception(f"Login failed {resp}")
                if str(resp.get("userId")) != str(c.user_id):
                    raise Exception(f"User id mismatch {resp['userId']} v {c.user_id}")
                c.user_id = resp["userId"]
            self.logged_in = True

        async def get_metadata(self, item_id: str, media_type: str) -> dict:
            provider.calls.append(("get_metadata", item_id))
            assert media_type == "track"
            if item_id == "delisted":
                raise NonStreamableError("TIDAL: Track not found")
            if item_id == "flaky":
                raise RuntimeError("503 Service Unavailable")
            return {"audioQuality": "HIGH" if item_id == "lossy-only" else "LOSSLESS"}

        async def get_downloadable(self, track_id: str, quality: int) -> _Downloadable:
            provider.calls.append(("get_downloadable", (track_id, quality)))
            return _Downloadable(provider, "flac" if quality >= 2 else "m4a")

    client = types.ModuleType("streamrip.client")
    client.TidalClient = TidalClient  # type: ignore[attr-defined]
    streamrip = types.ModuleType("streamrip")
    streamrip.Config = Config  # type: ignore[attr-defined]
    streamrip.client = client  # type: ignore[attr-defined]
    return streamrip


def track_calls(provider: Provider) -> list[tuple[str, Any]]:
    """The calls that asked about or fetched a track."""
    return [call for call in provider.calls if call[0] in {"get_metadata", "get_downloadable", "download"}]
