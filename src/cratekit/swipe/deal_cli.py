"""``crate swipe playlists`` and ``crate swipe deal``: what a phone may be dealt.

``playlists`` gives the library's playlist tree, each node with its id, name,
kind and live track count. ``deal`` gives a phone its next tracks by
:func:`cratekit.swipe.deck.order`, from the whole library, one playlist or New
downloads, the tracks added in the last ``swipe.new_days`` days (U1068), and
records what it dealt beside the answers. Each dealt track carries the
vocals answer and the energy band (U1023) the library files it under, read by
:mod:`cratekit.swipe.placed` (R-3329) and else as its file says, beside the
answers a person set, and
the day it was added to the library, which ``--order`` may deal by (U1046), and
whether it is a favourite now, Pink, Blue or Purple or in All Favorites (U1063, U1066). Both read the database through
``rb_writer.read_only_copy`` and nothing else, and neither writes anything but
the swipe module's own store.

Layer: modules.
"""

from __future__ import annotations

import argparse
import secrets
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from cratekit.cli.output import Envelope
from cratekit.core import active_taxonomy, config, rb_writer, routing, tags, taxonomy
from cratekit.core.cause import CratekitError, refuse
from cratekit.organize import mirror_edits
from cratekit.swipe import answers, deck, placed, store
from cratekit.swipe.cli import QUEUE

_ORIGIN = ("swipe", "deal")

#: How many tracks a deal gives when the phone names no count.
DEFAULT_COUNT = 20

#: A playlist row's kind, by ``rb_writer.playlist_kind``.
_KINDS = {0: "playlist", 1: "folder"}


def _positive(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a whole number") from None
    if value < 1:
        raise argparse.ArgumentTypeError(f"{value} is not a positive whole number")
    return value


def _phone(text: str) -> str:
    phone = text.strip()
    if not phone:
        raise argparse.ArgumentTypeError("a deal names the phone asking")
    return phone


def build_playlists(parser: argparse.ArgumentParser, entry: Any) -> None:
    """Declare ``swipe playlists``."""
    parser.set_defaults(_handler=playlists)


def build_deal(parser: argparse.ArgumentParser, entry: Any) -> None:
    """Declare ``swipe deal``."""
    parser.add_argument("phone", metavar="PHONE", type=_phone, help="the paired phone asking")
    parser.add_argument("--count", type=_positive, default=DEFAULT_COUNT,
                        help=f"how many tracks to deal (default {DEFAULT_COUNT})")
    where = parser.add_mutually_exclusive_group()
    where.add_argument("--playlist", metavar="ID", default=None,
                       help="deal only from this playlist, by its id")
    parser.add_argument("--seed", type=int, default=None,
                        help="the shuffle's seed, for a deal that can be repeated")
    parser.add_argument("--order", choices=deck.ORDERS, default=None,
                        help="shuffle (the default), or newest or oldest added first; "
                             "newest for --source new")
    where.add_argument("--source", choices=deck.SOURCES, default=None,
                       help="new: only tracks added in the last swipe.new_days days (U1068)")
    parser.set_defaults(_handler=deal)


def _kind(node: Any) -> str:
    kind = rb_writer.playlist_kind(node)
    if kind is None:
        return "unknown"
    return _KINDS.get(kind, "smart")


def _live_rows(db: Any) -> dict[str, Any]:
    """Every live collection row by id, with what a deal reads of it, in one joined
    statement (U1229); a row marked removed is not one.

    The mapped columns are asked for, never raw text, so the creation time comes
    back as the time ``day_added`` reads a day off. A name is the linked row's
    whether or not that row is marked removed, as the binding's own properties read it.
    The row's columns are all asked for, so which rows are live is read by
    ``trees.soft_delete_marker`` alone and this names no marker of its own.
    """
    from pyrekordbox.db6 import tables

    from cratekit.write import trees

    row = tables.DjmdContent
    found = (
        db.query(*row.__table__.columns, tables.DjmdArtist.Name.label("ArtistName"),
                 tables.DjmdGenre.Name.label("GenreName"))
        .outerjoin(tables.DjmdArtist, tables.DjmdArtist.ID == row.ArtistID)
        .outerjoin(tables.DjmdGenre, tables.DjmdGenre.ID == row.GenreID)
    )
    return {str(one.ID): one for one in found if not trees.soft_delete_marker(one)}


def _members(db: Any, live: Iterable[str]) -> dict[str, set[str]]:
    """Each live playlist's live rows, by playlist id."""
    from cratekit.sync.removed import memberships

    held: dict[str, set[str]] = {}
    for content_id, places in memberships(db, live).items():
        for playlist_id, _name in places:
            held.setdefault(playlist_id, set()).add(content_id)
    return held


def _tree(db: Any, *, members: bool = False) -> list[dict[str, Any]]:
    """The playlist tree; with ``members``, each plain playlist also names its live
    rows, so a phone can tell which of the tracks it holds each playlist has (U1045)."""
    live = _live_rows(db)
    members_of = _members(db, live)
    nodes = [n for n in db.get_playlist() if not rb_writer.node_removed(n)]
    shown: dict[str, dict[str, Any]] = {}
    for node in nodes:
        kind = _kind(node)
        shown[str(node.ID)] = {
            "id": str(node.ID), "name": str(getattr(node, "Name", "") or ""), "kind": kind,
            "tracks": len(members_of.get(str(node.ID), ())) if kind == "playlist" else None,
            **({"members": sorted(members_of.get(str(node.ID), ()))}
               if members and kind == "playlist" else {}),
            "children": [], "_seq": int(getattr(node, "Seq", 0) or 0),
            "_parent": str(getattr(node, "ParentID", "") or ""),
        }
    roots: list[dict[str, Any]] = []
    for item in sorted(shown.values(), key=lambda one: (one["_seq"], one["id"])):
        parent = shown.get(item.pop("_parent"))
        (parent["children"] if parent is not None else roots).append(item)
    for item in shown.values():
        item.pop("_seq", None)
    return roots


def tree(cfg: config.Config, *, members: bool = False) -> list[dict[str, Any]]:
    """The playlist tree, read from a read only copy of the database."""
    with rb_writer.read_only_copy(rb_writer.live_db_path(cfg), cfg=cfg) as db:
        return _tree(db, members=members)


def playlists(ctx: Any) -> Envelope:
    """The playlist tree, read from a read only copy of the database."""
    return ctx.envelope(data={"queue": QUEUE, "items": tree(config.load()), "unresolved": 0})


def _scope(db: Any, live: Mapping[str, Any], playlist: str | None,
           since: str | None = None) -> set[str]:
    """The rows a deal draws from: every live row, one playlist's, or with ``since``
    every live row added on or after that day, New downloads (U1068)."""
    if since is not None:
        from cratekit.write.collection_export import day_added

        return {cid for cid, row in live.items() if deck.is_new(day_added(row), since)}
    if playlist is None:
        return set(live)
    wanted = playlist.strip()
    found = [n for n in db.get_playlist()
             if str(n.ID) == wanted and not rb_writer.node_removed(n)]
    if not found or _kind(found[0]) != "playlist":
        what = "no live playlist" if not found else f"a node of kind {_kind(found[0])}, not a playlist"
        raise refuse(
            "swipe-playlist-unknown",
            f"the id {wanted!r} names {what}, so there is nothing to deal from it",
            steps=("pick an id `crate swipe playlists` lists as a playlist",),
            origin=_ORIGIN, detail={"playlist": wanted},
        )
    return _members(db, live).get(wanted, set())


def new_since(cfg: config.Config, today: date | None = None) -> str:
    """The first day New downloads holds, by the Mac's own date (U1068)."""
    return deck.window_start(today or date.today(), cfg.swipe.new_days)


def new_downloads(cfg: config.Config, today: date | None = None,
                  keep: Callable[[str], bool] | None = None) -> dict[str, Any]:
    """New downloads as the source sheet shows it (U1068): its window in days, its
    first day, and how many live rows in it have no standing swipe from any phone.
    ``keep`` is the deal's own test, so the service counts only rows with a clip."""
    from cratekit.write.collection_export import day_added

    since = new_since(cfg, today)
    with rb_writer.read_only_copy(rb_writer.live_db_path(cfg), cfg=cfg) as db:
        rows = {cid for cid, row in _live_rows(db).items()
                if deck.is_new(day_added(row), since) and (keep is None or keep(cid))}
    with store.open_store(cfg) as held:
        standing = answers.latest(store.history(held))
    count = sum(1 for cid in rows if cid not in standing or standing[cid].swipe is None)
    return {"days": cfg.swipe.new_days, "since": since, "count": count}


def favourites(db: Any, declared: taxonomy.Taxonomy | None,
               live: Mapping[str, Any] | None = None) -> frozenset[str]:
    """The rows that are favourites now, as ``sync favorites`` reads one (U1063): Pink,
    Blue or Purple (U1066), or a live member of All Favorites, the home the favourites placement fills.

    A colour or a home that cannot be read names no favourite, so the phone shows
    its usual button; a deal is never refused over it. ``live`` is the rows
    :func:`_live_rows` already read, when the caller has them.
    """
    from cratekit.favorites import colour, placement

    rows: set[str] = set()
    try:
        ids = frozenset(colour.favourite_colour_ids(db).values())
        rows.update(cid for cid, row in (_live_rows(db) if live is None else live).items()
                    if str(getattr(row, colour.COLUMN) or "") in ids)
    except CratekitError:
        pass
    if declared is None:
        return frozenset(rows)
    try:
        home = placement.resolve_home(db, placement.source_name(declared))
    except CratekitError:
        return frozenset(rows)
    return frozenset(rows | placement.members(db, home.source_id))


def _track_file(cfg: config.Config, location: str) -> Path | None:
    """The track's file, or None when its location will not decode or names no file."""
    if not location:
        return None
    from cratekit.core import locations
    from cratekit.write import trees

    # The deal is already recorded, so a location that will not decode or a file
    # that cannot be looked at answers no reading rather than failing the reply.
    try:
        _decoded, resolved = trees.located(
            location, root=cfg.library.root, prefix_map=trees.prefix_rules(cfg))
        if resolved.path is None or not Path(resolved.path).is_file():
            return None
    except (locations.LocationDecodeError, OSError):
        return None
    return Path(resolved.path)


def _model_vocals(path: Path | None, cut: float | None) -> str | None:
    """The scored answer from the file's level against its detector's with-vox cut, or None."""
    from cratekit.write import metadata_cli

    if cut is None or path is None:
        return None
    try:
        level, detector = metadata_cli.read_vocal_level(path)
    except OSError:
        return None
    if level is None:
        return None
    return "yes" if metadata_cli.clears_vocal_cut(level, detector, cut) else "no"


def energy_of(
    declared: taxonomy.Taxonomy | None, genre: str, level: int | None
) -> tuple[str | None, bool | None]:
    """The track's energy band as the phone names it, and whether its bucket splits by energy.

    The bucket the row's genre resolves to splits when it routes by energy, not by
    source genre, and the taxonomy and the bucket both enable energy: the tiers of
    :func:`routing.energy_sub`, read off the declaration. Low, Med and High name a
    three way split only, so a taxonomy with another count of bands splits nothing
    here. The band is the place of the sub ``energy_sub`` gives among the bands, so
    a band with the id ``med`` reads ``medium``; no reading gives no band on a
    bucket that splits. With no taxonomy to read the split is None, unknown, and
    the phone leaves the buttons live rather than say a genre is not split.
    """
    if declared is None:
        return None, None
    if len(declared.energy.bands) != len(answers.BAND_VALUES):
        return None, False
    bucket_id = routing.resolve_bucket(declared, genre).bucket_id
    bucket = declared.bucket(bucket_id)
    if bucket.sub_by_source is not None or not (declared.energy.enabled and bucket.energy.enabled):
        return None, False
    if level is None:
        return None, True
    sub = routing.energy_sub(declared, bucket_id, level, source_genre=genre)
    bands = [band.id for band in declared.energy.bands]
    if sub is None or sub.id not in bands:
        return None, True
    return answers.BAND_VALUES[bands.index(sub.id)], True


def bands_of(declared: taxonomy.Taxonomy, genre: str) -> tuple[str, dict[str, str]]:
    """The genre folder of a genre :func:`energy_of` says splits, and each of its band
    playlists by name with the phone's word for it, the Peak playlist's among them (R-3329).
    A name two places share names neither, as one name two bands were given would."""
    bucket_id = routing.resolve_bucket(declared, genre).bucket_id
    places = mirror_edits.band_places(declared, bucket_id)
    words = dict(zip((band.id for band in declared.energy.bands), answers.BAND_VALUES, strict=True))
    if declared.energy.peak is not None:
        words[declared.energy.peak.id] = answers.PEAK
    names = list(places.values())
    return declared.bucket(bucket_id).display, {
        name: words[one] for one, name in places.items() if one in words and names.count(name) == 1
    }


def hand_energy(
    standing: answers.Recorded | None, *, peaked: bool, held: str | None = None,
    marked: str | None = None,
) -> str | None:
    """The energy band the phone shows chosen by hand (U1023), with Peak (U1126).

    An answer still waiting is shown as sent. ``held`` is the band playlist that
    holds the track and ``marked`` the band of a file whose level carries the hand
    mark (R-3329): where one holds it, that band is by hand when the mark or the
    settled answer names it, and Peak always, since only a person files a track
    there; a mark or an answer it contradicts says nothing.

    With no band playlist to go by, a file that carries the Peak mark is shown
    ``peak``, however the mark was set, then the marked level's band; a Peak answer
    whose mark is gone shows nothing, and any other answer shows as before.
    """
    if standing is not None and standing.state is answers.State.WAITING:
        return standing.answer.value
    settled = None if standing is None else standing.answer.value
    if held is not None:
        return held if held in (answers.PEAK, marked, settled) else None
    if peaked:
        return answers.PEAK
    return marked or (None if settled == answers.PEAK else settled)


def _cut(cfg: config.Config) -> float | None:
    from cratekit.write.metadata_cli import vocal_cut

    try:
        return vocal_cut(cfg)
    except CratekitError:
        return None


def waits(cfg: config.Config) -> deck.Waits:
    """The waits the settings name."""
    held = cfg.swipe
    return deck.Waits(skip=held.skip_days, like=held.like_days,
                      favorite=held.favorite_days, dislike_kept=held.dislike_kept_days,
                      unanswered=held.unanswered_days)


def deal_items(
    cfg: config.Config, phone: str, *, count: int, playlist: str | None,
    seed: int | None, keep: Callable[[str], bool] | None = None,
    released: Sequence[str] = (), order: str | None = None,
    source: str | None = None, today: date | None = None,
    present: Callable[[str], bool] | None = None,
) -> tuple[list[dict[str, Any]], int]:
    """The next tracks for one phone, recorded as dealt to it, and how many more
    could be dealt. ``keep``, when given, is the test a row must pass to be dealt
    at all: the service deals only rows with a clip (U993). ``present``, when
    given, is asked of a row only as it is about to be dealt, by :func:`store.deal`:
    the service looks for the clip's file there and nowhere else (U1229). ``released`` names
    the rows the phone let go unanswered (U1027, U1045).
    ``order`` deals by :func:`deck.order`'s shuffle or by the day added (U1046),
    and each item carries that day as ``added``, or None when the row has none.
    ``source`` :data:`deck.NEW` deals New downloads (U1068), with no playlist, newest
    first unless ``order`` names another; with no ``order`` any other deal shuffles."""
    from cratekit.write.collection_export import day_added

    # The verb's parser and the service's route refuse both before this.
    if source is not None and (source not in deck.SOURCES or playlist is not None):
        raise ValueError(f"a deal names a source of {deck.SOURCES} or a playlist, not {source!r} and {playlist!r}")
    if order is None:
        order = deck.NEWEST if source == deck.NEW else deck.SHUFFLE
    since = new_since(cfg, today) if source == deck.NEW else None

    seed = seed if seed is not None else secrets.randbits(32)
    # A deal is never refused over the taxonomy: an unreadable one, which doctor
    # names, deals the energy split unknown and reads favourites by colour alone.
    declared: taxonomy.Taxonomy | None = None
    try:
        declared = active_taxonomy.load(cfg)
    except CratekitError:
        declared = None
    with rb_writer.read_only_copy(rb_writer.live_db_path(cfg), cfg=cfg) as db:
        live = _live_rows(db)
        scope = _scope(db, live, playlist, since)
        if keep is not None:
            scope = {content_id for content_id in scope if keep(content_id)}
        favoured = favourites(db, declared, live)
        facts = {
            cid: {
                "artist": str(getattr(row, "ArtistName", "") or ""),
                "title": str(getattr(row, "Title", "") or ""),
                "genre": str(getattr(row, "GenreName", "") or ""),
                "location": str(getattr(row, "FolderPath", "") or ""),
                "added": day_added(row) or None,
            }
            for cid, row in live.items() if cid in scope
        }
        now = datetime.now(timezone.utc)
        with store.open_store(cfg) as held:
            chosen, left, standing = store.deal(
                held, phone=phone, rows=facts, now=now, waits=waits(cfg),
                count=count, seed=seed, released=released, sort=order, present=present,
                added={cid: fact["added"] for cid, fact in facts.items() if fact["added"]})
        # The copy is still open, so only the tracks dealt are looked up (R-3329).
        library = placed.read(cfg, db, declared, chosen)
    cut = _cut(cfg)
    items = []
    for content_id in chosen:
        fact = facts[content_id]
        hand = standing.get(content_id)
        path = _track_file(cfg, fact["location"])
        band, split = energy_of(
            declared, fact["genre"], tags.read_energy_from_file(path) if path else None)
        filed = library.band(content_id, *bands_of(declared, fact["genre"])) if declared and split else None
        marked = band if path and band and tags.read_tag(path, "energyhand") else None
        # The Peak mark is read wherever the buttons are live (U1126), the split
        # unknown included, so a marked track never reads as unmarked there.
        peaked = bool(tags.read_tag(path, "peakhand")) if path and split is not False else False
        items.append({
            "content_id": content_id, **fact,
            "vocals": library.vocals(content_id, _model_vocals(path, cut)),
            "hand_vocals": library.hand_vocals(content_id, hand.vocals if hand else None),
            # Peak is said by hand alone, so its track keeps the band of its level here.
            "energy_band": band if filed in (None, answers.PEAK) else filed,
            "energy_split": split,
            "hand_energy": hand_energy(
                hand.energy if hand else None, peaked=peaked, held=filed, marked=marked),
            "favorite": content_id in favoured,
        })
    return items, left


def deal(ctx: Any) -> Envelope:
    """The next tracks for one phone, recorded as dealt to it."""
    items, left = deal_items(config.load(), ctx.args.phone, count=ctx.args.count,
                             playlist=ctx.args.playlist, seed=ctx.args.seed,
                             order=ctx.args.order, source=ctx.args.source)
    return ctx.envelope(data={"queue": QUEUE, "items": items, "unresolved": left})
