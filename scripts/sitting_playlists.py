#!/usr/bin/env python3
"""List every playlist made since a given time, and which recorded run made each (U1241).

    .venv/bin/python scripts/sitting_playlists.py --since 2026-12-29T09:00
        [--account] [--earlier FILE ...] [--json]
    .venv/bin/python scripts/sitting_playlists.py --show FILE [--record]

An attended sitting runs it as it closes, so no test playlist is left behind
unsaid. IT ONLY READS: rekordbox from a disposable copy, which refuses while
rekordbox runs, and the streaming account only with ``--account``. It deletes
nothing, and never says whose a playlist is.

WHAT A RECORD SAYS. A run made a playlist when its session record names it AND
the run was going when it was made. One that names it and began later, a landing
that read an account playlist or a removal from one, did not make it: that is
shown beside it, and the playlist stays in the first group, the ones no record
says a run made. Some verbs record no playlist identifier, so a run that was
going and names none is shown as that and no more. On the account the product's
own ledger is read as well.

COPIES are by name, or by the landing record that ties an account playlist to its
INBOX one and its permanent one, among this listing and each earlier one given with ``--earlier``.

WHAT COULD NOT BE READ IS SAID, the rest is still listed, and the exit is 1.
``--record`` prints identifiers, counts, times and runs with no playlist or folder
name, for a record in the public repository. Exit 0 whole, 1 not whole, 2 usage.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from cratekit.core import config, provider_gate, rb_writer, session  # noqa: E402
from cratekit.core.cause import CratekitError  # noqa: E402
from cratekit.sync import pair_read, twins  # noqa: E402
from cratekit.write import collection_export  # noqa: E402

#: The two places a playlist is listed from.
REKORDBOX, ACCOUNT = "rekordbox", "account"
#: Where an account playlist no root folder holds is said to sit.
NO_FOLDER = "in no root folder"
FOLDER_UNREAD = "folder not read"
NO_RECORD = "no record"
#: The keys a session record holds a playlist's identifier under, so a track's never reads as one.
ID_KEYS = frozenset({"id", "playlist_id", "playlist", "source_id", "account"})
#: What a listing file is known by, so another file is refused and not read as empty.
FORMAT = "cratekit-sitting-playlists-1"


class Unusable(Exception):
    """An argument this cannot work from, said on one line."""


def moment(text: str) -> datetime:
    """A typed time as an aware one, one with no offset read on this machine's clock."""
    try:
        return datetime.fromisoformat(text).astimezone()
    except (ValueError, OverflowError) as exc:
        raise Unusable(f"{text!r} is not a time; write one such as 2026-12-29T09:00") from exc


def _made_at(value: Any) -> datetime | None:
    """A row's creation time as an aware one, None when it records none that can be placed.

    The binding answers naive and local. Year 1 is the bound it answers for a
    stamp it cannot place, a value the row never held.
    """
    if not isinstance(value, datetime) or value.year <= 1:
        return None
    return value.astimezone()


# ── the session records ──────────────────────────────────────────────────────


def _named(value: Any) -> Iterable[str]:
    """Every playlist or account identifier in a record's detail, by the key that holds it."""
    if isinstance(value, Mapping):
        for key, held in value.items():
            if key in ID_KEYS and isinstance(held, str):
                yield held
            else:
                yield from _named(held)
    elif isinstance(value, (list, tuple)):
        for held in value:
            yield from _named(held)


class Records:
    """The session log, read once: what each record names, and when its run was going."""

    def __init__(self, cfg: config.Config) -> None:
        self.cfg = cfg
        records, unread = session.scan_log(cfg)
        self.unread = session.unread_clause(unread, cfg) if unread else ""
        self.unread_names = sorted(path.name for path in unread)
        self.runs = [
            (record, frozenset(_named(record.detail)), pair_read.moment(record.started),
             pair_read.moment(record.ended))
            for record in records
        ]

    @staticmethod
    def _said(record: session.SessionRecord) -> str:
        """The verb and its session, never its pass, whose name a person may have typed."""
        return f"{record.workflow} {record.session_id}"

    def tied(self) -> dict[str, frozenset[str]]:
        """Each playlist a landing took an account playlist into, or made its twin, to that account one.

        The INBOX ones are read by the sync's own reader, the twins beside them.
        """
        found = {account: set(ids) for account, ids in
                 pair_read.landed_inbox_playlists(self.cfg)[0].items()}
        for record, *_when in self.runs:
            for entry in record.detail.get(twins.RECORD_KEY) or ():
                if isinstance(entry, Mapping) and entry.get("id") and entry.get("account"):
                    found.setdefault(str(entry["account"]), set()).add(str(entry["id"]))
        return {account: frozenset(ids | {account}) for account, ids in found.items()}

    def about(self, playlist_id: str, made: datetime | None) -> dict[str, list[str]]:
        """The runs that made a playlist, that only name it, and that were going and do not."""
        found: dict[str, list[str]] = {"made_by": [], "named_by": [], "going": []}
        for record, names, began, ended in self.runs:
            going = (
                made is not None and began is not None
                and began - timedelta(seconds=1) <= made
                and (ended is None or made <= ended + timedelta(seconds=1))
            )
            if playlist_id in names:
                found["made_by" if going else "named_by"].append(self._said(record))
            elif going and ended is not None:
                found["going"].append(self._said(record))
        return found


# ── the two readings ─────────────────────────────────────────────────────────


def _folder_of(row: Any, nodes: Mapping[str, Any]) -> str:
    names: list[str] = []
    seen: set[str] = set()
    parent = str(row.ParentID or "")
    while parent in nodes and parent not in seen:
        seen.add(parent)
        names.append(str(nodes[parent].Name or ""))
        parent = str(nodes[parent].ParentID or "")
    if parent not in collection_export.ROOT_PARENTS:
        names.append("(a folder rekordbox removed)")
    return " / ".join(reversed(names)) or "the top level"


def _row(where: str, identifier: str, name: str, folder: str, tracks: int | None,
         made: datetime | None, about: Mapping[str, Any], *, smart: bool = False) -> dict[str, Any]:
    return {
        "where": where, "id": identifier, "name": name, "folder": folder, "tracks": tracks,
        "smart": smart, "made": made.isoformat(timespec="seconds") if made else None, **about,
    }


def rekordbox_rows(cfg: config.Config, since: datetime, records: Records) -> list[dict[str, Any]]:
    """Every live playlist made since, or with no time to say, read from a disposable copy."""
    found: list[dict[str, Any]] = []
    with rb_writer.read_only_copy(rb_writer.live_db_path(cfg), cfg=cfg) as db:
        nodes = {str(row.ID): row for row in db.get_playlist() if not rb_writer.node_removed(row)}
        for identifier, row in nodes.items():
            made = _made_at(row.created_at)
            # THE LATER OF THE TWO, where the clocks going back repeat an hour the
            # binding's local time does not tell apart, so none is left out.
            latest = made and row.created_at.replace(fold=1).astimezone()
            if rb_writer.is_folder(row) or (latest is not None and latest < since):
                continue
            plain = rb_writer.is_plain_playlist(row)
            tracks = sum(
                not rb_writer.membership_removed(song)
                for song in db.get_playlist_songs(PlaylistID=identifier)
            ) if plain else None
            found.append(_row(
                REKORDBOX, identifier, str(row.Name or ""), _folder_of(row, nodes), tracks, made,
                records.about(identifier, made), smart=not plain,
            ))
    return found


def account_rows(
    cfg: config.Config, since: datetime, records: Records, unread: list[str]
) -> list[dict[str, Any]]:
    """Every playlist the account made since, or with no time to say, and the root folder of each."""
    from cratekit.label import catalogue
    from cratekit.modules.outbound import account, ledger

    recent = []
    for one in catalogue.resolve(cfg).account_playlists():
        made = pair_read.moment(one.created) if one.created else None
        if made is None or made >= since:
            recent.append((one, made))
    if not recent:
        return []
    wanted = {one.playlist_id for one, _made in recent}
    folders: dict[str, str] = {}
    elsewhere = NO_FOLDER
    try:
        remote = account.resolve(cfg)
        for folder_id, name in remote.folders().items():
            folders.update(
                {held: name for held in remote.folder_playlists(folder_id) if held in wanted})
            if len(folders) == len(wanted):
                break
    except Exception as exc:  # noqa: BLE001 - the listing stands, and the folders are said unread
        elsewhere = FOLDER_UNREAD
        unread.append(_why("the account's folders", exc))
    try:
        product = ledger.product_made_among(cfg, wanted)
    except (CratekitError, OSError, ValueError) as exc:
        product = frozenset()
        unread.append(_why("the ledger of what Cratekit made on the account", exc))
    found = []
    for one, made in recent:
        about = records.about(one.playlist_id, made)
        if one.playlist_id in product:
            about["made_by"].append("Cratekit, by its own account ledger")
        found.append(_row(ACCOUNT, one.playlist_id, one.name,
                          folders.get(one.playlist_id, elsewhere), one.tracks, made, about))
    return found


# ── the listing ──────────────────────────────────────────────────────────────


def _why(what: str, exc: Exception) -> str:
    """One unread reading by its reason alone, since a message can carry a home path."""
    cause = getattr(exc, "cause", None)
    return f"{what} ({getattr(cause, 'reason', None) or type(exc).__name__})"


def _copies(rows: Sequence[dict[str, Any]], earlier: Sequence[Mapping[str, Any]],
            linked: Iterable[frozenset[str]]) -> None:
    """Put beside each row every other showing of it: same name or tied by a landing, elsewhere."""
    now = {(row["where"], row["id"]) for row in rows}
    shown = [(row, "") for row in rows]
    shown += [(row, listing["read"]) for listing in earlier for row in listing["playlists"]]
    for row in rows:
        beside: dict[tuple[str, ...], dict[str, Any]] = {}
        for other, read in shown:
            place = (other["where"], other["id"], other["folder"])
            if place == (row["where"], row["id"], row["folder"]) or place in beside:
                continue
            same = (other["where"], other["id"]) == (row["where"], row["id"])
            tied = any(row["id"] in held and other["id"] in held for held in linked)
            if not (same or tied or other["name"].casefold() == row["name"].casefold()):
                continue
            beside[place] = {
                **{key: other[key] for key in ("where", "id", "name", "folder")},
                "earlier": read,
                "now": "moved" if same else "listed" if place[:2] in now else "not listed",
            }
        row["copies"] = list(beside.values())


def listing(cfg: config.Config, since: datetime, *, account: bool,
            earlier: Sequence[Mapping[str, Any]] = ()) -> dict[str, Any]:
    """Every reading asked for, as one document; what could not be read is under ``unread``."""
    records = Records(cfg)
    unread: list[str] = []
    if records.unread:
        unread.append(f"{records.unread}: {', '.join(records.unread_names)}")
    rows: list[dict[str, Any]] = []
    try:
        rows += rekordbox_rows(cfg, since, records)
    except (CratekitError, OSError, ValueError) as exc:
        unread.append(_why("rekordbox's playlists", exc))
    if account:
        try:
            with provider_gate.command():
                rows += account_rows(cfg, since, records, unread)
        except Exception as exc:  # noqa: BLE001 - the other side stands, and this one is said unread
            unread.append(_why("the account's playlists", exc))
    rows.sort(key=lambda row: (row["made"] is None, bool(row["made_by"]), row["made"] or "",
                               row["where"], row["id"]))
    _copies(rows, earlier, tuple(records.tied().values()))
    return {
        "format": FORMAT, "since": since.isoformat(timespec="seconds"),
        "read": datetime.now().astimezone().isoformat(timespec="seconds"),
        "account_asked": account, "records_unread": bool(records.unread),
        "unread": unread, "playlists": rows,
    }


def kept(path: Path) -> dict[str, Any]:
    """A listing an earlier run printed with ``--json``, or a refusal, never an empty one."""
    try:
        found = json.loads(path.read_text())
    except (OSError, ValueError) as exc:
        raise Unusable(f"{path.name} could not be read as a listing ({type(exc).__name__})") from exc
    if not isinstance(found, dict) or found.get("format") != FORMAT:
        raise Unusable(f"{path.name} is not a listing this script printed with --json")
    return found


# ── what is printed ──────────────────────────────────────────────────────────


def _line(row: Mapping[str, Any], *, public: bool, partial: bool) -> list[str]:
    tracks = "tracks not counted" if row["tracks"] is None else f"{row['tracks']} track(s)"
    what = "smart playlist " if row["smart"] else ""
    name = "" if public else f"{row['folder']} / {row['name']}, "
    by = "made by " + " and ".join(row["made_by"]) if row["made_by"] else NO_RECORD
    if partial and not row["made_by"]:
        by += " among those read"
    lines = [f"- {row['where']}: {what}{name}{tracks}, made {row['made'] or 'at no recorded time'}, "
             f"id {row['id']}, {by}"]
    if row["named_by"]:
        lines.append(f"    named by {' and '.join(row['named_by'])}"
                     + (", which was not going when it was made" if row["made"] else ""))
    if row["going"] and not row["made_by"]:
        lines.append(f"    going when it was made, and names no such playlist: {' and '.join(row['going'])}")
    for copy in row["copies"]:
        where = "" if public else f"{copy['folder']} / {copy['name']}, "
        said = f"shown {copy['earlier']}, " if copy["earlier"] else ""
        state = {"moved": "the same playlist, moved since", "listed": "listed here too",
                 "not listed": "not in this listing"}[copy["now"]]
        lines.append(f"    copy: {copy['where']}: {where}{said}id {copy['id']}, {state}")
    return lines


def text(found: Mapping[str, Any], *, public: bool = False) -> str:
    """The listing as it is read, the playlists no record made first."""
    rows, partial = found["playlists"], found["records_unread"]
    lines = [f"Playlists made since {found['since']}, read {found['read']}: {len(rows)}, "
             + ("rekordbox and the account" if found["account_asked"]
                else "rekordbox alone, the account not asked")]
    groups = (
        ("No record says a run made these: a test's, a person's own, or a run's that named none:",
         [row for row in rows if row["made"] and not row["made_by"]]),
        ("A recorded run made these:", [row for row in rows if row["made"] and row["made_by"]]),
        ("These record no time they were made, so they may be older:",
         [row for row in rows if not row["made"]]),
    )
    for heading, held in groups:
        if held:
            lines += ["", heading, *(line for row in held
                                     for line in _line(row, public=public, partial=partial))]
    if found["unread"]:
        lines += ["", "NOT READ, so this listing is not whole:", *(f"- {one}" for one in found["unread"])]
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--since", help="the sitting's start, ISO, this machine's clock with no offset")
    source.add_argument("--show", type=Path, metavar="FILE", help="print a kept listing, reading nothing")
    parser.add_argument("--account", action="store_true", help="read the streaming account as well")
    parser.add_argument("--earlier", type=Path, action="append", default=[], metavar="FILE",
                        help="a listing this sitting printed before with --json; may be repeated")
    form = parser.add_mutually_exclusive_group()
    form.add_argument("--json", action="store_true", help="print the listing as JSON, to keep")
    form.add_argument("--record", action="store_true", help="print it with no playlist or folder name")
    args = parser.parse_args(argv)
    try:
        if args.show is not None:
            if args.account or args.earlier:
                raise Unusable("--show reads nothing, so it takes neither --account nor --earlier")
            found = kept(args.show)
        else:
            since = moment(args.since)
            if since > datetime.now().astimezone():
                raise Unusable(f"{args.since} has not come yet, so nothing could be made since it")
            earlier = [kept(path) for path in args.earlier]
            found = listing(config.load(), since, account=args.account, earlier=earlier)
    except Unusable as exc:
        print(f"sitting_playlists: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(found, indent=2) if args.json else text(found, public=args.record))
    return 1 if found["unread"] else 0


if __name__ == "__main__":
    sys.exit(main())
