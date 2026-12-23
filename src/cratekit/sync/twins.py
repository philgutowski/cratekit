"""Custom playlist twins: the permanent rekordbox copy of a downloaded custom playlist (U149).

A taken custom playlist is filed into the account's ``<year>`` folder while
its INBOX copy rotates into INBOX's Archive. The TWIN is the copy filed beside it: one plain
playlist named as the account playlist less any old prefix, in the top level
folder ``Custom Playlists <year>``, holding the library's rows in the account's
order, and paired so ``crate sync pair`` keeps the two one list.

Two makers share the folder, name and refusals from here: ``crate sync twins``
backfills once, and a native landing writes the twin in its own commit.

The folder is not a tree, so no registry records it and the pair rule lets a
twin pair. It is found by name at the top level and made once when absent;
two live folders of one year's name leave that year's twins unplanned.

A name the folder already holds is refused, never counted: it may be a twin
an interrupted run could not pair, and a second beside it would be a copy
nobody pairs. ``crate sync pair`` pairs that one by hand.

**A TWIN'S HOME (U1133).** An account playlist directly in an account root
folder named as one live rekordbox top level folder (:func:`home_of`, the
keep folders' match) has its twin there, ``TOOLBOX / Warm Up Grooves``.
A Cratekit tree, a twins' folder, another app's folder, a keep folder, a
root name held twice and a root playlist are never a home, each said; an
account year folder or a name rekordbox's root does not hold is the year
folder, as before.

NOTHING IS RENAMED OR REMOVED, in rekordbox or on the account. The one change
is :class:`Move` (U1133): ``crate sync twins`` moves a twin already in
``Custom Playlists <year>`` to its home once its account folder has one,
keeping its row, its pair, its rows and their order, on the rehearsal rule.

Layer: modules.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from cratekit.acquire import match
from cratekit.cli.output import digest_of
from cratekit.core import config, convergence, rb_writer, session, tree_registry
from cratekit.core.cause import CratekitError, refuse
from cratekit.sync.playlists import PER_PLAYLIST_REASONS, is_taken, untaken_name
from cratekit.write import playlist_pair, trees

#: The folder's name before its year, decided on 2026-10-15.
FOLDER_PREFIX = "Custom Playlists"

#: The backfill's session workflow and commit key, since the folder is no registered tree.
WORKFLOW = "custom-playlist-twins"
RECORD_KEY = "custom-playlist-twins"

#: An account root folder titled with a year, where filing puts a marked playlist (U116).
YEAR = re.compile(r"[0-9]{4}")

#: What becomes of one planned twin.
CREATE = "create"
LEFT = "left"

#: Why a track of the account playlist is not in its twin.
NOT_OWNED = "the library holds no row for it"
AMBIGUOUS = "more than one library row carries it, so none was chosen"
#: Follows the reader's complaint about a track it would not read (U213).
UNREAD_NOT_FOUND = "and no recorded link or ISRC finds its row"
#: U1206. Why a twin that would hold nothing is left, before its first misses.
EMPTY = "its twin would hold no track"
#: How many of those misses the reason names, each being an item of the plan too.
EMPTY_NAMED = 3

_ORIGIN = ("sync", "twins")


def folder_name(year: str | int) -> str:
    """The twin folder for one year, ``Custom Playlists 2026``."""
    return f"{FOLDER_PREFIX} {year}"


def twin_name(account_name: str) -> str:
    """The twin's name: the account playlist's, less the old ``DOWNLOADED `` prefix."""
    return untaken_name(account_name)


# ---------------------------------------------------------------------------
# The folder, read in rekordbox
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Folder:
    """One year's twin folder as a plan found it."""

    year: str
    name: str
    #: The live folder's row, or empty when the write makes it.
    folder_id: str = ""
    #: Every live node name directly inside it, which a twin may not take.
    held: frozenset[str] = frozenset()
    #: Set when the year cannot be placed, and then none of its twins is made.
    why: str = ""
    #: U1133. The account folder this rekordbox folder is the home of, empty
    #: for the year's own.
    account_folder: str = ""

    def identity(self) -> dict[str, Any]:
        shown = {"year": self.year, "name": self.name, "folder_id": self.folder_id, "why": self.why}
        # ONLY WHEN SET, so a year folder digests as it did before U1133.
        if self.account_folder:
            shown["account_folder"] = self.account_folder
        return shown

    @property
    def key(self) -> str:
        """One folder of a plan: its row, or the year folder a write will make."""
        return self.folder_id or f"new:{self.name}"


def _live_top_folders(db: Any, name: str) -> tuple[str, ...]:
    from sqlalchemy import bindparam, text

    statement = text(
        f"SELECT ID FROM {rb_writer.PLAYLIST_TABLE} WHERE Name = :name AND Attribute = 1 "
        f"AND COALESCE(ParentID, '') IN :roots "
        f"AND COALESCE({rb_writer.SOFT_DELETE_COLUMN}, 0) = 0 ORDER BY ID"
    ).bindparams(bindparam("roots", expanding=True))
    return tuple(
        str(row[0])
        for row in db.session.execute(
            statement, {"name": name, "roots": list(rb_writer.ROOT_PARENT_SENTINELS)}
        ).fetchall()
    )


def _live_children(db: Any, folder_id: str) -> frozenset[str]:
    from sqlalchemy import text

    return frozenset(
        str(row[0] or "")
        for row in db.session.execute(
            text(
                f"SELECT Name FROM {rb_writer.PLAYLIST_TABLE} WHERE ParentID = :parent "
                f"AND COALESCE({rb_writer.SOFT_DELETE_COLUMN}, 0) = 0"
            ),
            {"parent": str(folder_id)},
        ).fetchall()
    )


def find_folder(db: Any, year: str | int) -> Folder:
    """One year's twin folder: the one live at the top level, none, or too many to choose."""
    year = str(year)
    name = folder_name(year)
    found = _live_top_folders(db, name)
    if len(found) > 1:
        return Folder(
            year=year,
            name=name,
            why=(
                f"rekordbox holds {len(found)} top level folders named {name!r}, so "
                f"which one is the year's is not something its name decides"
            ),
        )
    if found:
        return Folder(year=year, name=name, folder_id=found[0], held=_live_children(db, found[0]))
    return Folder(year=year, name=name)


# ---------------------------------------------------------------------------
# U1133: a twin's home, the rekordbox folder its account folder names
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Shut:
    """The rekordbox top level folders that are never a twin's home (U1133)."""

    #: Cratekit's tree roots, by row (``pair_model.generated_tops``).
    roots: frozenset[str] = frozenset()
    #: The top level names the taxonomy declares.
    names: frozenset[str] = frozenset()
    #: ``library.keep_folders``, matched as the keep folders are.
    keep: tuple[str, ...] = ()


def shut_for(cfg: config.Config, declared: Any, registry: Any) -> Shut:
    """The tops a twin never lands in, read from the taxonomy, the registry and the keep folders."""
    from cratekit.sync import pair_model

    roots, names = pair_model.generated_tops(declared, registry)
    return Shut(roots=roots, names=names, keep=tuple(cfg.library.keep_folders or ()))


@dataclass(frozen=True, slots=True)
class Places:
    """The account root folder that lists each account playlist directly, read once (U1133).

    ``by_account`` maps a playlist to its folder's title; ``twice`` one that
    two folders of different titles list, to both; ``unread`` says why the
    account could not be read, and then nothing is placed.
    """

    by_account: Mapping[str, str] = field(default_factory=dict)
    twice: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    unread: str = ""


def places(remote: Any, keys: Iterable[str], wanted: Iterable[str]) -> Places:
    """Where the account files each ``wanted`` playlist, read only from a root folder that could be a home.

    ``keys`` is ``removed.root_keys`` of the library: a folder rekordbox's
    root names no node like is never read, nor a year folder, which filing
    fills and which holds hundreds.
    """
    from cratekit.sync import removed

    held = frozenset(keys)
    asked = frozenset(str(one) for one in wanted)
    found: dict[str, set[str]] = {}
    if not asked:
        return Places()
    for folder_id, title in sorted(remote.folders().items()):
        text = str(title or "")
        if YEAR.fullmatch(text.strip()) or removed.shadow_key(text) not in held:
            continue
        for playlist_id in remote.folder_playlists(folder_id):
            if str(playlist_id) in asked:
                found.setdefault(str(playlist_id), set()).add(text)
    return Places(
        by_account={key: next(iter(titles)) for key, titles in found.items() if len(titles) == 1},
        twice={key: tuple(sorted(titles)) for key, titles in found.items() if len(titles) > 1},
    )


def read_places(cfg: config.Config, db: Any, wanted: Iterable[str]) -> Places:
    """:func:`places` off the account, or why it could not be read, which places nothing.

    The landing's read (U1133): no stored session, a provider not reached or
    any refusal of the account lands every twin in its year folder as before.
    """
    from cratekit.modules.outbound import account
    from cratekit.sync import removed

    asked = tuple(wanted)
    if not asked:
        return Places()
    try:
        return places(account.resolve(cfg), removed.root_keys(db), asked)
    except CratekitError as exc:
        return Places(unread=exc.cause.message)


#: The words a refused home is said in, after the folder's name.
NOT_A_HOME = "so no twin is made in it"


def home_of(
    db: Any, account_folder: str, *, shut: Shut, year: str | int
) -> tuple[Folder | None, str]:
    """The rekordbox folder a twin of a playlist in ``account_folder`` lands in, or None and why not.

    U1133. The account folder's title is matched to one live node at
    rekordbox's root as a keep folder is (``removed.root_named``): case and
    inner spaces count. None with no reason is not a home, as most are, an
    account year folder or a name rekordbox's root does not hold; None with
    a reason is a folder the screen names, and the twin goes to its year's.
    """
    from cratekit.core import active_taxonomy
    from cratekit.sync import pair_discover, removed

    title = str(account_folder or "")
    if not title.strip() or YEAR.fullmatch(title.strip()):
        return None, ""
    found = removed.root_named(db, title)
    if not found:
        return None, ""
    if len(found) > 1:
        return None, (
            f"rekordbox's root holds {len(found)} nodes named like {title!r} ("
            + ", ".join(f"{name!r} row {node}" for node, name in found)
            + "), so which one is its home is not something a name decides"
        )
    node, name = found[0]
    if not removed.same_name(name, title):
        return None, (
            f"rekordbox's root holds {name!r}, one invisible mark from {title!r}, so it is "
            f"not read as that folder"
        )
    row = db.get_playlist(ID=node)
    if row is None or not rb_writer.is_folder(row):
        return None, f"rekordbox's {name!r} at the root is a playlist, not a folder"
    live = [one for one in db.get_playlist() if not rb_writer.node_removed(one)]
    foreign = {str(one.ID) for one in active_taxonomy.foreign_roots_in(live)}
    if (
        node in shut.roots
        or name in shut.names
        or pair_discover.TWIN_FOLDER.fullmatch(name)
        or node in foreign
    ):
        return None, (
            f"rekordbox's {name!r} is one of Cratekit's trees, a twins' folder or another "
            f"app's folder, {NOT_A_HOME}"
        )
    if any(removed.same_name(name, one) for one in shut.keep):
        return None, f"rekordbox's {name!r} is a keep folder (library.keep_folders), {NOT_A_HOME}"
    return (
        Folder(
            year=str(year), name=name, folder_id=node, held=_live_children(db, node),
            account_folder=title,
        ),
        "",
    )


def twice_said(titles: Sequence[str]) -> str:
    """Why a playlist two account folders list has no home (U1133)."""
    return (
        f"the account lists it in {len(titles)} folders ("
        + ", ".join(repr(one) for one in titles)
        + "), so which one is its home is not something a name decides"
    )


def settle(
    name: str, home: Folder | None, home_why: str, year: Callable[[], Folder],
    taken: dict[str, set[str]],
) -> tuple[Folder, str, str]:
    """Where one twin goes: ``(folder, why it is left, why its home is not it)`` (U1133).

    Its home when it has one that can take its name, else its year folder,
    so a home already holding the name never costs the twin it would have
    had before U1133; :func:`place` then decides in the year folder.
    """
    if home is not None:
        names = taken.setdefault(home.key, set())
        if name and name not in home.held and name not in names:
            names.add(name)
            return home, "", ""
        if name:
            home_why = f"{home.name!r} already holds a playlist named {name!r}"
    folder = year()
    return folder, place(name, folder, taken.setdefault(folder.key, set())), home_why


def _refind(db: Any, folder: Folder) -> Folder:
    """The folder as the database holds it now, by the rule that found it."""
    if not folder.account_folder:
        return find_folder(db, folder.year)
    from cratekit.sync import removed

    found = removed.root_named(db, folder.account_folder)
    if (
        len(found) == 1
        and found[0][0] == folder.folder_id
        and removed.same_name(found[0][1], folder.account_folder)
    ):
        row = db.get_playlist(ID=folder.folder_id)
        if row is not None and rb_writer.is_folder(row) and not rb_writer.node_removed(row):
            return replace(folder, held=_live_children(db, folder.folder_id))
    return replace(folder, folder_id="", held=frozenset(), why="moved since the plan")


# ---------------------------------------------------------------------------
# One twin, planned
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Miss:
    """One track of the account playlist its twin does not hold, and why."""

    position: int
    remote_id: str
    artist: str
    title: str
    why: str

    def identity(self) -> dict[str, Any]:
        return {
            "position": self.position,
            "remote_id": self.remote_id,
            "artist": self.artist,
            "title": self.title,
            "why": self.why,
        }

    def said(self) -> str:
        return f"{self.artist} - {self.title} ({self.why})"

    def held_as(self) -> str:
        """The words its twin's hold records it by (U221)."""
        return f"{self.artist} - {self.title}"


@dataclass(frozen=True, slots=True)
class Twin:
    """One twin a backfill plans, with the rows it holds and the tracks it does not."""

    account_id: str
    account_name: str
    name: str
    folder: Folder
    action: str
    #: The library rows it holds, in the account playlist's order, each once.
    rows: tuple[str, ...] = ()
    #: Each account track matched to the row it holds, remote id to content id.
    links: tuple[tuple[str, str], ...] = ()
    #: The account playlist's tracks as listed, in order, for the pair's snapshot.
    account: tuple[str, ...] = ()
    misses: tuple[Miss, ...] = ()
    #: Whether the account listed the whole playlist, which a snapshot needs.
    whole: bool = True
    #: Why it is not made, when ``action`` is :data:`LEFT`.
    why: str = ""
    #: The refusal that left it (U213). The digest carries this, not ``why``,
    #: whose provider words may differ between the asking and writing runs.
    refused: str = ""
    #: U1133. Why the account folder that lists it is not its home, when the
    #: screen should say; the twin is in its year folder.
    home_why: str = ""

    def identity(self) -> dict[str, Any]:
        return {
            "account_id": self.account_id,
            "account_name": self.account_name,
            "name": self.name,
            "folder": self.folder.identity(),
            "action": self.action,
            "rows": list(self.rows),
            "links": [list(one) for one in self.links],
            "account": list(self.account),
            "misses": [one.identity() for one in self.misses],
            "whole": self.whole,
            "why": self.refused or self.why,
            **({"home_why": self.home_why} if self.home_why else {}),
        }


def place(name: str, folder: Folder, taken: set[str]) -> str:
    """Why a twin of ``name`` cannot go in ``folder``, or ``""``, adding it to ``taken`` when it can."""
    if folder.why:
        return folder.why
    if not name:
        return "its name is only the downloaded prefix, so a twin would have no name"
    if name in folder.held:
        return (
            f"{folder.name!r} already holds a playlist named {name!r}; pair it by hand "
            f"with crate sync pair, or rename it, and the next run makes the twin"
        )
    if name in taken:
        return f"another account playlist this run makes a twin for is also named {name!r}"
    taken.add(name)
    return ""


# ---------------------------------------------------------------------------
# An account track, found in the library
# ---------------------------------------------------------------------------


@dataclass
class Library:
    """Every way the backfill finds an account track's row, read once.

    The first that answers decides: the mirror's recorded link (U147), the
    database's ISRC, the mirror's recorded ISRC, the landing's INBOX rows for
    that playlist (U128), then the rows on the files the intake job's own check
    reads the track as (U1206, ``track_rows``), which alone finds a row a hand
    landing made. A removed row is never an answer.
    """

    by_remote: Mapping[str, tuple[str, ...]]
    by_isrc: Mapping[str, tuple[str, ...]]
    by_mirror_isrc: Mapping[str, tuple[str, ...]]
    landed: Mapping[str, Mapping[str, tuple[str, ...]]] = field(default_factory=dict)
    #: U1206. The music files' answer, a ``track_rows.TrackRows``, asked last.
    files: Any = None

    def look(
        self, account_id: str, remote_id: str, said: Mapping[str, Any], *,
        untitled: bool = False, asked: Mapping[str, Any] | None = None,
    ) -> tuple[tuple[str, ...], str]:
        """The rows of one listed track by every way there is, and why the files answer none.

        ``asked`` is the track as the job that owns it froze it, read when the
        listing's own words find nothing, since the account may spell it
        another way than it did when the job's check read it.
        """
        found = self.find(account_id, remote_id, str(said.get("isrc") or ""))
        if found or self.files is None:
            return found, ""
        rows, why = self.files.find(said, untitled=untitled)
        if rows or not asked:
            return rows, why
        rows, also = self.files.find(asked)
        return rows, "" if rows else why or also

    def close(self) -> None:
        if self.files is not None:
            self.files.close()

    def find(self, account_id: str, remote_id: str, isrc: str) -> tuple[str, ...]:
        code = match.isrc_token(isrc)
        for answer in (
            self.by_remote.get(remote_id, ()),
            self.by_isrc.get(code, ()) if code else (),
            self.by_mirror_isrc.get(code, ()) if code else (),
            (self.landed.get(account_id) or {}).get(code, ()) if code else (),
        ):
            if answer:
                return answer
        return ()


def _grouped(pairs: Iterable[tuple[str, str]], live: Iterable[str]) -> dict[str, tuple[str, ...]]:
    alive = set(live)
    found: dict[str, list[str]] = {}
    for key, content_id in pairs:
        if key and content_id in alive and content_id not in found.setdefault(key, []):
            found[key].append(content_id)
    return {key: tuple(ids) for key, ids in found.items() if ids}


def read_library(cfg: config.Config, db: Any, account_ids: Iterable[str]) -> Library:
    """The library's answers for the account playlists named, read on ``db``."""
    from cratekit.modules.outbound import ledger
    from cratekit.sync import pair_read, track_rows

    # MATERIALIZED ONCE: a generator would be spent by the first account below.
    wanted = set(account_ids)
    links = ledger.mirror_links(cfg)
    live = playlist_pair.content(db, links)
    # THE UNREAD HALF IS DROPPED BY POLICY (R-1383): the backfill queues
    # nothing and its write refuses at the session gate on an unreadable entry.
    mirrors, _unread = pair_read.landed_inbox_playlists(cfg)
    landed = {
        account_id: pair_read.landed_isrcs(cfg, db, playlist_ids)
        for account_id, playlist_ids in mirrors.items()
        if account_id in wanted
    }
    return Library(
        by_remote=_grouped(((remote, row) for row, (remote, _code) in links.items()), live),
        by_isrc=playlist_pair.rows_by_isrc(db, match.isrc_token),
        by_mirror_isrc=_grouped(
            ((match.isrc_token(code), row) for row, (_remote, code) in links.items()), live
        ),
        landed=landed,
        files=track_rows.TrackRows(cfg, db),
    )


def matched(
    account_id: str,
    tracks: Mapping[str, Mapping[str, Any]],
    library: Library,
    unread: Mapping[str, str] | None = None,
    asked: Mapping[str, Mapping[str, Any]] | None = None,
) -> tuple[tuple[str, ...], tuple[tuple[str, str], ...], tuple[Miss, ...]]:
    """The account playlist's tracks as rows in its order, the links, and the misses.

    ``tracks`` is the folded listing, so a miss's position counts each track
    once. ``unread`` maps an unread track's id to the reader's complaint
    (U213); such a track is still found by link or ISRC, and its miss says why.
    ``asked`` is each track a named job owns, as it froze it (:meth:`Library.look`).
    """
    unread, asked = unread or {}, asked or {}
    rows: list[str] = []
    links: list[tuple[str, str]] = []
    misses: list[Miss] = []
    for position, (remote_id, said) in enumerate(tracks.items(), start=1):
        found, why = library.look(
            account_id, remote_id, said, untitled=remote_id in unread, asked=asked.get(remote_id)
        )
        if len(found) == 1:
            links.append((remote_id, found[0]))
            if found[0] not in rows:
                rows.append(found[0])
            continue
        misses.append(
            Miss(
                position=position,
                remote_id=remote_id,
                artist=str(said.get("artist") or ""),
                title=str(said.get("title") or ""),
                why=(
                    AMBIGUOUS
                    if found
                    else why
                    if why
                    else f"{unread[remote_id]}, {UNREAD_NOT_FOUND}"
                    if remote_id in unread
                    else NOT_OWNED
                ),
            )
        )
    return tuple(rows), tuple(links), tuple(misses)


# ---------------------------------------------------------------------------
# U1133: a twin already landed, moved to its home
# ---------------------------------------------------------------------------

#: What becomes of a landed twin whose home is found.
MOVE = "move"


@dataclass(frozen=True, slots=True)
class Move:
    """One twin in ``Custom Playlists <year>`` whose account folder now has a home (U1133).

    The playlist row moves, nothing else: its id, so its pair, and its
    memberships, so its rows and their order, are the ones it had.
    """

    account_id: str
    account_name: str
    playlist_id: str
    name: str
    #: The year folder it sits in now.
    source_id: str
    source: str
    #: Its home, or for a move left the home it could not take.
    folder: Folder
    action: str = MOVE
    #: Its rows in order as the plan read them, which the move keeps.
    rows: tuple[str, ...] = ()
    why: str = ""

    def identity(self) -> dict[str, Any]:
        return {
            "account_id": self.account_id,
            "playlist_id": self.playlist_id,
            "name": self.name,
            "source_id": self.source_id,
            "folder": self.folder.identity(),
            "action": self.action,
            "rows": list(self.rows),
            "why": self.why,
        }

    def said(self) -> str:
        return f"{self.source} / {self.name} to {self.folder.name} / {self.name}"


def _in_year_folder(db: Any, playlist_id: str) -> tuple[playlist_pair.Playlist, str, str] | None:
    """A live plain playlist directly in a live top level ``Custom Playlists <year>``, or None."""
    found = playlist_pair.read_playlist(db, playlist_id)
    if found is None or found.removed or not found.plain or not found.ancestors:
        return None
    parent_id, parent_name = found.ancestors[0]
    year = parent_name[len(FOLDER_PREFIX) + 1 :] if parent_name.startswith(FOLDER_PREFIX) else ""
    if not YEAR.fullmatch(year) or folder_name(year) != parent_name:
        return None
    # AT THE TOP, LIVE AND ONE OF ITS NAME: the year's folder as find_folder reads it.
    if _live_top_folders(db, parent_name) != (parent_id,):
        return None
    return found, parent_id, year


def plan_moves(
    db: Any, held: Mapping[str, Any], where: Places, shut: Shut
) -> tuple[Move, ...]:
    """Every twin a pair marks whose year folder is not its home now, as a move or left with why.

    ``held`` is the pair store's pairs by account id; only a ``twin`` pair
    whose playlist sits directly in its year's folder is read. One whose
    account folder is no home, silently, stays where it is.
    """
    planned: list[Move] = []
    taken: dict[str, set[str]] = {}
    homes: dict[tuple[str, str], tuple[Folder | None, str]] = {}
    for account_id, pair in sorted(held.items()):
        if not getattr(pair, "twin", False):
            continue
        title = where.by_account.get(account_id, "")
        twice = where.twice.get(account_id, ())
        if not title and not twice:
            continue
        sits = _in_year_folder(db, str(pair.rekordbox_id))
        if sits is None:
            continue
        found, source_id, year = sits
        if twice:
            folder, why = None, twice_said(twice)
        else:
            if (title, year) not in homes:
                homes[(title, year)] = home_of(db, title, shut=shut, year=year)
            folder, why = homes[(title, year)]
        if folder is None and not why:
            continue
        rows = tuple(dict.fromkeys(row.content_id for row in found.rows))
        common = {
            "account_id": account_id,
            "account_name": str(getattr(pair, "name", "") or ""),
            "playlist_id": found.playlist_id,
            "name": found.name,
            "source_id": source_id,
            "source": folder_name(year),
            "rows": rows,
        }
        if folder is None:
            unplaced = Folder(year=year, name=title or twice[0])
            planned.append(Move(**common, folder=unplaced, action=LEFT, why=why))
            continue
        names = taken.setdefault(folder.key, set())
        if found.name in folder.held or found.name in names:
            planned.append(
                Move(
                    **common, folder=folder, action=LEFT,
                    why=(
                        f"{folder.name!r} already holds a playlist named {found.name!r}, "
                        f"so it stays where it is; rename one and the next run moves it"
                    ),
                )
            )
            continue
        names.add(found.name)
        planned.append(Move(**common, folder=folder))
    return tuple(planned)


# ---------------------------------------------------------------------------
# The backfill's plan
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Backfill:
    """Every twin a backfill plans, and the account playlists it read and left alone."""

    twins: tuple[Twin, ...] = ()
    #: Downloaded playlists in a year folder that are already paired.
    paired: int = 0
    #: U1133. Landed twins whose account folder now has a home.
    moves: tuple[Move, ...] = ()

    @property
    def made(self) -> tuple[Twin, ...]:
        return tuple(one for one in self.twins if one.action == CREATE)

    @property
    def left(self) -> tuple[Twin, ...]:
        return tuple(one for one in self.twins if one.action == LEFT)

    @property
    def moved(self) -> tuple[Move, ...]:
        return tuple(one for one in self.moves if one.action == MOVE)

    @property
    def unmoved(self) -> tuple[Move, ...]:
        return tuple(one for one in self.moves if one.action == LEFT)

    @property
    def writes(self) -> bool:
        return bool(self.made or self.moved)

    @property
    def digest(self) -> str:
        shown: dict[str, Any] = {
            "kind": "sync.twins", "twins": [one.identity() for one in self.twins]
        }
        # ONLY WHEN THERE ARE ANY, so a plan of no move digests as before U1133.
        if self.moves:
            shown["moves"] = [one.identity() for one in self.moves]
        return digest_of(shown)


def candidates(
    remote: Any, own: Mapping[str, str], excluded: Iterable[str], taken: Iterable[str] = ()
) -> list[tuple[str, str, str]]:
    """Every downloaded custom playlist in a year folder, as ``(year, id, name)``, by year then name.

    ``own`` maps the author's playlists id to name; ``excluded`` are kept by a
    label, a set or the mirror. A playlist in two year folders counts under
    its first. DOWNLOADED MEANS TAKEN (U242): in ``taken``, or still prefixed.
    """
    kept = set(excluded)
    held = frozenset(taken)
    seen: set[str] = set()
    found: list[tuple[str, str, str]] = []
    for folder_id, title in sorted(remote.folders().items(), key=lambda one: (one[1], one[0])):
        year = str(title or "").strip()
        if not YEAR.fullmatch(year):
            continue
        for playlist_id in sorted(remote.folder_playlists(folder_id)):
            name = own.get(playlist_id)
            if name is None or playlist_id in kept or playlist_id in seen:
                continue
            if not is_taken(playlist_id, name, held):
                continue
            seen.add(playlist_id)
            found.append((year, playlist_id, name))
    return sorted(found, key=lambda one: (one[0], one[2], one[1]))


def plan_backfill(
    cfg: config.Config,
    db: Any,
    *,
    remote: Any,
    found: Any,
    own: Mapping[str, str],
    excluded: Iterable[str],
    paired: Iterable[str],
    named: Sequence[tuple[str, str, str]] | None = None,
    places: Places | None = None,
    shut: Shut | None = None,
    asked: Mapping[str, Mapping[str, Mapping[str, Any]]] | None = None,
) -> Backfill:
    """Decide a twin for every downloaded custom playlist that has none, writing nothing.

    An already paired playlist is counted, never planned, so a second run plans nothing.
    ``named`` is the playlists to plan as ``(year, id, name)`` in place of
    :func:`candidates`, for a playlist taken owned whole that no year folder
    holds yet (U1116); ``remote`` is not read then. ``places`` names the
    account folder of each, and a twin goes to its home (U1133) when it has one.
    ``asked`` is what each playlist's jobs own, by account id (U1206).
    """
    from cratekit.sync.playlists import taken_ids

    held = set(paired)
    listed = (
        candidates(remote, own, excluded, taken_ids(cfg)) if named is None else list(named)
    )
    wanted = [one for one in listed if one[1] not in held]
    if not wanted:
        return Backfill(paired=len(listed))
    library = read_library(cfg, db, (one[1] for one in wanted))
    try:
        twins = _planned_twins(
            db, wanted, found, library, places=places, shut=shut or Shut(), asked=asked or {}
        )
    finally:
        library.close()
    return Backfill(twins=twins, paired=len(listed) - len(wanted))


def _empty(misses: Sequence[Miss]) -> str:
    """Why a twin of no track is left: the account lists none, or its first misses with their reasons."""
    if not misses:
        return f"{EMPTY}, since the account lists none on the playlist"
    named = "; ".join(one.said() for one in misses[:EMPTY_NAMED])
    more = len(misses) - EMPTY_NAMED
    return f"{EMPTY}: {named}" + (f"; and {more} more" if more > 0 else "")


def _planned_twins(
    db: Any,
    wanted: Sequence[tuple[str, str, str]],
    found: Any,
    library: Library,
    *,
    places: Places | None,
    shut: Shut,
    asked: Mapping[str, Mapping[str, Mapping[str, Any]]],
) -> tuple[Twin, ...]:
    """Each playlist of ``wanted`` listed, found in the library and given its folder.

    A TWIN THAT WOULD HOLD NOTHING IS LEFT (U1206), its tracks named with
    their reasons, so no gate offers one and its name stays free.
    """
    from cratekit.intake import cli as intake_cli
    from cratekit.sync import pair_merge

    folders: dict[str, Folder] = {}
    homes: dict[tuple[str, str], Folder | None] = {}
    where = places or Places()
    taken: dict[str, set[str]] = {}
    twins: list[Twin] = []
    for year, account_id, account_name in wanted:
        title = where.by_account.get(account_id, "")
        if (title, year) not in homes:
            homes[(title, year)] = home_of(db, title, shut=shut, year=year)
        home, home_why = homes[(title, year)]
        if account_id in where.twice:
            home, home_why = None, twice_said(where.twice[account_id])
        elif where.unread and places is not None:
            home_why = f"the account's folders could not be read ({where.unread})"

        def the_year(year: str = year) -> Folder:
            if year not in folders:
                folders[year] = find_folder(db, year)
            return folders[year]

        name = twin_name(account_name)
        # ONE PLAYLIST'S LISTING NEVER STOPS THE OTHERS (U213): a per playlist
        # refusal leaves that twin, named.
        try:
            listing = intake_cli.list_playlist_readable(found, account_id)
        except CratekitError as exc:
            if exc.cause.reason not in PER_PLAYLIST_REASONS:
                raise
            twins.append(
                Twin(
                    account_id=account_id,
                    account_name=account_name,
                    name=name,
                    folder=home or the_year(),
                    action=LEFT,
                    why=f"the account playlist could not be read: {exc.cause.message}",
                    refused=exc.cause.reason,
                )
            )
            continue
        tracks = {
            ref: listing.tracks[ref] if ref in listing.tracks else listing.unread[ref].said()
            for ref in listing.order
        }
        rows, links, misses = matched(
            account_id,
            tracks,
            library,
            {ref: one.why for ref, one in listing.unread.items()},
            asked.get(account_id),
        )
        if rows:
            folder, why, home_why = settle(name, home, home_why, the_year, taken)
        else:
            folder, why = home or the_year(), _empty(misses)
        twins.append(
            Twin(
                account_id=account_id,
                account_name=account_name,
                name=name,
                folder=folder,
                action=LEFT if why else CREATE,
                rows=rows,
                links=links,
                account=pair_merge.distinct(tracks),
                misses=misses,
                whole=listing.short is None,
                why=why,
                home_why=home_why,
            )
        )
    return tuple(twins)


def payload(planned: Backfill) -> dict[str, Any]:
    """The plan as the gate shows it: each twin, and each track a twin will not hold."""
    items: list[dict[str, Any]] = []
    for one in planned.twins:
        entry: dict[str, Any] = {
            "action": one.action,
            "folder": one.folder.name,
            "playlist": one.name,
            "account_id": one.account_id,
            "account_name": one.account_name,
            "tracks": len(one.rows),
            "missing": len(one.misses),
        }
        if one.action == CREATE and not one.folder.folder_id:
            entry["folder_made"] = True
        if one.why:
            entry["why"] = one.why
        items.append(entry)
        items.extend(
            {
                "action": "missing",
                "playlist": one.name,
                "account_id": one.account_id,
                **miss.identity(),
            }
            for miss in one.misses
        )
    for move in planned.moves:
        entry = {
            "action": move.action,
            "folder": move.source,
            "playlist": move.name,
            "account_id": move.account_id,
            "account_name": move.account_name,
            "to": move.folder.name,
            "id": move.playlist_id,
            "tracks": len(move.rows),
        }
        if move.why:
            entry["why"] = move.why
        items.append(entry)
    made = planned.made
    totals: dict[str, Any] = {
        "count": len(items),
        "twins": len(made),
        "left": len(planned.left),
        "folders_made": len({one.folder.year for one in made if not one.folder.folder_id}),
        "tracks": sum(len(one.rows) for one in made),
        "missing": sum(len(one.misses) for one in made),
        "already_paired": planned.paired,
    }
    # ONLY WHEN THERE ARE ANY (U1133), so a plan of no move reads as before.
    if planned.moves:
        totals["moves"] = len(planned.moved)
        totals["moves_left"] = len(planned.unmoved)
    return {"digest": planned.digest, "items": items, "totals": totals, "chunk": None}


def facts(planned: Backfill) -> dict[str, Any]:
    """The lines beside the items on the gate screen."""
    made = planned.made
    shown: dict[str, Any] = {
        "twins": (
            "; ".join(
                f"{one.folder.name} / {one.name}: {len(one.rows)} track(s)"
                + (f", {len(one.misses)} missing" if one.misses else "")
                + (f" ({one.home_why})" if one.home_why else "")
                for one in made
            )
            or "none"
        ),
        "already paired": planned.paired,
    }
    if planned.left:
        shown["left"] = "; ".join(f"{one.account_name}: {one.why}" for one in planned.left)
    if planned.moved:
        shown["moves"] = "; ".join(one.said() for one in planned.moved)
    if planned.unmoved:
        shown["not moved"] = "; ".join(
            f"{one.source} / {one.name}: {one.why}" for one in planned.unmoved
        )
    return shown


# ---------------------------------------------------------------------------
# The write
# ---------------------------------------------------------------------------


def addition_violations(
    before: rb_writer.NodeTables,
    after: rb_writer.NodeTables,
    *,
    folders: Mapping[str, str],
    playlists: Mapping[str, tuple[str, str, frozenset[str]]],
    moved: Mapping[str, str] | None = None,
) -> list[str]:
    """Every difference between two readings that the twins made and moved do not explain.

    ``folders`` maps each folder row made to its name, ``playlists`` each
    playlist row made to ``(name, parent row, content rows)``, ``moved``
    each twin moved to its home (U1133) to that folder's row. Empty means
    confined. PURE, so every branch is testable. It explains only:

    * no content row or existing membership changes;
    * the playlist rows added are exactly those made, live and well placed;
    * a moved row changes only its parent, to its home, its position and
      bookkeeping, and stays a live plain playlist of its name;
    * an existing playlist row changes only bookkeeping, and only beside a
      folder made at the top level, inside a folder a twin was made in, or
      inside a folder a twin left or joined;
    * every membership added is live and puts a planned row in its twin.
    """
    moves = dict(moved or {})
    violations: list[str] = []
    touched = sorted(
        (
            key
            for key in set(before.content) | set(after.content)
            if before.content.get(key) != after.content.get(key)
        ),
        key=lambda key: (len(key), key),
    )
    if touched:
        violations.append(
            f"{len(touched)} {rb_writer.CONTENT_TABLE} row(s) changed, added or gone, and a "
            f"twin touches no track: {', '.join(touched[:_NAMED])}"
        )
    cols = before.playlist_columns
    marker_at = cols.index(rb_writer.SOFT_DELETE_COLUMN)
    parent_at = cols.index("ParentID")
    name_at = cols.index("Name")
    kind_at = cols.index("Attribute")
    made = {**{key: None for key in folders}, **{key: None for key in playlists}}
    for key in sorted(set(before.playlists) - set(after.playlists)):
        violations.append(f"the {rb_writer.PLAYLIST_TABLE} row {key!r} disappeared")
    for key in sorted(set(after.playlists) - set(before.playlists) - set(made)):
        violations.append(f"an unplanned {rb_writer.PLAYLIST_TABLE} row {key!r} was added")
    for key, name in sorted(folders.items()):
        row = after.playlists.get(key)
        if (
            row is None
            or str(row[name_at]) != name
            or str(row[parent_at] or "") not in rb_writer.ROOT_PARENT_SENTINELS
            or row[marker_at]
            or int(row[kind_at] or 0) != 1
        ):
            violations.append(
                f"the {rb_writer.PLAYLIST_TABLE} row {key!r} is not a live top level "
                f"folder named {name!r}"
            )
    for key, (name, parent, _rows) in sorted(playlists.items()):
        row = after.playlists.get(key)
        if (
            row is None
            or str(row[name_at]) != name
            or str(row[parent_at]) != str(parent)
            or row[marker_at]
            or int(row[kind_at] or 0) != playlist_pair.PLAIN_PLAYLIST
        ):
            violations.append(
                f"the {rb_writer.PLAYLIST_TABLE} row {key!r} is not a live plain playlist "
                f"named {name!r} under {parent!r}"
            )
    parents = {str(parent) for _name, parent, _rows in playlists.values()}
    parents |= {str(home) for home in moves.values()}
    parents |= {
        str(before.playlists[key][parent_at] or "") for key in moves if key in before.playlists
    }
    beside_top = bool(folders)
    for key, home in sorted(moves.items()):
        was, row = before.playlists.get(key), after.playlists.get(key)
        if (
            was is None
            or row is None
            or str(row[parent_at]) != str(home)
            or str(row[name_at]) != str(was[name_at])
            or row[marker_at]
            or int(row[kind_at] or 0) != playlist_pair.PLAIN_PLAYLIST
        ):
            violations.append(
                f"the {rb_writer.PLAYLIST_TABLE} row {key!r} is not a live plain playlist "
                f"of its name moved under {home!r}"
            )
    for key in sorted(set(before.playlists) & set(after.playlists)):
        changed = {
            column
            for column, old, new in zip(cols, before.playlists[key], after.playlists[key])
            if old != new
        }
        if not changed:
            continue
        if key in moves:
            if changed - _MOVED:
                violations.append(
                    f"the {rb_writer.PLAYLIST_TABLE} row {key!r} changed "
                    f"{sorted(changed - _MOVED)}, which its move does not explain"
                )
            continue
        where = str(before.playlists[key][parent_at] or "")
        allowed = (
            _BOOKKEEPING
            if where in parents or (beside_top and where in rb_writer.ROOT_PARENT_SENTINELS)
            else frozenset()
        )
        if changed - allowed:
            violations.append(
                f"the {rb_writer.PLAYLIST_TABLE} row {key!r} changed {sorted(changed - allowed)}, "
                f"which the twins made do not explain"
            )
    owner_at, content_at, m_marker = trees.membership_positions(before)
    for key in sorted(set(before.memberships) - set(after.memberships)):
        violations.append(f"the {rb_writer.MEMBERSHIP_TABLE} row {key!r} disappeared")
    for key in sorted(set(before.memberships) & set(after.memberships)):
        if before.memberships[key] != after.memberships[key]:
            violations.append(
                f"the {rb_writer.MEMBERSHIP_TABLE} row {key!r} changed, and a twin changes "
                f"no membership it did not make"
            )
    for key in sorted(set(after.memberships) - set(before.memberships)):
        row = after.memberships[key]
        owner, content_id = str(row[owner_at]), str(row[content_at])
        wanted = playlists.get(owner)
        if row[m_marker] or wanted is None or content_id not in wanted[2]:
            violations.append(
                f"the {rb_writer.MEMBERSHIP_TABLE} row {key!r} puts row {content_id!r} in "
                f"playlist {owner!r}, which no twin planned"
            )
    return violations


#: How many track rows a refusal names; the count says how many there were.
_NAMED = 10

#: What an existing playlist row may change while a twin is made beside it.
_BOOKKEEPING = frozenset({"Seq", "updated_at", "usn", "rb_local_usn"})

#: What a moved twin's own row may change (U1133): its parent and the bookkeeping.
_MOVED = _BOOKKEEPING | {"ParentID"}


def assert_confined(
    db: Any,
    before: rb_writer.NodeTables,
    *,
    folders: Mapping[str, str],
    playlists: Mapping[str, tuple[str, str, frozenset[str]]],
    moved: Mapping[str, str] | None = None,
) -> None:
    """Refuse, before the commit, a change the twins made and moved do not explain, read from SQL."""
    db.session.flush()
    violations = addition_violations(
        before, rb_writer.node_tables(db), folders=folders, playlists=playlists, moved=moved
    )
    if violations:
        db.rollback()
        raise refuse(
            "whitelist-violation",
            "the twins' write reached rows the plan did not name, read from SQL before "
            "the commit, so nothing was written:\n  - " + "\n  - ".join(violations),
            origin=_ORIGIN,
            detail={"violations": violations},
        )


@dataclass(frozen=True, slots=True)
class Made:
    """One twin a write made, read back after the commit."""

    account_id: str
    name: str
    folder: str
    playlist_id: str
    read_back: tuple[playlist_pair.Row, ...] = ()
    #: U1133. The folder a moved twin reads back in.
    parent_id: str = ""


@dataclass(frozen=True, slots=True)
class Written:
    """What one backfill wrote."""

    twins: tuple[Made, ...]
    folders_made: tuple[str, ...]
    session_id: str
    added: int
    #: U1133. Each twin moved to its home, read back after the commit.
    moved: tuple[Made, ...] = ()


def _stale(message: str, **detail: Any) -> Exception:
    return refuse(
        "decision-stale",
        message + "; run it again and approve what it shows now",
        origin=_ORIGIN,
        detail=dict(detail),
    )


def recheck(db: Any, twins: Sequence[Twin]) -> None:
    """Refuse a write whose folders, names or rows moved since the plan was approved."""
    years: dict[str, Folder] = {}
    for one in twins:
        now = years.get(one.folder.key)
        if now is None:
            now = years[one.folder.key] = _refind(db, one.folder)
        if now.folder_id != one.folder.folder_id or now.why != one.folder.why:
            raise _stale(
                f"the folder {one.folder.name!r} is not as the approved plan read it, so "
                f"nothing was written",
                folder=one.folder.name,
            )
        if one.name in now.held:
            raise _stale(
                f"{one.folder.name!r} holds a playlist named {one.name!r} now, so nothing "
                f"was written",
                playlist=one.name,
            )
    wanted = {row for one in twins for row in one.rows}
    gone = sorted(wanted - set(playlist_pair.content(db, wanted)))
    if gone:
        raise _stale(
            f"{len(gone)} row(s) a twin holds are no longer live rows of the collection, "
            f"so nothing was written",
            gone=gone,
        )


def recheck_moves(db: Any, moves: Sequence[Move]) -> None:
    """Refuse a move whose twin, rows or home moved since the plan was approved (U1133)."""
    homes: dict[str, Folder] = {}
    for one in moves:
        sits = _in_year_folder(db, one.playlist_id)
        if sits is None or sits[1] != one.source_id or sits[0].name != one.name:
            raise _stale(
                f"the twin {one.name!r} is no longer in {one.source!r} as the approved plan "
                f"read it, so nothing was written",
                playlist=one.playlist_id,
            )
        if tuple(dict.fromkeys(row.content_id for row in sits[0].rows)) != one.rows:
            raise _stale(
                f"the twin {one.name!r} holds other rows than the approved plan read, so "
                f"nothing was written",
                playlist=one.playlist_id,
            )
        now = homes.get(one.folder.key)
        if now is None:
            now = homes[one.folder.key] = _refind(db, one.folder)
        if now.folder_id != one.folder.folder_id or now.why:
            raise _stale(
                f"the folder {one.folder.name!r} is not as the approved plan read it, so "
                f"nothing was written",
                folder=one.folder.name,
            )
        if one.name in now.held:
            raise _stale(
                f"{one.folder.name!r} holds a playlist named {one.name!r} now, so nothing "
                f"was written",
                playlist=one.name,
            )


def _record_twins_commit(
    record: session.SessionRecord, *, created: int, cfg: config.Config, moved: int = 0
) -> None:
    if created <= 0 and moved <= 0:
        return
    session.record_commit(
        record,
        RECORD_KEY,
        session.ChangeSummary(
            (session.TreeChange(tree=RECORD_KEY, created=created, updated=moved),)
        ),
        cfg,
    )


def write(
    cfg: config.Config,
    db: Any,
    planned: Backfill,
    *,
    analysis_roots: Iterable[Path | str],
) -> Written:
    """Make every planned twin, its folder when absent, and its memberships, in one guarded commit.

    And move each planned twin to its home (U1133), in the same commit,
    through the guarded writer's playlist move: its row, so its pair, and
    its memberships stay. THE SESSION SPINE IS CALLED, NOT REBUILT, as every
    membership writer does. The plan is rechecked on this handle first, and
    the commit is CONFINED FROM SQL before it lands, so it cannot reach a row
    the plan did not name.
    """
    watched = [Path(root) for root in analysis_roots]
    if not watched:
        raise ValueError(
            "analysis_roots is empty, so the analysis-file watch would watch nothing "
            "and this session would report itself clean whatever happened to the "
            "library's grids; name the roots this write could touch"
        )
    made_twins = planned.made
    # THE READING BEFORE IS TAKEN FIRST, WITH THE AUTOMATIC FLUSH SUSPENDED
    # (U1104), so it is the database as committed and work already pending on
    # the handle is judged with the write. SQLAlchemy 2.1 flushes on a textual
    # read and 2.0 does not, so a reading after ``recheck`` held a pending
    # rewrite on one and not the other, and this check was blind on 2.1.
    with db.session.no_autoflush:
        before = rb_writer.node_tables(db)
    recheck(db, made_twins)
    moving = planned.moved
    recheck_moves(db, moving)
    # THE FOLDER IS NO TREE, so an out of band restore is marked, never refused.
    convergence.detect_out_of_band_restore(cfg, db, tree_registry.read(cfg))
    created: list[tuple[Twin, str]] = []
    folders_made: dict[str, str] = {}
    moved: dict[str, str] = {}
    added = 0
    with session.assert_gates(
        cfg, workflow=WORKFLOW, analysis_roots=watched, keep=session.Keep.RECORD
    ) as gates:
        record, capture = trees.attached_capture(gates, cfg, db)
        with rb_writer.commit_witness(db) as witness:
            try:
                parents: dict[str, Any] = {}
                planned_rows: dict[str, tuple[str, str, frozenset[str]]] = {}
                for one in made_twins:
                    year = one.folder.key
                    parent = parents.get(year)
                    if parent is None:
                        if one.folder.folder_id:
                            parent = db.get_playlist(ID=one.folder.folder_id)
                        else:
                            parent = db.create_playlist_folder(one.folder.name)
                            db.session.flush()
                            folders_made[str(parent.ID)] = one.folder.name
                        parents[year] = parent
                    playlist = db.create_playlist(one.name, parent=parent)
                    db.session.flush()
                    added += len(rb_writer.add_memberships(db, playlist, one.rows))
                    planned_rows[str(playlist.ID)] = (
                        one.name,
                        str(parent.ID),
                        frozenset(one.rows),
                    )
                    created.append((one, str(playlist.ID)))
                # U1133. EACH MOVE AFTER EVERY TWIN IS MADE, to the end of its home.
                for one in moving:
                    rb_writer.move_playlist_node(
                        db, db.get_playlist(ID=one.playlist_id),
                        db.get_playlist(ID=one.folder.folder_id),
                    )
                    moved[one.playlist_id] = one.folder.folder_id
                assert_confined(
                    db, before, folders=folders_made, playlists=planned_rows, moved=moved
                )
                rb_writer.commit_guarded(db)
            except BaseException:
                trees.rollback_quietly(db)
                if witness.landed:
                    _record_twins_commit(
                        record, created=added + len(created), cfg=cfg, moved=len(moved)
                    )
                raise
        _record_twins_commit(record, created=added + len(created), cfg=cfg, moved=len(moved))
        convergence.record_fingerprint(cfg, db)
        session_id = record.session_id
    return Written(
        twins=tuple(
            Made(
                account_id=one.account_id,
                name=one.name,
                folder=one.folder.name,
                playlist_id=playlist_id,
                read_back=playlist_pair.members(db, playlist_id),
                parent_id=_parent_of(db, playlist_id),
            )
            for one, playlist_id in created
        ),
        folders_made=tuple(folders_made.values()),
        session_id=session_id,
        added=added,
        moved=tuple(
            Made(
                account_id=one.account_id,
                name=one.name,
                folder=one.folder.name,
                playlist_id=one.playlist_id,
                read_back=playlist_pair.members(db, one.playlist_id),
                parent_id=_parent_of(db, one.playlist_id),
            )
            for one in moving
        ),
    )


def _parent_of(db: Any, playlist_id: str) -> str:
    found = playlist_pair.read_playlist(db, playlist_id)
    return found.ancestors[0][0] if found is not None and found.ancestors else ""


def assert_read_back(planned: Backfill, written: Written) -> None:
    """Refuse an answer the database does not hold: each twin's rows, in the account's order."""
    by_account = {one.account_id: one for one in planned.made}
    # U1133. EACH IN THE FOLDER PLANNED: a folder that was there by its row, a
    # year folder made by being none of the folders that were.
    there = {one.folder.folder_id for one in planned.made if one.folder.folder_id}
    wrong: list[str] = []
    for made in written.twins:
        one = by_account[made.account_id]
        wanted = list(one.rows)
        read = list(dict.fromkeys(row.content_id for row in made.read_back))
        if read != wanted:
            wrong.append(f"{made.folder} / {made.name}: {len(read)} read, {len(wanted)} planned")
        if (
            made.parent_id != one.folder.folder_id
            if one.folder.folder_id
            else not made.parent_id or made.parent_id in there
        ):
            wrong.append(f"{made.folder} / {made.name}: read in row {made.parent_id or 'none'}")
    # U1133. A MOVED TWIN READS BACK IN ITS HOME, its rows and order as they were.
    moves = {one.playlist_id: one for one in planned.moved}
    for made in written.moved:
        one = moves[made.playlist_id]
        read = tuple(dict.fromkeys(row.content_id for row in made.read_back))
        if made.parent_id != one.folder.folder_id or read != one.rows:
            wrong.append(
                f"{one.source} / {one.name} moved to {made.folder}: read in row "
                f"{made.parent_id or 'none'} with {len(read)} track(s), planned in row "
                f"{one.folder.folder_id} with {len(one.rows)}"
            )
    if wrong:
        raise refuse(
            "session-committed-unverified",
            "the twins read back from the database are not the ones planned, and the "
            f"commit landed in session {written.session_id}: " + "; ".join(wrong),
            origin=_ORIGIN,
            detail={"wrong": wrong, "session": written.session_id},
        )


def pair_backfilled(cfg: config.Config, planned: Backfill, written: Written) -> int:
    """Mark each twin's pair, recording both snapshots when its listing was whole; answer the count.

    A whole listing is a whole sync, so the next ``sync pair`` merges both
    ways; a short one marks links alone, so its first sync adds only. Misses
    are the twin's hold (U221), queued only after ``sync release``.
    """
    from cratekit.modules.outbound import pairs

    store = pairs.PairStore(cfg)
    by_account = {one.account_id: one for one in planned.made}
    marked = 0
    for made in written.twins:
        one = by_account[made.account_id]
        # U221. EVERY MISS IS HELD, so no sync queues it on its own. A SHORT
        # LISTING RECORDS NO HOLD, since a withheld track is in no miss; the
        # pair is read by time instead, holding everything listed before the mark.
        store.mark(
            one.account_id,
            made.playlist_id,
            name=one.account_name,
            twin=True,
            on_hold=(
                {miss.remote_id: miss.held_as() for miss in one.misses} if one.whole else None
            ),
        )
        marked += 1
        store.record(
            one.account_id,
            account=list(one.account) if one.whole else None,
            rekordbox=(
                [pairs.Membership(row.content_id, row.row_id) for row in made.read_back]
                if one.whole
                else None
            ),
            links=dict(one.links),
            name=one.account_name,
        )
    return marked


# ---------------------------------------------------------------------------
# The landing's twins, in the landing's own commit
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class LandingTwin:
    """One twin a native landing plans beside an account playlist's INBOX playlist.

    It holds what that INBOX playlist holds, so its rows are the landing's, not planned here.
    """

    account_id: str
    account_name: str
    name: str
    folder: Folder
    action: str
    why: str = ""
    #: U1133. Why the account folder that lists it is not its home, when it
    #: names one the screen should show; the twin is in its year folder.
    home_why: str = ""
    #: U1133. Why the account's folders could not be read, so no home was
    #: looked for. Said once after the landing, never digested.
    unread: str = ""

    def identity(self) -> dict[str, Any]:
        shown = {
            "account_id": self.account_id,
            "name": self.name,
            "folder": self.folder.identity(),
            "action": self.action,
            "why": self.why,
        }
        if self.home_why:
            shown["home_why"] = self.home_why
        return shown

    def said(self) -> str:
        """Where it lands, as the landing's screen names it (U1133)."""
        where = f"{self.folder.name} / {self.name}"
        return f"{where} ({self.home_why})" if self.home_why else where


def plan_landing(
    db: Any,
    accounts: Sequence[tuple[str, str]],
    *,
    year: str | int,
    paired: Iterable[str],
    places: Places | None = None,
    shut: Shut | None = None,
) -> tuple[LandingTwin, ...]:
    """The twin of each ``(account id, name)`` a landing writes an INBOX playlist for.

    An already paired playlist gets none: its next ``sync pair`` brings the
    new rows through the landing's record (U128). Each goes to its home when
    ``places`` names one (U1133, :func:`home_of`), else to the year folder.
    """
    held = set(paired)
    wanted = [(account_id, name) for account_id, name in accounts if account_id not in held]
    if not wanted:
        return ()
    where = places or Places()
    stop = shut or Shut()
    year_folder: list[Folder] = []

    def the_year() -> Folder:
        if not year_folder:
            year_folder.append(find_folder(db, year))
        return year_folder[0]

    homes: dict[str, tuple[Folder | None, str]] = {}
    taken: dict[str, set[str]] = {}
    planned: list[LandingTwin] = []
    for account_id, account_name in wanted:
        name = twin_name(account_name)
        title = where.by_account.get(account_id, "")
        if title not in homes:
            homes[title] = home_of(db, title, shut=stop, year=year)
        home, home_why = homes[title]
        if account_id in where.twice:
            home, home_why = None, twice_said(where.twice[account_id])
        folder, why, home_why = settle(name, home, home_why, the_year, taken)
        planned.append(
            LandingTwin(
                account_id=account_id,
                account_name=account_name,
                name=name,
                folder=folder,
                action=LEFT if why else CREATE,
                why=why,
                home_why=home_why,
                unread=where.unread,
            )
        )
    return tuple(planned)


def recheck_landing(db: Any, planned: Sequence[LandingTwin]) -> None:
    """Refuse a landing whose twin folders or names moved since its plan was approved."""
    folders: dict[str, Folder] = {}
    names: dict[str, list[str]] = {}
    for one in planned:
        if one.action == CREATE:
            folders.setdefault(one.folder.key, one.folder)
            names.setdefault(one.folder.key, []).append(one.name)
    for key, folder in folders.items():
        now = _refind(db, folder)
        if now.folder_id != folder.folder_id or now.why != folder.why:
            raise _stale(
                f"the folder {folder.name!r} is not as the approved plan read it, so "
                f"nothing was written",
                folder=folder.name,
            )
        held = sorted(name for name in names[key] if name in now.held)
        if held:
            raise _stale(
                f"{folder.name!r} holds a playlist named {held[0]!r} now, so nothing "
                f"was written",
                playlist=held[0],
            )


@dataclass(frozen=True, slots=True)
class LandedTwin:
    """One twin a landing's commit wrote."""

    account_id: str
    account_name: str
    name: str
    folder: str
    playlist_id: str
    tracks: int


def write_landing(
    db: Any, planned: Sequence[LandingTwin], rows: Mapping[str, Sequence[str]]
) -> tuple[LandedTwin, ...]:
    """Make each planned twin in the landing's open transaction, holding its INBOX rows.

    ``rows`` maps an account id to its INBOX rows in order; an empty one makes
    no twin. Each goes in its own folder (U1133), the year folder made once
    when absent. Nothing is committed here, the landing's guarded commit carries it.
    """
    made = [one for one in planned if one.action == CREATE and rows.get(one.account_id)]
    parents: dict[str, Any] = {}
    written: list[LandedTwin] = []
    for one in made:
        folder = one.folder
        parent = parents.get(folder.key)
        if parent is None:
            parent = parents[folder.key] = (
                db.get_playlist(ID=folder.folder_id)
                if folder.folder_id
                else db.create_playlist_folder(folder.name)
            )
        playlist = db.create_playlist(one.name, parent=parent)
        count = len(rb_writer.add_memberships(db, playlist, rows[one.account_id]))
        written.append(
            LandedTwin(
                account_id=one.account_id,
                account_name=one.account_name,
                name=one.name,
                folder=folder.name,
                playlist_id=str(playlist.ID),
                tracks=count,
            )
        )
    return tuple(written)


def pair_landed(cfg: config.Config, written: Sequence[LandedTwin]) -> list[dict[str, str]]:
    """Mark each landed twin's pair, with no snapshot, and say what could not be.

    The tracks came from the intake job, not the account, so no snapshot is
    recorded and the first ``sync pair`` adds only. A failed mark is a warning,
    never a failed landing, since the commit has already landed.
    """
    from cratekit.core.cause import CratekitError
    from cratekit.modules.outbound import pairs

    if not written:
        return []
    store = pairs.PairStore(cfg)
    unpaired: list[str] = []
    for one in written:
        try:
            # U221. A LANDING'S TWIN HOLDS NOTHING, the sweep was the choice.
            store.mark(
                one.account_id, one.playlist_id, name=one.account_name, twin=True, on_hold={}
            )
        except CratekitError as exc:
            unpaired.append(
                f"{one.folder} / {one.name} ({exc.cause.message}); pair it with crate sync "
                f"pair {one.account_id} --rekordbox {one.playlist_id}"
            )
    notes = [
        {
            "code": LANDED,
            "message": (
                f"{len(written) - len(unpaired)} custom playlist twin(s) written and paired: "
                + ", ".join(f"{one.folder} / {one.name} ({one.tracks})" for one in written)
            ),
        }
    ]
    if unpaired:
        notes.append(
            {
                "code": LANDED_UNPAIRED,
                "message": (
                    f"{len(unpaired)} twin(s) were written and not paired: "
                    + "; ".join(unpaired)
                ),
            }
        )
    return notes


#: The landing's notes on its twins.
LANDED = "custom-playlist-twins-landed"
LANDED_UNPAIRED = "custom-playlist-twins-unpaired"


__all__ = [
    "AMBIGUOUS", "CREATE", "LANDED", "LANDED_UNPAIRED", "FOLDER_PREFIX", "LEFT", "MOVE",
    "NOT_A_HOME", "NOT_OWNED", "RECORD_KEY", "WORKFLOW", "Backfill", "Folder", "LandedTwin",
    "LandingTwin", "Library", "Made", "Miss", "Move", "Places", "Shut", "Twin", "Written",
    "addition_violations", "assert_confined", "assert_read_back", "candidates", "facts",
    "find_folder", "folder_name", "home_of", "matched", "pair_backfilled", "pair_landed",
    "plan_landing", "plan_moves", "payload", "place", "places", "plan_backfill", "read_library",
    "read_places", "recheck", "recheck_landing", "recheck_moves", "shut_for", "twice_said",
    "twin_name", "write", "write_landing"
]
