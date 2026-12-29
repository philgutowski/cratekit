"""A rekordbox folder mirrored onto the streaming account as one flat root folder (U147).

THE SHAPE. Every genre folder of the routing tree, and the Favorites folder, is
copied to the account as one root folder of the same name holding one private
playlist per rekordbox playlist. The root is flat (2026-10-13) because the
provider's app draws no nested folder, and a playlist's title carries its
folder, ``Deep House Low``, because the account's search shows a title alone.
The caller hands in the titles.

A MIRROR, NOT AN EXPORT. Each mirrored playlist ends a refresh holding exactly
the account tracks of its rekordbox playlist, a track added on the account by
hand included, which is safe because the ledger records every mirrored playlist
as one the product created and the account seam asks it before any removal
(R-836). A mirrored folder is never removed, and a mirrored playlist only when
it is the INBOX folder's and its batch left INBOX (U150); any other playlist the
tree no longer declares is left and named.

THE PLAN READS AND WRITES NOTHING. Every library row is matched through
``match_track``; a match is linked in the ledger and a miss remembered with
what it was asked under (R-1031), so a refresh asks only about new rows. A tie
between agreeing releases is broken by taking one (R-1032, pairs since U208),
since a listening copy writes nothing back. A folder is reused by the ledger's
record, then by its one exact name, else made; two of the name refuse it. A
playlist is reused by the ledger's record, else made; one of the same title the
ledger does not record is a person's, left and named.

THE APPLY RECORDS EACH WRITE AS IT LANDS, :mod:`folders`' rule, so a stopped
apply leaves everything recorded for the next plan. Tracks go 100 per add;
removals run last, so a track moving bands is on its new playlist first.

AN EDIT MADE ON THE ACCOUNT IS NOT UNDONE (U201, U204). Each playlist keeps a
snapshot of what both sides held when a refresh last finished it, and the
caller hands in a HOLD per playlist (:mod:`mirror_edits`): a held track is never
taken off nor added back. A short listing keeps the snapshot's word on every
track it did not list. Membership is mirrored, not order.

Layer: modules.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from cratekit.core import config
from cratekit.core.cause import CratekitError, Scope, refuse
from cratekit.modules.outbound import adds, folders, ledger
from cratekit.modules.outbound.mirror_edits import Hold, agreed_with
from cratekit.modules.outbound.service import (
    ABSENT,
    AGREEING_RELEASES,
    UNREADABLE_CANDIDATE,
    Answered,
    PlaylistListing,
    RemoteAccount,
)

_ORIGIN = ("outbound", "mirror")

#: What happens to a folder, and to each playlist.
CREATE = "create"
REUSE = "reuse"
ADOPT = "adopt"
#: A person's playlist of the same title, left with nothing made beside it.
LEFT = "left"
#: The recorded playlist is not in the folder and could not be read, as one
#: deleted on the account looks.
UNREADABLE = "unreadable"
#: A retiring folder the account lacks that nothing would go into (U150).
UNMADE = "not made"
#: A mirrored playlist removed because what it mirrors left the folder (U150).
RETIRE = "remove"
#: A mirrored folder or playlist retitled because rekordbox's was (U1160).
RENAME = "rename"

#: The refusal of a name two folders take, on the account or in the library.
AMBIGUOUS_REASON = "account-mirror-ambiguous"

#: How many tracks one add carries, :data:`folders.CHUNK`'s number and reason.
CHUNK = 100

#: Why a row is left out of its mirrored playlist, when the account says no more.
NO_ISRC = "the row carries no ISRC, in the database or in its file"
NO_MATCH = "the account has no track this row's ISRC names"

#: A candidate that could not be read says nothing of the row, so such a miss
#: is never remembered (R-1031).
UNREAD = UNREADABLE_CANDIDATE

#: A miss remembered with a tie's words before ties were broken (R-1032) is
#: asked again rather than reused.
TIED = AGREEING_RELEASES

#: Why a row linked to a track the provider refused before is matched again
#: (U1161): the provider answers that track not found, or will not play it.
WITHDRAWN = "withdrawn: the provider no longer offers the track this row was linked to"
#: The answer's reason on the run that matched such a row to its current release.
RELINKED = f"{WITHDRAWN}, so it was matched again by its ISRC"
#: The start of a remembered miss for such a row with no current release.
NO_RELEASE = f"{WITHDRAWN}, and it has no current release"
#: Why the ISRC's answer is no current release: the provider will not play it.
UNPLAYABLE = "its ISRC names only a track the provider no longer offers"


def title(folder: str, playlist: str) -> str:
    """A mirrored playlist's account title, ``<Folder> <Playlist>``."""
    return f"{folder} {playlist}"


#: rekordbox's top level folder of sets in progress (U959), its name compared
#: stripped, since the live library's carries a trailing space.
WIP = "WIP"


def wip_title(path: tuple[str, ...]) -> str:
    """The account title the mirror gives a playlist under WIP, top folder first, or ``""`` (U959).

    ``WIP <Playlist>`` directly under it, ``<Subfolder> <Playlist>`` one level
    down, the folder names stripped; nothing deeper, and nothing outside WIP.
    ``crate sync pair`` reads it too, so the two never disagree on a title.
    """
    if len(path) not in (2, 3) or path[0].strip() != WIP:
        return ""
    return title(WIP if len(path) == 2 else path[1].strip(), path[-1])


@dataclass(frozen=True, slots=True)
class Row:
    """One library membership. ``isrc`` is the database's own code, folded, or empty."""

    content_id: str
    title: str = ""
    artist: str = ""
    isrc: str = ""
    path: str = ""
    #: When the membership was made in rekordbox, or ``""``; read for a genre
    #: folder only, where an edit's time is asked (U201).
    added: str = ""


@dataclass(frozen=True, slots=True)
class Source:
    """One rekordbox playlist of a folder, under the title its mirror takes."""

    name: str
    rows: tuple[Row, ...] = ()
    #: The rekordbox playlist it reads, by node id, or ``""`` (U1160).
    node_id: str = ""


@dataclass(frozen=True, slots=True)
class Folder:
    """One rekordbox folder to mirror, under the root folder name it takes.

    ``retire`` is INBOX's (U150): a recorded playlist the folder no longer
    declares is removed unless its title is in ``present``, every node the
    folder holds now, since not recognising a batch is no evidence it left.
    """

    name: str
    playlists: tuple[Source, ...] = ()
    retire: bool = False
    present: frozenset[str] = frozenset()
    #: The edit rule reading it, ``mirror_edits.GENRE``, ``FAVORITES``,
    #: ``INBOX`` or ``WIP``, or ``""`` for a folder mirrored one way.
    edits: str = ""
    #: Each node of the folder that is not mirrored, ``(label, reason)`` (U214).
    unmirrored: tuple[tuple[str, str], ...] = ()
    #: The rekordbox folder it reads, by node id, or ``""`` (U1160): INBOX reads
    #: none, so it ties by name.
    node_id: str = ""


@dataclass(frozen=True, slots=True)
class Identity:
    """What the account is asked to match a row by: its code, its album, its title."""

    isrc: str = ""
    album: str = ""
    title: str = ""
    #: A code read off the file's own tag must agree with the row, since a file
    #: tagged with another recording's code would name the wrong track (R-879).
    agree: bool = False


class Counted:
    """The account seam with every call counted, the request count a run reports.

    A chunked add of 250 tracks is three; ``seconds`` runs from construction
    or the last :meth:`lap`.
    """

    def __init__(self, account: RemoteAccount) -> None:
        self._account = account
        self.requests = 0
        self.by_member: dict[str, int] = {}
        self._started = time.monotonic()

    def _count(self, name: str, spent: int) -> None:
        self.requests += spent
        self.by_member[name] = self.by_member.get(name, 0) + spent

    def __getattr__(self, name: str) -> Any:
        member = getattr(self._account, name)
        if not callable(member):
            return member

        def counted(*args: Any, **kwargs: Any) -> Any:
            self._count(name, 1)
            return member(*args, **kwargs)

        return counted

    def unconfirmed(self, playlist_id: str) -> tuple[str, ...]:
        """Asked of nobody, so counted as no request (R-2941)."""
        return self._account.unconfirmed(playlist_id)

    def unanswered(self, playlist_id: str) -> tuple[str, ...]:
        """Asked of nobody, so counted as no request (R-3021)."""
        return self._account.unanswered(playlist_id)

    def answered(self, playlist_id: str) -> Answered:
        """Asked of nobody, so counted as no request (R-3029)."""
        return self._account.answered(playlist_id)

    def added_dates(self, playlist_id: str) -> Mapping[str, str]:
        """Asked of nobody, so counted as no request (R-3045)."""
        return self._account.added_dates(playlist_id)

    def lap(self) -> tuple[int, float]:
        """The requests and seconds since the last lap, and a new lap begun."""
        now = time.monotonic()
        said = (self.requests, round(now - self._started, 2))
        self.requests, self.by_member, self._started = 0, {}, now
        return said


class Matcher:
    """Library rows to account tracks: what is already known first, the provider second.

    A LINK is reused while the row's database code is empty or the one it was
    matched under, so a retagged row is matched again. A MISS is reused while
    the row is asked under what it was missed under (R-1031), :meth:`under`;
    ``rematch`` asks every miss again. ``known`` is each row's own provider
    track from a label landing (U150), answered before any miss or request.
    ``seen`` is a frozen plan's answers, so a rebuilt plan asks about none of
    its rows. A tie between agreeing releases is matched as one of them
    (R-1032), since a mirror writes nothing back; the hearts keep R-572's
    refusal. ``fresh`` and ``missed`` gather what an apply records.

    A WITHDRAWN TRACK IS MATCHED AGAIN (U1161). ``refused`` is every track the
    ledger records a mirrored playlist's add refused. A row answered by one of
    them, by its link or its landing, asks ``track_offered`` once per track per
    run; only a False, not found or not playable, reads it withdrawn, and the
    row is matched again by the same ``match_track`` call, its answer asked
    the same once, ``withdrawn`` gathering what the ledger drops. Any other
    answer, or a read that fails, keeps the track refused before, and a
    failure asks no more. A row remembered withdrawn is never answered by its
    landing's track, which is the withdrawn one, so an edit or ``rematch``
    asks it by its ISRC the same way.
    """

    def __init__(
        self,
        account: RemoteAccount,
        links: Mapping[str, tuple[str, str]],
        identify: Callable[[Row], Identity],
        *,
        misses: Mapping[str, tuple[str, Sequence[str]]] | None = None,
        signature: Callable[[Row], str] | None = None,
        rematch: bool = False,
        seen: Mapping[str, tuple[str, str, str]] | None = None,
        known: Mapping[str, str] | None = None,
        refused: Iterable[str] = (),
    ) -> None:
        self._account = account
        self._links = dict(links)
        self._identify = identify
        self._misses = {} if rematch else dict(misses or {})
        #: Every row the ledger remembers withdrawn with no current release,
        #: whatever it was asked under and under ``rematch`` too (U1161).
        self._gone_rows = frozenset(
            str(cid) for cid, (reason, _under) in (misses or {}).items() if str(reason).startswith(NO_RELEASE)
        )
        self._signature = signature or (lambda _row: "")
        self._seen: dict[str, tuple[str, str, str]] = dict(seen or {})
        self._known = {str(cid): str(remote) for cid, remote in (known or {}).items() if remote}
        #: Rows a recorded provider track, or a remembered miss, answered.
        self.known = 0
        self.remembered = 0
        self.fresh: dict[str, tuple[str, str]] = {}
        self.missed: dict[str, tuple[str, tuple[str, ...]]] = {}
        #: Each content row's identity, read once.
        self._identities: dict[str, Identity] = {}
        self._refused = frozenset(str(one) for one in refused if one)
        #: Each refused track asked about, to the catalogue's answer (U1161).
        self._offered: dict[str, bool | None] = {}
        #: Each row found linked to a withdrawn track, to that track, which the
        #: ledger drops with its refused record before any add (U1161).
        self.withdrawn: dict[str, str] = {}
        #: Why the withdrawal checks stopped, ``""`` while every one was asked.
        self.unchecked = ""

    @property
    def seen(self) -> dict[str, tuple[str, str, str]]:
        """Every row's answer so far, ``(account track, ISRC, reason)``, for freezing."""
        return dict(self._seen)

    def _link(self, content_id: str, remote: str, isrc: str) -> None:
        if self._links.get(content_id) != (remote, isrc):
            self.fresh[content_id] = (remote, isrc)

    def match(self, row: Row) -> tuple[str, str]:
        """``(account track, "")`` for a matched row, ``("", reason)`` otherwise."""
        held = self._seen.get(row.content_id)
        if held is None:
            held = self._seen[row.content_id] = self._match(row)
        remote, isrc, reason = held
        if remote:
            self._link(row.content_id, remote, isrc)
        return remote, reason

    def code(self, content_id: str, row: Row | None = None) -> str:
        """The recording code one row is matched by, or ``""`` (U1242).

        The code it was asked under, else ``row``'s own, the database's or its
        file's, else its link's. Asks the provider nothing.
        """
        asked = self._seen.get(content_id, ("", "", ""))[1]
        own = asked or (self._identity(row).isrc if row is not None else "")
        return own or self._links.get(content_id, ("", ""))[1]

    def adopt(self, content_id: str, remote: str, isrc: str = "") -> None:
        """Answer one row as the account track a mirror download fetched it as (U204),
        or as the release the service put in place of its own (U1242), under ``isrc``.

        That row is that very track, so it is linked as it even where the
        provider broke a tie toward another release; called before any plan
        reads the rows, so every plan of the run reads one answer.
        """
        content_id, remote = str(content_id), str(remote)
        isrc = isrc or self._seen.get(content_id, ("", "", ""))[1]
        self._seen[content_id] = (remote, isrc, "")
        self._link(content_id, remote, isrc)

    def under(self, row: Row) -> tuple[str, ...]:
        """What a miss of this row is remembered under; the file's signature only without a code."""
        return (row.isrc, row.title, row.artist, row.path, "" if row.isrc else self._signature(row))

    def _settled(self, row: Row) -> tuple[str, tuple[str, str, str]] | None:
        """How a row is answered with no request, ``(kind, answer)``, or None.

        Reads only.
        """
        if row.content_id in self._seen:
            return "seen", self._seen[row.content_id]
        linked = self._links.get(row.content_id)
        if linked is not None and (not row.isrc or row.isrc == linked[1]):
            return "linked", (linked[0], linked[1], "")
        missed = self._misses.get(row.content_id)
        reason = missed[0] if missed is not None and tuple(missed[1]) == self.under(row) else None
        own = self._known.get(row.content_id)
        # ITS LANDING'S TRACK IS THE ONE WITHDRAWN, so a row changed since, or
        # asked again by --rematch, is asked by its ISRC instead.
        if own and row.content_id not in self._gone_rows:
            return "known", (own, row.isrc, "")
        if reason is not None and TIED not in reason:
            return "remembered", ("", "", reason)
        return None

    def _identity(self, row: Row) -> Identity:
        """What the row is matched by, read once per content row, a file's tag included."""
        held = self._identities.get(row.content_id)
        if held is None:
            held = self._identities[row.content_id] = self._identify(row)
        return held

    def _match(self, row: Row) -> tuple[str, str, str]:
        settled = self._settled(row)
        if settled is not None:
            kind, answer = settled
            if kind in ("linked", "known") and self._gone(answer[0]):
                return self._matched_again(row, answer)
            if kind == "known":
                self.known += 1
            elif kind == "remembered":
                self.remembered += 1
            return answer
        if row.content_id in self._gone_rows:
            # REMEMBERED WITHDRAWN, asked again: the answer is checked playable,
            # and a candidate that could not be read is no withdrawal's word.
            remote, isrc, reason = self._current(row)
            if remote:
                return remote, isrc, RELINKED
            if UNREAD not in reason:
                reason = f"{NO_RELEASE}: {reason}"
            return self._missed(row, self.under(row), reason)
        remote, isrc, reason = self._ask(row)
        if not remote:
            return self._missed(row, self.under(row), reason)
        return remote, isrc, ""

    def _ask(self, row: Row) -> tuple[str, str, str]:
        """The provider's answer for one row by its ISRC, ``(track, ISRC, "")`` or ``("", "", reason)``."""
        said = self._identity(row)
        if not said.isrc:
            return "", "", NO_ISRC
        remote = self._account.match_track(
            identity=row.content_id,
            isrc=said.isrc,
            title=said.title,
            artist=row.artist,
            agree=said.agree,
            album=said.album,
            any_agreeing=True,
        )
        if not remote:
            return "", "", self._account.unmatched_reason(row.content_id) or NO_MATCH
        return str(remote), said.isrc, ""

    def _gone(self, remote: str) -> bool:
        """Whether a track the provider refused before is withdrawn (U1161)."""
        return remote in self._refused and self._offered_now(remote) is False

    def _current(self, row: Row) -> tuple[str, str, str]:
        """A withdrawn row's current release by its ISRC, ``("", "", reason)`` for none (U1161).

        THE ANSWER IS CHECKED PLAYABLE, one read, since the provider's ISRC
        lookup can name the withdrawn track itself.
        """
        remote, isrc, reason = self._ask(row)
        if remote and self._offered_now(remote) is False:
            return "", "", UNPLAYABLE
        return remote, isrc, reason or NO_MATCH

    def _offered_now(self, remote: str) -> bool | None:
        """Whether the catalogue still offers a track, asked once per run; None untold or unread."""
        if remote not in self._offered:
            answer: Any = None
            if not self.unchecked:
                try:
                    answer = self._account.track_offered(remote)
                except CratekitError as exc:
                    self.unchecked = exc.cause.message or exc.cause.reason
            self._offered[remote] = answer if isinstance(answer, bool) else None
        return self._offered[remote]

    def _matched_again(self, row: Row, was: tuple[str, str, str]) -> tuple[str, str, str]:
        """A row whose track was withdrawn, matched to its current release or missed (U1161).

        A candidate that could not be read says nothing, so the row keeps its
        answer and the ledger is left as it was, to be asked on the next run.
        """
        remote, isrc, reason = self._current(row)
        if UNREAD in reason:
            return was
        self.withdrawn[row.content_id] = was[0]
        if remote:
            return remote, isrc, RELINKED
        return self._missed(row, self.under(row), f"{NO_RELEASE}: {reason}")

    def _missed(self, row: Row, under: tuple[str, ...], reason: str) -> tuple[str, str, str]:
        if UNREAD not in reason:
            self.missed[row.content_id] = (reason, under)
        return "", "", reason

    def links_of(self, rows: Sequence[Row]) -> dict[str, tuple[str, str]]:
        """The fresh links among these rows, what one folder's apply records."""
        return {row.content_id: self.fresh[row.content_id] for row in rows if row.content_id in self.fresh}

    def withdrawn_of(self, rows: Sequence[Row]) -> dict[str, str]:
        """The rows among these found linked to a withdrawn track, to it (U1161)."""
        return {row.content_id: self.withdrawn[row.content_id] for row in rows if row.content_id in self.withdrawn}


@dataclass(frozen=True, slots=True)
class PlaylistPlan:
    """What a refresh does to one mirrored playlist."""

    name: str
    action: str
    remote_id: str = ""
    move: bool = False
    add: tuple[str, ...] = ()
    remove: tuple[str, ...] = ()
    #: How many account tracks the rekordbox playlist matched.
    tracks: int = 0
    #: Each library row left out, named, with why.
    unmatched: tuple[str, ...] = ()
    #: Each track to take off, named, which the gate shows.
    removed_names: tuple[str, ...] = ()
    #: Matched tracks the provider refused before, not asked again.
    refused: int = 0
    #: Rows whose track was withdrawn, matched again to a current release, and
    #: those with none, named under ``unmatched`` (U1161).
    relinked: int = 0
    withdrawn: int = 0
    why: str = ""
    #: What the snapshot is taken from (U201): the tracks held when planned,
    #: the snapshot then, the caller's hold, and whether the listing was short.
    held: frozenset[str] = frozenset()
    agreed: frozenset[str] | None = None
    #: Tracks the mirror asked for before and never agreed there (R-2986, R-2992).
    unconfirmed: frozenset[str] = frozenset()
    hold: Hold = field(default_factory=Hold)
    short: bool = False
    #: Tracks held on the account rather than taken off or added back (U201).
    kept: int = 0
    #: The title the account carries, retitled to ``name`` (U1160), or ``""``.
    renamed_from: str = ""
    #: The rekordbox playlist it mirrors, recorded with a playlist made (U1160).
    node_id: str = ""

    def unlisted(self, settled: frozenset[str] = frozenset()) -> frozenset[str]:
        """Tracks a short listing says nothing of, whose word is kept: agreed or unconfirmed, not listed.

        ``settled`` is what this apply took off or put on, so nothing of it is in doubt.
        """
        if not self.short:
            return frozenset()
        return (frozenset(self.agreed or ()) | self.unconfirmed) - self.held - settled

    @property
    def writes(self) -> bool:
        if self.action in (LEFT, UNREADABLE):
            return False
        return (
            self.action == CREATE or self.move or bool(self.add) or bool(self.remove)
            or bool(self.renamed_from)
        )

    def item(self) -> dict[str, Any]:
        shown: dict[str, Any] = {
            "playlist": self.name,
            "action": self.action,
            "tracks": self.tracks,
            "add": len(self.add),
            "remove": len(self.remove),
        }
        optional = (
            ("remote_id", self.remote_id),
            ("renamed from", self.renamed_from),
            ("move", self.move),
            ("removed", list(self.removed_names)),
            ("unmatched", list(self.unmatched)),
            ("withdrawn, matched again", self.relinked),
            ("withdrawn, unmatched", self.withdrawn),
            ("refused before", self.refused),
            ("held as the account has them", self.kept),
            ("short", self.short),
            ("why", self.why),
        )
        return shown | {key: value for key, value in optional if value}


@dataclass(frozen=True, slots=True)
class FolderPlan:
    """Everything one folder's gate line is asked over."""

    name: str
    folder_action: str
    folder_id: str = ""
    stale_folder: str = ""
    playlists: tuple[PlaylistPlan, ...] = ()
    #: Mirrored playlists the folder no longer declares, and each node it does
    #: not mirror (U214), named and left.
    left: tuple[str, ...] = ()
    #: The links this folder's rows used that the ledger does not hold yet.
    links: Mapping[str, tuple[str, str]] = field(default_factory=dict)
    #: The rows found linked to a withdrawn track, to it (U1161), whose link
    #: and refused record the apply drops before any add.
    withdrawn: Mapping[str, str] = field(default_factory=dict)
    #: Mirrored playlists to remove, ``(title, remote id)`` (U150).
    retire: tuple[tuple[str, str], ...] = ()
    #: Each mirrored playlist whose batch left and which may hold an edit no
    #: organize took, named with why, never retired (R-2917); in ``left`` too.
    untaken: tuple[str, ...] = ()
    #: The name the account folder carries, retitled to ``name`` (U1160), or ``""``.
    renamed_from: str = ""
    #: The rekordbox folder it mirrors, recorded with a folder made (U1160).
    node_id: str = ""
    #: The folder's tie to its ledger record (U1160), recorded first by the apply.
    tie: Any = None

    @property
    def writes(self) -> bool:
        return (
            self.folder_action in (CREATE, ADOPT)
            or bool(self.renamed_from)
            or any(one.writes for one in self.playlists)
            or bool(self.retire)
        )

    def renaming(self) -> tuple[PlaylistPlan, ...]:
        """Every playlist this apply retitles (U1160)."""
        return tuple(one for one in self.playlists if one.action == REUSE and one.renamed_from)

    def counts(self) -> dict[str, int]:
        steps = self.playlists
        return {
            "create folder": int(self.folder_action == CREATE),
            "create playlist": sum(1 for one in steps if one.action == CREATE),
            "add": sum(len(one.add) for one in steps),
            "remove": sum(len(one.remove) for one in steps),
            "unmatched": sum(len(one.unmatched) for one in steps),
            "left": len(self.left) + sum(1 for one in steps if one.action in (LEFT, UNREADABLE)),
            "remove playlist": len(self.retire),
            "rename": int(bool(self.renamed_from)) + len(self.renaming()),
        }

    def identity(self) -> dict[str, Any]:
        """What the digest is taken over: every write, the titles among them."""
        return {
            "kind": "account-mirror",
            # A RENAME IS DIGESTED ONLY WHERE THERE IS ONE (U1160), so a plan
            # with none keeps the digest it had.
            "folder": [self.name, self.folder_action, self.folder_id, self.stale_folder]
            + ([self.renamed_from] if self.renamed_from else []),
            "playlists": [
                [one.name, one.action, one.remote_id, one.move, list(one.add), list(one.remove)]
                + ([one.renamed_from] if one.renamed_from else [])
                for one in self.playlists
            ],
            "retire": [list(one) for one in self.retire],
        }

    def items(self) -> list[dict[str, Any]]:
        head = {"folder": self.name, "action": self.folder_action} | (
            {"renamed from": self.renamed_from} if self.renamed_from else {}
        )
        why = f"what it mirrors left {self.name}, so the product removes the playlist it made"
        return [
            head | ({"folder_id": self.folder_id} if self.folder_id else {}),
            *(one.item() for one in self.playlists),
            *({"playlist": line, "action": LEFT} for line in self.left),
            *(
                {"playlist": name, "action": RETIRE, "remote_id": remote_id, "why": why}
                for name, remote_id in self.retire
            ),
        ]


def ambiguous(name: str, found: Sequence[str]) -> CratekitError:
    """Two root folders of a mirror's name: that folder refused by name, nothing written."""
    return refuse(
        AMBIGUOUS_REASON,
        f"the account holds {len(found)} root folders named {name!r}, so which one is the mirror "
        f"is not something its name decides, and nothing was planned for it",
        steps=(
            "rename or merge the extra folders on the account so one carries the "
            "name, then run organize again",
        ),
        scope=Scope.SOURCE,
        origin=_ORIGIN,
        detail={"folders": list(found), "name": name},
    )


@dataclass(frozen=True, slots=True)
class _Wanted:
    """What a rekordbox playlist's rows matched: the tracks in order, each row left out, and the withdrawn counts."""

    tracks: tuple[str, ...]
    unmatched: tuple[str, ...]
    relinked: int = 0
    withdrawn: int = 0


def _wanted(source: Source, matcher: Matcher) -> _Wanted:
    """The account tracks a rekordbox playlist matched, in its order, and each row left out."""
    wanted: list[str] = []
    unmatched: list[str] = []
    relinked = withdrawn = 0
    for row in source.rows:
        remote, reason = matcher.match(row)
        if remote:
            wanted.append(remote)
            relinked += reason == RELINKED
        else:
            unmatched.append(f"{row.artist} - {row.title}: {reason}")
            withdrawn += reason.startswith(NO_RELEASE)
    return _Wanted(tuple(dict.fromkeys(wanted)), tuple(unmatched), relinked, withdrawn)


def _renamed_onto(name: str, was: str, others: Sequence[str]) -> CratekitError:
    """A rename in rekordbox onto a root folder name the account already holds (U1160)."""
    return refuse(
        AMBIGUOUS_REASON,
        f"the rekordbox folder mirrored as {was!r} on the account is now named {name!r}, and "
        f"the account already holds {len(others)} other root folder(s) of that name, so the "
        f"mirror is not renamed onto it, and nothing was planned for it",
        steps=("rename or merge the other folder on the account, then run organize again",),
        scope=Scope.SOURCE,
        origin=_ORIGIN,
        detail={"folders": list(others), "name": name, "was": was},
    )


def _held_elsewhere(name: str, held: Sequence[str]) -> CratekitError:
    """A root folder of this name that another mirror's record holds (U1160)."""
    return refuse(
        AMBIGUOUS_REASON,
        f"the account's root folder(s) named {name!r} ({', '.join(held)}) are recorded as another "
        f"mirror's, one whose rename in rekordbox has not landed on the account, so this folder "
        f"is not mirrored into it, and nothing was planned for it",
        steps=("run organize again once the other mirror's rename lands",),
        scope=Scope.SOURCE,
        origin=_ORIGIN,
        detail={"folders": list(held), "name": name},
    )


def _reused(
    source: Source,
    mine: ledger.MirrorPlaylist,
    listing: PlaylistListing,
    placed: bool,
    hold: Hold,
    matcher: Matcher,
) -> PlaylistPlan:
    """A recorded playlist's step: what to add and take off, a hold's tracks left as they are."""
    names = listing.names
    matched = _wanted(source, matcher)
    wanted, unmatched = matched.tracks, matched.unmatched
    on = set(names)
    keep = set(wanted)
    remove = tuple(one for one in names if one not in keep and one not in hold.keep)
    return PlaylistPlan(
        name=source.name,
        action=REUSE,
        remote_id=mine.remote_id,
        move=not placed,
        add=tuple(
            one for one in wanted if one not in on and one not in mine.refused and one not in hold.skip
        ),
        remove=remove,
        tracks=len(wanted),
        unmatched=unmatched,
        removed_names=tuple(f"{names[one][0]} - {names[one][1]} ({one})" for one in remove),
        refused=sum(1 for one in wanted if one in mine.refused and one not in on),
        relinked=matched.relinked,
        withdrawn=matched.withdrawn,
        held=frozenset(on),
        agreed=mine.agreed,
        unconfirmed=frozenset(mine.unconfirmed),
        hold=hold,
        short=listing.short,
        kept=len(
            [one for one in names if one not in keep and one in hold.keep]
            + [one for one in wanted if one not in on and one in hold.skip]
        ),
        # A RENAME IN REKORDBOX THE ACCOUNT HAS NOT READ BACK (U1160).
        renamed_from=mine.account_title if mine.account_title != source.name else "",
        node_id=source.node_id,
    )


def served_stale(listing: PlaylistListing) -> str:
    """Why a mirrored playlist whose listing is from before a recent change is left (R-2939)."""
    return (
        f"served stale: it declares {listing.declared} track(s) and served {listing.listed}, and "
        f"a read from further on does not agree with them, so they are from before a recent "
        f"change and it is left as it is; wait a few minutes, then run crate organize again"
    )


def departed(folder: Folder, recorded: ledger.MirrorFolder | None) -> tuple[tuple[str, Any], ...]:
    """Each recorded playlist whose batch left a retiring folder, ``(title, record)`` (U150)."""
    if recorded is None or not folder.retire:
        return ()
    there = {source.name for source in folder.playlists} | folder.present
    return tuple((name, entry) for name, entry in sorted(recorded.playlists.items()) if name not in there)


def untaken(entry: ledger.MirrorPlaylist, listing: PlaylistListing) -> str:
    """Why a playlist whose batch left may hold an edit no organize took, ``""`` for none (R-2917).

    Told by its snapshot, as the edit rule tells an edit. A track the provider counts
    and does not list explains one the snapshot holds and the listing lacks, no more.
    """
    if entry.agreed is None:
        return "no snapshot says what the mirror last agreed on it, so an edit on it cannot be told"
    said: list[str] = []
    # AN ADD OF THE MIRROR'S OWN LEFT UNCONFIRMED IS NOBODY'S EDIT (R-2986), nor is a
    # removal of its own nobody answered for (R-3004), which explains no track unlisted.
    agreed = agreed_with(
        entry.agreed, entry.unconfirmed, listing.names, listing.added, removing=entry.removing
    ) or frozenset()
    put = [f"{artist} - {title}" for one, (artist, title) in listing.names.items() if one not in agreed]
    if put:
        said.append(f"{len(put)} track(s) were put in it on the account ({'; '.join(put)})")
    lacking = len(agreed - set(listing.names))
    unlisted = None if listing.declared is None else max(0, listing.declared - listing.listed)
    if unlisted is None or unlisted > lacking:
        said.append("the account does not list every track it holds")
    elif lacking > unlisted:
        said.append(f"{lacking - unlisted} track(s) were taken off it on the account")
    return " and ".join(said)


def left_behind(
    name: str, folder: str, entry: ledger.MirrorPlaylist, read: Callable[[str], PlaylistListing]
) -> str:
    """The line naming a playlist whose batch left and that is not to be removed, else ``""`` (R-2917).

    One the provider ANSWERED it does not have was removed on the account, so its record
    goes as before. Any other that cannot be read may hold an edit, and is left.
    """
    try:
        listing = read(entry.remote_id)
    except CratekitError as exc:
        if exc.cause.detail.get("problem") == ABSENT:
            return ""
        why = f"it could not be read, so whether it holds an edit is not known ({exc.cause.message})"
    else:
        if listing.stale:
            # R-2939. The tracks put on since are not in it, so it proves no edit absent.
            return f"{name} ({entry.remote_id}): {served_stale(listing)}"
        why = untaken(entry, listing)
    if not why:
        return ""
    return (
        f"{name} ({entry.remote_id}): {folder} holds no batch of its name any more and {why}; no "
        f"organize takes an edit from it now, so it is left on the account as it is. Make the change "
        f"in rekordbox if you want it and the batch does not hold it, then delete this playlist on "
        f"the account"
    )


def plan(
    folder: Folder,
    account: RemoteAccount,
    *,
    recorded: ledger.MirrorFolder | None,
    root: Mapping[str, str],
    matcher: Matcher,
    holds: Mapping[str, Hold] | None = None,
    listings: Mapping[str, PlaylistListing] | None = None,
    unread: Collection[str] = (),
    tie: Any = None,
    held: frozenset[str] = frozenset(),
) -> FolderPlan:
    """Decide one mirrored folder and every playlist in it. Reads only.

    ``root`` is the account's root folders, identifier to name, read once for
    every folder; two of the name raise :func:`ambiguous`. ``holds`` is each
    playlist's hold by title (U201), ``listings`` each recorded playlist's
    listing already read, by remote identifier, and ``unread`` those whose edits
    could not be read, never written this run (R-2939). ``recorded`` is keyed by
    rekordbox's names (U1160), and a name the account still carries is renamed;
    ``tie`` is what the apply records first; ``held`` every root folder another
    record holds, which is never adopted by its name.
    """
    holds = holds or {}
    listings = listings or {}
    stale = renamed = ""
    held_id = recorded.folder_id if recorded is not None else ""
    if held_id and held_id in root:
        folder_action, folder_id = REUSE, held_id
        carried = recorded.account_name if recorded is not None else ""
        if carried and carried != folder.name:
            others = sorted(fid for fid, name in root.items() if name == folder.name and fid != held_id)
            if others:
                raise _renamed_onto(folder.name, carried, others)
            renamed = carried
    else:
        stale = held_id
        named = sorted(fid for fid, name in root.items() if name == folder.name)
        # ANOTHER MIRROR'S FOLDER IS NEVER ADOPTED (U1160): one whose rename has
        # not landed still carries this name on the account.
        theirs = [fid for fid in named if fid in held]
        if theirs:
            raise _held_elsewhere(folder.name, theirs)
        if len(named) > 1:
            raise ambiguous(folder.name, named)
        folder_action, folder_id = (ADOPT, named[0]) if named else (CREATE, "")
    # A RETIRING FOLDER IS MADE ONLY TO HOLD SOMETHING (U150).
    if folder_action == CREATE and folder.retire and not folder.playlists:
        folder_action = UNMADE
    inside = account.folder_playlists(folder_id) if folder_id else {}
    made = dict(recorded.playlists) if recorded is not None else {}
    #: Every playlist the ledger records here, never a person's whatever it is titled (U1160).
    ours = frozenset(one.remote_id for one in made.values())

    steps: list[PlaylistPlan] = []
    for source in folder.playlists:
        mine = made.get(source.name)
        if mine is not None:
            placed = mine.remote_id in inside
            # ONE READ PER PLAYLIST, names and all, which the gate shows a
            # removal by and the adapter keeps for the add that follows.
            try:
                listing = listings.get(mine.remote_id)
                if listing is None:
                    listing = account.playlist_listing(mine.remote_id)
            except CratekitError as exc:
                if placed or exc.cause.reason != "unavailable-transient":
                    raise
                why = (
                    "the playlist recorded for it is not in the folder and could not be read, so "
                    "it may have been deleted on the account; nothing is made in its place"
                )
                steps.append(PlaylistPlan(source.name, UNREADABLE, mine.remote_id, why=why))
                continue
            if mine.remote_id in unread:
                # R-2939. ITS EDITS WERE NOT READ THIS RUN, so a track put on it
                # would be taken off again as one rekordbox does not hold.
                why = (
                    "it could not be read when the account's edits were, so it is left as "
                    "it is and the next run reads it"
                )
                steps.append(PlaylistPlan(source.name, UNREADABLE, mine.remote_id, why=why))
                continue
            if listing.stale:
                # R-2939. Written from it, a track already there is added again
                # and one put on since is never seen.
                steps.append(
                    PlaylistPlan(source.name, UNREADABLE, mine.remote_id, why=served_stale(listing))
                )
                continue
            hold = holds.get(source.name, Hold())
            steps.append(_reused(source, mine, listing, placed, hold, matcher))
            continue
        # A PERSON'S PLAYLIST IS DECIDED BEFORE ANY ROW IS MATCHED, since a
        # match would be a request for nothing.
        theirs = sorted(pid for pid, name in inside.items() if name == source.name and pid not in ours)
        if theirs:
            why = (
                f"the folder holds {len(theirs)} playlist(s) of this title the product did not "
                f"make, so a person's playlist is left as it is and nothing is made beside it; "
                f"rename it on the account to let the mirror make its own"
            )
            steps.append(PlaylistPlan(source.name, LEFT, theirs[0], why=why))
            continue
        matched = _wanted(source, matcher)
        steps.append(
            PlaylistPlan(
                source.name, CREATE, move=True, add=matched.tracks, tracks=len(matched.tracks),
                unmatched=matched.unmatched, node_id=source.node_id, relinked=matched.relinked,
                withdrawn=matched.withdrawn,
            )
        )
    declared = {source.name for source in folder.playlists}
    rows = [row for source in folder.playlists for row in source.rows]
    left = [f"{label}: not mirrored, {reason}" for label, reason in folder.unmirrored]
    retire: list[tuple[str, str]] = []
    behind: list[str] = []
    for name, entry in sorted(made.items()):
        if name in declared:
            continue
        if not folder.retire:
            left.append(
                f"{name} ({entry.remote_id}): the folder no longer declares it, so it is "
                f"left on the account as it is"
            )
        elif name in folder.present:
            # STILL THERE, ONLY NOT RECOGNISED: absence is no evidence it left.
            left.append(
                f"{name} ({entry.remote_id}): still in {folder.name} in rekordbox but no "
                f"longer read as one to mirror, so it is left on the account as it is"
            )
        elif line := left_behind(
            name, folder.name, entry,
            # ONE NOT READ YET, or whose read failed, is asked about as the mirror asks (R-3008).
            lambda one, entry=entry: listings.get(one)
            or account.playlist_listing(one, removes=lambda _listed: entry.agreed is not None),
        ):
            # AN EDIT IS NEVER REMOVED WITH THE PLAYLIST THAT HOLDS IT (R-2917).
            behind.append(line)
            left.append(line)
        else:
            retire.append((name, entry.remote_id))
    return FolderPlan(
        name=folder.name,
        folder_action=folder_action,
        folder_id=folder_id,
        stale_folder=stale,
        playlists=tuple(steps),
        left=tuple(left),
        links=matcher.links_of(rows),
        withdrawn=matcher.withdrawn_of(rows),
        retire=tuple(retire),
        untaken=tuple(behind),
        renamed_from=renamed,
        node_id=folder.node_id,
        tie=tie,
    )


def settled(planned: FolderPlan) -> dict[str, tuple[str, frozenset[str], frozenset[str]]]:
    """The snapshot of each playlist with nothing to write, by title, taken at the plan (U201)."""
    return {
        one.name: (one.remote_id, one.held, one.hold.tracks | one.unlisted())
        for one in planned.playlists
        if one.action == REUSE and not one.writes and one.remote_id
    }


@dataclass
class Applied(folders.Applied):
    """What an apply wrote, for the report and for a failure part way."""

    removed: dict[str, int] = field(default_factory=dict)
    #: Playlists a removal was refused on, each with the refusal's words.
    kept: list[tuple[str, str]] = field(default_factory=list)
    #: Mirrored playlists removed from the account (U150).
    retired: list[str] = field(default_factory=list)
    #: Each folder and playlist retitled, ``(name it carried, name now)`` (U1160).
    renamed: list[tuple[str, str]] = field(default_factory=list)

    def totals(self) -> dict[str, Any]:
        return {
            "folder_id": self.folder_id,
            "folder_created": self.folder_created,
            "created": list(self.created),
            "moved": list(self.moved),
            "added": sum(self.added.values()),
            "refused": sum(self.refused.values()),
            "unconfirmed": sum(self.unconfirmed.values()),
            "removed": sum(self.removed.values()),
            "kept": [f"{name}: {why}" for name, why in self.kept],
            "retired": list(self.retired),
            "renamed": [list(one) for one in self.renamed],
        }


def _kept(exc: CratekitError, name: str, done: Applied) -> None:
    """A removal refused with nothing sent is kept and named; any other refusal is raised."""
    if exc.cause.reason != "outbound-remove-refused" or exc.cause.scope != Scope.SOURCE:
        raise exc
    done.kept.append((name, exc.cause.message))


def _retitle(
    cfg: config.Config, account: RemoteAccount, planned: FolderPlan, folder_id: str, done: Applied
) -> frozenset[str]:
    """Retitle each renamed playlist, read the folder back once, then drop the titles carried (U1160).

    Before any add, so a stop part way leaves every title the account may still
    carry recorded, and the next plan renames again. A playlist out of its
    folder is put back first, so the one reading sees it. A title read back
    otherwise is raised, the titles carried kept. Returns the titles put back.
    """
    renaming = planned.renaming()
    if not renaming:
        return frozenset()
    placed: set[str] = set()
    for step in renaming:
        if step.move:
            account.move_to_folder(step.remote_id, folder_id)
            done.moved.append(step.name)
            placed.add(step.name)
        account.rename_playlist(step.remote_id, step.name)
    read = account.folder_playlists(folder_id)
    differ = sorted(step.name for step in renaming if read.get(step.remote_id) != step.name)
    if differ:
        raise refuse(
            "outbound-remove-refused",
            f"the folder {planned.name!r} does not read back the new title(s) "
            f"{', '.join(map(repr, differ))} after the rename, so each keeps the title the "
            f"account carried in the ledger and the next run renames it again",
            steps=("run organize again, or check the titles by hand in the provider's own player",),
            scope=Scope.RUN, origin=_ORIGIN,
            detail={"folder_id": folder_id, "titles": differ, "problem": "read-back-differs"},
        )
    ledger.renamed_mirror(cfg, planned.name, playlists={step.name: step.remote_id for step in renaming})
    done.renamed.extend((step.renamed_from, step.name) for step in renaming)
    return frozenset(placed)


def apply(
    cfg: config.Config,
    account: RemoteAccount,
    planned: FolderPlan,
    done: Applied,
    *,
    links: Mapping[str, tuple[str, str]] | None = None,
    withdrawn: Mapping[str, str] | None = None,
) -> Applied:
    """Carry out one folder's plan, recording each write as it lands, into ``done``.

    ``done`` is the caller's, so a raise part way leaves in it what was
    written. ``links`` are the rows to record as matched, the folder's own by
    default; a caller planning several folders hands each every one its run
    matched. A removal refused with nothing sent (``outbound-remove-refused``
    at source scope) is kept and named, since the adds landed; any other
    refusal, a read back that differs above all, is raised. ``withdrawn``, the
    folder's own by default, is dropped from the ledger first (U1161), so a
    relink is recorded over it and a stop part way keeps both.
    """
    ledger.record_mirror_withdrawn(cfg, planned.withdrawn if withdrawn is None else withdrawn)
    ledger.record_mirror_links(cfg, planned.links if links is None else links)
    # THE TIE FIRST (U1160): the record keyed by rekordbox's names, with its
    # node ids, before any write reads it by them.
    if planned.tie is not None:
        planned.tie.record_in(cfg)
    if planned.folder_action == UNMADE:
        folder_id, created = "", False
    else:
        folder_id, created = ledger.reserve_mirror_folder(
            cfg,
            planned.name,
            lambda: account.create_folder(planned.name),
            adopt=planned.folder_id if planned.folder_action == ADOPT else "",
            stale=planned.stale_folder,
            node_id=planned.node_id,
        )
    done.folder_id, done.folder_created = folder_id, created
    if planned.renamed_from and folder_id:
        # READ BACK BY THE ACCOUNT ITSELF, and only then is the name it carried dropped.
        account.rename_folder(folder_id, planned.name)
        ledger.renamed_mirror(cfg, planned.name, folder_id=folder_id)
        done.renamed.append((planned.renamed_from, planned.name))
    placed = _retitle(cfg, account, planned, folder_id, done)
    remote_of: dict[str, str] = {}
    added_to: dict[str, set[str]] = {}
    for step in planned.playlists:
        if step.action in (LEFT, UNREADABLE):
            continue
        remote_id, made = ledger.reserve_mirror_playlist(
            cfg, planned.name, step.name, lambda step=step: account.create_playlist(step.name),
            node_id=step.node_id,
        )
        remote_of[step.name] = remote_id
        if made:
            done.created.append(step.name)
        if made or (step.move and step.name not in placed):
            account.move_to_folder(remote_id, folder_id)
            done.moved.append(step.name)

        def keep(came: adds.Added, name: str = step.name) -> None:
            added_to.setdefault(name, set()).update(came.landed)
            ledger.record_mirror_refused(cfg, planned.name, name, came.refused)
            adds.tally(done, name, came)

        for start in range(0, len(step.add), CHUNK):
            chunk = step.add[start : start + CHUNK]
            # ASKED FOR BEFORE IT IS SENT (R-2992), each by its own time, so an add that
            # landed before its call or a later write raised is still the mirror's own.
            ledger.record_mirror_unconfirmed(cfg, planned.name, step.name, chunk)
            adds.add(account, remote_id, chunk, keep)
    landed: dict[str, set[str]] = {}
    for step in planned.playlists:
        if not step.remove or step.name not in remote_of:
            continue
        # NAMED BEFORE IT IS SENT (R-3004), so a removal that landed before its own call
        # raised is still the mirror's own.
        ledger.record_mirror_removing(cfg, planned.name, step.name, step.remove)
        try:
            gone = account.remove_tracks(remote_of[step.name], step.remove)
        except CratekitError as exc:
            _kept(exc, step.name, done)
            ledger.settle_mirror_removal(cfg, planned.name, step.name, step.remove, ())
            continue
        done.removed[step.name] = len(gone)
        landed[step.name] = {str(one) for one in gone}
        ledger.settle_mirror_removal(cfg, planned.name, step.name, step.remove, gone)
    # THE SNAPSHOT, ONCE EVERY WRITE OF THE FOLDER LANDED (U201): what each
    # playlist held, less what came off, with what went on.
    snapshot = {}
    for step in planned.playlists:
        if step.name in remote_of:
            gone = frozenset(landed.get(step.name, set()))
            put = frozenset(added_to.get(step.name, set()))
            after = (step.held - gone) | put
            snapshot[step.name] = (
                remote_of[step.name],
                frozenset(after),
                step.hold.tracks | step.unlisted(gone | put),
            )
    ledger.record_mirror_agreed(cfg, planned.name, snapshot)
    # A RETIRED PLAYLIST GOES LAST, AND ITS RECORD AFTER IT (U150), so a ledger
    # write that fails leaves a record the next plan retires again, never a
    # playlist no record vouches for.
    for name, remote_id in planned.retire:
        try:
            account.remove_playlist(remote_id)
        except CratekitError as exc:
            _kept(exc, name, done)
            continue
        ledger.forget_mirror_playlist(cfg, planned.name, name, remote_id)
        done.retired.append(name)
    return done


__all__ = [
    "ADOPT", "AMBIGUOUS_REASON", "Applied", "CHUNK", "CREATE", "Counted", "Folder",
    "FolderPlan", "Identity", "LEFT", "Matcher", "NO_ISRC", "NO_MATCH", "NO_RELEASE", "PlaylistPlan",
    "RELINKED", "RENAME", "RETIRE", "REUSE", "Row", "Source", "UNMADE", "UNREAD", "UNREADABLE", "WIP", "WITHDRAWN", "ambiguous", "apply",
    "departed", "left_behind", "plan", "settled", "title", "untaken",
]
