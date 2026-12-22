"""``crate intake land-set``: identified sets taken to their landing gates in one verb (U1135).

One or more finished ``intake set`` jobs, each taken in the order given from
its missing tracks to the gate of its own landing: ``intake missing --job``
over the set's own staging folder, ``acquire download --into`` that folder,
then the tail, the rehearsal when the rule requires one and ``intake land
--set``, all :mod:`cratekit.cli.tail`'s, shared with ``sync land`` (U190).
Each step is the verb a person would type, run through the real dispatcher
under its own run and gates, so nothing is decided twice.

Rules that shape it. EVERY SET IS ITS OWN BATCH: its download lands in
``<download staging>/set-<job>``, never the staging root, and its landing
takes that folder alone, so a file another download left in the root is
never moved or landed here. A refusal ends its own set and the next goes on.
A set that stops for a person, at its landing's gate or the backup
acknowledgment, ENDS THE RUN THERE: the sets after it are named and planned
by running the same command again once that landing is answered, so the
next set's plan, and its missing list, are always read after the earlier
set's landing (R-1870), and a track two sets miss is downloaded once when
the earlier set waits at its gate (twice when it stopped on a refusal). Each
set's missing list is read every run: a set whose playlist a landing
recorded, with nothing left to download and nothing in its folder, is
landed; one asking for a track again is taken on, its missing list and its
download a part of their own, numbered by the landings recorded for the set. A set with nothing to
download and nothing staged plans ``intake inspiration`` to its gate
instead, since an empty landing writes no playlist, and rehearses that plan
on a copy when the rule requires one (U1180), so its gate waits reading
``equal`` or ``skipped``. It refuses while
rekordbox or a backup is running, holds the staging lock, answers only
``name apply``'s confirm inline, as ``sync land`` does, never a landing's
gate, never mints an acknowledgment, opens rekordbox or writes a beat grid.
"""

from __future__ import annotations

import argparse
import dataclasses
import shlex
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

from cratekit.cli import gates, registry, sync_land, sync_pair_step, tail
from cratekit.cli.output import Envelope, PendingHumanAction
from cratekit.cli.tail import (
    ACK_STOP,
    ANALYZE,
    GUESS,
    LAND,
    LAND_VERB,
    NAME,
    REHEARSE,
    RESTAMP,
    TAG,
)
from cratekit.core import config, jobs, staging_lock
from cratekit.core.cause import CratekitError, Outcome, rebuilt, refuse
from cratekit.core.exit_codes import ExitCode

if TYPE_CHECKING:  # pragma: no cover - import cycle avoidance for typing only
    from cratekit.cli import Context

_ORIGIN = ("cli.land_set",)

#: The verb's name, its check namespace and the words that run it again.
VERB = "intake.land-set"
WORDS: tuple[str, ...] = ("intake", "land-set")
NAMESPACE = "intake.land_set"

#: The steps in order, each set's checks keyed ``intake.land_set.<job>.<step>``;
#: ``inspiration`` stands in for the tail and the landing when nothing lands.
PREFLIGHT = sync_land.PREFLIGHT
MISSING = sync_land.MISSING
DOWNLOAD = sync_land.DOWNLOAD
INSPIRATION = "inspiration"
STEPS: tuple[str, ...] = (
    PREFLIGHT, MISSING, DOWNLOAD, TAG, GUESS, ANALYZE, RESTAMP, NAME, REHEARSE, LAND, INSPIRATION,
)

#: A set's own staging folder, ``<download staging>/set-<job>``.
FOLDER_PREFIX = "set-"

#: The flags this verb hands the verbs it runs: the set's folder to ``intake
#: missing`` (and where its list goes) and the set to ``intake land``.
STAGING_FLAG = "--staging"
OUT_FLAG = "--out"
SET_FLAG = "--set"

#: The backfill and its gate, the one an all owned set stops at.
INSPIRATION_VERB = "intake.inspiration"
INSPIRATION_GATE = tail.INSPIRATION_GATE

#: Where each set ended, on its summary.
LANDED = "landed"
WAITING = "waiting"
STOPPED = "stopped"
NOTHING = "nothing"
NOT_STARTED = "not-started"

#: The warning naming a set that stopped on its own refusal, and the one
#: naming the tracks its download refused for good.
STOPPED_WARNING = "intake-land-set-stopped"
REFUSED_WARNING = "intake-land-set-download-refused"


def build(parser: argparse.ArgumentParser, entry: registry.Entry) -> None:
    del entry
    parser.add_argument(
        "jobs",
        nargs="+",
        metavar="JOB",
        help=(
            "a finished intake set job, as crate intake set printed it; several are "
            "taken in the order given, each in a staging folder of its own"
        ),
    )
    parser.set_defaults(_handler=intake_land_set)


def folder_of(cfg: config.Config, job_id: str) -> Path:
    """The set's own staging folder, absolute: ``<download staging>/set-<job>``."""
    return cfg.paths.download_staging.expanduser().absolute() / f"{FOLDER_PREFIX}{job_id}"


def again_command(job_ids: Sequence[str]) -> str:
    """The command that takes ``job_ids`` on, as every way on prints it."""
    return shlex.join(["crate", *WORDS, *job_ids])


def _chain(ctx: Context, job_id: str | None, job_ids: Sequence[str]) -> tail.Chain:
    """One set's record, or with no ``job_id`` the run's own, keyed under the namespace."""
    return tail.Chain(
        progress=ctx.progress,
        namespace=f"{NAMESPACE}.{job_id}" if job_id else NAMESPACE,
        title=f"intake land-set {job_id}" if job_id else "intake land-set",
        steps=STEPS,
        origin=_ORIGIN,
        again=f"run it again: {again_command(job_ids)}",
        summary={
            "job": job_id,
            "state": None,
            "staging": None,
            "steps": [],
            "commands": [],
            "stopped_at": None,
            "download_refused": [],
            "replaced": [],
        },
    )


# ---------------------------------------------------------------------------
# Before any set: the jobs named, and nothing running that a write must wait on
# ---------------------------------------------------------------------------


def _distinct(given: Sequence[str]) -> list[str]:
    """The job ids in the order given, each once, or the refusal for a blank one."""
    job_ids = [str(one).strip() for one in given]
    if any(not one for one in job_ids):
        raise refuse(
            "intake-list-unusable",
            "an empty job identifier was given, so it names no set to land; nothing was run",
            steps=("name each finished intake set job as crate intake set printed it",),
            origin=_ORIGIN,
        )
    return list(dict.fromkeys(job_ids))


def _sets_or_refuse(job_ids: Sequence[str]) -> None:
    """Each id a finished ``intake set`` job, read before anything is downloaded.

    The set job's own reading, which refuses a job of another verb and one
    not finished, naming how to finish it.
    """
    from cratekit.intake import set_playlist  # noqa: PLC0415 - one module's reading

    with jobs.open_store() as store:
        for job_id in job_ids:
            set_playlist.set_job_or_refuse(store, job_id)


# ---------------------------------------------------------------------------
# One set
# ---------------------------------------------------------------------------


def _staged(folder: Path) -> int:
    """How many files in ``folder`` a landing would take; none when it is not there."""
    from cratekit.intake import landing  # noqa: PLC0415 - one module's reading

    return len(landing.listing(folder)) if folder.is_dir() else 0


def _landed(cfg: config.Config, chain: tail.Chain, folder: Path) -> bool:
    """Whether a landing recorded the set's playlist, asked once nothing is left to land.

    READ ONLY AFTER THE MISSING LIST AND THE DOWNLOAD FOUND NOTHING and its
    folder holds no file, so a set landed in part, whose missing list asks for
    a track again (a review question answered since), is taken on, never
    passed over as landed.
    """
    from cratekit.intake import set_playlist  # noqa: PLC0415 - one module's reading

    names = set_playlist.recorded_names(cfg, str(chain.summary["job"]))
    if not names:
        return False
    chain.summary["playlist"] = names[0]
    chain.note(
        LANDED, "info",
        f"a landing recorded this set's playlist {names[0]}, nothing of it is left to "
        f"download and {folder} holds nothing to land, so the set is landed",
    )
    return True


def lists_of(cfg: config.Config, job_id: str) -> Path:
    """The folder this part of the set's missing list is written in, absolute.

    ONE PER PART, NUMBERED BY THE LANDINGS RECORDED FOR THE SET: a run again
    over a set still waiting reads the same list and so the same download
    job, and once a landing is recorded the next part's list is a new file,
    neither refused over the earlier copy nor read as the earlier download.
    """
    from cratekit.intake import missing_cli, set_playlist  # noqa: PLC0415 - one module's words

    part = len(set_playlist.landings(cfg, job_id)) + 1
    root = cfg.paths.download_staging.expanduser().absolute()
    return root / missing_cli.LISTS_DIR / f"{FOLDER_PREFIX}{job_id}-{part}"


def _missing(chain: tail.Chain, job_id: str, folder: Path, out: Path) -> sync_land.Listed:
    """The set's missing list over its own folder, or :class:`tail.Done` when nothing lands."""
    argv = ["intake", "missing", "--job", job_id, STAGING_FLAG, str(folder), OUT_FLAG, str(out)]
    summary = tail.summary_of(tail.required(chain, MISSING, argv))
    unnamed = int(summary.get("unlisted") or 0)
    asked = int(summary.get("offered") or 0)
    chain.summary["not_nameable"] = unnamed
    chain.summary["offered"] = asked
    listed = summary.get("list")
    staged = int(summary.get("staged") or 0)
    said = (
        f"owned {summary.get('owned', 0)}, waiting on a review question {asked}, "
        f"missing and not nameable on the provider {unnamed}"
    )
    if not listed and not staged:
        chain.check(MISSING, "info", f"the set lists nothing to download ({said})")
        raise tail.Done(MISSING)
    chain.check(
        MISSING, "ok",
        f"{summary.get('written', 0) if listed else 0} missing track(s) listed"
        + (f" at {listed}" if listed else "")
        + (f"; {staged} staged already in {folder} by this set's earlier download" if staged else "")
        + f" ({said})",
    )
    return sync_land.Listed(
        path=Path(str(listed)) if listed else None, land_name="", staged=staged
    )


def _inspiration(chain: tail.Chain, job_id: str) -> None:
    """``intake inspiration --job`` planned to its gate, for a set with nothing to land.

    Ends by :class:`tail.Attend` at the gate, rehearsed when the rule requires
    it, or at the acknowledgment, by :class:`tail.Done` when it has nothing to
    write, else :class:`tail.Stop`.
    """
    argv = ["intake", "inspiration", "--job", job_id]
    cause = _asked(chain, argv)
    detail = cause.detail or {}
    if cause.reason == tail.GATE_STOP and detail.get("gate") == INSPIRATION_GATE:
        cause = _rehearsed(chain, argv, cause)
    _lift_playlist(chain, cause)
    raise tail.Attend(INSPIRATION, argv, cause)


def _asked(chain: tail.Chain, argv: Sequence[str]) -> Any:
    """The stop for a person ``intake inspiration`` ends at; its own end raised otherwise."""
    code, envelope = chain.call(INSPIRATION, argv)
    if tail.succeeded(code, envelope):
        chain.check(INSPIRATION, "info", "intake inspiration planned nothing to write")
        raise tail.Done(INSPIRATION)
    cause = tail.cause_of(chain, INSPIRATION, argv, code, envelope)
    if cause.reason == ACK_STOP or cause.code in gates.GATE_CODES:
        return cause
    raise tail.Stop.of(INSPIRATION, cause)


def _rehearsed(chain: tail.Chain, argv: Sequence[str], cause: Any) -> Any:
    """Rehearse the playlist waiting at its gate, and answer the gate to leave waiting (U1180).

    Under the gate's own run and only when the rule requires one, as ``sync
    pair``'s step does (U1095): a plan that only adds is answered ``skipped``
    and copies nothing. One that rehearsed is shown again under the run, so
    the gate's screen carries the verdict it is answered over. A REHEARSAL IT
    COULD NOT MAKE IS A WARNING ROW and the gate waits as it was shown, its
    apply refused; the command it names takes a run of its own, since a failed
    rehearsal may keep its area under this one.
    """
    from cratekit.intake import inspiration_cli  # noqa: PLC0415 - one module's word

    run = str((cause.detail or {}).get("run_id") or "")
    under = [*(["--run", run] if run else []), *argv]
    said, reason, why = sync_pair_step.rehearsal_of(
        *chain.call(REHEARSE, [*under, tail.REHEARSE_FLAG, tail.IF_REQUIRED_FLAG])
    )
    if said is None:
        by_hand = shlex.join(["crate", *argv, tail.REHEARSE_FLAG])
        chain.summary["rehearsal"] = {
            "verdict": tail.REHEARSAL_FAILED, "reason": reason, "cause": why,
        }
        chain.check(
            REHEARSE, "warn",
            f"the set's playlist needs a rehearsal this run could not make ({reason}: "
            f"{why}), so an apply at {INSPIRATION_GATE} is refused until {by_hand} rehearses it",
        )
        return cause
    if said.get("verdict") == tail.VERDICT_SKIPPED:
        kept = str(said.get("reason") or "adds only")
        chain.summary["rehearsal"] = {
            "verdict": tail.VERDICT_SKIPPED, "plan_digest": said.get("plan_digest"),
            "reason": kept,
        }
        chain.check(REHEARSE, "info", f"the set's playlist is not rehearsed: {kept}")
        return cause
    chain.summary["rehearsal"] = {
        "verdict": sync_pair_step.REHEARSAL_REHEARSED, "rehearsal_run": said.get("run"),
        "plan_digest": said.get("plan_digest"),
    }
    chain.check(REHEARSE, "ok", "the set's playlist was rehearsed on a copy and read back")
    # Its note says to run the verb, which here would open a second gate beside this one.
    chain.warnings[:] = [
        one for one in chain.warnings if one["code"] != inspiration_cli.REHEARSED
    ]
    return _asked(chain, under)


def _lift_playlist(chain: tail.Chain, cause: Any) -> None:
    """The batch, the playlist and its counts, read off the gate's screen onto the summary."""
    shown = (cause.detail or {}).get("shown")
    if not isinstance(shown, dict):
        return
    if shown.get("lands in"):
        chain.summary["batch"] = Path(str(shown["lands in"])).name
    if shown.get("set playlist"):
        chain.summary["playlist"] = str(shown["set playlist"])
    for key, said in (("members", "set tracks"), ("left_out_of_playlist", "set left out")):
        if isinstance(shown.get(said), int):
            chain.summary[key] = shown[said]


def _one(cfg: config.Config, chain: tail.Chain) -> tail.Attend | tail.Stop | None:
    """Take one set as far as it goes: its stop for a person, its own refusal, or None."""
    job_id = str(chain.summary["job"])
    folder = folder_of(cfg, job_id)
    chain.summary["staging"] = str(folder)
    landing = [SET_FLAG, job_id]
    try:
        try:
            with chain.timed(MISSING):
                listed = _missing(chain, job_id, folder, lists_of(cfg, job_id))
            with chain.timed(DOWNLOAD):
                chain.summary["downloaded"] = sync_land.download(
                    chain, listed, cfg, into=folder, refused_code=REFUSED_WARNING
                )
        except tail.Done:
            # NOTHING TO LAND: a set a landing recorded is landed, any other's
            # playlist is the backfill's; files its earlier download left in
            # its folder still take the tail.
            if not _staged(folder):
                if _landed(cfg, chain, folder):
                    chain.summary["state"] = LANDED
                    return None
                with chain.timed(INSPIRATION):
                    _inspiration(chain, job_id)
        tail.through_name(chain, folder, cfg)
        tail.rehearse(chain, folder, landing)
        tail.land(chain, folder, landing)
    except tail.Done as done:
        chain.summary["stopped_at"] = done.step
        chain.summary["state"] = NOTHING
    except tail.Attend as stop:
        _lift_playlist(chain, stop.cause)
        chain.summary["state"] = WAITING
        _genre_left(chain)
        return stop
    except tail.Stop as stop:
        _stopped(chain, stop)
        _genre_left(chain)
        return stop
    _genre_left(chain)
    return None


def _genre_left(chain: tail.Chain) -> None:
    """The files the tail left with no genre, named on the summary when the guess ran."""
    guessed = chain.summary.get("guess")
    refused = chain.summary.get("refused")
    chain.summary["no_genre"] = {
        "left": int(guessed.get("left") or 0) if isinstance(guessed, dict) else None,
        "refused_files": list(refused.get("files") or ()) if isinstance(refused, dict) else [],
    }


def _stopped(chain: tail.Chain, stop: tail.Stop) -> None:
    """A set's own refusal, kept on its record; the next set goes on."""
    cause = stop.error.cause
    remedy = cause.remediation.remedy
    chain.check(stop.step, "fail", cause.message, remedy=str(remedy) if remedy else None)
    chain.summary["state"] = STOPPED
    chain.summary["stopped_at"] = stop.step
    chain.summary["cause"] = {
        "reason": cause.reason,
        "message": cause.message,
        "steps": list(cause.remediation.steps),
        "detail": dict(cause.detail or {}),
    }
    chain.warnings.append(
        {
            "code": STOPPED_WARNING,
            "message": (
                f"set job {chain.summary['job']} stopped at its {stop.step} step and "
                f"was not landed: {cause.message}"
            ),
        }
    )


# ---------------------------------------------------------------------------
# The run's answer
# ---------------------------------------------------------------------------


@dataclasses.dataclass
class _Run:
    head: tail.Chain
    sets: list[tail.Chain]

    def data(self) -> dict[str, Any]:
        checks = list(self.head.checks)
        each = []
        for chain in self.sets:
            data = chain.data()
            checks.extend(data["checks"])
            each.append(data["summary"])
        states = [str(one.get("state")) for one in each]
        summary = {
            "jobs": each,
            "waiting": [one["job"] for one in each if one.get("state") == WAITING],
            "stopped": [one["job"] for one in each if one.get("state") == STOPPED],
            "not_started": [one["job"] for one in each if one.get("state") == NOT_STARTED],
            "states": states,
        }
        return {"checks": checks, "summary": summary}

    def warnings(self) -> list[dict[str, str]]:
        found = list(self.head.warnings)
        for chain in self.sets:
            found.extend(chain.warnings)
        return found


def _waiting(ctx: Context, run: _Run, chain: tail.Chain, stop: tail.Attend, rest: list[str]) -> Envelope:
    """The PENDING envelope a run ends on when a set waits for a person."""
    landed_after = tail.after_landing(stop) or ()
    job_ids = [str(one.summary["job"]) for one in run.sets]
    after = (
        *landed_after,
        f"then take the next set on: {again_command(job_ids)}"
        if rest
        else f"then run it again to read every set landed: {again_command(job_ids)}",
    )
    said = tail.attended(chain, stop, after=after)
    pending = PendingHumanAction(
        kind=said.kind,
        id=f"intake-land-set-{ctx.run.run_id}",
        summary=f"set job {chain.summary['job']} " + said.summary
        + (f"; set job(s) {', '.join(rest)} wait until it is answered" if rest else ""),
        verify_verb={LAND: LAND_VERB, REHEARSE: LAND_VERB, INSPIRATION: INSPIRATION_VERB}.get(
            stop.step, ctx.entry.name
        ),
        steps=said.steps,
    )
    return ctx.envelope(
        data=run.data(), outcome=Outcome.PENDING, code=ExitCode.PENDING_HUMAN,
        pending=pending, warnings=run.warnings(),
    )


def _ended(run: _Run, error: CratekitError) -> CratekitError:
    """The first stopped set's own refusal, every set's record in its detail."""
    cause = error.cause
    data = run.data()
    if run.warnings():
        data["warnings"] = run.warnings()
    return rebuilt(
        error,
        dataclasses.replace(
            cause,
            remediation=dataclasses.replace(
                cause.remediation,
                steps=(
                    *cause.remediation.steps,
                    f"then run it again, which reads each set again and passes over "
                    f"one already landed: "
                    f"{again_command([str(one.summary['job']) for one in run.sets])}",
                ),
            ),
            detail={**dict(cause.detail or {}), "land_set": data},
        ),
    )


def intake_land_set(ctx: Context) -> Envelope:
    """Take each set to its landing gate. See the module docstring."""
    job_ids = _distinct(ctx.args.jobs)
    with staging_lock.held("crate intake land-set", run_id=ctx.run.run_id):
        return _land_sets(ctx, job_ids)


def _land_sets(ctx: Context, job_ids: list[str]) -> Envelope:
    cfg = tail.load_config(_ORIGIN)
    head = _chain(ctx, None, job_ids)
    with head.timed(PREFLIGHT):
        sync_land.preflight(head, cfg)
    _sets_or_refuse(job_ids)
    run = _Run(head=head, sets=[_chain(ctx, job_id, job_ids) for job_id in job_ids])
    stopped: list[tail.Stop] = []
    for index, chain in enumerate(run.sets):
        stop = _one(cfg, chain)
        if isinstance(stop, tail.Stop):
            stopped.append(stop)
        elif stop is not None:
            # THE NEXT SET WAITS FOR THIS LANDING (R-1870): its missing list
            # and its plan are read only once this one is answered.
            for later in run.sets[index + 1:]:
                later.summary["state"] = NOT_STARTED
            return _waiting(ctx, run, chain, stop, job_ids[index + 1:])
    if stopped:
        raise _ended(run, stopped[0].error)
    return ctx.envelope(data=run.data(), outcome=Outcome.NO_OP, warnings=run.warnings())
