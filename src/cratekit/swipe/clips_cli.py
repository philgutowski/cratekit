"""``crate swipe clips``: a clip and a cover for every track asked for (U988).

``--playlist ID`` cuts the rows of one playlist, ``--all`` every live row, and
``status`` reads what the cache holds. ``--prune`` removes the clips of rows
no longer in the library. The only other removal is a row whose file changed
and then failed to cut, which loses the clip of the file that was there before.

The order is the guarantee that nothing is made with the DJ volume away: the
volume's identity is asserted first, through the gate every destructive
session passes, then ffmpeg is found, then the database is read on a read only
copy, and only then is the cache folder made. ``status`` reads the cache alone
and needs neither the volume nor ffmpeg.

The cache is installation state (``swipe_clips`` in ``core.state_files``),
never on the DJ volume and never in the library's own state folder.

Layer: modules.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from cratekit.cli.output import Envelope, load_config
from cratekit.core import binaries, config, locations, rb_writer
from cratekit.core.cause import refuse
from cratekit.swipe import clips

_ORIGIN = ("swipe", "clips")

#: The one word the positional takes.
STATUS = "status"

def build(parser, entry) -> None:
    """Declare the surface. ``entry`` is untyped so this layer does not name it."""
    del entry
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument(
        "action", nargs="?", choices=(STATUS,), default=None,
        help="status: count the clips and covers the cache holds, and their sizes; "
        "nothing is cut",
    )
    scope.add_argument(
        "--playlist", default=None, metavar="ID",
        help="cut a clip for every row of the playlist with this identifier",
    )
    scope.add_argument(
        "--all", action="store_true",
        help="cut a clip for every live row of the library",
    )
    parser.add_argument(
        "--prune", action="store_true",
        help="remove the clips and covers of rows no longer in the library; "
        "without it no clip of such a row is removed",
    )
    parser.set_defaults(_handler=swipe_clips)


def _ffmpeg() -> str:
    """The encoder's path, or ``encoder-missing`` carrying the remedy doctor gives
    for it: install it, or fix an override that names nothing."""
    try:
        return binaries.resolve(clips.ENCODER)
    except binaries.BinaryNotFound as exc:
        raise refuse(
            "encoder-missing",
            f"{exc} Clips are decoded and encoded by it, so nothing was cut",
            remedy=exc.remedy,
            origin=_ORIGIN,
            detail={"binary": clips.ENCODER},
        ) from exc


def _live_rows(db: Any) -> list[tuple[str, str]]:
    """(row, recorded path) of every live row, by identifier."""
    from sqlalchemy import text

    found = db.session.execute(
        text(
            f"SELECT c.ID, c.FolderPath FROM {rb_writer.CONTENT_TABLE} c "
            f"WHERE COALESCE(c.{rb_writer.SOFT_DELETE_COLUMN}, 0) = 0 ORDER BY c.ID"
        )
    ).fetchall()
    return [(str(row), str(path or "")) for row, path in found]


def _playlist_rows(db: Any, playlist: str) -> list[tuple[str, str]]:
    """(row, recorded path) of one live playlist's live rows, in its order, each once."""
    from sqlalchemy import text

    found = db.session.execute(
        text(
            f"SELECT c.ID, c.FolderPath FROM {rb_writer.MEMBERSHIP_TABLE} s "
            f"JOIN {rb_writer.CONTENT_TABLE} c ON c.ID = s.ContentID "
            f"JOIN {rb_writer.PLAYLIST_TABLE} p ON p.ID = s.PlaylistID "
            f"WHERE s.PlaylistID = :id "
            f"AND COALESCE(s.{rb_writer.SOFT_DELETE_COLUMN}, 0) = 0 "
            f"AND COALESCE(p.{rb_writer.SOFT_DELETE_COLUMN}, 0) = 0 "
            f"AND COALESCE(c.{rb_writer.SOFT_DELETE_COLUMN}, 0) = 0 "
            f"ORDER BY s.TrackNo, s.ID"
        ),
        {"id": playlist},
    ).fetchall()
    rows = [(str(row), str(path or "")) for row, path in found]
    return list(dict.fromkeys(rows))


#: What rekordbox's ``Attribute`` says a node is, for the warning that names
#: why a playlist identifier gave no rows: only a plain playlist holds members.
_PLAIN_PLAYLIST = 0
_NODE_KINDS = {1: "a folder", 4: "a smart playlist"}


def _playlist_kind(db: Any, playlist: str) -> str | None:
    """None for a live plain playlist; else what the identifier names instead."""
    from sqlalchemy import text

    found = db.session.execute(
        text(
            f"SELECT p.Attribute FROM {rb_writer.PLAYLIST_TABLE} p WHERE p.ID = :id "
            f"AND COALESCE(p.{rb_writer.SOFT_DELETE_COLUMN}, 0) = 0"
        ),
        {"id": playlist},
    ).fetchone()
    if found is None:
        return "nothing live"
    attribute = int(found[0] or 0)
    if attribute == _PLAIN_PLAYLIST:
        return None
    return _NODE_KINDS.get(attribute, f"a node of kind {attribute}")


def _local(recorded: str, cfg: config.Config, rules: list[locations.PrefixRule]) -> Path | None:
    """The row's file on this machine, or None when its recorded path resolves to none."""
    if not recorded:
        return None
    try:
        decoded = locations.location_to_path(recorded)
    except locations.LocationDecodeError:
        return None
    resolved = locations.resolve_recorded_path(decoded, root=cfg.library.root, prefix_map=rules)
    return Path(resolved.path) if resolved.path else None


def read_rows(
    cfg: config.Config, playlist: str | None
) -> tuple[list[clips.Source], set[str], str | None]:
    """The rows asked for with their files, every live row, and, for a playlist
    identifier that names no plain live playlist, what it names instead."""
    rules = list(locations.prefix_rules(cfg.resolved_prefix_map()))
    kind = None
    with rb_writer.read_only_copy(rb_writer.live_db_path(cfg), cfg=cfg) as db:
        live = _live_rows(db)
        if playlist is not None:
            kind = _playlist_kind(db, playlist)
            asked = _playlist_rows(db, playlist)
        else:
            asked = live
    sources = [clips.Source(row, _local(recorded, cfg, rules)) for row, recorded in asked]
    return sources, {row for row, _ in live}, kind


def _check(row: str, status: str, detail: str) -> dict[str, Any]:
    """One row's line, the doctor's shape."""
    return {"key": f"clip.{row}", "title": f"row {row}", "status": status, "detail": detail,
            "remedy": None}


def checks_of(report: clips.Report) -> list[dict[str, Any]]:
    """A line for every row that needs a look: failed, missing, or with no cover."""
    lines = [_check(row, "fail", f"not cut: {why}") for row, why in report.failed]
    lines += [_check(row, "warn", "its file is not on this machine; not cut")
              for row in report.missing]
    lines += [_check(row, "warn", "the file holds no cover; the clip has none")
              for row in report.no_cover]
    return lines


def _status_envelope(ctx, folder: Path, pruned: list[str] | None) -> Envelope:
    summary: dict[str, Any] = {f"held_{key}": value for key, value in clips.status(folder).items()}
    if pruned is not None:
        summary["pruned"] = len(pruned)
    return ctx.envelope(data={"checks": [], "summary": summary})


def swipe_clips(ctx) -> Envelope:
    """Cut the clips asked for, prune when told to, or report what the cache holds."""
    args = ctx.args
    cfg = load_config(_ORIGIN)
    folder = clips.cache_dir(cfg.library.root, cfg.library.volume_id)
    if args.action == STATUS and not args.prune:
        return _status_envelope(ctx, folder, None)
    from cratekit.core import session

    # THE VOLUME FIRST: nothing is read, found or made with it away.
    session.assert_volume_identity(cfg)
    ffmpeg = _ffmpeg() if args.action != STATUS else ""
    playlist = str(args.playlist).strip() if args.playlist is not None else None
    sources, live, kind = read_rows(cfg, playlist)
    pruned = clips.prune(folder, live) if args.prune and folder.is_dir() else []
    if args.action == STATUS:
        return _status_envelope(ctx, folder, pruned)
    report = clips.cut_all(sources, folder, ffmpeg=ffmpeg, say=ctx.progress)
    summary: dict[str, Any] = {
        "asked": len(sources),
        "cut": len(report.cut),
        "current": len(report.current),
        "no_cover": len(report.no_cover),
        "missing": len(report.missing),
        "failed": len(report.failed),
    }
    # THE CACHE'S COUNTS UNDER THEIR OWN KEYS, so none overwrites the run's
    # (``status`` names ``no_cover`` too).
    summary.update({f"held_{key}": value for key, value in clips.status(folder).items()})
    if args.prune:
        summary["pruned"] = len(pruned)
    warnings = []
    if playlist is not None and not sources:
        named = "a plain playlist holding no live row" if kind is None else kind
        warnings.append({
            "code": "playlist-empty",
            "message": f"the identifier {playlist} names {named}, so nothing was cut; "
            f"only a plain playlist's rows can be clipped",
        })
    return ctx.envelope(data={"checks": checks_of(report), "summary": summary}, warnings=warnings)


__all__ = ["STATUS", "build", "checks_of", "read_rows", "swipe_clips"]
