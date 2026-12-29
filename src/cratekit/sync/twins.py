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
nobody pairs. ``crate sync pair`` pairs that one by hand. A playlist a word
homes (U1219) is refused so for a name no pair holds in either folder.

**A TWIN'S HOME (U1133).** An account playlist directly in an account root
folder named as one live rekordbox top level folder (:func:`home_of`, the
keep folders' match) has its twin there, ``TOOLBOX / Warm Up Grooves``.
A Cratekit tree, a twins' folder, another app's folder, a keep folder, a
root name held twice and a root playlist are never a home, each said; an
account year folder or a name rekordbox's root does not hold is the year
folder, as before.

**A MAPPED HOME (U1204).** ``outbound.twin_homes`` names an account root folder
and the rekordbox top level folder its twins live under, and its home is then
the folder of its own name in there, ``GUEST / Guest Inbox``. The mapping
wins over the rule above. Either folder is made once when absent, in the same
commit as the first twin that needs it. The setting empty, every plan and
digest is what it was before U1204.

**A NAME HOME (U1219).** ``outbound.twin_name_homes`` maps the first word of a
playlist's name to a rekordbox top level folder, and the twin of a playlist
whose current account name starts with it (:func:`word_of`) sits directly in
that folder, ``GUEST / guest_12``, whichever account folder lists it. A folder
the setting above maps wins over it, and it wins over the account folder's own
name and the year. Empty, every plan and digest is what it was before U1219.

NOTHING IS RENAMED OR REMOVED, in rekordbox or on the account. The one change
is :class:`Move` (U1133): ``crate sync twins`` moves a twin already in
``Custom Playlists <year>`` to its home once its account folder has one, and
one in a mapped or a name home to another mapped home when its account
playlist changed folder (U1204, U1219), keeping its row, its pair, its rows and their order, on the
rehearsal rule. A twin anywhere else is left where a person put it.

Layer: modules.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Iterable, Mapping, Sequence, Set
from dataclasses import dataclass, field, replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from cratekit.acquire import match
from cratekit.cli.output import digest_of
from cratekit.core import config, convergence, rb_writer, session, tree_registry
from cratekit.core.cause import CratekitError, refuse
from cratekit.sync import pair_forget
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
    #: U1204. The top level folder a mapped home sits in, and its live row, or
    #: empty when the write makes it too. Both empty for any other folder.
    top: str = ""
    top_id: str = ""
    #: U1219. The word of ``outbound.twin_name_homes`` it is the home of, itself a
    #: top level folder perhaps not made yet, and the names of the mapped homes
    #: kept in it, which a twin may not take.
    word: str = ""
    inner: tuple[str, ...] = ()

    def identity(self) -> dict[str, Any]:
        shown = {"year": self.year, "name": self.name, "folder_id": self.folder_id, "why": self.why}
        # ONLY WHEN SET, so a year folder digests as it did before U1133.
        if self.account_folder:
            shown["account_folder"] = self.account_folder
        # NOR A FOLDER NO SETTING MAPS, so it digests as it did before U1204.
        if self.top:
            shown["top"] = {"name": self.top, "folder_id": self.top_id}
        # NOR ONE NO WORD NAMES (U1219).
        if self.word:
            shown["word"] = self.word
        return shown

    @property
    def where(self) -> str:
        """The folder as a screen names it, a mapped home under its top folder (U1204)."""
        return f"{self.top} / {self.name}" if self.top else self.name

    @property
    def key(self) -> str:
        """One folder of a plan: its row, or the year folder a write will make."""
        if self.top and not self.folder_id:
            return f"new:{(self.top, self.name)!r}"
        if self.word and not self.folder_id:
            # U1219. A MAPPED HOME'S TOP FOLDER TOO, made once for both.
            return f"top:{self.name}"
        return self.folder_id or f"new:{self.name}"

    def refuses(self, name: str) -> str:
        """Why a twin of ``name`` cannot go in this home, as the plan read it, or ``""``."""
        from cratekit.sync import removed

        if name in self.held:
            return f"{self.where!r} already holds a playlist named {name!r}"
        key = removed.shadow_key(name)
        if any(removed.shadow_key(one) == key for one in self.inner):
            # U1219. ELSE THE MAPPED HOME is a name two nodes answer to.
            return (
                f"{name!r} is the name of the folder outbound.twin_homes keeps in "
                f"{self.where!r}"
            )
        return ""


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
    #: U1204. The favourites playlist's name: a mapped top folder holding it is
    #: Cratekit's own.
    favorites: str = ""
    #: U1239. The top folders ``outbound.twin_homes`` and ``outbound.twin_name_homes``
    #: name, which are homes of twins and no working folder.
    mapped: tuple[str, ...] = ()

    def working(self, above: Sequence[tuple[str, str]]) -> bool:
        """Whether the folders above a playlist, ``(row, name)`` nearest first, are a working folder's (U1239).

        A WORKING FOLDER is a top level folder of the person's own, a keep folder
        among them. A Cratekit tree wherever it hangs, a twins' year folder, another
        app's folder and a folder a home setting names are not, nor is the root.
        """
        from cratekit.sync import removed

        if not above:
            return False
        node, name = above[-1]
        return not (
            _not_the_persons(node, name, self)
            or any(row in self.roots for row, _name in above)
            or any(removed.same_name(name, one) for one in self.mapped)
        )

    def lives_in(self, db: Any, playlist_id: str) -> tuple[str, str]:
        """Where a pair's rekordbox playlist lives, and why it lives nowhere (U1239).

        The first is its path when that is in a working folder, ``TOOLBOX / Warm Up
        Grooves``, and empty anywhere else. The second is set only when the playlist
        or a folder above it is gone, so a landing can say why it makes an INBOX one.
        """
        found = playlist_pair.read_playlist(db, playlist_id)
        if found is None or found.removed:
            return "", "the rekordbox playlist it is paired with is gone"
        if not found.plain:
            return "", f"{found.name!r}, which it is paired with in rekordbox, is no ordinary playlist"
        rows = [
            db.get_playlist(ID=node)
            for node in (playlist_id, *(node for node, _name in found.ancestors))
        ]
        top = str(getattr(rows[-1], "ParentID", None) or "")
        if any(row is None or rb_writer.node_removed(row) for row in rows) or (
            top and top not in rb_writer.ROOT_PARENT_SENTINELS
        ):
            return "", f"the folder that held {found.name!r}, its rekordbox playlist, is gone"
        if not self.working(found.ancestors):
            return "", ""
        return " / ".join([*(name for _node, name in reversed(found.ancestors)), found.name]), ""


def shut_for(cfg: config.Config, declared: Any, registry: Any) -> Shut:
    """The tops a twin never lands in, read from the taxonomy, the registry and the keep folders."""
    from cratekit.favorites import placement
    from cratekit.sync import pair_model

    roots, names = pair_model.generated_tops(declared, registry)
    return Shut(
        roots=roots, names=names, keep=tuple(cfg.library.keep_folders or ()),
        favorites=placement.source_name(declared),
        mapped=(*cfg.outbound.twin_homes.values(), *cfg.outbound.twin_name_homes.values()),
    )


def word_of(words: Mapping[str, str], name: str) -> str:
    """The word of ``outbound.twin_name_homes`` a playlist's name starts with, or ``""`` (U1219).

    Case is ignored and the next character is not a letter, so ``guest_12``
    starts with ``guest`` and ``Guesthouse`` does not. The old downloaded prefix
    is no part of the name, and of two words that both start it the longer wins.
    """
    text = unicodedata.normalize("NFC", twin_name(name)).strip().casefold()

    def starts(word: str) -> bool:
        folded = word.casefold()
        return text.startswith(folded) and not text[len(folded) : len(folded) + 1].isalpha()

    return max((one for one in words if starts(one)), key=len, default="")


@dataclass(frozen=True, slots=True)
class Worded:
    """One word of ``outbound.twin_name_homes``, its top folder and the mapped homes in there (U1219)."""

    word: str
    top: str
    inner: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Asked:
    """What decides one account playlist's home: its folder's title, or the word its name starts with."""

    title: str = ""
    twice: tuple[str, ...] = ()
    mapped: tuple[str, str] | None = None
    worded: Worded | None = None

    @property
    def nothing(self) -> bool:
        return not self.title and not self.twice and self.worded is None


@dataclass(frozen=True, slots=True)
class Places:
    """The account root folder that lists each account playlist directly, read once (U1133).

    ``by_account`` maps a playlist to its folder's title; ``twice`` one that
    two folders of different titles list, to both; ``unread`` says why the
    account could not be read, and then nothing is placed. ``mapped`` is
    ``outbound.twin_homes`` as it was read with (U1204), and ``absent`` each
    folder of it the account does not hold, renamed or deleted. ``words`` is
    ``outbound.twin_name_homes`` and ``names`` the account's current name of each
    playlist it was read for (U1219).
    """

    by_account: Mapping[str, str] = field(default_factory=dict)
    twice: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    unread: str = ""
    mapped: Mapping[str, str] = field(default_factory=dict)
    absent: tuple[str, ...] = ()
    words: Mapping[str, str] = field(default_factory=dict)
    names: Mapping[str, str] = field(default_factory=dict)
    #: U1219. Each playlist no pair holds in a year folder or a word's folder, its
    #: name to that folder: maybe a twin a run could not pair, never made twice.
    loose: Mapping[str, str] = field(default_factory=dict)

    def left(self, asked: Asked, name: str) -> str:
        """Why no twin of ``name`` is made while one no pair holds stands, or ``""`` (U1219).

        Read in every folder the word may have put it in, since the home and the
        year folder are looked in one at a time, and for a playlist a mapped
        folder homes over the word too.
        """
        if name not in self.loose or asked.worded is None and self.worded(name) is None:
            return ""
        return (
            f"{self.loose[name]!r} already holds a playlist named {name!r} that no pair "
            f"holds, which may be its twin; pair it by hand with crate sync pair, or "
            f"rename it, and the next run makes the twin"
        )

    def worded(self, name: str) -> Worded | None:
        """The word a name starts with, with its top folder, or None (U1219)."""
        from cratekit.sync import removed

        word = word_of(self.words, name)
        if not word:
            return None
        top = self.words[word]
        return Worded(
            word, top,
            tuple(one for one, over in self.mapped.items() if removed.same_name(over, top)),
        )

    def asked(self, account_id: str) -> Asked:
        """What decides this playlist's home (U1219): a mapped folder, then its name, then its folder.

        Listed in two folders, one of them mapped, it is still undecided.
        """
        title = self.by_account.get(account_id, "")
        twice = self.twice.get(account_id, ())
        entry = self.entry(title)
        worded = self.worded(self.names.get(account_id, ""))
        if worded is None or entry is not None or any(self.entry(one) for one in twice):
            return Asked(title, twice, entry)
        return Asked(title, (), None, worded)

    def entry(self, title: str) -> tuple[str, str] | None:
        """The mapped folder an account folder's title is, as ``(folder, top folder)``, or None (U1204)."""
        name = _mapped_name(self.mapped, title)
        return (name, self.mapped[name]) if name else None


def _mapped_name(mapped: Mapping[str, str], title: str) -> str:
    """The folder of ``outbound.twin_homes`` an account title is, matched as a keep folder is, or ``""``."""
    from cratekit.sync import removed

    return next((one for one in mapped if removed.same_name(one, title)), "")


def places(
    remote: Any, keys: Iterable[str], wanted: Iterable[str],
    mapped: Mapping[str, str] | None = None,
    *, words: Mapping[str, str] | None = None, names: Mapping[str, str] | None = None,
) -> Places:
    """Where the account files each ``wanted`` playlist, read only from a root folder that could be a home.

    ``keys`` is ``removed.root_keys`` of the library: a folder rekordbox's
    root names no node like is never read, nor a year folder, which filing
    fills and which holds hundreds. A folder ``mapped`` names is read whatever
    rekordbox's root holds, since its home may not be made yet (U1204).
    ``words`` is ``outbound.twin_name_homes`` and ``names`` the account's current
    names, which decide with no folder read (U1219).
    """
    from cratekit.sync import removed

    held = frozenset(keys)
    homes = dict(mapped or {})
    asked = frozenset(str(one) for one in wanted)
    found: dict[str, set[str]] = {}
    spoken = {"words": dict(words), "names": dict(names or {})} if words else {}
    if not asked and not homes:
        return Places(**spoken)
    there: set[str] = set()
    for folder_id, title in sorted(remote.folders().items()):
        text = str(title or "")
        named = _mapped_name(homes, text)
        there.add(named)
        if not asked or YEAR.fullmatch(text.strip()):
            continue
        if not named and removed.shadow_key(text) not in held:
            continue
        for playlist_id in remote.folder_playlists(folder_id):
            if str(playlist_id) in asked:
                found.setdefault(str(playlist_id), set()).add(text)
    return Places(
        by_account={key: next(iter(titles)) for key, titles in found.items() if len(titles) == 1},
        twice={key: tuple(sorted(titles)) for key, titles in found.items() if len(titles) > 1},
        mapped=homes,
        absent=tuple(one for one in homes if one not in there),
        **spoken,
    )


def current_names(cfg: config.Config) -> Mapping[str, str]:
    """Every playlist's name as the account lists it now, read only while a word is mapped (U1219)."""
    from cratekit.label import catalogue
    from cratekit.sync import playlists

    if not cfg.outbound.twin_name_homes:
        return {}
    return playlists.account_names(catalogue.resolve(cfg))


def account_places(
    cfg: config.Config, db: Any, remote: Any, wanted: Iterable[str], names: Mapping[str, str]
) -> Places:
    """:func:`places` by the configured settings, with what no pair holds while a word is mapped (U1219)."""
    from cratekit.modules.outbound import pairs
    from cratekit.sync import removed

    words = cfg.outbound.twin_name_homes
    found = places(
        remote, removed.root_keys(db), wanted, cfg.outbound.twin_homes, words=words, names=names
    )
    if not words:
        return found
    held = {str(one.rekordbox_id) for one in pairs.PairStore(cfg).all().values()}
    return replace(found, loose=_loose(db, held, words))


def _loose(db: Any, paired: Set[str], words: Mapping[str, str]) -> dict[str, str]:
    """Every playlist no pair holds directly in a year folder or a word's folder, by name (U1219)."""
    from cratekit.sync import pair_discover, removed

    live = [row for row in db.get_playlist() if not rb_writer.node_removed(row)]
    tops = {
        str(row.ID): str(row.Name or "")
        for row in live
        if rb_writer.is_folder(row)
        and str(row.ParentID or "") in rb_writer.ROOT_PARENT_SENTINELS
        and (
            pair_discover.TWIN_FOLDER.fullmatch(str(row.Name or ""))
            or any(removed.same_name(row.Name, top) for top in words.values())
        )
    }
    return {
        str(row.Name or ""): tops[str(row.ParentID)]
        for row in live
        if str(row.ParentID) in tops and not rb_writer.is_folder(row) and str(row.ID) not in paired
    }


def read_places(
    cfg: config.Config, db: Any, wanted: Iterable[str], names: Mapping[str, str] | None = None
) -> Places:
    """:func:`places` off the account, or why it could not be read, which places nothing.

    The landing's read (U1133): no stored session, a provider not reached or
    any refusal of the account lands every twin in its year folder as before.
    ``names`` is the account's listing when the caller holds it (U1219).
    """
    from cratekit.modules.outbound import account

    asked = tuple(wanted)
    if not asked:
        return Places()
    try:
        return account_places(
            cfg, db, account.resolve(cfg), asked, current_names(cfg) if names is None else names
        )
    except CratekitError as exc:
        return Places(unread=exc.cause.message)


#: The words a refused home is said in, after the folder's name.
NOT_A_HOME = "so no twin is made in it"


def _one_named(
    db: Any, found: Sequence[tuple[str, str]], title: str, *, holder: str, at: str
) -> tuple[str, str, str]:
    """The one folder ``title`` names among ``found``, as ``(row, name, why not)``, each empty when none.

    ``holder`` is where ``found`` was looked for and ``at`` where a node of it
    sits, as the screen says them.
    """
    if not found:
        return "", "", ""
    if len(found) > 1:
        return "", "", (
            f"{holder} holds {len(found)} nodes named like {title!r} ("
            + ", ".join(f"{name!r} row {node}" for node, name in found)
            + "), so which one is its home is not something a name decides"
        )
    from cratekit.sync import removed

    node, name = found[0]
    if not removed.same_name(name, title):
        return "", "", (
            f"{holder} holds {name!r}, one invisible mark from {title!r}, so it is "
            f"not read as that folder"
        )
    row = db.get_playlist(ID=node)
    if row is None or not rb_writer.is_folder(row):
        return "", "", f"rekordbox's {name!r} {at} is a playlist, not a folder"
    return node, name, ""


def _not_the_persons(node: str, name: str, shut: Shut) -> bool:
    """Whether a top level folder is one of Cratekit's trees, a twins' folder or another app's."""
    from cratekit.core import active_taxonomy
    from cratekit.sync import pair_discover

    # BY NAME, since the folder may not be made yet.
    root = SimpleNamespace(ID=node, Name=name, ParentID="root", Attribute=1)
    return bool(
        node in shut.roots
        or name in shut.names
        or pair_discover.TWIN_FOLDER.fullmatch(name)
        or active_taxonomy.foreign_roots_in([root])
    )


def _shut_why(node: str, name: str, shut: Shut) -> str:
    """Why a top level folder is never a twin's home, by its row or its name, or ``""``."""
    from cratekit.sync import removed

    if _not_the_persons(node, name, shut):
        return (
            f"rekordbox's {name!r} is one of Cratekit's trees, a twins' folder or another "
            f"app's folder, {NOT_A_HOME}"
        )
    if any(removed.same_name(name, one) for one in shut.keep):
        return f"rekordbox's {name!r} is a keep folder (library.keep_folders), {NOT_A_HOME}"
    return ""


def home_of(
    db: Any, account_folder: str, *, shut: Shut, year: str | int,
    mapped: tuple[str, str] | None = None, worded: Worded | None = None,
) -> tuple[Folder | None, str]:
    """The rekordbox folder a twin of a playlist in ``account_folder`` lands in, or None and why not.

    U1133. The account folder's title is matched to one live node at
    rekordbox's root as a keep folder is (``removed.root_named``): case and
    inner spaces count. None with no reason is not a home, as most are, an
    account year folder or a name rekordbox's root does not hold; None with
    a reason is a folder the screen names, and the twin goes to its year's.

    U1204. ``mapped`` is the folder's entry of ``outbound.twin_homes``
    (:meth:`Places.entry`) and wins: its home is the folder of its name in
    the top folder it names, either of them perhaps not made yet.

    U1219. ``worded`` is the word the playlist's name starts with, and its home
    the top folder that word names, whatever ``account_folder`` is, unless
    ``mapped`` is given. :meth:`Places.asked` answers all three.
    """
    from cratekit.sync import removed

    if worded is not None and mapped is None:
        return _word_home(db, worded, shut=shut, year=year)
    title = str(account_folder or "")
    if not title.strip() or YEAR.fullmatch(title.strip()):
        return None, ""
    if mapped is not None:
        return _mapped_home(db, *mapped, shut=shut, year=year)
    node, name, why = _one_named(
        db, removed.root_named(db, title), title, holder="rekordbox's root", at="at the root"
    )
    if why or not node:
        return None, why
    why = _shut_why(node, name, shut)
    if why:
        return None, why
    return (
        Folder(
            year=str(year), name=name, folder_id=node, held=_live_children(db, node),
            account_folder=title,
        ),
        "",
    )


def _mapped_home(
    db: Any, name: str, top: str, *, shut: Shut, year: str | int
) -> tuple[Folder | None, str]:
    """The folder ``name`` in the top folder ``top``, found or to be made, or None and why not (U1204).

    THE TOP IS REFUSED BY ITS NAME TOO, so a tree or a keep folder rekordbox
    does not hold yet is never made as a twins' folder.
    """
    folder = _find_mapped(db, name, top, year)
    why = _shut_why(folder.top_id, top, shut) or _marked_why(name, top, shut) or folder.why
    if not why and folder.folder_id and folder.folder_id in shut.roots:
        why = f"rekordbox's {folder.where!r} is one of Cratekit's trees, {NOT_A_HOME}"
    if not why and shut.favorites:
        # EITHER FOLDER HOLDING THEM is the favourites' own.
        if folder.top_id and shut.favorites in _live_children(db, folder.top_id):
            why = f"rekordbox's {top!r} holds the favourites Cratekit keeps, {NOT_A_HOME}"
        elif shut.favorites in folder.held:
            why = f"rekordbox's {folder.where!r} holds the favourites Cratekit keeps, {NOT_A_HOME}"
    return (None, why) if why else (folder, "")


def _word_home(
    db: Any, worded: Worded, *, shut: Shut, year: str | int
) -> tuple[Folder | None, str]:
    """The top folder a word names, found or to be made, or None and why not (U1219).

    Refused by its name too, as a mapped home's top is (:func:`_mapped_home`).
    """
    top = worded.top
    folder = _find_worded(db, worded.word, top, year)
    why = (
        _shut_why(folder.folder_id, top, shut)
        or _marked_why(worded.word, top, shut, "outbound.twin_name_homes")
        or folder.why
    )
    if not why and shut.favorites and shut.favorites in folder.held:
        why = f"rekordbox's {top!r} holds the favourites Cratekit keeps, {NOT_A_HOME}"
    return (None, why) if why else (replace(folder, inner=worded.inner), "")


def _find_worded(db: Any, word: str, top: str, year: str | int) -> Folder:
    """A name home as the database holds it: the one live top folder, none, or why not (U1219)."""
    from cratekit.sync import removed

    folder = Folder(year=str(year), name=top, word=word)
    node, _name, why = _one_named(
        db, removed.root_named(db, top), top, holder="rekordbox's root", at="at the root"
    )
    if why or not node:
        return replace(folder, why=why)
    return replace(folder, folder_id=node, held=_live_children(db, node))


def _marked_why(name: str, top: str, shut: Shut, setting: str = "outbound.twin_homes") -> str:
    """Why a mapped name an invisible mark hides something in is no folder to make, or ``""`` (U1204)."""
    from cratekit.sync import removed

    if not removed.shadow_key(name) or not removed.shadow_key(top):
        return f"{setting} names {name!r} under {top!r}, a name nothing shows, {NOT_A_HOME}"
    near = next(
        (one for one in (*shut.keep, *sorted(shut.names))
         if removed.shadow_key(one) == removed.shadow_key(top)),
        "",
    )
    return f"{top!r} is one invisible mark from {near!r}, {NOT_A_HOME}" if near else ""


def _find_mapped(db: Any, name: str, top: str, year: str | int) -> Folder:
    """A mapped home as the database holds it: both folders, the top alone, neither, or why not (U1204)."""
    from cratekit.sync import removed

    folder = Folder(year=str(year), name=name, account_folder=name, top=top)
    node, _name, why = _one_named(
        db, removed.root_named(db, top), top, holder="rekordbox's root", at="at the root"
    )
    if why or not node:
        return replace(folder, why=why)
    folder = replace(folder, top_id=node)
    inner, _name, why = _one_named(
        db, removed.named_in(db, node, name), name, holder=f"rekordbox's {top!r}", at=f"in {top!r}"
    )
    if why or not inner:
        return replace(folder, why=why)
    return replace(folder, folder_id=inner, held=_live_children(db, inner))


def twice_said(titles: Sequence[str]) -> str:
    """Why a playlist two account folders list has no home (U1133)."""
    return (
        f"the account lists it in {len(titles)} folders ("
        + ", ".join(repr(one) for one in titles)
        + "), so which one is its home is not something a name decides"
    )


def settle(
    name: str, home: Folder | None, home_why: str, year: Callable[[], Folder],
    taken: dict[str, set[str]], loose: str = "",
) -> tuple[Folder, str, str]:
    """Where one twin goes: ``(folder, why it is left, why its home is not it)`` (U1133).

    ``loose`` is :meth:`Places.left`'s answer, and leaves it (U1219).

    Its home when it has one that can take its name, else its year folder,
    so a home already holding the name never costs the twin it would have
    had before U1133; :func:`place` then decides in the year folder.
    """
    if loose:
        return home or year(), loose, ""
    if home is not None:
        names = taken.setdefault(home.key, set())
        refused = home.refuses(name)
        if name and not refused and name not in names:
            names.add(name)
            return home, "", ""
        if name:
            home_why = refused or f"{home.where!r} already holds a playlist named {name!r}"
    folder = year()
    return folder, place(name, folder, taken.setdefault(folder.key, set())), home_why


def _refind(db: Any, folder: Folder) -> Folder:
    """The folder as the database holds it now, by the rule that found it."""
    if folder.word:
        return _find_worded(db, folder.word, folder.name, folder.year)
    if not folder.account_folder:
        return find_folder(db, folder.year)
    if folder.top:
        return _find_mapped(db, folder.name, folder.top, folder.year)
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


def _stands(now: Folder, planned: Folder) -> bool:
    """Whether a folder read again is the one the plan found, its rows and its answer (U1204)."""
    return (now.folder_id, now.top_id, now.why) == (planned.folder_id, planned.top_id, planned.why)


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

        ``asked`` is the track as the job that owns it froze it
        (:meth:`track_rows.TrackRows.find`).
        """
        found = self.find(account_id, remote_id, str(said.get("isrc") or ""))
        if found or self.files is None:
            return found, ""
        return self.files.find(said, untitled=untitled, asked=asked)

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

    Or one in a mapped home whose account playlist is now in another (U1204).

    The playlist row moves, nothing else: its id, so its pair, and its
    memberships, so its rows and their order, are the ones it had.
    """

    account_id: str
    account_name: str
    playlist_id: str
    name: str
    #: The folder it sits in now, a year's or a mapped home (U1204).
    source_id: str
    source: str
    #: Its home, or for a move left the home it could not take.
    folder: Folder
    action: str = MOVE
    #: Its rows in order as the plan read them, which the move keeps.
    rows: tuple[str, ...] = ()
    why: str = ""
    #: U1204. The folders above it in a mapped or a name home (U1219), nearest
    #: first, as ``(row, name)``; empty for a twin in its year folder.
    above: tuple[tuple[str, str], ...] = ()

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
        return f"{self.source} / {self.name} to {self.folder.where} / {self.name}"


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


@dataclass(frozen=True, slots=True)
class _Seat:
    """Where a landed twin sits, a year folder, a mapped home or a name home (U1219), for
    the move's planner (U1204)."""

    found: playlist_pair.Playlist
    folder_id: str
    source: str
    year: str = ""
    above: tuple[tuple[str, str], ...] = ()
    #: Why the folder it sits in is not one a name decides, and then it is left.
    why: str = ""


def _seat(db: Any, playlist_id: str, where: Places, account_name: str) -> _Seat | None:
    """Where a twin a move may take sits, or None for one anywhere else, which is left alone (U1204).

    Directly in a top folder is a name home (U1219) only when that is where its
    account name, or its own, puts it: any other twin there a person put there.
    """
    mapped = where.mapped
    yearly = _in_year_folder(db, playlist_id)
    if yearly is not None:
        found, folder_id, year = yearly
        return _Seat(found, folder_id, folder_name(year), year=year)
    found = playlist_pair.read_playlist(db, playlist_id) if mapped else None
    if found is None or found.removed or not found.plain or len(found.ancestors) not in (1, 2):
        return None
    from cratekit.sync import removed

    if len(found.ancestors) == 1:
        ((node, title),) = found.ancestors
        one = next(
            (one for one in map(where.worded, (account_name, found.name))
             if one is not None and removed.same_name(one.top, title)),
            None,
        )
        if one is None:
            return None
        here = _find_worded(db, one.word, one.top, "")
        if not here.why and here.folder_id != node:
            return None
        return _Seat(found, node, here.name, above=found.ancestors, why=here.why)
    (inner_id, inner), (_top_id, top) = found.ancestors
    name = _mapped_name(mapped, inner)
    if not name or not removed.same_name(mapped[name], top):
        return None
    here = _find_mapped(db, name, mapped[name], "")
    if not here.why and here.folder_id != inner_id:
        return None
    return _Seat(found, inner_id, here.where, above=found.ancestors, why=here.why)


def plan_moves(
    db: Any, held: Mapping[str, Any], where: Places, shut: Shut, made: Sequence[Twin] = ()
) -> tuple[Move, ...]:
    """Every twin a pair marks whose folder is not its home now, as a move or left with why.

    ``held`` is the pair store's pairs by account id; only a ``twin`` pair
    whose playlist sits directly in its year's folder is read, or in a mapped
    home (U1204), which it leaves only for another. One whose account folder
    is no home, silently, stays where it is, and so does one a person moved
    to any other folder. ``made`` is the twins the same write makes, whose names
    are taken in their homes (U1219). A playlist in a year folder whose name
    starts with a mapped word and that no twin's pair holds is left and named.
    """
    planned: list[Move] = []
    taken: dict[str, set[str]] = {}
    for one in made:
        taken.setdefault(one.folder.key, set()).add(one.name)
    homes: dict[tuple[Asked, str], tuple[Folder | None, str]] = {}
    for account_id, pair in sorted(held.items()):
        if not getattr(pair, "twin", False):
            continue
        asked = where.asked(account_id)
        title, twice, entry = asked.title, asked.twice, asked.mapped
        if asked.nothing:
            continue
        sits = _seat(db, str(pair.rekordbox_id), where, where.names.get(account_id, ""))
        if sits is None:
            continue
        found, year = sits.found, sits.year
        if sits.above and entry is None and not twice:
            # U1204. FROM ONE MAPPED HOME TO ANOTHER ALONE, and from a name
            # home to a mapped one (U1219).
            continue
        if twice:
            folder, why = None, twice_said(twice)
        else:
            if (asked, year) not in homes:
                homes[(asked, year)] = home_of(
                    db, title, shut=shut, year=year, mapped=entry, worded=asked.worded
                )
            folder, why = homes[(asked, year)]
        if folder is None and not why:
            continue
        if folder is not None and folder.folder_id == sits.folder_id:
            continue
        rows = tuple(dict.fromkeys(row.content_id for row in found.rows))
        common = {
            "account_id": account_id,
            "account_name": str(getattr(pair, "name", "") or ""),
            "playlist_id": found.playlist_id,
            "name": found.name,
            "source_id": sits.folder_id,
            "source": sits.source,
            "rows": rows,
            "above": sits.above,
        }
        if folder is None or sits.why:
            unplaced = (
                Folder(year=year, name=asked.worded.top, word=asked.worded.word)
                if asked.worded is not None
                else Folder(
                    year=year, name=entry[0] if entry else title or twice[0],
                    top=entry[1] if entry else "",
                )
            )
            planned.append(Move(**common, folder=unplaced, action=LEFT, why=why or sits.why))
            continue
        names = taken.setdefault(folder.key, set())
        refused = folder.refuses(found.name)
        if refused or found.name in names:
            refused = refused or f"{folder.where!r} already holds a playlist named {found.name!r}"
            planned.append(
                Move(
                    **common, folder=folder, action=LEFT,
                    why=(
                        f"{refused}, so it stays where it is; rename one and the next run "
                        f"moves it"
                    ),
                )
            )
            continue
        names.add(found.name)
        planned.append(Move(**common, folder=folder))
    if where.words:
        planned.extend(_untwinned(db, held, where))
    return tuple(planned)


def _untwinned(db: Any, held: Mapping[str, Any], where: Places) -> list[Move]:
    """Each playlist in a year folder a mapped word starts and no twin's pair holds, left with why (U1219)."""
    paired = {str(pair.rekordbox_id): bool(getattr(pair, "twin", False)) for pair in held.values()}
    left: list[Move] = []
    for row in sorted(db.get_playlist(), key=lambda one: str(one.ID)):
        playlist_id = str(row.ID)
        worded = where.worded(str(getattr(row, "Name", "") or ""))
        if worded is None or paired.get(playlist_id):
            continue
        sits = _in_year_folder(db, playlist_id)
        if sits is None:
            continue
        found, folder_id, year = sits
        left.append(
            Move(
                account_id="", account_name="", playlist_id=playlist_id, name=found.name,
                source_id=folder_id, source=folder_name(year), action=LEFT,
                folder=Folder(year=year, name=worded.top, word=worded.word),
                rows=tuple(dict.fromkeys(one.content_id for one in found.rows)),
                why=(
                    "its pair was made by hand, so it stays where it is; move it in "
                    "rekordbox by hand and its pair keeps it"
                    if playlist_id in paired
                    else "no pair holds it, so which account playlist it is the twin of is "
                    "not known and it stays where it is; pair it by hand with crate sync "
                    "pair, then move it in rekordbox"
                ),
            )
        )
    return left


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
    #: U1204. Folders ``outbound.twin_homes`` names that the account does not
    #: hold, said on the screen and never digested, since they change no item.
    absent: tuple[str, ...] = ()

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
    def new_folders(self) -> tuple[str, ...]:
        """Every folder the write makes, once each, a mapped home's top folder before it (U1204)."""
        rows: dict[str, str] = {}
        for one in (*self.made, *self.moved):
            folder = one.folder
            if folder.top and not folder.top_id:
                rows.setdefault(_top_key(folder), folder.top)
            if not folder.folder_id:
                rows.setdefault(folder.key, folder.where)
        return tuple(rows.values())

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
    return Backfill(
        twins=twins, paired=len(listed) - len(wanted), absent=(places or Places()).absent
    )


def _empty(misses: Sequence[Miss], *, short: bool) -> str:
    """Why a twin of no track is left: its first misses with their reasons, or none
    listed, a listing the account served short never read as an empty playlist."""
    if not misses:
        return f"{EMPTY}, since the account " + (
            "withheld the playlist's tracks this time" if short else "lists none on the playlist"
        )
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
    homes: dict[tuple[Asked, str], tuple[Folder | None, str]] = {}
    where = places or Places()
    taken: dict[str, set[str]] = {}
    twins: list[Twin] = []
    for year, account_id, account_name in wanted:
        by = where.asked(account_id)
        if (by, year) not in homes:
            homes[(by, year)] = home_of(
                db, by.title, shut=shut, year=year, mapped=by.mapped, worded=by.worded
            )
        home, home_why = homes[(by, year)]
        if by.twice:
            home, home_why = None, twice_said(by.twice)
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
            listing = intake_cli.list_playlist_readable(
                found, account_id, again="run crate sync twins again"
            )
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
            folder, why, home_why = settle(
                name, home, home_why, the_year, taken, where.left(by, name)
            )
        else:
            folder, why = home or the_year(), _empty(misses, short=listing.short is not None)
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
            "folder": one.folder.where,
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
            "to": move.folder.where,
            "id": move.playlist_id,
            "tracks": len(move.rows),
        }
        if move.action == MOVE and not move.folder.folder_id:
            entry["folder_made"] = True
        if move.why:
            entry["why"] = move.why
        items.append(entry)
    made = planned.made
    totals: dict[str, Any] = {
        "count": len(items),
        "twins": len(made),
        "left": len(planned.left),
        "folders_made": len(planned.new_folders),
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
                f"{one.folder.where} / {one.name}: {len(one.rows)} track(s)"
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
    # ONLY FOR A MAPPED OR A NAME HOME (U1204, U1219), so any other screen reads as before.
    if any(one.folder.top or one.folder.word for one in (*made, *planned.moved)) and planned.new_folders:
        shown["folders to make"] = "; ".join(planned.new_folders)
    if planned.absent:
        shown["not on the account"] = absent_said(planned.absent)
    return shown


def absent_said(absent: Sequence[str]) -> str:
    """The mapped account folders the account does not hold, and what becomes of their twins (U1204)."""
    return (
        f"the account holds no root folder named {', '.join(repr(one) for one in absent)}, which "
        "outbound.twin_homes names, so no twin is moved for it and each stays where it is; "
        f"name the folder in the setting as the account does"
    )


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
    inside: Mapping[str, str] | None = None,
) -> list[str]:
    """Every difference between two readings that the twins made and moved do not explain.

    ``folders`` maps each folder row made to its name, ``playlists`` each
    playlist row made to ``(name, parent row, content rows)``, ``moved``
    each twin moved to its home (U1133) to that folder's row, and ``inside``
    each folder row made in a top folder (U1204) to that top's row. Empty means
    confined. PURE, so every branch is testable. It explains only:

    * no content row or existing membership changes;
    * the playlist rows added are exactly those made, live and well placed;
    * a moved row changes only its parent, to its home, its position and
      bookkeeping, and stays a live plain playlist of its name;
    * an existing playlist row changes only bookkeeping, and only beside a
      folder made at the top level or in a top folder, inside a folder a twin
      was made in, or inside a folder a twin left or joined;
    * every membership added is live and puts a planned row in its twin.
    """
    moves = dict(moved or {})
    within = dict(inside or {})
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
        parent = "" if row is None else str(row[parent_at] or "")
        placed = (
            parent == within[key] if key in within else parent in rb_writer.ROOT_PARENT_SENTINELS
        )
        if (
            row is None
            or str(row[name_at]) != name
            or not placed
            or row[marker_at]
            or int(row[kind_at] or 0) != 1
        ):
            kind = f"folder in {within[key]!r}" if key in within else "top level folder"
            violations.append(
                f"the {rb_writer.PLAYLIST_TABLE} row {key!r} is not a live {kind} named {name!r}"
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
    beside_top = any(key not in within for key in folders)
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
    inside: Mapping[str, str] | None = None,
) -> None:
    """Refuse, before the commit, a change the twins made and moved do not explain, read from SQL."""
    db.session.flush()
    violations = addition_violations(
        before, rb_writer.node_tables(db), folders=folders, playlists=playlists, moved=moved,
        inside=inside,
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
    #: U1204. The row of each folder made, by :attr:`Folder.key`.
    folder_rows: Mapping[str, str] = field(default_factory=dict)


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
        if not _stands(now, one.folder):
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


def _still_seated(db: Any, one: Move) -> playlist_pair.Playlist | None:
    """The moving twin if it still sits where the plan read it, under the same rows, or None."""
    if not one.above:
        sits = _in_year_folder(db, one.playlist_id)
        return sits[0] if sits is not None and sits[1] == one.source_id else None
    found = playlist_pair.read_playlist(db, one.playlist_id)
    if found is None or found.removed or not found.plain or found.ancestors != one.above:
        return None
    return found


def recheck_moves(db: Any, moves: Sequence[Move]) -> None:
    """Refuse a move whose twin, rows or home moved since the plan was approved (U1133)."""
    homes: dict[str, Folder] = {}
    for one in moves:
        found = _still_seated(db, one)
        if found is None or found.name != one.name:
            raise _stale(
                f"the twin {one.name!r} is no longer in {one.source!r} as the approved plan "
                f"read it, so nothing was written",
                playlist=one.playlist_id,
            )
        if tuple(dict.fromkeys(row.content_id for row in found.rows)) != one.rows:
            raise _stale(
                f"the twin {one.name!r} holds other rows than the approved plan read, so "
                f"nothing was written",
                playlist=one.playlist_id,
            )
        now = homes.get(one.folder.key)
        if now is None:
            now = homes[one.folder.key] = _refind(db, one.folder)
        if not _stands(now, one.folder):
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


def _top_key(folder: Folder) -> str:
    """A mapped home's top folder among the folders one write makes (U1204)."""
    return f"top:{folder.top}"


def _folder_row(db: Any, folder: Folder, rows: dict[str, Any], made: dict[str, _MadeFolder]) -> Any:
    """The folder's row, found or made once in the open transaction, its top folder made before it.

    ``rows`` keeps each by its key and ``made`` each row made, by its id.
    """
    row = rows.get(folder.key)
    if row is not None:
        return row
    if folder.folder_id:
        row = db.get_playlist(ID=folder.folder_id)
    else:
        top = None
        if folder.top:
            top = rows.get(_top_key(folder))
            if top is None and folder.top_id:
                top = db.get_playlist(ID=folder.top_id)
            elif top is None:
                top = db.create_playlist_folder(folder.top)
                made[str(top.ID)] = _MadeFolder(folder.top, folder.top)
            rows[_top_key(folder)] = top
        row = db.create_playlist_folder(folder.name, parent=top)
        made[str(row.ID)] = _MadeFolder(
            folder.name, folder.where, parent=str(top.ID) if top is not None else ""
        )
    rows[folder.key] = row
    return row


@dataclass(frozen=True, slots=True)
class _MadeFolder:
    """One folder a write made: its name, as a screen names it, and the folder it is in, if any (U1204)."""

    name: str
    where: str
    parent: str = ""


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
    folders_made: dict[str, _MadeFolder] = {}
    folder_rows: dict[str, Any] = {}
    moved: dict[str, str] = {}
    added = 0
    with session.assert_gates(
        cfg, workflow=WORKFLOW, analysis_roots=watched, keep=session.Keep.RECORD
    ) as gates:
        record, capture = trees.attached_capture(gates, cfg, db)
        with rb_writer.commit_witness(db) as witness:
            try:
                planned_rows: dict[str, tuple[str, str, frozenset[str]]] = {}
                for one in made_twins:
                    parent = _folder_row(db, one.folder, folder_rows, folders_made)
                    db.session.flush()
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
                    home = _folder_row(db, one.folder, folder_rows, folders_made)
                    db.session.flush()
                    rb_writer.move_playlist_node(db, db.get_playlist(ID=one.playlist_id), home)
                    moved[one.playlist_id] = str(home.ID)
                assert_confined(
                    db, before,
                    folders={key: one.name for key, one in folders_made.items()},
                    playlists=planned_rows, moved=moved,
                    inside={key: one.parent for key, one in folders_made.items() if one.parent},
                )
                # READ HERE, since the commit expires the rows.
                rows_of = {key: str(row.ID) for key, row in folder_rows.items()}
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
                folder=one.folder.where,
                playlist_id=playlist_id,
                read_back=playlist_pair.members(db, playlist_id),
                parent_id=_parent_of(db, playlist_id),
            )
            for one, playlist_id in created
        ),
        folders_made=tuple(one.where for one in folders_made.values()),
        session_id=session_id,
        added=added,
        moved=tuple(
            Made(
                account_id=one.account_id,
                name=one.name,
                folder=one.folder.where,
                playlist_id=one.playlist_id,
                read_back=playlist_pair.members(db, one.playlist_id),
                parent_id=_parent_of(db, one.playlist_id),
            )
            for one in moving
        ),
        folder_rows=rows_of,
    )


def _parent_of(db: Any, playlist_id: str) -> str:
    found = playlist_pair.read_playlist(db, playlist_id)
    return found.ancestors[0][0] if found is not None and found.ancestors else ""


def _row_of(written: Written, folder: Folder) -> str:
    """The row a planned folder has after the write, the one found or the one made."""
    return folder.folder_id or written.folder_rows.get(folder.key, "")


def assert_read_back(planned: Backfill, written: Written) -> None:
    """Refuse an answer the database does not hold: each twin's rows, in the account's order."""
    by_account = {one.account_id: one for one in planned.made}
    # U1133. EACH IN THE FOLDER PLANNED, by its row: one that was there, or the
    # one this write made (U1204).
    wrong: list[str] = []
    for made in written.twins:
        one = by_account[made.account_id]
        wanted = list(one.rows)
        read = list(dict.fromkeys(row.content_id for row in made.read_back))
        if read != wanted:
            wrong.append(f"{made.folder} / {made.name}: {len(read)} read, {len(wanted)} planned")
        if not made.parent_id or made.parent_id != _row_of(written, one.folder):
            wrong.append(f"{made.folder} / {made.name}: read in row {made.parent_id or 'none'}")
    # U1133. A MOVED TWIN READS BACK IN ITS HOME, its rows and order as they were.
    moves = {one.playlist_id: one for one in planned.moved}
    for made in written.moved:
        one = moves[made.playlist_id]
        read = tuple(dict.fromkeys(row.content_id for row in made.read_back))
        home = _row_of(written, one.folder)
        if not made.parent_id or made.parent_id != home or read != one.rows:
            wrong.append(
                f"{one.source} / {one.name} moved to {made.folder}: read in row "
                f"{made.parent_id or 'none'} with {len(read)} track(s), planned in row "
                f"{home or 'none'} with {len(one.rows)}"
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
    # U1220. Which database those rows are of, so an older one put back is told from it. BEFORE THE
    # RECORDS, since the first to see one put back lets go of what is recorded by then (R-3308).
    pair_forget.remember(cfg, [made.account_id for made in written.twins])
    for made in written.twins:
        one = by_account[made.account_id]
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
    #: U1204. The mapped folders the account does not hold, said as ``unread`` is.
    absent: tuple[str, ...] = ()
    #: U1239. Its path when it is made in a working folder, so its account playlist
    #: gets no INBOX playlist, which the landing's plan digests.
    lives: str = ""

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
        where = f"{self.folder.where} / {self.name}"
        return f"{where} ({self.home_why})" if self.home_why else where


def plan_landing(
    db: Any,
    accounts: Sequence[tuple[str, str]],
    *,
    year: str | int,
    paired: Iterable[str],
    places: Places | None = None,
    shut: Shut | None = None,
    unread: str = "",
) -> tuple[LandingTwin, ...]:
    """The twin of each ``(account id, name)`` a landing brings tracks of.

    An already paired playlist gets none: its next ``sync pair`` brings the
    new rows through the landing's record (U128). Each goes to its home when
    ``places`` names one (U1133, :func:`home_of`), else to the year folder.
    ``unread`` says why the pairs could not be read, and then none is made,
    since a second twin could not be told from a first (U1239).
    """
    if unread:
        folder = Folder(year=str(year), name=folder_name(year))
        return tuple(
            LandingTwin(account_id, name, twin_name(name), folder, LEFT, why=unread)
            for account_id, name in accounts
        )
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

    homes: dict[Asked, tuple[Folder | None, str]] = {}
    taken: dict[str, set[str]] = {}
    planned: list[LandingTwin] = []
    for account_id, account_name in wanted:
        name = twin_name(account_name)
        by = where.asked(account_id)
        if by not in homes:
            homes[by] = home_of(
                db, by.title, shut=stop, year=year, mapped=by.mapped, worded=by.worded
            )
        home, home_why = homes[by]
        if by.twice:
            home, home_why = None, twice_said(by.twice)
        folder, why, home_why = settle(
            name, home, home_why, the_year, taken, where.left(by, name)
        )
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
                absent=where.absent,
                # A MAPPED HOME IS NONE, and a year folder by its name (U1239).
                lives=(
                    f"{folder.name} / {name}"
                    if not why and folder.folder_id and not folder.top
                    and stop.working([(folder.folder_id, folder.name)])
                    else ""
                ),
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
        if not _stands(now, folder):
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
    no twin. Each goes in its own folder (U1133), the year folder or a mapped
    home (U1204) or a name home (U1219) made once when absent. Nothing is committed here, the
    landing's guarded commit carries it.
    """
    made = [one for one in planned if one.action == CREATE and rows.get(one.account_id)]
    parents: dict[str, Any] = {}
    written: list[LandedTwin] = []
    for one in made:
        folder = one.folder
        parent = _folder_row(db, folder, parents, {})
        playlist = db.create_playlist(one.name, parent=parent)
        count = len(rb_writer.add_memberships(db, playlist, rows[one.account_id]))
        written.append(
            LandedTwin(
                account_id=one.account_id,
                account_name=one.account_name,
                name=one.name,
                folder=folder.where,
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
    "absent_said", "account_places", "addition_violations", "assert_confined", "assert_read_back", "candidates",
    "current_names", "facts",
    "find_folder", "folder_name", "home_of", "matched", "pair_backfilled", "pair_landed",
    "plan_landing", "plan_moves", "payload", "place", "places", "plan_backfill", "read_library",
    "read_places", "recheck", "recheck_landing", "recheck_moves", "shut_for", "twice_said",
    "twin_name", "word_of", "write", "write_landing"
]
