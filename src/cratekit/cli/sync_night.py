"""``crate sync night``: the sync pass run unattended, up to its landing gate (U293).

It is ``crate sync land`` dispatched in this process, nothing decided again,
plus what running unattended needs, each refused before any provider call: it
takes no ``-d`` and no raised ``--calls`` line, so every explicit gate waits for
the session; it refuses while the library root or the staging folder is on a
drive that is not mounted, as a Mac asleep on battery leaves it (U982), or where
another drive is mounted in the library's place (U1199); it waits
up to two minutes for the provider's hosts to answer and refuses, holding no lock
and opening no budget, when they do not (U1069); it runs
alone, refusing beside rekordbox, a live job driver or the staging lock; it refuses while staging holds anything a landing would take
(R-1499); it holds the night's call budget (:mod:`cratekit.core.night_budget`);
and it continues its own pass when waiting is what mends the stop.

A scheduled firing refused for no internet (U1140) or for a drive that is not
mounted (U1199) writes a retry (:mod:`cratekit.cli.night_retry`): an agent that
runs ``sync night --retry`` an hour later, then hourly, inside the night's
budget window, until a retry passes both checks or three have not. A retry is a firing like any other, through
the same checks in the same order; one with no retry pending runs nothing and
writes nothing.

It never approves a gate, mints the acknowledgment, writes the database or
opens rekordbox. Each firing writes one record to ``night_status`` that keeps
whatever is still owed, written as its pass begins (U1226), before its phone clip
cut and again after it, all under the staging lock (U1040), read through :func:`settle` by ``--last``, doctor and
the next firing, and whether the machine was on battery when that was read.
"""

from __future__ import annotations

import argparse
import dataclasses
import time
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

from cratekit.cli import (
    faults,
    gates,
    night_retry,
    registry,
    sync_owned_step,
    sync_pair_step,
    tail,
)
from cratekit.cli.output import Envelope, PendingHumanAction
from cratekit.core import (
    config,
    jobs,
    night_budget,
    preflight,
    provider_gate,
    rb_writer,
    staging_lock,
)
from cratekit.core.cause import Cause, CratekitError, Outcome, Remediation, rebuilt, refuse
from cratekit.core.exit_codes import ExitCode, Remedy

if TYPE_CHECKING:  # pragma: no cover - import cycle avoidance for typing only
    from cratekit.cli import Context

_ORIGIN = ("cli.sync_night",)

#: This verb's name, and the words it runs the pass with.
VERB = "sync.night"
LAND_ARGV: tuple[str, ...] = ("sync", "land", "--pairs")
PASS_RUN_FLAG = "--pass-run"

#: The declared state entry the last firing's record is kept in, and its schema.
STATUS_KEY = "night_status"
STATUS_SCHEMA = 1

#: How a firing ended, the record's ``outcome``.
WAITING_GATE = "waiting-at-gate"
WAITING_ACK = "waiting-at-acknowledgment"
WAITING = "waiting"
NOTHING = "nothing-new"
STOPPED = "stopped"
REFUSED = "refused"
#: A wait that has ended since, by its pass's landing. Never written by a
#: firing; only :func:`settle` reads a record this way.
SETTLED = "settled"
#: Its pass begun and its ending not yet written (U1226): the record of a night
#: that is running, or of one that was killed. :func:`settle` tells them apart.
STARTED = "started"
OUTCOMES: tuple[str, ...] = (
    WAITING_GATE, WAITING_ACK, WAITING, NOTHING, STOPPED, REFUSED, SETTLED, STARTED,
)

#: What :func:`settle` says of a :data:`STARTED` record: True while its pass runs,
#: False once it is gone, None when that cannot be read.
RUNNING_KEY = "running"

#: The checks before the pass, the step of a firing refused at one of them.
BEFORE_PASS = "before the pass"

#: The outcomes a later firing must not lose: a pass waiting for the session,
#: or one the next firing continues.
WAITS: tuple[str, ...] = (WAITING_GATE, WAITING_ACK)

#: The stops waiting mends, after which the next firing continues the pass.
CONTINUES: frozenset[str] = frozenset(
    {
        provider_gate.NIGHT,
        provider_gate.BUDGET,
        provider_gate.COOLDOWN,
        provider_gate.CEILING,
    }
)

#: The detail key the night's own two policy refusals are told apart by.
REFUSAL_KEY = night_retry.REFUSAL_KEY
NO_ANSWER = "answer"
OCCUPIED = "staging"
#: No connection to the provider when the firing checked (U1069).
OFFLINE = night_retry.OFFLINE

#: The record's field saying whether the machine drew from its battery as the
#: pass started, written only when that was read (U982).
POWER_KEY = "on_battery"

#: The check row this verb reports under.
CHECK = "sync.night.pass"


def build(parser: argparse.ArgumentParser, entry: registry.Entry) -> None:
    del entry
    parser.add_argument(
        "--last",
        action="store_true",
        help=(
            "print the last night pass's record, its line, what it stopped on and "
            "the run, pass and staging folder a landing needs, and run nothing"
        ),
    )
    parser.add_argument(
        "--retry",
        action="store_true",
        help=(
            "run as the retry a night refused for no internet or a drive away "
            "scheduled; with no retry pending, or past the window's last hour, it runs nothing"
        ),
    )
    parser.set_defaults(_handler=sync_night)


def _clock() -> datetime:
    """Now, in UTC. A module attribute, so the suite can name the night."""
    return datetime.now(timezone.utc)


def _iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).replace(microsecond=0).isoformat()


# ---------------------------------------------------------------------------
# The record
# ---------------------------------------------------------------------------


def status_path() -> Path:
    return config.state_path(STATUS_KEY)


def read_status(path: Path | None = None) -> dict[str, Any] | None:
    """The last firing's record, None when none has run, ``ValueError`` when unreadable."""
    target = path if path is not None else status_path()
    record = night_retry.load_json(target)
    if record is None:
        return None
    if (
        not isinstance(record, dict)
        or record.get("schema") != STATUS_SCHEMA
        or record.get("outcome") not in OUTCOMES
        or not isinstance(record.get("line"), str)
    ):
        raise ValueError(f"{target} is not a night pass record this build reads")
    return record


def _write_status(record: Mapping[str, Any]) -> str | None:
    """Write the record; answer why it could not be, or None."""
    return night_retry.save_json(status_path(), record, "the night pass's status")


#: The record's field for the noon to noon window the firing counts against (U1074).
BUDGET_WINDOW_KEY = "budget_window"


@dataclasses.dataclass
class _Firing:
    """What this firing knows, as it learns it."""

    night: str
    started: datetime
    run_id: str
    fields: dict[str, Any] = dataclasses.field(default_factory=dict)
    #: The retry this firing runs as (U1140), None for a firing of the schedule.
    retry: dict[str, Any] | None = None

    @property
    def head(self) -> str:
        """The line's head: the budget's night and the time it really ran (U1074)."""
        head = f"night of {self.night}, run at {_local_time(self.started)}"
        if self.retry is not None:
            head += f", retry {night_retry.number(self.retry)} of {night_retry.TRIES}"
        return head

    def record(self, outcome: str, line: str, **more: Any) -> dict[str, Any]:
        record: dict[str, Any] = {
            "schema": STATUS_SCHEMA,
            "night": self.night,
            "started": _iso(self.started),
            "ended": _iso(_clock()),
            "run_id": self.run_id,
            "outcome": outcome,
            "line": line,
            "pass_run": None,
            # U1226. Where it failed, in words, and the file its traceback is in.
            "step": None,
            "cause": None,
            faults.FILE_KEY: None,
            faults.UNWRITTEN_KEY: None,
            "gate_run": None,
            "rehearsal_verdict": None,
            "gate": None,
            "staging": None,
            "land_name": None,
            "downloaded": None,
            "download_refused": [],
            "set_aside": [],
            # U1089. The pass's pair step: the pairs waiting at a pair gate,
            # its run and gate, and its state; None when it planned no pairs.
            "pairs_waiting": None,
            "pair_run": None,
            "pair_gate": None,
            "pair_state": None,
            "leftovers": None,
            "leftovers_log": None,
            # U1127. Where the pass's minutes went: each step's start, end and
            # seconds, the earlier invocations' of a continued pass first.
            tail.TIMINGS_KEY: None,
            "reason": None,
            "continue_pass": None,
            "next": None,
            "calls": None,
            "spent_tonight": None,
            "budget": None,
            BUDGET_WINDOW_KEY: night_budget.window(self.started),
        }
        record.update(self.fields)
        record.update(more)
        return record


#: The record's field for what the night cut for the phone (U1040).
CLIPS_KEY = "clips"


def _cut_clips(cfg: config.Config, ctx: Context) -> dict[str, Any]:
    """Cut the clips of live rows that have none, at most ``swipe.night_clips`` (U1040).

    Every live row is read, as ``swipe clips --all`` reads them, and only rows
    with no current clip are cut, so a library already cut costs a read of the
    index. Never fatal: whatever went wrong is a reason on the record.
    """
    from cratekit.swipe import clips_cli

    try:
        done = clips_cli.cut_for(cfg, cap=cfg.swipe.night_clips, say=ctx.progress)
    except Exception as exc:  # noqa: BLE001 - the night's own outcome must stand
        return {"skipped": f"the cut failed: {exc}"}
    return done.fields()


def _clip_words(firing: _Firing) -> str:
    """The night's clips as the line says them, empty when no cut was tried."""
    found = firing.fields.get(CLIPS_KEY)
    if not isinstance(found, Mapping):
        return ""
    if found.get("skipped"):
        return f"; no clips cut: {found['skipped']}"
    said = f"; {found.get('cut', 0)} clip(s) cut for the phone, {found.get('remaining', 0)} remain"
    if found.get("failed"):
        said += f", {found['failed']} would not cut"
    if found.get("missing"):
        said += f", {found['missing']} with no file found"
    if found.get("stopped"):
        said += f", the cut stopped: {found['stopped']}"
    return said


def _spend_words(firing: _Firing) -> str:
    return _call_words(firing) + _clip_words(firing)


def _call_words(firing: _Firing) -> str:
    if "calls" not in firing.fields:
        return "no provider call made"
    calls = firing.fields.get("calls")
    if calls is None:
        # An unread total is said, never read as nothing spent.
        return (
            f"provider calls not read at the close, the night's "
            f"{firing.fields.get('budget')} held until they are"
        )
    return (
        f"{calls} provider call(s), {firing.fields.get('spent_tonight')} of the "
        f"night's {firing.fields.get('budget')}"
    )


# ---------------------------------------------------------------------------
# The refusals before any call
# ---------------------------------------------------------------------------


def _no_answer(ctx: Context) -> None:
    """Refuse an answer or a raised line given to an unattended run."""
    given: list[str] = []
    if ctx.gate.supplied:
        given.append("-d " + ", ".join(f"{gate}={option}" for gate, option in ctx.gate.supplied.items()))
    for flag, dest in (("--calls", "calls"), ("--calls-per-hour", "calls_per_hour")):
        if getattr(ctx.args, dest, None) is not None:
            given.append(flag)
    if given:
        raise refuse(
            "refused-by-policy",
            f"crate sync night runs with nobody watching, so it takes no answer and "
            f"no raised line, and was given {'; '.join(given)}; every gate it meets "
            f"waits for the session at the Mac, and its calls are held by the night's "
            f"own budget",
            steps=("run it again with nothing before the verb: crate sync night",),
            origin=_ORIGIN,
            detail={REFUSAL_KEY: NO_ANSWER, "given": given},
        )


def _no_live_job() -> None:
    """Refuse while any job has a live driver, read by its lock as the queue reads it."""
    open_states = [state for state in jobs.JobState if state not in jobs.TERMINAL_STATES]
    with jobs.open_store() as store:
        found = jobs.list_jobs(store, states=open_states)
    for job in found:
        try:
            jobs.assert_free(job.job_id)
        except jobs.DriverHeld as exc:
            raise refuse(
                "job-driver-held",
                f"job {job.job_id} ({job.handler_key}) is running, so crate sync night "
                f"starts nothing until it has finished",
                remedy=Remedy.WAIT_FOR_HOLDER,
                retryable=True,
                origin=_ORIGIN,
                detail={"job_id": job.job_id, "handler_key": job.handler_key},
                inner=exc.cause,
            ) from exc


def _staged(cfg: config.Config) -> tuple[Path, tuple[Path, ...]]:
    """The staging folder and what a landing would take from it."""
    from cratekit.intake.landing import listing  # noqa: PLC0415 - one module's reading

    staging = cfg.paths.download_staging.expanduser().absolute()
    try:
        if not staging.exists():
            return staging, ()
        return staging, listing(staging)
    except OSError as exc:
        raise refuse(
            "intake-list-unusable",
            f"the staging folder {staging} could not be listed ({exc}), so whether it "
            f"holds a pass waiting to land cannot be read, and crate sync night makes "
            f"no call",
            steps=(f"make {staging} readable; the next scheduled run goes ahead then",),
            origin=_ORIGIN,
            detail={"folder": str(staging)},
        ) from None


def _drives_mounted(cfg: config.Config) -> None:
    """Refuse when the library root or the staging folder is on a drive not mounted (U982).

    First, before the staging lock and any provider call: a Mac asleep on battery
    unmounts its external drives, and a pass that went on would download with
    nowhere to land, or make the drive's folders on the boot disk. A slot that
    cannot be read is refused under its own words, and a permission refusal
    there keeps its act (``cause.classified``), since the drive may be there.
    """
    for what, path, remedy in (
        ("the library root", cfg.library.root, Remedy.MOUNT_LIBRARY_VOLUME),
        # Not the library's drive, perhaps, so its act is the step alone.
        ("the staging folder", cfg.paths.download_staging, None),
    ):
        where = Path(path).expanduser().absolute()
        try:
            config.refuse_unless_mounted(where, what=what, origin=_ORIGIN, remedy=remedy)
            if path is cfg.library.root:
                _its_own_drive(cfg, where)
        except OSError as exc:
            raise refuse(
                "library-root-unreachable",
                f"whether {what} {where} is on a mounted drive could not be read ({exc}), "
                f"so crate sync night makes no call",
                origin=_ORIGIN,
                detail={"path": str(where)},
            ) from exc


def _its_own_drive(cfg: config.Config, root: Path) -> None:
    """Refuse when a drive that is not the library's is mounted in its place (U1199).

    A retry fires because a drive was away, so it may meet another one at the
    same mount point, and a pass that went on would make its folders there. Only
    for a library under a mount slot, and only over an identity that was read
    and differs from the recorded one: one unread or never recorded says nothing.
    Its caller words a read that fails, so the refusal is recorded.
    """
    if not preflight.mount_location_ancestors(root):
        return
    status = preflight.resolve_mount_state(root, cfg.library.volume_id)
    if status.state not in (
        preflight.MountState.FOREIGN_VOLUME,
        preflight.MountState.MOUNTED_ELSEWHERE,
        preflight.MountState.NOT_MOUNTED,
    ):
        return
    # A drive that left since the slot was read is away, not another's.
    config.refuse_unless_mounted(
        root, what="the library root", origin=_ORIGIN, remedy=Remedy.MOUNT_LIBRARY_VOLUME
    )
    raise refuse(
        "library-volume-mismatch",
        f"the drive mounted at {status.mount_point} is not the library's, whose root is "
        f"{root}, so crate sync night makes nothing on it and no call",
        remedy=Remedy.MOUNT_LIBRARY_VOLUME,
        steps=(
            f"eject the drive at {status.mount_point}, then attach the library's, ejecting it "
            f"first if it is attached already; the next scheduled run goes ahead then",
        ),
        origin=_ORIGIN,
        detail={"path": str(root), "state": status.state.value},
    )


#: The pause and the clock the connection check waits by; the suite names them.
_pause = time.sleep
_monotonic = time.monotonic


def provider_hosts() -> tuple[str, ...]:
    """The provider's auth and API hosts the account session reaches."""
    # At call time, so loading the verb list does not load the client.
    from cratekit.acquire import streamrip  # noqa: PLC0415

    urls = (streamrip.TOKEN_URL, streamrip.SESSIONS_URL)
    return tuple(dict.fromkeys(str(urlsplit(url).hostname) for url in urls))


def _local_time(moment: datetime) -> str:
    return moment.astimezone().strftime("%H:%M")


def _online() -> None:
    """Refuse when a provider host does not answer within the wait (U1069).

    Before the staging lock, the budget and any call, so an offline firing holds
    and spends nothing. Every host must answer, since the pass needs auth and
    the API alike.
    """
    began = _clock()
    down = preflight.reachable(
        provider_hosts(),
        wait=preflight.REACH_WAIT_SECONDS,
        probe=preflight.connects,
        sleep=_pause,
        clock=_monotonic,
    )
    if not down:
        return
    checked = _clock()
    raise refuse(
        "refused-by-policy",
        f"the Mac had no connection to the provider: {', '.join(down)} did not answer "
        f"from {_local_time(began)} to {_local_time(checked)}, so crate sync night "
        f"took no lock, opened no budget and made no call",
        steps=("nothing to do once the Mac is online; the next scheduled run goes ahead as usual",),
        origin=_ORIGIN,
        detail={REFUSAL_KEY: OFFLINE, "hosts": list(down), "checked": _iso(checked)},
    )


def _nothing_waits(cfg: config.Config, last: Mapping[str, Any] | None) -> None:
    """Refuse a new pass while the staging folder holds what a landing would take."""
    staging, held = _staged(cfg)
    if not held:
        return
    failed = _failed_pass(last)
    names = [path.name for path in held]
    shown = ", ".join(names[:5]) + (f" and {len(names) - 5} more" if len(names) > 5 else "")
    steps: list[str] = []
    waiting = bool(last) and last.get("outcome") in (WAITING_GATE, WAITING_ACK, WAITING)
    if waiting and last is not None:
        steps.append(
            f"the night pass of {last.get('night')} waits for the session: "
            f"{last.get('pass_line') or last.get('line')}"
        )
    elif failed and last is not None:
        steps.append(f"the night pass of {last.get('night')} left them: {_owed_line(last)}")
    steps.append(
        "land what is there at the Mac with the crate-sync skill, which reads "
        "crate sync night --last, or move it out of the folder; the next scheduled run goes ahead then"
    )
    raise refuse(
        "refused-by-policy",
        f"the staging folder {staging} holds {len(names)} file(s) a landing would take "
        f"({shown}), so a new night pass would download beside them and land neither "
        f"(R-1499); crate sync night makes no call until they have landed",
        steps=tuple(steps),
        origin=_ORIGIN,
        detail={REFUSAL_KEY: OCCUPIED, "folder": str(staging), "files": names},
    )


def _gate_open(run_id: str) -> bool | None:
    """Whether ``run_id``'s landing gate is still open; None when it cannot be read."""
    try:
        state = gates.load(run_id)
    except (CratekitError, AttributeError, KeyError, TypeError, ValueError, OSError):
        return None
    return state.open_gate == tail.LAND_GATE


def _landed(cfg: config.Config | None, name: str | None) -> bool | None:
    """Whether a native landing of pass ``name`` has committed, None when unreadable."""
    if cfg is None or not name:
        return None
    from cratekit.intake import native  # noqa: PLC0415 - the landing's own proof

    try:
        return bool(native.landings_of_pass(cfg, str(name)))
    except (CratekitError, OSError):
        return None


def _config_or_none() -> config.Config | None:
    try:
        return config.load()
    except Exception:  # noqa: BLE001 - a reader without a configuration settles nothing
        return None


def _owed_line(record: Mapping[str, Any]) -> str:
    """The owed pass's own line, without a later firing's refusal in front of it."""
    return str(record.get("pass_line") or record.get("line"))


def _failed_pass(record: Mapping[str, Any] | None) -> bool:
    """Whether a record is the one place that names a pass a fault or a kill ended (U1226).

    No waiting mends either, so no firing continues it, and a later firing
    refused before its own pass keeps the record as it keeps a waiting one. A
    fault is known by its reason, or, being an access refusal nothing expected,
    by the traceback kept or the reason there is none.
    """
    if not record:
        return False
    if record.get("outcome") == STARTED:
        return True
    return (
        record.get("outcome") == STOPPED
        and bool(record.get("pass_run"))
        and (
            record.get("reason") == "internal-error"
            or bool(record.get(faults.FILE_KEY) or record.get(faults.UNWRITTEN_KEY))
        )
    )


def _pass_of(night_run: Any) -> str | None:
    """The pass a night's ``sync land`` recorded before it died, by the night's run (U1226)."""
    from cratekit.cli import sync_land  # noqa: PLC0415 - one module's roles

    try:
        paths = sorted(gates.run_dir().glob("*.json"), reverse=True)
    except OSError:
        return None
    for path in paths:
        try:
            state = gates.load(path.stem)
        except (CratekitError, AttributeError, KeyError, TypeError, ValueError, OSError):
            continue
        if state.related_runs.get(sync_land.NIGHT_ROLE) == night_run:
            return state.related_runs.get(sync_land.PASS_ROLE)
    return None


def _as_started(record: dict[str, Any], lock: Path | None) -> dict[str, Any]:
    """A :data:`STARTED` record, said as running now or as never ended, by the staging lock."""
    said = dict(record)
    running = staging_lock.held_by(str(record.get("run_id")), lock)
    said[RUNNING_KEY] = running
    line = f"{record.get('begun') or record.get('line')}"
    if running:
        line += ", running now"
    elif running is None:
        line += ", and whether it still runs could not be read"
    else:
        pass_run = said["pass_run"] = record.get("pass_run") or _pass_of(record.get("run_id"))
        said["next"] = (
            f"the next firing continues pass {pass_run}, or at the Mac: "
            f"crate sync land --pass-run {pass_run}"
            if _continued(record)
            else f"at the Mac: crate sync land --pass-run {pass_run} --pairs"
            if pass_run
            else "at the Mac: crate sync land, which takes up what it queued"
        )
        line += f" and never ended, so it was stopped, killed or the Mac went down; {said['next']}"
    said["line"] = said["pass_line"] = line
    firing = record.get("firing")
    if isinstance(firing, dict) and firing.get("line"):
        said["line"] = f"{firing['line']}; still owed: {line}"
    return said


def settle(
    record: dict[str, Any] | None, cfg: config.Config | None = None, *, lock: Path | None = None
) -> dict[str, Any] | None:
    """The record as things stand now, not as the firing that wrote it left them.

    Only the pass's own native landing ends a wait, or what a fault left,
    reading :data:`SETTLED`; an answered gate or an empty staging folder can
    still leave tracks staged. A wait whose landing cannot be read stays as
    written. A record still :data:`STARTED` is said as running or as never
    ended, by the staging lock, ``lock`` when it is another installation's.
    """
    if record and record.get("outcome") == STARTED:
        record = _as_started(record, lock)
        if record[RUNNING_KEY] is not False:
            return record
    if not record or not (record.get("outcome") in WAITS or _failed_pass(record)):
        return record
    if cfg is None:
        cfg = _config_or_none()
    name = record.get("land_name")
    if not name and record.get("pass_run") and _failed_pass(record):
        # It ended before its listing named the pass, whose name is its run's.
        from cratekit.intake import beside  # noqa: PLC0415 - one spelling of a pass's name

        name = beside.pass_name(str(record["pass_run"]))
    if _landed(cfg, name):
        settled = dict(record)
        settled["was"] = record.get("outcome")
        settled["outcome"] = SETTLED
        settled["next"] = None
        settled["line"] = (
            f"{record.get('pass_line') or record.get('line')}; since then pass "
            f"{name} has landed, so nothing waits"
        )
        return settled
    if record.get("outcome") == WAITING_GATE and record.get("gate_run"):
        if _gate_open(str(record["gate_run"])) is False:
            kept = dict(record)
            kept["line"] = (
                f"{record.get('line')}; its gate run {record['gate_run']} has been "
                f"answered and no landing of pass {record.get('land_name')} is recorded, "
                f"so its tracks may still be staged"
            )
            return kept
    return record


def _owed(record: Mapping[str, Any] | None) -> bool:
    """Whether a settled record names a pass waiting for a person or to be continued."""
    if not record:
        return False
    return (
        record.get("outcome") in (*WAITS, WAITING)
        or bool(_continued(record))
        or _failed_pass(record)
    )


def _continued(last: Mapping[str, Any] | None) -> str | None:
    """The pass of its own the last firing left to continue, or None."""
    if not last or last.get("outcome") not in (STOPPED, STARTED):
        return None
    run = last.get("continue_pass")
    return run if isinstance(run, str) and run else None


# ---------------------------------------------------------------------------
# Reading the pass's envelope
# ---------------------------------------------------------------------------


def _summary(envelope: Mapping[str, Any]) -> dict[str, Any]:
    cause = envelope.get("cause")
    if isinstance(cause, dict):
        inner = (cause.get("detail") or {}).get("sync_land")
        if isinstance(inner, dict) and isinstance(inner.get("summary"), dict):
            return dict(inner["summary"])
    data = envelope.get("data")
    summary = data.get("summary") if isinstance(data, dict) else None
    return dict(summary) if isinstance(summary, dict) else {}


def _cause_of(code: int, envelope: Mapping[str, Any]) -> Cause:
    raw = envelope.get("cause")
    if isinstance(raw, dict):
        try:
            return Cause.from_json(raw)
        except (KeyError, TypeError, ValueError):
            pass
    return Cause(
        reason="internal-error",
        message=(
            f"crate sync land exited {code} and gave no envelope crate sync night "
            f"could read, so how the pass ended is unknown"
        ),
        remediation=Remediation(remedy=Remedy.REPORT_DEFECT),
        origin=_ORIGIN,
        detail={"exit_code": code},
    )


def _pass_fields(summary: Mapping[str, Any]) -> dict[str, Any]:
    downloaded = summary.get("downloaded")
    leftovers = summary.get("leftovers")
    # The landing's rehearsal verdict beside its gate (U964), ``failed`` included.
    rehearsed = summary.get("rehearsal")
    return {
        "pass_run": summary.get("pass_run") or None,
        "gate_run": summary.get("gate_run") or None,
        "rehearsal_verdict": (
            rehearsed.get("verdict") or None if isinstance(rehearsed, Mapping) else None
        ),
        "staging": summary.get("staging") or None,
        "land_name": summary.get("land_name") or None,
        "downloaded": downloaded if isinstance(downloaded, int) else None,
        "download_refused": [
            {"item_id": str(row.get("item_id")), "reason": str(row.get("reason"))}
            for row in summary.get("download_refused") or ()
            if isinstance(row, dict)
        ],
        # The second copies of one recording the pass moved out (U1198).
        "set_aside": [
            {"file": str(copy.get("file")), "moved_to": str(copy.get("moved_to")),
             "kept": (one.get("kept") or {}).get("file")}
            for one in summary.get("set_aside") or ()
            for copy in one.get("aside") or ()
        ],
        **_pair_fields(summary),
        **_move_fields(summary),
        # The tracks the pass left behind and the log that names them (U1088).
        "leftovers": leftovers if isinstance(leftovers, int) else None,
        "leftovers_log": summary.get("leftovers_log") or None,
        tail.TIMINGS_KEY: _timings(summary),
    }


def _timings(summary: Mapping[str, Any]) -> list[dict[str, Any]] | None:
    """The pass's step timings as the record keeps them (U1127), None when it gave none."""
    timings = summary.get(tail.TIMINGS_KEY)
    if not isinstance(timings, list):
        return None
    return [dict(entry) for entry in timings if isinstance(entry, Mapping)]


def _pair_fields(summary: Mapping[str, Any]) -> dict[str, Any]:
    """The pass's pair step as the record keeps it (U1089), each None when it planned none."""
    pairs = summary.get(sync_pair_step.SUMMARY_KEY)
    if not isinstance(pairs, Mapping):
        return {"pairs_waiting": None, "pair_run": None, "pair_gate": None, "pair_state": None}
    waiting = pairs.get("waiting")
    return {
        "pairs_waiting": waiting if isinstance(waiting, int) else None,
        "pair_run": pairs.get("run") or None,
        "pair_gate": pairs.get("gate") or None,
        "pair_state": pairs.get("state") or None,
    }


def _move_fields(summary: Mapping[str, Any]) -> dict[str, Any]:
    """The pass's twins to move as the record keeps them (U1204); no field while neither
    a folder nor a word (U1219) is mapped."""
    moves = summary.get(sync_owned_step.MOVES_KEY)
    if not isinstance(moves, Mapping):
        return {}
    return {
        "twin_moves_state": moves.get("state") or None,
        "twin_moves_run": moves.get("run") or None,
        "twin_moves_gate": moves.get("gate") or None,
    }


def _move_words(firing: _Firing) -> str:
    """The line's clause for twins waiting to move, or a move not planned, else empty (U1204)."""
    state = firing.fields.get("twin_moves_state")
    if state == sync_owned_step.UNPLANNED:
        return "; the twins to move were not planned, the pass's twin_moves row says why"
    if state != sync_owned_step.WAITING:
        return ""
    # U1219. A word is no folder of the account's, so with one mapped the line says both.
    cfg = _config_or_none()
    changed = "home" if cfg is not None and cfg.outbound.twin_name_homes else "folder"
    return (
        f"; twins whose {changed} changed wait to move at {firing.fields['twin_moves_gate']} "
        f"under run {firing.fields['twin_moves_run']}, nothing answered"
    )


def _pairs_alone_unacknowledged(summary: Mapping[str, Any]) -> bool:
    """Whether the pass stopped at the acknowledgment for its pairs alone, nothing staged (U1089)."""
    pairs = summary.get(sync_pair_step.SUMMARY_KEY)
    return (
        summary.get("stopped_at") == tail.ACK_STOP
        and isinstance(pairs, Mapping)
        and sync_pair_step.needs_acknowledgment(pairs)
        # The pass's own end, kept only when nothing landed before the pairs stopped it.
        and bool(summary.get(sync_pair_step.ENDED_AT))
    )


def _pair_words(firing: _Firing) -> str:
    """The line's clause for pairs waiting at a pair gate, empty when none waits (U1089)."""
    run, gate = firing.fields.get("pair_run"), firing.fields.get("pair_gate")
    if firing.fields.get("pair_state") == sync_pair_step.PAIRS_UNPLANNED:
        return "; the playlist pairs were not planned, the pass's pair row says why"
    if not run or not gate:
        return ""
    if firing.fields.get("pair_state") == sync_pair_step.PAIRS_ANSWERED:
        return f"; the playlist pairs wait at {gate} under run {run}, answered in part"
    waiting = firing.fields.get("pairs_waiting")
    count = f"{waiting} playlist pair(s)" if isinstance(waiting, int) else "the playlist pairs"
    return f"; {count} wait at {gate} under run {run}, nothing answered"


def _pending_steps(envelope: Mapping[str, Any]) -> tuple[str, ...]:
    pending = envelope.get("pending_human_action")
    steps = pending.get("steps") if isinstance(pending, dict) else None
    return tuple(str(step) for step in steps) if isinstance(steps, list) else ()


# ---------------------------------------------------------------------------
# The verb
# ---------------------------------------------------------------------------


def _show_last(ctx: Context) -> Envelope:
    """``--last``: the last firing's record, and nothing run."""
    try:
        record = read_status()
    except ValueError as exc:
        raise refuse(
            "refused-by-policy",
            f"the last night pass's record cannot be read: {exc}",
            remedy=Remedy.REPORT_DEFECT,
            origin=_ORIGIN,
            detail={"status": str(status_path())},
        ) from None
    record = settle(record)
    rows = [
        {"key": CHECK, "title": "night pass", "status": "info",
         "detail": record["line"] if record else "no night pass has run on this installation",
         "remedy": None}
    ]
    # Each field a landing needs is a row, so human output names it too.
    for name, title in (
        ("outcome", "outcome"), ("step", "step"), ("cause", "cause"),
        (faults.FILE_KEY, "traceback file"), ("gate_run", "gate run"),
        ("rehearsal_verdict", "rehearsal verdict"), ("pass_run", "pass run"),
        ("land_name", "pass name"), ("staging", "staging folder"), ("next", "next"),
    ):
        if record and record.get(name):
            rows.append({"key": f"sync.night.{name}", "title": title, "status": "info",
                         "detail": str(record[name]), "remedy": None})
    # A firing refused over an owed pass by a fault of its own (U1226).
    refused_by = record.get("firing") if record and _owed(record) else None
    if isinstance(refused_by, dict) and refused_by.get(faults.FILE_KEY):
        rows.append({"key": f"sync.night.firing.{faults.FILE_KEY}",
                     "title": "the refused firing's traceback file", "status": "info",
                     "detail": str(refused_by[faults.FILE_KEY]), "remedy": None})
    # The latest firing's own power: a refused firing kept over an owed record
    # sits under ``firing``, and the record's top is the owed pass's.
    latest = record.get("firing") if record and isinstance(record.get("firing"), dict) else record
    if latest and isinstance(latest.get(POWER_KEY), bool):
        power = "on battery" if latest[POWER_KEY] else "on mains power"
        rows.append({"key": f"sync.night.{POWER_KEY}", "title": "power at the start",
                     "status": "info", "detail": power, "remedy": None})
    if record and record.get("download_refused"):
        refused = ", ".join(
            f"{row.get('item_id')} ({row.get('reason')})" for row in record["download_refused"]
        )
        rows.append({"key": "sync.night.download_refused", "title": "download refused",
                     "status": "info", "detail": refused, "remedy": None})
    if record and record.get("set_aside"):
        moved = "; ".join(
            f"{row.get('file')} is now {row.get('moved_to')}"
            + (f", {row['kept']} kept" if row.get("kept") else "")
            for row in record["set_aside"]
        )
        rows.append({"key": "sync.night.set_aside", "title": "second copies set aside",
                     "status": "info", "detail": moved, "remedy": None})
    if record and record.get("leftovers"):
        rows.append({"key": "sync.night.leftovers", "title": "left behind", "status": "info",
                     "detail": f"{record['leftovers']} track(s), named by crate sync leftovers "
                     f"once the pass is marked ({record.get('leftovers_log')})", "remedy": None})
    retry = _retry_for(record)
    rows.extend(night_retry.attempt_rows(retry))
    pending = night_retry.pending_words(retry, _clock())
    if pending:
        rows.append({"key": "sync.night.retry.pending", "title": "retry pending",
                     "status": "info", "detail": pending, "remedy": None})
    return ctx.envelope(
        data={"checks": rows, "summary": {"night": record, "retry": retry}},
        outcome=Outcome.NO_OP,
    )


def _retry_for(record: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """The retry of the last record's night (U1140), None for another night or unread."""
    try:
        retry = night_retry.read()
    except ValueError:
        return None
    if retry is None or (record and retry.get("night") != record.get("night")):
        return None
    return retry


def _envelope(
    ctx: Context, firing: _Firing, record: Mapping[str, Any], *, outcome: Outcome,
    code: ExitCode = ExitCode.OK, pending: PendingHumanAction | None = None,
    warnings: Sequence[Mapping[str, str]] = (), child: Mapping[str, Any] | None = None,
) -> Envelope:
    return ctx.envelope(
        data={
            "checks": [
                {"key": CHECK, "title": "night pass", "status": "info",
                 "detail": record["line"], "remedy": None}
            ],
            "summary": {"night": dict(record), "sync_land": dict(child or {})},
        },
        outcome=outcome,
        code=code,
        pending=pending,
        warnings=warnings,
    )


def _why(cause: Cause) -> dict[str, Any]:
    """The cause as the record keeps it, and the file its traceback is in, or None (U1226)."""
    return {
        "cause": f"{cause.reason}: {cause.message}",
        faults.FILE_KEY: (cause.detail or {}).get(faults.FILE_KEY),
        faults.UNWRITTEN_KEY: (cause.detail or {}).get(faults.UNWRITTEN_KEY),
    }


def _first_step(cause: Cause) -> str | None:
    """The cause's first step that a line may carry: never the one naming the
    traceback's file, since the line is read in the app and the file is this account's."""
    kept = (cause.detail or {}).get(faults.FILE_KEY)
    return next(
        (step for step in cause.remediation.steps if not kept or str(kept) not in step), None
    )


def _refused(
    firing: _Firing, error: CratekitError, last: Mapping[str, Any] | None
) -> CratekitError:
    """A refusal before or around the pass, its record written and carried.

    A refusal never erases what is owed: an owed record is kept whole, with only
    its line and ``firing`` saying this firing was refused.
    """
    cause = error.cause
    try:
        # Another firing may have begun or ended since this one read the record,
        # and what it wrote is never written over with what stood before (U1226).
        standing = settle(read_status())
    except ValueError:
        standing = None
    if standing is not None and standing.get("run_id") != firing.run_id:
        last = standing
    if cause.reason == provider_gate.NIGHT:
        line_head = "refused: the night's provider budget"
    elif cause.reason == staging_lock.HELD:
        line_head = "refused: another pass is staging"
    else:
        line_head = "refused"
    step = _first_step(cause)
    if (cause.detail or {}).get(REFUSAL_KEY) == OFFLINE:
        # Plain words first, the clause the menu bar app shows as the cause, short
        # enough that its title is never cut (U1069).
        line = (
            f"{firing.head}: refused: no internet at "
            f"{_local_time(_clock())}, no calls; {cause.message}"
        )
    else:
        line = f"{firing.head}: {line_head}: {cause.message}"
    line += _retry_words(firing, cause, line)
    # The firing's own act and power, kept beside an owed record's (U982).
    where = {"step": BEFORE_PASS, **_why(cause)}
    refusal = {"outcome": REFUSED, "night": firing.night, "run_id": firing.run_id,
               "ended": _iso(_clock()), "reason": cause.reason, "line": line, "next": step, **where,
               **{key: firing.fields[key] for key in (POWER_KEY,) if key in firing.fields}}
    if _owed(last) and last is not None:
        record = dict(last)
        pass_line = _owed_line(last)
        record.update(
            firing=refusal,
            pass_line=pass_line,
            line=f"{line}; still owed: {pass_line}",
        )
    else:
        record = firing.record(
            REFUSED, line, reason=cause.reason, next=step, firing=refusal, **where
        )
    trouble = _write_status(record)
    detail = {**dict(cause.detail or {}), "sync_night": record}
    if trouble:
        detail["status_unwritten"] = trouble
    return rebuilt(error, dataclasses.replace(cause.at(VERB), detail=detail))


def _retry_words(firing: _Firing, cause: Cause, line: str) -> str:
    """The refusal's clause on retrying (U1140), and the retry kept or written.

    A retry refused offline or for a drive away (:data:`night_retry.WAITS`) takes
    a try, refused for anything else takes none; a firing of the schedule
    refused for either schedules the retry. Any other
    refusal of a firing of the schedule says nothing and schedules nothing.
    """
    waits = night_retry.waits_for(cause)
    if firing.retry is not None:
        try:
            now_kept = night_retry.read()
        except ValueError:
            now_kept = None
        if now_kept != firing.retry:
            # Ended or changed meanwhile, by remove or a firing by hand: left as it is.
            return "; the retry changed while this firing ran, so it is left as it is"
        kept, words = night_retry.after_refusal(
            firing.retry, _clock(), waits=waits, reason=cause.reason, line=line
        )
        trouble = night_retry.write(kept)
        return f"; {words}" + (f" ({trouble})" if trouble else "")
    if waits is None:
        return ""
    return "; " + night_retry.schedule(
        firing.night, firing.started, line, waits=waits, run_id=firing.run_id
    )


def _no_retry(ctx: Context, why: str) -> Envelope:
    """``--retry`` with nothing pending: said, nothing run and nothing written (U1140)."""
    return ctx.envelope(
        data={
            "checks": [
                {"key": CHECK, "title": "night pass", "status": "info",
                 "detail": f"no retry ran: {why}", "remedy": None}
            ],
            "summary": {"night": None, "retry": None},
        },
        outcome=Outcome.NO_OP,
    )


def sync_night(ctx: Context) -> Envelope:
    """Take one sync pass, unattended, to its landing gate. See the module docstring."""
    if getattr(ctx.args, "last", False):
        return _show_last(ctx)
    started = _clock()
    retry: dict[str, Any] | None = None
    if getattr(ctx.args, "retry", False):
        retry, why = night_retry.due(started)
        if retry is None:
            return _no_retry(ctx, why)
    firing = _Firing(
        night=night_budget.night_of(started), started=started, run_id=ctx.run.run_id,
        retry=retry,
    )
    power = preflight.on_battery()
    if power is not None:
        # Absent when unread, never a guess (U982).
        firing.fields[POWER_KEY] = power
    try:
        last = settle(read_status())
    except ValueError:
        # An unreadable record continues nothing; the folder check still guards.
        last = None
    ended: Envelope | CratekitError | None = None
    dispatched: tuple[int, dict[str, Any]] | None = None
    try:
        _no_answer(ctx)
        cfg = tail.load_config(_ORIGIN)
        _drives_mounted(cfg)
        _online()
        with staging_lock.held("crate sync night", run_id=ctx.run.run_id):
            # Read again under the lock, so no other firing rewrites it meanwhile.
            try:
                last = settle(read_status(), cfg)
            except ValueError:
                last = None
            rb_writer.assert_rekordbox_closed("crate sync night")
            _no_live_job()
            pass_run = _continued(last)
            if pass_run is None:
                _nothing_waits(cfg, last)
            # Past every check: a retry is done, a firing of the schedule ends any
            # retry left from before (U1140).
            if retry is not None:
                # Read again under the lock, so a retry another firing ended
                # meanwhile never runs a second pass.
                retry, why = night_retry.due(started)
                if retry is None:
                    return _no_retry(ctx, why)
                firing.retry = retry
                firing.fields["retry"] = night_retry.number(retry)
                trouble = night_retry.write(night_retry.ran(retry, started))
                if trouble:
                    # Unrecorded, the next slot would run the pass again.
                    return _no_retry(ctx, trouble)
            else:
                night_retry.clear()
            settings = provider_gate.GateSettings.from_config(cfg)
            opened = night_budget.open_night(cfg.provider.night_calls, now=started)
            firing.fields.update(budget=opened.budget, spent_tonight=opened.spent_before)
            argv = [*LAND_ARGV, *((PASS_RUN_FLAG, pass_run) if pass_run else ())]
            # THE START FIRST, past every refusal, so a night killed in its pass
            # reads as started and never ended (U1226).
            _write_status(_begun(firing, pass_run))
            try:
                with provider_gate.night(
                    opened.start,
                    opened.remaining,
                    opened.night,
                    calls_per_hour=cfg.provider.night_calls_per_hour,
                    settings=settings,
                ):
                    code, envelope = tail.dispatch(argv)
            except CratekitError:
                raise
            except (Exception, SystemExit) as exc:  # noqa: BLE001 - ended as a pass that gave this cause
                met = faults.cause_of(exc, firing.run_id)
                code, envelope = int(met.code), {"cause": met.to_json()}
            finally:
                try:
                    spent = night_budget.close_night(opened)
                except Exception:  # noqa: BLE001 - how the pass ended is what is reported
                    # The mark stands, so the next firing charges it to the
                    # night, and the line says the calls were not read (U1226).
                    spent = None
                firing.fields.update(
                    calls=spent,
                    spent_tonight=None if spent is None else opened.spent_before + spent,
                )
            dispatched = code, envelope
            # THE RECORD FIRST, so a firing stopped while it cuts still leaves
            # what the pass owes (U1040); then the phone's clips, bounded and
            # never fatal, and the record written again saying them. All of it
            # UNDER THE STAGING LOCK, so no other firing writes a record between
            # the two and has it overwritten.
            ended = _settled(ctx, firing, code, envelope, continued=pass_run)
            firing.fields[CLIPS_KEY] = _cut_clips(cfg, ctx)
            ended = _settled(ctx, firing, code, envelope, continued=pass_run)
            if retry is not None:
                _retry_ended()
    except (Exception, SystemExit) as exc:  # noqa: BLE001 - a record is left whatever was raised
        met = (
            exc if isinstance(exc, CratekitError)
            else CratekitError(faults.cause_of(exc, firing.run_id))
        )
        if dispatched is None:
            raise _refused(firing, met, last) from None
        # PAST THE PASS NOTHING IS A REFUSAL OF IT (U1226): what the pass left on
        # the record stays, and its own failure is the one reported.
        if not isinstance(ended, CratekitError):
            code, envelope = dispatched
            unsaid = ended is None and envelope.get("cause")
            ended = CratekitError(_cause_of(code, envelope)) if unsaid else met
    if isinstance(ended, CratekitError):
        raise ended
    return ended


def _begun(firing: _Firing, continued: str | None) -> dict[str, Any]:
    """The record a firing leaves as its pass begins, holding what it continues (U1226)."""
    begun = f"{firing.head}{f', continuing pass {continued}' if continued else ''}: started"
    return firing.record(
        STARTED, begun, begun=begun, ended=None, pass_run=continued, continue_pass=continued,
        next=None,
    )


def _retry_ended() -> None:
    """Put the pass's outcome and line on the retry that ran it (U1140)."""
    try:
        state, record = night_retry.read(), read_status()
    except ValueError:
        return
    if state is not None and state["status"] == night_retry.RAN:
        night_retry.write(night_retry.ended(
            state, record.get("outcome") if record else None,
            record.get("line") if record else None,
        ))


def _settled(
    ctx: Context, firing: _Firing, code: int, envelope: Mapping[str, Any], *, continued: str | None
) -> Envelope | CratekitError:
    """:func:`_ended`'s answer, its refusal returned rather than raised.

    Called under the staging lock, where a raise would read as a refusal of the
    firing itself rather than as how its pass ended.
    """
    try:
        return _ended(ctx, firing, code, envelope, continued=continued)
    except CratekitError as stopped:
        return stopped


def _ended(
    ctx: Context, firing: _Firing, code: int, envelope: Mapping[str, Any], *, continued: str | None
) -> Envelope:
    """Read how the pass ended, write the record, and answer with the night's envelope."""
    summary = _summary(envelope)
    firing.fields.update(_pass_fields(summary))
    if continued and not firing.fields.get("pass_run"):
        firing.fields["pass_run"] = continued
    spend = _spend_words(firing)
    refused = firing.fields.get("download_refused") or []
    if refused:
        # Name each track the download refused, since it lands without them.
        spend += f"; {len(refused)} track(s) refused by the download: " + ", ".join(
            f"{row['item_id']} ({row['reason']})" for row in refused
        )
    if aside := firing.fields.get("set_aside"):
        spend += f"; {len(aside)} second copy(s) of one recording set aside"
    spend += _pair_words(firing) + _move_words(firing)
    head = firing.head
    if continued:
        head += f", continuing pass {continued}"
    warnings = [
        dict(w) for w in envelope.get("warnings") or () if isinstance(w, dict) and w.get("code")
    ]
    outcome = envelope.get("outcome")
    if outcome == str(Outcome.PENDING) and _pairs_alone_unacknowledged(summary):
        # U1089. Nothing to land, the pairs wanting the acknowledgment the night
        # never mints: said on the line, never a wait the next firing owes.
        outcome = str(Outcome.NO_OP)
        code = int(ExitCode.OK)
    if outcome == str(Outcome.PENDING):
        stopped = str(summary.get("stopped_at") or "")
        steps = _pending_steps(envelope)
        pass_run = firing.fields.get("pass_run")
        if stopped == tail.LAND_GATE:
            gate_run = firing.fields.get("gate_run")
            line = (
                f"{head}: downloaded, tagged, analysed and named, and waits at the "
                f"landing gate under run {gate_run}; {spend}; at the Mac, the crate-sync "
                f"skill lands it from crate sync night --last"
            )
            record = firing.record(
                WAITING_GATE, line, gate=tail.LAND_GATE,
                next="the crate-sync skill's landing step, with the gate run, pass and "
                "staging folder crate sync night --last names",
            )
        elif stopped == tail.ACK_STOP:
            then = f"crate sync land --pass-run {pass_run}" if pass_run else "crate sync land"
            line = (
                f"{head}: downloaded, tagged, analysed and named, and the landing waits "
                f"for the backup acknowledgment, which the night never mints; {spend}; "
                f"at the Mac: crate session ack --as session, then {then}"
            )
            record = firing.record(
                WAITING_ACK, line, gate=tail.ACK_STOP,
                next=f"crate session ack --as session, then {then}",
            )
        else:
            gate = stopped or "a step's gate"
            line = f"{head}: waits for a person at {gate}; {spend}"
            record = firing.record(WAITING, line, gate=gate, next=steps[0] if steps else None)
        trouble = _write_status(record)
        pending = PendingHumanAction(
            kind="external_step",
            id=f"sync-night-{firing.night}",
            summary=line,
            verify_verb="sync.land",
            steps=(*steps,) if steps else ((record["next"],) if record["next"] else ()),
        )
        return _envelope(
            ctx, firing, record, outcome=Outcome.PENDING, code=ExitCode.PENDING_HUMAN,
            pending=pending, warnings=_with(warnings, trouble), child=summary,
        )
    if code == int(ExitCode.OK) and outcome in (str(Outcome.OK), str(Outcome.NO_OP)):
        stopped = summary.get(sync_pair_step.ENDED_AT) or summary.get("stopped_at")
        line = f"{head}: nothing new to land (the pass ended at its {stopped} step); {spend}"
        pair_run = firing.fields.get("pair_run")
        then = (
            f"answer the pair run {pair_run}: the crate-sync skill's pair step, or Approve it "
            f"in the menu bar app's approval window"
            if pair_run
            else (
                f"answer the twins' move, run {firing.fields['twin_moves_run']}: the crate-sync "
                f"skill's pair step, or Approve it in the menu bar app's approval window"
            )
            if firing.fields.get("twin_moves_state") == sync_owned_step.WAITING
            else None
        )
        record = firing.record(NOTHING, line, gate=None, next=then)
        trouble = _write_status(record)
        return _envelope(
            ctx, firing, record, outcome=Outcome.NO_OP, warnings=_with(warnings, trouble),
            child=summary,
        )
    cause = _cause_of(code, envelope)
    detail = cause.detail or {}
    step = summary.get("stopped_at")
    if int(cause.code) in {int(c) for c in gates.GATE_CODES}:
        # A gate a step of the pass refuses at, other than the landing's, waits here.
        gate = str(detail.get("gate") or cause.reason)
        line = f"{head}: waits for a person at {gate}: {cause.message}; {spend}"
        record = firing.record(
            WAITING, line, gate=gate, reason=cause.reason, step=step, **_why(cause),
            next=cause.remediation.steps[0] if cause.remediation.steps else None,
        )
        trouble = _write_status(record)
        pending = PendingHumanAction(
            kind="external_step",
            id=f"sync-night-{firing.night}",
            summary=line,
            verify_verb="sync.land",
            steps=tuple(cause.remediation.steps),
        )
        return _envelope(
            ctx, firing, record, outcome=Outcome.PENDING, code=ExitCode.PENDING_HUMAN,
            pending=pending, warnings=_with(warnings, trouble), child=summary,
        )
    pass_run = firing.fields.get("pass_run")
    again = pass_run if cause.reason in CONTINUES and pass_run else None
    if again:
        then = f"the next firing continues pass {again}, or at the Mac: crate sync land --pass-run {again}"
    else:
        then = _first_step(cause) or "read crate sync night --last"
    line = f"{head}: stopped, {cause.reason}: {cause.message}; {spend}; {then}"
    record = firing.record(
        STOPPED, line, reason=cause.reason, continue_pass=again, next=then, step=step, **_why(cause)
    )
    trouble = _write_status(record)
    steps = (then, *(s for s in cause.remediation.steps if s != then))
    carried = {**dict(detail), "sync_night": record}
    if trouble:
        carried["status_unwritten"] = trouble
    raise CratekitError(
        dataclasses.replace(
            cause.at(VERB),
            remediation=dataclasses.replace(cause.remediation, steps=steps),
            detail=carried,
        )
    )


def _with(warnings: list[dict[str, Any]], trouble: str | None) -> list[dict[str, Any]]:
    if trouble:
        return [*warnings, {"code": "sync-night-status-unwritten", "message": trouble}]
    return warnings


__all__ = [
    "CHECK",
    "CONTINUES",
    "LAND_ARGV",
    "NOTHING",
    "OFFLINE",
    "OUTCOMES",
    "REFUSED",
    "STARTED",
    "STATUS_KEY",
    "STATUS_SCHEMA",
    "STOPPED",
    "VERB",
    "WAITING",
    "WAITING_ACK",
    "WAITING_GATE",
    "build",
    "provider_hosts",
    "read_status",
    "status_path",
    "sync_night",
]
