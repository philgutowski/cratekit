"""What ``crate swipe apply`` does with each row's standing energy answer (U1024).

A Low, Med or High answer from the phone (U1023) moves the track to that band
by ``organize mirror-edits``' own band move: the level nearest the file's own
inside the chosen band, by :func:`cratekit.organize.mirror_edits.target_tags`,
written to the file with its hand mark (U1025), then the routing tree's
memberships moved by the derivation ``route resort`` writes by, in one guarded
session through :func:`cratekit.organize.mirror_edits.write`. NO SECOND WRITER
AND NO SECOND GATE: the plan is composed into ``swipe apply``'s, its identity
into the one digest. The row's genre is never written here, and no beat grid,
tempo or BPM is: the energy level, its mark and the Peak mark are the only file
fields.

PEAK (U1126) is the fourth answer, after High: the band only a person's mark files
a track into (U1125). Its apply is ``tag peak``'s own peak move
(:func:`cratekit.organize.mirror_edits.plan_peak_moves`): the file's Peak mark set
to the day, the energy level left as it is, the track joining its genre's Peak
playlist, made where the folder holds none, and leaving the band playlists of that
folder, composed into the same plan, digest and one write. A Low, Med or High
answer on a file that carries the mark takes it off and files the track in that
band, so one answer always states the track's place.

A PERSON'S BAND OUTRANKS THE MODEL. The mark is what every automatic writer of
the energy level asks (:func:`cratekit.write.hand_marks.is_hand_set`): a
landing's analysis and ``analyze restamp`` leave a marked file's level, and
routing files by the file's tag, so adopt and organize keep the hand band.

Each row's standing energy answer still waiting gets the first answer that holds:

* ``no effect, its row leaves the collection on this pass``;
* ``no effect, already removed``: the row is gone or marked removed;
* ``left, not the track the phone was shown``: it stays waiting;
* ``left, its genre is written on this pass``: the band is chosen within the
  genre the file has now, so it waits for the next pass;
* ``left``: its file cannot be found or read, or the routing tree or the vocal
  calibration cannot be, so it waits for them;
* ``kept, its file carries no genre``, or ``its genre's bucket has no energy
  split``: no band can be chosen;
* ``kept, its genre has no Peak band``: a Peak answer where the taxonomy
  declares no Peak band for the genre (U1125's ``[energy.peak]``);
* ``kept, no energy level files it into that band``;
* ``no effect, already in that band, set by hand``, or for Peak, ``already Peak``:
  the file says so, by its level and hand mark or its Peak mark, and no other band
  playlist of its genre's folder held the track when it was answered. One that did,
  a track dragged there in rekordbox or held in two, is ``energy``, the track moved
  (R-2415). A track in no band playlist there is not guessed at, nor one the move would
  take out of a place it was given since the answer, nor one whose band the tree cannot
  reach, nor any where the tree cannot be read, or for a band the vocal calibration;
* ``left, its place is not in the tree``, the place named: a Peak answer whose
  Peak playlist cannot be reached, or a band chosen for a marked file whose band
  is not in the tree of its own genre's folder, so the track is never taken out
  of Peak there with nowhere to go. A second genre's folder lacking the band is
  said on the screen and the answer written, leaving that folder's Peak playlist;
* ``energy``: the level and the mark written, or for Peak the Peak mark alone,
  the memberships moved. A file
  already in the band with no mark is given the mark alone, as a genre the phone
  confirmed is (U1025), so a later restamp cannot move it. A file that carries the
  Peak mark already keeps it as it is, and only the memberships move.

An earlier energy answer still waiting that a later one replaced settles as of
no effect.

Layer: modules. It writes nothing; the verb hands it a read only copy, and the
pass its write handle, which :func:`apply_energies` writes through.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from typing import Any, NamedTuple

from cratekit.core import config, routing, taxonomy, tree_registry
from cratekit.core.cause import CratekitError
from cratekit.modules.outbound import mirror_edits as edits
from cratekit.organize import account_mirror, mirror_edits
from cratekit.swipe import answers, deal_cli, favourites, genres, plan, vocals
from cratekit.write import hand_marks, metadata_cli, rebuild, trees

#: The answer an energy answer written on this pass gets, as the screen shows it.
ENERGY = str(answers.Kind.ENERGY)

#: The workflow the write's session record names.
WORKFLOW = "swipe-apply-energy"

#: The hand marked field.
FIELD = "energylevel"

#: The Peak mark's field (U1125), a field that is nothing but its mark.
PEAK_FIELD = "peak"

#: Why, as the screen says it.
GENRE_TOO = "its genre is written on this pass, so its band waits for the next pass"
UNREADABLE = "its file cannot be found or read, so the band waits for it"
NO_TREE = "the routing tree or the vocal calibration cannot be read, so the band waits for them"
NO_SPLIT = "its genre's bucket has no energy split, so no band can be chosen"
NO_GENRE = "its file carries no genre, so no band can be chosen"
NO_LEVEL = "no energy level files it into that band by its genre"
IN_BAND = "it is already in that band, set by hand"
NO_PEAK = "its genre has no Peak band, so it cannot be filed Peak"
IN_PEAK = "it is already Peak, set by hand"
UNREACHED = "its place is not in the tree, so it waits for it"
REPLACED = "a later energy answer replaced it"


def waiting(history: Iterable[answers.Recorded]) -> tuple[answers.Recorded, ...]:
    """Each row's standing energy answer, when it still waits, in arrival order."""
    held = (one.energy for one in answers.latest(history).values())
    return tuple(
        sorted(
            (one for one in held if one is not None and one.state is answers.State.WAITING),
            key=lambda one: one.arrival,
        )
    )


def replaced(history: Sequence[answers.Recorded]) -> tuple[answers.Recorded, ...]:
    """Every energy answer still waiting that is not its row's standing one, in arrival order."""
    return answers.replaced(history, answers.Kind.ENERGY)


@dataclass(frozen=True, slots=True)
class EnergyPlan:
    """Every standing energy answer answered, the earlier ones replaced, and each band move."""

    answers: tuple[plan.Planned, ...] = ()
    replaced: tuple[plan.Planned, ...] = ()
    #: Each written answer's move, by arrival: ``mirror-edits``' own change.
    moves: Mapping[int, mirror_edits.Change] = field(default_factory=dict)

    @property
    def placed(self) -> tuple[plan.Planned, ...]:
        """The energy answers this pass writes."""
        return tuple(one for one in self.answers if one.answer == ENERGY)

    @property
    def settled(self) -> tuple[plan.Planned, ...]:
        """The answers settled with their reason: no effect and kept, the replaced among them."""
        return plan.settled(self.answers, self.replaced)

    @property
    def writes(self) -> bool:
        return bool(self.placed)


def identity(planned: EnergyPlan) -> dict[str, Any]:
    """What the digest covers: every answer, and each move as ``mirror-edits`` digests it."""
    return {
        "answers": [one.identity() for one in (*planned.answers, *planned.replaced)],
        "moves": [planned.moves[one.arrival].identity() for one in planned.placed],
    }


def band_place(declared: taxonomy.Taxonomy, genre: str, value: str) -> tuple[str, str] | None:
    """The genre folder and the band playlist the phone's Low, Med or High names for a file of
    ``genre``, or None where its bucket has no energy split (:func:`deal_cli.energy_of`'s rule)."""
    _band, split = deal_cli.energy_of(declared, genre, None)
    if not split:
        return None
    bucket_id = routing.resolve_bucket(declared, genre).bucket_id
    band = declared.energy.bands[answers.BAND_VALUES.index(value)].id
    for level in range(1, int(declared.energy.scale_max) + 1):
        sub = routing.energy_sub(declared, bucket_id, level, source_genre=genre)
        if sub is not None and sub.id == band:
            return declared.bucket(bucket_id).display, sub.display
    return None


def peak_band(declared: taxonomy.Taxonomy, genre: str) -> str | None:
    """The name of the Peak playlist the phone's Peak names for a file of ``genre`` (U1126):
    None where its bucket has no energy split, as for Low, Med and High, and ``""`` where it
    splits and the taxonomy declares no Peak band."""
    _band, split = deal_cli.energy_of(declared, genre, None)
    if not split:
        return None
    return mirror_edits.peak_place(declared, routing.resolve_bucket(declared, genre).bucket_id)


def plan_energies(
    cfg: config.Config,
    db: Any,
    *,
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    history: Sequence[answers.Recorded],
    removing: Iterable[str] = (),
    genred: Iterable[str] = (),
    voiced: vocals.VocalPlan | None = None,
    today: date | None = None,
) -> EnergyPlan:
    """Answer every standing energy answer against the library as it is now. Reads, writes nothing.

    ``removing`` is every row the same pass takes out of the collection, ``genred``
    every row whose genre it writes, and ``voiced`` the vocals plan, whose vox My
    Tags the pass adds or takes off before the move, so the vocal sub is derived as
    the row will carry it.
    """
    leaving = frozenset(str(one) for one in removing)
    genre_written = frozenset(str(one) for one in genred)
    gone = tuple(
        plan.Planned(arrival=one.arrival, dealt=one.answer, answer=plan.NO_EFFECT, why=REPLACED)
        for one in replaced(history)
    )
    planned: list[plan.Planned] = []
    asked: dict[int, mirror_edits.BandMove] = {}
    marking: dict[int, mirror_edits.PeakMove] = {}
    agreed: list[_Agreed] = []
    for recorded in waiting(history):
        one = plan.Planned(arrival=recorded.arrival, dealt=recorded.answer, answer=ENERGY)
        row = db.get_content(ID=one.content_id)
        if one.content_id in leaving:
            planned.append(replace(one, answer=plan.NO_EFFECT, why=genres.DISLIKED))
        elif row is None or trees.soft_delete_marker(row):
            planned.append(replace(one, answer=plan.NO_EFFECT, why=plan.ALREADY_REMOVED))
        elif not plan._shown(one.dealt, row):
            planned.append(replace(one, answer=plan.LEFT, why=plan.NOT_SHOWN))
        elif one.content_id in genre_written:
            planned.append(replace(one, answer=plan.LEFT, why=GENRE_TOO))
        else:
            path = account_mirror.resolve_path(cfg, str(getattr(row, "FolderPath", "") or ""))
            readable = path is not None and path.is_file()
            mark = hand_marks.read_mark(path, FIELD) if readable else None
            peaked = hand_marks.read_mark(path, PEAK_FIELD) if readable else None
            if mark is None or peaked is None:
                planned.append(replace(one, answer=plan.LEFT, why=UNREADABLE))
                continue
            truth = rebuild.read_truth(path)
            shown = f"{one.dealt.artist} - {one.dealt.title}"
            day = hand_marks.stamp(today or date.today())
            if one.dealt.value == answers.PEAK:
                # PEAK (U1126): the mark alone, by ``tag peak``'s own peak move.
                peak = peak_band(declared, truth.genre) if truth.genre else None
                if not truth.genre:
                    planned.append(replace(one, answer=plan.KEPT, why=NO_GENRE))
                elif peak is None:
                    planned.append(replace(one, answer=plan.KEPT, why=NO_SPLIT))
                elif not peak:
                    planned.append(replace(one, answer=plan.KEPT, why=NO_PEAK))
                elif peaked:
                    planned.append(replace(one, answer=plan.NO_EFFECT, why=IN_PEAK))
                    # No day: the mark the file carries stays as it is.
                    agreed.append(_Agreed(one, peak, mirror_edits.PeakMove(
                        content_id=one.content_id, shown=shown, path=path, truth=truth,
                        mark=True, hand="", marked=peaked,
                    )))
                else:
                    planned.append(one)
                    marking[one.arrival] = mirror_edits.PeakMove(
                        content_id=one.content_id, shown=shown, path=path, truth=truth,
                        mark=True, hand=day, marked=peaked,
                    )
                continue
            place = band_place(declared, truth.genre, one.dealt.value) if truth.genre else None
            if not truth.genre:
                planned.append(replace(one, answer=plan.KEPT, why=NO_GENRE))
                continue
            if place is None:
                planned.append(replace(one, answer=plan.KEPT, why=NO_SPLIT))
                continue
            move = mirror_edits.BandMove(
                content_id=one.content_id, shown=shown,
                path=path, truth=truth, folder=place[0], playlist=place[1],
                hand=day, peak_was=peaked,
            )
            if (
                mark and not peaked
                and deal_cli.energy_of(declared, truth.genre, truth.energy)[0] == one.dealt.value
            ):
                planned.append(replace(one, answer=plan.NO_EFFECT, why=IN_BAND))
                agreed.append(_Agreed(one, place[1], move))
            else:
                planned.append(one)
                asked[one.arrival] = move
    moves = _held_elsewhere(cfg, db, declared, registry, agreed, voiced)
    planned = [replace(one, answer=ENERGY, why="") if one.arrival in moves else one for one in planned]
    if not asked and not marking:
        return EnergyPlan(answers=tuple(planned), replaced=gone, moves=moves)
    try:
        changes = _changes(cfg, db, declared, registry, [*asked.values(), *marking.values()], voiced)
    except CratekitError:
        return EnergyPlan(
            answers=tuple(
                replace(one, answer=plan.LEFT, why=NO_TREE) if one.arrival in asked or one.arrival in marking
                else one
                for one in planned
            ),
            replaced=gone,
            moves=moves,
        )
    answered: list[plan.Planned] = []
    for one in planned:
        moving = one.arrival in asked or one.arrival in marking
        change = changes.get(one.content_id) if moving else None
        if moving and change is None:
            answered.append(replace(one, answer=plan.KEPT, why=NO_LEVEL))
            continue
        unreached = _unreached(change, asked.get(one.arrival))
        if unreached:
            # A MARK SET OR TAKEN OFF WHOSE PLACE CANNOT BE REACHED WAITS (U1126), as
            # ``tag peak`` leaves such a row whole: the track is never taken out of
            # Peak in its own genre's folder with nowhere to go. The place is named.
            answered.append(replace(one, answer=plan.LEFT, why=f"{UNREACHED}: {', '.join(unreached)}"))
            continue
        if change is not None:
            moves[one.arrival] = change
        answered.append(one)
    return EnergyPlan(answers=tuple(answered), replaced=gone, moves=moves)


def _changes(
    cfg: config.Config, db: Any, declared: taxonomy.Taxonomy, registry: tree_registry.Registry,
    asked: Iterable[mirror_edits.BandMove | mirror_edits.PeakMove], voiced: vocals.VocalPlan | None,
) -> dict[str, mirror_edits.Change | None]:
    """Each move as ``mirror-edits``' own change, by row. Raises the refusal of the routing tree,
    and of the vocal calibration where a band is chosen."""
    every = list(asked)
    bands = [one for one in every if isinstance(one, mirror_edits.BandMove)]
    peaks = [one for one in every if isinstance(one, mirror_edits.PeakMove)]
    found: dict[str, mirror_edits.Change | None] = {}
    if bands:
        threshold = metadata_cli.load_vocal_threshold(cfg)
        found.update(mirror_edits.plan_band_moves(
            db, declared, registry, bands, threshold, voxed=_voxed(voiced),
        ))
    if peaks:
        found.update(mirror_edits.plan_peak_moves(db, declared, registry, peaks))
    return found


class _Agreed(NamedTuple):
    """An answer the file already agrees with, the playlist it names, and its move."""

    one: plan.Planned
    chosen: str
    move: mirror_edits.BandMove | mirror_edits.PeakMove


def _held_elsewhere(
    cfg: config.Config, db: Any, declared: taxonomy.Taxonomy, registry: tree_registry.Registry,
    agreed: Sequence[_Agreed], voiced: vocals.VocalPlan | None,
) -> dict[int, mirror_edits.Change]:
    """The change of each answer the file already agrees with whose track another band playlist
    of its genre's own folder held when it was answered (R-2415), by arrival.

    THE MEMBERSHIP A PERSON SEES DECIDES, never the file alone: Sift says ``now`` from the
    folder of the row's genre (R-3329), the file's own wherever the two agree. An answer
    of no effect waits on, so one older than any place the move would leave, in whatever
    folder, or beside one of no known time, moves nothing: the person put it there since.
    A chosen playlist not in the tree or there twice moves nothing either, nor does a
    tree or a calibration that cannot be read, apart from the pass's other answers,
    which are planned as ever.
    """
    if not agreed:
        return {}
    try:
        changes = _changes(cfg, db, declared, registry, [each.move for each in agreed], voiced)
    except CratekitError:
        return {}
    found: dict[int, mirror_edits.Change] = {}
    times: dict[str, dict[str, str]] = {}
    for one, chosen, move in agreed:
        change = changes.get(one.content_id)
        bucket_id = routing.resolve_bucket(declared, move.truth.genre).bucket_id
        folder = declared.bucket(bucket_id).display
        if change is None or f"{folder} / {chosen}" in change.missing:
            continue
        bands = mirror_edits.band_places(declared, bucket_id).values()
        if not any(held == folder and name in bands for _pid, held, name in change.leave):
            continue
        since = []
        for pid, _folder, _name in change.leave:
            if pid not in times:
                times[pid] = account_mirror.membership_times(db, pid)
            since.append(edits.moment(times[pid].get(one.content_id, "")))
        answered = favourites.swiped_at(one.dealt)
        if all(at is not None and at <= answered for at in since):
            found[one.arrival] = change
    return found


def _unreached(
    change: mirror_edits.Change | None, asked: mirror_edits.BandMove | None
) -> tuple[str, ...]:
    """The place a change that sets or takes off a Peak mark cannot reach, or none (U1126).

    A peak move names only band places of the folders that file the track, so any
    it misses is its own. A band chosen for a marked file waits only for the band
    chosen: another place the refile names and the tree lacks, a second genre's
    folder say, is said on the screen as for any band, and the answer is written,
    the track leaving that folder's Peak playlist with nowhere there to go.
    """
    if change is None or change.peak is None:
        return ()
    if asked is None:
        return change.missing
    wanted = f"{asked.folder} / {asked.playlist}"
    return (wanted,) if wanted in change.missing else ()


def _voxed(voiced: vocals.VocalPlan | None) -> dict[str, bool]:
    """Each row whose vox My Tag the vocals plan adds (True) or takes off (False) on this pass."""
    if voiced is None:
        return {}
    vox = metadata_cli.VALUE_VOX
    return {
        **{cid: False for cid, values in voiced.removes.items() if vox in values},
        **{cid: True for cid, values in voiced.adds.items() if vox in values},
    }


@dataclass(frozen=True, slots=True)
class EnergiesWritten:
    """What the pass's band moves did: the answers applied, those still waiting, and the session."""

    applied: tuple[plan.Planned, ...] = ()
    unwritten: tuple[plan.Planned, ...] = ()
    session_id: str = ""
    left: int = 0
    joined: int = 0


def apply_energies(
    cfg: config.Config, db: Any, planned: EnergyPlan, *, declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
) -> EnergiesWritten:
    """Write each band move on this handle through ``mirror-edits``' writer, and read it back.

    THE CALLER TOOK THE PLAN AGAIN ON THIS HANDLE and refused a moved digest. A
    file that did not take keeps its row and memberships, and its answer waits.
    """
    if not planned.writes:
        return EnergiesWritten()
    changes = tuple(planned.moves[one.arrival] for one in planned.placed)
    done = mirror_edits.write(
        cfg, db, mirror_edits.Planned(changes=changes), tree_id=declared.tree.id, registry=registry,
        workflow=WORKFLOW,
    )
    took = frozenset(done.tagged)
    return EnergiesWritten(
        applied=tuple(one for one in planned.placed if one.content_id in took),
        unwritten=tuple(one for one in planned.placed if one.content_id not in took),
        session_id=done.session_id,
        left=done.left,
        joined=done.joined,
    )


def said(planned: EnergyPlan) -> Mapping[int, str]:
    """Each written answer's level and the band playlists it leaves and joins, for the screen."""
    shown: dict[int, str] = {}
    for one in planned.placed:
        change = planned.moves[one.arrival]
        moves = [f"leaves {folder} / {name}" for _pid, folder, name in change.leave]
        moves += [f"joins {folder} / {name}" for _pid, folder, name in change.join]
        # A marked file's Peak playlist its folder lacked (U1125), made and joined.
        moves += [f"joins {folder} / {name}, made for it" for _fid, folder, name in change.make]
        # A place routing files it into that the tree does not hold is said (U1125).
        moves += [f"not in the tree yet: {one}" for one in change.missing]
        level = change.energy_was if change.energy_was is not None else "none"
        if change.outcome == mirror_edits.PEAK:
            # NAMED APART (U1126): a Peak answer writes the mark, never the level.
            head = f"marked Peak by hand, energy {level} kept"
        else:
            head = f"energy {level} to {change.energy}, marked set by hand" + (
                ", the Peak mark taken off" if change.peak is False else ""
            )
        shown[one.arrival] = head + (f", {', '.join(moves)}" if moves else "")
    return shown


__all__ = [
    "ENERGY", "EnergiesWritten", "EnergyPlan", "FIELD", "GENRE_TOO", "IN_BAND", "IN_PEAK", "NO_GENRE",
    "NO_LEVEL", "NO_PEAK", "NO_SPLIT", "NO_TREE", "PEAK_FIELD", "REPLACED", "UNREACHED", "UNREADABLE",
    "WORKFLOW", "apply_energies", "band_place", "identity", "peak_band", "plan_energies", "replaced",
    "said", "waiting",
]
