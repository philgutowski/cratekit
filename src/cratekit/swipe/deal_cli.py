"""``crate swipe playlists`` and ``crate swipe deal``: what a phone may be dealt.

``playlists`` gives the library's playlist tree, each node with its id, name,
kind and live track count. ``deal`` gives a phone its next tracks by
:func:`cratekit.swipe.deck.order`, from the whole library or one playlist, and
records what it dealt beside the answers. Both read the database through
``rb_writer.read_only_copy`` and nothing else, and neither writes anything but
the swipe module's own store.

Layer: modules.
"""

from __future__ import annotations

import argparse
import secrets
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cratekit.cli.output import Envelope
from cratekit.core import config, rb_writer, tags
from cratekit.core.cause import CratekitError, refuse
from cratekit.swipe import deck, store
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
    parser.add_argument("--playlist", metavar="ID", default=None,
                        help="deal only from this playlist, by its id")
    parser.add_argument("--seed", type=int, default=None,
                        help="the shuffle's seed, for a deal that can be repeated")
    parser.set_defaults(_handler=deal)


def _kind(node: Any) -> str:
    kind = rb_writer.playlist_kind(node)
    if kind is None:
        return "unknown"
    return _KINDS.get(kind, "smart")


def _live_rows(db: Any) -> dict[str, Any]:
    """Every live collection row by id; a row marked removed is not one."""
    from cratekit.write import trees

    return {str(row.ID): row for row in db.get_content() if not trees.soft_delete_marker(row)}


def _members(db: Any, live: Iterable[str]) -> dict[str, set[str]]:
    """Each live playlist's live rows, by playlist id."""
    from cratekit.sync.removed import memberships

    held: dict[str, set[str]] = {}
    for content_id, places in memberships(db, live).items():
        for playlist_id, _name in places:
            held.setdefault(playlist_id, set()).add(content_id)
    return held


def _tree(db: Any) -> list[dict[str, Any]]:
    live = _live_rows(db)
    members = _members(db, live)
    nodes = [n for n in db.get_playlist() if not rb_writer.node_removed(n)]
    shown: dict[str, dict[str, Any]] = {}
    for node in nodes:
        kind = _kind(node)
        shown[str(node.ID)] = {
            "id": str(node.ID), "name": str(getattr(node, "Name", "") or ""), "kind": kind,
            "tracks": len(members.get(str(node.ID), ())) if kind == "playlist" else None,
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


def tree(cfg: config.Config) -> list[dict[str, Any]]:
    """The playlist tree, read from a read only copy of the database."""
    with rb_writer.read_only_copy(rb_writer.live_db_path(cfg), cfg=cfg) as db:
        return _tree(db)


def playlists(ctx: Any) -> Envelope:
    """The playlist tree, read from a read only copy of the database."""
    return ctx.envelope(data={"queue": QUEUE, "items": tree(config.load()), "unresolved": 0})


def _scope(db: Any, live: Mapping[str, Any], playlist: str | None) -> set[str]:
    """The rows a deal draws from: every live row, or one playlist's."""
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


def _pink(db: Any) -> frozenset[str]:
    """The favourite rows, read as Pink; a library with no Pink colour has none."""
    from cratekit.favorites import colour

    try:
        return frozenset(colour.pink_content_ids(db))
    except CratekitError:
        return frozenset()


def _model_vocals(cfg: config.Config, location: str, cut: float | None) -> str | None:
    """The model's answer from the file's level against the with-vox cut, or None."""
    if cut is None or not location:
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
        level = tags.read_vox_from_file(Path(resolved.path))
    except (locations.LocationDecodeError, OSError):
        return None
    if level is None:
        return None
    return "yes" if level >= cut else "no"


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
    released: Sequence[str] = (),
) -> tuple[list[dict[str, Any]], int]:
    """The next tracks for one phone, recorded as dealt to it, and how many more
    could be dealt. ``keep``, when given, is the test a row must pass to be dealt
    at all: the service deals only rows with a clip (U993). ``released`` names
    the rows the phone let go unanswered when its source changed (U1027)."""
    seed = seed if seed is not None else secrets.randbits(32)
    with rb_writer.read_only_copy(rb_writer.live_db_path(cfg), cfg=cfg) as db:
        live = _live_rows(db)
        scope = _scope(db, live, playlist)
        if keep is not None:
            scope = {content_id for content_id in scope if keep(content_id)}
        pink = _pink(db)
        facts = {
            cid: {
                "artist": str(getattr(row, "ArtistName", "") or ""),
                "title": str(getattr(row, "Title", "") or ""),
                "genre": str(getattr(row, "GenreName", "") or ""),
                "location": str(getattr(row, "FolderPath", "") or ""),
            }
            for cid, row in live.items() if cid in scope
        }
    now = datetime.now(timezone.utc)
    with store.open_store(cfg) as held:
        chosen, left, standing = store.deal(
            held, phone=phone, rows=facts, now=now, waits=waits(cfg),
            count=count, seed=seed, released=released)
    cut = _cut(cfg)
    items = []
    for content_id in chosen:
        fact = facts[content_id]
        hand = standing.get(content_id)
        items.append({
            "content_id": content_id, **fact,
            "vocals": _model_vocals(cfg, fact["location"], cut),
            "hand_vocals": hand.vocals.answer.value if hand and hand.vocals else None,
            "favorite": content_id in pink,
        })
    return items, left


def deal(ctx: Any) -> Envelope:
    """The next tracks for one phone, recorded as dealt to it."""
    items, left = deal_items(config.load(), ctx.args.phone, count=ctx.args.count,
                             playlist=ctx.args.playlist, seed=ctx.args.seed)
    return ctx.envelope(data={"queue": QUEUE, "items": items, "unresolved": left})
