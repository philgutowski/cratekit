"""One pair planned: both sides read, matched, merged against the last sync and decided (U130, U304)."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import replace
from datetime import datetime, timedelta
from functools import partial
from typing import Any

from cratekit.acquire import listing as provider_listing
from cratekit.acquire import match
from cratekit.cli.output import timestamp
from cratekit.core import config
from cratekit.core.cause import refuse
from cratekit.sync import pair_held, pair_merge, pair_model, pair_read, pair_stopped
from cratekit.sync.pair_model import (
    _ORIGIN,
    FILE_LEFT,
    KEPT_BEFORE,
    NO_ISRC,
    NO_MATCH,
    NOT_OFFERED,
    OFFER_UNTOLD,
    ORDER_FOLDER,
    QUEUED_HERE,
    SETTLING,
    Named,
    PairPlan,
    Relinked,
    Target,
    _lagging,
    _opening_unsure,
    _own_add_unsure,
    _scope_account,
    _scope_rekordbox,
    _scope_sift,
    _served_stale,
    _settling,
    remote_key,
    remote_of,
    row_key,
)
from cratekit.sync.pair_read import _mirror_isrcs, _owned_by_jobs, _Reader
from cratekit.write import playlist_pair


def plan_pair(reader: _Reader, target: Target, held, *, home: Any = None) -> PairPlan:
    """Read both sides of one pair, match them, merge them, and say what to write.

    ``home`` is where a new rekordbox side is made (U202).
    """
    from cratekit.favorites import placeholders
    cfg = reader.cfg
    if target.new:
        # U198. The account side is made by this sync, so it holds nothing yet.
        name = target.title
    else:
        name = _scope_account(
            target.account_id, reader.listed, reader.label_owned, reader.set_built, reader.mirrored
        )
    if target.rekordbox_new:
        # U202. The rekordbox side is made by this sync, so it holds nothing yet.
        rekordbox = playlist_pair.Playlist(
            playlist_id="",
            name=home.name,
            attribute=playlist_pair.PLAIN_PLAYLIST,
            removed=False,
            ancestors=(),
        )
    else:
        rekordbox = _scope_sift(
            _scope_rekordbox(
                target.rekordbox_id,
                playlist_pair.read_playlist(reader.db, target.rekordbox_id),
                reader.tops,
            ),
            reader.sift,
        )
    dates: dict[str, str] = {}
    listed_at = timestamp()
    #: R-1264. Unreadable account tracks by id, and every listed id once, in order.
    unread: Mapping[str, Any] = {}
    listed_order: tuple[str, ...] = ()
    if target.new:
        tracks: Mapping[str, Any] = {}
        short = None
    else:
        # R-1264. A track with no title or artist is kept unread by its id, so
        # it never refuses the whole listing.
        # U226. The windowed read may serve an order minutes old, so the pair is
        # held when neither it nor the unpaged read can be trusted.
        # U1115. A read held whole while the account lists it unchanged costs no call.
        listing = reader.account_read(target, held)
        if listing.window == provider_listing.WINDOW_LAGS:
            raise _lagging(target.account_id, name)
        if listing.window == provider_listing.WINDOW_STALE:
            hours = pair_held.hours_since_write(reader, target, held)
            raise _served_stale(target, name, listing.short, len(listing.order), hours)
        left = pair_held.left_by(reader, target, held)
        if left is not None and left.opening_alone(listing.order):
            # R-2964. An old list or a person's own swap, and nothing here says which.
            raise _opening_unsure(target, name)
        tracks, short, dates, unread, listed_order = (
            listing.tracks,
            listing.short,
            listing.dates,
            listing.unread,
            listing.order,
        )
    account_now = pair_merge.distinct(tracks)

    # ── the links, kept only while their rows are live ──────────────────────
    recorded = dict(held.links) if held is not None else {}
    live = playlist_pair.content(reader.db, recorded.values())
    links = {remote: row for remote, row in recorded.items() if row in live}
    # R-3384. A file left when its track went off the account has no track, its link among them.
    left_alone = _left_alone(
        reader, held, rekordbox, tracks=tracks, unread=unread, links=links, live=live, whole=short is None
    )
    links = {remote: row for remote, row in links.items() if row not in left_alone}
    second: dict[str, str] = {}
    made: dict[str, str] = {}

    # ── rekordbox now, as keys ──────────────────────────────────────────────
    template = None
    # ONE ROW, ONE KEY (U208). Every release linked to a row is read as the
    # lowest numbered one's key, so the merge sees one track on each side and
    # a removal on either side takes every release of it.
    by_row: dict[str, str] = {}
    for remote, row in links.items():
        if row not in by_row or _lower(remote, by_row[row]):
            by_row[row] = remote
    seen_remote: dict[str, str] = {}
    rekordbox_keys: list[str] = []
    names: dict[str, Named] = {}
    content_of: dict[str, str] = {}
    unmatched: list[Named] = []
    tied: list[Named] = []
    #: Each unlinked row's ISRC as it was asked under, read once.
    asked_under: dict[str, str] = {}
    rows = playlist_pair.by_content(rekordbox.rows)
    its = _members_of(rekordbox)
    # THE ACCOUNT PLAYLIST'S OWN TRACKS FIRST, by ISRC: asking the provider
    # could name another release, which the account would gain beside the first.
    on_account: dict[str, list[str]] = {}
    codes = {one: match.isrc_token(tracks[one].get("isrc")) for one in account_now}
    codes.update({one: match.isrc_token(said.isrc) for one, said in unread.items()})
    for remote_id in account_now:
        code = codes[remote_id]
        if code:
            on_account.setdefault(code, []).append(remote_id)
    # R-1264. An unread track is still on the account, so a row is matched to it.
    for remote_id in unread:
        code = codes[remote_id]
        if code:
            on_account.setdefault(code, []).append(remote_id)
    linked = set(links)
    # Each unlinked row's code and album, read once up front.
    identities: dict[str, tuple[str, str]] = {}
    for row in rows.values():
        if by_row.get(row.content_id, ""):
            continue
        code = match.isrc_token(row.isrc)
        album = ""
        if not code:
            code, album = pair_read.file_identity(cfg, row.path)
        identities[row.content_id] = (code, album)

    def held_on_account(code: str) -> list[str]:
        return [one for one in on_account.get(code, ()) if one not in linked]

    for row in rows.values():
        remote_id = by_row.get(row.content_id, "")
        reason = ""
        broke = False
        if row.content_id in left_alone:
            reason = FILE_LEFT
        elif not remote_id:
            from cratekit.core import naming
            from cratekit.modules.outbound import source

            if template is None:
                template = source.name_template(cfg)
            isrc, album = identities[row.content_id]
            asked_under[row.content_id] = isrc
            held_there = held_on_account(isrc)
            if isrc and len(held_there) == 1:
                remote_id = held_there[0]
            elif isrc and held_there:
                # U208. Several releases on the account already: the lowest
                # numbered, never a new one the provider names.
                remote_id = min(held_there, key=_order_of)
                broke = True
            elif not isrc:
                reason = NO_ISRC
            else:
                remote_id, reason, broke = _ask(
                    reader,
                    row,
                    isrc=isrc,
                    title=naming.strip_heads(row.title, template=template),
                    album=album,
                )
        if row.content_id in asked_under and (
            track := _left_of_two(
                reader, held, row.content_id, remote_id, its=its[row.content_id], links=links, rows=rows,
                listed={*tracks, *unread}, beside=on_account.get(asked_under[row.content_id], ()), whole=short is None,
            )
        ):
            left_alone[row.content_id], remote_id, reason = track, "", FILE_LEFT
        if remote_id and remote_id in seen_remote:
            other = rows[seen_remote[remote_id]]
            second[row.content_id] = remote_id
            remote_id = ""
            reason = (
                f"another row of this playlist, {other.artist} - {other.title}, is "
                f"already the account track it matches"
            )
        if remote_id:
            key = remote_key(remote_id)
            seen_remote[remote_id] = row.content_id
            if remote_id not in links:
                made[remote_id] = row.content_id
        else:
            key = row_key(row.content_id)
        content_of[key] = row.content_id
        rekordbox_keys.append(key)
        names[key] = Named(
            key=key,
            artist=row.artist,
            title=row.title,
            remote_id=remote_id,
            content_id=row.content_id,
            reason=reason,
        )
        if not remote_id:
            unmatched.append(names[key])
        elif broke:
            tied.append(names[key])
    known = {**links, **made}
    canon = {**by_row, **{row: remote for remote, row in made.items()}}
    # FROZEN HERE, BEFORE THE MERGE (U208): the library lookup below adds to
    # ``known``, and keys read from it then would not be the merge's keys.
    aliased = {
        remote_id: remote_key(canon[row])
        for remote_id, row in known.items()
        if row in canon and canon[row] != remote_id
    }

    def alias(remote_id: str) -> str:
        """The key an account track is read as: its row's one key when linked."""
        return aliased.get(remote_id) or remote_key(remote_id)

    # U225. A write on this pair that stopped part way through its order never
    # recorded its links, so a row it linked still reads as that account track.
    stopped_write = reader.stopped_write(target.account_id, held)
    # R-1376. A first sync reads the stop on its account playlist too, else the
    # stopped write's scramble would lead and go into rekordbox. Its order is
    # finished below; nothing is folded into a base.
    first_sync = held is None or held.first
    if stopped_write is None and first_sync:
        stopped_write = reader.first_stop(target.account_id)
    if stopped_write is not None and stopped_write.pending:
        # U231. An order sent with no read back is pending, so this raises to
        # hold the pair while no reading can be trusted (a first sync too, R-1376).
        # R-3143. A track whose row rekordbox did not hold as that write read it was put there since.
        then = set(stopped_write.rekordbox)
        put_anew = {canon[row] for row, member in rekordbox.memberships() if row in canon and (row, member) not in then}
        if pair_read.of_the_old_database(held, stopped_write.at):
            # U1220. What it read there is not kept, and says nothing of who put a row there.
            put_anew = set()
        _pending(reader, target, held, name, stopped_write, tuple(listed_order or account_now), put_anew=put_anew)
    # U225. When the stopped write committed rekordbox too, the bases are what
    # it left; otherwise neither moves (both or neither). A first sync has no
    # base, so nothing is folded (R-1376), and
    # the gate never names a fold that was not made. R-3025: one that skipped it
    # moves them only over an earlier stop that did not, below.
    folded = stopped_write is not None and stopped_write.written and not first_sync
    stopped_links = (
        {
            row: remote
            for write in (stopped_write, *stopped_write.bases)
            for remote, row in write.links.items()
        }
        if stopped_write is not None
        else {}
    )

    def as_key(content_id: str) -> str:
        remote_id = canon.get(content_id, "")
        if not remote_id and content_id in stopped_links:
            return alias(stopped_links[content_id])
        return remote_key(remote_id) if remote_id else row_key(content_id)

    def certain(matches: Mapping[str, str]) -> frozenset[str]:
        """The tracks of ``matches``, each with the row it is read as, no other row or track may be."""
        return _certain(
            cfg, matches, links=links, codes=codes, on_account=on_account, rows=rows, identities=identities
        )

    # R-3025. NOR DOES A STOP THAT SKIPPED REKORDBOX HIDE WHAT AN EARLIER ONE LEFT
    # THERE, so the bases are read from every stop since the last that wrote it.
    left = (
        pair_stopped.left_on_both(stopped_write.bases, track=alias, row=as_key)
        if stopped_write is not None and stopped_write.bases
        else None
    )
    # R-2648. THE ACCOUNT'S BASE, CHOSEN ONCE, so the service's edits are read
    # against the base the merge reads: a folded one has the stopped write's
    # order narrowed to what landed, so a track that never landed is not read
    # as taken off since. A release an earlier sync kept off stays in it, as
    # the record keeps it (U1112), since the stopped write's start never
    # listed it.
    base_ids: tuple[str, ...] = ()
    if not first_sync:
        base_ids = left.account if left is not None else tuple(held.account or ())
        base_ids = pair_merge.distinct((*base_ids, *held.kept_off))
    asked_rows = reader.asked_rows(target.account_id, held)
    # R-3067. READ AS HELD BY THE ACCOUNT, so the service's own edits are told from a person's
    # as they are for a track the snapshot holds.
    off_there: tuple[str, ...] = ()
    if stopped_write is None and not reader.stopped[1] and short is None:
        # NOT WHERE A STOPPED WRITE'S RECORD DID NOT READ, whose moves may have put one first.
        off_there = _own_adds_off_there(
            asked_rows,
            held,
            rekordbox=rekordbox.rows,
            content_of=content_of,
            listed=tuple(listed_order or account_now),
            dates=dates,
            alias=alias,
        )
        base_ids = pair_merge.distinct((*base_ids, *off_there))

    # ── U1112. THE SERVICE'S EDITS ARE NOT A PERSON'S ──────────────────────
    # Only a listing served whole, against a base: a withheld or unread track
    # is never gone (R-1264), and a first sync removes nothing.
    relinked: tuple[Relinked, ...] = ()
    withdrawn: tuple[Named, ...] = ()
    person_took: tuple[str, ...] = ()
    if not first_sync and base_ids and short is None:
        relinks, relinked, withdrawn, person_took = _service_edits(
            reader,
            base_ids=base_ids,
            listed=account_now,
            unread=unread,
            carried=frozenset(held.kept_off),
            tracks=tracks,
            holding=frozenset(rekordbox_keys),
            content_of=content_of,
            rows=rows,
            names=names,
            alias=alias,
            asked_under=asked_under,
        )
        for remote_id, key in relinks.items():
            # The new release is read as the row's key, so the merge sees the
            # track held all along, and the link is recorded for the next sync.
            aliased[remote_id] = key
            made[remote_id] = content_of[key]
            known[remote_id] = content_of[key]
    # R-2648. A row relinked to a release another row of its recording took is
    # kept as a withdrawn one is, its gone releases held in the base.
    kept_keys = {named.key for named in withdrawn} | {
        kept.named.key for kept in relinked if kept.kept_off
    }

    # ── the account now, as keys ────────────────────────────────────────────
    readable_keys = {alias(remote_id) for remote_id in account_now}
    # R-1264. Each key at its first release's place, an unread release
    # included, as the base places it, so nobody's edit reads as a reorder.
    account_keys = list(
        pair_merge.distinct(
            alias(remote_id)
            for remote_id in (listed_order or account_now)
            if alias(remote_id) in readable_keys
        )
    )
    # R-1264. An unread track is never read as taken off the account, nor
    # offered to it, since the account already lists it.
    unread_keys = {alias(remote_id) for remote_id in unread} - readable_keys
    siblings: dict[str, Named] = {}
    for remote_id in account_now:
        key = alias(remote_id)
        said = tracks[remote_id]
        shown = Named(
            key=key,
            artist=str(said.get("artist") or ""),
            title=str(said.get("title") or ""),
            remote_id=remote_id,
            content_id=known.get(remote_id, ""),
        )
        if key != remote_key(remote_id):
            siblings[remote_id] = shown
        if key not in names:
            names[key] = shown

    # ── the bases ───────────────────────────────────────────────────────────
    base: pair_merge.Base | None = None
    readded: set[str] = set()
    unseen: set[str] = set()
    # U202. Each side's moments, used only where a base exists. A row held
    # as two releases was added when the later was.
    account_added: dict[str, Any] = {}
    for remote_id, said in dates.items():
        moment = placeholders.parse_hearted(said)
        key = alias(remote_id)
        if moment is not None and (key not in account_added or moment > account_added[key]):
            account_added[key] = moment
    account_readded: set[str] = set()
    rekordbox_added: dict[str, Any] = {}
    rekordbox_removed: dict[str, Any] = {}
    if not first_sync:
        # A WITHHELD TRACK IS NOT A REMOVED ONE. Which tracks were left out
        # is not known, so none is read as gone nor offered as an addition.
        # U1112. NOR IS A WITHDRAWN ONE, nor one to offer back.
        served = set(account_keys)

        def seen(ids: Iterable[str]) -> tuple[str, ...]:
            """The keys of a base's ids that this reading of the account can say are gone."""
            return tuple(
                key
                for key in pair_merge.distinct(alias(one) for one in ids)
                if (short is None or key in served)
                and key not in unread_keys
                and key not in kept_keys
            )

        base_account = seen(base_ids)
        unseen = {alias(one) for one in base_ids} - set(base_account)
        # A RE-ADD IS A TRACK NONE OF WHOSE BASE MEMBERSHIPS SURVIVES, so a
        # track held twice that lost one copy was not taken out and put back.
        from cratekit.modules.outbound import pairs as _pairs

        base_members = (
            tuple(_pairs.Membership(content_id, row_id) for content_id, row_id in left.rekordbox)
            if left is not None
            else tuple(held.rekordbox or ())
        )
        base_rows: dict[str, set[str]] = {}
        for member in base_members:
            base_rows.setdefault(member.content_id, set()).add(member.row_id)
        current_rows: dict[str, set[str]] = {}
        for row in rekordbox.rows:
            current_rows.setdefault(row.content_id, set()).add(row.row_id)
        # R-3195. A ROW PUT IN FOR ONE LEFT IN THE COLLECTION IS ITS TRACK where a side has it no
        # more, or its removal reads as an addition on the other. NEVER WHILE A STOP IS ON RECORD or
        # one did not read, nor off a short listing, which may not show another release.
        stood_for: Mapping[str, str] = {}
        if stopped_write is None and not reader.stopped[1] and short is None:
            stood_for = _stood_for(
                reader,
                {member.content_id for member in base_members},
                matched=held.matched,
                links=links,
                # A LINK SAYS WHOSE ROW IT IS NOW: one a sync that skipped a side recorded since
                # says nothing of whose it was at the last whole one.
                linked=frozenset(recorded[one] for one in held.account or () if one in recorded),
                live=live,
                then=frozenset(base_account),
                listed=frozenset(account_keys),
                content_of=content_of,
                rows=rows,
                identities=identities,
                codes=codes,
                on_account=on_account,
                tied=frozenset(named.content_id for named in tied),
            )

        def held_as(content_id: str) -> str:
            """The key a row is read as for which tracks rekordbox held, and when it went."""
            return stood_for.get(content_id) or as_key(content_id)

        base_rekordbox = tuple(held_as(member.content_id) for member in base_members)
        # R-3281. A ROW A SYNC PUT IN FOR ANOTHER IT HAD TAKEN OUT is that track's, and no addition,
        # but for one a person has put in since.
        track_rows: dict[str, set[str]] = {}
        for key, content_id in (*((as_key(row), row) for row in current_rows), *content_of.items()):
            track_rows.setdefault(key, set()).update(current_rows.get(content_id, ()))
        base_rekordbox += tuple(
            key
            for key, own in ((held_as(row), said.get(_pairs.ROW_BACK)) for row, said in held.rows_out.items())
            if own and key in base_account and key not in base_rekordbox and track_rows.get(key, set()) <= {own}
        )
        readded = {
            held_as(content_id)
            for content_id, row_ids in current_rows.items()
            if content_id in base_rows
            and not (row_ids & base_rows[content_id])
            # R-3281. Nor one a sync took out and put in again itself.
            and row_ids != {held.rows_out.get(content_id, {}).get(_pairs.ROW_BACK)}
        }
        # A folded base dates from when the stopped write that began it did.
        synced = (
            stopped_write.bases[0].at if left is not None else placeholders.parse_hearted(held.synced)
        )
        # R-990. Re-added on the account: dated later than both the base's own
        # date for it and the base's sync. One the base never dated is not.
        if synced is not None:
            stood: dict[str, Any] = {}
            for remote_id, said in left.dates.items() if left is not None else ():
                key, moment = alias(remote_id), placeholders.parse_hearted(said)
                if moment is not None and (key not in stood or moment > stood[key]):
                    stood[key] = moment
            for remote_id in account_now:
                key = alias(remote_id)
                was = placeholders.parse_hearted(held.account_added.get(remote_id))
                now = account_added.get(key)
                since = synced
                if left is not None and len(stopped_write.bases) > 1:
                    # R-3025. ONE BOTH SIDES HELD AT A LATER STOP is dated from that stop,
                    # and one no snapshot dated from the stop whose base holds it. A date
                    # the snapshot recorded is still no change, whatever Tidal's clock says.
                    since = left.agreed.get(key, synced)
                    was = was or since
                if left is not None and remote_id in left.dates:
                    # R-3037. HELD TO THE DATE A STOP READ, one alone too: both are Tidal's, so
                    # its clock ahead of this one shows no change. A STOP'S OWN ADD HAS ONE only
                    # where that write read it back (R-3045), and with none is, over one stop, no
                    # change, since Tidal may date it later than that stop.
                    was = stood.get(key, since)
                if (
                    key in base_account
                    and was is not None
                    and now is not None
                    and now > was
                    and now > since
                ):
                    account_readded.add(key)
        # REKORDBOX'S MOMENTS: a live row's ``created_at`` is its add, a base
        # row marked removed carries its removal in ``updated_at``. A row gone
        # outright, or under a track the collection lost, says no moment.
        stamped = playlist_pair.stamps(reader.db, rekordbox.playlist_id)
        for row in rekordbox.rows:
            stamp = stamped.get(row.row_id)
            if stamp is None or stamp.created is None:
                continue
            key = as_key(row.content_id)
            if key not in rekordbox_added or stamp.created > rekordbox_added[key]:
                rekordbox_added[key] = stamp.created
        readded |= _another_put_in(
            held, track_rows, then={member.row_id for member in base_members},
            there={row.row_id for row in rekordbox.rows}, content_of=content_of, alias=alias,
        )
        copied = _copies_added(held, base_rows, current_rows)
        readded |= {key for key, content_id in content_of.items() if content_id in copied}
        for content_id, row_ids in base_rows.items():
            if content_id in current_rows:
                continue
            read = [stamped.get(row_id) for row_id in sorted(row_ids)]
            if read and all(
                one is not None
                and one.removed
                and one.content_id == content_id
                and one.updated is not None
                for one in read
            ):
                rekordbox_removed[held_as(content_id)] = max(
                    one.updated for one in read if one is not None and one.updated is not None
                )
        # The moments a person took out ``key``'s own row, or another of its recording.
        taken_out = partial(
            _taken_out_since, reader, stamped=stamped, codes=codes, alias=alias, as_key=as_key,
            own={one.get(_pairs.ROW_GONE) for one in held.rows_out.values()},
        )
        # R-3281. A ROW A SYNC TOOK OUT ITSELF is no person's removal, so one the account dates later
        # than the list that sync read was put back there since, whether or not the snapshot dated it.
        for content_id, said in held.rows_out.items():
            key, at = held_as(content_id), placeholders.parse_hearted(said[_pairs.ROW_AT])
            now = account_added.get(key)
            if at is None or now is None or now <= at:
                continue
            put_in_again = said.get(_pairs.ROW_BACK)
            if put_in_again != said.get(_pairs.ROW_GONE) and put_in_again in base_rows.get(content_id, ()):
                # A sync that stopped had it back on both sides, which is the base this is read against,
                # and none took it out since.
                continue
            if put_in_again not in (None, said.get(_pairs.ROW_GONE)) and getattr(stamped.get(put_in_again), "updated", None) is None:
                # A person took out what a sync had put in again, and nothing says when.
                continue
            account_readded.add(key)
            # BUT A PERSON MAY HAVE TAKEN IT OUT SINCE, there again by a sync or by hand.
            rekordbox_removed[key] = max([at, *taken_out(key, content_id)])
        if synced is not None and stopped_write is None:
            # R-3355. AND ONE THE LAST WHOLE SYNC PUT ON THE ACCOUNT ITSELF, dated by the account's answer
            # to that add. Not where a sync took its row out since, which the rule above answers.
            by_a_sync = {held_as(content_id) for content_id in held.rows_out}
            for remote_id, at in _put_back_since(held, dates, synced=synced).items():
                key = alias(remote_id)
                if key in by_a_sync:
                    continue
                account_readded.add(key)
                account_added[key] = at
                gone = [one for row in base_rows if held_as(row) == key for one in taken_out(key, row)]
                if gone:
                    rekordbox_removed[key] = max(gone)
        in_order = None
        if left is not None and len(stopped_write.bases) > 1:
            # R-3025. WHO CHANGED THE ORDER IS JUDGED AS IT IS WITHOUT THE OTHER STOPS, or
            # an order the standing one never sent would read as the one the account held.
            if folded:
                alone = pair_stopped.left_on_both(stopped_write.bases[:1], track=alias, row=as_key)
                ids, contents = alone.account, [content_id for content_id, _row in alone.rekordbox]
            else:
                ids = tuple(held.account or ())
                contents = [member.content_id for member in held.rekordbox or ()]
            in_order = pair_merge.Base(
                account=seen((*ids, *held.kept_off)),
                rekordbox=tuple(as_key(content_id) for content_id in contents),
            )
        base = pair_merge.Base(
            account=base_account, rekordbox=base_rekordbox, synced=synced, order=in_order
        )

    based_on = stopped_write
    # R-3131. A row a stop added last, which its own order puts before a track not read.
    unsent: frozenset[str] = frozenset()
    if stopped_write is not None and not first_sync:
        unsent = _unsent_before(stopped_write, held, listed_order or account_now, unread, alias=alias)
    added_unsent: tuple[str, ...] = ()
    if stopped_write is not None and not first_sync and _put_before_unsent(stopped_write, held, unread):
        # R-3081. WHAT IT HELD IS READ AS EVER, AND NO ORDER IS LEFT TO FINISH: the kept order still says
        # the row is owed its place, or that it has it.
        added_unsent = _added_unsent(held, stopped_write)
        # R-3131. BUT NOT OF ONE THAT STOP ADDED, read from its own order, and where a sync before
        # it skipped a side the kept order alone is read.
        if not held.order_left.stops_alone:
            unsent = frozenset()
        stopped_write = None

    taken_off = _own_adds_taken_off(
        asked_rows,
        rows=frozenset(rows),
        holding=frozenset(rekordbox_keys),
        listed=account_now,
        dates=dates,
        alias=alias,
    )
    # R-3067. BUT ONE THE SERVICE SWAPPED OR WITHDREW is kept, as U1112 has it.
    there = {
        key
        for key in map(alias, off_there)
        if key not in kept_keys and key not in readable_keys and key not in unread_keys
    }
    if any(alias(one.track) in there and pair_held.lately(one.at) for one in pair_stopped.standing(asked_rows)):
        # R-3093. TAKEN OFF, OR MOVED FIRST AND THE LIST AN OLD ONE, and nothing here says which.
        raise _own_add_unsure(target, name)
    taken_off |= there

    # U231, R-1416. Read once, before the merge, so the merge and the account
    # write agree; a first sync whose order is not kept is led by rekordbox.
    order_kept = _keeps_order(cfg, rekordbox, home)
    # R-3038, R-3044. Where a sync since the snapshot skipped a side or stopped, the order it left on each,
    # unless a stop is later than it. Never for a pair whose account order is not written.
    judging = order_kept and not first_sync
    listed_keys = tuple(account_keys)
    order_left = _kept_order(held, stopped_write) if judging else None
    stood_before = None
    judged_pair = held
    if order_left is not None:
        # R-3126. WHERE THE ACCOUNT STILL STANDS AS IT DID BEFORE AN ADD over a list that was an old
        # one, what was kept before that add says who changed the order since, and the add's
        # nothing. None is kept where a stop stands behind the pair.
        stood_before = _stood_before(held, order_left, tuple(listed_order or account_now), whole=short is None)
        if stood_before is not None:
            judged_pair = _as_judged(held, stood_before)
            order_left = judged_pair.order_left
    matched = {content_of[key]: key for key in rekordbox_keys}
    surely = _put_in_for(content_of, links, certain=certain)
    put_in: Mapping[str, tuple[str, str]] = {}
    if not first_sync and based_on is None:
        # NEVER WHILE A STOP IS ON RECORD, one that leaves no order to finish among them (R-3081).
        put_in = surely
        if order_kept or not unread_keys:
            # NOR BESIDE A TRACK THAT DOES NOT READ where the account's order is never written: the new
            # row moves the snapshot, which would take in a place given to that track there and not here.
            put_in = {
                **_put_in_before(
                    reader, held, base_members, content_of, links, rows=rows, codes=codes, certain=certain
                ),
                **put_in,
            }

    def order_keys(content_ids: Sequence[str]) -> tuple[str, ...]:
        return _order_keys(content_ids, put_in, as_key=as_key)

    if not first_sync and held.rekordbox is None and left is None and not order_kept:
        # U1220. REKORDBOX'S ORDER IS NOT REMEMBERED AND THE ACCOUNT'S NEVER WRITTEN, so rekordbox's
        # stands as it does on a first sync (R-1416), unless the account's changed since.
        base = replace(base, order=pair_merge.Base(account=base_account, rekordbox=tuple(rekordbox_keys)))
    elif not first_sync and stopped_write is None:
        # R-3070, R-3113. For who changed the order alone, never for which tracks each side held. THE
        # SNAPSHOT'S IS READ SO ONLY WHERE IT SAYS WHOSE ORDER IT IS, or one made on the account and
        # never taken, or a sync's own write to rekordbox, would read as an order made there.
        stood = tuple(as_key(member.content_id) for member in base_members)
        if held.order_told:
            stood = order_keys([member.content_id for member in base_members])
        if judging:
            stood = _with_owed_placed(
                stood,
                held.owed,
                now=rekordbox_keys,
                matches={remote_of(key): row for row, key in matched.items()},
                certain=certain,
                alias=alias,
            )
        if stood != base_rekordbox:
            base = replace(base, order=pair_merge.Base(account=base_account, rekordbox=stood))

    def as_left(left: Any, now: Sequence[str] = listed_keys) -> pair_merge.Stopped:
        """The order ``left`` says each side stood in, as keys, the account read as standing in ``now``.

        R-3044. BESIDE A STOPPED WRITE, a track a person took off the account and added back
        since is left out where it stands as an add leaves it, after every track added no
        later: that is an addition and no reorder. One put before any of those was moved.
        """
        at = placeholders.parse_hearted(left.at) if stopped_write is not None else None
        back = {
            key
            for place, key in enumerate(listed_keys)
            if key in account_readded
            and at is not None
            and account_added[key] > at
            and all(
                (added := account_added.get(one)) is not None and added > account_added[key]
                for one in listed_keys[place + 1 :]
            )
        }
        stood = _stood_in(left, now, shown=listed_keys, alias=alias, order_keys=order_keys, back=back)
        if stood.unseen_moved and stopped_write is not None and left.finishing == stopped_write.run_id:
            leads = _leads_past_stop(
                held,
                left,
                _last_stop(stopped_write),
                listed_order or account_now,
                listed_keys,
                rekordbox_keys,
                gone=frozenset(base.rekordbox).difference(rekordbox_keys),
                own=frozenset(one.track for one in asked_rows),
                alias=alias,
            )
            stood = replace(stood, unseen_moved=leads)
        return stood

    # U225. The account's order is read as the stopped write's target, each
    # side's change of order against what the write left.
    # U234. Also when it stands off the moves' path, unless settled readings
    # after the stop show the person moved it: an off path order alone may be
    # the provider's partial state.
    stopped: pair_merge.Stopped | None = None
    off_path = False
    reordered_since_stop = False
    moved_nothing = False
    stop_passed = False
    stop_finished = False
    finishing_still = False
    ended = False
    unread_moved = False
    moved_unread: frozenset[str] = frozenset()
    unread_unsent = False
    theirs: set[str] = set()
    adds_moved: tuple[str, ...] = ()
    ordered: pair_stopped.StoppedWrite | pair_stopped.Owed | None = None
    taking: tuple[str, ...] = ()
    stop_places: tuple[str, ...] = ()
    if stopped_write is not None:
        reading = tuple(listed_order or account_now)
        # R-3020. The order a later stop owed while finishing this write, where one did.
        # ITS ORDER ALONE: the moves, the readings and the fold are this write's.
        ordered = stopped_write.ordered(reading)
        if stopped_write.sent_nothing:
            # R-3035. IT PLACED ITS OWN ADDS ALONE. One whose row is gone since, listed and kept,
            # may be a person's, so it stays where it stands.
            theirs = {
                one.track
                for one in asked_rows
                if not one.landed
                and one.row not in rows
                and alias(one.track) not in rekordbox_keys
                and alias(one.track) not in taken_off
            }
            ordered = replace(ordered, target=tuple(one for one in ordered.target if one not in theirs))
        off_path = not pair_stopped.reached(
            stopped_write.start, _toward(stopped_write), reading
        )
        # A write that sent no move left no partial state, so an order off its
        # path is a person's (R-1420).
        # R-3038. AND ITS ORDER IS OVER ONCE A SYNC SINCE TOOK ANOTHER, or a person did
        # after one that was finishing it, a side of each skipped: a track taken off can
        # leave the rest standing as that write began.
        finishing_still = order_left is not None and order_left.finishing == stopped_write.run_id
        stop_passed = (
            order_left is not None
            and stopped_write.sent_nothing
            and (
                not finishing_still
                or pair_merge.order_changed(account_keys, as_left(order_left).account)
            )
        )
        snapshot_at = placeholders.parse_hearted(held.synced) if judging else None
        if snapshot_at is not None:
            # R-3076. NOR IS AN ORDER ITS PATH LEAVES THE WRITE'S where one of its own adds stands
            # before a track it read there, whose move is a person's. As before for one that does
            # not read or passed none that does, since a listing dates only what it reads, one the
            # write no longer places or that is to come off, and one the account is known to have
            # held there before.
            adds_moved = tuple(
                one
                for one in pair_stopped.adds_moved(
                    stopped_write,
                    reading,
                    added=lambda one: placeholders.parse_hearted(dates.get(one)),
                    since=snapshot_at,
                    own=frozenset(one.track for one in asked_rows if one.landed),
                )
                if one not in theirs
                and alias(one) not in taken_off
                and not _stood_so(held, one, reading)
            )
        moved_nothing = stop_passed or bool(adds_moved) or (off_path and stopped_write.sent_nothing)
        reordered_since_stop = moved_nothing or _moved_since_stop(
            reader, target, name, held, stopped_write, reading, off_path=off_path, unread=unread
        )
        # R-3041. NOR IS ANYTHING LEFT TO FINISH ONCE A SYNC SINCE FINISHED IT and read it
        # back, asked after every hold above.
        # ONE KNOWN TO BE FROM BEFORE THAT SYNC is nobody's while a list may be that old
        # (R-3061), however long readings agree, and what is finished from it is the order
        # that sync left, never the stopped one it is past.
        ended = order_left is not None and _ended(stopped_write, order_left)
        stop_finished = ended and _since_finished(
            reader, target, name, held, stopped_write, order_left, reading, whole=short is None
        )
        if ended:
            stop_passed = reordered_since_stop = stop_finished
            ordered = replace(ordered, target=order_left.account)
        # R-1446. A MOVE OF UNREAD TRACKS ALONE IS NO REORDER: the merge reads
        # no unread track, so the stopped write is still finished, else its half
        # done order would go into rekordbox. A moved unread track keeps its place.
        kept_after = _kept_after(held, stopped_write)
        if (
            reordered_since_stop
            and not stop_passed
            and not adds_moved
            and unread
            and not _readable_moved(
                stopped_write, kept_after, reading, unread, moved_nothing=moved_nothing
            )
        ):
            # Only the moved unread tracks keep their place.
            moved_unread = _unread_moved(
                stopped_write, kept_after, reading, unread, moved_nothing=moved_nothing
            )
            unread_unsent = moved_nothing
            reordered_since_stop = False
            moved_nothing = False
            unread_moved = True
    if ordered is not None and not reordered_since_stop:
        # R-1432: a finish places an unread track where the stopped write was taking it.
        # R-1446: except one the person moved, and when none can be told apart, all keep place.
        taking = ordered.target
        if unread_moved:
            taking = tuple(one for one in taking if one not in moved_unread) if moved_unread else ()
        stop_places = taking
        holding = set(account_keys)
        finishing_keys = pair_merge.distinct(
            alias(one) for one in ordered.target if alias(one) in holding
        )
        # As the write would have left it had it finished, a track added since
        # staying where it stood.
        account_keys = list(
            pair_merge.distinct(
                alias(one)
                for one in pair_stopped.finished(
                    listed_order or account_now, ordered.target
                )
                if alias(one) in holding
            )
        )
        stopped = pair_merge.Stopped(
            account=finishing_keys,
            rekordbox=tuple(
                as_key(content_id) for content_id, _row in ordered.rekordbox
            ),
            leader=ordered.leader,
        )

        def at_lone_stops() -> bool:
            return _unseen_at_lone_stop(
                held,
                stopped_write,
                listed_keys,
                rekordbox_keys,
                asked=frozenset(alias(one.track) for one in asked_rows),
                alias=alias,
            )

        if finishing_still:
            # R-3038. The sync since that was finishing it may have put that order in rekordbox.
            # R-3041. AN OLD LIST SAYS NOTHING OF A TRACK NOT READ THEN, once it was finished.
            kept = as_left(order_left, tuple(account_keys) if ended else listed_keys)
            stopped = replace(
                stopped,
                rekordbox=kept.rekordbox,
                leader=kept.leader,
                # R-3102. A LATER STOP KEPT IT where no sync skipped a side, and is asked as below.
                unseen_moved=kept.unseen_moved if held.side_skipped else at_lone_stops(),
            )
        elif judging and held.side_skipped:
            # R-3049. NOR DOES A STOP LATER THAN THAT SYNC know of a move it could not read. IT LEADS
            # OVER THE STOPPED ORDER and never ends it, which is finished all the same. A continue
            # of the stop keeps it later than the stop.
            # R-3104. NOR IS THERE ANY TO LEAD FOR where rekordbox stands as the account does, or
            # of or past a track gone from it since the snapshot. One it never held is not gone.
            gone = set(base.rekordbox).difference(rekordbox_keys)
            still = [key for key in listed_keys if key not in gone]
            stopped = replace(
                stopped,
                unseen_moved=(
                    _at_odds(held, listed_keys, rekordbox_keys, alias=alias)
                    and _unseen_at_stop(held.order_left, stopped_write, still, alias=alias)
                    if order_left is None
                    else as_left(order_left).unseen_moved
                ),
            )
        elif judging:
            # R-3073. WITH NO SUCH SYNC the stop itself kept what it could not read, as it began.
            stopped = replace(stopped, unseen_moved=at_lone_stops())
    judged = stopped
    if judged is None and judging:
        # R-3038. NOTHING IS LEFT TO FINISH, so who changed the order since is told from
        # what the last write left, where one since the snapshot skipped a side or stopped.
        def stands(left: Any) -> bool:
            return not pair_merge.order_changed(account_keys, as_left(left).account)

        since = order_left or _order_stopped(held, stopped_write, stands=stands, moved=adds_moved)
        if order_left is not None and adds_moved:
            # R-3076. One not listed at that sync stands there as its add left it.
            since = replace(order_left, account=(*order_left.account, *adds_moved))
        judged = as_left(since) if since is not None else None
    # R-3043. Where the account's order leads, a row of a track it lists and cannot read
    # goes where it lists it, on a first sync too (R-3051). Never off a short listing, which
    # moves no snapshot, so the place is not lost. R-3052. Where a stopped order is finished,
    # each goes where that order has it, never where the interrupted moves left it. R-3079.
    # BESIDE A STOP WITH NOTHING LEFT TO FINISH, only where the order kept since says what is
    # owed. The sync that passes that stop says it, and where rekordbox's order led the stop places
    # each row by it too (R-3118). Where the account's led, by the order it owed those rows (R-3082).
    # R-3117. ONE THAT FINISHES A STOPPED ORDER SAYS IT TOO, or it is lost where that one stops or skips
    # a side. It moves no row by it: that order places them, below.
    followed: Mapping[str, str] = {}
    # R-3121. Those a finish follows for a move alone, and the side whose order it finishes then.
    moved_since: Mapping[str, str] = {}
    finish_led = ""
    places: Sequence[str] = listed_order
    account_stands: Sequence[str] = listed_order
    unread_rows = {alias(one) for one in unread if one in links} & unread_keys
    rekordbox_owed: tuple[str, ...] | None = None
    kept_before: frozenset[str] = frozenset()
    late: frozenset[str] = frozenset()
    before_unread = False
    says_owed = order_left
    judges_unread = judging or order_kept and short is None
    if stopped_write is not None:
        says_owed = None
        if judging:
            says_owed = _says_owed(
                held,
                stopped_write,
                order_left,
                listed=listed_order,
                # With no row, or another in for it, a track Tidal lists stands where it does all the same.
                unread=unread_keys.union(key for row in rows if (key := as_key(row)) not in readable_keys),
                whole=short is None,
                finishing=stopped is not None,
                alias=alias,
                as_key=as_key,
            )
        judges_unread = says_owed is not None
    passed_here = stopped_write is not None and order_left is None
    # AFTER ONE THAT SENT MOVES what is owed is said for the next sync, and this one places as ever (R-3116).
    only_says = passed_here and not stopped_write.sent_nothing
    # THE STOP'S OWN LEADER: a run continued and stopped again leaves what an earlier skipped sync kept.
    places_unread = judges_unread and stopped is None and not only_says and (
        not passed_here or _last_stop(stopped_write).leader == pair_merge.REKORDBOX
    )
    returned: Mapping[str, str] = {}
    # R-3099. And one whose row a sync that skipped a side left so stays there once it reads. R-3150.
    # BESIDE A STOP, only one such a sync named before it, where the account lists it as it was left.
    since: frozenset[str] = frozenset()
    going: Sequence[str] = listed_order or account_now
    if judging and based_on is None:
        missed = _missed_since(held, order_left, alias=alias)
        # R-3151. One the last whole sync had kept off, back beside rows it left alone, is no person's.
        then = base.rekordbox if missed else set(base.rekordbox).difference(map(alias, held.kept_off))
        since = _held_since(order_left, listed=listed_order, then=then, alias=alias)
    elif judging:
        if stopped is not None and ordered is not None:
            going = pair_stopped.finished(going, ordered.target)
        since = _held_beside(held, based_on, listed=listed_order or account_now, alias=alias)
    # R-3114. And one a person gave a place there while it did not read, first read now or at a sync since.
    given: frozenset[str] = frozenset()
    back: Collection[str] = ()
    if judging and based_on is None:
        # R-3151. The withdrawn that a sync which skipped a side was first to miss among them.
        back = {alias(one) for one in (*held.kept_off, *held.returned)} | missed
        given = _place_given(
            held, order_left, base.order or base, listed=listed_order, rows=rekordbox_keys, alias=alias, as_key=as_key
        )
        given = (given | since - back) & readable_keys
    if judges_unread:
        followed, owed = _unread_followed(
            None if first_sync else held,
            says_owed,
            unread={alias(one) for one in unread if one in known} & unread_keys,
            listed=listed_order,
            linked=frozenset(links),
            certain=lambda releases: certain(
                {one: content_of.get(alias(one), known[one]) for one in releases}
            ),
            standing=frozenset(rows),
            matched=matched,
            alias=alias,
            as_key=as_key,
            passing=passed_here,
        )
        if judging:
            # R-3053. What a sync that skips a side says again. ONE THE ACCOUNT DOES NOT LIST is
            # still owed its place unless the order kept before said it was not.
            judged_keys = readable_keys | followed.keys() | _not_owed(says_owed, alias=alias, as_key=as_key)
            rekordbox_owed = tuple(
                row for row in rows if (key := as_key(row)) in owed or key not in judged_keys
            )
            if places_unread:
                # R-3072. One the service withdrew, back where the record keeps it, has not moved.
                returned = _returned_unmoved(
                    held, says_owed, followed, since=since, listed=listed_order, alias=alias
                )
        if short is not None or stopped is not None or only_says:
            followed = {}
    if judging and stopped is not None and ordered is not None and short is None and unread_rows:
        finished = [one for key in account_keys for one in account_now if alias(one) == key]
        if ordered.written and not (finishing_still and stopped.leader == pair_merge.REKORDBOX):
            # R-3121. WHAT IT PUT IN REKORDBOX STANDS, but for a row whose track surely moved since.
            # Not after a sync that finished it by rekordbox's order, which is then the one owed.
            # SINCE THE STOP: from where its moves settled, or it began. Since a later stop read beside
            # it began, too.
            stood_in = [stopped_write.start if unread_unsent else kept_after.order if moved_unread else ()]
            if ordered is stopped_write.owed:
                stood_in.append(ordered.start)
            judge = partial(
                _finish_moved,
                listed=listed_order,
                unread=unread_rows,
                reads={alias(one) for one in finished},
                alias=alias,
            )
            since_stop = judge(stood_in)
            # A SYNC SINCE THAT SKIPPED A SIDE may have put the row where that move had it, so one
            # moved since that sync is followed too, back where it began though it may be.
            since_left = judge([order_left.account]) if finishing_still else {}
            followed = moved_since = {**since_left, **since_stop}
            if followed:
                finish_led = ordered.leader
                # Tidal's is then the later order, though rekordbox's led the one it finishes.
                judged = stopped = replace(stopped, leader=pair_merge.ACCOUNT)
                # AND WHERE IT GOES ON BOTH SIDES is told by the tracks beside it, never by one the
                # stop added there, which stands last until this order is written, nor by one taken
                # off in rekordbox since, which leaves. Where this order puts those so that it has no
                # place among them, by the ones it was moved past.
                gone = set(base.rekordbox).difference(rekordbox_keys)
                began_with = [one for one in listed_order if one in stopped_write.start and alias(one) not in gone]
                placing = [one for one in began_with if one in followed.values()]
                places = _with_unread_placed(finished, [one for one in listed_order if one not in placing], taking)
                for one in placing:
                    was = stood_in[0] if alias(one) in since_stop else order_left.account
                    past = {one, *pair_merge.passed_by(one, began_with, was)}
                    places = _placed_beside(places, one, (began_with, [x for x in began_with if x in past]), listed_order)
                taking = account_stands = places
        else:
            # R-3107. As the finish leaves the account, never as the interrupted moves did.
            account_stands = _with_unread_placed(finished, listed_order, taking)
            places, followed = _finish_followed(
                ordered,
                finished,
                listed_order,
                rekordbox_keys,
                unread=unread_rows,
                moved=moved_unread,
                alias=alias,
            )
    if judging and stopped is None and passed_here and not places_unread and short is None:
        # R-3082. THE ACCOUNT WAS REORDERED SINCE THE STOP, so nothing is finished, and where it
        # lists a track now is the order that leads. WHERE A ROW IS PLACED, so is each the rule
        # above reads as moved beside it: one placed alone of two that traded places is half of
        # that trade, an order nobody made.
        placed = _since_followed(
            stopped_write,
            kept_after.order if kept_after is not None else (),
            listed_order,
            unread=unread_rows,
            alias=alias,
        )
        beside = {key: one for key, one in followed.items() if key in unread_rows}
        followed = {**beside, **placed} if placed else {}
    known_then = {member.content_id for member in held.rekordbox or ()} if held is not None else set()
    off_now = _off_now(withdrawn, held, order_left, listed=listed_order or account_now, known=known_then, alias=alias)
    stay = (since | given) & readable_keys & set(rekordbox_keys)
    if stopped is not None and not followed:
        places = going
    if judging and places_unread and short is None:
        followed = {key: one for key, one in followed.items() if key not in returned}
    if judging and places_unread and rekordbox_owed is not None:
        # R-3081. A row a sync that skipped a side added there stays before the one it was put
        # before, and STILL OWED THAT PLACE until Tidal has it, or a sync that skips Tidal forgets
        # it. A list served short says nothing of it.
        added = _added_there(held, order_left, listed_order, added_unsent, alias=alias, as_key=as_key)
        # As that sync left the account, a stop's own adds since behind it (R-3132).
        as_added = (*order_left.account, *added_unsent) if added else ()
        # R-3130. ONE OUR OWN ORDER THEN MOVED UP ITS LIST TOO, only where nothing is in doubt: a list
        # served short, or a track the order kept could not place, leaves unsaid who moved what.
        sure = short is None and bool(added) and not order_left.unseen
        late = frozenset()
        if sure:
            late = added - _moved_since(as_added, listed_order, added, alias=alias)
        elif added:
            synced_there = map(alias, held.account or ())
            late = _still_last(synced_there, map(alias, as_added), map(alias, listed_order), added)
        # R-3133. BEFORE ONE THAT READS NOW TOO, which that add left it behind: read again, it stands on
        # the account where it did. OFF A SHORT LIST AS WELL, whose order of the tracks that read goes
        # into rekordbox and would undo the place there.
        behind = _left_behind(order_left, late, rekordbox_keys, alias=alias, as_key=as_key) if late else frozenset()
        # R-3131. BESIDE A STOP THIS SYNC PASSES the row's place is said by what that stop kept.
        # NOT ONE MOVED IN REKORDBOX SINCE from just before that track.
        if unsent and (stopped_write is None or passed_here and says_owed.stops_alone):
            asked = tuple(map(as_key, says_owed.rekordbox))
            late |= unsent.difference(*_parted(asked, rekordbox_keys, unread_rows, unsent, beside=()).values())
        again = {alias(one): one for one in reversed(account_now) if alias(one) in behind}
        if late and (followed or again):
            stood = tuple(map(as_key, says_owed.rekordbox))
            # A row with no track there stands between two as one not read does.
            absent = set(stood).difference(map(alias, listed_order))
            # NOR DOES IT PASS ONE THAT DID NOT READ THAT A PERSON MAY HAVE MOVED PAST SUCH A ROW SINCE,
            # one no longer owed its place among them.
            since_synced = set(stood).difference(map(alias, held.account or ()))
            put_there = (
                _moved_past(as_added, listed_order, {*unread_keys, *again}, since_synced, alias=alias)
                if sure
                else frozenset()
            )
            still = [one for one in account_now if alias(one) not in again]
            fixed = (*still, *(one for one in listed_order if alias(one) in put_there))
            places = _put_before(listed_order, fixed, stood, {**again, **followed}, late | absent, alias=alias)
            kept_before = _passed(listed_order, places, late, alias=alias)
            # Said only of a row put just before one still not read, never of one that passes it on the way.
            before_unread = any(
                run.intersection(map(alias, pair_merge.passed_by(followed[key], places, listed_order)))
                for key, run in _just_before(stood, followed, late | absent).items()
            )
        owing = {*rekordbox_owed, *(row for row in rows if as_key(row) in (late if short is not None else kept_before))}
        rekordbox_owed = tuple(row for row in rows if row in owing)
    # R-3054. Only a row a past sync linked, and that this playlist holds. NEVER WHERE A STOPPED WRITE
    # WAITS, whose own moves stand on the account, nor off a short listing, which places none.
    counting = {alias(one) for one in unread if one in links} & unread_keys & set(rekordbox_keys)
    owed_now = {alias(one) for one in held.owed} if judging else set()
    unread_move = (
        pair_model.UnreadMove(
            unread=frozenset({alias(one) for one in unread if one in known} & unread_keys),
            counting=frozenset(counting),
            reads=frozenset(readable_keys),
            linked=frozenset(links),
            certain=certain(
                {remote_of(key): row for row, key in matched.items() if key in owed_now}
                | {
                    one: content_of.get(alias(one), known[one])
                    for one in _in_question(held, unread, known=known, links=links, alias=alias)
                }
            ),
            standing=frozenset(rows),
            matched=matched,
            unseen=frozenset(unread_keys | kept_keys),
            aliased=dict(aliased),
            canon={row: one for row, one in canon.items() if one},
            put_in=dict(put_in),
        )
        if judging
        and stopped_write is None
        and short is None
        and set(rekordbox_keys).intersection(alias(one) for one in unread if one in links)
        else None
    )
    unread_reordered, unread_newer = (
        counted_move(unread_move, judged_pair, listed_order, asked=asked_rows, dates=dates)
        if unread_move is not None
        else (False, False)
    )
    # R-3080, R-3106. ONE THAT KEEPS ITS PLACE in rekordbox, whether or not another follows the
    # account, is put where every other track stands on the side of it rekordbox has it on, since
    # the row before it may itself have moved. One with no such place goes behind that row, and is
    # named. Where a stopped order is finished, only beside a row that order places (R-3107).
    listed_as = [alias(one) for one in account_stands]
    leading: tuple[str, ...] = ()
    unplaced: frozenset[str] = frozenset()
    keeping: frozenset[str] = frozenset()
    if stopped is None or followed.keys() & set(rekordbox_keys):
        keeping = frozenset(unread_keys & set(rekordbox_keys)) - followed.keys()
    # A track rekordbox gained since the last sync stays ahead of one where the account has it so. NOT
    # ONE IT HELD AT A SYNC SINCE that skipped a side or stopped, which a person may have moved since,
    # and none where the account's order is never written, for which no such sync is kept.
    stood_then = () if first_sync else base.rekordbox
    held_then = frozenset(stood_then)
    gained = frozenset(rekordbox_keys) - held_then if order_kept else frozenset()
    if judging and stopped is None and held.order_left is not None:
        # Kept beside a stop later than it too, where the order it left judges nothing.
        gained -= {as_key(content_id) for content_id in held.order_left.rekordbox}
    # EVERY ROW A SHORT LISTING DOES NOT SHOW is put so beside them, or the place this sync gives it
    # would read as a person's at the next.
    withheld: frozenset[str] = frozenset()
    if keeping and short is not None:
        withheld = frozenset(rekordbox_keys) - readable_keys - unread_keys
    if followed or keeping or stay or kept_before:
        leading = tuple(
            key for key in map(alias, places) if key not in stay and (key in readable_keys or key in followed)
        )
        if moved_since:
            # The moved are lifted out first, so a row that stood behind one is not carried off with it.
            staying = [key for key in rekordbox_keys if key not in followed]
            reads = [key for key in leading if key not in followed]
            placed_as = pair_merge.distinct(map(alias, places))
            leading, unplaced = pair_merge.standing_as(
                reads, staying, set(staying).difference(reads), placed_as
            )
            for key in (one for one in placed_as if one in followed):
                by_reads = [one for one in placed_as if one == key or one in reads]
                leading = _placed_beside(leading, key, (placed_as, by_reads))
        else:
            # THE ROWS THAT READ FIRST, so that one that does not is held to rekordbox's side of them too.
            # One with no place goes behind a track rekordbox gained only where ``places_unread`` holds,
            # so never at the finish of a stopped order.
            leading = _with_rows_left(
                leading,
                rekordbox_keys,
                listed_as,
                stay.difference(leading),
                reads=stay,
                given=given,
                held_then=held_then,
                stood=stood_then,
                # R-3150. Once nothing of a stop is finished, where the account has them may be a person's place.
                own=frozenset(alias(one.track) for one in asked_rows) if stopped is not None else frozenset(),
                # R-3133. One of these goes behind a row a skipped sync added last, put before it in rekordbox.
                last=late,
            )
            leading, unplaced = pair_merge.standing_as(
                leading, rekordbox_keys, keeping | withheld, listed_as, gained if stopped is None else ()
            )
            leading = _with_rows_left(
                leading,
                rekordbox_keys,
                listed_as,
                unplaced,
                reads=(),
                held_then=held_then if judging and places_unread and short is None else frozenset(listed_as),
            )
    # R-3407. FOR THE ORDER ALONE, never for which tracks and files each side keeps.
    stands_at: dict[str, str] = {}
    ordering, placed_keys = base, tuple(rekordbox_keys)
    if base is not None and based_on is None and judged is None and short is None and not (unread or leading):
        stands_at = _stands_at(
            held, base, second, rekordbox, content_of=content_of, links=links,
            listed=frozenset(account_keys).difference(taken_off),
        )
        ordering, placed_keys = _placed_by(base, rekordbox_keys, stands_at, content_of=content_of)
    merged = pair_merge.merge(
        ordering,
        pair_merge.Side(
            tuple(account_keys),
            frozenset(account_readded),
            added_at=account_added,
            listed=leading,
            reordered=unread_reordered,
            newer=unread_newer,
        ),
        pair_merge.Side(
            placed_keys,
            frozenset(readded),
            added_at=rekordbox_added,
            removed_at=rekordbox_removed,
        ),
        stopped=judged,
        order_kept=order_kept,
        taken_off=taken_off,
    )

    first_release = {alias(one): one for one in reversed(listed_order)}
    # Those of ``given`` the account's order is written for, no other track following one there.
    sent = (
        pair_merge.out_of_run(listed_as, merged.order, given)
        if merged.leader == pair_merge.ACCOUNT
        else frozenset()
    )

    # ── what rekordbox is asked: adds need a live row, never a row without a file
    rekordbox_held = set(rekordbox_keys) - set(merged.remove_rekordbox)
    adds: list[str] = []
    acquire: dict[str, dict[str, Any]] = {}
    awaiting: list[Named] = []
    on_hold: list[Named] = []
    landing_unread: list[Named] = []
    landing_undone: list[Named] = []
    ambiguous: list[Named] = []
    lacking = [
        remote_of(key) for key in merged.add_rekordbox if remote_of(key) not in known
    ]
    def here() -> dict[str, tuple[str, ...]]:
        """ISRC to this playlist's own rows, from the database or else the row's file."""
        codes: dict[str, list[str]] = {}
        for row in rows.values():
            code = asked_under.get(row.content_id)
            if code is None:
                code = match.isrc_token(row.isrc) or pair_read.file_identity(cfg, row.path)[0]
            if code:
                codes.setdefault(code, []).append(row.content_id)
        return {code: tuple(ids) for code, ids in codes.items()}

    found_rows = _owned(reader, target.account_id, tracks, lacking, here=here)
    # Live and staying: a second membership would be the same track twice.
    live_here = {
        content_of[key] for key in rekordbox_keys if key in rekordbox_held and key in content_of
    }
    queued_before = _queued(reader, target.account_id)
    for key in merged.add_rekordbox:
        remote_id = remote_of(key)
        content_id = known.get(remote_id, "")
        if not content_id:
            answer = found_rows.get(remote_id, ())
            if len(answer) == 1:
                content_id = answer[0]
                made[remote_id] = content_id
                known[remote_id] = content_id
            elif len(answer) > 1 and len(staying := [one for one in answer if one in live_here]) == 1:
                # U1112. ONE OF THEM IS A ROW THIS PLAYLIST HOLDS AND KEEPS, so the
                # track is that row, never ambiguous and dropped.
                content_id = staying[0]
                made[remote_id] = content_id
                known[remote_id] = content_id
            elif len(answer) > 1:
                ambiguous.append(
                    _with_reason(names[key], f"{len(answer)} library rows carry its ISRC")
                )
                continue
        if content_id:
            content_of[key] = content_id
            rekordbox_held.add(key)
            if content_id not in live_here:
                adds.append(content_id)
            continue
        if land_again := _undone(reader, tracks.get(remote_id)):
            # R-3304. ITS FILE IS IN THE LIBRARY, so it is never downloaded beside it.
            landing_undone.append(_with_reason(names[key], land_again.command))
        elif remote_id in queued_before:
            awaiting.append(names[key])
        elif held_for_choice(held, remote_id, dates):
            # U221. A twin's missing track waits for the author's choice until
            # ``sync release``; asked before another pair's job (R-1385).
            on_hold.append(names[key])
        elif (
            match.isrc_token((tracks.get(remote_id) or {}).get("isrc")) and reader.landings[1]
        ):
            # R-1383. AN UNREADABLE LANDING RECORD IS NEVER NO LANDING: it may
            # have brought this track in, found by ISRC, so the track waits.
            landing_unread.append(names[key])
        elif why := _queued_elsewhere(reader, target, remote_id):
            # R-1385. ONE DOWNLOAD FOR THE LIBRARY, whichever pairs list it.
            awaiting.append(_with_reason(names[key], why))
        else:
            acquire[remote_id] = dict(tracks[remote_id])
    order = tuple(
        stands_at.get(key, content_of[key]) for key in merged.order if key in rekordbox_held and key in content_of
    )
    change = playlist_pair.Change(
        playlist_id=rekordbox.playlist_id,
        before=rekordbox.memberships(),
        adds=tuple(dict.fromkeys(adds)),
        removes=tuple(
            content_of[key] for key in merged.remove_rekordbox if key in content_of
        ),
        order=tuple(dict.fromkeys(order)),
    )

    # ── what the account is asked ───────────────────────────────────────────
    account_adds = tuple(
        remote_of(key)
        for key in merged.add_account
        if remote_of(key) and key not in unseen and key not in unread_keys
    )
    account_removes: tuple[str, ...] = ()
    account_order: tuple[str, ...] | None = None
    account_before: tuple[str, ...] = ()
    order_unkept = False
    order_skipping: tuple[str, ...] | None = None
    adds_before = False
    ours_before = tuple(held.put_before) if held is not None else ()
    put_there = {alias(one) for one in ours_before}
    row_order: tuple[str, ...] | None = None
    if short is None:
        # U208. Every release of a removed track goes.
        account_removes = tuple(
            dict.fromkeys(
                one
                for key in merged.remove_account
                for one in (
                    [held for held in account_now if alias(held) == key] or [remote_of(key)]
                )
            )
        )
        # R-1264. Every listed id, unread ones included, so the order is whole.
        # R-3121. NOT ONE FOLLOWED FOR A MOVE: put back there after a stop, it is owed no place.
        after = pair_merge.appended(listed_order or account_now, account_removes, account_adds)
        # R-3081. WRITTEN THERE TOO, or the sides are recorded apart on the unread track, which
        # nobody moved, and the next move of the row there takes that track along.
        put_before = bool(kept_before) and merged.leader == pair_merge.ACCOUNT
        if merged.leader == pair_merge.ACCOUNT:
            placing = {
                key: one
                for one in reversed(after)
                if (key := alias(one)) not in unread_keys or key in followed and key not in moved_since
            }
            row_order = tuple(placing[key] for key in merged.order if key in placing)
        firsts = pair_merge.distinct(
            alias(one) for one in after if alias(one) not in unread_keys
        )
        wanted_keys = pair_merge.as_held(merged.order, set(firsts))
        # U231. Only a pair that keeps the account's order has it written.
        order_unkept = wanted_keys != firsts and not order_kept
        # R-3131. NEVER BEHIND A ROW A PERSON MOVED FROM JUST BEFORE IT in rekordbox, where our own
        # order put that row there, or its move takes the track along: it goes behind the one ahead
        # of them both. A row that always stood there takes it along, as it did.
        stood_there: Sequence[str] = ()
        placed_there: set[str] = set()
        if stopped is not None and not first_sync:
            stood_there = stopped.rekordbox
            placed_there = put_there | set(map(alias, ordered.target)).difference(map(alias, held.account or ()))
        elif stopped_write is None and not first_sync and (
            merged.leader == pair_merge.REKORDBOX
            or not pair_merge.order_changed(listed_as, list(map(alias, held.account or ())))
        ):
            stood_there, placed_there = base.rekordbox, put_there
        parted = _parted(
            stood_there, merged.order, unread_rows, placed_there, beside={*map(alias, account_adds)}
        )
        # MOVED PAST IT ALONE, no track that reads stands elsewhere, and it is sent all the same.
        traded = bool(parted) and order_kept and stopped is None
        if (wanted_keys != firsts or put_before or traded) and not order_unkept:
            if put_before:
                # Each unread one placed too, so a row this write adds stays on its side of it.
                wanted_keys = pair_merge.as_held(merged.order, {*firsts, *followed})
            # A row's releases move together.
            account_order = _with_unread_placed(
                [
                    one
                    for key in wanted_keys
                    for one in after
                    if alias(one) == key and followed.get(key, one) == one
                ],
                [one for one in after if alias(one) not in sent],
                taking,
                never={one: parted[alias(one)] for one in unread if alias(one) in parted},
                alias=alias,
            )
            account_before = tuple(listed_order or account_now)
            if wanted_keys == firsts and account_order == after:
                account_order, account_before = None, ()
        order_skipping = account_order
        if order_kept and (unsent or account_adds and stopped_write is None):
            # R-3131. A ROW THIS SYNC ADDS IS PUT BEFORE THE TRACK NOT READ IT STANDS JUST BEFORE
            # IN REKORDBOX, whichever side leads, or the sides are recorded apart on that track and
            # the next move of the row on the account takes it along. No track that reads moves for it.
            as_added = account_order or after
            passing = _put_before(
                as_added,
                [one for one in as_added if one not in unread],
                merged.order,
                {alias(one): one for one in reversed(as_added) if alias(one) in unread_rows | followed.keys()},
                {*map(alias, account_adds), *unsent, *set(merged.order).difference(map(alias, as_added))},
                alias=alias,
            )
            if adds_before := passing != as_added:
                account_order, account_before = passing, tuple(listed_order or account_now)
                put_there |= _passed(as_added, passing, {alias(one) for one in as_added}, alias=alias)
        put_there |= kept_before
        ours_before = _put_just_before(account_order or after, put_there, unread, alias=alias)

    # R-3137. Not once a sync since finished that order: what is placed again is then what it
    # left, with any move of a person's it kept. NOR ONE THIS FINISH FOLLOWS (R-3121), nor one
    # beside it that keeps its place (R-1446), which its order has where the person put it. NOR FOR
    # AN ORDER SENT TO PLACE AN ADD ALONE (R-3131), which finishes nothing.
    unread_finished = (
        tuple(one for one in stop_places if one in unread and alias(one) not in moved_since)
        if order_skipping is not None and not ended
        else ()
    )
    if stood_before is not None and account_order is not None:
        _agreed_before(reader, target, held, name, stood_before, account_before)
    for remote_id in acquire:
        reader.asked.setdefault(remote_id, (target.key, name))
    rows_for = _rows_for(
        cfg, {**known, **links, **made}, live=live, content_of=content_of, rows=rows, identities=identities,
        codes=codes,
    )
    plan = PairPlan(
        target=target,
        name=name,
        rekordbox_name=rekordbox.name,
        first=merged.first,
        merged=merged,
        account_now=account_now,
        rekordbox_before=rekordbox.memberships(),
        change=change,
        account_adds=account_adds,
        account_removes=account_removes,
        account_order=account_order,
        order_skipping=order_skipping,
        adds_before=adds_before,
        put_before=ours_before,
        unmatched=tuple(unmatched),
        acquire=acquire,
        awaiting=tuple(awaiting),
        on_hold=tuple(on_hold),
        landing_unread=tuple(landing_unread),
        landing_undone=tuple(landing_undone),
        ambiguous=tuple(ambiguous),
        tied=tuple(tied),
        siblings=siblings,
        links=made,
        names=names,
        content_of=content_of,
        stands_at=stands_at,
        rows_for=rows_for,
        files_left=_files_left(
            cfg, held, rekordbox, left_alone, second, content_of=content_of, gone=frozenset(merged.remove_rekordbox)
        ),
        rows_put_in={remote_of(key): row for row, (key, _linked) in surely.items()},
        row_marks=playlist_pair.marks(reader.db, {*rows, *(row for one in rows_for.values() for row in one)}),
        person_took=person_took,
        withheld=short.block() if short is not None else None,
        unread=tuple(
            Named(
                key=alias(remote_id),
                artist=one.artist,
                title=one.title,
                remote_id=remote_id,
                content_id=known.get(remote_id, ""),
                reason=one.why,
            )
            for remote_id, one in unread.items()
        ),
        home=home,
        account_dates=dict(dates),
        account_before=account_before,
        account_listed=tuple(listed_order or account_now),
        read_at=listed_at,
        rows_out_as_another={} if base is None else {
            one: row for one in held.rows_out if (row := content_of.get(held_as(one), one)) != one
        },
        listed_at=listed_at if stopped_write is not None else "",
        stops_sent_at=pair_stopped.last_sent(stopped_write.stops) if stopped_write is not None else "",
        order_judged=judging,
        stood_before=stood_before.account if stood_before is not None else (),
        # R-3049. Where a later sync kept the order, that says where the account was left.
        stop_ways=(
            stopped_write.ways
            if stopped_write is not None and order_left is None
            else ()
        ),
        stop_left=_stop_left(held, stopped_write, tuple(listed_order or account_now)),
        stop_began=stopped_write.start if stopped_write is not None else (),
        ways_gone=_ways_gone(held, stopped_write, () if short is not None else tuple(listed_order or account_now)),
        finishing=(
            based_on.run_id
            if (folded or stopped is not None or reordered_since_stop)
            else ""
        ),
        finishing_order=stopped is not None,
        finish_led=finish_led,
        finishing_off_path=stopped is not None and off_path,
        reordered_since_stop=reordered_since_stop,
        finishing_folded=folded,
        finishing_over=(
            based_on.bases[0].run_id if left is not None and not folded and not first_sync else ""
        ),
        stop_moved_nothing=moved_nothing,
        stop_passed=stop_passed,
        stop_finished=stop_finished,
        stop_went=(
            pair_stopped.went_since(
                stopped_write,
                placeholders.parse_hearted(held.order_left.at) if held.order_left is not None else None,
            )
            if stopped_write is not None and held is not None
            else ()
        ),
        stop_unread_moved=unread_moved,
        stop_unread_others=bool(moved_unread) and bool(set(unread) - moved_unread),
        stop_unread_unsent=unread_unsent,
        unread_finished=unread_finished,
        order_unkept=order_unkept,
        unread_placed=(
            tuple(followed[key] for key in merged.order if key in followed)
            if merged.leader == pair_merge.ACCOUNT
            else ()
        ),
        unread_behind=before_unread and merged.leader == pair_merge.ACCOUNT,
        unread_unplaced=(
            tuple(
                names[key]
                for key in merged.order
                if key in unplaced & unread_keys and pair_merge.passed_by(key, merged.order, listed_as)
            )
            if merged.leader == pair_merge.ACCOUNT
            else ()
        ),
        unread_held=(
            tuple(returned[key] for key in merged.order if key in returned)
            if merged.leader == pair_merge.ACCOUNT and short is None
            else ()
        ),
        rows_held=(
            _rows_held(
                judged_pair.order_left if held is not None else None,
                # R-3151. None beside a stop but those named before it: what it sent may be what moved.
                (since.union(returned, given, off_now) if based_on is None else since).difference(merged.remove_rekordbox),
                off=off_now,
                listed=listed_order,
                rows=rekordbox_keys,
                alias=alias,
                content_of=content_of,
                known=known_then,
            )
            if merged.leader == pair_merge.ACCOUNT
            else ()
        ),
        # By the release listed first, as ``rows_held`` names each.
        places_kept=(
            tuple(one for key, one in first_release.items() if key in given)
            if merged.leader == pair_merge.ACCOUNT
            else ()
        ),
        places_sent=tuple(one for key, one in first_release.items() if key in sent),
        returned=(
            ()
            if first_sync
            else _still_returned(
                held,
                order_left,
                based_on,
                # R-3114. Never one a person gave its place, which is owed though it does not read again.
                {key: one for key, one in returned.items() if key in back}
                if merged.leader == pair_merge.ACCOUNT
                else {},
                followed,
                unread={alias(one): one for one in reversed(tuple(unread)) if alias(one) in unread_keys},
                rows=rekordbox_keys,
                as_key=as_key,
                alias=alias,
            )
        ),
        row_order=row_order,
        rekordbox_owed=rekordbox_owed,
        unread_reordered=unread_reordered,
        unread_move=unread_move if merged.leader == pair_merge.REKORDBOX else None,
        relinked=relinked,
        withdrawn=withdrawn,
        own_adds_off=tuple(one for one in account_removes if alias(one) in taken_off),
        taken_off_there=tuple(content_of[key] for key in merged.remove_rekordbox if key in there),
    )
    if base is None:
        # A FIRST SYNC ONLY ADDS, so waiting would settle nothing for it either.
        return plan
    if short is None:
        _let_go_asked(
            reader,
            target.account_id,
            held,
            frozenset(listed_order or account_now),
            staying=frozenset(row.row_id for row in rekordbox.rows),
        )
    awaited = _own_adds_awaited(
        asked_rows,
        rows=frozenset(rows),
        holding=frozenset(rekordbox_keys),
        listed=frozenset(listed_order or account_now),
        alias=alias,
    )
    if not _stands_as_synced(
        plan,
        held,
        listed=tuple(listed_order or account_now),
        base=base,
        account_keys=[alias(one) for one in account_now],
        rekordbox_keys=rekordbox_keys,
        own=frozenset(alias(one.track) for one in asked_rows),
        readded=bool(readded or account_readded),
        stopped=stopped,
        stopped_write=based_on,
    ):
        # R-3040. RECORDED AS EVER, and what the write said of these kept beside that snapshot,
        # since a pair left waiting beside another change would undo a person's next edit.
        return replace(plan, own_adds_kept=pair_stopped.kept_beside(asked_rows, awaited))
    return replace(plan, own_adds_awaited=awaited)



def _service_edits(
    reader: _Reader,
    *,
    base_ids: Sequence[str],
    listed: Sequence[str],
    unread: Mapping[str, Any],
    carried: frozenset[str],
    tracks: Mapping[str, Mapping[str, Any]],
    holding: frozenset[str],
    content_of: Mapping[str, str],
    rows: Mapping[str, Any],
    names: Mapping[str, Named],
    alias: Callable[[str], str],
    asked_under: Mapping[str, str],
) -> tuple[dict[str, str], tuple[Relinked, ...], tuple[Named, ...], tuple[str, ...]]:
    """The account's changes since the last sync that the service made, not a person (U1112).

    A key the last sync held that the account no longer lists, whose row this
    playlist holds, is GONE; a listed key the last sync never held, and no row
    of this playlist is, has JOINED. A gone key whose row carries a joined
    track's ISRC is that track RELINKED: the same recording under a new
    release, answered as ``{new remote id: the row's key}``; a track listed
    unread joins by the ISRC it was listed with. A joined track stands for
    every gone row of its recording (R-2648): the first is relinked to it, and
    each further one, which no release is left for, is relinked to it too and
    kept, its gone releases held kept off. Each other gone release asks
    the catalogue once whether it still offers it, and a row is left to the
    merge to remove only when it offers every one: a release it does not
    offer, or cannot tell, is WITHDRAWN and kept, since only a person takes a
    track the catalogue offers off a playlist. A release an earlier sync kept
    so (``carried``) was off the account then, so no person has taken it off
    since: it is kept again and never asked about. Last come the releases a person
    did take off, each one the catalogue was asked of here and offers (R-3195).
    """
    listing = {alias(one) for one in (*listed, *unread)}
    gone: dict[str, list[str]] = {}
    for one in base_ids:
        key = alias(one)
        if key not in listing and key in holding and key in content_of:
            gone.setdefault(key, []).append(one)
    if not gone:
        return {}, (), (), ()
    before = {alias(one) for one in base_ids}
    joined: dict[str, list[str]] = {}
    for one in (*listed, *unread):
        key = alias(one)
        if key in before or key in holding:
            continue
        code = match.isrc_token(
            (tracks.get(one) or {}).get("isrc")
            if one in tracks
            else getattr(unread.get(one), "isrc", "")
        )
        if code:
            joined.setdefault(code, []).append(one)
    relinks: dict[str, str] = {}
    #: R-2648. Each ISRC's first joined release, once a gone row took it.
    taken: dict[str, str] = {}
    relinked: list[Relinked] = []
    withdrawn: list[Named] = []
    person_took: list[str] = []
    for key, was in gone.items():
        content_id = content_of[key]
        code = asked_under.get(content_id)
        if code is None:
            row = rows.get(content_id)
            code = (
                match.isrc_token(row.isrc) or pair_read.file_identity(reader.cfg, row.path)[0]
                if row is not None
                else ""
            )
        waiting = joined.get(code, []) if code else []
        if waiting:
            new = waiting.pop(0)
            relinks[new] = key
            taken.setdefault(code, new)
            relinked.append(
                Relinked(replace(names[key], remote_id=new, reason=""), tuple(was))
            )
            continue
        if code and code in taken:
            # R-2648. THE SERVICE FOLDED TWO ROWS OF ONE RECORDING INTO ONE
            # RELEASE, which another row took: this row is that release too,
            # kept, and its gone releases held kept off, never asked about.
            relinked.append(
                Relinked(
                    replace(names[key], remote_id=taken[code], reason=""),
                    tuple(was),
                    kept_off=True,
                )
            )
            continue
        answers = {
            one: reader.remote.track_offered(one) for one in was if one not in carried
        }
        if all(one not in carried for one in was) and all(
            answer is True for answer in answers.values()
        ):
            person_took.extend(was)
            continue
        for one in was:
            answer = answers.get(one)
            if answer is True:
                continue
            reason = (
                KEPT_BEFORE
                if one in carried
                else NOT_OFFERED
                if answer is False
                else OFFER_UNTOLD
            )
            withdrawn.append(replace(names[key], remote_id=one, reason=reason))
    return relinks, tuple(relinked), tuple(withdrawn), tuple(person_took)



def _another_put_in(
    held: Any,
    rows: Mapping[str, Collection[str]],
    *,
    then: Collection[str],
    there: Collection[str],
    content_of: Mapping[str, str],
    alias: Callable[[str], str],
) -> set[str]:
    """The keys of the tracks a person put a row in for since the last whole sync, whichever row of the recording it is (R-3354).

    ``rows`` is each track's memberships now, ``then`` those that sync held, so a track off the account
    is weighed against the row as against the same row put in again. Never where one of ``then`` still
    stands, a row a sync put in being nobody's. NOR ONE A SYNC THAT SKIPPED A SIDE OR STOPPED HAS SEEN
    BESIDE ITS TRACK, which went after it: the pair's record names it, and that sync's snapshot does not.
    So only of a track that record names a row of, which one from an older version does not. BUT ONE PUT
    IN AGAIN SINCE is new, where that record keeps the memberships such a sync saw of it (``Pair.stood``)
    and none of them is among those ``there`` now (R-3386), but one first seen once its track had gone (R-3397).
    """
    from cratekit.modules.outbound import pairs

    own = {said.get(pairs.ROW_BACK) for said in held.rows_out.values()}
    seen = {row for its in held.matched.values() for row in its}
    seen.difference_update(member.content_id for member in held.rekordbox or ())
    seen.difference_update(
        {one.content_id for one in held.stood or ()} - {one.content_id for one in held.seen_beside if one.row_id in there}
    )
    return {
        key for key in map(alias, held.matched)
        if (theirs := set(rows.get(key, ())) - own) and theirs.isdisjoint(then) and content_of.get(key) not in seen
    }


def _members_of(rekordbox: playlist_pair.Playlist) -> dict[str, set[str]]:
    """Each content row's memberships in the playlist now."""
    its: dict[str, set[str]] = {}
    for content_id, row_id in rekordbox.memberships():
        its.setdefault(content_id, set()).add(row_id)
    return its


def _left_alone(
    reader: _Reader,
    held: Any,
    rekordbox: playlist_pair.Playlist,
    *,
    tracks: Mapping[str, Any],
    unread: Mapping[str, Any],
    links: Mapping[str, str],
    live: Mapping[str, playlist_pair.Row],
    whole: bool,
) -> dict[str, str]:
    """Each row a sync left here when its track was taken off the account, with that track (R-3384).

    A PERSON'S LATER WORD WINS: only while each of its memberships is one that sync left, its file has
    the ISRC it had, where both read, and the account lists neither that track nor another of the
    recording, by a link or an ISRC. Any other is matched as ever, but for :func:`_left_of_two`.
    """
    if held is None:
        return {}
    its, rows = _members_of(rekordbox), playlist_pair.by_content(rekordbox.rows)
    codes = {match.isrc_token(one.get("isrc")) for one in tracks.values()}
    codes |= {match.isrc_token(one.isrc) for one in unread.values()}
    files_left = dict(held.files_left)
    if whole:
        files_left.update(_beside_no_linked(reader, held, rows, its, live=live, listed={*tracks, *unread}))
    found = {}
    for content_id, row in rows.items():
        for track, left in files_left.items():
            if not its[content_id] <= set(left):
                continue
            code = _code(reader.cfg, row)
            was = {left[row_id] for row_id in its[content_id]} | {code}
            releases = {track, *(one for one, linked in links.items() if linked == content_id)}
            if len(was - {""}) <= 1 and releases.isdisjoint({*tracks, *unread}) and not codes & (was - {""}):
                found[content_id] = track
    return found


def _beside_no_linked(
    reader: _Reader,
    held: Any,
    rows: Mapping[str, playlist_pair.Row],
    its: Mapping[str, Collection[str]],
    *,
    live: Mapping[str, playlist_pair.Row],
    listed: Collection[str],
) -> dict[str, dict[str, str]]:
    """The memberships of two files or more of a track a person took off the account, the one its link names not here (R-3384).

    The last whole sync's snapshot has each as a row of no track, that link naming another, so the
    first would read as an addition. None is taken out. Only files that sync held, whose ISRC is the
    linked one's still, and a track the service offers: one it withdrew is kept as ever (U1112). NOT WHERE
    THE LINKED FILE HAS ANOTHER RELEASE TOO, which may be on the account and bring that file back.
    """
    then = {member.row_id for member in held.rekordbox or ()}
    releases = Counter(held.links.values())
    found = {}
    for track in set(held.matched).intersection(held.account or ()).difference(listed, held.kept_off):
        linked = held.links.get(track, "")
        code = _code(reader.cfg, live[linked]) if linked in live and linked not in rows else ""
        if not code or releases[linked] > 1:
            continue
        here = [
            one for one in held.matched[track] if one in rows and its[one] <= then and _code(reader.cfg, rows[one]) == code
        ]
        if len(here) > 1 and reader.remote.track_offered(track) is True:
            found[track] = {row_id: code for one in here for row_id in its[one]}
    return found


def _left_of_two(
    reader: _Reader,
    held: Any,
    content_id: str,
    track: str,
    *,
    its: Collection[str],
    links: Mapping[str, str],
    rows: Collection[str],
    listed: Collection[str],
    beside: Collection[str],
    whole: bool,
) -> str:
    """The track a person took off the account, of a file the playlist keeps without it, where two releases name that file (R-3398).

    ``track`` is what the file is read as now, by its ISRC and not by a link. Both releases name it in the
    pair's record (``Pair.matched``), so :func:`_stood_for` cannot say whose it was and it reads as an
    addition. NOBODY HAS ADDED ANYTHING where each membership of it, ``its``, stood at the last whole sync,
    ``track`` was on the account, and the row its link names was in the playlist neither then nor now. So it is left,
    as is one a sync left so before, another release listed or not. NEVER TAKEN OUT, and only while the service offers the
    track, since one it withdrew is kept (U1112). NOR WHERE ONE OF ``beside``, the releases of the recording the account
    lists, is new there since: the file is that one's now (:func:`_service_edits`).
    """
    if held is None or sum(content_id in named for named in held.matched.values()) < 2:
        return ""
    for one, left in held.files_left.items():
        if track in ("", one) and one not in listed and set(its) <= set(left):
            return one
    then = held.rekordbox or ()
    # Matched by no link, so there is one only where it names another row, live and not here.
    linked = links.get(track)
    if (
        whole
        and linked is not None
        and linked not in {*rows, *(member.content_id for member in then)}
        and track not in listed
        and {track, *beside} <= {*(held.account or ())}
        and track not in held.kept_off
        and content_id in held.matched.get(track, ())
        and set(its) <= {member.row_id for member in then}
        and reader.remote.track_offered(track) is True
    ):
        return track
    return ""


def _stands_at(
    held: Any,
    base: pair_merge.Base,
    second: Mapping[str, str],
    rekordbox: playlist_pair.Playlist,
    *,
    content_of: Mapping[str, str],
    links: Mapping[str, str],
    listed: Collection[str],
) -> dict[str, str]:
    """The file at the place of each key, where the track of one left without it is back for another (R-3407).

    The match gives a track to the first of its files in the playlist, though the place the account has it
    at is that of the file it came back for, and the first would be moved there. THE LAST WHOLE SYNC SAYS
    WHICH FILE THAT IS: the only one with the same tracks before it as the track has on the account, behind
    a file of the track that has not, which so was left alone. Both stand as they did then, and the row the
    track's link names, for no other release, stood there neither then nor now. Any other ends as it is read.
    """
    then, was = {one.row_id for one in held.rekordbox or ()}, {one.content_id for one in held.rekordbox or ()}
    its, releases = _members_of(rekordbox), Counter(links.values())
    stood = (base.order or base).rekordbox
    found: dict[str, str] = {}
    for track in set(second.values()):
        key, linked = remote_key(track), links.get(track, "")
        if key not in base.account or key not in listed or releases[linked] != 1 or linked in was | its.keys():
            continue
        read_as = content_of[key]
        files = {
            row_key(row): row
            for row in (read_as, *(row for row, one in second.items() if one == track))
            if row in held.matched.get(track, ()) and its[row] <= then
        }
        beside = set(base.account).intersection(stood)
        before = beside.intersection(base.account[: base.account.index(key)])
        rows = [one for one in stood if one in files]
        there = [one for one in rows if beside.intersection(stood[: stood.index(one)]) == before]
        if len(there) == 1 and there != rows[:1]:
            found |= {there[0]: read_as, key: files[there[0]]}
    return found


def _placed_by(
    base: pair_merge.Base, keys: Sequence[str], stands_at: Mapping[str, str], *, content_of: Mapping[str, str]
) -> tuple[pair_merge.Base, tuple[str, ...]]:
    """``base`` and rekordbox's ``keys``, each file of ``stands_at`` under the key whose place it is at (R-3407)."""
    if not stands_at:
        return base, tuple(keys)
    # The track's key last, where the file it is read as is the one at its place.
    placed = {row: key for key, row in stands_at.items()}
    order = base.order or base
    stood = tuple(placed.get(key.removeprefix(row_key("")), key) for key in order.rekordbox)
    return replace(base, order=replace(order, rekordbox=stood)), tuple(placed.get(content_of[key], key) for key in keys)


def _files_left(
    cfg: config.Config,
    held: Any,
    rekordbox: playlist_pair.Playlist,
    alone: Mapping[str, str],
    second: Mapping[str, str],
    *,
    content_of: Mapping[str, str],
    gone: Collection[str],
) -> dict[str, dict[str, str]]:
    """The memberships this sync leaves in rekordbox without their track, by that track (R-3384).

    Those left ``alone`` before, and each ``second`` row of a track whose first is taken out now, the
    account having lost it. NONE OF A TRACK A FILE WAS PUT IN FOR SINCE THE LAST WHOLE SYNC, the first
    or another: that may be from after the track went, so a person's to have back on both sides.
    """
    then = {member.row_id for member in (held.rekordbox if held is not None else None) or ()}
    its = _members_of(rekordbox)
    put_in = {track for row, track in second.items() if not its[row] <= then}
    put_in |= {track for track in second.values() if not its[content_of[remote_key(track)]] <= then}
    went = {row: track for row, track in second.items() if remote_key(track) in gone and track not in put_in}
    found: dict[str, dict[str, str]] = {}
    for row in rekordbox.rows:
        if track := {**alone, **went}.get(row.content_id):
            # One that does not read now keeps what it said.
            was = held.files_left.get(track, {}).get(row.row_id, "")
            found.setdefault(track, {})[row.row_id] = _code(cfg, row) or was
    return found


def _copies_added(
    held: Any, then: Mapping[str, Collection[str]], now: Mapping[str, Collection[str]]
) -> set[str]:
    """The rows with a copy standing ``now`` that no sync has seen, beside one that a sync has (R-3383).

    ``then`` is what the last whole sync held. Such a copy a person added since, so a track off the account is
    weighed against it as against a row put in again, though the first still stands. A ROW THAT ONLY LOST A
    COPY HAS NONE, nor is one a sync that skipped a side or stopped saw beside its track (``Pair.seen_beside``).
    None where the record does not say what such a sync saw. A row with no copy seen is not asked of here.
    """
    if held.stood is None:
        return set()
    seen = {row: set(row_ids) for row, row_ids in then.items()}
    for member in held.seen_beside:
        seen.setdefault(member.content_id, set()).add(member.row_id)
    return {row for row, row_ids in now.items() if 0 < len(seen.get(row, set()).intersection(row_ids)) < len(row_ids)}


def _put_back_since(held: Any, dates: Mapping[str, str], *, synced: datetime) -> dict[str, datetime]:
    """When each track the last whole sync put on the account itself was put back there since, by this machine's clock (R-3355).

    THE ACCOUNT'S CLOCK IS HELD TO ITSELF ALONE: how much later it dates the track now than the
    latest it can have dated that sync's add, counted from when that sync asked. So it is never
    said later than it was, and one not past ``synced`` even so is not told from the add.
    """
    from cratekit.favorites import placeholders
    from cratekit.modules.outbound import pairs

    found = {}
    for track, said in held.own_dated.items():
        own, asked, now = map(
            placeholders.parse_hearted, (said.get(pairs.OWN_AT), said.get(pairs.OWN_ASKED), dates.get(track))
        )
        if None not in (own, asked, now) and asked + (now - own) > synced:
            found[track] = asked + (now - own)
    return found


def _taken_out_since(
    reader: _Reader,
    key: str,
    content_id: str,
    *,
    stamped: Mapping[str, Any],
    codes: Mapping[str, str],
    alias: Callable[[str], str],
    as_key: Callable[[str], str],
    own: Collection[str | None],
) -> list[datetime]:
    """When a person took each membership of ``key``'s track out of rekordbox (R-3281).

    Of ``content_id``, the row it held, or of another of the track's recording that is no other track's.
    ``own`` is the memberships a sync took out itself.
    """
    since = [
        one for one in stamped.values()
        if one.removed and one.updated is not None and one.row_id not in own
    ]
    others = {one.content_id for one in since if as_key(one.content_id) in (key, row_key(one.content_id))}
    said = {code for remote_id, code in codes.items() if code and alias(remote_id) == key}
    rows = playlist_pair.content(reader.db, others) if others - {content_id} else {}
    its = {content_id, *(one for one, row in rows.items() if _code(reader.cfg, row) in said)}
    return [one.updated for one in since if one.content_id in its]


def _own_adds_taken_off(
    asked: Sequence[pair_stopped.Asked],
    *,
    rows: frozenset[str],
    holding: frozenset[str],
    listed: Sequence[str],
    dates: Mapping[str, str],
    alias: Callable[[str], str],
) -> frozenset[str]:
    """The keys of the tracks a write put on the account itself that a person took off in rekordbox since (R-3026).

    One it ``asked`` for and never knew to have landed, or knew to and recorded no snapshot
    holding (R-3057), whose row this playlist holds no more, under that key or another. ONLY
    WHERE THE ACCOUNT DATES EVERY RELEASE OF IT NO LATER THAN THAT WRITE: with no date, or a
    later one, a person may have added it since, so it stays.
    """
    from cratekit.favorites import placeholders

    gone: set[str] = set()
    for one in asked:
        key = alias(one.track)
        if one.row in rows or key in holding:
            continue
        moments = [
            placeholders.parse_hearted(dates.get(remote_id))
            for remote_id in listed
            if alias(remote_id) == key
        ]
        if moments and all(moment is not None and moment <= one.at for moment in moments):
            gone.add(key)
    return frozenset(gone)


def _own_adds_off_there(
    asked: Sequence[pair_stopped.Asked],
    held: Any,
    *,
    rekordbox: Sequence[playlist_pair.Row],
    content_of: Mapping[str, str],
    listed: Sequence[str],
    dates: Mapping[str, str],
    alias: Callable[[str], str],
) -> tuple[str, ...]:
    """The tracks a write put on the account itself that a person took off there since (R-3067).

    ONLY WHERE THE ROW IS THE VERY MEMBERSHIP that add was made for, or a person put it there
    since, AND THE LIST IS KNOWN TO BE FROM AFTER THAT ADD, or it would take a row out of
    rekordbox for a track the account holds: one served whole that agreed with every read past its
    first track (:func:`pair_held.read`) and that :func:`pair_held.known_gone` takes. Any other reads as before.
    """
    members: dict[str, set[str]] = {}
    for row in rekordbox:
        members.setdefault(row.content_id, set()).add(row.row_id)
    there = {alias(one) for one in listed}
    return tuple(
        one.track
        for one in pair_stopped.standing(asked)
        if members.get(one.row) == {one.member}
        and content_of.get(alias(one.track)) == one.row
        and alias(one.track) not in there
        and pair_held.known_gone(held, one, listed, dates)
    )


def _kept_order(held: Any, write: pair_stopped.StoppedWrite | None) -> Any:
    """The ``pairs.OrderLeft`` the last write that moved no snapshot kept, or None where a stopped order is later (R-3038)."""
    from cratekit.favorites import placeholders

    kept = held.order_left
    if kept is None or write is None:
        return kept
    at = placeholders.parse_hearted(kept.at)
    return kept if at is not None and at >= _last_stop(write).at else None


def _stood_before(held: Any, kept: Any, reading: tuple[str, ...], *, whole: bool) -> Any:
    """What was kept before the add that left ``kept``, where ``reading`` shows the account still in its order, or None (R-3126).

    WITHIN THE HOURS THE PROVIDER MAY HAVE SERVED THAT ADD AN OLD LIST, asked from when it was
    asked for to when the account was first read so. Past them such an order is a person's, as
    any but the one kept is.

    ONLY A LIST HOLDING EVERY TRACK SO ADDED, where it is ``whole``: one without is from before an
    add, so says nothing of where the account stands since, and moves planned from it would land on
    another order. One served short may lack the very track, and no move is sent over it.
    """
    from cratekit.favorites import placeholders

    if pair_stopped.shows(kept.account, reading) or whole and not set(kept.added) <= set(reading):
        return None
    for one in kept.before:
        at = placeholders.parse_hearted(one.at)
        read_at = _read_since(held, at, reading) or pair_model._now()
        if pair_stopped.shows(one.account, reading) and pair_held.lately(at, read_at):
            return one
    return None


def _as_judged(held: Any, was: Any) -> Any:
    """``held`` with ``was``, one :func:`_stood_before` found, for the order kept, or with none where that is the snapshot (R-3126)."""
    return replace(held, order_left=was if was.leader else None)


def _read_since(held: Any, at: datetime | None, reading: tuple[str, ...]) -> datetime | None:
    """When a sync since ``at`` first kept ``reading`` as the account's order, or None (R-3126)."""
    from cratekit.favorites import placeholders

    seen_at = placeholders.parse_hearted(held.seen_at)
    since = seen_at is not None and (at is None or seen_at >= at)
    return seen_at if since and tuple(held.seen or ()) == reading else None


def _agreed_before(reader: _Reader, target: Target, held: Any, name: str, was: Any, reading: tuple[str, ...]) -> None:
    """Return when the account may be moved from ``reading``, the order ``was`` an add left it in, else hold the pair (R-3126).

    ONE LIST IN THAT ORDER MAY BE AN OLD ONE ITSELF, from between the add and an order a person
    made since, and moves planned from it would undo that one. So a reading kept by a sync at
    least :data:`AGREE_AFTER` before must agree, as :func:`_pending` asks of a pending order.
    """
    from cratekit.favorites import placeholders

    seen_at = _read_since(held, placeholders.parse_hearted(was.at), reading)
    if seen_at is None:
        reader.see(target.account_id, reading)
    elif pair_model._now() - seen_at >= AGREE_AFTER:
        return
    raise refuse(
        SETTLING,
        f"the account playlist {name or target.account_id} reads in the order it stood in before "
        f"a sync last added to it, and the provider may be serving an older order: the pair was "
        f"not synced this run, and nothing is written from that order until a reading at least "
        f"{int(AGREE_AFTER.total_seconds() // 60)} minutes later agrees",
        steps=("sync the pair again in a few minutes",),
        origin=_ORIGIN,
        detail={"account_id": target.account_id, "problem": "order-from-before-an-add"},
    )


def _ended(write: pair_stopped.StoppedWrite, kept: Any) -> bool:
    """Whether the sync that left ``kept``, a side of it skipped, finished ``write``'s moves and read them back (R-3041)."""
    return write.pending and kept.finished and kept.finishing == write.run_id


def _since_finished(
    reader: _Reader,
    target: Target,
    name: str,
    held: Any,
    write: pair_stopped.StoppedWrite,
    kept: Any,
    reading: tuple[str, ...],
    *,
    whole: bool,
) -> bool:
    """Whether ``reading`` is from after the sync that finished ``write``'s moves (R-3041).

    ``kept`` is the ``pairs.OrderLeft`` that sync left. THE ORDER IT LEFT IS, and so is
    another only where it is none the account is known to have stood in before, which the
    provider may serve again for :data:`pair_held.LATELY`. One a person made that is also one
    the moves passed through cannot be told from those until then, and is judged as it was;
    past that it is a person's too (R-3061), where the list is ``whole``: one served short
    does not say where the rest stands. AND ONLY ONCE A READING KEPT SINCE THAT SYNC,
    or since those hours, AGREES, the pair held until then: :func:`_pending` asks that of
    every order but the one the moves end in, which a track added since can stand anywhere in.
    """
    from cratekit.favorites import placeholders

    if pair_stopped.shows(kept.account, reading):
        return True
    doubted = pair_stopped.in_doubt(kept, (*held.readings, *held.read_past))
    if any(pair_stopped.shows(order, reading) for order in doubted):
        # R-3086, R-3123. NOR IS ONE IT MAY HAVE BEEN LEFT IN by a sync that added over an old list,
        # however long since: it is where the account stands, not a list served late.
        return False
    snapshot = tuple(held.account or ())
    ways = [(snapshot, snapshot), *held.order_ways, *((one.start, _toward(one)) for one in write.stops)]
    # A LIST HOLDING A TRACK THAT CAME LATER is from after an order without it.
    here = set(reading) & set(kept.account)
    known = any(
        here <= {*start, *end} and pair_stopped.reached(start, end, reading) for start, end in ways
    )
    old_until = _old_until(kept) if whole else None
    if known and (old_until is None or pair_model._now() < old_until):
        return False
    seen_at = placeholders.parse_hearted(held.seen_at)
    if known and seen_at is not None and seen_at < old_until:
        # A READING FROM WITHIN THOSE HOURS may be the old list itself, so it agrees with nothing.
        seen_at = None
    if seen_at is None or tuple(held.seen or ()) != reading:
        reader.see(target.account_id, reading)
    elif pair_model._now() - seen_at >= AGREE_AFTER:
        return True
    raise _order_moved(target, name, write.run_id, "the account's order is read as yours")


def _ways_gone(
    held: Any, write: pair_stopped.StoppedWrite | None, reading: Sequence[str] = ()
) -> tuple[tuple[str, Any], ...]:
    """``PairPlan.ways_gone``: each way the account's order is known to have gone, the provider still serving it maybe (R-3085).

    The ones a snapshot let go of under :data:`pair_held.LATELY` ago, then those since, its own order
    first. A stop's moves only so far as they are known to have landed, ONE WAY FOR THEM ALL:
    one for each would leave no room for an older order past ``pairs.WAYS_KEPT`` of them.
    Last the ``reading`` this plan is of, which holds none of the tracks its write adds (R-3143).
    """
    from cratekit.favorites import placeholders

    if held is None:
        return ()
    before = (one for one in held.ways_before if pair_held.lately(placeholders.parse_hearted(one[0])))
    snapshot = tuple(held.account or ())
    stops = write.stops if write is not None else ()
    landed = ((one.start, pair_stopped.passed(one.start, one.target)[: one.landed + 1][-1]) for one in stops)
    read = (tuple(reading), tuple(reading))
    since = ((snapshot, snapshot), *held.order_ways, *landed, read)
    return (*before, *(("", way) for way in since))


def _stood_so(held: Any, track: str, reading: Sequence[str]) -> bool:
    """Whether ``reading`` is an order the account is known to have held ``track`` in before (R-3076).

    The provider may serve that list again, or one from between two of a sync's own moves, so
    it says nothing of a person's move.
    """
    snapshot = tuple(held.account or ())
    return any(
        track in start and pair_stopped.reached(start, end, reading)
        for start, end in ((snapshot, snapshot), *held.order_ways)
    )


def _stop_left(
    held: Any, write: pair_stopped.StoppedWrite | None, listed: tuple[str, ...]
) -> tuple[tuple[str, ...], ...]:
    """The orders ``write``'s own moves can still have left the account in, whatever list a sync since kept (R-3124).

    What the last sync since that stop said of them, or else all. The last alone where ``listed``
    shows their end and cannot be from before them (:func:`pair_stopped.may_be_from_before`),
    which a sync since having taken that end for a landing does not say.
    NONE AFTER A FIRST STOP ALONE, which is judged as it was.
    """
    if held is None or write is None or not write.pending or not any(one.at < write.at for one in write.stops):
        return ()
    kept = held.order_left
    left = kept.stop_left if kept is not None and kept.finishing == write.run_id else write.ways
    ended = set(write.end) <= set(listed) and pair_stopped.shows(write.end, listed)
    return (write.end,) if left and ended and not pair_stopped.may_be_from_before(write, listed) else left


def _old_until(kept: Any) -> datetime | None:
    """Until when the provider may serve an order from before the sync that left ``kept``, or None where no time says (R-3061)."""
    from cratekit.favorites import placeholders

    finished_at = placeholders.parse_hearted(kept.finished_at)
    return None if finished_at is None else finished_at + pair_held.LATELY


def _order_stopped(
    held: Any,
    write: pair_stopped.StoppedWrite | None,
    *,
    stands: Callable[[Any], bool],
    moved: Sequence[str] = (),
) -> Any:
    """The order the last stop left on each side, or None where the snapshot says it (R-3038, R-3044).

    Asked only where the account is read as reordered since ``write``. WHERE THAT IS THE LAST
    STOP, a person did it, so the account leads. Where that stop wrote rekordbox, the account
    standing in the order it owed, put there by hand, is no change over one made in
    rekordbox since, as before R-3038; where it skipped rekordbox any reorder there leads.
    A stop later than ``write`` may have read that reorder itself, so the account is judged
    from where that one began. SO IS IT WHERE IT ``stands`` THERE: only a track added back or
    not read then moved, no order of the rest, which that stop still leads.
    BUT NOT WHERE A TRACK IT WAS ADDING ``moved`` (R-3076): that stop is then held to have left
    it as the order it owed has it, or last where it skipped rekordbox.

    None where nothing was kept as it began, its record being an older version's, unless it
    skipped rekordbox after a stop that wrote it, when neither the snapshot nor that stop
    says what a side was left in.
    """
    from cratekit.modules.outbound import pairs

    if write is None or (
        not moved and held.order_left is None and all(one.written for one in write.bases)
    ):
        return None
    last = _last_stop(write)
    began = pairs.OrderLeft(
        account=last.start,
        rekordbox=tuple(content_id for content_id, _row in last.rekordbox),
        leader=last.leader,
        at=last.at.isoformat(),
        # R-3042. NOR DOES THAT STOP KNOW of a move no sync before it could read.
        unseen=held.order_left.may_lead if held.order_left is not None else (),
    )
    if last.run_id != write.run_id or (not moved and stands(began)):
        return began
    kept = pair_stopped.account_left(last, moved) if last.written else last.start
    return replace(
        began,
        account=(*kept, *(one for one in moved if one not in kept)),
        leader=pair_merge.ACCOUNT,
    )


def _unseen_moved(
    unseen: Any, stood: Sequence[str], now: Sequence[str], *, shown: Sequence[str], alias: Callable[[str], str]
) -> bool:
    """Whether a track of ``unseen`` that reads now was moved on the account since it was last known to stand (R-3042).

    One known to have been moved was, where it stands as the write left it (``stood``),
    and where it is not back for certain. Any other was where it stands off where it was
    last known to. NOT WHILE EVERY TRACK IT PASSED STILL DOES NOT READ, since among those
    that do it stands where it did.

    R-3096. ONE KEPT FROM WHERE A STOP LEFT IT (``by_stop``) was told from one list, so it was
    moved only while the account is read, as ``shown``, off there still: ``now`` may be the
    order an old list was taken for.
    """
    known = [alias(one) for one in unseen.account]
    reads = {alias(one) for one in unseen.tracks} & set(now)
    if unseen.by_stop:
        reads = pair_merge.moved_among(known, shown, reads, shown)
    moved = {alias(one) for one in unseen.moved} & reads

    def left_moved(one: str) -> bool:
        # A stop's own record of the account may lack one it was served short of.
        if one not in stood or pair_merge.passed_by(one, now, stood):
            return False
        passed = pair_merge.passed_by(one, known, stood)
        return not passed or bool(passed & set(now))

    return (
        any(left_moved(one) for one in moved)
        or bool(pair_merge.moved_among(known, now, moved, now, in_doubt=True))
        or bool(pair_merge.moved_among(known, now, reads - moved, now))
    )


def _unseen_at_stop(
    left: Any,
    write: pair_stopped.StoppedWrite,
    now: Sequence[str],
    *,
    alias: Callable[[str], str],
    by_hand: Collection[str] | None = None,
) -> bool:
    """Whether a track of ``left`` that reads now stood moved on the account where ``write`` began (R-3049).

    JUDGED WHERE THAT WRITE FOUND IT, since its own moves may have reordered the rest since, and
    ``left`` may have been kept by a stop later than it, which knows of moves made after it.
    LED FOR ONLY WHILE IT IS STILL THERE: the account stands in an order those moves can have
    left, or else the track does as one has it and is not back for certain where it was before.
    One moved again since is not, since the order finished would not be where it was put.
    ``by_hand`` are those a person moved where stops before that write may have carried the rest past
    one (R-3102), or None where that write alone says it.
    """
    ways = [tuple(alias(one) for one in way) for way in write.ways]
    began = pair_merge.distinct(alias(one) for one in write.start)
    reads = set(now)
    found = [one for one in began if one in reads]
    as_left = any(not pair_merge.order_changed(now, way) for way in ways)
    for unseen in left.may_lead:
        known = [alias(one) for one in unseen.account]
        moved = {alias(one) for one in unseen.moved}
        for track in {alias(one) for one in unseen.tracks} & set(found):
            was_moved = (
                bool(pair_merge.passed_by(track, known, began) & reads if by_hand is None else track in by_hand)
                if track in moved
                else bool(pair_merge.moved_among(known, found, (track,), found))
                and (by_hand is None or track in by_hand)
            )
            if was_moved and (
                as_left
                or any(pair_merge.stands_as(track, now, way) for way in ways)
                and pair_merge.moved_among(known, now, (track,), now, in_doubt=True)
            ):
                return True
    return False


def _at_odds(
    held: Any,
    now: Sequence[str],
    rekordbox: Sequence[str],
    *,
    alias: Callable[[str], str],
    before: Sequence[Sequence[str]] = (),
    own: Collection[str] = frozenset(),
) -> bool:
    """Whether rekordbox stands neither as the account does nor as the last write to stop found it (R-3073, R-3104).

    WHERE IT DOES, the sides agree or did, whoever put the account so, and the stopped order
    would undo that on both. Asked of the tracks both hold and that write found there alone, since
    its own adds land last, where nobody put them. NOR AS ANY ORDER OF ``before``, those the stops
    before it found or left there, whose ``own`` adds it found last too (R-3102).
    """
    here = set(rekordbox)
    both = [key for key in now if key in here]
    shown = set(both)
    rows = [key for key in rekordbox if key in shown]
    found = pair_merge.distinct(alias(one) for one in held.order_left.account)
    then = set(found).difference(own)
    return all(
        pair_merge.order_changed(rows, [key for key in order if key in then]) for order in (both, found, *before)
    )


def _leads_past_stop(
    held: Any,
    left: Any,
    stop: pair_stopped.StoppedWrite,
    reading: Sequence[str],
    now: Sequence[str],
    rekordbox: Sequence[str],
    *,
    gone: frozenset[str],
    own: Collection[str],
    alias: Callable[[str], str],
) -> bool:
    """Whether a move kept in ``left``, by a sync since that was finishing ``stop``'s order, still leads (R-3148).

    R-3104's two questions, asked where that stop is no longer the last sync: not where rekordbox
    stands as the account does or as that stop found it, nor where each track moved is ``gone``
    from rekordbox since the snapshot, or every one it passed is. WHAT IT PASSED IS TOLD WHERE
    THE STOP FOUND IT, since the moves of ours since may have taken it past others.

    ONCE A PERSON MOVED THE ACCOUNT AFTER THAT, their order may be the last one made, so the
    move leads unless rekordbox stands as the account does.
    """
    here = set(rekordbox)
    both = [key for key in now if key in here]
    if not pair_merge.order_changed(rekordbox, both):
        return False
    # ITS START HOLDS WHAT IT ADDED, unlike the order a stop keeps before it asks for that.
    found = pair_merge.distinct(alias(one) for one in stop.start if one not in own)
    waited = {alias(one) for unseen in left.may_lead for one in unseen.tracks}.intersection(now)
    # One it never found there was put where it stands after it, whatever the rest say.
    if not waited.issubset(found) or not _moved_by_none(held, stop, reading, now, alias=alias):
        return True
    if not pair_merge.order_changed([key for key in rekordbox if key in both], found):
        return False
    for unseen in left.may_lead:
        known = [alias(one) for one in unseen.account]
        for track in {alias(one) for one in unseen.tracks}.intersection(now) - gone:
            passed = pair_merge.passed_by(track, known, found)
            # One it is not told to have passed any of leads as the order kept says.
            if not passed or passed - gone:
                return True
    return False


def _moved_by_none(
    held: Any,
    stop: pair_stopped.StoppedWrite,
    reading: Sequence[str],
    now: Sequence[str],
    *,
    alias: Callable[[str], str],
) -> bool:
    """Whether the account can stand as ``reading`` with no move of a person's since ``stop`` (R-3148).

    Where that stop's own moves can have left it, or a sync since took it from there. Read off
    the ways kept, so where one is gone from them a person is held to have moved it, and so
    where no such order holds a track that reads ``now``, to say where it stood. BY KEY, since
    another release of a track may stand there since, and be moved.
    """
    stands = [pair_merge.distinct(map(alias, way)) for way in stop.ways]

    def left(order: Sequence[str]) -> bool:
        keys = pair_merge.distinct(map(alias, order))
        known = set(keys).intersection(now)
        return any(pair_stopped.shows(one, keys) and known.issubset(one) for one in stands)

    for began, end in held.order_ways:
        if left(began):
            stands.append(pair_merge.distinct(map(alias, end)))
    return left(reading)


def _unseen_at_lone_stop(
    held: Any,
    write: pair_stopped.StoppedWrite,
    now: Sequence[str],
    rekordbox: Sequence[str],
    *,
    asked: Collection[str],
    alias: Callable[[str], str],
) -> bool:
    """Whether a track ``write`` could not read leads now it reads, no sync before it having skipped a side (R-3073).

    AFTER ANY NUMBER OF STOPS (R-3102): what the last kept is no move of an earlier one's own
    (``pair_write._unseen``), and leads only where one of them found it moved (:func:`_by_hand`).
    AMONG THE TRACKS BOTH SIDES STILL HOLD, since a move of one this sync takes off, or past
    one, leaves no order to keep. NOR WHERE THE TWO ARE NOT :func:`_at_odds`, asked of every
    order those stops found or left the account in, less what an earlier one ``asked`` for.
    """
    if held.order_left is None:
        return False
    in_turn = sorted(write.stops, key=lambda one: one.at)
    before = [
        pair_merge.distinct(alias(one) for one in order) for stop in in_turn[:-1] for order in (stop.start, *stop.ways)
    ]
    here = set(rekordbox)
    both = [key for key in now if key in here]
    own = {alias(one) for stop in in_turn[:-1] for one in stop.target}.intersection(asked)
    return _at_odds(held, now, rekordbox, alias=alias, before=before, own=own) and _unseen_at_stop(
        held.order_left,
        write,
        both,
        alias=alias,
        by_hand=_by_hand(held, in_turn, alias=alias) if before else None,
    )


def _by_hand(
    held: Any, stops: Sequence[pair_stopped.StoppedWrite], *, alias: Callable[[str], str]
) -> frozenset[str]:
    """The tracks a person moved on the account before one of ``stops``, in turn, the first since the snapshot (R-3102).

    Each stop is asked of the orders the moves of the one before it can have left, the first of the
    snapshot. MOVED FROM EVERY ONE, or a last move not known to have landed names a track nobody moved.
    LESS EACH MOVED AFTER ANY THAT SENT MOVES, which the order a later one owes puts back where that
    order had it, never where the person did, as after one stop (R-3049).
    """
    left: Sequence[Sequence[str]] = (held.account or (),)
    moved: frozenset[str] = frozenset()
    sent = False
    for stop in stops:
        found = pair_merge.distinct(alias(one) for one in stop.start)
        since = frozenset.intersection(
            *(pair_merge.moved_among([alias(one) for one in way], found, found, found) for way in left)
        )
        moved = moved - since if sent else moved | since
        left, sent = stop.ways, sent or not stop.sent_nothing
    return moved


def _unread_followed(
    held: Any,
    kept: Any,
    *,
    unread: Iterable[str],
    listed: Sequence[str],
    linked: Collection[str],
    certain: Callable[[Collection[str]], Collection[str]],
    standing: Collection[str],
    matched: Mapping[str, str],
    alias: Callable[[str], str],
    as_key: Callable[[str], str],
    passing: bool,
) -> tuple[dict[str, str], frozenset[str]]:
    """The keys of ``unread`` whose rows go where the account lists them, and the release that places each (R-3043).

    Read where its order leads. NOT ONE ANOTHER RELEASE PLACED at the last sync, gone from
    the account or listed further on since: the row then stands elsewhere there though
    nobody moved it. NOR ONE WHOSE PLACE IN REKORDBOX THE ACCOUNT IS STILL OWED: moved there while it did
    not read, it was left where it was on the account, so the sides stood apart on it at
    the last sync, or at one since that skipped a side (``kept``) if rekordbox's order had
    changed by then. That one says whose place each was (R-3053), a record from before it did
    only how the sides stood, so where they stood apart at all no row is followed but one it
    says was moved on the account (R-3042). UNLESS SUCH TRACKS ALONE MOVED ON THE ACCOUNT SINCE: its
    order is then the later one, and every row follows it, since which of two that traded
    places was moved is a guess, and half of a trade is an order nobody made. Among others
    that moved, whether one of these did is a guess too.

    R-3115. ONE ``kept`` SAYS IS OWED ITS PLACE IS HELD THOUGH REKORDBOX'S ORDER THERE IS THE LAST
    SYNC'S, put back since: a write led by rekordbox may have moved the others on the account and
    left that one, where nobody put it. OF TWO THAT STAND APART ONLY ON EACH OTHER, one, as at the
    last sync. Not where such tracks alone moved there since, nor one read as moved there itself, for
    certain, nor one whose row the last sync did not hold, which may stand where an import put it.
    Nor where that sync, led by rekordbox, reads as having moved nothing on the account. Nor by a sync
    ``passing`` a stop, whose order says where each goes (R-3082, R-3118).

    With them, the keys of ``unread`` whose place in rekordbox the account is still owed
    (R-3053). WHAT THIS PLAN FOLLOWS CHANGES NONE OF IT: one is owed until a write puts its
    row where the account lists it, or stops with that owed (:func:`_says_owed`), or it reads
    where the account's order leads, since a sync
    may skip rekordbox, and what reads here as such tracks alone moved may be another's move
    past them, or be put back.

    R-3051. A ROW NO PAST SYNC LINKED IS PLACED THE SAME WAY where its match is ``certain``,
    and on a first sync (``held`` None), where no place is owed, so is every such row. So is
    ONE WHOSE ONLY RELEASE THE SERVICE SWAPPED for one not listed at the last sync, or
    withdrew before it, unless nothing on the account stands elsewhere than the record keeps
    it. The swap is nobody's move, so it is no reason to follow another. NO ROW MATCHED
    SINCE IS PLACED WHERE ONE THE LAST SYNC HELD IS GONE from rekordbox (``standing`` holds the
    rows there now): a track imported again is a new row, and a place owed for the old is owed it.
    R-3070. ONE OWED ITS PLACE AT THE LAST SYNC (``held.owed``) IS OWED IT THOUGH THAT ROW IS GONE and
    another is linked, unless a sync since that skipped a side left the new one where the account
    has it, or saw it moved there, or such tracks alone moved there after that, which says nothing of
    a row never replaced. No other is: a row the sides agreed on, or one new since, may stand where
    an import put it. That sync's rows are read as the tracks they are ``matched`` to now, since a link
    may name the row replaced for as long as the collection holds it.
    """
    def placing(ids: Sequence[str]) -> dict[str, str]:
        """The release that places each key, its first."""
        return {alias(one): one for one in reversed(ids)}

    first = placing(listed)
    here = {key: first[key] for key in unread}
    if held is None:
        sure = certain(tuple(here.values()))
        return {key: one for key, one in here.items() if one in sure}, frozenset()
    # What the service withdrew stands last in the record, where no list held it, and one it
    # listed again there is owed no place either, since no person gave it one (R-3072).
    unplaced = (*held.kept_off, *held.returned)
    was = tuple(one for one in held.account or () if one not in unplaced)
    rows = tuple(member.content_id for member in held.rekordbox or ())
    skipped = kept is not None and pair_merge.order_changed(kept.rekordbox, rows)
    if skipped:
        was, rows = kept.account, kept.rekordbox
    account, now = tuple(alias(one) for one in was), tuple(alias(one) for one in listed)
    before = placing(was)
    swapped = {
        key
        for key in here
        if before.get(key, here[key]) != here[key] and account.count(key) == 1
    }
    asked = [one for key, one in here.items() if key in swapped or one not in linked]
    unsure = set(asked) - set(certain(asked))
    withdrawn = tuple(alias(one) for one in unplaced)
    if not pair_merge.order_changed(now, (*account, *withdrawn)):
        # Listed where the record keeps what the service withdrew, last, it has not moved.
        unsure.update(one for one in asked if alias(one) in withdrawn)
    if not standing >= set(rows):
        # One put in for a row gone since may be owed the place that one was, and nothing says.
        unsure.update(one for one in asked if alias(one) not in swapped)
    keys = frozenset(
        key
        for key, one in here.items()
        if one not in unsure and (key in swapped or before.get(key, one) == one)
    )
    rekordbox = tuple(as_key(row) for row in rows)
    # A move no write has taken is measured from where the track was last known to stand.
    orders = [account]
    moved = {alias(one) for unseen in kept.unseen for one in unseen.moved} if kept is not None else set()
    settled = _not_owed(kept, alias=alias, as_key=as_key)
    # WHICH OF TWO THAT TRADED PLACES WAS MOVED IS A GUESS, never kept as known, and one the
    # order kept since contradicts gives way to what that says is owed.
    still = (keys if kept is not None else keys & pair_merge.crossed(account, rekordbox)) - settled
    if not skipped:
        owed = pair_merge.out_of_run(account, rekordbox, keys)
        if owed & settled:
            owed = still
    else:
        owed = (keys if pair_merge.order_changed(rekordbox, account) else frozenset()) - moved
    replaced = keys.difference(rekordbox) & {alias(one) for one in held.owed}
    replaced &= {alias(one) for one in certain([here[key] for key in replaced])}
    left = tuple(map(alias, kept.account)) if kept is not None else account
    if kept is not None and replaced:
        there = tuple(matched.get(row) or as_key(row) for row in kept.rekordbox)
        replaced -= moved | (set(there) - pair_merge.out_of_run(left, there, replaced))
    owed = (owed | replaced) - settled
    all_now, now = now, tuple(key for key in now if key not in swapped)
    others = [key for key in now if key not in keys]
    since = [left]
    if kept is not None:
        since.extend(tuple(map(alias, one.account)) for one in kept.unseen if one.moved)
    if skipped:
        orders.extend(since[1:])

    def alone(stood: Sequence[str]) -> bool:
        return pair_merge.order_changed(now, stood) and not pair_merge.order_changed(others, stood)

    if any(map(alone, orders)):
        owed = frozenset()
    elif alone(left):
        owed -= replaced
    if kept is not None and kept.owed is not None and not passing and not any(map(alone, since)):
        # Apart from a track moved on the account alone, then or since, withdrawn, gone from a side, or in
        # rekordbox since the last sync, is that, never a place owed.
        elsewhere = moved | set(withdrawn) | pair_merge.moved_among(left, all_now, others, all_now, surely=True)
        there = tuple(key for key in left if key in all_now and key not in elsewhere)
        stood = tuple(as_key(row) for row in kept.rekordbox if row in standing and row in rows)
        named = keys.intersection(there, stood) & set(map(as_key, kept.owed))
        if kept.leader == pair_merge.REKORDBOX and pair_merge.order_changed(
            [key for key in left if key not in here], [as_key(row) for row in kept.rekordbox]
        ):
            # Its order never reached the account, so no track was moved there around one left. Told by the
            # tracks that read now: one that did not then can make an order written look like one not taken.
            named = frozenset()
        apart = pair_merge.out_of_run(there, stood, named)
        apart |= {key for key in named if pair_merge.passed_by(key, there, stood) - named}
        owed |= apart - pair_merge.moved_among(left, all_now, named, all_now)
    followed = keys - owed
    return {key: here[key] for key in followed}, still | (frozenset(unread) - keys)


def _not_owed(kept: Any, *, alias: Callable[[str], str], as_key: Callable[[str], str]) -> frozenset[str]:
    """The keys the order ``kept`` by a sync that skipped a side says rekordbox is owed no place for (R-3053).

    None where it does not say, a record from before it did, nor of one it did not know on both sides.
    """
    if kept is None or kept.owed is None:
        return frozenset()
    both = {alias(one) for one in kept.account} & {as_key(row) for row in kept.rekordbox}
    return frozenset(both - {as_key(row) for row in kept.owed})


def _held_since(
    kept: Any, *, listed: Sequence[str], then: Collection[str], alias: Callable[[str], str]
) -> frozenset[str]:
    """The keys whose rows a sync that skipped a side (``kept``) left where rekordbox has them, all unmoved since (R-3099).

    None once anything it knew stands elsewhere on the account, one that does not read among
    them: a person made that order, so it leads. One the account did not list then, the service
    having withdrawn it (R-3151), stands last, where the record keeps it. NOR WHERE IT LISTS ONE the
    last whole sync held (``then``) that it did not list then either and nothing says so: a person
    may have put that one where it stands, and the held row would be put on another side of it.
    """
    if kept is None:
        return frozenset()
    stood = pair_merge.distinct(map(alias, (*kept.account, *kept.returned)))
    now = pair_merge.distinct(map(alias, listed))
    if pair_merge.order_changed(now, stood) or set(now).intersection(then).difference(stood):
        return frozenset()
    return frozenset(map(alias, kept.returned))


def _missed_since(held: Any, kept: Any, *, alias: Callable[[str], str]) -> frozenset[str]:
    """The keys whose rows a sync that skipped a side (``kept``) left, and that the account lacked at one since the last whole sync (R-3151)."""
    if kept is None:
        return frozenset()
    lists = [set(map(alias, one)) for one in (kept.account, *(one for way in held.order_ways for one in way))]
    return frozenset(key for key in map(alias, kept.returned) if any(key not in one for one in lists))


def _off_now(
    withdrawn: Sequence[Named],
    held: Any,
    kept: Any,
    *,
    listed: Sequence[str],
    known: Collection[str],
    alias: Callable[[str], str],
) -> dict[str, str]:
    """The keys the account does not list now since the service withdrew them, and a release of each (R-3151).

    A sync that skips a side names their rows beside those :func:`_held_since` holds, so that
    one back last is told from one a person put there. NONE WHERE A PERSON MAY HAVE TAKEN ONE
    OFF, the catalogue not saying, or put another row in for one since the last whole sync, which
    held no such row (``known``): the others named without it would stand by an order it is no part of.
    NOR WHERE ANYTHING MOVED ON THE ACCOUNT SINCE that sync, now or by the order the last that
    skipped a side ``kept``: that order leads, and one moved and then withdrawn may be what moved.
    One off the account by then too, and not named then, may be any of these. Nor is one that sync
    itself had kept off: where Tidal puts it stands, as before.
    """
    off = {alias(named.remote_id): named for named in withdrawn if named.reason != KEPT_BEFORE}
    if any(named.reason == OFFER_UNTOLD or named.content_id not in known for named in off.values()):
        return {}
    orders = [listed]
    if kept is not None:
        orders.append(kept.account)
        if off.keys() - set(map(alias, (*kept.account, *kept.returned))):
            return {}
    then = pair_merge.distinct(map(alias, held.account or ())) if off else ()
    if any(pair_merge.order_changed(pair_merge.distinct(map(alias, one)), then) for one in orders):
        return {}
    return {key: named.remote_id for key, named in off.items()}


def _held_beside(
    held: Any,
    write: pair_stopped.StoppedWrite,
    *,
    listed: Sequence[str],
    alias: Callable[[str], str],
) -> frozenset[str]:
    """:func:`_held_since` beside a stopped ``write``, over or finished here: whose rows stay in rekordbox (R-3150).

    ONLY THOSE A SYNC THAT SKIPPED A SIDE NAMED and each since has said again, never one the record
    alone shows, since what a stop sent may be what put it there. After a sync since that skipped a
    side, by :func:`_held_since` as it is. Before one, EACH WHERE THE ACCOUNT LISTS IT AS THE LAST
    STOP LEFT IT, as far as its moves may have gone and what it asked for last: one a person may have
    moved past another follows that move, and so do all where the tracks of the last snapshot, or of
    the order kept since, stand in an order that stop cannot have left.

    AND BY EVERY LIST A SYNC HAS READ SINCE THE SNAPSHOT, one that left the pair out among them: a
    place a person moved it from since, and put it back to, is theirs. So is any where a track the
    snapshot had, or this one, was off the account at one of them and is on it now.
    """
    kept = held.order_left
    if kept is None or not kept.returned:
        return frozenset()

    def keys(*ids: str) -> tuple[str, ...]:
        return pair_merge.distinct(map(alias, ids))

    names, now = keys(*kept.returned), keys(*listed)
    known = {*keys(*(held.account or ())), *names}
    # One a sync since read and the snapshot lacks is a person's to move all the same.
    judged = known.union(keys(*kept.account))
    readings = [keys(*one) for one in (*held.readings, *held.read_past)]
    lists = [*readings, *(keys(*one) for way in held.order_ways for one in way)]
    back = {key for key in known.intersection(now) if any(key not in one for one in lists)}
    if back.difference(names):
        return frozenset()

    def unmoved(reading: Sequence[str], ways: Sequence[Sequence[str]]) -> frozenset[str]:
        stood = [way for way in ways if not pair_merge.order_changed([one for one in way if one in judged], reading)]
        return frozenset(
            key for key in names if any(key not in pair_merge.moved_among(way, reading, (key,), reading) for way in stood)
        )

    last = _last_stop(write)
    left = [keys(*way, *last.target, *kept.returned) for way in last.ways]
    if _kept_order(held, write) is not None:
        stay = _held_since(kept, listed=listed, then=(), alias=alias)
    else:
        stay = unmoved(now, left)
    ways = [keys(*kept.account, *kept.returned), *left]
    return stay.difference(back).intersection(*(unmoved(reading, ways) for reading in readings))


def _place_given(
    held: Any,
    kept: Any,
    base: pair_merge.Base,
    *,
    listed: Sequence[str],
    rows: Sequence[str],
    alias: Callable[[str], str],
    as_key: Callable[[str], str],
) -> frozenset[str]:
    """The keys whose place in ``rows`` a sync that skipped a side (``kept``) says the account is still owed (R-3114).

    ONLY WHERE THE SIDES STOOD APART ON IT at the last whole sync too (``base``), so a person gave
    that place, and nobody has moved anything on the account since, or it leads. NOR WHERE
    REKORDBOX'S ROWS STAND ELSEWHERE than that sync left them: our own write may have carried it.
    """
    if kept is None or not kept.owed or _moved_since_whole(held, kept, listed, alias=alias):
        return frozenset()
    if pair_merge.order_changed(rows, base.rekordbox):
        return frozenset()
    return pair_merge.out_of_run(base.account, base.rekordbox, {as_key(row) for row in kept.owed})


def _moved_since_whole(held: Any, kept: Any, listed: Sequence[str], *, alias: Callable[[str], str]) -> bool:
    """Whether a person has moved anything on the account since the last whole sync, put back since or not (R-3114).

    BY EVERY ORDER A SYNC SINCE FOUND IT IN, never the last alone, which says nothing of a move
    before it. A way one of our own writes took it is no person's, and what comes after is read
    against where that write left it.
    """
    def keys(ids: Sequence[str]) -> tuple[str, ...]:
        return pair_merge.distinct(map(alias, ids))

    stood = [keys(held.account or ())]
    for began, ended in (*held.order_ways, (kept.account, kept.account), (listed, listed)):
        found, left = keys(began), keys(ended)
        if any(pair_merge.order_changed(found, one) for one in stood):
            return True
        stood = [left] if pair_merge.order_changed(left, found) else [*stood, left]
    return False


def _rows_held(
    kept: Any,
    keys: Collection[str],
    *,
    off: Mapping[str, str],
    listed: Sequence[str],
    rows: Sequence[str],
    alias: Callable[[str], str],
    content_of: Mapping[str, str],
    known: Collection[str],
) -> tuple[str, ...]:
    """The release of each of ``keys``, as listed now or else as ``off`` or ``kept`` names it, in the order of ``rows`` (R-3099).

    NONE where a person put another row in for one of them since the last whole sync, which held
    no such row (``known``): whether a write of ours carried it since cannot be told by its place.
    """
    held = [key for key in pair_merge.distinct(rows) if key in keys]
    if any(content_of.get(key) not in known for key in held):
        return ()
    releases = (*(kept.returned if kept is not None else ()), *off.values(), *reversed(listed))
    release = {alias(one): one for one in releases}
    return tuple(release[key] for key in held)


def _says_owed(
    held: Any,
    write: pair_stopped.StoppedWrite,
    kept: Any,
    *,
    listed: Sequence[str],
    unread: Collection[str],
    whole: bool,
    finishing: bool,
    alias: Callable[[str], str],
    as_key: Callable[[str], str],
) -> Any:
    """The ``pairs.OrderLeft`` that says whose place each row stands in beside ``write``, or None (R-3079, R-3117).

    The one a sync since the last stop ``kept``, or else the last one kept before it asked the
    account anything: that stop's as it began, or, for a run continued and stopped again, which
    keeps none of its own, that of a sync before the continue.
    THAT ONE ONLY WHERE NO STOP'S OWN MOVES may be why one of ``unread``, the keys that do
    not read of the rows and of what the account has ``listed``, stands where it does (R-3116):
    moves half done carry a track where nobody chose, and its row may be off the playlist now
    and put back after, or another be in for it. Asked of them all together, since what is kept
    is known of every row or of none. Where the stopped order is still ``finishing``, only where
    no stop sent a move. None where it does not say, as in a record from before R-3053 or one
    kept past a stop whose moves may be why.

    R-3120. NOR IS A ROW THE ORDER THAT STOP OWED REKORDBOX HOLDS still owed its place where no stop
    sent a move: it followed the account there, later than what it kept as it began. One that order
    leaves out is owed still, and so is one whose first release then is not the one ``listed`` first
    now.
    """
    if kept is None and (
        write.sent_nothing
        if finishing
        else not pair_stopped.may_have_placed(write.stops, listed, unread, whole=whole, alias=alias)
    ):
        kept = held.order_left
        if kept is not None and kept.owed is not None and write.sent_nothing:
            then, now = ({alias(one): one for one in reversed(ids)} for ids in (write.row_order or (), listed))
            took = {key for key, one in then.items() if now.get(key, one) == one}
            kept = replace(kept, owed=tuple(row for row in kept.owed if as_key(row) not in took))
    return kept if kept is not None and kept.owed is not None else None


def _unread_reordered(
    held: Any,
    kept: Any,
    *,
    unread: Collection[str],
    reads: Collection[str],
    listed: Sequence[str],
    alias: Callable[[str], str],
) -> bool:
    """Whether a person moved a track of ``unread`` on the account since a sync last left it in order (R-3054).

    AGAINST WHAT THAT SYNC LEFT, its own moves in it, so a place only those changed is no
    move: the snapshot, or the order one that moved none kept since (``kept``). Beside the
    tracks that read (``reads``), whose own moves the merge sees. A move that sync read
    itself is no change since, as for a track that reads. ONE ANOTHER RELEASE PLACED then is
    nobody's move, and ONE THAT SYNC COULD NOT PLACE (R-3042) is left out, unless it knew that
    one moved, since only then is where it was left known.
    """
    left = kept.account if kept is not None else [one for one in held.account or () if one not in held.kept_off]
    unseen = kept.may_lead if kept is not None else ()
    stood, here = ({alias(one): one for one in reversed(ids)} for ids in (left, listed))
    unplaced = {alias(track) for one in unseen for track in one.tracks}
    unplaced -= {alias(track) for one in unseen for track in one.moved} & set(unread)
    counted = {key for key in unread if stood.get(key) == here.get(key)} - unplaced
    now = [key for key in pair_merge.distinct(map(alias, listed)) if key in counted or key in reads and key not in unplaced]
    return bool(counted) and pair_merge.order_changed(now, pair_merge.distinct(map(alias, left)))


def _stood_in(
    left: Any,
    now: Sequence[str],
    *,
    shown: Sequence[str],
    alias: Callable[[str], str],
    order_keys: Callable[[Sequence[str]], tuple[str, ...]],
    back: Collection[str] = (),
) -> pair_merge.Stopped:
    """The order ``left`` says each side stood in, as keys, those of ``back`` left out, the account standing in ``now``."""
    listed = tuple(key for key in now if key not in back)
    stood = pair_merge.distinct(key for one in left.account if (key := alias(one)) not in back)
    unplaced = {alias(one) for unseen in left.may_lead for one in unseen.tracks}
    return pair_merge.Stopped(
        account=tuple(key for key in stood if key not in unplaced),
        rekordbox=order_keys(left.rekordbox),
        leader=left.leader,
        unseen_moved=any(_unseen_moved(one, stood, listed, shown=shown, alias=alias) for one in left.may_lead),
    )


def _keyed(move: pair_model.UnreadMove) -> tuple[Callable[[str], str], Callable[[str], str]]:
    """The key an account track is read as and the one a rekordbox row is, as the plan had them."""

    def alias(remote_id: str) -> str:
        return move.aliased.get(remote_id) or remote_key(remote_id)

    def as_key(content_id: str) -> str:
        return remote_key(move.canon[content_id]) if content_id in move.canon else row_key(content_id)

    return alias, as_key


def unread_move_leads(
    one: PairPlan,
    held: Any,
    listed: Sequence[str],
    *,
    asked: Iterable[pair_stopped.Asked],
    dates: Mapping[str, str] | None,
) -> bool:
    """Whether a track the account cannot read moved since ``one``, so a plan of ``listed`` lets its order lead (R-3111).

    For the check before the write of a plan rekordbox's order leads, where nothing else moved
    since. ``held`` is the pair AS RECORDED NOW, which another sync may have changed while the
    gate waited. Moved is a row's track standing elsewhere than the plan read it, one another
    release of which reads among them: the first listed places the row. WHO LEADS is asked of
    the merge, as a plan asks it, so a move leads over an order still owed to the account only
    where the list is known to be from after the sync that left it (R-3110).
    """
    move = one.unread_move
    if move is None or set(listed) != set(one.account_listed):
        return False
    alias, as_key = _keyed(move)
    was, now = (
        [key for key in pair_merge.distinct(map(alias, ids)) if key in move.reads or key in move.counting]
        for ids in (one.account_listed, listed)
    )
    if not pair_merge.order_changed(now, was):
        return False

    def order_keys(content_ids: Sequence[str]) -> tuple[str, ...]:
        return _order_keys(content_ids, move.put_in, as_key=as_key)

    reads = tuple(key for key in now if key in move.reads)
    rekordbox = tuple(move.matched.get(row) or as_key(row) for row, _entry in one.rekordbox_before)
    members = [member.content_id for member in held.rekordbox or ()]
    base = pair_merge.Base(
        account=pair_merge.distinct(key for track in held.account or () if (key := alias(track)) not in move.unseen),
        rekordbox=tuple(map(as_key, members)),
    )
    # As the plan reads who changed rekordbox's order (R-3070, R-3113).
    stood = _with_owed_placed(
        order_keys(members) if held.order_told else base.rekordbox,
        held.owed,
        now=rekordbox,
        matches={remote_of(key): row for row, key in move.matched.items()},
        certain=move.certain.intersection,
        alias=alias,
    )
    base = replace(base, order=pair_merge.Base(account=base.account, rekordbox=stood))
    left = held.order_left
    reordered, newer = counted_move(move, held, listed, asked=asked, dates=dates)
    return (
        pair_merge.merge(
            base,
            pair_merge.Side(reads, reordered=reordered, newer=newer),
            pair_merge.Side(rekordbox),
            stopped=(
                _stood_in(left, reads, shown=reads, alias=alias, order_keys=order_keys) if left is not None else None
            ),
        ).leader
        == pair_merge.ACCOUNT
    )


def counted_move(
    move: pair_model.UnreadMove,
    held: Any,
    listed: Sequence[str],
    *,
    asked: Iterable[pair_stopped.Asked],
    dates: Mapping[str, str] | None,
) -> tuple[bool, bool]:
    """Whether a person moved a track with no title in ``listed`` since a sync last left it in order (R-3054), and whether that is known to be since the sync that left an order owed (R-3110).

    The plan asks it of its own listing, and the check before the write of a later one
    (R-3111). ``held`` is the pair as recorded, or as judged from before an add (R-3126), no stopped write waiting on it, ``asked`` and
    ``dates`` as :func:`_listed_since` reads them.
    """
    alias, as_key = _keyed(move)
    followed, _owed = _unread_followed(
        held,
        held.order_left,
        unread=move.unread,
        listed=listed,
        linked=move.linked,
        certain=move.certain.intersection,
        standing=move.standing,
        matched=move.matched,
        alias=alias,
        as_key=as_key,
        passing=False,
    )
    # One the service withdrew and lists again unmoved (R-3072) is followed here, and counts for nothing.
    counting = move.counting & followed.keys()
    reordered = _unread_reordered(
        held, held.order_left, unread=counting, reads=move.reads, listed=listed, alias=alias
    )
    # OVER AN ORDER STILL OWED IT LEADS only where this list is from after the sync that left it.
    newer = reordered and held.order_left is not None and _listed_since(
        held,
        held.order_left,
        listed,
        moved={one for one in listed if alias(one) in counting},
        asked=asked,
        dates=dates,
    )
    return reordered, newer


def _in_question(
    held: Any,
    unread: Collection[str],
    *,
    known: Mapping[str, str],
    links: Mapping[str, str],
    alias: Callable[[str], str],
) -> tuple[str, ...]:
    """The ``unread`` releases :func:`_unread_followed` may ask whether each is its row's track.

    One no past sync linked, or that another release of its row was listed before.
    """
    before = [held.account or (), *([held.order_left.account] if held.order_left is not None else [])]
    first = [{alias(one): one for one in reversed(ids)} for ids in before]
    return tuple(
        one
        for one in unread
        if one in known and (one not in links or any(ids.get(alias(one), one) != one for ids in first))
    )


def _listed_since(
    held: Any,
    kept: Any,
    reading: Sequence[str],
    *,
    moved: Collection[str],
    asked: Iterable[pair_stopped.Asked],
    dates: Mapping[str, str] | None,
) -> bool:
    """Whether ``reading`` is known to show a move made since the sync that left ``kept`` (R-3110).

    NEVER WHERE THE TRACKS THAT DO NOT READ (``moved``) STAND as in an order the account is known
    to have had since the snapshot, whatever the time: the provider may serve an old list again,
    and a sync that read one kept it as the order it left, so the one the account stood in all
    along would read as a move. For :data:`pair_held.LATELY` after that sync the list may also be
    from before a track it asked for and then stopped, so it must hold each, dated about then, or
    from before one it took off, or had still to take off when it stopped, so it must hold none. An order
    no sync since the snapshot read is not known here. With no ``dates`` to ask, each it asked for
    is taken as dated so.
    """
    from cratekit.favorites import placeholders

    at = placeholders.parse_hearted(kept.at)
    snapshot_at = placeholders.parse_hearted(held.synced)
    if at is None or snapshot_at is None:
        return False
    snapshot = tuple(held.account or ())
    if any(
        set(moved) <= set(start) and pair_stopped.reached(start, end, reading)
        for start, end in ((snapshot, snapshot), *held.order_ways)
    ):
        return False
    if not pair_held.lately(at, pair_model._now()):
        return True
    for one in asked:
        if one.at < at:
            continue
        if one.track not in reading:
            return False
        if dates is None:
            continue
        added = placeholders.parse_hearted(dates.get(one.track))
        if added is None or not added > max(snapshot_at, one.at - pair_stopped.ADDED_WITHIN):
            return False
    # A STOP KEEPS ITS ORDER BEFORE IT ASKS, with what it was to take off still on the account. Only
    # where no side was skipped since the snapshot is that known to be a stop's.
    rows = {row.content_id for row in held.rekordbox or ()}.difference(kept.rekordbox)
    off = {
        track for track in snapshot
        if track not in kept.account or kept.stops_alone and held.links.get(track) in rows
    }
    return off.isdisjoint(reading)


def _returned_unmoved(
    held: Any,
    kept: Any,
    followed: Mapping[str, str],
    *,
    since: Collection[str],
    listed: Sequence[str],
    alias: Callable[[str], str],
) -> dict[str, str]:
    """Those of ``followed`` the service withdrew that nobody moved since it listed them again (R-3072).

    The record keeps what was withdrawn last, where no list held it, so one listed there
    again has not moved WHERE NOTHING ELSE THE RECORD HOLDS HAS EITHER: rekordbox's place
    for its row stands, as it does once the track reads. A track added or taken off beside
    it is no move. Nor may anything have moved since a sync that skipped a side (``kept``),
    nor that one say the track was. AT EVERY SYNC WHILE IT DOES NOT READ, by what the record
    says was listed again so (``held.returned``), or the first would leave it one a person placed.
    And those of ``since`` (:func:`_held_since`), though a write of ours moved others on the
    account beside them (R-3099).
    """
    left = {key: one for key, one in followed.items() if key in since}
    now = tuple(map(alias, listed))
    stood = [held.account or (), *([kept.account] if kept is not None else [])]
    if any(pair_merge.order_changed(pair_merge.distinct(now), pair_merge.distinct(map(alias, one))) for one in stood):
        return left
    moved = {alias(one) for unseen in kept.unseen for one in unseen.moved} if kept is not None else set()
    back = {*held.kept_off, *held.returned}
    return left | {key: one for key, one in followed.items() if one in back and key not in moved}


def _still_returned(
    held: Any,
    kept: Any,
    write: pair_stopped.StoppedWrite | None,
    returned: Mapping[str, str],
    followed: Collection[str],
    *,
    unread: Mapping[str, str],
    rows: Sequence[str],
    as_key: Callable[[str], str],
    alias: Callable[[str], str],
) -> tuple[str, ...]:
    """The releases the record says no person has placed since the service listed them again (R-3072).

    Those ``returned`` at this sync, the account's order leading, and those the last one
    said, beside a stopped write too, by the release ``unread`` lists for the row now. NOT
    WHERE A PERSON MAY HAVE PLACED THE ROW in rekordbox since the last sync, one that
    skipped a side or one that stopped (``write``): that place is owed to the account. A
    row put in for the one the last sync held is a person's too.
    """
    before = [[member.content_id for member in held.rekordbox or ()]]
    if kept is not None:
        before.append(list(kept.rekordbox))
    if write is not None:
        before.append([content_id for content_id, _row in write.rekordbox])
    orders = [tuple(map(as_key, one)) for one in before]
    back = {key: unread[key] for key in map(alias, held.returned) if key in unread and key not in followed}
    back.update(returned)
    return tuple(
        back[key]
        for key in pair_merge.distinct(rows)
        if key in back
        and key in orders[0]
        and not any(pair_merge.moved_among(was, rows, (key,), rows, in_doubt=True) for was in orders)
    )


def _with_rows_left(
    leading: Sequence[str],
    rows: Sequence[str],
    listed: Sequence[str],
    left: Collection[str],
    *,
    reads: Collection[str],
    given: Collection[str] = (),
    held_then: Collection[str],
    stood: Sequence[str] = (),
    own: Collection[str] = frozenset(),
    last: Collection[str] = (),
) -> tuple[str, ...]:
    """``leading`` with each key of ``left`` put behind the row before it in rekordbox, its place there (R-3072).

    And behind a track rekordbox did not hold at the last sync (``held_then``) that stands
    there and is ``listed`` ahead of it, so one put first on the account stays first, as it
    does once every track reads. One that ``reads`` goes by every row held then and not by the
    one before it alone, which may be new or stand elsewhere on the account (R-3099). A row that
    stood before it then (``stood``) and was taken off since stops it nowhere, or it would stand
    before such a new track (R-3151); one that stood behind it still does. One whose
    place a person has ``given`` goes behind no track rekordbox has behind it (R-3114). It goes
    behind each of ``last`` that stands there and rekordbox has ahead of it (R-3133), and one of
    our ``own`` adds the account lists last goes ahead of it or not as rekordbox has the two
    (R-3150). One not ``listed``, which a short listing does not show, goes behind every row
    before it, so no key of ``left`` changes sides with it (R-3106).
    """
    placed = list(pair_merge.distinct(leading))
    for index, key in enumerate(rows):
        if key not in left:
            continue
        if key not in listed:
            placed.insert(max((placed.index(one) + 1 for one in rows[:index] if one in placed), default=0), key)
            continue
        behind = rows[index:] if key in given else ()
        held = set(held_then).difference(set(stood[: stood.index(key)] if key in stood else ()).difference(rows))
        ahead = set(listed[: listed.index(key)]).difference(held, own, behind)
        ahead.update({*own, *last}.intersection(rows[:index]))
        by = placed if key not in reads else set(held_then).intersection(placed)
        at = next((placed.index(one) + 1 for one in reversed(rows[:index]) if one in by), 0)
        if key in reads:
            at = _least_apart(placed, before=by & set(rows[:index]), after=by & set(rows[index:]), behind=at)
        while at < len(placed) and placed[at] in ahead:
            at += 1
        placed.insert(at, key)
    return tuple(placed)


def _put_in_for(
    content_of: Mapping[str, str],
    links: Mapping[str, str],
    *,
    certain: Callable[[Mapping[str, str]], Collection[str]],
) -> dict[str, tuple[str, str]]:
    """Each row put in for another that is still in the collection, with the key it is read as and that other row (R-3113).

    The link of its track names the other for as long as the collection holds it, so a past
    order would read this one as no track. Never where the match is not ``certain``, nor for
    a row several releases link, since which of them it is put in for is not known.
    """
    releases = Counter(links.values())
    matches = {
        track: row
        for key, row in content_of.items()
        if (track := remote_of(key)) in links and links[track] != row and releases[links[track]] == 1
    }
    return {matches[track]: (remote_key(track), links[track]) for track in certain(matches)}


def _put_in_before(
    reader: _Reader,
    held: Any,
    base_members: Collection[Any],
    content_of: Mapping[str, str],
    links: Mapping[str, str],
    *,
    rows: Mapping[str, playlist_pair.Row],
    codes: Mapping[str, str],
    certain: Callable[[Mapping[str, str]], Collection[str]],
) -> dict[str, tuple[str, str]]:
    """Each row of the last snapshot (``base_members``) put in for another as :func:`_put_in_for`'s are, and gone since, with the key it was read as and the row there now (R-3196).

    ONLY WHERE THE PAIR'S RECORD NAMES IT for the track, for no other, and no third row beside it and
    the one there now (``Pair.matched``), which a sync that skipped a side may have seen stand for the
    track in the order it left. And where it carries the track's ISRC still, its collection row
    the same one, as the row there now does and no other in the playlist (``certain``). NEVER WHERE
    THAT RECORD NAMES THE LINKED ROW: it stood beside this one, or such a sync saw it put in and
    may have made the link. Nor one another release was linked to since, which it may have stood for.

    WHERE THIS ROW OR THE LINKED ONE HAS LEFT THE COLLECTION, only one the last whole sync said was
    surely the track's (``Pair.put_in``, R-3320), since nothing here can say so now. NOR THIS ROW GONE
    AND THE ONE THERE NOW BEHIND EVERY ONE of that sync (``rows``, in the playlist's order), where
    rekordbox puts a file merely imported again (R-3112). One taken off and added back since is none
    of that sync's, its membership another.
    """
    members = {member.content_id for member in base_members}
    named = Counter(row for one in held.matched.values() for row in one)
    was: dict[str, str] = {}
    for track, its in held.matched.items():
        if links.get(track) in its or remote_key(track) not in content_of:
            continue
        stood = [row for row in its if row in members]
        before = [row for row in its if row != content_of[remote_key(track)]]
        if len(stood) == 1 and stood == before and named[stood[0]] == 1 and stood[0] not in links.values():
            if track in links or held.put_in.get(track) == stood[0]:
                was[track] = stood[0]
    if not was:
        return {}
    there = playlist_pair.content(reader.db, was.values())
    marks = playlist_pair.marks(reader.db, was.values())
    order = list(rows)
    then = {(member.content_id, member.row_id) for member in base_members}
    stay = {row for row, one in rows.items() if (row, one.row_id) in then}
    now = {}
    for track, row in was.items():
        new = content_of[remote_key(track)]
        if row in there:
            sure = held.matched[track][row] == marks.get(row) and codes.get(track, "") == _code(reader.cfg, there[row])
        else:
            sure = held.put_in.get(track) == row and not stay.isdisjoint(order[order.index(new) + 1 :])
        if sure:
            now[track] = new
    return {was[track]: (remote_key(track), now[track]) for track in certain(now)}


def _rows_for(
    cfg: config.Config,
    known: Mapping[str, str],
    *,
    live: Mapping[str, playlist_pair.Row],
    content_of: Mapping[str, str],
    rows: Mapping[str, playlist_pair.Row],
    identities: Mapping[str, tuple[str, str]],
    codes: Mapping[str, str],
) -> dict[str, tuple[str, ...]]:
    """Each ``known`` track's rows: the one its link names, the one matched to it here, and every
    other of the playlist under its ISRC, as the account or that linked row says it (R-3195).

    BESIDE A ROW OTHER THAN THE LINKED ONE, EACH WITH NO TRACK THAT COULD NOT BE READ TOO: it may be
    that track's, and its file can come back since with no ISRC to say so.
    """
    under: dict[str, list[str]] = {}
    for content_id, row in rows.items():
        code = identities[content_id][0] if content_id in identities else match.isrc_token(row.isrc)
        under.setdefault(code, []).append(content_id)
    found = {}
    replaced = []
    for track, linked in known.items():
        said = {codes.get(track, ""), match.isrc_token(live[linked].isrc) if linked in live else ""} - {""}
        carrying = [one for code in said for one in under.get(code, ())]
        found[track] = pair_merge.distinct((linked, content_of.get(remote_key(track), linked), *carrying))
        if any(one in rows for one in found[track][1:]):
            replaced.append(track)
    if replaced:
        unread = [
            one for one in under.get("", ()) if one in identities and not pair_read.says_no_isrc(cfg, rows[one].path)
        ]
        for track in replaced:
            found[track] = pair_merge.distinct((*found[track], *unread))
    return found


def _stood_for(
    reader: _Reader,
    members: Collection[str],
    *,
    matched: Mapping[str, Mapping[str, str]],
    links: Mapping[str, str],
    linked: Collection[str],
    live: Mapping[str, playlist_pair.Row],
    then: Collection[str],
    listed: Collection[str],
    content_of: Mapping[str, str],
    rows: Mapping[str, playlist_pair.Row],
    identities: Mapping[str, tuple[str, str]],
    codes: Mapping[str, str],
    on_account: Mapping[str, Sequence[str]],
    tied: Collection[str],
) -> dict[str, str]:
    """Each row put in for one still in the collection, with its track's key, where one side has that track no more (R-3195).

    Its track's link names the other row, so the removal of this one reads as of no track, and of
    its track as an addition here. ONLY WHERE THE LAST SYNC'S RECORD NAMES THIS ROW as the track's, it
    alone and for no other track (``matched``), AND NOTHING ELSE CAN BE THE TRACK'S: the account held it
    ``then``, the row its link names has that one release, and this row, gone from the playlist or
    matched to the track in it, alone carries its ISRC, here and among the ``members`` of the last
    sync, with no other track ``listed`` under it. So never with the linked row beside it. The
    account says that ISRC, or once the track is off it the row the link names, and then the
    catalogue names the track for this row, not ``tied``. ANOTHER ROW WHOSE ISRC CANNOT BE READ,
    gone from the collection or its file not there, may be the track's, and so may one that says it has
    none and was put in since, unless it was ``linked`` to one of its own that the account held then.
    """
    releases = Counter(links.values())
    named = Counter(row for one in matched.values() for row in one)
    wanted: dict[str, str] = {}
    for track, row in links.items():
        key = remote_key(track)
        if len(matched.get(track, ())) != 1 or key not in then or releases[row] > 1:
            continue
        if (key in listed) == (key in content_of):
            continue
        code = codes.get(track, "") if key in listed else _code(reader.cfg, live[row])
        if list(on_account.get(code, ())) == ([track] if key in listed else []):
            wanted[key] = code
    if not wanted:
        return {}
    left = set(members).difference(rows)
    gone = playlist_pair.content(reader.db, left)
    if not left.difference(gone) <= set(linked):
        return {}
    either = {**rows, **gone}
    carriers = _carriers(reader.cfg, either, identities)
    if not all(
        one in linked or one in members and pair_read.says_no_isrc(reader.cfg, either[one].path)
        for one in carriers.get("", ())
    ):
        return {}
    marks = playlist_pair.marks(reader.db, either)
    found = {}
    for key, code in wanted.items():
        carrying = carriers.get(code, set())
        row = next(iter(carrying), "")
        if len(carrying) != 1 or releases[row] or row in tied:
            continue
        if named[row] != 1 or matched[remote_of(key)].get(row) != marks[row]:
            continue
        if content_of[key] == row if key in content_of else row in gone:
            found[row] = key
    return found


def _order_keys(
    content_ids: Sequence[str], put_in: Mapping[str, tuple[str, str]], *, as_key: Callable[[str], str]
) -> tuple[str, ...]:
    """The keys of the rows a side stood in, for who changed its order alone (R-3113).

    A row ``put_in`` for one its track's link still names stood as that track there too,
    unless the linked one stood beside it, or the one put in for it since (R-3196).
    """
    return tuple(
        put_in[one][0] if one in put_in and put_in[one][1] not in content_ids else as_key(one)
        for one in content_ids
    )


def _least_apart(placed: Sequence[str], *, before: Collection[str], after: Collection[str], behind: int) -> int:
    """The place in ``placed`` with the fewest of ``before`` and ``after`` on the wrong side of it, ``behind`` if as good (R-3099)."""
    wrong = [len(before)]
    for one in placed:
        wrong.append(wrong[-1] - (one in before) + (one in after))
    return min(range(len(wrong)), key=lambda at: (wrong[at], at != behind, at))


def _with_owed_placed(
    stood: tuple[str, ...],
    owed: Iterable[str],
    *,
    now: Sequence[str],
    matches: Mapping[str, str],
    certain: Callable[[Mapping[str, str]], Collection[str]],
    alias: Callable[[str], str],
) -> tuple[str, ...]:
    """Rekordbox's order at the last sync, each track ``owed`` its place then where its new row stands (R-3070).

    For one whose row is gone since, another here read as it (``matches``): the sides stood
    apart on it, which only what that sync kept says. Where it stands NOW, since a person put it there.
    """
    for key in map(alias, certain({one: matches[one] for one in owed if one in matches})):
        stood = pair_merge.placed(stood, [one for one in now if one == key or one in stood])
    return stood


def _certain(
    cfg: config.Config,
    matches: Mapping[str, str],
    *,
    links: Mapping[str, str],
    codes: Mapping[str, str],
    on_account: Mapping[str, Sequence[str]],
    rows: Mapping[str, Any],
    identities: Mapping[str, tuple[str, str]],
) -> frozenset[str]:
    """The tracks of ``matches``, each to the row it is read as, that are that row's and no other's (R-3051).

    By the ISRC each is listed with (``codes``): no other listed track carries it, and no other row of
    the playlist. One listed with none is its row's only where a past sync's link says that row.
    """
    if not matches:
        return frozenset()
    carriers = _carriers(cfg, rows, identities)
    sure = set()
    for one, row in matches.items():
        code = codes.get(one, "")
        carrying = carriers.get(code, set()) if code else set()
        if (
            len(on_account.get(code, ())) <= 1
            and carrying <= {row}
            and (carrying or links.get(one) == row)
        ):
            sure.add(one)
    return frozenset(sure)


def _code(cfg: config.Config, row: playlist_pair.Row) -> str:
    """The ISRC a collection row carries, from the database or else its file."""
    return match.isrc_token(row.isrc) or pair_read.file_identity(cfg, row.path)[0]


def _carriers(
    cfg: config.Config, rows: Mapping[str, playlist_pair.Row], identities: Mapping[str, tuple[str, str]]
) -> dict[str, set[str]]:
    """The ``rows`` that carry each ISRC, one read already in ``identities`` not read again."""
    carriers: dict[str, set[str]] = {}
    for content_id, row in rows.items():
        code = identities[content_id][0] if content_id in identities else _code(cfg, row)
        carriers.setdefault(code, set()).add(content_id)
    return carriers


def _finish_followed(
    ordered: pair_stopped.StoppedWrite | pair_stopped.Owed,
    readable: Sequence[str],
    listed: Sequence[str],
    rows: Sequence[str],
    *,
    unread: Collection[str],
    moved: Collection[str],
    alias: Callable[[str], str],
) -> tuple[tuple[str, ...], dict[str, str]]:
    """The finished order as rekordbox's rows take it, and :func:`_unread_followed` of it (R-3052).

    BY THE ORDER THE STOPPED WRITE OWED REKORDBOX, never the one it owed the account, which
    keeps such a track behind the one it follows there and so ahead of a row a person put
    between the two. ``readable`` is the others as finished. One a person ``moved`` on the
    account since stands where ``listed``.

    NONE WHERE THAT WRITE OWED REKORDBOX NO ORDER. NOR ONE WHOSE ROW IT LEFT WHERE REKORDBOX
    HAD IT, unless it reads as moved since and no other such stands: of two that traded
    places there, which one a person moved is a guess. Nor one whose first release it ordered is not the first now.
    """
    owed = ordered.row_order
    if owed is None:
        return tuple(listed), {}
    places = list(_with_unread_placed(list(readable), listed, [one for one in owed if one not in moved]))
    here = {alias(one): one for one in reversed(places)}
    left = {here[key] for key in unread}.difference(owed)
    by = (*owed, *(ordered.target if left <= set(moved) else ()))
    then = {alias(one): one for one in reversed(by)}
    followed = {key: here[key] for key in unread if then.get(key) == here[key]}
    # A ROW THAT ORDER DOES NOT HOLD, put in rekordbox since, was added last by a sync since.
    late = frozenset(rows).difference(alias(one) for one in owed)
    return _put_before(places, readable, rows, followed, late, alias=alias), followed


def _put_before(
    listed: Sequence[str],
    readable: Sequence[str],
    rows: Sequence[str],
    followed: Mapping[str, str],
    late: Collection[str],
    *,
    alias: Callable[[str], str],
) -> tuple[str, ...]:
    """``listed`` with each row of ``late`` that ``rows`` has just before one of ``followed`` put before it (R-3052).

    Added on the account, last or then moved up by our own order, it stands behind that one there,
    which is nobody's move. It passes whichever others not read, with a row or none, stand between
    them there, but no track of ``readable``, and none ``rows`` has ahead of it. R-3133. One that
    reads again since is among ``followed`` and not ``readable``, as if it did not.
    """
    places, reads = list(listed), set(readable)
    before = {followed[key]: run for key, run in _just_before(rows, followed, late).items()}
    held = frozenset().union(*before.values())
    for one in (one for one in readable if alias(one) in held):
        at = start = places.index(one)
        ahead = set(rows[: rows.index(alias(one))])
        while start and places[start - 1] not in reads and alias(places[start - 1]) not in ahead:
            start -= 1
        to = next((to for to in range(start, at) if alias(one) in before.get(places[to], ())), at)
        places.insert(to, places.pop(at))
    return tuple(places)


def _unsent_before(
    write: pair_stopped.StoppedWrite,
    held: Any,
    listed: Sequence[str],
    unread: Collection[str],
    *,
    alias: Callable[[str], str],
) -> frozenset[str]:
    """The keys an order of ``write`` or a stop beside it puts before an unread track, last on the account still (R-3131).

    The sync that stopped added each last, and its own order alone says where that row goes.
    One moved since, by a person or by the moves that write sent, is left where it stands.
    """
    stood = {alias(one) for one in held.account or ()}
    asked = _asked_before(write, unread, alias=alias)
    last = (write.stops or (write,))[-1]
    started = pair_merge.appended(last.start, (), last.target)
    return _still_last(stood, map(alias, started), map(alias, listed), asked)


def _asked_before(
    write: pair_stopped.StoppedWrite, unread: Collection[str], *, alias: Callable[[str], str]
) -> frozenset[str]:
    """The keys an order of ``write`` or a stop beside it took past an unread track to just before it (R-3131)."""
    asked: set[str] = set()
    for one in write.stops or (write,):
        started = pair_merge.appended(one.start, (), one.target)
        taken = {alias(track) for track in one.target if pair_merge.passed_by(track, one.target, started).intersection(unread)}
        asked.update(map(alias, _put_just_before(one.target, taken, unread, alias=alias)))
    return frozenset(asked)


def _parted(
    then: Sequence[str],
    now: Sequence[str],
    unread: Collection[str],
    placed: Collection[str],
    *,
    beside: Collection[str],
) -> dict[str, frozenset[str]]:
    """For each key of ``unread``, those of ``placed`` moved from just before it since ``then``, two orders of rekordbox (R-3131).

    By the fewest moves that explain it, the unread one moved instead saying nothing. A row of
    ``beside``, which this sync adds, or another not read may stand between.
    """

    def ahead(order: Sequence[str], key: str, gone: set[str]) -> str | None:
        passed = {*unread, *gone, *(one for one in beside if one not in then)}
        return next((one for one in reversed(order[: order.index(key)]) if one not in passed), None)

    parted = {}
    reads = set(then).difference(unread)
    for key in unread:
        gone: set[str] = set()
        while key in then and key in now:
            one = ahead(then, key, gone)
            if one not in placed or one == ahead(now, key, gone):
                break
            if one in now and not pair_merge.moved_among(then, now, (one,), {*reads, key}):
                break
            gone.add(one)
        if gone:
            parted[key] = frozenset(gone)
    return parted


def _put_just_before(
    order: Sequence[str], keys: Collection[str], unread: Collection[str], *, alias: Callable[[str], str]
) -> tuple[str, ...]:
    """The tracks of ``order`` that read and whose key is one of ``keys``, just before one of ``unread`` or behind another such (R-3131)."""
    found = _just_before(order, unread, {one for one in order if alias(one) in keys})
    return tuple(one for one in order if any(one in run for run in found.values()) and one not in unread)


def _just_before(rows: Sequence[str], these: Collection[str], late: Collection[str]) -> dict[str, frozenset[str]]:
    """The keys of ``late`` that ``rows`` has just before each of ``these``, one behind another."""
    before: dict[str, frozenset[str]] = {}
    run: frozenset[str] = frozenset()
    for key in rows:
        if key in these:
            before[key] = run
        run = run | {key} if key in late else frozenset()
    return before


def _added_there(
    held: Any,
    kept: Any,
    listed: Sequence[str],
    added: Sequence[str] = (),
    *,
    alias: Callable[[str], str],
    as_key: Callable[[str], str],
) -> frozenset[str]:
    """The keys a sync that skipped a side added on the account and still owes rekordbox's place (R-3081).

    THE ORDER ``kept`` SAYS WHICH, where the account's led that sync: rekordbox's place is then
    owed for a row it added, and for none a person added there. Where rekordbox's led, it is owed
    for every row the sides stood apart on, and no unread track among those goes where the account lists it.
    NOT ONE THE LAST WHOLE SYNC HELD on the account.

    So are ``added``, which :func:`_added_unsent` says of a stop since (R-3132).
    """
    if kept is None or kept.owed is None or kept.leader != pair_merge.ACCOUNT:
        return frozenset()
    owed = {*map(as_key, kept.owed), *map(alias, added)}
    there = {alias(one) for one in (*kept.account, *added)}.intersection(map(alias, listed))
    return frozenset(there & owed).difference(map(alias, held.account or ()))


def _moved_since(
    left: Sequence[str], listed: Sequence[str], keys: Collection[str], *, alias: Callable[[str], str]
) -> frozenset[str]:
    """The ``keys`` a person may have moved on the account since a sync ``left`` it so, its own moves in it (R-3130).

    By the fewest moves that explain ``listed``, so one another was moved past is not. WHICH OF TWO
    THAT TRADED PLACES was moved is a guess, so both are, and the account's place for each stands.
    """
    was = tuple(map(alias, left))
    return pair_merge.moved_among(was, tuple(map(alias, listed)), keys, was)


def _still_last(stood: Iterable[str], was: Iterable[str], now: Iterable[str], among: Collection[str]) -> frozenset[str]:
    """The keys of ``among`` that stand on the account as the add that put them there left them, last (R-3081).

    Behind every one of ``stood`` in both orders, and on the same side of each other, since which
    of two that traded places was moved is a guess.
    """
    synced = set(stood)

    def last(keys: list[str]) -> list[str]:
        """The keys of ``among`` listed behind every one of ``stood``."""
        start = 1 + max((at for at, key in enumerate(keys) if key in synced), default=-1)
        return [key for key in keys[start:] if key in among]

    then, since = last(list(was)), last(list(now))
    return frozenset(set(then) & set(since)) - pair_merge.crossed(then, since)


def _moved_past(
    left: Sequence[str],
    listed: Sequence[str],
    unread: Collection[str],
    rows: Collection[str],
    *,
    alias: Callable[[str], str],
) -> frozenset[str]:
    """The ``unread`` keys a person may have moved past one of ``rows`` on the account since a sync ``left`` it so (R-3130).

    Such a one was put where it stands beside those rows. One that passed none of them says nothing of them.
    """
    was, now = tuple(map(alias, left)), tuple(map(alias, listed))
    moved = _moved_since(left, listed, unread, alias=alias)
    return frozenset(key for key in moved if pair_merge.passed_by(key, now, was).intersection(rows))


def _left_behind(
    kept: Any,
    late: Collection[str],
    here: Sequence[str],
    *,
    alias: Callable[[str], str],
    as_key: Callable[[str], str],
) -> frozenset[str]:
    """The keys the add of each of ``late`` left it just behind on the account, of those it was not put behind in rekordbox (R-3133).

    BY THE ORDER ``kept``, whatever reads now. The account's order put each of ``late`` before these, which
    a track that reads would have had written, so none did: a track moved between them since is not one.
    One rekordbox had no row for is one too. NOT ONE THAT A PERSON HAS PUT A ROW OF ``late`` BEHIND in
    rekordbox since, whose rows now are ``here``, or taken that row off. NONE WHERE THE SYNC THAT KEPT IT
    COULD NOT PLACE ONE OF ``late``, not listed then or not read: rekordbox's place for it may be that sync's guess.
    """
    if any(alias(track) in late for one in kept.unseen for track in one.tracks):
        return frozenset()
    keys = [alias(one) for one in kept.account]
    rows = {key: index for index, key in enumerate(map(as_key, kept.rekordbox))}
    found: set[tuple[str, str]] = set()
    for index, key in enumerate(keys):
        if key not in late:
            continue
        for one in reversed(keys[:index]):
            if one in late:
                continue
            if rows.get(one, len(rows)) < rows[key]:
                break
            found.add((one, key))
    now = {key: index for index, key in enumerate(here)}
    since = {one for one, key in found if now.get(one, len(now)) < now.get(key, len(now))}
    return frozenset({one for one, _key in found} - since)


def _put_before_unsent(write: pair_stopped.StoppedWrite, held: Any, unread: Collection[str]) -> bool:
    """Whether every stop since the snapshot only began to put a row before an unread track on the account (R-3081).

    Its order moves no track that reads, so finished as a stopped one it would send nothing, and
    the sides be recorded apart there. NEVER ONE THAT SENT A MOVE, nor where the order kept since
    does not say what is owed. Where no sync before it skipped a side the row is one it was adding
    itself (R-3131), and one not known to have landed is last in its order.
    """
    kept = held.order_left
    if kept is None or kept.owed is None:
        return False

    def alone(one: pair_stopped.StoppedWrite) -> bool:
        start, target = ([track for track in ids if track not in unread] for ids in (one.start, one.target))
        added = target[len(start) :] if kept.stops_alone else []
        return one.sent_nothing and one.leader == pair_merge.ACCOUNT and [*start, *added] == target

    return all(map(alone, write.stops or (write,)))


def _added_unsent(held: Any, write: pair_stopped.StoppedWrite) -> tuple[str, ...]:
    """What the last stop added on the account whose place it then never sent, as it landed there (R-3132).

    Asked where :func:`_put_before_unsent` says so. THE ORDER IT KEPT IS FROM BEFORE THAT ADD, so says
    neither where it landed nor that its place is owed; the stop read the account back after it. Only one
    its own order has elsewhere than the add left it. NONE ONCE A SYNC SINCE KEPT ANOTHER: one
    that order lacks a person may have taken off, and put back since it stands where they put it.
    """
    if _kept_order(held, write) is not None:
        return ()
    last = _last_stop(write)
    astray = pair_merge.crossed(last.start, last.target).difference(held.order_left.account)
    return tuple(one for one in last.start if one in astray)


def _passed(
    listed: Sequence[str], places: Sequence[str], late: Collection[str], *, alias: Callable[[str], str]
) -> frozenset[str]:
    """The keys of ``late`` that ``places`` puts before a track ``listed`` has them behind (R-3081)."""
    return frozenset(alias(one) for one in listed if alias(one) in late and pair_merge.passed_by(one, places, listed))


def _finish_moved(
    since: Iterable[Sequence[str]],
    listed: Sequence[str],
    *,
    unread: Collection[str],
    reads: Collection[str],
    alias: Callable[[str], str],
) -> dict[str, str]:
    """The rows whose tracks a person surely moved on the account since a stop that wrote rekordbox, and the release that places each (R-3121).

    That write put every other row where it goes, so only these follow the account. MOVED PAST
    TRACKS THAT READ (``reads``), whose own moves would show, by more than a move of one of those
    explains, from each order the account is known to have stood in ``since``. Not one whose
    first release then is not the first now.
    """
    here = {alias(one): one for one in reversed(listed)}
    now = pair_merge.distinct(map(alias, listed))
    surely = set(unread)
    for ids in since:
        then = {alias(one): one for one in reversed(ids)}
        surely &= pair_merge.moved_among(pair_merge.distinct(map(alias, ids)), now, surely, reads, surely=True)
        surely = {key for key in surely if then[key] == here[key]}
    return {key: here[key] for key in surely}


def _placed_beside(
    order: Sequence[str], track: str, others: Iterable[Sequence[str]], listed: Sequence[str] = ()
) -> tuple[str, ...]:
    """``order`` with ``track`` put as :func:`pair_merge.standing_as` puts it by the first of ``others`` that has a place for it (R-3121).

    By none, it goes behind the one before it in the last.
    """
    other: Sequence[str] = ()
    for other in others:
        placed, homeless = pair_merge.standing_as(order, other, (track,), listed)
        if not homeless:
            return placed
    return _with_unread_placed(list(order), [one for one in other if one in order or one == track])


def _since_followed(
    write: pair_stopped.StoppedWrite,
    settled: Sequence[str],
    listed: Sequence[str],
    *,
    unread: Collection[str],
    alias: Callable[[str], str],
) -> dict[str, str]:
    """:func:`_unread_followed` where the account was reordered since ``write`` stopped (R-3082).

    A ROW THE ORDER THAT WRITE OWED REKORDBOX HOLDS goes where the account lists its track now.
    ONE THAT ORDER LEAVES OUT stays as rekordbox has it, its place owed the account or whose it is
    not known, unless its track moved on the account since, past others than such tracks, which no
    move of another's explains as well.

    WHERE THAT WRITE SENT MOVES, they may be what put a track where it stands, half done, so
    only one moved since the reading that ``settled`` after them is followed.

    NONE WHERE THAT WRITE OWED REKORDBOX NO ORDER, nor one whose first release then is not the
    first now.
    """
    if write.row_order is None:
        return {}

    def placing(ids: Sequence[str]) -> dict[str, str]:
        """The release that places each key, its first."""
        return {alias(one): one for one in reversed(ids)}

    owed = placing(write.row_order) if write.sent_nothing else {}
    was = write.start if write.sent_nothing else settled
    then, here = placing(was), placing(listed)
    left = set(unread) - owed.keys()
    stood, now = (pair_merge.distinct(alias(one) for one in ids) for ids in (was, listed))
    moved = pair_merge.moved_among(stood, now, left, here.keys() - left, surely=True)
    by = {**{key: then[key] for key in moved}, **owed}
    return {key: here[key] for key in unread if by.get(key) == here[key]}


def _last_stop(write: pair_stopped.StoppedWrite) -> pair_stopped.StoppedWrite:
    return write.bases[-1] if write.bases else write


def _own_adds_awaited(
    asked: Sequence[pair_stopped.Asked],
    *,
    rows: frozenset[str],
    holding: frozenset[str],
    listed: frozenset[str],
    alias: Callable[[str], str],
) -> tuple[str, ...]:
    """The tracks a write put on the account itself, taken off in rekordbox since, that may be there unlisted (R-3035).

    BOTH SIDES THEN READ ALIKE WITHOUT ONE, and unless what the write said is kept, by the pair
    waiting or beside its snapshot (R-3040), the next list to show it would read it as a
    person's addition. ONLY UNDER SIX HOURS
    after that write, or an add that did not land would hold the pair for good, and never
    one a write since is known to have taken off, nor one known to have landed (R-3057), which
    what that write left on the account tells from a list before it.
    """
    off = pair_stopped.known_off(asked)
    return tuple(
        dict.fromkeys(
            one.track
            for one in asked
            if not one.landed
            and one.row not in rows
            and alias(one.track) not in holding
            and one.track not in listed
            and one.track not in off
            and pair_held.lately(one.at)
        )
    )


def _let_go_asked(
    reader: _Reader, account_id: str, held: Any, listed: frozenset[str], *, staying: frozenset[str] = frozenset()
) -> None:
    """Let go of what this pair keeps beside its snapshot six hours past that write (R-3040).

    NOT ONE THIS LIST SHOWS, whose date says whether that write put it there. NOR ONE WHOSE
    MEMBERSHIP IS STILL THERE (``staying``), or a sync that skipped rekordbox again would have the
    next put it back on the account (R-3067).
    """
    going = {
        one.track
        for one in pair_stopped.asked_beside(held.asked)
        if one.track not in listed and one.member not in staying and not pair_held.lately(one.at)
    }
    if going:
        reader.ask(account_id, {track: said for track, said in held.asked.items() if track not in going})


def _stands_as_synced(
    plan: PairPlan,
    held: Any,
    *,
    listed: tuple[str, ...],
    base: pair_merge.Base,
    account_keys: Sequence[str],
    rekordbox_keys: Sequence[str],
    own: frozenset[str],
    readded: bool,
    stopped: pair_merge.Stopped | None,
    stopped_write: pair_stopped.StoppedWrite | None,
) -> bool:
    """Whether recording this pair now would only say again what its last snapshot holds (R-3035).

    ONLY THEN MAY IT WAIT WITH NOTHING RECORDED. A pair left waiting beside any change since,
    this sync's, the stopped write's or a person's, keeps a base from before that change, so
    undoing it before the next snapshot reads as an addition on the other side, and an order
    sent reads as one still owed. ``own`` is the keys of what the stopped write asked for,
    which a base folded with what it left may hold.
    """
    from cratekit.favorites import placeholders

    if plan.withheld or plan.account_writes or plan.rekordbox_writes or readded:
        return False
    if held.left is not None or held.account is None or held.rekordbox is None:
        return False
    # WHICH ONES THE SERVICE WITHDREW TOO, or a track moved between the two sets reads as the same.
    if tuple(held.account) != pair_merge.distinct((*listed, *plan.kept_off)) or set(held.kept_off) != set(plan.kept_off):
        return False
    if [(one.content_id, one.row_id) for one in held.rekordbox] != [tuple(one) for one in plan.rekordbox_before]:
        return False
    if set(base.account) != set(account_keys) or set(base.rekordbox) - own != set(rekordbox_keys) - own:
        return False
    # A TRACK DATED SINCE THE SNAPSHOT was put there again, which only a new one would keep.
    synced = placeholders.parse_hearted(held.synced)
    moments = [placeholders.parse_hearted(plan.account_dates.get(one)) for one in listed]
    if synced is None or any(moment is not None and moment > synced for moment in moments):
        return False
    if stopped_write is None:
        return True
    # AND NOTHING OF THE STOPPED ORDER LEFT TO FINISH: no move of it sent, and each side as it left it.
    return (
        stopped is not None
        and stopped_write.sent_nothing
        and not pair_merge.order_changed(account_keys, stopped.account)
        and not pair_merge.order_changed(rekordbox_keys, stopped.rekordbox)
    )


def _kept_after(held: Any, write: pair_stopped.StoppedWrite) -> Any:
    """The ``pairs.StopReading`` kept on this pair after ``write`` stopped, or None (U234).

    Only one kept for that run and read at or after its moves began counts.
    """
    from cratekit.favorites import placeholders
    kept = getattr(held, "stop_seen", None) if held is not None else None
    if kept is None or kept.run != write.run_id:
        return None
    seen_at = placeholders.parse_hearted(kept.at)
    began = write.moving_at or write.at
    if seen_at is None or seen_at < began:
        return None
    return kept



def _toward(write: pair_stopped.StoppedWrite) -> tuple[str, ...]:
    """Where the moves ``write`` sent could have taken the account (R-1434).

    A write that sent no move stands at its start, so any other order is a
    person's (R-1420); any other write is read along its path to its target.
    """
    return tuple(write.start) if write.sent_nothing else tuple(write.target)



def _readable_moved(
    write: pair_stopped.StoppedWrite,
    kept: Any,
    reading: Sequence[str],
    unread: Iterable[str],
    *,
    moved_nothing: bool,
) -> bool:
    """Whether the reorder read after ``write``'s stop moved a readable track (R-1446).

    ``unread`` ids are left out, since the merge reads none of them. Compared
    with the moves' path for a write that sent no move, else with the settled
    reading ``kept``; with none to compare, the reorder stands.
    """
    left_out = set(unread)
    readable = [one for one in reading if one not in left_out]
    if moved_nothing:
        return not pair_stopped.reached(write.start, _toward(write), readable)
    if kept is None or not kept.settled:
        return True
    return pair_stopped.reordered(
        [one for one in kept.order if one not in left_out], readable
    )



def _unread_moved(
    write: pair_stopped.StoppedWrite,
    kept: Any,
    reading: Sequence[str],
    unread: Iterable[str],
    *,
    moved_nothing: bool,
) -> frozenset[str]:
    """The unread ids the person moved since ``write``'s stop (R-1446).

    Compared with the settled reading ``kept``, or with the start for a write
    that sent no move, over the ids both hold (``pair_merge.out_of_run``).
    With nothing to compare, none is.
    """
    if moved_nothing:
        before: Sequence[str] = write.start
    elif kept is not None and kept.settled:
        before = kept.order
    else:
        return frozenset()
    return pair_merge.out_of_run(before, reading, unread)



def _moved_since_stop(
    reader: _Reader,
    target: Target,
    name: str,
    held: Any,
    write: pair_stopped.StoppedWrite,
    reading: tuple[str, ...],
    *,
    off_path: bool,
    unread: Iterable[str] = (),
) -> bool:
    """Whether settled readings after ``write``'s stop show the person reordered the account (U234).

    ONE READING OFF THE MOVES' PATH SHOWS NOTHING, since it may be the
    provider's partial state or an older order it still serves. The first
    off path reading is kept and settles when one in the same order comes at
    least :data:`AGREE_AFTER` later; a reading on the path is finished and
    never kept, since it may lag the whole write. Once settled, an off path
    reading in another order is kept as the order after and holds the pair
    until a reading :data:`AGREE_AFTER` later agrees, and only then does the
    account lead. A pair with no record keeps nothing, so never leads.
    """
    from dataclasses import replace

    from cratekit.favorites import placeholders
    from cratekit.modules.outbound import pairs

    if held is None:
        return False
    kept = _kept_after(held, write)
    if not off_path:
        # ON THE PATH THE STOP IS FINISHED and nothing is kept, since it may
        # lag the whole write. It ends
        # any order held as the one after, so that order waits afresh.
        if kept is not None and kept.after is not None:
            reader.see_stop(target.account_id, replace(kept, after=None, after_at=""))
        return False
    stamp = timestamp()
    if kept is None:
        reader.see_stop(target.account_id, pairs.StopReading(write.run_id, reading, stamp))
        return False
    first = placeholders.parse_hearted(kept.at)
    if not kept.settled:
        if pair_stopped.reordered(kept.order, reading):
            reader.see_stop(target.account_id, pairs.StopReading(write.run_id, reading, stamp))
        elif first is not None and pair_model._now() - first >= AGREE_AFTER:
            reader.see_stop(target.account_id, replace(kept, settled=True))
        return False
    if not pair_stopped.reordered(kept.order, reading):
        # BACK AT THE SETTLED ORDER: the stop is finished, and an order held
        # as the one after waits afresh if it is read again.
        if kept.after is not None:
            reader.see_stop(target.account_id, replace(kept, after=None, after_at=""))
        return False
    since = placeholders.parse_hearted(kept.after_at) if kept.after is not None else None
    if (
        kept.after is not None
        and since is not None
        and not pair_stopped.reordered(kept.after, reading)
        and pair_model._now() - since >= AGREE_AFTER
    ):
        return True
    if kept.after is None or since is None or pair_stopped.reordered(kept.after, reading):
        reader.see_stop(target.account_id, replace(kept, after=reading, after_at=stamp))
    raise _order_moved(
        target,
        name,
        write.run_id,
        # R-1434. Says what the plan then does (unread moves never lead).
        "each track the account lists with no title or no artist stays where you "
        "put it and the others are finished in the stopped order"
        if unread and not _readable_moved(write, kept, reading, unread, moved_nothing=False)
        else "the account's order is read as yours",
    )



def _order_moved(target: Target, name: str, run_id: str, then: str) -> Exception:
    """The refusal holding a pair whose account order changed since a sync read it settled after a stop (U234)."""
    return refuse(
        SETTLING,
        f"the account playlist {name or target.account_id}'s order changed since a sync "
        f"read it settled after run {run_id}'s write stopped part way through its "
        f"order, and the provider may still be serving an older order: the pair was not "
        f"synced this run, and nothing is written until a reading at least "
        f"{int(AGREE_AFTER.total_seconds() // 60)} minutes later agrees, when {then}",
        steps=("sync the pair again in a few minutes",),
        origin=_ORIGIN,
        detail={
            "account_id": target.account_id,
            "run_id": run_id,
            "problem": "order-moved-since-stop",
        },
    )



def _pending(
    reader: _Reader,
    target: Target,
    held: Any,
    name: str,
    write: pair_stopped.StoppedWrite,
    now: tuple[str, ...],
    *,
    put_anew: Collection[str] = (),
) -> None:
    """Return when this plan may read a pending order's account as it stands, else hold the pair (U231).

    SHOWN AS THE MOVES LEAVE IT, the order has landed, since no lag can serve
    it before every move did. BUT WHERE THE ACCOUNT STOOD IN IT BEFORE THEM (R-3085)
    one can, for :data:`pair_held.LATELY` after the last was sent, and the sync that took it
    for a landing would have the next bring the half done order into rekordbox: such a
    reading must agree too, unless a sync since finished those moves and read them back. SO MUST
    ONE LACKING A TRACK PUT THERE SINCE IT STOOD IN THE REST OF THAT ORDER (R-3143), but as
    :func:`pair_stopped.may_be_from_before` says of the ``put_anew`` tracks.

    ANY OTHER READING MUST AGREE with one kept by an earlier run, taken after
    the moves were sent and at least :data:`AGREE_AFTER` before it, since the
    provider serves older orders for minutes. Until then the pair is held and
    the reading kept; an equal reading too soon keeps the older one.

    EXCEPT SHORT OF WHERE THE MOVES CAN HAVE LEFT IT (R-1394): an agreed
    reading on the path before ``write.sent`` moves may only be a lag, and
    moving from it would land the remaining moves on the wrong tracks. Held,
    and the reading not kept again.
    """
    from cratekit.favorites import placeholders
    if pair_stopped.shows(write.end, now) and not pair_held.maybe_old_end(held, write, now, put_anew):
        return
    assert write.moving_at is not None
    # R-1376. A first sync by hand has no record to keep a reading on, so it
    # is held until the account shows where the moves leave it.
    seen_at = (
        placeholders.parse_hearted(held.seen_at)
        if held is not None and held.seen is not None
        else None
    )
    kept = seen_at is not None and seen_at >= write.moving_at and tuple(held.seen) == now
    agreed = kept and pair_model._now() - seen_at >= AGREE_AFTER
    if agreed:
        at = pair_stopped.positions(write.start, write.target, now)
        if not at or max(at) >= write.sent:
            return
        raise _settling(target.account_id, name, write.run_id, lag=True, write=write, at=max(at))
    if not kept:
        reader.see(target.account_id, now)
        if pair_stopped.shows(write.end, now):
            # R-3085. THE ORDER THE STOP OWED, READ THERE, or the rest of it. So an order off the moves' path read since is
            # a person's once it settles, as it was when this reading was itself recorded as synced.
            from cratekit.modules.outbound import pairs

            # R-3143. A TRACK THE LIST LACKS STANDS WHERE THE MOVES LEAVE IT, or a person moving it alone is
            # read as no change and undone.
            owed = pair_merge.placed(write.end, now)
            reader.see_stop(target.account_id, pairs.StopReading(write.run_id, owed, timestamp(), settled=True))
    raise _settling(target.account_id, name, write.run_id, lag=False)



def _keeps_order(cfg: config.Config, rekordbox: playlist_pair.Playlist, home: Any) -> bool:
    """Whether this pair's account playlist is put in rekordbox's order (U231).

    Only under :data:`ORDER_FOLDER`, unless ``outbound.pair_order_every_pair``.
    """
    if cfg.outbound.pair_order_every_pair:
        return True
    if rekordbox.playlist_id:
        # UNDER THE FOLDER, never a root playlist of its name.
        return bool(rekordbox.ancestors) and rekordbox.top[1] == ORDER_FOLDER
    path = tuple(getattr(home, "path", ()) or ())
    return len(path) > 1 and path[0] == ORDER_FOLDER



def _with_unread_placed(
    ordered: list[str],
    listed: Sequence[str],
    target: Sequence[str] = (),
    *,
    never: Mapping[str, Collection[str]] | None = None,
    alias: Callable[[str], str] = str,
) -> tuple[str, ...]:
    """``ordered`` with every id of ``listed`` it lacks put back after its neighbour (R-1264).

    The merge cannot read an unread track, so it keeps its place behind the
    track listed before it, or the front, and the written order is whole.

    R-1432. At a finish, each unread id ``target`` names is placed first,
    behind the track ``target`` puts before it, since the listing is where
    interrupted moves left it. Other ids keep their listed place; an id the
    listing no longer holds is never put back.

    R-3131. None goes behind a track whose key ``never`` has for it.
    """
    placed = list(ordered)
    held = set(placed)

    def behind(one: str, before: Sequence[str]) -> int:
        passed = never.get(one, ()) if never else ()
        for one in reversed(before):
            if one in held and alias(one) not in passed:
                return placed.index(one) + 1
        return 0

    holding = set(listed)
    for index, one in enumerate(target):
        if one in held or one not in holding:
            continue
        placed.insert(behind(one, target[:index]), one)
        held.add(one)
    for index, one in enumerate(listed):
        if one in held:
            continue
        placed.insert(behind(one, listed[:index]), one)
        held.add(one)
    return tuple(placed)



def _remembered_miss(reader: _Reader, content_id: str, isrc: str) -> Any:
    """The miss remembered for this row under this ISRC that a plan reuses, or None.

    A tie remembered before U208 is asked again, since ``any_agreeing`` matches it.
    """
    from cratekit.modules.outbound.service import AGREEING_RELEASES

    held = reader.misses.get(content_id)
    if held is not None and held.isrc == isrc and AGREEING_RELEASES not in held.reason:
        return held
    return None



def _order_of(remote_id: str) -> tuple[int, str]:
    """A provider identifier's place, numbers by value, as a tie's ``_lowest`` orders them."""
    return (len(remote_id), remote_id)



def _lower(one: str, other: str) -> bool:
    return _order_of(one) < _order_of(other)



def _ask(
    reader: _Reader, row: Any, *, isrc: str, title: str, album: str
) -> tuple[str, str, bool]:
    """The account track for one unlinked row, or why there is none, and whether a tie chose it.

    U198. A miss is remembered with its ISRC and reused without a request
    until the ISRC changes. An unreadable candidate says nothing of the row,
    so it is never remembered.

    A TIE TAKES ONE RELEASE (U208): asked with ``any_agreeing``, a row whose
    ISRC names several agreeing releases matches the hearted one, else the
    lowest numbered after the album narrowed them, linked like any match.
    """
    from cratekit.modules.outbound.service import AGREEING_RELEASES, UNREADABLE_CANDIDATE

    held = reader.misses.get(row.content_id)
    reused = _remembered_miss(reader, row.content_id, isrc)
    if reused is not None:
        return "", reused.reason, False
    remote = reader.remote
    remote_id = str(
        remote.match_track(
            identity=row.content_id,
            isrc=isrc,
            title=title,
            artist=row.artist,
            album=album,
            any_agreeing=True,
        )
        or ""
    )
    if remote_id:
        if held is not None:
            reader.matched.add(row.content_id)
        return remote_id, "", bool(remote.tie_broken(row.content_id))
    reason = remote.unmatched_reason(row.content_id) or NO_MATCH
    # Never remembered: an unreadable release may agree tomorrow.
    if UNREADABLE_CANDIDATE not in reason and AGREEING_RELEASES not in reason:
        from cratekit.modules.outbound import pairs

        reader.fresh[row.content_id] = pairs.Miss(isrc, reason)
    return "", reason, False



def _with_reason(named: Named, reason: str) -> Named:
    return Named(
        key=named.key,
        artist=named.artist,
        title=named.title,
        remote_id=named.remote_id,
        content_id=named.content_id,
        reason=reason,
    )



def _owned(
    reader: _Reader,
    account_id: str,
    tracks: Mapping[str, Mapping[str, Any]],
    lacking: Sequence[str],
    *,
    here: Callable[[], Mapping[str, tuple[str, ...]]] | None = None,
) -> dict[str, tuple[str, ...]]:
    """Each lacking account track's library rows: by ISRC, by an intake job, by its landing.

    This pair's own jobs and landings first, then every other pair's (U229).
    ``here`` is the pair's own rows by ISRC, a file's included, asked only for
    what the database names nowhere (U208): a second release of a tied row is
    that row, never a track to acquire.
    """
    if not lacking:
        return {}
    found: dict[str, tuple[str, ...]] = {}
    codes = {
        remote_id: match.isrc_token((tracks.get(remote_id) or {}).get("isrc"))
        for remote_id in lacking
    }
    by_isrc = reader.by_isrc
    for remote_id, code in codes.items():
        if code and by_isrc.get(code):
            found[remote_id] = by_isrc[code]
    rest = {remote_id for remote_id in lacking if remote_id not in found and codes.get(remote_id)}
    if rest and here is not None:
        own = here()
        for remote_id in rest:
            if own.get(codes[remote_id]):
                found[remote_id] = own[codes[remote_id]]
    rest = {remote_id for remote_id in lacking if remote_id not in found}
    if rest:
        for remote_id, content_id in _owned_by_jobs(
            reader, reader.jobs_for(account_id), rest
        ).items():
            found[remote_id] = (content_id,)
    rest = {remote_id for remote_id in lacking if remote_id not in found and codes.get(remote_id)}
    if rest:
        landed = _mirror_isrcs(reader, account_id)
        for remote_id in rest:
            if landed.get(codes[remote_id]):
                found[remote_id] = landed[codes[remote_id]]
    # U229. WHAT ANOTHER ACCOUNT PLAYLIST BROUGHT IN IS STILL THE LIBRARY'S,
    # asked only for what this pair's own left lacking.
    rest = {remote_id for remote_id in lacking if remote_id not in found}
    if rest:
        mine = {job.job_id for job in reader.jobs_for(account_id)}
        others = tuple(job for job in reader.pair_jobs if job.job_id not in mine)
        for remote_id, content_id in _owned_by_jobs(reader, others, rest, own=False).items():
            found[remote_id] = (content_id,)
    rest = {remote_id for remote_id in lacking if remote_id not in found and codes.get(remote_id)}
    if rest:
        landed = reader.landed_anywhere
        for remote_id in rest:
            if landed.get(codes[remote_id]):
                found[remote_id] = landed[codes[remote_id]]
    # U1090. A TRACK A PAIR'S JOB QUEUED IS THE ROW A LANDING MADE SINCE, by
    # its file's ISRC, whatever route landed it: a landing with no account
    # playlist recorded names no INBOX playlist, and the job's reports say
    # missing. Only the rows landed since the job was queued are read.
    rest = {
        remote_id
        for remote_id in lacking
        if remote_id not in found and codes.get(remote_id) and remote_id in reader.queued_at
    }
    for remote_id in sorted(rest):
        landed = reader.landed_since(reader.queued_at[remote_id])
        if landed.get(codes[remote_id]):
            found[remote_id] = landed[codes[remote_id]]
    # R-3304. A TRACK WHOSE LANDED FILE LOST ITS ROW is the standing landed row of
    # its code, or the row that holds the file again, so no second row is asked for.
    # No job need have queued it.
    for remote_id in lacking:
        again = _undone(reader, tracks.get(remote_id)) if remote_id not in found else None
        if again is not None:
            held = reader.landed_since(None).get(codes[remote_id]) or ((again.row,) if again.row else ())
            if held:
                found[remote_id] = held
    return found



def _undone(reader: _Reader, track: Mapping[str, Any] | None) -> Any:
    """The landed file carrying the track's ISRC whose own row is gone, or None (R-3304)."""
    code = match.isrc_token((track or {}).get("isrc"))
    return reader.landings_undone.get(code) if code else None



def held_for_choice(pair: Any, remote_id: str, dates: Mapping[str, str]) -> bool:
    """Whether an account track the library lacks waits for the author's choice (U221).

    Only a twin's pair holds: exactly its recorded tracks, or with none
    recorded, every track not dated after the mark. An undated track or an
    unreadable mark holds.
    """
    from cratekit.favorites import placeholders
    if pair is None or not getattr(pair, "twin", False):
        return False
    recorded = getattr(pair, "on_hold", None)
    if recorded is not None:
        return remote_id in recorded
    marked = placeholders.parse_hearted(getattr(pair, "marked", ""))
    added = placeholders.parse_hearted(dates.get(remote_id))
    if marked is None or added is None:
        return True
    return not added > marked



def _queued(reader: _Reader, account_id: str) -> frozenset[str]:
    """Every track an intake job this verb queued for the pair still holds or resolved."""
    return frozenset(
        remote_id
        for remote_id, held in reader.held_by_jobs.items()
        if any(source == account_id for source, _name in held)
    )



def _queued_elsewhere(reader: _Reader, target: Target, remote_id: str) -> str:
    """Why a track another pair's job or an earlier pair of this plan holds is awaited, or ``""``.

    R-1385. A track is downloaded once for the library, never queued twice.
    """
    for source, name in reader.held_by_jobs.get(remote_id, ()):
        if source != target.account_id:
            return f"queued for {name}"
    asked = reader.asked.get(remote_id)
    if asked is not None and asked[0] != target.key:
        return f"{QUEUED_HERE} {asked[1]}"
    return ""



#: U231. How far apart two readings must be to agree, since the provider serves
#: older orders for minutes after a change.
AGREE_AFTER = timedelta(minutes=5)
