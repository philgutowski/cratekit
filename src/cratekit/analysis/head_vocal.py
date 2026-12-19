"""``analyze adopt``'s second answer: rekordbox's vocal reading on each row (U973).

After the visit, a row whose ``.2EX`` carries rekordbox's Vocal section
(:func:`cratekit.intake.rekordbox_check.read_vocal`, U971) takes that reading
into its file, as it takes rekordbox's key and tempo into its head: the file's
``voxlevel`` becomes the percent of frames at or above the strength floor,
rounded as the model's level is, and its ``voxdetector`` says ``rekordbox``
scored it, so every reader holds it to rekordbox's cut
(:func:`cratekit.write.metadata_cli.clears_vocal_cut`). A row whose level
clears that cut, and that carries no ``vox`` My Tag, gains it through the
vocals verb's own writer, in adopt's one guarded commit.

ADDS ONLY. A row already tagged ``vox`` whose reading is under the cut keeps
the tag, and is named. A hand answer outranks the reading (U999): a standing
No never gains ``vox``, and a ``vox`` a person took off in rekordbox is never
put back (U1026). Hand answers that cannot be read gain no row ``vox``. NO
GENDER: rekordbox gives none, so no gender tag or My Tag is written here.

A READING NOT READ IS NAMED, NEVER FOLDED: ``absent``, ``missing`` and
``unreadable`` leave every vocal surface as it stands, and the head is
adopted as ever. THE MEMBERSHIP IS NOT WRITTEN HERE but in the same commit
(U1158): :mod:`cratekit.analysis.head_vox_filing` files a row that gains
``vox`` into its genre folder's ``with vox``, and the screen names a row it
left, for ``crate route resort`` once the reason is settled.

Layer: modules. It opens no database of its own and names no verb.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from cratekit.core import config, rb_writer, tags
from cratekit.core.cause import CratekitError
from cratekit.intake import rekordbox_check as rc
from cratekit.write import metadata_cli

#: The detector a level this verb writes names in the file's ``voxdetector``.
DETECTOR = metadata_cli.DETECTOR_REKORDBOX

#: Where the vocal tags' old values are kept in the session record, beside the
#: head's; ``cratekit.core.restore_tags.VOCAL_RECORD_KEY`` is the same name.
RECORD_KEY = "head_adopt_vocal_before"

#: What is done with a row's vocal reading: written, already carried, held by
#: ``--leave``, or why nothing is: no reading looked for (a row gone or not
#: analysed), the reading's own state (``absent``, ``missing``,
#: ``unreadable``), or a file whose tags could not be read or reached.
WRITE = "write"
CARRIED = "carried"
HELD = "held-out"
NOT_READ = "not-read"
FILE_UNREAD = "file-unread"
#: Over the whole library, a file that carries a level the tagger reads keeps it,
#: whoever scored it, and its reading is never read (U1031): only a row with no
#: level is the back catalogue's to take rekordbox's.
LEVEL_CARRIED = "level-carried"
#: The states a reading is named with on the screen, never written.
UNREAD = (rc.ABSENT, rc.MISSING, rc.UNREADABLE, FILE_UNREAD)

#: Why a row whose level would clear the cut does not gain ``vox``.
NO_VOX_HAND = "hand-no"
NO_VOX_TAKEN_OFF = "taken-off-by-hand"
NO_VOX_TAG_UNREAD = "vox-tag-unread"
NO_VOX_HAND_UNREAD = "hand-answers-unread"
NO_VOX_NO_CATEGORY = "vox-category-missing"


@dataclass(frozen=True, slots=True)
class Vocal:
    """One row's vocal answer: rekordbox's reading, the file's two tags before and
    after, whether the row carries ``vox`` and gains it, and what is done.

    The tags are kept as the file spells them, blank for absent, so a restore
    puts back exactly what was there."""

    action: str = NOT_READ
    why: str = ""
    #: The percent of frames at or above the floor, unrounded, when read.
    percent: float | None = None
    voxlevel: str = ""
    new_voxlevel: str = ""
    detector: str = ""
    new_detector: str = ""
    #: Whether the row carries the vox My Tag, None when that was not read.
    tagged: bool | None = None
    gains_vox: bool = False
    #: Why a level that clears the cut gains no ``vox``, empty when it gains it.
    no_vox: str = ""
    #: A row carrying ``vox`` whose reading is under the cut: it keeps the tag.
    under_cut: bool = False
    hand: str = ""
    #: The file read, out of the digest, which names no copy.
    path: str = ""

    @property
    def writes(self) -> bool:
        return self.action == WRITE

    @property
    def writes_file(self) -> bool:
        return self.writes and (
            self.new_voxlevel != self.voxlevel or self.new_detector != self.detector
        )

    def digested(self) -> dict[str, Any]:
        return {
            "action": self.action,
            "why": self.why,
            "percent": self.percent,
            "voxlevel": self.voxlevel,
            "new_voxlevel": self.new_voxlevel,
            "detector": self.detector,
            "new_detector": self.new_detector,
            "tagged": self.tagged,
            "gains_vox": self.gains_vox,
            "no_vox": self.no_vox,
            "under_cut": self.under_cut,
            "hand": self.hand,
        }

    def held(self) -> Vocal:
        """This answer held out by ``--leave``, its before and after kept for the screen."""
        return replace(self, action=HELD) if self.writes else self


@dataclass(frozen=True, slots=True)
class Library:
    """What the library says of every row once, read only when some row has a
    reading: who carries ``vox``, the standing hand answers, the values taken off
    by hand, and whether a vox My Tag can be made; and why each was not read."""

    tagged: frozenset[str] | None
    tagged_why: str = ""
    hand: Mapping[str, str] | None = None
    withheld: Mapping[str, frozenset[str]] | None = None
    hand_why: str = ""
    writable: bool = True


def read_library(cfg: config.Config, db: Any) -> Library:
    """The library's vox carriers, hand answers and My Tag category, read off ``db``."""
    from cratekit.vocals import mytags

    tagged, tagged_why = rc.vox_marked(db)
    try:
        answers = mytags.standing_answers(cfg, db)
    except CratekitError as exc:
        # NO HAND ANSWER READ IS NO ROW GIVEN ``vox``: a No nobody could read
        # must not be overwritten by the reading.
        return Library(tagged, tagged_why, hand_why=exc.cause.message,
                       writable=rb_writer.my_tag_writable(db))
    return Library(
        tagged,
        tagged_why,
        hand=dict(answers),
        withheld=dict(answers.withheld),
        writable=rb_writer.my_tag_writable(db),
    )


def read(
    cfg: config.Config,
    content: Any,
    *,
    floor: int,
    resolve: Callable[[], tuple[Path | None, str]],
    unlevelled: bool = False,
) -> Vocal:
    """One analysed row's reading and its file's two tags, its ``vox`` not yet judged.

    ``resolve`` answers the row's file or why there is none, asked only when
    rekordbox's reading was read, so a row analysed with Vocal off reads no file.
    ``unlevelled`` (the whole library, U1031) first leaves a file carrying a level
    as :data:`LEVEL_CARRIED`; a file it cannot read is read on as any other.
    """
    if unlevelled:
        carried = _carried(resolve)
        if carried is not None:
            return carried
    reading = rc.row_vocal(cfg, content)
    if reading.state != rc.READ:
        return Vocal(action=reading.state, why=reading.why)
    percent = reading.at(floor)
    path, missing = resolve()
    if path is None or missing:
        return Vocal(action=FILE_UNREAD, why=missing or "the row names no file", percent=percent)
    try:
        held = tags.read_tags_checked(path, ("voxlevel", "voxdetector"))
    except (tags.TagReadFailed, ValueError) as exc:
        return Vocal(action=FILE_UNREAD, why=f"the tags of {path} could not be read: {exc}",
                     percent=percent)
    voxlevel, detector = str(held["voxlevel"] or ""), str(held["voxdetector"] or "")
    return Vocal(
        action=WRITE,
        path=str(path),
        percent=percent,
        voxlevel=voxlevel,
        new_voxlevel=str(level_of(percent)),
        detector=detector,
        new_detector=DETECTOR,
    )


def _carried(resolve: Callable[[], tuple[Path | None, str]]) -> Vocal | None:
    """The file's own level when the tagger reads one, as the vocals audit reads it,
    else None: no file, tags not read, or no level that is a whole number."""
    path, missing = resolve()
    if path is None or missing:
        return None
    try:
        held = tags.read_tags_checked(path, ("voxlevel", "voxdetector"))
        level, _detector = metadata_cli.read_vocal_level(path)
    except (tags.TagReadFailed, ValueError):
        return None
    if level is None:
        return None
    voxlevel, detector = str(held["voxlevel"] or ""), str(held["voxdetector"] or "")
    return Vocal(
        action=LEVEL_CARRIED,
        path=str(path),
        voxlevel=voxlevel,
        new_voxlevel=voxlevel,
        detector=detector,
        new_detector=detector,
    )


def cut_of(cfg: config.Config) -> float:
    """rekordbox's with vox cut from the settings, as the one answer reads a cut."""
    cut = float(cfg.analysis.rekordbox_vocal_cut)
    return metadata_cli.with_rekordbox(cfg, cut) or cut


def level_of(percent: float) -> int:
    """A share of frames as a ``voxlevel``, rounded as the model's presence is."""
    return int(round(percent))


def judge(vocal: Vocal, content_id: str, library: Library, cut: float) -> Vocal:
    """A read answer with its ``vox`` judged: gained, kept under the cut, or why not.

    ``cut`` is the one cut the vocals verb holds every level to, here with
    rekordbox's beside the model's; the level is rekordbox's, so rekordbox's applies.
    """
    if vocal.action != WRITE:
        return vocal
    hand = (library.hand or {}).get(content_id, "")
    level = int(vocal.new_voxlevel)
    clears = metadata_cli.clears_vocal_cut(level, DETECTOR, cut)
    wanted = metadata_cli.VALUE_VOX in metadata_cli.vocal_tag_values(
        level, None, cut, hand or None, detector=DETECTOR
    )
    tagged = None if library.tagged is None else content_id in library.tagged
    no_vox = ""
    if wanted and not tagged:
        no_vox = _why_no_vox(content_id, tagged, library)
    elif clears and not wanted and not tagged:
        no_vox = NO_VOX_HAND
    gains = wanted and tagged is False and not no_vox
    judged = replace(
        vocal,
        tagged=tagged,
        gains_vox=gains,
        no_vox=no_vox,
        # UNDER THE CUT IS THE READING'S, never a hand No's (review round one).
        under_cut=bool(tagged) and not clears,
        hand=hand,
    )
    if not gains and judged.new_voxlevel == judged.voxlevel and judged.new_detector == judged.detector:
        return replace(judged, action=CARRIED)
    return judged


def _why_no_vox(content_id: str, tagged: bool | None, library: Library) -> str:
    """Why a row that should carry ``vox`` is not given it, empty when it is."""
    if tagged is None:
        return NO_VOX_TAG_UNREAD
    if library.hand is None:
        return NO_VOX_HAND_UNREAD
    if metadata_cli.VALUE_VOX in (library.withheld or {}).get(content_id, frozenset()):
        return NO_VOX_TAKEN_OFF
    if not library.writable:
        return NO_VOX_NO_CATEGORY
    return ""


def fields(vocal: Vocal) -> dict[str, object]:
    """The file tags one answer writes, empty when its file is as planned."""
    if not vocal.writes_file:
        return {}
    return {"voxlevel": vocal.new_voxlevel, "voxdetector": vocal.new_detector}


def reads_back(vocal: Vocal, held: Mapping[str, Any]) -> bool:
    """Whether a file read after the write carries the answer's two tags."""
    if not vocal.writes:
        return True
    return (str(held.get("voxlevel") or ""), str(held.get("voxdetector") or "")) == (
        vocal.new_voxlevel,
        vocal.new_detector,
    )


def before(vocal: Vocal) -> dict[str, Any]:
    """The vocal surfaces as they stood, for the session record."""
    return {
        "path": vocal.path,
        "voxlevel": vocal.voxlevel,
        "voxdetector": vocal.detector,
        "vox": bool(vocal.tagged),
    }


def read_back_vox(db: Any) -> tuple[frozenset[str] | None, str]:
    """Every row carrying ``vox`` after the commit, as adoption reads it, or None and why."""
    return rc.vox_marked(db)


def tag_vox(cfg: config.Config, db: Any, content_ids: Sequence[str]) -> int:
    """Give each row the vox My Tag through the vocals verb's own writer, pending
    on ``db``. Answers how many associations were made."""
    if not content_ids:
        return 0
    plan = {"items": [{"content_id": one, "values": [metadata_cli.VALUE_VOX]} for one in content_ids]}
    return metadata_cli.apply_mytags(cfg, db, plan)["written"]


__all__: Sequence[str] = (
    "CARRIED", "DETECTOR", "FILE_UNREAD", "HELD", "LEVEL_CARRIED", "NOT_READ", "NO_VOX_HAND",
    "NO_VOX_HAND_UNREAD", "NO_VOX_NO_CATEGORY", "NO_VOX_TAG_UNREAD", "NO_VOX_TAKEN_OFF", "RECORD_KEY", "UNREAD", "WRITE",
    "Library", "Vocal", "before", "cut_of", "fields", "judge", "level_of", "read", "read_library",
    "read_back_vox", "reads_back", "tag_vox",
)
