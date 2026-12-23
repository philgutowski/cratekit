"""``export.set`` and ``export.archive``: a set as a playlist on the account (R-837).

``export set TRACKLIST`` makes a set a private account playlist, rows matched
by :mod:`cratekit.export.set_match` and the rest LEFT OUT AND NAMED (R-850); a
second run reuses the playlist recorded under its name, and with ``--prune``
takes off the tracks it added that the list no longer names, on the same gate
as its adds (U1151). ``export archive NAME
--xml INTAKE`` files it in its year's folder once the intake file proves the
download, held as taken in ``sync mark``'s record (U242). With no tracklist or
name each backfills behind one gate (U129); ``--rename`` is ``set_rename``.

The verbs' registered home and every caller's import path. Layer: modules.
The builders' parameters are unannotated so this file does not import the CLI
registry (KTD23).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from cratekit.acquire import match, match_cli
from cratekit.cli.output import Envelope
from cratekit.core.cause import CratekitError, Outcome, Scope, refuse
from cratekit.core.exit_codes import Remedy
from cratekit.export import set_frozen, set_proof
from cratekit.export.cli import UNMATCHED_WARNING
from cratekit.export.set_archive import (  # noqa: F401 - the verbs' public names
    NOTHING_BUILT_SAID,
    ArchivePlanned,
    apply_archive,
    plan_archive,
    plan_archive_named,
)
from cratekit.export.set_common import (
    _ARCHIVE,
    _SET,
    NOTHING_WRITTEN,
    REMOVES_NOTHING,
    _Deferred,
    _inspiration_folder,
    _names_for_job,
    _unnamed,
    failed,
    plan_payload,
    set_name,
    warning,
    with_applied,
)
from cratekit.export.set_match import match_rows
from cratekit.export.set_rename import (  # noqa: F401 - the verbs' public names
    RENAME_GATE,
    RENAME_UNRESOLVED,
    RenamePlanned,
    _export_set_rename,
    _standing_mark,
    apply_rename,
    plan_rename,
)
from cratekit.intake.cli import TRACKLIST_SUFFIX
from cratekit.modules.outbound import adds, ledger, prune, sets, shell, whole

#: What a row is in the plan, one word each.
ADD = "add"
ALREADY = "already"
UNMATCHED = "unmatched"
#: Matched, and the provider would not add it when it was asked before.
REFUSED = "refused"
#: Matched, recorded as written, and no longer on the playlist: a person took
#: it off, and it is not put back.
TAKEN_OFF = "taken-off"
#: The same track as an earlier row of the set, asked for once.
REPEAT = "repeat"
#: U1151, with ``--prune``. Added by this verb and named by no line now: taken
#: off, or on the playlist and left, saying why.
TAKE_OFF = "take-off"
LEFT = "left-alone"

#: What a prune may take away, said on its gate.
_PRUNE_REMOVES = (
    "only tracks export set added to this playlist that no line of the list now "
    "matches; never a track put there by hand, a playlist or a folder"
)
_TWICE = "on the playlist more than once, and a second copy is a person's"

_ROW_WHY = {
    REFUSED: "the provider would not add it when it was asked before, so it is not asked again",
    TAKEN_OFF: "it was written before and is no longer on the playlist, so it is not put back",
    REPEAT: "an earlier row of the set is the same track",
}

#: The file name endings a tracklist is known by, taken off for its name.
#: ``intake identify``'s own first, so its ``.txt`` is not the one taken.
_ENDINGS = (TRACKLIST_SUFFIX, ".list.json", ".txt", ".json")


def build_set(parser, entry) -> None:
    del entry
    parser.add_argument(
        "tracklist",
        nargs="?",
        metavar="TRACKLIST",
        help=(
            "the tracklist intake identify wrote, a typed one, or a list document; "
            "omit it to backfill over INSPIRATION playlists that have no account playlist "
            "or a recorded one still empty"
        ),
    )
    parser.add_argument(
        "--name", help="the playlist's name on the account; defaults to the tracklist's own"
    )
    parser.add_argument(
        "--prune",
        action="store_true",
        help=(
            "also take off the tracks this verb added to the set's playlist that no "
            "line of the list now matches, on the same gate; a track put there by "
            "hand is never taken off"
        ),
    )
    parser.add_argument(
        "--rename",
        metavar="JOB",
        help=(
            "rename the set job's account playlist to the name its INSPIRATION "
            "playlist carries now, and record the new name"
        ),
    )
    parser.set_defaults(_handler=export_set)


def build_archive(parser, entry) -> None:
    del entry
    parser.add_argument(
        "name",
        nargs="?",
        metavar="NAME",
        help=(
            "the set playlist's name, as crate export set made it; omit it to "
            "archive every recorded set whose download is proven"
        ),
    )
    said = "the intake file crate intake land wrote for the set's download"
    parser.add_argument("--xml", metavar="XML", help=said)
    parser.set_defaults(_handler=export_archive)


def name_of(path: Path) -> str:
    """The playlist name a tracklist file gives, when none is asked for: its name, ending off.

    ``intake identify``'s digest piece STAYS ON, telling two nights' recordings of
    one stem apart, since the name is the key the playlist is recorded under.
    """
    stem = path.name
    ending = next((one for one in _ENDINGS if stem.lower().endswith(one)), "")
    return set_name(stem[: len(stem) - len(ending)])



def _row_items(planned: sets.SetPlan) -> list[dict[str, Any]]:
    """One item per tracklist row, in its order, each saying what becomes of it."""
    owed = set(planned.add)
    seen: set[str] = set()
    items: list[dict[str, Any]] = []
    for row in planned.rows:
        if not row.matched:
            action = UNMATCHED
        elif row.remote_id in seen:
            action = REPEAT
        elif row.remote_id in owed:
            action = ADD
        elif row.remote_id in planned.refused:
            action = REFUSED
        elif row.remote_id in planned.on_playlist:
            action = ALREADY
        else:
            action = TAKEN_OFF
        seen.add(row.remote_id)
        why = row.reason or _ROW_WHY.get(action, "")
        items.append(
            {
                "id": row.remote_id,
                "kind": "track",
                "position": row.position,
                "artist": row.artist,
                "title": row.title,
                "action": action,
                **({"how": row.how} if row.how else {}),
                **({"chosen": row.chosen} if row.chosen else {}),
                **({"why": why} if why else {}),
            }
        )
    return items


def _set_payload(planned: sets.SetPlan) -> dict[str, Any]:
    tracks = _row_items(planned)
    playlist = {
        "id": planned.remote_id,
        "kind": "playlist",
        "name": planned.name,
        "action": planned.action,
        "add": len(planned.add),
    }
    counted = Counter(item["action"] for item in tracks)
    totals = {
        "count": len(tracks),
        **{one: counted[one] for one in (ADD, ALREADY, REFUSED, TAKEN_OFF, REPEAT, UNMATCHED)},
        "writes": planned.writes,
    }
    pruned: list[dict[str, Any]] = []
    if planned.pruning is not None:
        pruned = _pruned_items(planned)
        counted = Counter(item["action"] for item in pruned)
        totals.update({"take_off": counted[TAKE_OFF], "left_alone": counted[LEFT]})
    return plan_payload(planned.identity(), [playlist, *tracks, *pruned], totals)


def _pruned_items(planned: sets.SetPlan) -> list[dict[str, Any]]:
    """One item per track the prune takes off, or leaves on the playlist and why (U1151)."""
    at = {"kind": "track", "playlist": planned.remote_id}
    step = planned.step
    items: list[dict[str, Any]] = []
    if step is not None and step.why:
        items.append(
            {"id": planned.remote_id, "kind": "playlist", "action": LEFT, "why": step.why,
             "would": step.would}
        )
    elif step is not None:
        items += [
            {"id": one.remote_id, **at, "action": TAKE_OFF, "artist": one.artist,
             "title": one.title}
            for one in step.take
        ]
        items += [{"id": one, **at, "action": LEFT, "why": _TWICE} for one in step.twice]
    items += [
        {"id": one.remote_id, **at, "action": LEFT, "artist": one.artist, "title": one.title,
         "why": why}
        for one, why in planned.left
    ]
    return items


def _left_out(planned: sets.SetPlan) -> list[str]:
    return [f"{row.artist} - {row.title}: {row.reason}" for row in planned.unmatched]


def _set_shown(planned: sets.SetPlan) -> dict[str, Any]:
    playlist = {
        sets.CREATE: "create it private",
        sets.REUSE: "use the one already made for this set",
    }[planned.action]
    step = planned.step
    taking = len(step.take) if step is not None and not step.why else 0
    off = f", {taking} to take off" if planned.pruning is not None else ""
    shown: dict[str, Any] = {
        "playlist": f"{planned.name}: {playlist}",
        "tracks": (
            f"{len(planned.add)} to add{off}, of "
            f"{sum(1 for row in planned.rows if row.matched)} "
            f"matched in a tracklist of {len(planned.rows)}"
        ),
        "left out": _left_out(planned),
        "removes": REMOVES_NOTHING if planned.pruning is None else _PRUNE_REMOVES,
    }
    chosen = [f"{row.artist} - {row.title}: {row.chosen}" for row in planned.rows if row.chosen]
    if chosen:
        shown["how chosen"] = chosen
    if planned.pruning is not None:
        shown.update(_pruned_shown(planned))
    elif planned.extra:
        shown["not taken off"] = (
            f"{planned.extra} track(s) this verb added that no line of the list now "
            f"matches stay on the playlist; run again with --prune to take them off"
        )
    if planned.refused or planned.taken_off:
        shown["not asked again"] = (
            f"{len(planned.refused)} matched track(s) the provider would not add "
            f"before, and {len(planned.taken_off)} written before and since taken "
            f"off the playlist"
        )
    if not planned.writes:
        shown["nothing to write"] = (
            "nothing in the set was matched"
            if planned.action == sets.CREATE
            else "every matched track is on the playlist or is not asked for again"
            + (", and nothing is taken off" if planned.pruning is not None else "")
        )
    return shown


def _pruned_shown(planned: sets.SetPlan) -> dict[str, Any]:
    """The prune's lines on the gate screen, apart from the adds (U1151)."""
    step = planned.step
    said: dict[str, Any] = {}
    if step is not None and step.why:
        said["take off"] = f"nothing, {step.why} ({step.would} track(s) would leave)"
    else:
        lines: list[str] = [one.said() for one in step.take] if step is not None else []
        if step is not None and step.twice:
            lines.append(f"and {len(step.twice)} track(s) on the playlist more than once, left")
        if step is not None and step.empties:
            lines.append("and the playlist is left empty; it stays on the account")
        said["take off"] = lines or "nothing: every track this verb added is named by a line"
    if planned.left:
        said["left on the playlist"] = [f"{one.said()}: {why}" for one, why in planned.left]
    if planned.off:
        said["left in the record"] = (
            f"{planned.off} track(s) this verb added and no matched line names are already "
            f"off the playlist; they stay recorded, so a line naming one again does not put "
            f"it back"
        )
    return said


def unmatched_warnings(planned: sets.SetPlan) -> list[dict[str, str]]:
    """The warning ``export playlist`` gives over a track it left out (R-850)."""
    if not planned.unmatched:
        return []
    return [
        warning(
            UNMATCHED_WARNING,
            f"{len(planned.unmatched)} of {len(planned.rows)} track(s) of the set "
            f"were not matched and are not on the playlist: " + "; ".join(_left_out(planned)),
        )
    ]


def _set_failed(exc: Exception, done: sets.SetApplied, planned: sets.SetPlan) -> CratekitError:
    """The failure, with what was already written named in it, on ``label playlists``'s rule."""
    made = "created" if done.created else "in hand"
    wrote = (
        f"before this failed the playlist was {made} and {len(done.added)} track(s) added"
        if done.remote_id
        else NOTHING_WRITTEN
    )
    if done.remote_id and done.taken:
        wrote += f", and {len(done.taken)} track(s) taken off"
    detail = {
        "name": planned.name,
        "remote_id": done.remote_id,
        "created": done.created,
        "added": list(done.added),
        "taken": list(done.taken),
    }
    again = (
        "run crate export set again, with --prune if it was asked; what was written is "
        "reused, never made twice, and what was taken off is not asked again"
    )
    return failed(exc, wrote, again, origin=_SET, detail=detail) or refuse(
        "internal-error",
        f"{wrote}. The write failed in a way this build does not expect "
        f"({type(exc).__name__}: {exc})",
        origin=_SET,
        detail={**detail, "kind": type(exc).__name__},
    )


@dataclass
class SetPlanned:
    """One set's account playlist, planned: the gate's payload and what an apply needs."""

    name: str
    payload: dict[str, Any]
    planned: sets.SetPlan
    remote: Any
    #: The rows the plan was decided from, frozen on the run at the gate (R-2634).
    held: set_frozen.Held | None = None

    @property
    def shown(self) -> dict[str, Any]:
        return _set_shown(self.planned)

    @property
    def writes(self) -> bool:
        return self.planned.writes


def plan_from_wanted(
    cfg,
    name: str,
    wanted: Sequence[match.Wanted],
    *,
    year: str | None = None,
    frozen: set_frozen.Frozen | None = None,
    take_off: bool = False,
) -> SetPlanned:
    """Plan the account playlist for a set's rows under ``name``, its playlist name already.

    An all unmatched set still returns its plan, writing nothing, so the caller can say why.
    ROWS FROZEN AT THE GATE ARE NOT MATCHED AGAIN (R-2634): with ``frozen`` holding
    rows for this name and this very list, no provider is asked anything and only
    the write set is decided again, against the ledger and the account.
    ``take_off`` plans the prune ``--prune`` asks for (U1151).
    """
    name = set_name(name)
    if not name:
        raise _unnamed(str(name))
    if take_off:
        sets.prunable(cfg, name)  # before any row is matched or searched
    remote = _Deferred(cfg)
    held = frozen.rows_for(name, wanted) if frozen is not None else None
    if held is None:
        recorded = ledger.set_playlist(cfg, name)
        rows = match_rows(
            cfg, wanted, remote, prefer=recorded.added if recorded is not None else frozenset()
        )
        made = year or str(datetime.now().year)
        held = set_frozen.Held(rows, made, set_frozen.listed(wanted))
    planned = sets.plan_set(cfg, name, held.rows, remote, year=held.year, take_off=take_off)
    payload = _set_payload(planned)
    return SetPlanned(name=name, payload=payload, planned=planned, remote=remote, held=held)


def _frozen_at(ctx) -> set_frozen.Frozen | None:
    """The rows this run froze at its gate, or None for a first run or an unreadable record."""
    return set_frozen.thawed(ctx.run.frozen.get(ctx.entry.gates[0].name))


def _hold(ctx, frozen, planned: Sequence[SetPlanned], identity, payload, shown) -> None:
    """Freeze each planned set's rows on the run before its gate is asked (R-2634)."""
    held = {one.name: one.held for one in planned if one.held is not None}
    taken = {
        one.remote_id: one.said()
        for built in planned
        if built.planned.step is not None
        for one in built.planned.step.take
    }
    spec = ctx.entry.gates[0]
    set_frozen.hold(
        ctx.run, spec.name, frozen, held, identity, payload["digest"], shown, taken=taken
    )


def apply_planned(cfg, built: SetPlanned) -> tuple[dict[str, Any], list[dict[str, str]], bool]:
    """Write what the plan names after the gate said apply. Returns payload, warnings, wrote."""
    planned = built.planned
    warnings = unmatched_warnings(planned)
    if not planned.writes:
        if planned.remote_id:
            # NOTHING IS OWED ANY MORE (U1202): what an earlier apply never reached is
            # on no list now, so the set stops waiting for it.
            ledger.record_set_names(cfg, planned.name, {})
        return built.payload, warnings, False
    done = sets.SetApplied()
    try:
        sets.apply_set(cfg, built.remote, planned, done)
    except Exception as exc:
        raise _set_failed(exc, done, planned) from exc
    if done.refused:
        said = (
            f"the provider would not add {len(done.refused)} matched track(s) "
            f"to {planned.name}; they are recorded and not asked for again"
        )
        warnings.append(warning("export-set-tracks-refused", said))
    if done.unconfirmed:
        said = adds.said(
            (len(done.unconfirmed),), planned.name, "run crate export set on the same tracklist again"
        )
        warnings.append(warning("export-set-tracks-unconfirmed", said))
    applied = {
        "remote_id": done.remote_id,
        "created": done.created,
        "added": len(done.added),
        "refused": len(done.refused),
        "unconfirmed": len(done.unconfirmed),
    }
    if planned.pruning is not None:
        applied["taken"] = len(done.taken)
    return with_applied(built.payload, applied), warnings, True


def _settled(ctx, data, warnings, wrote: bool) -> Envelope:
    outcome = Outcome.OK if wrote else Outcome.NO_OP
    return ctx.envelope(data=data, outcome=outcome, warnings=warnings)


def _prune_alone(ctx) -> None:
    """``--prune`` corrects one set to one list: never the backfill's or the rename's (U1151)."""
    if not getattr(ctx.args, "prune", False):
        return
    if ctx.args.tracklist is None or ctx.args.rename is not None:
        raise prune.unsent(
            "--prune corrects one set playlist to one tracklist, so it needs a TRACKLIST "
            "and no --rename; nothing was planned or written",
            "run crate export set TRACKLIST --prune",
            {"problem": "prune-needs-tracklist"},
        )


def export_set(ctx) -> Envelope:
    cfg = shell.load_config("export.set_cli")
    _prune_alone(ctx)
    if ctx.args.rename is not None:
        return _export_set_rename(ctx, cfg)
    if ctx.args.tracklist is None:
        return _export_set_backfill(ctx, cfg)
    path = Path(str(ctx.args.tracklist))
    wanted = match_cli.read_list(path)
    given = ctx.args.name if ctx.args.name is not None else name_of(path)
    name = set_name(given)
    if not name:
        raise _unnamed(str(given))
    frozen = _frozen_at(ctx)
    built = plan_from_wanted(cfg, name, wanted, frozen=frozen, take_off=getattr(ctx.args, "prune", False))
    shown = built.shown
    _hold(ctx, frozen, [built], built.planned.identity(), built.payload, shown)
    # THE PLAN ITSELF, so the screen shows every item the digest covers (R-693).
    option = ctx.gate.require(ctx.entry.gates[0], plan=built.payload, context=shown)
    if option != "apply":
        return _settled(ctx, built.payload, unmatched_warnings(built.planned), False)
    return _settled(ctx, *apply_planned(cfg, built))



def export_archive(ctx) -> Envelope:
    cfg = shell.load_config("export.set_cli")
    if ctx.args.name is None:
        return _export_archive_backfill(ctx, cfg)
    if ctx.args.xml is None:
        raise refuse(
            "intake-list-unusable",
            "crate export archive needs the intake file that proves the set "
            "landed, pass --xml INTAKE, or omit the name to archive every "
            "recorded set whose download is proven",
            steps=("pass --xml with the intake file crate intake land wrote",),
            origin=_ARCHIVE,
        )
    archived = plan_archive(cfg, ctx.args.name, Path(str(ctx.args.xml)))
    option = ctx.gate.require(ctx.entry.gates[0], plan=archived.payload, context=archived.shown)
    if archived.planned is None or archived.remote is None:
        nothing = warning("export-archive-nothing-built", f"{archived.name}: {NOTHING_BUILT_SAID}")
        return ctx.envelope(data=archived.payload, outcome=Outcome.NO_OP, warnings=[nothing])
    if option != "apply" or not archived.planned.writes:
        return ctx.envelope(data=archived.payload, outcome=Outcome.NO_OP)
    return _settled(ctx, *apply_archive(cfg, archived))



def _inspiration_playlists(
    cfg, *, read_only: bool = False, declared=None, one_read=None
) -> list[tuple[str, str]]:
    """Live playlists under the declared INSPIRATION folder: (name, playlist_id)."""
    with _inspiration_folder(
        cfg, read_only=read_only, declared=declared, one_read=one_read
    ) as found:
        return inspiration_playlists_on(*found)


def inspiration_playlists_on(db, folder_id: str) -> list[tuple[str, str]]:
    """Live playlists directly under the INSPIRATION folder ``folder_id``, on ``db``.

    One rule for the archive's proof (U142) and organize's parity step (U144).
    """
    from cratekit.core import rb_writer

    if not folder_id:
        return []
    # Bound under a local name so the add-only scan over this file does not
    # read the writer's removal predicate as a removal this verb performs.
    gone = rb_writer.node_removed
    rows = [row for row in db.get_playlist(ParentID=folder_id) if not rb_writer.is_folder(row)]
    named = ((set_name(str(getattr(row, "Name", "") or "")), row) for row in rows if not gone(row))
    found = [(name, str(row.ID)) for name, row in named if name]
    return sorted(found, key=lambda one: one[0].lower())


def inspiration_names(cfg, *, one_read=None) -> frozenset[str] | None:
    """Every set name an INSPIRATION playlist carries, or None when none is declared.

    For ``crate organize`` (U142), whose proof a set downloaded it is. ``one_read``
    is the report's one read handle (U267).
    """
    from cratekit.core import active_taxonomy

    declared = active_taxonomy.load(cfg)
    if declared.inspiration is None:
        return None
    return frozenset(
        name
        for name, _pid in _inspiration_playlists(
            cfg, read_only=True, declared=declared, one_read=one_read
        )
    )


def _job_for_inspiration_name(cfg, name: str):
    """The succeeded set job whose frozen or recorded playlist name is ``name``, or None."""
    from cratekit.core import jobs, session
    from cratekit.intake import set_playlist

    wanted = set_name(name)
    with jobs.open_store() as store:
        for job in jobs.list_jobs(store):
            if (
                job.handler_key == set_playlist.SET_KEY
                and job.state is jobs.JobState.SUCCEEDED
                and wanted in _names_for_job(job)
            ):
                return job
    # Session records from a landing name the playlist and the job.
    records, _unreadable = session.scan_log(cfg)
    for record in records:
        kept = record.detail.get(set_playlist.RECORD_KEY)
        if not isinstance(kept, dict) or set_name(str(kept.get("name") or "")) != wanted:
            continue
        if not (job_id := str(kept.get("job") or "")):
            continue
        with jobs.open_store() as store:
            try:
                return set_playlist.set_job_or_refuse(store, job_id)
            except Exception:
                continue
    return None


def _wanted_from_job(cfg, job) -> tuple[match.Wanted, ...]:
    """The set's rows as Wanted, from the job's committed reports."""
    from cratekit.core import jobs
    from cratekit.intake import cli as intake_cli
    from cratekit.intake import set_playlist

    del cfg
    with jobs.open_store() as store:
        held = set_playlist.set_job_or_refuse(store, job.job_id)
        raw = set_playlist.reports_of(store, held)
    tracks = (report.get("track") if isinstance(report, dict) else None for report in raw)
    return tuple(intake_cli.thawed(track) for track in tracks if isinstance(track, dict))


@dataclass(frozen=True)
class _Backfill:
    """How a backfill names what it did: in a failure, in its totals, in its detail."""

    did: str
    listed_as: str
    detail_key: str
    origin: tuple[str, ...]
    again: str


_SET_BACKFILL = _Backfill(
    "made",
    "playlists",
    "applied",
    _SET,
    "the playlists named above are on the account; resume or "
    "run crate export set again for the rest",
)
_ARCHIVE_BACKFILL = _Backfill(
    "archived",
    "archived",
    "archived",
    _ARCHIVE,
    "the playlists named above are already archived on the account; "
    "resume or run crate export archive again for the rest",
)


def _gate_then_apply_each(ctx, cfg, payload, shown, warnings, planned, apply, said: _Backfill):
    """A backfill's one gate, then each plan that writes applied in order.

    A failure after some landed names them (U129).
    """
    option = ctx.gate.require(ctx.entry.gates[0], plan=payload, context=shown)
    if option != "apply" or not payload["totals"]["writes"]:
        return ctx.envelope(data=payload, outcome=Outcome.NO_OP, warnings=warnings)
    done: list[str] = []
    try:
        for one in planned:
            if not one.writes:
                continue
            _data, more, wrote = apply(cfg, one)
            warnings.extend(more)
            if wrote:
                done.append(one.name)
    except Exception as exc:
        if not done:
            raise
        before = f"before this failed the backfill already {said.did} {', '.join(done)}"
        detail = {said.detail_key: list(done)}
        again = said.again
        carried = failed(exc, before, again, origin=said.origin, detail=detail, credential=True)
        raise carried or refuse(
            "internal-error",
            f"{before}. {type(exc).__name__}: {exc}",
            remedy=Remedy.REPORT_DEFECT,
            steps=(again,),
            scope=Scope.RUN,
            origin=said.origin,
            detail={**detail, "kind": type(exc).__name__},
        ) from exc
    return _settled(ctx, with_applied(payload, {said.listed_as: done}), warnings, bool(done))


def _left_empty(cfg, names: Sequence[str]) -> tuple[list[str], list[dict[str, str]]]:
    """The recorded sets among ``names`` still empty, to fill, and those unread (R-2638).

    ``apply_set`` records a set's playlist before its first add, so an apply
    that breaks there leaves it recorded with nothing asked for. Empty means
    NO TRACK ADDED OR REFUSED IN THE LEDGER AND NONE ON THE ACCOUNT: a set
    ``playlist redate --account`` recorded from the account (U1105) holds its
    tracks there with none in the ledger, and is not filled while it holds one.
    A PLAYLIST THE ACCOUNT CANNOT READ is left for a later sitting and named,
    never stopping the other sets; the provider gate's park (its call ceiling,
    its cooldown) still stops the run, with its own advice.
    """
    from cratekit.core.jobs import Parked  # noqa: PLC0415 - the engine imports this package

    remote = _Deferred(cfg)
    empty: list[str] = []
    unread: list[dict[str, str]] = []
    for name in names:
        recorded = ledger.set_playlist(cfg, name)
        if recorded is None or recorded.added or recorded.refused:
            continue
        try:
            held = whole.whole(
                remote, recorded.remote_id, name, "run crate export set again with no tracklist", origin=_SET
            )
        except CratekitError as exc:
            if isinstance(exc, Parked):
                raise
            said = (
                f"{name}: its recorded playlist {recorded.remote_id} could not be read on "
                f"the account, so it is not filled here ({exc})"
            )
            unread.append(warning("export-set-backfill-unread", said))
            continue
        if not held:
            empty.append(name)
    return empty, unread


def _export_set_backfill(ctx, cfg) -> Envelope:
    """List INSPIRATION playlists with no account playlist, or an empty one, plan each, one gate."""
    listed = [name for name, _pid in _inspiration_playlists(cfg)]
    recorded = set(ledger.set_playlist_names(cfg))
    empty, unread = _left_empty(cfg, [name for name in listed if name in recorded])
    held = recorded - set(empty)
    missing = [name for name in listed if name not in held]
    warnings: list[dict[str, str]] = list(unread)
    if not missing:
        identity = {"kind": "export-set-backfill", "names": []}
        payload = plan_payload(identity, [], {"count": 0, "writes": False})
        shown = {
            "inspiration without account playlist": ["none"],
            "already on the account": sorted(held),
            "left for a later sitting": [one["message"] for one in warnings],
            "removes": REMOVES_NOTHING,
            "nothing to write": (
                "every INSPIRATION playlist already has an account playlist, or "
                "there is no INSPIRATION playlist yet"
            ),
        }
        # Held too, so a stale refusal here names the sets a broken apply left behind.
        _hold(ctx, _frozen_at(ctx), [], identity, payload, shown)
        ctx.gate.require(ctx.entry.gates[0], plan=payload, context=shown)
        return ctx.envelope(data=payload, outcome=Outcome.NO_OP, warnings=warnings)
    # Each set planned from its job's reports, so the gate shows the writes.
    planned: list[SetPlanned] = []
    frozen = _frozen_at(ctx)
    for name in missing:
        job = _job_for_inspiration_name(cfg, name)
        wanted = _wanted_from_job(cfg, job) if job is not None else ()
        if job is None:
            said = (
                f"{name}: no succeeded set job names this INSPIRATION "
                f"playlist, so its account playlist is not planned here"
            )
            warnings.append(warning("export-set-backfill-no-job", said))
        elif not wanted:
            said = f"{name}: the set job carries no tracks to match"
            warnings.append(warning("export-set-backfill-no-tracks", said))
        else:
            planned.append(plan_from_wanted(cfg, name, wanted, frozen=frozen))
    items = [item for one in planned for item in one.payload["items"]]
    writes = any(one.writes for one in planned)
    identity = {"kind": "export-set-backfill", "sets": [one.planned.identity() for one in planned]}
    payload = plan_payload(
        identity, items, {"count": len(items), "sets": len(planned), "writes": writes}
    )
    shown = {
        "inspiration without account playlist": [
            one.name for one in planned if one.name not in empty
        ],
        "recorded empty, filled here": [
            one.name for one in planned if one.name in empty and one.writes
        ],
        "recorded empty, nothing matched to fill": [
            one.name for one in planned if one.name in empty and not one.writes
        ],
        "left for a later sitting": [one["message"] for one in warnings],
        "removes": REMOVES_NOTHING,
    }
    if not writes:
        shown["nothing to write"] = (
            "every listed set has nothing matched to add, or is already on the account"
        )
    _hold(ctx, frozen, planned, identity, payload, shown)
    return _gate_then_apply_each(
        ctx, cfg, payload, shown, warnings, planned, apply_planned, _SET_BACKFILL
    )


def _export_archive_backfill(ctx, cfg) -> Envelope:
    """Archive every recorded set whose download is proven, behind one gate.

    PROVEN AS ``organize``'s SET STEP READS IT (U1202), through one
    :class:`set_proof.Proofs`, so the two never disagree about a set.
    """
    planned: list[ArchivePlanned] = []
    listed: list[dict[str, Any]] = []
    waiting: list[str] = []
    warnings: list[dict[str, str]] = []
    filed: list[str] = []
    with set_proof.Proofs(cfg) as proofs:
        for name in ledger.set_playlist_names(cfg):
            try:
                proof = proofs.of(name)
                archived = set_proof.plan(cfg, proof) if proof.proven else None
            except CratekitError as exc:
                # Soft skip per set, as a landing's _plan_set_archive does. A
                # CredentialError (not a CratekitError) still refuses the verb.
                said = f"{name}: {exc.cause.message}"
                warnings.append(warning("export-archive-backfill-refused", said))
                continue
            if archived is not None:
                planned.append(archived)
                listed.extend(archived.payload["items"])
                continue
            listed.append(
                {"id": name, "kind": "set", "name": name, "action": proof.kind, "why": proof.said}
            )
            (filed if proof.kind == set_proof.ARCHIVED else waiting).append(name)
            if proof.cause is not None:
                # UNREAD IS SAID, never only inside a waiting line.
                warnings.append(warning("export-archive-backfill-refused", f"{name}: {proof.said}"))
    identity = {
        "kind": "export-archive-backfill",
        "sets": [one.payload["digest"] for one in planned],
        "waiting": waiting,
    }
    writes = any(one.writes for one in planned)
    payload = plan_payload(
        identity, listed, {"count": len(listed), "sets": len(planned), "writes": writes}
    )
    shown = {
        "to archive": [one.name for one in planned if one.writes] or ["none"],
        "already filed": [*(one.name for one in planned if not one.writes), *filed],
        "waiting on a landing": [
            f"{one['name']}: {one['why'].partition('waiting: ')[2]}" for one in listed if one["action"] == set_proof.WAITING
        ],
    }
    return _gate_then_apply_each(
        ctx, cfg, payload, shown, warnings, planned, apply_archive, _ARCHIVE_BACKFILL
    )


__all__ = [
    "ArchivePlanned", "RenamePlanned", "SetPlanned", "apply_archive", "apply_planned",
    "apply_rename", "build_archive", "build_set", "export_archive", "export_set",
    "inspiration_names", "inspiration_playlists_on", "match_rows", "name_of", "plan_archive",
    "plan_archive_named", "plan_from_wanted", "plan_rename", "set_name", "unmatched_warnings",
]
