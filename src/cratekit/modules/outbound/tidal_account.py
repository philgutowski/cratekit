"""The streaming provider's account behind the outbound seam: its writes and their read backs.

**ONE CLASS OVER U62'S SESSION.** :class:`TidalAccount` asks every question of
the client ``acquire.provider_session.session_for`` logs in and holds for the
process. Its reads, the matching, hearts, playlists and folders, are
``tidal_reads.Reads``; this module holds the writes, the reading each is judged
by, and :func:`open_account`.

**THE REMOVALS, BECAUSE THE PROTOCOL DECLARES THEM (R-836).** The suite's scan
of the adapter's files admits one removal call on the client inside each of
five members and nowhere else. ``remove_heart`` (U1002) takes off only a heart
a disliked favourite's removal holds reserved in the ledger. ``remove_tracks`` takes tracks off a playlist the
outbound ledger records as the product's or the pairs name, or one a dislike's
removal holds reserved in the ledger (U1001), and refuses any other before a
provider call; ``remove_playlist`` (U123) is that rule for a
whole playlist. The account root's ``remove_root_playlist`` and
``remove_legacy_folder`` (U143) remove what the product did not create, each
narrowed to a kind the provider's own answer must confirm before anything is
sent. ``rename_playlist`` writes to something the product did not create too,
and removes nothing; ``rename_folder`` (U1160) retitles a mirrored folder and
reads the root back. The outbound gates and the confirm digest sit in front of
every write; this module adds no gate and removes none.

**A WRITE CHECKS BEFORE IT WRITES**, so a resumed item that already reached the
provider makes no second write.

**A PROVIDER FAILURE IS THE ITEM'S CAUSE, NOT A DEAD SESSION.** Every call is
translated by ``account.provider_failure``, which asks the not found question
FIRST (the ordering ``acquire.vendored.raise_if_session_dead`` argues) and
raises at item scope, so the job engine fails that item and claims the next;
a dead session (a 401, or the client's authentication error) is the exception,
which the hearts and export workers park the job on with the item queued
(R-2191); a 403 alone fails the item (R-2236).

**ONE RETRY ON A WRITE, NO MORE**, through ``listing.fetch_with_retry``: a
ladder of five would hold a sweep for a minute per item against a provider that
is refusing it. A create is not retried at all: one that reached the provider
and then timed out would be retried into a second playlist nothing records.

Layer: modules.
"""

from __future__ import annotations

import copy
import time
from collections.abc import Callable, Iterable
from datetime import datetime, timezone
from functools import reduce
from typing import Any

# Imported at module top rather than deferred, because ``account.bound`` asks
# whether THIS module imports, and the answer has to include the client library.
import tidalapi  # noqa: F401

from cratekit.acquire import isrc_cache, listing, provider_session
from cratekit.core import provider_gate
from cratekit.core.cause import CratekitError, Scope, answered_not_found, failure_links, refuse
from cratekit.modules.outbound import account, kinds, ledger, pairs, service

# The reads' names the suite and other modules read off this module stay here.
from cratekit.modules.outbound.tidal_reads import (  # noqa: F401
    _ABSENT,
    NOT_FOUND_NAMES,
    TRACK_HOSTS,
    Reads,
    _added_at,
    _agrees,
    _album_name,
    _artist_names,
    _identifier,
    _not_found,
    _row_of,
    _shown_artist,
    _streamable,
    track_reference,
)
from cratekit.sync.pair_stopped import front_moves

#: How many times a write or a single lookup is retried after its first attempt.
WRITE_RETRIES = 1

#: How many tracks one add to a playlist carries (R-835): the client's own add
#: asks the provider for a hundred per request.
ADD_CHUNK = 100

#: How many positions one removal request names (R-836): the client's own clear
#: takes fifty a request.
REMOVE_CHUNK = 50

#: U220. How many times a reading that does not agree with what is known of the
#: playlist is taken again, and (U231) how many times one move refused for a
#: stale version tag is sent again.
ORDER_REREADS = 3

#: U220. The pause before each reading taken again, the first before the first;
#: past the last, the last repeats. Since U231 also the pause before a move
#: answered 412 is sent again, counted afresh for each move. Sitting 86
#: measured the provider's reads lagging its moves for minutes, which is why no
#: read back is taken between moves.
ORDER_PAUSES = (1.0, 2.0, 4.0)

#: U220. The status of a write whose version tag is not the playlist's current
#: one, having changed nothing (Sitting 62).
PRECONDITION_FAILED = 412


def _pause(attempt: int) -> float:
    """The pause before the ``attempt``-th reading taken again, from one; the last repeats."""
    return ORDER_PAUSES[min(attempt, len(ORDER_PAUSES)) - 1]


def _stale_tag(exc: BaseException) -> bool:
    """Whether a failure, or one it was raised from or while handling, is the provider's 412 (U220).

    BOTH CHAINS ARE WALKED: the client decodes an error answer's body inside its
    own handler of the HTTP error, so a 412 whose body is not JSON surfaces as
    the decode error with the HTTP error as its context, not its cause.
    """
    seen: list[BaseException] = [exc]
    walked: set[int] = set()
    while seen:
        one = seen.pop()
        if id(one) in walked:
            continue
        walked.add(id(one))
        status = getattr(getattr(one, "response", None), "status_code", None)
        if status == PRECONDITION_FAILED:
            return True
        seen.extend(link for link in (one.__cause__, one.__context__) if link is not None)
    return False


def _landed_nothing(exc: BaseException, calls: int, limited: int) -> bool:
    """Whether an add's failure says for certain that it put no track there (R-3021).

    Our own gate let no call through, or none but one answered 429, the add being the
    first; ``calls`` were let through and ``limited`` of them answered 429. Or the provider
    answered the add itself with a refusal. THE CLIENT READS THE PLAYLIST AGAIN INSIDE THE
    SAME CALL, so a refusal of that read follows an add that landed, and a server error may
    follow one as well.
    """
    if calls == limited and (calls or isinstance(exc, CratekitError)):
        return True
    answers = (getattr(link, "response", None) for link, _declared in failure_links(exc))
    answer = next((one for one in answers if one is not None), None)
    status = getattr(answer, "status_code", None)
    method = getattr(getattr(answer, "request", None), "method", None)
    return isinstance(status, int) and 400 <= status < 500 and method == "POST"


def _moment(playlist: Any, what: str) -> datetime | None:
    """When an opened playlist says ``what`` of it was, its last track added say, or None where it says no moment (R-3059)."""
    at = getattr(playlist, what, None)
    return at if isinstance(at, datetime) and at.tzinfo is not None else None


def _to_the_front(before: list[str], remote_ids: Iterable[str]) -> list[str]:
    """The tracks to move to the front, in the order to move them (U220): ``front_moves``."""
    return front_moves(before, remote_ids)


def _fronted(order: list[str], one: str) -> list[str]:
    """``order`` with the track ``one``, held once, moved to the front, as a move leaves it (U231)."""
    return [one, *(other for other in order if other != one)]


def _in_agreed_order(reading: list[str], agreed: Iterable[str]) -> bool:
    """Whether every track of ``agreed`` the reading holds stands in ``agreed``'s order (R-1411).

    Read over the tracks both hold, each at its first place: a track only the
    reading holds (one this command added) may stand anywhere, and one only
    ``agreed`` names (one this command took off) is not asked. What the reading
    holds is the membership check's to judge.
    """
    named = {str(one) for one in agreed}
    held = set(reading)
    return [one for one in dict.fromkeys(reading) if one in named] == [
        one for one in dict.fromkeys(str(one) for one in agreed) if one in held
    ]


def _count(value: Any) -> bool:
    """Whether a declared count is a whole number and not a flag."""
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _waited(seconds: float) -> str:
    """Seconds paused, as a refusal names them: ``7`` rather than ``7.0``."""
    return f"{seconds:g}"


def _dates_of(tracks: Iterable[Any]) -> dict[str, str]:
    """When each track read was added, by identifier, the latest of one listed twice (R-3045)."""
    dates: dict[str, str] = {}
    for track in tracks:
        identifier, at = _identifier(track), _added_at(track)
        if at > dates.get(identifier, ""):
            dates[identifier] = at
    return dates


def _refused(message: str, step: str, scope: Scope, **detail: Any) -> CratekitError:
    """A write or a removal refused with nothing (more) sent, ``outbound-remove-refused``."""
    return refuse(
        "outbound-remove-refused", message, steps=(step,), scope=scope,
        origin=("outbound", "account"), detail=detail,
    )


def _read_stale(playlist_id: str, declared: Any, listed: int) -> CratekitError:
    """A write refused because the playlist was served from before a change, nothing sent (R-2926)."""
    return _refused(
        f"the playlist {playlist_id} declares {declared} track(s) and served "
        f"{listed}, and a read from further on does not agree with them, "
        f"so what it served is from before a recent change and which "
        f"position holds which track is not known; nothing was sent on that reading",
        "wait a few minutes for the provider to serve the playlist as it stands, "
        "then run it again",
        Scope.SOURCE, playlist_id=str(playlist_id), problem=listing.READ_STALE,
        declared=declared, listed=listed,
    )


def _root_refusal(what: str, said: str, problem: str, **detail: str) -> CratekitError:
    """A root removal refused with nothing sent, in words and by problem."""
    return _refused(
        f"{said}, so {what} was not removed", f"remove {what} by hand in the provider's own player",
        Scope.SOURCE, **detail, problem=problem,
    )


def _window_lags(
    identifier: str, kept: str, *, readings: int | None = None, waited: float = 0.0
) -> CratekitError:
    """The refusal of a playlist whose window read still disagrees with its unpaged read (U226).

    ``kept`` says what was not done; ``readings`` and the seconds ``waited``,
    when given, are named so an attended sitting reads the lag.
    """
    detail = {"playlist_id": identifier, "problem": "window-lags", "lagged": "yes"}
    said = ""
    if readings is not None:
        detail |= {"readings": str(readings), "waited": _waited(waited)}
        said = f" after {readings} readings and {_waited(waited)} seconds"
    return _refused(
        f"the playlist {identifier} read one way through its pages and another "
        f"through the provider's unpaged read{said}, and the unpaged read is not "
        f"the whole playlist, so it may lag a recent change and which position "
        f"holds which track is not known; {kept}",
        "wait a few minutes for the provider to serve the playlist as it stands, then run it again",
        Scope.RUN, **detail,
    )


def _count_stale(
    identifier: str, declared: int, read: int, kept: str, why: str, note: dict[str, Any]
) -> CratekitError:
    """The refusal of a playlist declaring fewer tracks than were read (U1201).

    No track this account cannot play makes a read LONGER than its count, so
    the advice of a short read, to take those off, is never given here.
    ``why`` says which part of the proof an order needs was missing.
    """
    return _refused(
        f"the playlist {identifier} declares {declared} track(s) and {read} were read "
        f"after {note['readings']} reading(s) and {_waited(note['waited'])} seconds, so "
        f"the provider's track count is stale, or the tracks it serves are, after a "
        f"recent change; {why}, so "
        f"{kept}; run it again once the provider has counted the playlist again",
        "wait a few minutes for the provider to count the playlist again, then run it again",
        Scope.SOURCE, playlist_id=identifier, problem="count-stale",
        declared=str(declared), read=str(read),
    )


def _gone(playlist_id: str, doing: str) -> CratekitError:
    """A playlist the provider stopped having in the middle of a write."""
    return account.provider_failure(
        LookupError(f"the provider no longer has the playlist {playlist_id!r}"), doing
    )


def _created(created: Any, what: str, doing: str) -> str:
    """The identifier the provider gave what it just created, which must carry one."""
    identifier = _identifier(created) if created is not _ABSENT else ""
    if not identifier:
        raise account.provider_failure(
            LookupError(f"the provider assigned the new {what} no identifier"), doing
        )
    return identifier


class TidalAccount(Reads):
    """The ``RemoteAccount`` members over one logged in client: :class:`Reads` and the writes."""

    def __init__(
        self, session: Any, *, sleep: Callable[[float], None] | None = None, cfg: Any = None,
        cache: isrc_cache.Cache | None = None,
    ) -> None:
        self._session = session
        #: Where catalogue lookups go: the account session, the only identity (U1071).
        self._lookups = session
        #: The configuration whose outbound ledger says which playlists the
        #: product made (R-836). None refuses every removal: a ledger that
        #: cannot be named cannot say yes.
        self._cfg = cfg
        # Looked up now rather than bound as a default, so a replaced
        # ``time.sleep`` is honoured.
        self._sleep = sleep or time.sleep
        #: What the provider already answered for an ISRC (U206).
        self._cache = cache if cache is not None else isrc_cache.Cache.from_config(cfg)
        self._hearts: set[str] | None = None
        self._members: dict[str, list[str]] = {}
        #: The playlists whose members a listing told not stale gave, see ``remembers``.
        self._judged: set[str] = set()
        #: U255. The object each playlist's membership was read through, so the
        #: adds after it send no open of their own; see :meth:`_held`.
        self._opened: dict[str, Any] = {}
        #: U1201. Each playlist last read holding exactly its declared count and
        #: no video, so with nothing hidden in it, and what this adapter's own
        #: writes on such a reading left (:meth:`writes_left`).
        self._counted: dict[str, list[str]] = {}
        self._left: dict[str, list[str]] = {}
        #: R-2941. What the last add to each playlist left unconfirmed (:meth:`unconfirmed`).
        self._unconfirmed: dict[str, tuple[str, ...]] = {}
        #: R-3021. What the request the last add there failed on may have landed.
        self._unanswered: dict[str, tuple[str, ...]] = {}
        #: R-3029. What the last add's answers there named; each track they left out,
        #: beside its request's others; and which of those an attempt that raised may have
        #: landed, no answer from that request on naming a track.
        self._named: dict[str, frozenset[str]] = {}
        self._unnamed: dict[str, dict[str, tuple[str, ...]]] = {}
        self._unsettled: dict[str, set[str]] = {}
        #: R-3059. The playlist's date of its last added track, by each track an answer named.
        self._dated: dict[str, dict[str, str]] = {}
        #: R-3045. The dates the last reading of each playlist's places gave, and those of a
        #: right one made since the last add there (:meth:`added_dates`).
        self._read_dates: dict[str, dict[str, str]] = {}
        self._added_dates: dict[str, dict[str, str]] = {}
        #: R-2996. What the last removal from each playlist took off (:meth:`taken_off`).
        self._taken_off: dict[str, tuple[str, ...]] = {}
        #: R-2941. What was taken off each playlist since the last add there, which a
        #: read back after the next add holds only when it is from before both.
        self._off: dict[str, set[str]] = {}
        self._reasons: dict[str, str] = {}
        #: U208. The identities whose last match took one of a tie.
        self._ties: set[str] = set()
        #: U226. Every reading a write or an order was judged by (:meth:`read_backs`).
        self._read_backs: list[dict[str, Any]] = []

    def _call(self, doing: str, fn: Callable[[], Any], *, retries: int = WRITE_RETRIES) -> Any:
        """One provider call, retried ``retries`` times, translated on failure.

        An explicit not found is returned as ``_ABSENT`` from inside the retried
        callable, so a lookup the provider has answered is never asked again.
        """

        def attempt(limit: int, offset: int) -> Any:
            del limit, offset
            try:
                return fn()
            except Exception as exc:
                if _not_found(exc):
                    return _ABSENT
                raise

        try:
            return listing.fetch_with_retry(
                attempt, limit=0, offset=0, max_retries=retries, sleep=self._sleep
            )
        except Exception as exc:  # noqa: BLE001 - translated, never swallowed
            raise account.provider_failure(exc, doing, once=not retries) from exc

    def _read(self, doing: str, fn: Callable[[], list[Any]]) -> list[Any]:
        """One paged read through ``listing``, translated on failure."""
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001 - translated, never swallowed
            raise account.provider_failure(exc, doing) from exc

    # ── hearts ──────────────────────────────────────────────────────────────

    def add_heart(self, remote_id: str) -> None:
        identifier = str(remote_id)
        hearts = self._favorites()
        if identifier in hearts:
            return
        doing = f"heart the track {identifier}"
        accepted = self._call(doing, lambda: self._session.user.favorites.add_track(identifier))
        # The client answers a refused heart with ``False`` rather than a raise,
        # and recording it as hearted would put a heart in the ledger the
        # account does not hold.
        if accepted is False or accepted is _ABSENT:
            raise account.provider_failure(
                RuntimeError("the provider did not accept the heart"), doing
            )
        hearts.add(identifier)

    def remove_heart(self, remote_id: str) -> bool:
        """Take the heart off one track, refused before any call unless a dislike holds it reserved.

        THE ONE HEART REMOVAL (U1002): the outbound ledger must hold this heart
        reserved by ``swipe unheart`` for a favourite a dislike took out of the
        collection, which it writes just before the call and releases after it.
        Retried, since taking off a heart already off changes nothing; the
        provider's not found is that.
        """
        identifier = str(remote_id)
        if not (self._cfg is not None and identifier and ledger.heart_reserved(self._cfg, identifier)):
            raise _refused(
                f"the outbound ledger holds no dislike's removal of the heart on {identifier}, "
                f"so the heart was kept and the provider was not asked",
                "take the heart off by hand in the provider's own player",
                Scope.SOURCE, track_id=identifier, problem="heart-not-reserved",
            )
        doing = f"take the heart off the track {identifier}"
        accepted = self._call(doing, lambda: self._session.user.favorites.remove_track(identifier))
        if accepted is False:
            raise account.provider_failure(
                RuntimeError("the provider did not accept the removal of the heart"), doing
            )
        if self._hearts is not None:
            self._hearts.discard(identifier)
        return True

    # ── playlists ───────────────────────────────────────────────────────────

    def _playlist(self, playlist_id: str) -> Any:
        """The client's object for one playlist, opened now: two requests.

        THE HOLD IS DROPPED FIRST (U255). A member that writes through the
        object it opened moves the playlist's version tag on, so a held object
        would carry a tag the provider refuses; every open comes through here,
        so dropping it here covers every such member. Only :meth:`_membership`
        and :meth:`_held` hold what they open, after it.

        MARKED ``service.ABSENT`` ONLY ON THE PROVIDER'S OWN ANSWER (R-2917), its not
        found or a 404. A failure read as not found by its words alone, where a
        playlist's own identifier may hold the digits, is not marked.
        """
        self._opened.pop(playlist_id, None)
        doing = f"open the playlist {playlist_id}"
        gone = False

        def opened() -> Any:
            nonlocal gone
            try:
                return self._session.playlist(playlist_id)
            except Exception as exc:
                gone = type(exc).__name__ in NOT_FOUND_NAMES or answered_not_found(exc)
                raise

        found = self._call(doing, opened)
        if found is _ABSENT or found is None:
            raise account.provider_failure(
                LookupError(f"the provider has no playlist {playlist_id!r}"), doing,
                detail={"problem": service.ABSENT} if gone else None,
            )
        return found

    def _held(self, playlist_id: str) -> Any:
        """The playlist's held object, opened through :meth:`_playlist` only if none is held.

        ONE OPEN FOR A RUN OF ADDS (U255): an open is two GETs and the client's
        add reads the playlist again after its POST, so opening per add cost
        four requests a track. THE TAG AND THE POSITION COME FROM ONE ANSWER:
        the client's add sends the object's tag and puts the track at its
        length, both set by one read, which is why :meth:`_membership` reads the
        tracks through a copy and holds nothing until that read succeeds. A
        stale held tag is refused 412 with nothing changed (Sitting 62), and
        :meth:`add_to_playlist` then opens afresh.
        """
        held = self._opened.get(playlist_id)
        if held is None:
            held = self._playlist(playlist_id)
            self._opened[playlist_id] = held
        return held

    def _membership(self, playlist_id: str) -> list[str]:
        if playlist_id not in self._members:
            opened = self._playlist(playlist_id)
            # THROUGH A COPY, so the opened object keeps the tag and the length
            # its own open read together (U255, see :meth:`_held`).
            tracks = self._listed(playlist_id, copy.copy(opened))
            self._remember(playlist_id, opened, [_identifier(track) for track in tracks])
        return self._members[playlist_id]

    def _remember(self, playlist_id: str, opened: Any, members: list[str]) -> None:
        """Hold what one listing gave, and the object it was read through."""
        self._members[playlist_id] = members
        self._judged.discard(playlist_id)
        self._opened[playlist_id] = opened
        videos = getattr(opened, "num_videos", None)
        self._counted.pop(playlist_id, None)
        if getattr(opened, "num_tracks", None) == len(members) and _count(videos) and videos == 0:
            self._counted[playlist_id] = list(members)

    def writes_left(self, playlist_id: str) -> tuple[str, ...] | None:
        """The tracks this adapter's own additions and removals left there, or None (U1201).

        KEPT ONLY FROM A READING THAT HELD ITS DECLARED COUNT, so no track was
        hidden in it, with each track an add asked for that the playlist was
        then shown to hold. An order takes it, so no later run is proven by it.
        """
        left = self._left.get(str(playlist_id))
        return tuple(left) if left is not None else None

    def create_playlist(self, name: str) -> str:
        """Create one playlist on the account, private, and return its identifier.

        PRIVATE BECAUSE THE SOURCE SYSTEM MAKES EVERY PLAYLIST IT CREATES PRIVATE
        (R-834), set through the client's ``set_playlist_private`` on the object
        the create returned, since the create takes no visibility. A resumed
        item that finds its playlist recorded never reaches this member. The
        identifier is returned even when the private step is refused, see
        :meth:`_make_private`.
        """
        doing = f"create the playlist {name!r}"
        created = self._call(doing, lambda: self._session.user.create_playlist(name, ""), retries=0)
        identifier = _created(created, "playlist", doing)
        self._make_private(created, identifier)
        self._members[identifier] = []
        self._judged.add(identifier)
        self._counted[identifier] = []
        return identifier

    def _make_private(self, created: Any, identifier: str) -> None:
        """Set a playlist this account just created private. Retried like a write.

        A REFUSAL IS NOT RAISED, a gate's park included: the playlist exists, and
        raising would keep it out of the ledger, so the next item would create
        another, one public playlist per track. The refusal costs its visibility
        instead (R-849); a park's cooldown still stops the next gated call. A
        client with no such call is passed over too; a suite guard pins it.
        """
        try:
            self._call(
                f"make the playlist {identifier} private",
                lambda: created.set_playlist_private(),
            )
        except CratekitError:
            return

    def add_to_playlist(self, playlist_id: str, remote_id: str) -> None:
        """Add one track, through the playlist's held object (U255).

        A FAILED ATTEMPT DROPS THE HOLD, AND THE RETRY OPENS AFRESH, inside the
        retried attempt and on its own retry, so a failed open is never sent an
        add; the first open, when nothing is held, is made before the attempts.
        A 412 for a stale tag changed nothing, and an add that landed before its
        answer was lost is skipped by the provider as a duplicate and read back.
        """
        identifier = str(remote_id)
        members = self._membership(playlist_id)
        if identifier in members:
            return
        self._held(playlist_id)
        doing = f"add the track {identifier} to the playlist {playlist_id}"

        def attempt() -> Any:
            playlist = self._opened.get(playlist_id)
            if playlist is None:
                playlist = self._held(playlist_id)
            try:
                return playlist.add([identifier])
            except Exception:
                self._opened.pop(playlist_id, None)
                raise

        added = self._call(doing, attempt)
        if added is _ABSENT:
            raise _gone(playlist_id, doing)
        # THE CLIENT SKIPS A TRACK IT CANNOT FIND AND RAISES NOTHING, answering
        # with what it added. An answer not naming this track is read again from
        # the playlist, on a fresh open (``_membership`` opens through
        # ``_playlist``, which drops the hold): the track may have landed
        # elsewhere, and recording one the playlist does not hold would make a
        # resume skip it.
        if identifier not in {str(item) for item in added or ()}:
            del self._members[playlist_id]
            if identifier not in self._membership(playlist_id):
                raise account.provider_failure(LookupError(
                    f"the provider added nothing for the track {identifier!r}"
                ), doing)
            return
        members.append(identifier)

    def rename_playlist(self, playlist_id: str, name: str) -> None:
        """Retitle the playlist, leaving its membership and description alone.

        RETRIED LIKE A WRITE, NOT LIKE A CREATE: a retitle names the playlist it
        edits and asks for one fixed title, so the retry asks for what the first
        attempt asked for. A playlist the session does not own comes back with
        no editor and is refused, since a rename reported over a playlist still
        carrying its old title tells the source system a sweep finished that it
        will offer again. An empty title is refused here: the client reads a
        falsy title as "keep the current one" and answers True.
        """
        # Not stripped for the write: a caller that asked for a trailing space
        # asked for it.
        wanted = str(name)
        doing = f"rename the playlist {playlist_id} to {wanted!r}"
        if not wanted.strip():
            # NOT ``provider_failure``, whose remedy, resume to retry, cannot work.
            raise refuse(
                "internal-error",
                f"a rename of the playlist {playlist_id} was asked for with no "
                f"title; the client reads a falsy title as keep the current one "
                f"and answers that it succeeded, so nothing was sent",
                scope=Scope.SOURCE, origin=("outbound", "account"),
                detail={"playlist_id": str(playlist_id)},
            )
        playlist = self._playlist(playlist_id)
        retitle = getattr(playlist, "edit", None)
        if not callable(retitle):
            raise account.provider_failure(LookupError(
                f"the provider's playlist {playlist_id!r} cannot be retitled by this account"
            ), doing)
        # The client answers a refused edit with ``False`` rather than a raise.
        accepted = self._call(doing, lambda: retitle(title=wanted))
        if accepted is False or accepted is _ABSENT:
            raise account.provider_failure(
                RuntimeError("the provider did not accept the new playlist title"), doing
            )

    def add_tracks(self, playlist_id: str, remote_ids: tuple[str, ...]) -> tuple[str, ...]:
        """Add every asked track the playlist lacks, :data:`ADD_CHUNK` per request.

        RETRIED LIKE A WRITE: the client asks the provider to skip a track the
        playlist holds, so a retried chunk that landed adds nothing twice. A
        failed attempt drops the object and the retry opens afresh (U270), since
        an add whose POST landed and whose read after it failed leaves the tag
        stale. THE ANSWER IS READ, NOT TRUSTED: one that leaves out an asked
        track has the playlist read again (:meth:`_added_read_back`), and a track
        still absent is left out of the return rather than raised. One the answer
        named landed, whatever the read back holds, and where that was served
        stale the rest are :meth:`unconfirmed`, not refused (R-2941). So they are where
        the read back fails, whose own failure is raised with that left (R-2982), and
        where a request fails after an earlier one was answered (R-2996).
        """
        self._unconfirmed.pop(playlist_id, None)
        self._unanswered.pop(playlist_id, None)
        self._added_dates.pop(playlist_id, None)
        self._named[playlist_id] = frozenset()
        dated = self._dated[playlist_id] = {}
        unnamed = self._unnamed[playlist_id] = {}
        unsettled: set[str] = set()
        self._unsettled[playlist_id] = unsettled
        off = self._off.pop(playlist_id, set())
        wanted = [str(one) for one in dict.fromkeys(remote_ids) if str(one)]
        members = self._membership(playlist_id)
        held = set(members)
        lacking = [one for one in wanted if one not in held]
        if lacking:
            # U1201. Taken now and put back whole, so a stop part way leaves none.
            base = self._counted.pop(playlist_id, None)
            base = self._left.pop(playlist_id, base)
            opened: list[Any] = [self._playlist(playlist_id)]
            doing = f"add {len(lacking)} tracks to the playlist {playlist_id}"
            said: set[str] = set()
            stood: tuple[datetime | None, datetime | None, Any] = (None, None, None)

            def attempt(chunk: list[str]) -> Any:
                nonlocal stood
                playlist = opened[0]
                if playlist is None:
                    playlist = opened[0] = self._playlist(playlist_id)
                stood = (
                    _moment(playlist, "last_item_added_at"), _moment(playlist, "last_updated"),
                    getattr(playlist, "num_tracks", None),
                )
                before = provider_gate.process_spend()
                try:
                    return playlist.add(chunk)
                except Exception as exc:
                    opened[0] = None
                    # R-3021. What an earlier attempt of these left in doubt stays so.
                    spent = provider_gate.process_spend().since(before)
                    if not _landed_nothing(exc, spent.calls, spent.rate_limited):
                        self._unanswered[playlist_id] = tuple(chunk)
                    raise

            for start in range(0, len(lacking), ADD_CHUNK):
                chunk = lacking[start : start + ADD_CHUNK]
                try:
                    added = self._call(doing, lambda chunk=chunk: attempt(chunk))
                    if added is _ABSENT:
                        raise _gone(playlist_id, doing)
                except Exception:
                    if start:
                        # R-2996. What an earlier request's answer named landed, and this
                        # one's tracks may have, so all the rest are not known.
                        self._unconfirmed[playlist_id] = tuple(
                            one for one in lacking if one not in said
                        )
                    raise
                raised = self._unanswered.pop(playlist_id, None) is not None
                named = {str(item) for item in added or ()}
                members.extend(one for one in chunk if one in named)
                said.update(one for one in chunk if one in named)
                self._named[playlist_id] = frozenset(said)
                # R-3059. THE CLIENT READS THE PLAYLIST AGAIN INSIDE THE ADD, so this costs no
                # request. NOT SAID WHERE THAT READING MAY BE FROM BEFORE THE ADD: dated no later
                # than the one before it, or with none there to tell by, or counting fewer tracks
                # than are known to be there, as one from between a person's add and this does.
                at, (was, moved, counted) = _moment(opened[0], "last_item_added_at"), stood
                count = getattr(opened[0], "num_tracks", None)
                now = at
                if was is None and base == [] and counted == 0 and not start:
                    # R-3379. KNOWN EMPTY BY ITS LISTING AND BY ITS COUNT, so any date it gives since is
                    # of a track put there since. Since is told by when the playlist last changed: read
                    # from before a person emptied it, it gives a date and a count of then.
                    now, was = _moment(opened[0], "last_updated"), moved
                if (
                    None not in (at, now, was) and now > was
                    and _count(count) and _count(counted)
                    and count >= max(len(members), counted + len(named))
                ):
                    said_at = at.astimezone(timezone.utc).isoformat()
                    dated.update({one: said_at for one in chunk if one in named})
                left = [one for one in chunk if one not in named]
                unnamed.update({one: tuple(other for other in chunk if other != one) for one in left})
                # R-3029. ANSWERED ONLY WHEN SENT AGAIN: a provider holding what the first
                # sending landed names nothing, in the words it refuses a track in.
                # A right read back shows what an answer named, so is from after that request
                # and each before it, and settles what they left out.
                kept = unsettled | set(left if raised else ())
                unsettled = kept if len(left) == len(chunk) else set()
                self._unsettled[playlist_id] = unsettled
            if len(said) < len(lacking):
                try:
                    members = self._added_read_back(playlist_id, members, lacking, said, off)
                except Exception:
                    # R-2982. NO WHOLE READ BACK, so what the answers named landed, which
                    # ``members`` holds already, and the rest are not known.
                    self._unconfirmed[playlist_id] = tuple(
                        one for one in lacking if one not in said
                    )
                    raise
            held = set(members)
            # R-2941. A write not known whole proves nothing to an order.
            if base is not None and playlist_id not in self._unconfirmed:
                self._left[playlist_id] = [*base, *(one for one in lacking if one in held)]
        return tuple(one for one in wanted if one in held)

    def _added_read_back(
        self, playlist_id: str, members: list[str], lacking: list[str], said: set[str],
        off: set[str],
    ) -> list[str]:
        """The playlist after an add the answers named only ``said`` of ``lacking`` in (R-2941).

        ``members`` is what was known before it with what the answers named. The
        read back stands when it is right. SERVED FROM BEFORE THE ADD IT REFUSES
        NOTHING: short of its count as :func:`listing.read_is_stale` tells, empty
        under a count that is not, which leaves that nothing to ask past, or,
        whatever its count, lacking a track an answer named or holding one of
        ``off``, taken off just before. Then ``members`` stand, with each asked
        track it does show, and the rest are unconfirmed. It is not remembered as
        the playlist: this adapter goes on from ``members``, which may lack one of
        those.
        """
        judged = playlist_id in self._judged
        opened = self._playlist(playlist_id)
        reading = copy.copy(opened)
        pages: list[tuple[int, int]] = []
        tracks = self._listed(playlist_id, reading, pages)
        shown = [_identifier(track) for track in tracks]
        held = set(shown)
        old = not said <= held or bool(held & (off - set(lacking)))
        if not old and (shown or not getattr(opened, "num_tracks", None)) and not self._read(
            f"read the playlist {playlist_id} past where its listing ended",
            lambda: listing.read_is_stale(reading, shown, pages),
        ):
            self._remember(playlist_id, opened, shown)
            self._added_dates[playlist_id] = _dates_of(tracks)
            if judged:
                # R-2966. Judged before this account's own add, and now after it.
                self._judged.add(playlist_id)
            return shown
        members.extend(one for one in lacking if one in held and one not in said)
        self._counted.pop(playlist_id, None)
        unknown = tuple(one for one in lacking if one not in held and one not in said)
        if unknown:
            self._unconfirmed[playlist_id] = unknown
        return members

    def unconfirmed(self, playlist_id: str) -> tuple[str, ...]:
        """The tracks the last add there may or may not have landed (R-2941)."""
        return self._unconfirmed.get(str(playlist_id), ())

    def unanswered(self, playlist_id: str) -> tuple[str, ...]:
        """The tracks of the request the last add there failed on, unless it is known to have landed none (R-3021)."""
        return self._unanswered.get(str(playlist_id), ())

    def answered(self, playlist_id: str) -> service.Answered:
        """What the last add's answers there named, and when, and each track they left out that may be there (R-3029, R-3059)."""
        where = str(playlist_id)
        doubted = {*self._unconfirmed.get(where, ()), *self._unsettled.get(where, ())}
        return service.Answered(
            named=self._named.get(where, frozenset()),
            left={
                one: beside for one, beside in self._unnamed.get(where, {}).items() if one in doubted
            },
            dated=dict(self._dated.get(where, {})),
        )

    def added_dates(self, playlist_id: str) -> dict[str, str]:
        """When each track there was added, as a right reading since the last add there gave it (R-3045)."""
        return dict(self._added_dates.get(str(playlist_id), {}))

    def taken_off(self, playlist_id: str) -> tuple[str, ...]:
        """The tracks the last removal there took off, read back, though it raised since (R-2996)."""
        return self._taken_off.get(str(playlist_id), ())

    # ── folders (R-835) ─────────────────────────────────────────────────────

    def create_folder(self, name: str) -> str:
        """Create one root folder and return its identifier. NEVER RETRIED.

        No visibility step: the source system sets none, and the provider keeps
        an account's folders to the account.
        """
        doing = f"create the folder {name!r}"
        created = self._call(doing, lambda: self._session.user.create_folder(name), retries=0)
        return _created(created, "folder", doing)

    def move_to_folder(self, playlist_id: str, folder_id: str) -> None:
        """Put the playlist in the folder. RETRIED LIKE A WRITE, asking for one fixed place.

        The client answers a refused move with ``False`` rather than a raise.
        """
        handle = self._folder(folder_id)
        doing = f"put the playlist {playlist_id} in the folder {folder_id}"
        moved = self._call(
            doing, lambda: handle.move_items_to_folder([str(playlist_id)], str(folder_id))
        )
        if moved is False or moved is _ABSENT:
            raise account.provider_failure(
                RuntimeError("the provider did not accept the move into the folder"), doing
            )

    def rename_folder(self, folder_id: str, name: str) -> None:
        """Retitle one root folder, then read the root back (U1160). RETRIED LIKE A WRITE.

        A retitle names the folder it edits and asks for one fixed name, so the
        retry asks for what the first attempt asked for. The client's folder is
        built empty, as :meth:`_folder` builds it, and given the address its
        rename sends. A root that does not list the folder under the new name is
        refused, since a rename reported over a folder still carrying its old
        name would leave the ledger dropping the name the account carries.
        """
        identifier, wanted = str(folder_id), str(name)
        doing = f"rename the folder {identifier} to {wanted!r}"
        if not wanted.strip():
            raise refuse(
                "internal-error",
                f"a rename of the folder {identifier} was asked for with no name, so "
                f"nothing was sent",
                scope=Scope.SOURCE, origin=("outbound", "account"), detail={"folder_id": identifier},
            )
        handle = self._folder(identifier)
        handle.trn = f"trn:folder:{identifier}"
        accepted = self._call(doing, lambda: handle.rename(wanted))
        if accepted is False or accepted is _ABSENT:
            raise account.provider_failure(
                RuntimeError("the provider did not accept the new folder name"), doing
            )
        held = self.folders().get(identifier)
        if held != wanted:
            raise _refused(
                f"the folder {identifier} reads back as {held!r} after it was asked to take "
                f"the name {wanted!r}, so it was not renamed",
                "check the folder by hand in the provider's own player",
                Scope.RUN, folder_id=identifier, problem="read-back-differs",
            )

    # ── the judged readings (U220, U226) ────────────────────────────────────

    def _noting(self, playlist_id: str, after: str, **more: int) -> dict[str, Any]:
        """A record of one judged reading's readings and wait, kept from its start (U226).

        Appended now and filled as it goes, so a refusal raised anywhere inside
        the reading leaves it recorded as ``"refused"``.
        """
        note: dict[str, Any] = {
            "playlist_id": str(playlist_id), "after": after, "readings": 0, "waited": 0.0,
            "window_lagged": 0, "outcome": "refused", **more,
        }
        self._read_backs.append(note)
        return note

    def read_backs(self) -> tuple[dict[str, Any], ...]:
        """Every reading this adapter judged a write or an order by, in order (U226).

        Copies of :meth:`_noting`'s records. ``after`` is ``"order"``,
        ``"removal positions"``, ``"removal"`` (a removal's read back),
        ``"moves"`` (U231, adding ``moved`` and ``stale``, the 412s sent again)
        or ``"settle"``, whose outcome is ``"lags"`` when its window lagged;
        ``window_lagged`` counts readings whose window disagreed with an unpaged
        read that was not whole. ``crate sync pair`` carries them as its facts.
        """
        return tuple(dict(note) for note in self._read_backs)

    def _paused(self, note: dict[str, Any], seconds: float) -> None:
        """Pause before a reading taken again, and count the wait in its record."""
        self._sleep(seconds)
        note["waited"] += seconds

    def _reading(
        self, playlist_id: str, playlist: Any, pages_read: list[tuple[int, int]] | None = None
    ) -> tuple[list[str], Any, Any, str]:
        """One reading of an opened playlist: tracks by position, declared tracks and videos, and its window.

        TWO READS, THE WINDOW AND THEN THE UNPAGED ONE (U226): Sitting 84
        measured the window serving an old order for minutes after a move while
        the unpaged read served the new one. :func:`listing.judge_window` takes
        the unpaged tracks when that read is the whole playlist, else the
        window's, agreeing or marked ``WINDOW_LAGS``. The unpaged read is LAST,
        so the version tag the client keeps is its own (R-1360). Each caller
        judges the reading by its own rule. ``pages_read`` gains the window's pages.
        """
        pages = pages_read if pages_read is not None else []
        windowed = self._listed(playlist_id, playlist, pages)
        paged = [listing.row_id(track) for track in windowed]
        whole = self._read(
            f"read the playlist {playlist_id}",
            lambda: listing.playlist_tracks_unpaged(
                playlist, beside=len(paged), pages_read=pages, window=paged
            ),
        )
        unpaged = [listing.row_id(track) for track in whole]
        declared = getattr(playlist, "num_tracks", None)
        window = listing.judge_window(paged, unpaged, declared)
        self._read_dates[playlist_id] = _dates_of(
            whole if window == listing.WINDOW_UNPAGED else windowed
        )
        return (
            unpaged if window == listing.WINDOW_UNPAGED else paged, declared,
            getattr(playlist, "num_videos", None), window,
        )

    def _positions(self, playlist_id: str, playlist: Any) -> tuple[list[str], int | None]:
        """The playlist's tracks by position, refused when a position is unknowable, and a stale count.

        THE PROVIDER LEAVES OUT A TRACK THIS ACCOUNT CANNOT PLAY AND STILL COUNTS
        IT, so a read short of the declared total, or of none, has positions
        shifted and a removal by position would take the wrong track. The client
        removes by ITEM position, videos included, so any video, or no video
        count, refuses too. A window that lags (U226) refuses first. A read from
        the start can also be stale and short of a right count, both reads alike
        (measured 2026-12-22); it refuses here the same way, as ``read-stale`` and
        never with the advice to take tracks off (R-2926).

        A READ LONGER THAN THE COUNT IS THE OTHER CASE (U1201): nothing hidden
        makes one, so the count is stale, and it is answered beside the tracks,
        None otherwise. The caller refuses it or proves the reading;
        nothing is remembered of it here.
        """
        pages: list[tuple[int, int]] = []
        members, declared, videos, window = self._reading(playlist_id, playlist, pages)
        if window == listing.WINDOW_LAGS:
            raise _window_lags(str(playlist_id), "nothing was sent on that reading")
        if self._read(
            f"read the playlist {playlist_id} past where its listing ended",
            lambda: listing.read_is_stale(playlist, members, pages),
        ):
            raise _read_stale(playlist_id, declared, len(members))
        if not _count(declared) or declared > len(members) or not _count(videos) or videos != 0:
            raise _refused(
                f"the playlist {playlist_id} declares {declared!r} track(s) and "
                f"{videos!r} video(s), and {len(members)} track(s) could be read, so "
                f"which position holds which track is not known and nothing was "
                f"taken off it",
                "take the tracks off by hand in the provider's own player, or "
                "remove the tracks this account cannot play first",
                Scope.SOURCE, playlist_id=str(playlist_id), problem="positions-unknown",
            )
        if declared < len(members):
            return members, declared
        self._members[playlist_id] = members
        self._counted[playlist_id] = list(members)
        return members, None

    def _vouched(
        self, identifier: str, kept: str, *, removal: tuple[str, ...] = ()
    ) -> None:
        """Refuse, before any provider call, a playlist nothing vouches for changing.

        TWO RECORDS VOUCH FOR ANY CHANGE: the outbound ledger, for a playlist the
        product made (R-836), and the playlist pairs, for one of the author's own
        the author marked to stay the same list as a rekordbox playlist (U130).
        A THIRD VOUCHES FOR A ``removal`` ALONE (U1001): a dislike's removal the
        ledger holds reserved for every one of those tracks on that playlist,
        which ``swipe unlist`` writes just before the call and releases after it. ``kept`` says what was not done.
        AN ACCOUNT OPENED WITH NO CONFIGURATION CAN READ NO RECORD (U1150), so it
        is refused as that, ``no-configuration``, rather than as a playlist the
        ledger does not record; no move or removal is allowed without one.
        """
        if self._cfg is None:
            raise _refused(
                f"the account was opened with no configuration, so no record could "
                f"be read to vouch for the playlist {identifier}; {kept} and the "
                f"provider was not asked",
                "open the account with its configuration, open_account(config.load()), "
                "and run it again",
                Scope.RUN, playlist_id=identifier, problem="no-configuration",
            )
        if (
            ledger.product_made(self._cfg, identifier)
            or pairs.paired(self._cfg, identifier)
            or (removal and ledger.dislike_reserved(self._cfg, identifier, removal))
        ):
            return
        raise _refused(
            f"the outbound ledger does not record the playlist {identifier} as "
            f"one this product created and no playlist pair names it, so "
            f"{kept} and the provider was not asked",
            "change the playlist by hand in the provider's own player",
            Scope.SOURCE, playlist_id=identifier, problem="not-product-made",
        )

    def _settled(
        self,
        identifier: str,
        known: tuple[str, ...] | None,
        *,
        exact: bool = False,
        after: str = "order",
        kept: str = "no track was moved",
        agreed: tuple[str, ...] | None = None,
        left: tuple[str, ...] | None = None,
    ) -> tuple[Any, list[str], bool]:
        """The playlist opened and read for an order or a removal, once the reading agrees (U220).

        ``known`` is what was last known of the playlist, None for nothing.
        ``exact`` compares its distinct tracks in order, for a reading the
        caller took; otherwise the tracks held, since a provider may place an
        add elsewhere. ``agreed`` (R-1411) is an order the caller agreed on
        before this command wrote, which the tracks of it held must stand in.

        A READING THAT LAGS A WRITE IS WHAT THIS IS FOR (Sitting 62): one that
        disagrees, or is short of its count while something is known, is taken
        again after each pause of :data:`ORDER_PAUSES`, and once
        :data:`ORDER_REREADS` are spent the last refusal is raised with nothing
        sent. With nothing known a short reading refuses at once, having no
        write to lag; a lagging window (U226) is read again either way.
        ``after`` names the record, ``kept`` what a refusal says was not done.

        A STALE COUNT (U1201), fewer declared than read, is asked for again on
        each of those fresh opens. Low on every one, the reading is taken only
        when all of them are one order and hold exactly ``left``, what this
        run's own writes left there. A removal passes no ``known`` and no
        ``left``, so it refuses at once: a wrong position there loses a track,
        where a wrong move loses only a place. The third value says a reading
        was taken so, over a count that never matched it.
        """

        def agrees(reading: list[str]) -> bool:
            if agreed is not None and not _in_agreed_order(reading, agreed):
                return False
            if known is None:
                return True
            if exact:
                return list(dict.fromkeys(reading)) == list(dict.fromkeys(known))
            return sorted(reading) == sorted(known)

        note = self._noting(identifier, after)
        last: CratekitError | None = None
        proven: list[list[str]] = []
        for attempt in range(ORDER_REREADS + 1):
            if attempt:
                self._paused(note, _pause(attempt))
            playlist = self._playlist(identifier)
            note["readings"] += 1
            try:
                reading, stale = self._positions(identifier, playlist)
            except CratekitError as exc:
                problem = (exc.cause.detail or {}).get("problem")
                if problem == "window-lags":
                    note["window_lagged"] += 1
                    last = _window_lags(
                        identifier, kept, readings=note["readings"], waited=note["waited"]
                    )
                    continue
                if known is None or problem not in ("positions-unknown", "read-stale"):
                    raise
                last = exc
                continue
            if stale is not None:
                note["count_stale"] = stale
                why = "its positions need a count that matches what is read"
                if known is not None and left is None:
                    why = "no write of this run says what it should hold"
                elif left is not None and (
                    sorted(reading) != sorted(left) or not agrees(reading)
                ):
                    why = "what was read is not what this run recorded its own writes left there"
                elif left is not None:
                    proven.append(reading)
                    if len(proven) == ORDER_REREADS + 1 and all(
                        one == reading for one in proven
                    ):
                        note["outcome"] = "done"
                        return playlist, reading, True
                    why = "its readings did not all agree"
                last = _count_stale(identifier, stale, len(reading), kept, why, note)
                if known is None:
                    raise last
                continue
            if agrees(reading):
                note["outcome"] = "done"
                return playlist, reading, False
            last = _refused(
                f"the playlist {identifier} read {attempt + 1} time(s) does not hold "
                f"what was last known of it, so the reading may lag a write and "
                + kept,
                "check the playlist by hand in the provider's own player, then "
                "run the sync again",
                Scope.RUN, playlist_id=identifier, problem="read-differs",
            )
        assert last is not None
        raise last

    # ── the order (U220, U231) ──────────────────────────────────────────────

    def order_tracks(
        self,
        playlist_id: str,
        remote_ids: tuple[str, ...],
        *,
        expect: tuple[str, ...] | None = None,
        begun: Callable[[tuple[str, ...], tuple[str, ...]], Callable[[int, int], None] | None]
        | None = None,
        agreed: tuple[str, ...] | None = None,
        left: tuple[str, ...] | None = None,
    ) -> tuple[str, ...]:
        """Put the playlist's tracks in this order, the moves sent with no read back between.

        Asked of :meth:`_vouched` before the playlist is opened. EVERY MOVE IS
        TO THE FRONT (U220), the one move whose landing does not depend on how
        the provider counts its target; the longest run already in order at the
        tail stays. PLANNED FROM ONE JUDGED READING (:meth:`_settled`), SENT
        BLIND (U231): Sitting 86 measured reads lagging moves for minutes, so
        the caller reads once, later (:meth:`settled_order`).

        ``begun`` and the recorder it may answer (R-1394) are told before any
        move and before each, as the protocol says; whatever either raises
        sends nothing further. A 412 changed nothing (Sitting 62): the recorder
        is told so before the pause, and THE SAME MOVE is sent again on a fresh
        open, at most :data:`ORDER_REREADS` times. NO MOVE IS SENT TWICE for any
        other failure, since one that landed would then move another track.

        ``left`` is what the run's own writes left there, as an earlier command
        recorded it from :meth:`writes_left`, this adapter's own when not given.
        It lets a playlist whose declared count stays low be ordered (U1201,
        :meth:`_settled`), and is what is known of one nothing else is. Over
        such a count NO MOVE IS SENT AGAIN ON A 412: the tag says the playlist
        is not the one read, and no count is there to say otherwise.
        """
        identifier = str(playlist_id)
        self._vouched(identifier, "no track was moved")
        own = self.writes_left(identifier)
        self._left.pop(identifier, None)
        self._counted.pop(identifier, None)
        left = tuple(str(one) for one in left) if left is not None else own
        known: Iterable[str] | None = self._members.get(identifier, left)
        if expect is not None:
            known = expect
        playlist, before, low = self._settled(
            identifier,
            tuple(known) if known is not None else None,
            exact=expect is not None,
            agreed=tuple(str(one) for one in agreed) if agreed is not None else None,
            left=left,
        )
        # R-3045. THE LAST READING WAS THE ONE THAT AGREED, so its dates are said as right.
        self._added_dates[identifier] = self._read_dates.get(identifier, {})
        moves = _to_the_front(before, remote_ids)
        if not moves:
            return tuple(before)
        end = reduce(_fronted, moves, list(before))
        told = begun(tuple(before), tuple(end)) if begun is not None else None
        doing = f"put the playlist {identifier} in order"
        note = self._noting(identifier, "moves", moved=0, stale=0)
        now = list(before)
        for number, one in enumerate(moves, start=1):
            at = now.index(one)
            stale = 0
            while True:
                if told is not None:
                    told(number, number - 1)
                try:
                    accepted = self._call(
                        doing, lambda: playlist.move_by_indices([at], 0), retries=0
                    )
                    break
                except CratekitError as exc:
                    if not _stale_tag(exc):
                        raise
                    if told is not None:
                        # R-1394. A 412 CHANGED NOTHING: recorded before the
                        # pause, so a stop inside it reads as no move in flight.
                        told(number - 1, number - 1)
                    if low or stale >= ORDER_REREADS:
                        raise
                    # The same move, never planned afresh, sent once the
                    # playlist is opened for the tag it carries now.
                    stale += 1
                    note["stale"] += 1
                    self._paused(note, _pause(stale))
                    playlist = self._playlist(identifier)
            if accepted is False or accepted is _ABSENT:
                raise account.provider_failure(
                    RuntimeError("the provider did not accept the move"), doing
                )
            now = _fronted(now, one)
            note["moved"] += 1
        note["outcome"] = "done"
        self._members[identifier] = list(now)
        return tuple(now)

    def settled_order(self, playlist_id: str, *, wait: float = 0.0) -> tuple[str, ...] | None:
        """The playlist's order as the provider serves it, read once after ``wait`` seconds (U231).

        The one reading that decides an order :meth:`order_tracks` sent blind.
        The pause is counted in its record, so a caller with other playlists to
        write waits only what is left. One judged reading, never read again: a
        window that lags an unpaged read that is not whole answers None, and the
        caller leaves the order pending. Reads only, so no record is asked.
        """
        identifier = str(playlist_id)
        note = self._noting(identifier, "settle")
        if wait > 0:
            self._paused(note, wait)
        playlist = self._playlist(identifier)
        note["readings"] += 1
        members, _declared, _videos, window = self._reading(identifier, playlist)
        if window == listing.WINDOW_LAGS:
            note["window_lagged"] += 1
            note["outcome"] = "lags"
            return None
        note["outcome"] = "done"
        self._members[identifier] = list(members)
        return tuple(members)

    # ── the removals (R-836, U123) ──────────────────────────────────────────

    def remove_tracks(self, playlist_id: str, remote_ids: tuple[str, ...]) -> tuple[str, ...]:
        """Take tracks off one playlist the product made or the author paired. NEVER RETRIED.

        Asked of :meth:`_vouched` before the playlist is opened. BY POSITION,
        since the client's remove by identifier reads one page: the positions
        are read as an order's first reading is (:meth:`_settled`). Not retried,
        since a removal that landed and timed out, sent again, would take off
        whatever moved into those positions; read back by
        :meth:`_removal_read_back`, whose reading the next request is planned on.

        THE FIRST READING IS ASKED ABOUT FROM PAST ITS START before any place is
        sent: one from before a change can be as long as the count and carry the
        current version tag, so its places would take off tracks nobody named
        (R-2990), and a track it lacks would be said to be off (R-2979). Asked of the
        unpaged read, which every reading that gets here is (:meth:`_reading`). A
        later request goes on from the read back, and asks nothing more.

        WHAT EACH REQUEST TOOK OFF IS KEPT AS IT IS READ BACK (:meth:`taken_off`),
        so a later one that fails loses none of it (R-2996).
        """
        identifier = str(playlist_id)
        self._taken_off.pop(identifier, None)
        wanted = [str(one) for one in dict.fromkeys(remote_ids) if str(one)]
        self._vouched(identifier, "no track was taken off it", removal=tuple(wanted))
        asked = set(wanted)
        doing = f"take {len(wanted)} tracks off the playlist {identifier}"
        playlist, before, _low = (
            self._settled(
                identifier, None, after="removal positions", kept="nothing was taken off it"
            )
            if wanted
            else (None, [], False)
        )
        # THROUGH A COPY, so the removal is sent with the tag of the positions read.
        if playlist is not None and self._read(
            f"read the playlist {identifier} from past its start",
            lambda again=copy.copy(playlist): listing.unpaged_start_is_stale(again, before),
        ):
            self._members.pop(identifier, None)
            self._counted.pop(identifier, None)
            raise _read_stale(identifier, playlist.num_tracks, len(before))
        while playlist is not None:
            at = sorted(i for i, one in enumerate(before) if one in asked)[:REMOVE_CHUNK]
            if not at:
                break
            accepted = self._call(doing, lambda: playlist.remove_by_indices(at), retries=0)
            if accepted is False or accepted is _ABSENT:
                raise account.provider_failure(
                    RuntimeError("the provider did not accept the removal"), doing
                )
            gone = set(at)
            expected = [one for i, one in enumerate(before) if i not in gone]
            sent_for = {before[i] for i in at}
            playlist, before = self._removal_read_back(identifier, before, expected)
            self._taken_off[identifier] = (
                *self.taken_off(identifier),
                *(one for one in wanted if one in sent_for and one not in before),
            )
        held = set(self._members.get(identifier, ()))
        gone_now = tuple(one for one in wanted if one not in held)
        self._off.setdefault(identifier, set()).update(gone_now)
        return gone_now

    def _removal_read_back(
        self, identifier: str, before: list[str], expected: list[str]
    ) -> tuple[Any, list[str]]:
        """The playlist opened and read after a removal, which must be ``expected`` (R-1308).

        EACH READING IS JUDGED ON ITS TWO HALVES, tracks and declared count,
        each BEFORE the removal or AFTER it, no video declared. Both after is
        done. Either half before, the other before or after, LAGS the removal:
        read again as :meth:`_settled` reads, then refused saying it may have
        landed. Anything else, a wrong track gone, refuses at once.
        """
        note = self._noting(identifier, "removal")
        lagged = False
        tracks: str | None = None
        counted: str | None = None
        for attempt in range(ORDER_REREADS + 1):
            if attempt:
                self._paused(note, _pause(attempt))
            playlist = self._playlist(identifier)
            note["readings"] += 1
            reading, declared, videos, window = self._reading(identifier, playlist)
            # U226. A window that disagrees with an unpaged read not whole says
            # nothing of which tracks are on it now: that half is a lag.
            if window == listing.WINDOW_LAGS:
                note["window_lagged"] += 1
                tracks = "window"
            else:
                tracks = (
                    "before" if reading == before else "after" if reading == expected else None
                )
            counted = (
                None
                if not _count(declared) or not _count(videos) or videos != 0
                else "before"
                if declared == len(before)
                else "after"
                if declared == len(expected)
                else None
            )
            if tracks == counted == "after":
                self._members[identifier] = reading
                self._left[identifier] = list(reading)
                note["outcome"] = "done"
                return playlist, reading
            lagged = tracks is not None and counted is not None
            if not lagged:
                break
        # WHAT THE PLAYLIST HOLDS IS NOT KNOWN NOW, so it is forgotten.
        self._members.pop(identifier, None)
        self._left.pop(identifier, None)
        shown = {
            ("before", "before"): "still read as it was before a removal",
            ("before", "after"): (
                "read after a removal with its declared count changed and its "
                "tracks still as they were before"
            ),
            ("after", "before"): (
                "read after a removal with its tracks changed as asked and its "
                "declared count still as it was before"
            ),
            ("window", "before"): (
                "read after a removal with its pages otherwise than the provider's "
                "unpaged read and its declared count still as it was before"
            ),
            ("window", "after"): (
                "read after a removal with its pages otherwise than the provider's "
                "unpaged read and its declared count changed"
            ),
        }
        # NOT ``provider_failure``, whose remedy is to run it again: a playlist
        # that did not change as asked may have lost the wrong track.
        raise _refused(
            (
                f"the playlist {identifier} {shown[(tracks, counted)]} after "
                f"{note['readings']} readings and {_waited(note['waited'])} seconds, "
                f"so the removal may have landed with the read lagging it; nothing "
                f"more was sent"
            )
            if lagged
            else (
                f"the playlist {identifier} read back after a removal is not "
                f"what it held with the asked positions gone, so a track other "
                f"than the asked ones may have come off, and nothing more was sent"
            ),
            "check the playlist by hand in the provider's own player "
            "before running anything on it again",
            Scope.RUN, playlist_id=identifier, problem="read-back-differs",
            lagged="yes" if lagged else "no", readings=str(note["readings"]),
            waited=_waited(note["waited"]),
        )

    def _served(self, doing: str, identifier: str) -> Any:
        """The playlist the provider serves now, or None, forgotten here, when it has none."""
        found = self._call(doing, lambda: self._session.playlist(identifier))
        if found is _ABSENT or found is None:
            self._members.pop(identifier, None)
            return None
        return found

    def _sent_and_read_back(
        self, doing: str, send: Callable[[], Any], identifier: str, named: str
    ) -> None:
        """Send a playlist's delete, NEVER RETRIED, and read back that it is gone.

        A delete that timed out is read back rather than sent again, and one
        the provider still serves is refused, so a removal that did not happen
        is never reported as one that did.
        """
        if self._call(doing, send, retries=0) is False:
            raise account.provider_failure(
                RuntimeError("the provider did not accept the removal"), doing
            )
        if self._served(doing, identifier) is not None:
            raise _refused(
                f"{named} is still served by the provider after it was asked to "
                f"remove it, so it was not removed",
                "check the playlist by hand in the provider's own player",
                Scope.RUN, playlist_id=identifier, problem="read-back-differs",
            )
        self._members.pop(identifier, None)

    def remove_playlist(self, playlist_id: str) -> None:
        """Remove one playlist the product made (U123). NEVER RETRIED, read back.

        THE LEDGER IS ASKED FIRST, before any provider call. A playlist the
        provider no longer has is already removed, so a resume that asks again
        after a removal landed removes nothing.
        """
        identifier = str(playlist_id)
        if self._cfg is None or not ledger.product_made(self._cfg, identifier):
            raise _refused(
                f"the outbound ledger does not record the playlist {identifier} as "
                f"one this product created, so it was not removed and the provider "
                f"was not asked",
                "remove the playlist by hand in the provider's own player",
                Scope.SOURCE, playlist_id=identifier, problem="not-product-made",
            )
        doing = f"remove the playlist {identifier}"
        found = self._served(doing, identifier)
        if found is None:
            return
        # THE CLIENT HANDS BACK A PLAYLIST IT OWNS WITH A DELETE AND ANY OTHER
        # WITHOUT ONE; read as an attribute, so the suite's removal scan sees it.
        remove = found.delete if hasattr(found, "delete") else None
        if not callable(remove):
            raise _refused(
                f"the provider does not serve the playlist {identifier} as one this "
                f"account owns, so it was not removed",
                "remove the playlist by hand in the provider's own player",
                Scope.SOURCE, playlist_id=identifier, problem="not-owned",
            )
        self._sent_and_read_back(doing, remove, identifier, f"the playlist {identifier}")

    # ── the account root's removals (U143) ──────────────────────────────────

    def _claimed(self, identifier: str) -> bool:
        """Whether any ledger record names the playlist, made or adopted."""
        cfg = self._cfg
        return (
            ledger.product_made(cfg, identifier)
            or identifier in ledger.label_playlist_ids(cfg)
            or identifier in ledger.set_playlist_ids(cfg)
            or identifier in ledger.exported_playlist_ids(cfg)
        )

    def remove_root_playlist(self, playlist_id: str, kind: str) -> None:
        """Remove one root playlist of the named kind (U143). NEVER RETRIED, read back.

        THE KIND IS ASKED FIRST, then the ledger, with no provider call. THE
        PROVIDER'S OWN ANSWER MUST BE OF THE KIND: debris carries the label
        batch's suffix, case exactly; an empty one declares no track and no
        video. Where it sits, and whether debris's tracks are filed, the caller
        reads again before it asks (``organize.root.apply``).
        """
        from cratekit.sync.playlists import is_library_debris

        identifier = str(playlist_id)
        what = f"the playlist {identifier}"
        if kind not in kinds.ROOT_REMOVALS:
            raise _root_refusal(
                what, f"{kind!r} is not a kind of root playlist this account removes",
                "not-a-root-kind", playlist_id=identifier,
            )
        if self._cfg is None or self._claimed(identifier):
            raise _root_refusal(
                what,
                "a ledger record names it, or no ledger could be read, and the "
                "product's own playlists are not removed as root debris or empties",
                "ledger-claimed", playlist_id=identifier,
            )
        doing = f"remove the {kind} playlist {identifier}"
        found = self._served(doing, identifier)
        if found is None:
            return
        name = str(getattr(found, "name", "") or "")
        tracks = getattr(found, "num_tracks", None)
        videos = getattr(found, "num_videos", None)
        if kind == kinds.DEBRIS:
            served = is_library_debris(name)
        else:
            served = _count(tracks) and _count(videos) and tracks == 0 and videos == 0
        if not served:
            raise _root_refusal(
                what,
                f"the provider serves it as {name!r} with {tracks!r} track(s) and "
                f"{videos!r} video(s), which is not {kind}",
                "not-this-kind", playlist_id=identifier, kind=kind,
            )
        remove = found.delete if hasattr(found, "delete") else None
        if not callable(remove):
            raise _root_refusal(
                what, "the provider does not serve it as one this account owns", "not-owned",
                playlist_id=identifier,
            )
        self._sent_and_read_back(doing, remove, identifier, f"the {kind} playlist {identifier}")

    def remove_legacy_folder(self, folder_id: str) -> None:
        """Remove one empty legacy year folder at the root (U143). NEVER RETRIED, read back.

        READ FIRST: the root's folders must list it under a legacy year folder's
        name, holding no playlist and no folder; one the root no longer lists is
        already removed. Removed through the collection's own removal, which
        names the folder by identifier, rather than the client's folder object,
        whose lookup reads one page of fifty root folders (R-835).
        """
        identifier = str(folder_id)
        what = f"the folder {identifier}"
        root = self.folders()
        if identifier not in root:
            return
        name = root[identifier]
        if not kinds.legacy_year(name):
            raise _root_refusal(
                what, f"its name {name!r} is not a legacy year folder's", "not-a-legacy-folder",
                folder_id=identifier,
            )
        held = len(self.folder_playlists(identifier)) + len(self.folder_folders(identifier))
        if held:
            raise _root_refusal(
                what, f"{name!r} still holds {held} playlist(s) or folder(s)", "not-empty",
                folder_id=identifier,
            )
        doing = f"remove the folder {identifier}"
        # THE CLIENT IS REACHED INSIDE THE CALL, so a session with no user is
        # translated like any failure. A NOT FOUND ANSWER IS READ BACK: the
        # folder may have gone since the read.
        accepted = self._call(
            doing,
            lambda: self._session.user.favorites.remove_folders_playlists(
                [identifier], type="folder"
            ),
            retries=0,
        )
        if accepted is False:
            raise account.provider_failure(
                RuntimeError("the provider did not accept the folder removal"), doing
            )
        if identifier in self.folders():
            raise _refused(
                f"the folder {identifier} is still listed at the root after it was "
                f"asked to remove it, so it was not removed",
                "check the folder by hand in the provider's own player",
                Scope.RUN, folder_id=identifier, problem="read-back-differs",
            )


def open_account(cfg: Any = None) -> TidalAccount:
    """A fresh account over the process's logged in client, from the stored session.

    The client is the one :func:`provider_session.session_for` holds for the
    process (U261), shared with the label catalogue, so a verb that opens both
    logs in once. ``cfg`` is the FROZEN configuration the pacing gate reads its
    interval and cooldown off (R-705); None means the gate's own defaults.
    """
    held = provider_session.session_for(cfg)
    return TidalAccount(held.client, cfg=cfg)


__all__ = [
    "ADD_CHUNK", "NOT_FOUND_NAMES", "REMOVE_CHUNK", "TRACK_HOSTS", "WRITE_RETRIES",
    "TidalAccount", "open_account", "track_reference",
]
