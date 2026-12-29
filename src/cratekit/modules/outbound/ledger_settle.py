"""The ledger's settlement: what was written to a reserved playlist, as it lands.

Each write is recorded once the provider answered, under the lock, so a refusal
part way leaves every landed write recorded. ``_write`` is looked up on
:mod:`.ledger` at call time, and ``_open`` reads its globals there, so a test
that patches them reaches here.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timezone
from types import MappingProxyType
from typing import Any, Mapping

from cratekit.core import config


def _extend(entry: dict[str, Any], **values: Iterable[str]) -> None:
    """Add each value not yet held to the entry's list of that name, in order."""
    for key, more in values.items():
        held = _listed(entry, key)
        held += [str(one) for one in more if str(one) not in held]
        entry[key] = held


def _found(cfg: config.Config, entry: Any, what: str, done: str = "written") -> dict[str, Any]:
    """``entry``, or the refusal for a record the write that just landed should be on."""
    if not entry:
        raise _refused(cfg, f"it holds no {what}, whose tracks were just {done}")
    return entry


def _playlist(document: dict[str, Any], playlist_key: str) -> dict[str, Any]:
    """An exported playlist's record, a stub with no remote id when there is none."""
    return document["playlists"].setdefault(playlist_key, {"remote_id": "", "added": []})


def record_playlist_track(
    cfg: config.Config, playlist_key: str, remote_id: str, *, identity: str = ""
) -> None:
    """Remember one track added to the remote playlist, and the row it came from.

    ``identity`` lets ``export prune`` tell a row that left from one whose match
    drifted (R-836).
    """
    with _open(cfg) as document:
        record = _playlist(document, playlist_key)
        added = _listed(record, "added")
        if remote_id not in added:
            added.append(remote_id)
        record["added"] = added
        if identity:
            record["rows"] = {**_rows(record), str(identity): str(remote_id)}
        ledger._write(cfg, document)


def record_playlist_tracks(
    cfg: config.Config, playlist_key: str, *, landed: Mapping[str, str],
    rows: Mapping[str, str] = MappingProxyType({}),
) -> None:
    """After one batch's answer, ONE lock and ONE write for the batch (U270).

    ``landed`` is row to remote track for each row the answer held, recorded as
    added; ``rows`` names rows for tracks ALREADY added, on
    :func:`record_playlist_row`'s rule. NOTHING IS RECORDED BEFORE THE ANSWER
    (R-1543): a read cannot tell a landed track from one a person added.
    """
    with _open(cfg) as document:
        record = _playlist(document, playlist_key)
        added = _listed(record, "added")
        known = _rows(record)
        before = (list(added), dict(known))
        for row, track in landed.items():
            if str(track) not in added:
                added.append(str(track))
            known[str(row)] = str(track)
        for row, track in rows.items():
            if str(track) in added:
                known[str(row)] = str(track)
        if (added, known) != before:
            record["added"] = added
            if known:
                record["rows"] = known
            ledger._write(cfg, document)


def record_playlist_row(
    cfg: config.Config, playlist_key: str, identity: str, remote_id: str
) -> None:
    """Remember which library row a track ALREADY WRITTEN here was matched from.

    Only a track recorded as added, so one a person added is never claimed.
    """
    with _open(cfg) as document:
        record = document["playlists"].get(playlist_key)
        if not record or str(remote_id) not in _listed(record, "added"):
            return
        rows = _rows(record)
        if rows.get(str(identity)) == str(remote_id):
            return
        record["rows"] = {**rows, str(identity): str(remote_id)}
        ledger._write(cfg, document)


def record_heart(cfg: config.Config, remote_id: str) -> None:
    """Remember one heart so a re-run does not add it again."""
    with _open(cfg) as document:
        document["hearts"][remote_id] = "hearted"
        ledger._write(cfg, document)


def _year(document: dict[str, Any], label_id: str, year: str) -> dict[str, Any] | None:
    return (document["labels"].get(label_id) or {}).get("years", {}).get(year)


def record_label_tracks(
    cfg: config.Config, label_id: str, year: str, *, added: Iterable[str] = (),
    refused: Iterable[str] = (),
) -> None:
    """Remember tracks written to one year playlist, and ones the provider refused."""
    with _open(cfg) as document:
        entry = _found(cfg, _year(document, label_id, year), f"playlist for {label_id} {year}")
        _extend(entry, added=added, refused=refused)
        ledger._write(cfg, document)


def record_set_names(cfg: config.Config, name: str, planned: Mapping[str, str]) -> None:
    """Name the tracks one apply is about to add to a set playlist, before the first is sent (U1202).

    A name in neither ``added`` nor ``refused`` is then a track an apply that
    stopped part way never reached. Replaced by the next apply, whose list decides.
    """
    with _open(cfg) as document:
        entry = _found(cfg, document["sets"].get(name), f"set playlist named {name!r}")
        settled = {*_listed(entry, "added"), *_listed(entry, "refused")}
        held = {one: said for one, said in ledger._rows(entry, "names").items() if one in settled}
        names = {**held, **planned}
        if names != ledger._rows(entry, "names"):
            entry["names"] = names
            ledger._write(cfg, document)


def record_set_tracks(
    cfg: config.Config, name: str, *, added: Iterable[str] = (), refused: Iterable[str] = (),
) -> None:
    """Remember tracks written to one set playlist, and ones the provider refused."""
    with _open(cfg) as document:
        entry = _found(cfg, document["sets"].get(name), f"set playlist named {name!r}")
        _extend(entry, added=added, refused=refused)
        ledger._write(cfg, document)


def forget_set_tracks(cfg: config.Config, name: str, taken: Iterable[str]) -> None:
    """Forget tracks ``export set --prune`` took off one set playlist (U1151).

    Dropped from ``added``, so a line of a later list naming one again adds it.
    """
    with _open(cfg) as document:
        entry = _found(cfg, document["sets"].get(name), f"set playlist named {name!r}", "taken off")
        gone = {str(one) for one in taken}
        entry["added"] = [one for one in _listed(entry, "added") if one not in gone]
        # ITS NAME TOO, or it would read as a track an apply never reached.
        entry["names"] = {
            one: said for one, said in ledger._rows(entry, "names").items() if one not in gone
        }
        ledger._write(cfg, document)


def forget_label_dated(cfg: config.Config, label_id: str, remote_id: str) -> None:
    """Drop a dated playlist's entry once ``label heard`` removed the playlist."""
    with _open(cfg) as document:
        record = document["labels"].get(label_id)
        held = record.get("dated") if record is not None else None
        if not held:
            return
        kept = {name: pid for name, pid in held.items() if pid != str(remote_id)}
        if kept == held:
            return
        record["dated"] = kept
        ledger._write(cfg, document)


# ── What a prune took off (R-836) ─────────────────────────────────────────────


def _moved_to_pruned(entry: dict[str, Any], taken: Iterable[str]) -> None:
    """Move each taken identifier off ``added`` and onto ``pruned``, in place."""
    gone = [str(one) for one in taken]
    entry["added"] = [one for one in _listed(entry, "added") if one not in gone]
    _extend(entry, pruned=gone)


def record_label_pruned(
    cfg: config.Config, label_id: str, year: str, taken: Iterable[str]
) -> None:
    """Remember tracks a prune took off one year playlist, as they land."""
    with _open(cfg) as document:
        entry = _year(document, label_id, year)
        entry = _found(cfg, entry, f"playlist for {label_id} {year}", "taken off")
        _moved_to_pruned(entry, taken)
        ledger._write(cfg, document)


def record_playlist_pruned(cfg: config.Config, playlist_key: str, taken: Iterable[str]) -> None:
    """Remember tracks a prune took off one exported playlist, so one put back is exported again."""
    with _open(cfg) as document:
        entry = document["playlists"].get(playlist_key)
        entry = _found(cfg, entry, f"exported playlist under {playlist_key!r}", "taken off")
        _moved_to_pruned(entry, taken)
        gone = {str(one) for one in taken}
        if _rows(entry):
            entry["rows"] = {key: value for key, value in _rows(entry).items() if value not in gone}
        ledger._write(cfg, document)


# ── The account mirrors (U147, U201, U236, R-1031) ────────────────────────────


def _mirrored(document: dict[str, Any], folder: str) -> dict[str, Any]:
    """The mirrored playlists recorded in one folder, or an empty map."""
    return (document["mirrors"].get(folder) or {}).get("playlists") or {}


def record_mirror_links(cfg: config.Config, links: Mapping[str, tuple[str, str]]) -> None:
    """Remember rows matched to account tracks, so a refresh does not match them again."""
    if not links:
        return
    with _open(cfg) as document:
        for content_id, (remote, isrc) in links.items():
            if remote:
                linked = document["mirror_links"]
                linked[str(content_id)] = {"remote": str(remote), "isrc": str(isrc)}
                document["mirror_misses"].pop(str(content_id), None)
        ledger._write(cfg, document)


def record_mirror_swaps(
    cfg: config.Config, links: Mapping[str, tuple[str, str]], swaps: Mapping[str, str],
    kept: Mapping[str, Mapping[str, tuple[str, str] | None]] | None = None,
    listed: Mapping[str, Iterable[str]] | None = None,
) -> None:
    """Follow each release the service replaced, old track to new, and keep what it may have taken (U1242).

    ``links`` is :func:`record_mirror_links`'s. EVERY SNAPSHOT FOLLOWS, one of a
    playlist listing neither too, or its row, linked to the new release, would read
    as added in rekordbox; and every placement (U236) and kept track with it. The
    refused record is left alone. BUT NOT ONE THAT STILL LISTS THE OLD RELEASE, put there
    by a run over named folders (U1246): ``listed`` is each remote playlist to its tracks.

    ``kept`` is each track gone from a mirrored playlist that a person may not have
    taken off, by its new release: remote playlist to track to why and since when,
    ``None`` letting one go. BY PLAYLIST, so one listing the track again says nothing
    of the others. ONE WRITE OF BOTH: a snapshot followed and not kept would read the
    next run as a person's removal.
    """
    kept, listed = kept or {}, listed or {}
    if not swaps and not kept:
        return
    with _open(cfg) as document:
        for content_id, (remote, isrc) in links.items():
            document["mirror_links"][str(content_id)] = {"remote": str(remote), "isrc": str(isrc)}
            document["mirror_misses"].pop(str(content_id), None)
        for record in document["mirrors"].values():
            for entry in (record.get("playlists") or {}).values():
                on = set(listed.get(str(entry.get("remote_id") or ""), ()))
                if set(_listed(entry, "agreed")) & set(swaps):
                    entry["agreed"] = sorted(
                        {one if one in on else swaps.get(one, one) for one in _listed(entry, "agreed")}
                    )
                said = {**follow_swaps(_kept(entry), swaps), **kept.get(str(entry.get("remote_id") or ""), {})}
                _keep(entry, {one: why for one, why in said.items() if why is not None})
            for title, tracks in _placements(record.get("placed")).items():
                _place(record, title, follow_swaps(tracks, swaps))
            _set_partial(record, follow_swaps(_moved_alone(record), swaps))
        ledger._write(cfg, document)


def record_mirror_partial(
    cfg: config.Config, folder: str, moved: Iterable[str], added: Iterable[str]
) -> None:
    """Remember what a run over named folders does in one, now (U1246).

    ``moved`` is what it puts on or takes off with a genre folder left out, ``added``
    what it puts on with any left out.
    """
    at = datetime.now(timezone.utc).isoformat()
    said = {"partial": {str(one): at for one in moved}, "narrow": {str(one): at for one in added}}
    if not any(said.values()):
        return
    with _open(cfg) as document:
        # A FOLDER WITH NO RECORD had nothing written in it.
        if (record := document["mirrors"].get(folder)) is not None:
            for key, tracks in said.items():
                _set_partial(record, {**_moved_alone(record, key), **tracks}, key)
            ledger._write(cfg, document)


def forget_mirror_partial(cfg: config.Config, moved: Iterable[str], added: Iterable[str]) -> None:
    """Forget each such track, once every playlist it waits on was read and no edit of it waits (U1246)."""
    said = {"partial": set(moved), "narrow": set(added)}
    if not any(said.values()):
        return
    with _open(cfg) as document:
        for record in document["mirrors"].values():
            for key, gone in said.items():
                _set_partial(
                    record, {one: at for one, at in _moved_alone(record, key).items() if one not in gone}, key
                )
        ledger._write(cfg, document)


def _set_partial(record: dict[str, Any], tracks: Mapping[str, str], key: str = "partial") -> None:
    """Set one mirrored folder's tracks moved by a run over named folders, none dropping the field."""
    if tracks:
        record[key] = dict(sorted(tracks.items()))
    else:
        record.pop(key, None)


def follow_swaps(tracks: Mapping[str, Any], swaps: Mapping[str, str]) -> dict[str, Any]:
    """What is held by track, an old release's under the new one unless that has its own (U1242)."""
    return {
        **{swaps[one]: said for one, said in tracks.items() if one in swaps},
        **{one: said for one, said in tracks.items() if one not in swaps},
    }


def _keep(entry: dict[str, Any], tracks: Mapping[str, tuple[str, str]]) -> None:
    """Set one mirrored playlist's kept tracks, stored by why, none dropping the field (U1242)."""
    kept: dict[str, dict[str, str]] = {}
    for track, (reason, since) in sorted(tracks.items()):
        kept.setdefault(reason, {})[track] = since
    if kept:
        entry["kept"] = kept
    else:
        entry.pop("kept", None)


def record_mirror_misses(
    cfg: config.Config, misses: Mapping[str, tuple[str, Iterable[str]]]
) -> None:
    """Remember rows the mirror could not match, so a refresh does not ask again (R-1031).

    A linked row is never recorded as a miss, so a link is never overwritten.
    """
    if not misses:
        return
    with _open(cfg) as document:
        for content_id, (reason, under) in misses.items():
            if str(content_id) in document["mirror_links"]:
                continue
            document["mirror_misses"][str(content_id)] = {
                "reason": str(reason), "under": [str(one) for one in under]
            }
        ledger._write(cfg, document)


def record_mirror_withdrawn(cfg: config.Config, withdrawn: Mapping[str, str]) -> None:
    """Forget each row's link to a track the provider withdrew, and every refusal of it (U1161).

    ``withdrawn`` is content row to the withdrawn track. A link is dropped only
    while it still names that track, so a relink recorded since stands; the
    track leaves the refused record of every mirrored playlist, so a release
    of it put back is offered again. Nothing else is touched.
    """
    if not withdrawn:
        return
    gone = {str(one) for one in withdrawn.values() if one}
    with _open(cfg) as document:
        links = document["mirror_links"]
        for content_id, remote in withdrawn.items():
            held = links.get(str(content_id))
            if held is not None and str(held.get("remote") or "") == str(remote):
                del links[str(content_id)]
        for record in document["mirrors"].values():
            for entry in (record.get("playlists") or {}).values():
                if "refused" in entry:
                    entry["refused"] = [one for one in _listed(entry, "refused") if one not in gone]
        ledger._write(cfg, document)


def forget_mirror_playlist(cfg: config.Config, folder: str, name: str, remote_id: str) -> None:
    """Drop one mirrored playlist's record once the account no longer holds it (U150).

    Only THAT playlist's, by title and identifier both. One already gone is no error.
    """
    with _open(cfg) as document:
        playlists = _mirrored(document, folder)
        entry = playlists.get(name)
        if not entry or str(entry.get("remote_id") or "") != str(remote_id):
            return
        del playlists[name]
        ledger._write(cfg, document)


def record_mirror_refused(
    cfg: config.Config, folder: str, name: str, refused: Iterable[str]
) -> None:
    """Remember tracks the provider would not add to one mirrored playlist."""
    wanted = [str(one) for one in refused]
    if not wanted:
        return
    with _open(cfg) as document:
        entry = _mirrored(document, folder).get(name)
        entry = _found(cfg, entry, f"mirrored playlist {name!r} in {folder!r}")
        _extend(entry, refused=wanted)
        _ask(entry, {one: at for one, at in _asked(entry).items() if one not in wanted})
        ledger._write(cfg, document)


def _ask(entry: dict[str, Any], tracks: Mapping[str, str]) -> None:
    """Set one mirrored playlist's unconfirmed adds, none dropping the field (R-2986)."""
    if tracks:
        entry["unconfirmed"] = dict(sorted(tracks.items()))
    else:
        entry.pop("unconfirmed", None)


def record_mirror_unconfirmed(
    cfg: config.Config, folder: str, name: str, asked: Iterable[str]
) -> None:
    """Remember tracks about to be asked for on one mirrored playlist, by the time now (R-2986).

    Written before each add is sent, so a stop anywhere after it still says they are the
    product's (R-2992); a refusal, the mirror's removal or the folder's snapshot drops them.
    """
    wanted = [str(one) for one in asked]
    if not wanted:
        return
    now = datetime.now(timezone.utc).isoformat()
    with _open(cfg) as document:
        entry = _mirrored(document, folder).get(name)
        entry = _found(cfg, entry, f"mirrored playlist {name!r} in {folder!r}")
        _ask(entry, {**_asked(entry), **dict.fromkeys(wanted, now)})
        ledger._write(cfg, document)


def _take(entry: dict[str, Any], tracks: Iterable[str]) -> None:
    """Set the removals one mirrored playlist is waiting to hear about, none dropping the field (R-3004)."""
    left = sorted({str(one) for one in tracks if str(one)})
    if left:
        entry["removing"] = left
    else:
        entry.pop("removing", None)


def record_mirror_removing(cfg: config.Config, folder: str, name: str, asked: Iterable[str]) -> None:
    """Remember tracks about to be taken off one mirrored playlist (R-3004).

    Written before the removal is sent, so one that landed though its call raised is
    still the mirror's; its answer, a refusal or the folder's snapshot drops them.
    """
    with _open(cfg) as document:
        entry = _mirrored(document, folder).get(name)
        entry = _found(cfg, entry, f"mirrored playlist {name!r} in {folder!r}")
        _take(entry, [*_listed(entry, "removing"), *asked])
        ledger._write(cfg, document)


def settle_mirror_removal(
    cfg: config.Config, folder: str, name: str, asked: Iterable[str], gone: Iterable[str]
) -> None:
    """Take what came off one mirrored playlist out of its snapshot, as it lands (R-3004).

    So a later write of the folder that fails leaves none of it in ``agreed``, to be read
    as a person's removal. Nothing ``asked`` is in doubt any more, and nothing about what is
    ``gone`` is unconfirmed (R-2986), so one there again is a person's. A playlist never
    agreed stays so.
    """
    off = {str(one) for one in gone}
    settled = {str(one) for one in asked} | off
    with _open(cfg) as document:
        entry = _mirrored(document, folder).get(name)
        if not entry:
            return
        if isinstance(entry.get("agreed"), list):
            entry["agreed"] = [one for one in _listed(entry, "agreed") if one not in off]
        _ask(entry, {one: at for one, at in _asked(entry).items() if one not in off})
        _take(entry, (one for one in _listed(entry, "removing") if one not in settled))
        ledger._write(cfg, document)


def record_mirror_agreed(
    cfg: config.Config, folder: str, agreed: Mapping[str, tuple[str, Iterable[str], Iterable[str]]]
) -> None:
    """Record each mirrored playlist's snapshot, title to ``(remote id, after, held)`` (U201).

    ``after`` is what it holds once mirrored; tracks ``held`` covers keep the
    word recorded NOW, so one settled since the plan is never written back over.
    Only on THAT playlist's record, by title and identifier both.
    """
    from cratekit.modules.outbound import mirror_edits

    if not agreed:
        return
    with _open(cfg) as document:
        playlists = _mirrored(document, folder)
        wrote = False
        for name, (remote_id, after, held) in agreed.items():
            entry = playlists.get(name)
            if not entry or str(entry.get("remote_id") or "") != str(remote_id):
                continue
            base = _listed(entry, "agreed") if isinstance(entry.get("agreed"), list) else None
            tracks = mirror_edits.agreed_after(base, after, held)
            entry["agreed"] = sorted({str(one) for one in tracks if str(one)})
            _ask(entry, mirror_edits.unconfirmed_after(
                _asked(entry), after, held, datetime.now(timezone.utc)
            ))
            # A HELD TRACK KEEPS ITS WORD, as its snapshot does; the rest is told by now (R-3004).
            _take(entry, set(_listed(entry, "removing")) & {str(one) for one in held})
            # And its placements (U236): one whose track the account now holds
            # here, with no hold on it, is the snapshot's word now, and is dropped.
            record = document["mirrors"][folder]
            _place(record, name, mirror_edits.placed_after(
                _placements(record.get("placed")).get(name, {}), after, held
            ))
            wrote = True
        if wrote:
            ledger._write(cfg, document)


def _place(record: dict[str, Any], title: str, tracks: Mapping[str, str]) -> None:
    """Set one title's placements on a mirrored folder's record, none dropping the title."""
    placed = _placements(record.get("placed"))
    kept = _placements({title: dict(tracks)}).get(str(title), {})
    if kept:
        placed[str(title)] = kept
    else:
        placed.pop(str(title), None)
    if placed:
        record["placed"] = placed
    else:
        record.pop("placed", None)


def settle_mirror_tracks(
    cfg: config.Config, settled: Iterable[tuple[str, str, str, bool]],
    placed: Iterable[tuple[str, str, str, str]] = (),
) -> None:
    """Agree tracks the library took an account edit for, ``(folder, title, track, on)`` (U201).

    A playlist never agreed stays so. ``placed`` is each ``(folder, title,
    track, time)`` placed in rekordbox that the account does not hold (U236); a
    settled track loses its placement before the new ones are added.
    """
    wanted = list(settled)
    placements = list(placed)
    if not wanted and not placements:
        return
    with _open(cfg) as document:
        wrote = False
        for folder, name, track, on in wanted:
            record = document["mirrors"].get(folder)
            if record is not None:
                before = _placements(record.get("placed")).get(str(name), {})
                if str(track) in before:
                    kept = {one: at for one, at in before.items() if one != str(track)}
                    _place(record, name, kept)
                    wrote = True
            entry = ((record or {}).get("playlists") or {}).get(name)
            if not entry or not isinstance(entry.get("agreed"), list):
                continue
            held = set(_listed(entry, "agreed"))
            held = held | {str(track)} if on else held - {str(track)}
            entry["agreed"] = sorted(held)
            if on:
                _ask(entry, {one: at for one, at in _asked(entry).items() if one != str(track)})
            _take(entry, (one for one in _listed(entry, "removing") if one != str(track)))
            wrote = True
        for folder, name, track, at in placements:
            record = document["mirrors"].get(folder)
            if record is None or not str(track) or not str(at):
                continue
            _place(
                record, name,
                {**_placements(record.get("placed")).get(str(name), {}), str(track): str(at)},
            )
            wrote = True
        if wrote:
            ledger._write(cfg, document)


# AT THE FOOT, AFTER EVERY DEFINITION: ``ledger`` re-exports this module's
# names at its own foot, so whichever of the two is imported first finds the
# other's names already bound.
from cratekit.modules.outbound import ledger  # noqa: E402
from cratekit.modules.outbound.ledger import (  # noqa: E402
    _asked,
    _kept,
    _listed,
    _moved_alone,
    _open,
    _placements,
    _refused,
    _rows,
)
