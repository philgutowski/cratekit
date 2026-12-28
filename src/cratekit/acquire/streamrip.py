"""The alternative adapter that proves R9 (KTD5), written against the same contract.

It proves the interface can express a second tool, tested with the tool absent: a
numeric quality vocabulary, quality passed per call (KTD20 by another route), a
configuration as its credential, and an uninstalled package as its failure mode.
The acquisition loop stays shared because its order is the contract itself.

Driven against streamrip 2.1.0's API, read from its wheel (R-2168): the provider
client is ``streamrip.client.TidalClient``, built from a ``streamrip.Config``, and
every call to the provider is a coroutine, so the source owns one event loop for
its run.
"""

from __future__ import annotations

import asyncio
import tomllib
from collections.abc import Coroutine, Iterator
from contextlib import AbstractContextManager, contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cratekit.acquire import account_binding, provider_session
from cratekit.acquire.adapter import (
    AdapterAuthFailed,
    AdapterBroken,
    AdapterSettings,
    BaseAdapter,
    LosslessRefused,
    Offer,
    Remedy,
    TrackRequest,
    TrackSource,
    error_text,
)
from cratekit.core import config, provider_gate

#: The distribution that provides this adapter, a name and never an install command (D2).
DISTRIBUTION = "streamrip"

#: Cratekit's quality vocabulary to this tool's numeric tiers, pushed on every call
#: because the tool's own default is lossy (KTD20). ``hi_res`` is tier 2, CD quality:
#: the master is taken only at a rate rekordbox exports, this tool cannot read that
#: rate before it downloads, and CD quality is the rule's answer when it is unread
#: (U1077). Tier 3 would land a 192 kHz master no USB export carries.
QUALITY_TIERS: dict[str, int] = {"lossy": 1, "lossless": 2, "hi_res": 2}

#: Tiers at or above this are lossless; a threshold so newer higher tiers still pass.
LOSSLESS_TIER_FLOOR = 2

#: The file name the stored session is materialised under.
CREDENTIAL_FILENAME = "config.toml"

#: The provider's quality names to the tool's tiers, as streamrip 2.1.0 reads them.
#: A name it does not list reads as tier zero, refused under strict policy.
PROVIDER_TIERS: dict[str, int] = {
    "LOW": 0, "HIGH": 1, "LOSSLESS": 2, "HI_RES": 3,
    # The provider's newer lossless name, as the vendored adapter and tidalapi read it.
    "HI_RES_LOSSLESS": 3,
}

#: The one extension streamrip gives a lossless download (``flac`` or ``mqa`` codecs).
LOSSLESS_EXTENSION = "flac"

#: Where the provider says whose a session is, the endpoint streamrip's login asks.
SESSIONS_URL = "https://api.tidal.com/v1/sessions"
#: Where the account session's token is refreshed.
TOKEN_URL = "https://auth.tidal.com/v1/oauth2/token"


def quality_tier(settings: AdapterSettings) -> int:
    """The numeric tier this run requires; an unknown name refuses rather than fall back
    to the tool's lossy default (KTD20).
    """
    try:
        return QUALITY_TIERS[settings.quality]
    except KeyError:
        raise AdapterBroken(
            f"{settings.quality!r} is not a quality this adapter can express; "
            f"it grades quality as one of {sorted(QUALITY_TIERS)}",
            remedy=Remedy.REPAIR_ADAPTER_SETTINGS,
        ) from None


def offer_from_tier(tier: int) -> Offer:
    """Read the tool's per-track tier as the contract's lossless question."""
    return Offer(lossless=tier >= LOSSLESS_TIER_FLOOR, detail=f"tier {tier}")


def provider_tier(metadata: Any) -> int:
    """The tier the provider's track answer names; anything unreadable is tier zero."""
    name = metadata.get("audioQuality") if isinstance(metadata, dict) else None
    return PROVIDER_TIERS.get(name, 0) if isinstance(name, str) else 0


def _reauthenticate(message: str) -> AdapterAuthFailed:
    return AdapterAuthFailed(message, remedy=Remedy.REAUTHENTICATE_PROVIDER)


def token_expiry(value: Any) -> str:
    """The stored expiry as the epoch seconds streamrip's config holds, as text.

    The stored session keeps it as epoch seconds or an ISO time, a naive one read
    as UTC; anything else is a session this adapter cannot open.
    """
    if isinstance(value, bool):
        raise _reauthenticate("the stored provider session carries an unreadable expiry")
    if isinstance(value, int | float):
        return str(float(value))
    if isinstance(value, str):
        try:
            return str(float(value))
        except ValueError:
            pass
        try:
            moment = datetime.fromisoformat(value)
        except ValueError:
            raise _reauthenticate(
                "the stored provider session carries an unreadable expiry"
            ) from None
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
        return str(moment.timestamp())
    raise _reauthenticate("the stored provider session carries no expiry")


class _StreamripSource:
    """The I/O half, importing the tool only when a run starts.

    A missing install is its own case, since it is the likeliest failure and the user
    can act on it at once.
    """

    def __init__(self, settings: AdapterSettings, credential_path: Path) -> None:
        self._settings = settings
        self._credential_path = credential_path
        self._client: Any = None
        self._tier: int | None = None
        self._loop: asyncio.AbstractEventLoop | None = None

    def _load(self) -> Any:
        try:
            import streamrip  # noqa: PLC0415 - see the class docstring
        except ImportError as exc:
            raise AdapterBroken(
                f"the {DISTRIBUTION} distribution is not installed on this machine, "
                f"so this adapter cannot run",
                remedy=Remedy.INSTALL_ADAPTER,
            ) from exc
        return streamrip

    def _run(self, coroutine: Coroutine[Any, Any, Any]) -> Any:
        """Drive one of the tool's coroutines on the loop this source owns."""
        if self._loop is None:
            self._loop = asyncio.new_event_loop()
        return self._loop.run_until_complete(coroutine)

    def close(self) -> None:
        """Close the client's provider session and the loop, whatever the run did."""
        loop, self._loop = self._loop, None
        if loop is None:
            return
        try:
            session = getattr(self._client, "session", None)
            closer = getattr(session, "close", None)
            if callable(closer):
                loop.run_until_complete(closer())
        finally:
            loop.close()

    def _stored(self) -> dict[str, Any]:
        try:
            with self._credential_path.open("rb") as handle:
                stored = tomllib.load(handle)
        except (OSError, ValueError) as exc:  # TOMLDecodeError and a bad encoding alike
            raise _reauthenticate(
                f"the stored provider session could not be read ({type(exc).__name__})"
            ) from exc
        if not isinstance(stored.get("access_token"), str) or not stored["access_token"]:
            raise _reauthenticate("the stored provider session carries no access token")
        return stored

    async def _ask_account(self, client: Any, token: str) -> tuple[str | None, Any]:
        """Ask the provider once whose the token is, through the client's own session.

        streamrip's login checks its configured id only when the token has more
        than a day to run (R-2170), so the id it is given is always this answer.
        """
        session = await client.get_session(
            verify_ssl=client.global_config.session.downloads.verify_ssl
        )
        try:
            async with session.get(
                SESSIONS_URL, headers={"authorization": f"Bearer {token}"}
            ) as response:
                body = await response.json()
        finally:
            await session.close()
        if not isinstance(body, dict) or body.get("status", 200) != 200:
            return None, None
        # The same reading of an id the binding gives every provider answer, and the
        # country, which streamrip's refresh path never sets and every track call sends.
        return account_binding._id(body.get("userId")), body.get("countryCode")  # noqa: SLF001

    def authenticate(self) -> None:
        # Resolved before any download, so an inexpressible quality stops at track zero.
        self._tier = quality_tier(self._settings)
        # Asked before anything else, as every opener does: a cooling gate parks the
        # run with nothing asked of the provider (R-705). The calls themselves are
        # not yet counted (a residual).
        provider_gate.Gate(self._settings.gate).assert_open()
        module = self._load()
        # The entry points move between releases, so they are resolved by name and a
        # missing one reported as breakage.
        config_type = getattr(module, "Config", None)
        client_type = getattr(getattr(module, "client", None), "TidalClient", None)
        if not callable(config_type) or not callable(client_type):
            raise AdapterBroken(
                f"the installed {DISTRIBUTION} release exposes no client entry point "
                f"this adapter recognises",
                remedy=Remedy.SWITCH_ADAPTER,
            )
        stored = self._stored()
        try:
            config = config_type.defaults()
            tidal = config.session.tidal
            tidal.access_token = stored["access_token"]
            tidal.refresh_token = stored.get("refresh_token") or ""
            tidal.token_expiry = token_expiry(stored.get("expiry_time"))
            tidal.quality = self._tier
            tidal.user_id = ""
            self._client = client_type(config)
            confirmed, country = self._run(
                self._ask_account(self._client, stored["access_token"])
            )
            if confirmed is None:
                raise _reauthenticate(
                    "the provider did not say which account the stored session is, "
                    "so no account was opened"
                )
            # Never the binding record, which would make the check circular (R-2168).
            self._client.config.user_id = confirmed
            if isinstance(country, str):
                self._client.config.country_code = country
            self._run(self._client.login())
        except (AdapterAuthFailed, AdapterBroken):
            # Already contract vocabulary; re-wrapping would point at the wrong fix.
            raise
        except Exception as exc:  # noqa: BLE001 - translated, never swallowed
            raise _reauthenticate(
                f"{DISTRIBUTION} could not authorise the stored session ({error_text(exc)})"
            ) from exc
        # Held to the library's account (U976), read where streamrip's login keeps
        # it (R-2141); a client that does not say whose it is is never a match.
        account_binding.require(
            self._settings.binding, account_binding.streamrip_account_of(self._client)
        )

    def offer(self, request: TrackRequest) -> Offer:
        """Ask the tool for its tier and answer in the contract's vocabulary.

        A missing quality reads as tier zero, refused under strict policy, so a tool
        that stops reporting quality cannot fill the library with lossy files.
        """
        metadata = self._run(self._client.get_metadata(request.key, "track"))
        return offer_from_tier(provider_tier(metadata))

    def fetch(self, request: TrackRequest, destination: Path) -> Path:
        assert self._tier is not None  # noqa: S101 - authenticate runs first, by contract
        downloadable = self._run(self._client.get_downloadable(request.key, self._tier))
        extension = str(getattr(downloadable, "extension", ""))
        # streamrip steps a tier down when a manifest will not read, so a lossless
        # run is checked against what it was actually handed, before any download.
        # Refused under either policy: the offer already said lossless, so a file
        # taken here would rest its marker on the probe alone (a residual).
        if self._tier >= LOSSLESS_TIER_FLOOR and extension != LOSSLESS_EXTENSION:
            raise LosslessRefused(
                f"{DISTRIBUTION} offered a {extension or 'unnamed'} file for a "
                f"lossless run",
                remedy=Remedy.RELAX_LOSSLESS_POLICY,
            )
        config.mkdir_mounted(destination)
        landed = destination / f"{request.key}.{extension}"
        self._run(downloadable.download(str(landed), _ignore_progress))
        return landed


def _ignore_progress(_received: int) -> None:
    """The progress callback streamrip's download requires; progress is not shown."""


class StreamripAdapter(BaseAdapter):
    """The replacement path AE9 names when the vendored adapter stops working."""

    name = "streamrip"

    def __init__(self, settings: AdapterSettings, *, source: TrackSource | None = None) -> None:
        super().__init__(settings, source=source)
        self._sources: list[_StreamripSource] = []

    def _session_scope(self) -> AbstractContextManager[object]:
        return self._closing_scope()

    @contextmanager
    def _closing_scope(self) -> Iterator[object]:
        with provider_session.materialised_session(
            filename=CREDENTIAL_FILENAME, codec=provider_session.TOML
        ) as scope:
            try:
                yield scope
            finally:
                sources, self._sources = self._sources, []
                for source in sources:
                    source.close()

    def _source(self, scope: object) -> TrackSource:
        credential_path = getattr(scope, "path", None)
        if credential_path is None:  # pragma: no cover - only a misconfigured scope
            raise AdapterBroken(
                "no provider session was materialised for this run",
                remedy=Remedy.REPAIR_CREDENTIAL_STORE,
            )
        source = _StreamripSource(self.settings, Path(credential_path))
        self._sources.append(source)
        return source


__all__ = [
    "CREDENTIAL_FILENAME", "DISTRIBUTION", "LOSSLESS_TIER_FLOOR", "PROVIDER_TIERS",
    "QUALITY_TIERS", "StreamripAdapter", "offer_from_tier", "provider_tier",
    "quality_tier", "token_expiry",
]
