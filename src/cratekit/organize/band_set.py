"""``crate tag energy``'s engine: put chosen tracks in Low, Med or High by hand (U1244).

NO SECOND WRITER. A band a person chooses at the terminal is the band move a
phone's answer is (U1024): the level nearest the file's own inside the band,
its hand mark, any Peak mark taken off, and the memberships by the rule ``route
resort`` writes by. The plan is :func:`cratekit.organize.mirror_edits.plan_band_moves`
over the rows named and the write is :func:`cratekit.organize.mirror_edits.write`,
one guarded session, each file first and read back. NO GENRE, TITLE, TEMPO,
BEAT GRID OR KEY IS WRITTEN.

One row is one outcome, as ``tag peak``'s are. A file already in the band with
no hand mark is given the mark alone. A file already as asked whose memberships
are behind is moved with its file as it is, the day its mark carries kept, so a
run that stopped half way is finished by running it again.

A ROW THAT CANNOT BE FILED INTO THE BAND IS LEFT WHOLE and named, and the rest
are written: held out, gone, its file missing or unreadable, no genre, a genre
routing leaves out of the tree, a genre with no energy split, no level that
files into the band, or the band missing from the tree in a folder that files
the track, so no track leaves a band with nowhere to go. A place beside the
bands the tree lacks (``with vox``, a genre sub) holds no row back and is named.

It is in ``organize`` and not beside ``tag peak``, since a feature imports only
from one below it (U1227) and the writer is here.

Layer: modules.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import date
from typing import Any, ClassVar

from cratekit.cli.output import digest_of
from cratekit.core import config, routing, taxonomy, tree_registry
from cratekit.core.cause import refuse
from cratekit.core.exit_codes import Remedy
from cratekit.organize import mirror_edits
from cratekit.tagging import peak
from cratekit.write import hand_marks, metadata_cli, rebuild

#: The workflow the write's session record names.
WORKFLOW = "tag-energy"

#: The bands as a person names them, lowest first, each the band of that place in the
#: active taxonomy's three way split.
BANDS: tuple[str, ...] = ("low", "med", "high")

#: Where the session record keeps each file's level and hand mark as they stood before the
#: write; ``cratekit.core.restore_tags.ENERGY_RECORD_KEY`` is the same name.
RECORD_KEY = "tag_energy_before"

#: The tags read off each file: the level, its hand mark and the Peak mark.
_FIELDS = ("energylevel", hand_marks.mark_of("energylevel"), hand_marks.mark_of("peak"))

#: The outcome that writes, then why a row is left as it is.
SET = "set"
ALREADY = "already-in-band"
LEFT_ALONE = "left-out-of-the-tree"
NO_LEVEL = "no-level-files-there"

OUTCOMES: tuple[str, ...] = (
    SET, ALREADY, peak.NO_GENRE, LEFT_ALONE, peak.NO_SPLIT, NO_LEVEL, peak.UNREACHABLE,
    peak.HELD_OUT, peak.ROW_GONE, peak.FILE_MISSING, peak.FILE_UNREADABLE,
)
LEFT: tuple[str, ...] = OUTCOMES[1:]

_ORIGIN = ("organize", "band_set")


@dataclass(frozen=True, slots=True)
class Item(peak.RowItem):
    """One chosen row: a band among its ``waits`` leaves it whole, any other is named beside
    the write.

    ``level_was``, ``hand_was`` and ``peak_was`` are the file's own texts now, empty for
    none: the undo of a write. ``level`` is the level the file will carry.
    """

    level_was: str = ""
    level: int | None = None
    hand_was: str = ""
    peak_was: str = ""

    def to_json(self) -> dict[str, Any]:
        return {
            "content_id": self.content_id,
            "title": self.title,
            "path": self.path,
            "genre": self.genre,
            "energy": [self.level_was, self.level],
            "energy_mark_was": self.hand_was,
            "peak_mark_was": self.peak_was,
            "action": self.action,
            "reason": self.reason,
            "file": "written" if self.file_writes else "as it is",
            "leaves": list(self.leaves),
            "joins": list(self.joins),
            "not in the tree yet": list(self.waits),
        }


@dataclass(frozen=True, slots=True, kw_only=True)
class BandPlan(peak.MovePlan):
    """The rows put in ``band``."""

    WRITING: ClassVar[tuple[str, ...]] = (SET,)

    band: str

    def identity(self) -> dict[str, Any]:
        """What an approval is bound to: the band, every row and outcome, and each move by the
        playlist rows it leaves and joins."""
        return {
            "kind": WORKFLOW,
            "band": self.band,
            "items": [item.to_json() for item in self.items],
            "moves": [one.identity() for one in self.changes],
        }

    @property
    def digest(self) -> str:
        return digest_of(self.identity())


def assert_bands_declared(declared: taxonomy.Taxonomy) -> None:
    """Refuse where the taxonomy splits energy into no three bands, before anything is read:
    Low, Med and High name a three way split alone."""
    if declared.energy.enabled and len(declared.energy.bands) == len(BANDS):
        return
    raise refuse(
        "tag-energy-no-bands",
        f"this library's taxonomy does not split energy into {len(BANDS)} bands, so Low, Med "
        f"and High name no playlist; nothing was read or written",
        remedy=Remedy.FIX_CONFIG_VALUES,
        steps=("give the taxonomy's [energy] table three bands, then run this again",),
        origin=_ORIGIN,
        detail={"bands": len(declared.energy.bands) if declared.energy.enabled else 0},
    )


def _band_of(declared: taxonomy.Taxonomy, bucket_id: str, band: str) -> str:
    """The name of one bucket's playlist for ``band``, empty for a bucket with no energy split."""
    wanted = declared.energy.bands[BANDS.index(band)].id
    return mirror_edits.band_places(declared, bucket_id).get(wanted, "")


def _left(item: Item, action: str, reason: str) -> Item:
    return replace(item, action=action, reason=reason)


def _unfiled(cfg: config.Config, declared: taxonomy.Taxonomy, item: Item, truth: rebuild.Truth) -> Item:
    """The item left with its reason where its genre files it into no band at all, else as it is."""
    if not truth.genre:
        return _left(
            item, peak.NO_GENRE, "its file carries no genre, so no genre folder's bands can take it"
        )
    if rebuild.left_alone(truth, tools=cfg.library.tools_folder) is not None:
        return _left(
            item, LEFT_ALONE,
            "routing leaves it out of the genre tree, since it is in the tools folder or its "
            "genre is punctuation alone, so no band takes it",
        )
    bucket_id = routing.resolve_bucket(declared, truth.genre).bucket_id
    if not mirror_edits.band_places(declared, bucket_id):
        return _left(
            item, peak.NO_SPLIT,
            f"its genre {truth.genre!r} files into {declared.bucket(bucket_id).display}, "
            f"which has no energy split, so it has no Low, Med or High",
        )
    return item


def plan(
    cfg: config.Config,
    db: Any,
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    band: str,
    content_ids: Sequence[str],
    *,
    leave: Iterable[str] = (),
    playlist: str = "",
    today: date | None = None,
) -> BandPlan:
    """Read every chosen row and its file and give each one outcome. Reads, writes nothing.

    Items keep the order the rows were named in. Raises the refusal of the routing
    tree or of the vocal calibration when a row is to move and it cannot be read.
    """
    stamp = hand_marks.stamp(today or date.today())
    found: list[Item] = []
    asked: dict[str, mirror_edits.BandMove] = {}
    for one in peak.read_rows(cfg, db, content_ids, leave, _FIELDS):
        if one.truth is None:
            found.append(
                Item(one.content_id, one.left, title=one.shown, path=one.path, reason=one.reason)
            )
            continue
        level_was, hand_was, peak_was = one.values
        item = _unfiled(cfg, declared, Item(
            one.content_id, SET, title=one.shown, path=one.path, genre=one.truth.genre or "",
            level_was=level_was, hand_was=hand_was, peak_was=peak_was,
        ), one.truth)
        found.append(item)
        if item.action != SET:
            continue
        bucket_id = routing.resolve_bucket(declared, item.genre).bucket_id
        asked[one.content_id] = mirror_edits.BandMove(
            content_id=one.content_id, shown=one.shown, path=one.file, truth=one.truth,
            folder=declared.bucket(bucket_id).display, playlist=_band_of(declared, bucket_id, band),
            hand=stamp, peak_was=peak_was,
        )
    moves = (
        mirror_edits.plan_band_moves(
            db, declared, registry, list(asked.values()), metadata_cli.load_vocal_threshold(cfg)
        )
        if asked else {}
    )
    items: list[Item] = []
    kept: dict[str, mirror_edits.Change] = {}
    for item in found:
        if item.action == SET:
            item, change = _moved(declared, item, asked[item.content_id], moves[item.content_id])
            if change is not None:
                kept[item.content_id] = change
        items.append(item)
    counts = dict.fromkeys(OUTCOMES, 0)
    for item in items:
        counts[item.action] += 1
    return BandPlan(band=band, items=tuple(items), counts=counts, moves=kept, playlist=playlist)


def _moved(
    declared: taxonomy.Taxonomy, item: Item, move: mirror_edits.BandMove,
    change: mirror_edits.Change | None,
) -> tuple[Item, mirror_edits.Change | None]:
    """The item with its move read off ``change``, and the change it writes by, None for a row left.

    A FILE ALREADY AS ASKED, its level in the band, marked by hand and not Peak, keeps
    the day its mark carries, so the writer finds nothing to save in it.
    """
    chosen = f"{move.folder} / {move.playlist}"
    if change is None:
        return _left(
            item, NO_LEVEL, f"no energy level files its genre {item.genre!r} into {chosen}"
        ), None
    waits = tuple(change.missing)
    bands = {
        f"{declared.bucket(bucket_id).display} / {name}"
        for bucket_id, _word in rebuild.filed_genres(declared, move.truth, tools=None)
        for name in mirror_edits.band_places(declared, bucket_id).values()
    }
    unreached = [one for one in waits if one in bands]
    if unreached:
        return _left(
            replace(item, waits=waits), peak.UNREACHABLE,
            f"routing files it into {', '.join(unreached)}, which this write cannot reach: the "
            f"playlist is not in the tree yet, or two there share the name; crate route resort "
            f"makes one the tree lacks, and a doubled playlist is settled in rekordbox, so "
            f"nothing is written",
        ), None
    settled = change.energy == change.energy_was and bool(item.hand_was) and not item.peak_was
    if settled:
        change = replace(change, hand=item.hand_was)
    item = replace(
        item, level=change.energy, file_writes=not settled, waits=waits,
        leaves=tuple(f"{folder} / {name}" for _pid, folder, name in change.leave),
        joins=tuple(f"{folder} / {name}" for _pid, folder, name in change.join),
    )
    if settled and not change.leave and not change.join:
        return _left(
            item, ALREADY, f"its file is in {move.playlist}, set by hand, and it is filed so"
        ), None
    return item, change


def apply(
    cfg: config.Config,
    db: Any,
    planned: BandPlan,
    *,
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    files: bool = True,
) -> peak.Written:
    """Write the plan on the write handle ``db`` in one guarded session, and read it back.

    THE CALLER TOOK THE PLAN AGAIN ON THIS HANDLE and refused a moved digest. A
    file that did not take keeps its memberships, and is named. Each file to be
    written is named in the session record with the level and the hand mark it
    carried, before the first is written, for a restore. ``files`` is False only
    for a rehearsal on a copy of the database, whose rows name the library's own
    files: the memberships move there and every file is left as it is.
    """
    if not planned.writes:
        return peak.Written()
    before = [
        {
            "content_id": item.content_id, "path": item.path,
            "energylevel": item.level_was, "energyhand": item.hand_was,
        }
        for item in planned.writes if item.file_writes
    ]
    done = mirror_edits.write(
        cfg, db, mirror_edits.Planned(changes=planned.changes), tree_id=declared.tree.id,
        registry=registry, workflow=WORKFLOW, files=files,
        kept={RECORD_KEY: before} if files and before else None,
    )
    return peak.written_of(planned.writes, done)


__all__ = [
    "ALREADY", "BANDS", "BandPlan", "Item", "LEFT", "LEFT_ALONE", "NO_LEVEL", "OUTCOMES",
    "RECORD_KEY", "SET", "WORKFLOW", "apply", "assert_bands_declared", "plan",
]
