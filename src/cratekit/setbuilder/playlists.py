"""``crate setbuild --from-playlist``: a set ordered from named playlists (U1143).

The pool is the tracks of the playlists named and nothing else, a track
already on the playlist being continued left out. The order continues from
that playlist's last track and runs to ``--minutes`` of music within
``--margin``, by :func:`cratekit.setbuilder.order.order`. A session chooses
the playlists and the command only orders them, decided by Phillip's standing
rule on the card's first question; so nothing is read from the audio.

The database is read on a disposable copy and nothing of the library's is
written, nor anything on the account or in a tag. Key, tempo and length come
from the collection, READ ONLY; NOTHING HERE WRITES A TEMPO, A BPM OR A GRID.
The vocal level comes from each file's own tags, its recorded path mapped
through the configured prefix map, and a level with no detector recorded is
said to be unproven, never read as no vocal. An order that falls short says
whether the whole pool holds too little music or the order stopped where no
track left fit, and a broken key step says whether the pool or the vocal rule
broke it. The one file written is the row
id file ``--rows-out`` names, one id per line for ``crate playlist add
--rows``, and an existing file is refused rather than replaced.

Layer: modules.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from cratekit.cli.output import Envelope, digest_of
from cratekit.core import config, rb_writer
from cratekit.core.cause import Outcome, refuse
from cratekit.modules.tools import setbuilder
from cratekit.setbuilder import order
from cratekit.write import playlist_add, trees

#: The minutes either side of the target the music may land in, by default.
DEFAULT_MARGIN = 5

#: The tempo shape by default: level at the opening tempo.
DEFAULT_SHAPE = "level"

_ORIGIN = ("setbuilder", "playlists")

#: The flags of the other forms of setbuild, which this one does not read, by the
#: name each is parsed under and the flag a person types.
OTHER_FLAGS = {
    "anchor": "a track path", "named": "--named", "unowned": "--unowned", "key": "--key",
    "tempo": "--bpm", "count": "--count", "role": "--role", "from_sets": "--from-sets",
}

#: The flags only this form reads, which mean nothing without ``--from-playlist``.
OWN_FLAGS = {
    "continue_from": "--continue", "minutes": "--minutes", "margin": "--margin",
    "shape": "--shape", "rows_out": "--rows-out",
}

#: Why a track of a named playlist is not in the pool, each said with its count.
LEFT_OUT = {
    "continued": "already on the playlist being continued",
    "removed": "removed from the collection",
    "unknown": "not in the collection",
    "no_key": "carrying no Camelot key",
    "no_tempo": "carrying no tempo",
    "no_length": "carrying no length",
}

#: The playlist kinds a pool may not be read from, by the recorded kind.
_KINDS = {1: "a folder"}


def _refuse(reason: str, message: str, *steps: str, detail: dict | None = None) -> Exception:
    return refuse(reason, message, steps=steps, origin=_ORIGIN, detail=detail)


def positive_minutes(text: str) -> int:
    """Parse ``--minutes``, refusing zero and negatives AT THE PARSER."""
    value = int(text)
    if value < 1:
        raise ValueError(f"{text!r} is not a positive number of minutes")
    return value


def margin_minutes(text: str) -> int:
    """Parse ``--margin``, refusing negatives AT THE PARSER; zero asks for the length exactly."""
    value = int(text)
    if value < 0:
        raise ValueError(f"{text!r} is not a margin of zero minutes or more")
    return value


def asked(args) -> bool:
    """Whether this form was asked for."""
    return bool(getattr(args, "from_playlist", None))


def refuse_flags(args) -> None:
    """Refuse a flag of another form beside this one, or one of this form's without it."""
    if asked(args):
        unused = [
            flag for name, flag in OTHER_FLAGS.items()
            if getattr(args, name, None) not in (None, False)
        ]
        if unused:
            raise _refuse(
                "setbuild-playlists-flag-unused",
                "--from-playlist orders the tracks of the playlists named and builds around "
                "no anchor, so " + ", ".join(unused) + " would be ignored",
                "drop " + ", ".join(unused),
                detail={"unused": unused},
            )
        if getattr(args, "minutes", None) is None:
            raise _refuse(
                "setbuild-playlists-minutes-missing",
                "--from-playlist needs the minutes of music the set should run to",
                "pass --minutes, for example --minutes 120",
            )
        return
    lone = [flag for name, flag in OWN_FLAGS.items() if getattr(args, name, None) is not None]
    if lone:
        raise _refuse(
            "setbuild-playlists-flag-unused",
            ", ".join(lone) + " shape a set ordered from named playlists, and no playlist "
            "was named, so they would be ignored",
            "name the playlists to draw from with --from-playlist",
            "or drop " + ", ".join(lone),
            detail={"unused": lone},
        )


def rows_target(text: str | None) -> Path | None:
    """The row id file to write, refused BEFORE the database is read if it exists."""
    if text is None:
        return None
    target = Path(text).expanduser()
    if target.exists() or target.is_symlink():
        raise _refuse(
            "setbuild-rows-file-exists",
            f"{target} already exists, and setbuild never replaces a file",
            "name a file that does not exist yet with --rows-out",
            detail={"rows_out": str(target)},
        )
    if not target.parent.is_dir():
        raise _refuse(
            "setbuild-rows-file-exists",
            f"the folder {target.parent} does not exist, so the row id file cannot be written there",
            "name a file in a folder that exists with --rows-out",
            detail={"rows_out": str(target)},
        )
    return target


# Reading the library, on a copy


@dataclass(frozen=True, slots=True)
class Row:
    """One content row as the collection holds it, read only."""

    row: str
    title: str
    artist: str
    key: str
    tempo: float | None
    seconds: int | None
    recorded: str


@dataclass(slots=True)
class Read:
    """What the copy held: each pool playlist, the one continued, and the rows they reach."""

    pools: list[tuple[str, tuple[str, ...]]] = field(default_factory=list)
    continued: tuple[str, tuple[str, ...]] | None = None
    rows: dict[str, Row] = field(default_factory=dict)
    removed: set[str] = field(default_factory=set)


def playlist(nodes: playlist_add.Nodes, named: str) -> playlist_add.Node:
    """The live ordinary playlist ``named`` reaches by row id or path, or the refusal.

    Found as ``crate playlist add`` finds one; a folder, a smart playlist, a
    row of no recorded kind and a removed playlist are refused by name, since
    a pool read from any of them would not be the tracks the name shows.
    """
    node = playlist_add.find(nodes, named)
    path = nodes.path(node)
    if not all(link.live for link in nodes.chain(node)):
        what = "a removed playlist, or one in a removed folder"
    elif node.kind == 0:
        return node
    elif node.kind is None:
        what = "a row of no recorded kind"
    else:
        what = _KINDS.get(node.kind, "a smart playlist")
    raise _refuse(
        "setbuild-playlist-refused",
        f"{path!r} (row {node.playlist_id}) is {what}, and a set is drawn only from the "
        f"tracks of a live playlist",
        "name a playlist that holds the tracks, by its path or its row id",
        detail={"playlist": named, "path": path, "row": node.playlist_id},
    )


def _scale_names(db: Any) -> dict[str, str]:
    return {str(one.ID): str(one.ScaleName or "") for one in db.get_key()}


def _camelot(scale_name: str) -> str:
    """A rekordbox key name, in either notation, as canonical Camelot, or ""."""
    from cratekit.analysis.agreement import camelot_from_scale_name

    return setbuilder.canonical_key(camelot_from_scale_name(scale_name) or "")


def _artist_named(row: Any) -> str:
    """The row's artist name, "" when the copy holds none or cannot load it."""
    try:
        return str(getattr(row, "ArtistName", None) or "")
    except Exception:  # noqa: BLE001 - a relationship the copy cannot load reads as no name
        return ""


def _tempo(value: Any) -> float | None:
    """The collection's tempo, held in hundredths. READ ONLY, never written."""
    try:
        hundredths = int(value or 0)
    except (TypeError, ValueError):
        return None
    return hundredths / 100 if hundredths > 0 else None


def _seconds(value: Any) -> int | None:
    try:
        whole = int(value or 0)
    except (TypeError, ValueError):
        return None
    return whole if whole > 0 else None


def read(db: Any, named: Sequence[str], continued: str | None) -> Read:
    """Each playlist named, the one continued, and every row they reach, from ``db``."""
    nodes = playlist_add.read_nodes(db)
    found = Read()
    for name in named:
        node = playlist(nodes, name)
        held = playlist_add.held_rows(db, node.playlist_id)
        found.pools.append((nodes.path(node), tuple(content for _id, content, _at in held)))
    if continued is not None:
        node = playlist(nodes, continued)
        held = playlist_add.held_rows(db, node.playlist_id)
        found.continued = (nodes.path(node), tuple(content for _id, content, _at in held))
    keys = _scale_names(db)
    wanted = {content for _path, held in found.pools for content in held}
    if found.continued is not None:
        wanted.update(found.continued[1])
    for content in sorted(wanted):
        row = db.get_content(ID=content)
        if row is None:
            continue
        if trees.soft_delete_marker(row):
            found.removed.add(content)
            continue
        found.rows[content] = Row(
            row=content,
            title=str(getattr(row, "Title", "") or ""),
            artist=_artist_named(row),
            key=_camelot(keys.get(str(getattr(row, "KeyID", "") or ""), "")),
            tempo=_tempo(getattr(row, "BPM", None)),
            seconds=_seconds(getattr(row, "Length", None)),
            recorded=str(getattr(row, "FolderPath", "") or ""),
        )
    return found


# The vocal level, from the file's own tags

#: ``(level, detector)`` for a file, raising when it cannot be read.
VocalReader = Callable[[Path], tuple[int | None, str | None]]


def local_file(recorded: str, cfg: config.Config) -> Path | None:
    """A recorded path on this machine, through the configured prefix map, or None.

    Resolved as ``sync pair`` resolves a row's file, so a path recorded under the
    library's earlier volume name is mapped and one no rule maps is no file.
    """
    from cratekit.organize import account_mirror

    return account_mirror.resolve_path(cfg, recorded)


def vocal(path: Path | None, cut: float | None, reader: VocalReader) -> tuple[str, bool]:
    """The vocal state of one file and whether it counts as strong.

    A level with no detector recorded is ``unproven`` and still counts as
    strong when it clears the cut, since a level is evidence of a vocal; one
    under the cut is never read as no vocal, only as unproven.
    """
    from cratekit.write.metadata_cli import clears_vocal_cut

    if path is None or not path.is_file():
        return "unread", False
    try:
        level, detector = reader(path)
    except Exception:  # noqa: BLE001 - a file whose tags cannot be read is said unread
        return "unread", False
    if level is None:
        return "unmeasured", False
    state = "proven" if detector else "unproven"
    return state, clears_vocal_cut(level, detector, cut)


# The pool


@dataclass(slots=True)
class Pool:
    """The candidates, the opening, and every track of a named playlist left out, by why."""

    candidates: list[order.Candidate] = field(default_factory=list)
    opening: order.Opening | None = None
    left_out: dict[str, list[str]] = field(default_factory=lambda: {why: [] for why in LEFT_OUT})
    #: Rows two named playlists both hold, placed once.
    shared: int = 0


def pool(found: Read, judge: Callable[[Row], tuple[str, bool]]) -> Pool:
    """The candidates in the order named, each once, and the opening track."""
    made = Pool()
    on_continued = set(found.continued[1]) if found.continued else set()
    seen: set[str] = set()
    for _path, held in found.pools:
        for content in held:
            if content in seen:
                made.shared += 1
                continue
            seen.add(content)
            why = _left_out_for(content, found, on_continued)
            if why:
                made.left_out[why].append(content)
                continue
            row = found.rows[content]
            state, strong = judge(row)
            made.candidates.append(
                order.Candidate(
                    row=content, title=row.title, artist=row.artist, key=row.key,
                    tempo=float(row.tempo or 0), seconds=int(row.seconds or 0),
                    vocal=state, strong=strong,
                )
            )
    if found.continued:
        # The last LIVE track: a row the collection holds as removed is not where the set stands.
        live = [found.rows[one] for one in found.continued[1] if one in found.rows]
        last = live[-1] if live else None
        if last is not None:
            _state, strong = judge(last)
            display = f"{last.artist} - {last.title}" if last.artist else last.title
            made.opening = order.Opening(
                key=last.key, tempo=last.tempo, strong=strong, display=display
            )
    return made


def _left_out_for(content: str, found: Read, on_continued: set[str]) -> str:
    if content in on_continued:
        return "continued"
    if content in found.removed:
        return "removed"
    row = found.rows.get(content)
    if row is None:
        return "unknown"
    if not row.key:
        return "no_key"
    if row.tempo is None:
        return "no_tempo"
    if row.seconds is None:
        return "no_length"
    return ""


# The answer


def _clock(seconds: int) -> str:
    return f"{seconds // 60}:{seconds % 60:02d}"


def _item(step: order.Step) -> dict[str, Any]:
    track = step.track
    return {
        "position": step.position, "row": track.row, "title": track.title,
        "artist": track.artist, "key": track.key, "tempo": track.tempo,
        "length": _clock(track.seconds), "starts_at_minutes": step.starts_at,
        "key_step": step.tier or None, "broken_key_step": step.broken,
        "tempo_step": step.tempo_step, "tempo_wanted": step.wanted,
        "vocal": track.vocal, "strong_vocal": track.strong, "vocal_clash": step.vocal_clash,
    }


def _step_said(step: order.Step, before: str) -> str:
    return f"place {step.position}, {before} to {step.track.key} ({step.tier})"


def answer(made: Pool, ordered: order.Ordered, *, found: Read, shape: str) -> tuple[dict, list]:
    """The ``plan/1`` payload and the warnings, everything the order says about itself."""
    items = [_item(step) for step in ordered.steps]
    keys_before = [made.opening.key if made.opening else ""] + [
        step.track.key for step in ordered.steps
    ]
    broken = [
        {"position": step.position, "from": keys_before[step.position - 1],
         "to": step.track.key, "tier": step.tier, "by": step.broken_by}
        for step in ordered.broken
    ]
    largest = ordered.largest_tempo_step
    vocals = {state: 0 for state in order.VOCAL_STATES}
    for step in ordered.steps:
        vocals[step.track.vocal] += 1
    totals = {
        "count": len(items),
        "minutes": round(ordered.seconds / 60, 2),
        "target_minutes": ordered.target // 60,
        "margin_minutes": ordered.margin // 60,
        "lands": ordered.lands,
        "short_minutes": round(ordered.short / 60, 2),
        "pool_minutes": round(ordered.pool_seconds / 60, 2),
        "shape": shape,
        "pool": len(made.candidates),
        "playlists": [path for path, _held in found.pools],
        "continued": found.continued[0] if found.continued else None,
        "opening": made.opening.display if made.opening else None,
        "broken_key_steps": broken,
        "vocal_clashes": [step.position for step in ordered.clashes],
        "largest_tempo_step": None if largest is None else {
            "position": largest.position, "change": largest.tempo_step,
        },
        "vocals": vocals,
        "left_out": {why: len(rows) for why, rows in made.left_out.items()},
        "shared": made.shared,
        "rows": list(ordered.rows),
    }
    plan = {
        "digest": digest_of({"kind": "setbuild-playlists", "totals": totals, "items": items}),
        "items": items,
        "totals": totals,
        "chunk": None,
    }
    return plan, _warnings(made, ordered, broken, vocals, found=found)


def _warnings(
    made: Pool, ordered: order.Ordered, broken: list, vocals: dict, *, found: Read
) -> list:
    said: list[dict[str, str]] = []

    def note(code: str, message: str) -> None:
        said.append({"code": code, "message": message})

    placed, short = round(ordered.seconds / 60, 1), round(ordered.short / 60, 1)
    if ordered.pool_short:
        note(
            "setbuild-pool-short",
            f"the pool holds {round(ordered.pool_seconds / 60, 1)} minutes of music in all, "
            f"less than the target less its margin, so no order can fill the set; the order "
            f"runs {placed} minutes, {short} short; name another playlist to draw from",
        )
    elif not ordered.lands:
        note(
            "setbuild-order-short",
            f"the order runs {placed} minutes, {short} short of the target less its margin, "
            f"and stopped where no track left fit under the target plus the margin; the pool "
            f"holds {round(ordered.pool_seconds / 60, 1)} minutes in all, so a wider --margin "
            f"lets it land",
        )
    for by, why in (
        (order.BROKEN_NO_PATH, "no track left that fits keeps the key or moves one place"),
        (order.BROKEN_BY_VOCALS, "a track that fits kept the key, and the rule that keeps "
         "two strong vocals apart set it aside"),
    ):
        these = [one for one in broken if one["by"] == by]
        if these:
            named = "; ".join(
                f"place {one['position']}, {one['from']} to {one['to']}" for one in these
            )
            note(
                "setbuild-key-step-broken",
                f"{len(these)} step(s) neither keep the key nor move one place on the wheel, "
                f"since {why}: {named}",
            )
    if ordered.clashes:
        places = ", ".join(str(step.position) for step in ordered.clashes)
        note(
            "setbuild-vocal-clash",
            f"a strong vocal follows a strong vocal at place(s) {places}, since no track "
            f"left that fits was free of one",
        )
    unknown = vocals["unproven"] + vocals["unmeasured"] + vocals["unread"]
    if unknown:
        note(
            "setbuild-vocal-unproven",
            f"the vocal level of {unknown} placed track(s) is unproven ({vocals['unproven']} "
            f"with no detector recorded, {vocals['unmeasured']} with no level, "
            f"{vocals['unread']} whose file was not read), so a vocal there is not ruled out",
        )
    if found.continued is not None and made.opening is None:
        note(
            "setbuild-opening-unread",
            f"{found.continued[0]} holds no live track the collection holds, so the set "
            f"starts fresh rather than from its last track",
        )
    if made.opening is not None and not made.opening.key:
        note(
            "setbuild-opening-unkeyed",
            f"the playlist's last live track, {made.opening.display}, carries no Camelot key, "
            f"so the first step's key is not judged",
        )
    if made.opening is not None and made.opening.tempo is None:
        note(
            "setbuild-opening-untimed",
            f"the playlist's last live track, {made.opening.display}, carries no tempo, so "
            f"the first step's tempo change is not judged",
        )
    return said


def write_rows(target: Path, rows: Iterable[str]) -> None:
    """One row id per line, as ``crate playlist add --rows`` reads them; never replacing a file."""
    with target.open("x", encoding="utf-8") as out:
        out.write("".join(f"{row}\n" for row in rows))


def from_playlists(ctx, cfg: config.Config, *, cut: float | None, reader: VocalReader) -> Envelope:
    """Read the named playlists on a copy, order the pool, answer, and write the row id file."""
    args = ctx.args
    refuse_flags(args)
    target = rows_target(args.rows_out)
    shape = args.shape or DEFAULT_SHAPE
    margin = DEFAULT_MARGIN if args.margin is None else args.margin
    with rb_writer.read_only_copy(rb_writer.live_db_path(cfg), cfg=cfg) as db:
        found = read(db, args.from_playlist, args.continue_from)
    made = pool(found, lambda row: vocal(local_file(row.recorded, cfg), cut, reader))
    ordered = order.order(
        made.candidates, target=args.minutes * 60, margin=margin * 60, shape=shape,
        opening=made.opening,
    )
    plan, warnings = answer(made, ordered, found=found, shape=shape)
    if target is not None and ordered.rows:
        write_rows(target, ordered.rows)
        plan["totals"]["rows_out"] = str(target)
    elif target is not None:
        warnings.append({
            "code": "setbuild-rows-not-written",
            "message": f"the order places no track, so {target} was not written",
        })
    return ctx.envelope(data=plan, outcome=Outcome.OK, warnings=warnings)


__all__ = [
    "DEFAULT_MARGIN", "DEFAULT_SHAPE", "LEFT_OUT", "OTHER_FLAGS", "OWN_FLAGS", "Pool", "Read",
    "Row", "answer", "asked", "from_playlists", "local_file", "margin_minutes", "playlist",
    "pool", "positive_minutes", "read", "refuse_flags", "rows_target", "vocal", "write_rows",
]
