"""Each mirrored folder and playlist tied to the ledger record it mirrors, by rekordbox node first (U1160).

A NODE ID FIRST, A NAME ONLY WHERE NO ID DECIDES. rekordbox keeps a folder's and
a playlist's node id through a rename, so the record holding the id a library
node carries is that node's mirror, under whatever name the node carries now. A
record with no id, or one whose id the library no longer holds (deleted, and
perhaps made again under the name), ties by its name, as every record did
before; a record whose id another live node carries is that node's, so a node
of the record's old name ties none this run and is mirrored once the rename
lands. INBOX reads no node ids, so INBOX and its batches tie by name as before.

TWO RECORDS OF ONE NODE TIE NONE, and neither do two folders swapping names:
which record is the mirror is not something a name decides. Each is refused
with its folder, named, and nothing is planned for it. A rename onto the name
or title of a record no live node takes (one deleted in rekordbox) ties by that
name, as every record did before, and the node's own record is left, named,
its node id cleared so the next run ties the same way.

A RENAME REKEYS THE RECORD and keeps the name the account still carries,
``account_name`` on a folder and ``account_title`` on a playlist, so every
reader of the run reads rekordbox's name, and the plan renames the account's
until an apply reads the new one back.

Reads only; :meth:`Tie.record` is the one write, the ledger's.

Layer: modules.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

from cratekit.core import config
from cratekit.core.cause import Cause, Scope, refuse
from cratekit.modules.outbound import ledger
from cratekit.modules.outbound.mirror import AMBIGUOUS_REASON

_ORIGIN = ("outbound", "mirror_tie")


@dataclass(frozen=True, slots=True)
class Tie:
    """One library folder and the ledger record it mirrors, ``was`` ``""`` for none."""

    name: str
    was: str = ""
    node_id: str = ""
    #: The record as the library names it now, or ``None`` for a folder with none.
    record: ledger.MirrorFolder | None = None
    #: Each playlist's title now to the title its record is keyed by in the ledger.
    titles: Mapping[str, str] = field(default_factory=dict)

    #: Whether recording the tie changes the ledger: a rename, or a node id given.
    changed: bool = False
    #: Each playlist title whose record a rename onto a deleted one's title left (U1160).
    displaced: tuple[str, ...] = ()
    #: Each folder record a rename onto a deleted one's name left, with the
    #: account name it carries, its node id cleared.
    clears: tuple[tuple[str, str], ...] = ()

    def record_in(self, cfg: config.Config) -> None:
        """Rekey the record to rekordbox's names and give it its node ids, in one write.

        Idempotent: a record already so keyed is left as it is.
        """
        held = self.record
        if held is None or not self.changed:
            return
        for key, carried in self.clears:
            ledger.rekey_mirror(cfg, key, key, node_id="", account_name=carried, playlists={})
        ledger.rekey_mirror(
            cfg, self.was, self.name, node_id=held.node_id, account_name=held.account_name,
            playlists={
                then: (now, held.playlists[now].remote_id, held.playlists[now].node_id,
                       held.playlists[now].account_title)
                for now, then in (*self.titles.items(), *((one, one) for one in self.displaced))
            },
        )


@dataclass(frozen=True, slots=True)
class Tied:
    """Every library folder's tie, the ledger as the library names it, and what ties none."""

    #: The recorded mirrors keyed as the library names them now.
    view: dict[str, ledger.MirrorFolder] = field(default_factory=dict)
    ties: dict[str, Tie] = field(default_factory=dict)
    #: Each library folder that ties none, by its name, with why.
    refused: dict[str, Cause] = field(default_factory=dict)
    #: Every record a refused folder holds, which is never read as one the library left.
    claimed: frozenset[str] = frozenset()


def _ambiguous(name: str, message: str, step: str, **detail: Any) -> Cause:
    return refuse(
        AMBIGUOUS_REASON, f"{message}, so nothing was planned for {name!r}",
        steps=(step,), scope=Scope.SOURCE, origin=_ORIGIN, detail={"name": name, **detail},
    ).cause


def _holders(records: Iterable[tuple[str, str]]) -> dict[str, list[str]]:
    """Each node id to every key whose record holds it."""
    found: dict[str, list[str]] = {}
    for key, node_id in records:
        if node_id:
            found.setdefault(node_id, []).append(key)
    return found


def _pick(
    key: str, node_id: str, holders: Mapping[str, Sequence[str]], held: Any, live: frozenset[str]
) -> tuple[str | None, list[str]]:
    """The key a node ties to, ``""`` for none, or ``None`` with the keys that make it undecidable."""
    owners = list(holders.get(node_id, ())) if node_id else []
    if len(owners) > 1:
        return None, owners
    if owners:
        return owners[0], []
    if held is None:
        return "", []
    if not held.node_id or held.node_id not in live:
        return key, []
    # ITS RECORD IS ANOTHER LIVE NODE'S, which takes it this run.
    return None, [key]


def _titles(folder: Any, record: ledger.MirrorFolder) -> tuple[dict[str, str], tuple[str, ...]] | Cause:
    """Each playlist's title now to its record's title, and each record left; or why the folder ties none."""
    made = record.playlists
    live = frozenset(one.node_id for one in folder.playlists if one.node_id)
    holders = _holders((title, one.node_id) for title, one in made.items())
    titles: dict[str, str] = {}
    for source in folder.playlists:
        then, owners = _pick(source.name, source.node_id, holders, made.get(source.name), live)
        if then is None and len(owners) > 1:
            return _ambiguous(
                folder.name,
                f"the ledger records {len(owners)} mirrored playlists, "
                f"{', '.join(repr(one) for one in sorted(owners))}, for the one rekordbox "
                f"playlist now titled {source.name!r}",
                "remove the extra playlists on the account and their records, then run the mirror again",
                titles=sorted(owners),
            )
        if then:
            titles[source.name] = then
    # A RENAME ONTO A TITLE NO LIVE PLAYLIST TAKES ties by that title, as before,
    # and leaves the playlist's own record, so no record is ever written over.
    taken = set(titles.values())
    displaced: list[str] = []
    for now, then in sorted(titles.items()):
        if now != then and now in made and now not in taken:
            titles[now] = now
            displaced.append(then)
    return titles, tuple(displaced)


def _shown(was: str, now: str, carried: str) -> str:
    """The name the account still carries, ``""`` once it is rekordbox's."""
    shown = carried or was
    return "" if shown == now else shown


def _rekeyed(
    folder: Any, was: str, record: ledger.MirrorFolder, titles: Mapping[str, str], displaced: Sequence[str]
) -> ledger.MirrorFolder:
    nodes = {one.name: one.node_id for one in folder.playlists}
    moved = set(titles.values())
    playlists = {
        title: replace(one, node_id="") if title in displaced else one
        for title, one in record.playlists.items()
        if title not in moved
    }
    for now, then in titles.items():
        one = record.playlists[then]
        playlists[now] = replace(
            one, name=now, node_id=nodes.get(now) or one.node_id,
            account_title=_shown(then, now, one.account_title),
        )
    placed = {title: held for title, held in record.placed.items() if title not in moved}
    placed.update((now, record.placed[then]) for now, then in titles.items() if then in record.placed)
    return replace(
        record, name=folder.name, node_id=folder.node_id or record.node_id,
        account_name=_shown(was, folder.name, record.account_name),
        playlists=playlists, placed=placed,
    )


def tie(folders: Sequence[Any], recorded: Mapping[str, ledger.MirrorFolder]) -> Tied:
    """Tie every library folder to its record, by node id first. Reads only."""
    live = frozenset(one.node_id for one in folders if one.node_id)
    holders = _holders((name, one.node_id) for name, one in recorded.items())
    picked: dict[str, str] = {}
    refused: dict[str, Cause] = {}
    claimed: set[str] = set()
    for folder in folders:
        was, owners = _pick(folder.name, folder.node_id, holders, recorded.get(folder.name), live)
        if was is None:
            claimed.update(owners)
            refused[folder.name] = (
                _ambiguous(
                    folder.name,
                    f"the ledger records {len(owners)} mirrors, "
                    f"{', '.join(repr(one) for one in sorted(owners))}, for the one rekordbox "
                    f"folder now named {folder.name!r}",
                    "remove the extra mirror records, then run the mirror again",
                    records=sorted(owners),
                )
                if len(owners) > 1
                else _ambiguous(
                    folder.name,
                    f"the mirror recorded as {folder.name!r} is of another rekordbox folder, "
                    f"renamed, which takes it once that one is mirrored",
                    "run the mirror again once that rename lands to mirror this folder",
                )
            )
            continue
        picked[folder.name] = was
    targets = set(picked.values())
    ties: dict[str, Tie] = {}
    for folder in folders:
        if folder.name not in picked:
            continue
        was = picked[folder.name]
        if not was:
            ties[folder.name] = Tie(folder.name, node_id=folder.node_id)
            continue
        clears: tuple[tuple[str, str], ...] = ()
        if was != folder.name and folder.name in recorded:
            if folder.name in targets:
                claimed.update((was, folder.name))
                refused[folder.name] = _ambiguous(
                    folder.name,
                    f"the rekordbox folder mirrored as {was!r} is now named {folder.name!r}, "
                    f"and the ledger records the mirror of another rekordbox folder under that "
                    f"name, so the two would swap",
                    "rename one rekordbox folder to a name of its own, run the mirror, then "
                    "give it the name you want",
                    was=was,
                )
                continue
            # ONTO THE NAME OF A MIRROR NO LIVE FOLDER TAKES: tied by that name, as
            # before, and its own record left, its node id cleared.
            left = recorded[was]
            clears = ((was, left.account_name),) if left.node_id else ()
            was = folder.name
        found = _titles(folder, recorded[was])
        if isinstance(found, Cause):
            claimed.add(was)
            refused[folder.name] = found
            continue
        titles, displaced = found
        rekeyed = _rekeyed(folder, was, recorded[was], titles, displaced)
        ties[folder.name] = Tie(
            folder.name, was, folder.node_id, rekeyed, titles,
            changed=rekeyed != recorded[was] or bool(clears), displaced=displaced, clears=clears,
        )
    moved = {tie.was for tie in ties.values() if tie.was}
    view = {name: one for name, one in recorded.items() if name not in moved}
    view.update((name, tie.record) for name, tie in ties.items() if tie.record is not None)
    for tie_ in ties.values():
        view.update((key, replace(view[key], node_id="")) for key, _carried in tie_.clears if key in view)
    return Tied(view, ties, refused, frozenset(claimed))


__all__ = ["Tie", "Tied", "tie"]
