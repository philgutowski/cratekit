"""``crate master``: level a recorded set and encode it, never touching the source.

The engine archives and verifies the source before the first ffmpeg pass; this
shell must not undermine that. No flag switches the archive off, and no output
path is composed here: the engine's own name builder is the only one, since a
second copy is how an in-place write arrives later.

``crate master split MASTER --cues FILE --event NAME`` (U1123) is read here as
a leading word of the recording list, since the registry has no verb that is
both a leaf and a group and ``master`` takes any number of parts. A split runs
in the foreground and reports on the ``diagnostic`` surface; its own flags on a
plain master, and a plain master's on a split, are refused rather than ignored.

There is no confirm gate. The ordinary path writes a new file and refuses
``output-exists``, so nothing is lost; ``--overwrite`` can lose the previous
master, but it is an act the person typed, and a gate would ask twice.

The work is a module level function over plain data, so it is drivable without
a configured machine and a job store. Builders take an untyped ``entry`` so this
file does not import the CLI registry (KTD23).

Layer: modules.
"""

from __future__ import annotations

import os
import shutil
import sqlite3
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from cratekit.cli import output
from cratekit.cli.output import Envelope, load_config
from cratekit.core import config, jobs
from cratekit.core.cause import CratekitError, refuse
from cratekit.modules.tools import master_split, mastering

#: Payload keys this build freezes, named once so the handler and the argv
#: builder cannot drift into a resume that does different work.
SOURCE = "source"
OUTPUT_DIR = "output_dir"
OVERWRITE = "overwrite"
#: Every part in the order named, the first also ``SOURCE``. Only when the
#: recording arrived in several files, so one file freezes the payload it always did.
PARTS = "parts"
#: Only when ``--lufs`` was given. Absent means the engine's default target, so
#: an old payload resumes as the run it was.
TARGET_LUFS = "target_lufs"
#: Only when ``--keep-silence`` was given: every byte of every part is joined,
#: dead air at the edges included (U1122). Absent is the cut, as before it.
KEEP_SILENCE = "keep_silence"

#: The origin of every refusal this shell raises.
_ORIGIN = ("master", "cli")

#: Where each item's engine report is kept under the queue root, so the drive
#: that finishes a job can say what was cut and what to hear (U1122): the
#: handler's own product is the master, and the report would otherwise be lost.
_REPORTS = jobs.Artifacts(final="master-reports", staging="master-reports-staging")


def build(parser, entry) -> None:
    """Declare the surface. ``entry`` is untyped so this layer does not name it."""
    del entry
    parser.add_argument(
        "recording",
        nargs="+",
        help="the set recording to master, as a path to a wav, aiff or flac file. "
        "A recording the player split into several files is named as every "
        "part, in order; they are joined in the order given and never sorted",
    )
    parser.add_argument(
        "--job", default=None, metavar="JOB_ID",
        help="continue the mastering already queued under this identifier",
    )
    parser.add_argument(
        "--output-dir", default=None, metavar="DIR",
        help="where the mastered file lands; beside the recording by default, and "
        "never over the recording itself under any value",
    )
    parser.add_argument(
        "--overwrite", action="store_true",
        help="replace an existing master rather than refusing. The previous one is "
        "not archived and a failed encode leaves nothing to fall back on",
    )
    low, high = mastering.LUFS_RANGE
    parser.add_argument(
        "--lufs", type=float, default=None, metavar="N",
        help=f"the integrated loudness target, between {low:g} and {high:g}; "
        f"{mastering.DEFAULT_SETTINGS.target_lufs:g} by default. A target one constant "
        "gain cannot reach under the peak ceiling is lowered to the loudest it can, "
        "and the finished job says so; a set is never compressed to get louder",
    )
    parser.add_argument(
        "--keep-silence", action="store_true",
        help="keep every byte of every part. By default dead air at a part's start "
        f"or end (quieter than {mastering.SILENCE_DB:g} dB for "
        f"{mastering.SILENCE_SECONDS:g} seconds or more) is cut at the join and a "
        "part silent throughout is left out; the parts themselves are never changed",
    )
    split = parser.add_argument_group(
        "split", "crate master split MASTER --cues FILE --event NAME: one faded, tagged "
        "file per set of a mastered night, ready to upload as a SoundCloud album",
    )
    split.add_argument(
        "--cues", default=None, metavar="FILE",
        help="split only: the cue file, two tab separated columns, start (H:MM:SS) and "
        "dj, with CUT naming a span to drop",
    )
    split.add_argument(
        "--event", default=None, metavar="NAME",
        help="split only: the event, in every title and as the album artist",
    )
    split.add_argument(
        "--release", default=None, metavar="N",
        help="split only: a release number, which letters the sets in play order "
        "(016a, 016b); without it they are numbered",
    )
    split.add_argument(
        "--album", default=None, metavar="NAME",
        help="split only: the album tag; '<release> - <event>' by default",
    )
    split.add_argument(
        "--year", type=int, default=None, metavar="YYYY",
        help="split only: the year tag; the year the master says it was recorded by "
        "default, or this year when it carries no date",
    )
    split.add_argument(
        "--fade", type=float, default=None, metavar="SECONDS",
        help=f"split only: the fade at both ends of every set; "
        f"{master_split.DEFAULT_FADE:g} by default",
    )
    split.add_argument(
        "--formats", default=None, metavar="LIST",
        help=f"split only: {' or '.join(master_split.FORMATS)}, or both comma separated; "
        f"{','.join(master_split.DEFAULT_FORMATS)} by default",
    )
    split.add_argument(
        "--artwork", default=None, metavar="IMAGE",
        help="split only: a JPEG or PNG cover, cropped square and embedded in every file",
    )
    parser.set_defaults(_handler=master_recording)


#: The word that makes ``crate master`` a split (U1123).
SPLIT_WORD = "split"
#: Flags only a split takes, by their argparse names and as typed.
SPLIT_FLAGS = (
    ("cues", "--cues"), ("event", "--event"), ("release", "--release"), ("album", "--album"),
    ("year", "--year"), ("fade", "--fade"), ("formats", "--formats"), ("artwork", "--artwork"),
)
#: Flags only a plain master takes.
MASTER_FLAGS = (("job", "--job"), ("lufs", "--lufs"), ("keep_silence", "--keep-silence"))


def _given(args, flags) -> list[str]:
    # ``is not``, so a typed zero (``--fade 0``) still reads as given.
    return [
        typed for name, typed in flags
        if getattr(args, name, None) is not None and getattr(args, name, None) is not False
    ]


def _split_invalid(message: str, **detail: str) -> Exception:
    return refuse(
        "split-invalid", message,
        steps=("nothing was read or written",), origin=_ORIGIN, detail=detail,
    )


def frozen_payload(
    recording: str | Sequence[str], output_dir: str | None, overwrite: bool, *,
    lufs: float | None = None, keep_silence: bool = False,
) -> dict[str, Any]:
    """What the queued job carries, and the only thing the resume is rebuilt from.

    A key is added only when the run asks for something a payload without it
    cannot say. An empty ``--output-dir`` is normalized to absent, so the queuing
    process and the respawned child cannot pick two destinations. Both paths are
    made absolute (lexically, reading nothing), because the child runs in the
    resuming process's working directory, not the queuing one's.
    """
    parts = [recording] if isinstance(recording, str) else list(recording)
    frozen = [str(Path(p).absolute()) if p else p for p in parts]
    payload: dict[str, Any] = {
        SOURCE: frozen[0] if frozen else "",
        OUTPUT_DIR: str(Path(output_dir).absolute()) if output_dir else None,
        OVERWRITE: bool(overwrite),
    }
    if len(frozen) > 1:
        payload[PARTS] = frozen
    if lufs is not None:
        payload[TARGET_LUFS] = float(lufs)
    if keep_silence:
        payload[KEEP_SILENCE] = True
    return payload


def frozen_parts(payload: dict[str, Any]) -> list[str]:
    """Every part a payload names, in the order frozen. One element for one file."""
    parts = payload.get(PARTS)
    if parts:
        return [str(p) for p in parts]
    return [str(payload.get(SOURCE) or "")]


def settings_for(lufs: float | None) -> mastering.Settings:
    """The engine's settings for one target, or its default when none was given.

    The engine owns the range; its refusal is translated rather than its bounds
    copied here.
    """
    if lufs is None:
        return mastering.DEFAULT_SETTINGS
    try:
        return mastering.Settings(target_lufs=float(lufs))
    except ValueError as exc:
        low, high = mastering.LUFS_RANGE
        step = f"pass --lufs between {low:g} and {high:g}, or leave it out for the default; "
        raise refuse(
            "target-lufs-out-of-range",
            str(exc),
            steps=(step + "nothing was queued, read or written",),
            origin=_ORIGIN,
            detail={"lufs": str(lufs)},
        ) from exc


def join_order_warning(parts: Sequence[str]) -> dict[str, str]:
    """The order a split recording will be joined in, said back before it runs."""
    listed = "; ".join(f"{n}. {p}" for n, p in enumerate(parts, start=1))
    return {
        "code": "join-order",
        "message": (
            f"these {len(parts)} parts will be joined in the order given, not "
            f"sorted: {listed}. Nothing has been read or written yet."
        ),
    }


def master_argv(job) -> list[str]:
    """The command line that continues one queued mastering.

    No ``--run``, since this verb declares no gate. Every frozen flag is rebuilt,
    and a payload missing a key still yields a valid command line, because the
    caller is a detached child whose ``KeyError`` nobody would see.
    """
    payload = job.payload or {}
    argv = ["master", *frozen_parts(payload)]
    output_dir = payload.get(OUTPUT_DIR)
    if output_dir:
        argv += ["--output-dir", str(output_dir)]
    if payload.get(OVERWRITE):
        argv.append("--overwrite")
    lufs = payload.get(TARGET_LUFS)
    if lufs is not None:
        # One token with ``=``: a negative target as two tokens parses only while
        # no option of this parser looks like a negative number.
        argv.append(f"--lufs={lufs}")
    if payload.get(KEEP_SILENCE):
        argv.append("--keep-silence")
    return [*argv, "--job", job.job_id]


def master_recording(ctx) -> Envelope:
    """Freeze the recording and queue the work, or report the job already queued."""
    given = ctx.args.recording
    parts = [given] if isinstance(given, str) else list(given or [])
    parts = [str(p or "") for p in parts] or [""]
    if parts[0] == SPLIT_WORD:
        return split_night(ctx, parts[1:])
    stray = _given(ctx.args, SPLIT_FLAGS)
    if stray:
        raise _split_invalid(
            f"{', '.join(stray)} belong to crate master split; a plain master takes none",
            flags=" ".join(stray),
        )
    if not all(parts):
        # ``source-missing``: its reserved remedy fits an empty positional too.
        raise refuse(
            "source-missing", "master needs the recording to work on",
            steps=("pass the path to the recording after the verb",), origin=_ORIGIN,
        )
    # Refused before anything is queued: a job whose only outcome is this
    # refusal would be found by whoever resumes it.
    settings_for(ctx.args.lufs)
    cfg = load_config(("master.cli",))
    with jobs.open_store() as store:
        if ctx.args.job:
            # Reconcile first: a resume arrives after something stopped.
            job = jobs.reconcile(store, ctx.args.job)
            job, warnings = jobs.resumed(ctx, store, job)
            reports = _REPORTS.committed(cfg, job.job_id)
            told = tuple(notice for report in reports for notice in report_warnings(report))
            extra = {"master": [_summary(report) for report in reports]} if reports else None
            return ctx.envelope(
                data=jobs.reported(store, job, extra), warnings=(*warnings, *told)
            )
        # The recording is not statted here: queueing needs neither the file nor
        # ffmpeg, and a mistyped path surfaces as the engine's ``source-missing``.
        payload = frozen_payload(
            parts, ctx.args.output_dir, ctx.args.overwrite, lufs=ctx.args.lufs,
            keep_silence=bool(getattr(ctx.args, "keep_silence", False)),
        )
        job = jobs.enqueue(
            store,
            handler_key=ctx.entry.handler_key,
            payload=payload,
            # One recording, split or not, is one item; without it the driver
            # reports an empty success over work it never did.
            item_ids=(str(payload[SOURCE]),),
            cfg=cfg,
        )
        # A warning rather than a data key, because ``job_state/1`` refuses extras.
        notices = (join_order_warning(frozen_parts(payload)),) if PARTS in payload else ()
        return ctx.envelope(data=jobs.reported(store, job), warnings=notices)


def split_night(ctx, masters: Sequence[str]) -> Envelope:
    """``crate master split``: cut a mastered night into one file per set, in the foreground."""
    args = ctx.args
    stray = _given(args, MASTER_FLAGS)
    if stray:
        raise _split_invalid(
            f"{', '.join(stray)} belong to a plain crate master; a split takes none",
            flags=" ".join(stray),
        )
    if len(masters) != 1 or not masters[0]:
        raise refuse(
            "source-missing", "master split needs exactly one mastered night",
            steps=("name the mastered file after the word split",), origin=_ORIGIN,
        )
    missing = [typed for name, typed in (("cues", "--cues"), ("event", "--event"))
               if not getattr(args, name, None)]
    if missing:
        raise _split_invalid(
            f"master split needs {' and '.join(missing)}", flags=" ".join(missing)
        )
    cue_path = Path(args.cues)
    try:
        cue_text = cue_path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise refuse(
            "source-missing", f"the cue file {cue_path} cannot be read: {exc}",
            steps=("pass --cues naming a readable tab separated text file",), origin=_ORIGIN,
            detail={"path": str(cue_path)},
        ) from exc
    formats = args.formats.split(",") if args.formats is not None else (
        master_split.DEFAULT_FORMATS
    )
    try:
        report = master_split.split(
            Path(masters[0]), cue_text,
            naming=master_split.Naming(
                event=args.event, release=args.release, album=args.album, year=args.year,
            ),
            fade=args.fade if args.fade is not None else master_split.DEFAULT_FADE,
            formats=formats,
            output_dir=Path(args.output_dir) if args.output_dir else None,
            artwork=Path(args.artwork) if args.artwork else None,
            overwrite=bool(args.overwrite),
            # Read at call time so a test can stand in for the encoder.
            runner=mastering.subprocess_runner, cue_source=cue_path,
        )
    except mastering.MasteringRefused as exc:
        raise refuse(
            str(exc.refusal), exc.detail, origin=_ORIGIN,
            detail={"path": str(exc.path) if exc.path is not None else None},
        ) from exc
    return ctx.envelope(
        data={"checks": master_split.checks(report), "summary": master_split.summary(report)},
        schema=output.current_schema("diagnostic"),
        warnings=master_split.soundcloud_warnings(report),
    )


def _seconds(value: Any) -> str:
    return f"{float(value):.2f} s" if value is not None else "unknown"


def report_warnings(report: dict[str, Any]) -> list[dict[str, str]]:
    """What a finished master's report says a person should hear, as warnings.

    The engine's notices, every part left out or cut at an edge, every run of
    dead air kept inside a part, the length kept against the length read back,
    dead air still at the master's end as the cue row that would drop it, and
    the day the master says it was recorded (U1254). A warning rather than a data key, as the join order is.
    """
    told = [dict(notice) for notice in report.get("notices") or ()]
    for span in report.get("silence") or ():
        part = Path(str(span.get("part"))).name
        if span.get("left_out"):
            told.append({
                "code": "part-left-out",
                "message": f"{part} is dead air throughout and was left out of the master",
            })
            continue
        cuts = [
            f"{_seconds(span.get('cut_before'))} of dead air from its start"
            if span.get("cut_before") is not None else "",
            f"the dead air after {_seconds(span.get('cut_after'))}"
            if span.get("cut_after") is not None else "",
        ]
        if any(cuts):
            told.append({
                "code": "dead-air-cut",
                "message": f"{part}: cut {' and '.join(c for c in cuts if c)}",
            })
        for run in span.get("silence_kept") or ():
            told.append({
                "code": "dead-air-kept",
                "message": (
                    f"{part} holds {_seconds(run.get('seconds'))} of dead air from "
                    f"{_seconds(run.get('start'))}, inside the part, kept"
                ),
            })
    length = report.get("length") or {}
    if length.get("kept_seconds") is not None:
        told.append({
            "code": "master-length",
            "message": (
                f"the master is {_seconds(length.get('master_seconds'))} long, against "
                f"{_seconds(length.get('kept_seconds'))} of recording kept"
            ),
        })
    tail = report.get("tail")
    if tail:
        cut_at = master_split.format_timestamp(tail["cut_at"])
        told.append({
            "code": "dead-air-at-end",
            "message": (
                f"the master's last {_seconds(tail['seconds'])} are quieter than "
                f"{mastering.SILENCE_DB:g} dB but for sounds shorter than a second, and were kept; to drop them from a split, end the "
                f"cue file with a row starting at {cut_at} and named {master_split.CUT}, "
                f"after listening from there"
            ),
        })
    # A report kept by an older build has no such key, and says nothing of it.
    if "recorded" in report:
        told.append(_recorded_warning(report["recorded"]))
    return told


def _recorded_warning(recorded: dict[str, str] | None) -> dict[str, str]:
    """The day the master carries, which a split takes its year from, and how it is known."""
    if not recorded:
        message = (
            "neither the recording nor its file time says when it was recorded, so the "
            "master carries no date; pass --year when splitting it"
        )
    elif recorded["from"] == "metadata":
        message = f"the master is dated {recorded['date']}, from the recording's own metadata"
    else:
        message = (
            f"the master is dated {recorded['date']}, from the first part's file time; a "
            f"copy that did not keep the file times makes this the day it was copied, so "
            f"pass --year when splitting if it is wrong"
        )
    return {"code": "recording-date", "message": message}


def _summary(report: dict[str, Any]) -> dict[str, Any]:
    """The part of a report the finished job's data carries."""
    return {
        key: report.get(key)
        for key in ("output", "length", "silence", "notices", "before", "after", "target",
                    "recorded", "tail")
    }


def run_master(
    payload: dict[str, Any], *, runner=mastering.subprocess_runner,
    tell: mastering.Teller = mastering.untold,
) -> dict:
    """Do the mastering one queued job asks for, and report what actually happened.

    Takes the payload rather than a job so it is drivable without a job store;
    ``tell`` hears each stage as it begins.
    The engine's refusals are translated: ``MasteringRefused`` is not a
    ``CratekitError``, and escaping would report it as ``internal-error``.
    """
    parts = frozen_parts(payload)
    output_dir = payload.get(OUTPUT_DIR)
    settings = settings_for(payload.get(TARGET_LUFS))
    try:
        report = mastering.master_parts(
            parts,
            settings=settings,
            output_dir=Path(output_dir) if output_dir else None,
            overwrite=bool(payload.get(OVERWRITE)),
            runner=runner,
            keep_silence=bool(payload.get(KEEP_SILENCE)),
            tell=tell,
        )
    except mastering.MasteringRefused as exc:
        raise refuse(
            str(exc.refusal),
            exc.detail,
            origin=("master", "cli"),
            detail={"path": str(exc.path) if exc.path is not None else None},
        ) from exc
    return mastering.as_payload(report)


#: Where a queued encode is written before it is put in place: under the
#: destination's own parent, since the commit is an ``os.replace``, atomic only
#: within one filesystem. Not ``STAGING_DIRNAME``, which ``cli.setup`` already uses.
MASTER_STAGING_DIRNAME = ".cratekit-master-staging"


def staging_dir(final: Path, job_id: str, ordinal: int) -> Path:
    """The staging directory for one item of one job, cleared and recreated.

    Cleared because its contents are an unfinished attempt's: ffmpeg writes with
    ``-y``, and a partial file at the real destination would later be refused as
    a master somebody kept.
    """
    directory = final.parent / MASTER_STAGING_DIRNAME / job_id / str(ordinal)
    if directory.exists():
        shutil.rmtree(directory)
    config.mkdir_private(directory)
    return directory


def handle(job, item, cfg) -> jobs.Produced:
    """Master one queued recording. The per-item worker behind ``handler_key`` master.

    The destination is checked here, with the engine's own name builder, because
    the encode is staged and the engine's ``output-exists`` would only see the
    staging directory. Only when the source exists, so a missing recording gets
    the engine's own ``source-missing``. ``cfg`` is the frozen configuration
    (KTD9), read for the queue root the report is kept under.
    """
    payload = dict(job.payload or {})
    # The ITEM names the recording, so each item of a multi-item job masters its
    # own file. A split recording is enqueued as one item, so its parts come
    # from the payload.
    parts = (
        [Path(p) for p in frozen_parts(payload)]
        if payload.get(PARTS)
        else [Path(str(item.item_id or payload.get(SOURCE) or ""))]
    )
    present = all(p.is_file() for p in parts)
    output_dir = payload.get(OUTPUT_DIR)
    final = mastering.planned_output(
        parts, output_dir=Path(str(output_dir)) if output_dir else None
    )
    if present and final.exists() and not payload.get(OVERWRITE):
        raise refuse(
            str(mastering.Refusal.OUTPUT_EXISTS),
            mastering.output_exists_detail(final),
            origin=_ORIGIN,
            detail={"path": str(final)},
        )
    # Nothing is created for a recording that is not there: ``source-missing``
    # promises nothing was written, and the parent may be an unmounted volume.
    staged_into = staging_dir(final, job.job_id, item.ordinal) if present else final.parent
    # Overwrite stays false in staging, which the clearing makes safe; every
    # other frozen key travels, or the first part alone would be mastered.
    staged: dict[str, Any] = {SOURCE: str(parts[0]), OUTPUT_DIR: str(staged_into), OVERWRITE: False}
    if len(parts) > 1:
        staged[PARTS] = [str(p) for p in parts]
    if payload.get(TARGET_LUFS) is not None:
        staged[TARGET_LUFS] = payload[TARGET_LUFS]
    if payload.get(KEEP_SILENCE):
        staged[KEEP_SILENCE] = True
    # The runner is read at call time so a test can stand in for the encoder.
    reported = run_master(
        staged, runner=mastering.subprocess_runner,
        tell=lambda stage: _say_stage(job.job_id, stage),
    )
    # The report names where the master will be, and is kept before the master
    # is committed: a report with no master is read only by a drive that saw the
    # item finish, and a later attempt replaces it.
    _keep_report(cfg, job, item, {**reported, "output": str(final)})
    # The path comes off the report, not a second name builder; the engine
    # already refuses an encode that produced nothing.
    return jobs.Produced(staged=Path(str(reported["output"])), final=final)


def _say_stage(job_id: str, stage: mastering.Stage) -> None:
    """Put the stage on the running job, where ``crate job show`` reads it (U1253).

    Never the master's business: a queue that cannot be written costs the stage
    its name and the run nothing.
    """
    try:
        with jobs.open_store() as store:
            jobs.enter_stage(store, job_id, stage)
    except (CratekitError, sqlite3.Error, OSError):
        return


def _keep_report(cfg, job, item, report: dict[str, Any]) -> None:
    """Write one item's engine report under the queue root, put in place by a rename."""
    staged = _REPORTS.write(_REPORTS.staged_path(cfg, job.job_id, item.ordinal), report)
    os.replace(staged, _REPORTS.final_path(cfg, job.job_id, item.ordinal))


__all__ = [
    "KEEP_SILENCE", "MASTER_STAGING_DIRNAME", "build", "frozen_parts", "frozen_payload", "handle",
    "join_order_warning", "master_argv", "master_recording", "report_warnings", "run_master",
    "settings_for", "split_night",
    "staging_dir",
]
