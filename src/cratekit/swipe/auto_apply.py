"""A phone's sync applies its answers with nobody at the gate (U994).

When ``swipe.auto_apply`` is on, ``crate swipe serve`` hands every recorded
batch to a :class:`Runner`, which, once the answers stop coming, runs
``crate swipe apply --unattended`` once
and answers its gate as ``app``, the menu bar app's actor (U962). It is a
CALLER of the run and gate machinery and nothing more: it mints the backup
acknowledgment through the session's own ages rule, drives the verb through
the dispatcher, reads the digest the run offered from the run's own record,
and answers with ``run decide --actor app --expect-digest DIGEST --continue``.
No check the verb makes at a terminal is repeated here, and none is skipped:
the copy, the rehearsal, the gate and the write handle each still refuse.

**What waits.** Any refusal on the way is a wait, and one before the write
writes nothing to the database: rekordbox or its agent running, a backup five days old or of
unknown age, the library's volume away, a rehearsal that fails or differs, a
plan that refuses, a leaving file's Trash this process cannot write (U1036),
any gate but the one it answers. The reason is kept in the
answers store with the run, the phone's History reads it beside each waiting
answer, and the next batch tries again. A refusal the pass makes after rows
have left or favourites were placed is kept as ``partly applied``, said so,
and the next run finishes the rest, or waits on it where it is over the limit below.

**When it starts** (U1229). A batch asks for a run, and the run starts once no
new answer has come for :data:`QUIET_SECONDS`, and never later than
:data:`LIMIT_SECONDS` after the first batch that asked, so a run of swipes is
applied once and swiping that never pauses is applied all the same. Only the
start moves: the wait is the :class:`Runner`'s, holds no lock, and nothing in the
run knows of it. The answers are in the store before the run is asked for and
are read from it when the run starts, so one that arrives during the wait is in
it, one a person's Approve applied meanwhile is no longer waiting, and a service
that dies in the wait leaves them all to the next sync.

**Beside a backup** (U1237). A write is refused while a backup copies the
database, so the wiring's ``dispatch`` asks that first, before a run rehearses
anything and before an answer is recorded, and the run is kept as waiting. The
:class:`Runner` then asks for one more a minute later, at most
:data:`BACKUP_TRIES` in a row, through the wait a batch uses: each is a whole new
run over the answers as they are then, so none is lost or applied twice. A service
told to stop asks no more, and the next sync finds them waiting.

**Over the limit** (U1235). A plan that would remove more tracks than
``swipe.auto_apply_max_removals`` is never answered here: the run stays at its
gate, kept with the count and the limit, until a person approves it on a phone
or at the Mac, and the next batch carries that same run on over the plan as it
is then, so one run waits, not one for each batch. The count is read off the
gate the run stopped at, over the digest it would be answered on, and a count
that cannot be read waits too.

**One at a time.** A batch that arrives while a run is under way marks one
more run, which starts when that one ends; two never run together, and a
phone's Approve (U1010, :mod:`cratekit.swipe.approve`) takes the same lock,
:attr:`Runner.guard`, and the same drive, :func:`attempt`, as its own actor.

It never starts or quits rekordbox, and it never answers any gate but
``swipe.apply.confirm``. Vocals answers and genres chosen are left out of the
unattended plan, so they wait for a person at a terminal.

Layer: modules. The dispatcher and the run record are the command line's, so
they are handed in as a :class:`Wiring` by :mod:`cratekit.cli.swipe_serve`,
the ``swipe serve`` verb's own layer; this names nothing of ``cli`` but
``cli.output``.
"""

from __future__ import annotations

import math
import sys
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

from cratekit.cli.output import timestamp
from cratekit.core import config, session
from cratekit.core.cause import Cause, CratekitError, Remediation
from cratekit.core.exit_codes import ExitCode, Remedy
from cratekit.swipe import answers, plan, store
from cratekit.swipe.apply import FINISH, UNATTENDED_KINDS

#: The verb, as the run records it, so ``--continue`` replays it unattended.
VERB: tuple[str, ...] = ("swipe", "apply", "--unattended")

#: How long no new answer has come before a run a batch asked for starts, and the
#: longest one waits from the first batch that asked (U1229), in seconds.
QUIET_SECONDS = 60.0
LIMIT_SECONDS = 300.0
#: How many runs in a row are asked for again because a backup was copying the
#: database (U1237): half an hour, where a backup of it takes minutes.
BACKUP_TRIES = 30

#: The one gate this answers, and its one option it ever gives.
GATE = "swipe.apply.confirm"
APPLY = "apply"

#: What became of one run.
APPLIED = "applied"
NOTHING = "nothing to apply"
WAITED = "waiting"
#: A refusal after rows had left or favourites were placed: part of the plan
#: stands, and the next run finishes what is left.
PARTLY = "partly applied"
#: The setting read off before a run, or unreadable: nothing ran, and a
#: person applies what waits.
OFF = "off"
#: A person's review brought to the gate and left there unanswered (U1078).
AT_GATE = "at gate"

#: Why a run waited, each said to the phone.
REKORDBOX = "rekordbox-running"
BACKUP = "backup-not-fresh"
#: A backup was copying the database (U1237), which passes on its own.
BACKING_UP = "backup-running"
VOLUME = "volume-away"
REHEARSAL = "rehearsal-refused"
PLAN = "plan-refused"
#: The run offered another digest than the one its answer was bound to (U1010).
STALE = "plan-changed"
#: A leaving file's Trash this process cannot write, refused before a row left (U1036).
TRASH = "trash-unreachable"
#: The plan would remove more tracks than a run with nobody at the gate may (U1235).
OVER_LIMIT = "over-removal-limit"

#: The actions that take a track away, as the phone's and the gate's counts add them:
#: a row leaving, and one a stopped pass left to finish, its file still to go.
REMOVING: frozenset[str] = frozenset({plan.OFFERED, FINISH})

_BY_REASON: Mapping[str, str] = {
    "rekordbox-running": REKORDBOX,
    "backup-acknowledgment-backup-too-old": BACKUP,
    "backup-facts-unreadable": BACKUP,
    "database-backup-running": BACKING_UP,
    "library-volume-unmounted": VOLUME,
    "library-volume-mismatch": VOLUME,
    "decision-digest-mismatch": STALE,
    "trash-unavailable": TRASH,
}

#: The words a phone shows beside a waiting answer, per reason.
SAID: Mapping[str, str] = {
    REKORDBOX: "waits: rekordbox or its agent is running on the Mac; it applies at the next sync after rekordbox is quit",
    BACKUP: "waits: a backup is five days old or its age is unknown; it applies at the next sync after a backup",
    BACKING_UP: "waits: the Mac is backing up the rekordbox database; it applies once that "
    "finishes, within a minute or two of it or at the next sync",
    VOLUME: "waits: the library's volume is not on the Mac; it applies at the next sync once it is back",
    REHEARSAL: "waits: the rehearsal on a copy of the library failed or differed, so nothing was written",
    PLAN: "waits: the plan refused, so nothing was written",
    STALE: "waits: the plan changed while it was approved, so nothing was written",
    TRASH: "waits: the swipe service cannot reach the library volume's Trash, so nothing was "
    "removed; crate swipe serve --installed on the Mac names the fix",
    OVER_LIMIT: "waits: the run would remove more tracks than may go with nobody at the gate; "
    "approve it on a phone or at the Mac",
}

#: A waiting answer's words after a run that stopped part way.
PARTLY_SAID = (
    "waits: the last run applied part of its plan and then stopped; the rest applies at the next "
    "sync, or waits for your Approve if it is over the removal limit, and crate restore list names the session that was written"
)

#: The answers an applier settles: a person's run applies all five kinds, the
#: unattended run the first two. A like, a skip or an undo is never applied. An
#: energy band (U1024), like a genre, waits for a person at the gate.
APPLIED_KINDS: frozenset[answers.Kind] = frozenset(
    {
        answers.Kind.DISLIKE, answers.Kind.FAVORITE, answers.Kind.VOCALS, answers.Kind.GENRE,
        answers.Kind.ENERGY,
    }
)

#: A waiting answer's words when nothing applies it on its own.
BY_A_PERSON = "waits for a person to run crate swipe apply"
#: A waiting answer's words before any unattended run has looked at it.
NEXT_SYNC = "waits for the next sync"
#: The same, while the run a batch asked for waits for the answers to stop (U1229).
SOON = "waits for the swiping to stop for a minute, then it applies"


def classify(cause: Cause) -> str:
    """The wait a refusal is, by its reason, then by where it came from.

    Display only: every wait does the same thing, writes nothing and keeps the
    answers waiting, so a refusal classed wrongly is only said wrongly.
    """
    if cause.reason in _BY_REASON:
        return _BY_REASON[cause.reason]
    if "rehearsal_area" in (cause.detail or {}):
        return REHEARSAL
    return PLAN


Dispatch = Callable[[Sequence[str]], Any]


@dataclass(frozen=True, slots=True)
class Wiring:
    """The command line's two parts a run needs, handed in from its own layer:
    ``dispatch`` runs one command line in this process and answers its envelope,
    ``offered`` reads the digest a run's gate offered from the run's own record,
    and ``actor`` is who the run answers and mints as."""

    dispatch: Dispatch
    offered: Callable[[str, str], str | None]
    #: The menu bar app's actor (U962), spelled once, in ``core.session``.
    actor: str
    #: U1187: every run that waits at a gate, each ``{run_id, verb, gate, digest, shown,
    #: answered}`` off its kept current screen, and the runs whose record could not be read, for a
    #: phone's Approve of a landing (:mod:`cratekit.swipe.landing`) and the run left over
    #: the removal limit (U1235); None reads none.
    landings: Callable[[], tuple[Sequence[Mapping[str, Any]], Sequence[str]]] | None = None


def waited(cause: Cause, run_id: str | None) -> store.UnattendedRun:
    """A refusal kept as a wait, or as partly applied when the pass had written."""
    why = classify(cause)
    detail = cause.detail or {}
    # Display only, as ``classify`` is: the pass's own refusal after a write
    # names the session it wrote, and the answers it did not settle still wait.
    partly = "session_id" in detail or "favourites_session" in detail
    return store.UnattendedRun(
        run_id=run_id or "", outcome=PARTLY if partly else WAITED, reason=why,
        message=cause.message,
    )


def over_limit(run_id: str, removals: int | None, allowed: int) -> store.UnattendedRun:
    """A plan held for a person: over the limit, or its removals not counted (U1235)."""
    what = (
        "how many tracks this would remove could not be read"
        if removals is None
        else f"this would remove {removals} track{'' if removals == 1 else 's'}, over the limit of "
        f"{allowed} with nobody at the gate"
    )
    return store.UnattendedRun(
        run_id=run_id, outcome=WAITED, reason=OVER_LIMIT, removals=removals, allowed=allowed,
        message=f"{what}, so nothing was written; a person approves it on a phone or at the Mac",
    )


def _removals(asked: Any, digest: str) -> int | None:
    """How many tracks the plan at the gate ``asked`` stopped at removes, or None when that
    cannot be read off the whole plan ``digest`` names."""
    shown = (asked.cause.detail or {}).get("shown")
    if not isinstance(shown, Mapping) or shown.get("digest") != digest:
        return None
    items = shown.get("items")
    if not isinstance(items, list) or shown.get("count") != len(items):
        return None
    actions = [one.get("action") if isinstance(one, Mapping) else None for one in items]
    if not all(isinstance(one, str) for one in actions):
        return None
    return sum(one in REMOVING for one in actions)


def _held(cfg: config.Config, wiring: Wiring) -> Mapping[str, Any] | None:
    """The run an earlier batch left at its gate over the limit, as :attr:`Wiring.landings`
    reads it, while it waits there with no answer; one a person answered is theirs."""
    with store.open_store(cfg) as held:
        run_id = store.held_run(held)
    if run_id is None or wiring.landings is None:
        return None
    waiting, _unreadable = wiring.landings()
    return next(
        (one for one in waiting
         if one.get("run_id") == run_id and one.get("gate") == GATE and not one.get("answered")),
        None,
    )


def close_held(cfg: config.Config, wiring: Wiring) -> None:
    """Answer a run left over the limit no, once an Approve applied all it planned, so no
    screen offers it again (U1235). It writes nothing, and one it cannot answer is left
    for the next batch, which carries it on."""
    try:
        held = _held(cfg, wiring)
        if held is not None and held.get("digest"):
            wiring.dispatch(
                ["run", "decide", held["run_id"], GATE, "abort", "--actor", wiring.actor,
                 "--expect-digest", held["digest"]]
            )
    except Exception as exc:  # noqa: BLE001 - what was approved is applied, whatever this finds
        print(f"crate swipe serve: a waiting run was not closed: {exc!r}", file=sys.stderr)


def _gate_of(envelope: Any) -> str | None:
    cause = envelope.cause
    return None if cause is None else (cause.detail or {}).get("gate")


def run_once(cfg: config.Config, *, wiring: Wiring) -> store.UnattendedRun:
    """Mint by the ages, ask the verb, answer its one gate as the app, and keep what happened.

    The configuration is read again, as the verb reads it, so the acknowledgment is
    minted for the library the verb then opens; a setting turned off since the
    service started, or a configuration that no longer reads, runs nothing and is
    kept as ``off``.
    """
    started = timestamp()
    try:
        cfg = config.load()
    except Exception as exc:  # noqa: BLE001 - kept against the store the service opened
        found = waited(_cause_of(exc), None)
        return keep(cfg, replace(found, outcome=OFF), started)
    if not cfg.swipe.auto_apply:
        # Kept, so the phone is told a person applies what waits, not the next sync.
        return keep(cfg, store.UnattendedRun(outcome=OFF), started)
    return keep(cfg, _unattended(cfg, wiring), started)


def _unattended(cfg: config.Config, wiring: Wiring) -> store.UnattendedRun:
    """The one drive nobody asked for, held to the limit and carrying a waiting run on (U1235)."""
    try:
        held = _held(cfg, wiring)
    except Exception as exc:  # noqa: BLE001 - kept as a wait, never lost
        return waited(_cause_of(exc), None)
    return attempt(
        cfg, wiring, verb=VERB if held is None else ("--run", held["run_id"], *VERB),
        limit=cfg.swipe.auto_apply_max_removals,
    )


def attempt(
    cfg: config.Config, wiring: Wiring, *, limit: int | None, verb: Sequence[str] = VERB,
    expect: str | None = None, answer: bool = True,
) -> store.UnattendedRun:
    """One drive as ``wiring.actor``, every refusal a wait, never raised.

    ``expect`` is the digest the answer is bound to: a phone's Approve names the
    one its counts were read from (U1010), and the run must offer that one or
    nothing is written. Without it the run's own offer is answered, as U994's.
    With ``answer`` false the run is left at its gate, :data:`AT_GATE`, for a
    person to answer in the app's gate window (U1078). ``limit`` is the most tracks
    the plan may remove and still be answered, named by every caller, None only where
    a person answers or the plan was already held to it (U1235).
    """
    try:
        return _drive(cfg, wiring, verb=verb, expect=expect, answer=answer, limit=limit)
    except CratekitError as exc:
        return waited(exc.cause, None)
    except Exception as exc:  # noqa: BLE001 - kept as a wait, never lost
        return waited(_cause_of(exc), None)


def _cause_of(exc: BaseException) -> Cause:
    if isinstance(exc, CratekitError):
        return exc.cause
    return Cause(reason="internal-error", message=f"{type(exc).__name__}: {exc}", remediation=Remediation(remedy=Remedy.REPORT_DEFECT))


def keep(cfg: config.Config, found: store.UnattendedRun, started: str) -> store.UnattendedRun:
    """Keep one run in the answers store, so the history and the status read it."""
    done = replace(found, started_at=started, ended_at=timestamp())
    with store.open_store(cfg) as held:
        store.record_run(held, done)
    return done


def _drive(
    cfg: config.Config, wiring: Wiring, *, verb: Sequence[str], expect: str | None, answer: bool,
    limit: int | None,
) -> store.UnattendedRun:
    run = wiring.dispatch
    # The ages rule every time, never a valid record reused: an acknowledgment
    # minted at a terminal checks no age, and one minted hours ago by this rule
    # may be over a backup that has since turned five days old.
    session.record_acknowledgment(cfg, decided_by=wiring.actor)
    asked = run(list(verb))
    if asked.exit_code == ExitCode.OK:
        return store.UnattendedRun(run_id=asked.run_id, outcome=NOTHING)
    if asked.exit_code != ExitCode.DECISION_REQUIRED or _gate_of(asked) != GATE:
        return waited(asked.cause or _unknown(asked), asked.run_id)
    offered = expect or wiring.offered(asked.run_id, GATE)
    if not offered:
        return waited(_unknown(asked), asked.run_id)
    if not answer:
        # U1078: the person answers it in the gate window, bound to the digest shown there.
        return store.UnattendedRun(run_id=asked.run_id, outcome=AT_GATE)
    if limit is not None:
        # U1235: left at its gate. The answer below binds the digest counted here, and the
        # verb plans again under it, so nothing that joins the plan since is ever removed.
        removals = _removals(asked, offered)
        if removals is None or removals > limit:
            return over_limit(asked.run_id, removals, limit)
    done = run(
        ["run", "decide", asked.run_id, GATE, APPLY, "--actor", wiring.actor,
         "--expect-digest", offered, "--continue"]
    )
    if done.exit_code != ExitCode.OK:
        return waited(done.cause or _unknown(done), asked.run_id)
    return store.UnattendedRun(run_id=asked.run_id, outcome=APPLIED)


def _unknown(envelope: Any) -> Cause:
    return Cause(
        reason="internal-error",
        message=f"swipe apply ended {envelope.exit_code!s} without a reason it could read",
        remediation=Remediation(remedy=Remedy.REPORT_DEFECT),
    )


def said(
    last: store.UnattendedRun | None, *, on: bool, kind: str, unacted: str | None = None
) -> str | None:
    """What a phone shows beside one waiting answer, or None for an answer no
    applier settles (a like, a skip, an undo), whose own reason stands.
    ``unacted`` is why no pass writes anything for it (U1230), said before any wait."""
    found = answers.Kind(kind)
    if found not in APPLIED_KINDS:
        return None
    if unacted:
        return f"waits: {unacted}"
    if not on or found not in UNATTENDED_KINDS or (last is not None and last.outcome == OFF):
        return BY_A_PERSON
    if last is None or last.outcome == APPLIED:
        return NEXT_SYNC
    if last.outcome == PARTLY:
        return PARTLY_SAID
    if last.outcome == WAITED:
        if last.reason == OVER_LIMIT and last.message:
            return f"waits: {last.message}"
        return SAID.get(last.reason, SAID[PLAN])
    # Nothing to apply: the plan left it, so nothing said is truer than a promise.
    return None


@dataclass
class Runner:
    """At most one run at a time, once the answers stop coming; a kick during one
    marks one more after it."""

    cfg: config.Config
    run: Callable[[config.Config], Any]
    runs: int = 0
    #: Held for each run, and by a phone's Approve (U1010), so no two applies overlap.
    guard: threading.Lock = field(default_factory=threading.Lock)
    #: The clock the wait is read off, never set back; a test moves its own.
    clock: Callable[[], float] = time.monotonic

    def __post_init__(self) -> None:
        #: Notified when a stop ends the wait; a kick only ever puts the start off.
        self._lock = threading.Condition()
        self._pending = False
        self._busy = False
        self._running = False
        self._ending = False
        #: Runs in a row a backup held off (U1237).
        self._held_off = 0
        #: When the run asked for was first asked, and when an answer last came.
        self._asked = self._latest = 0.0
        self._thread: threading.Thread | None = None

    def kick(self, *, new: bool = True) -> None:
        """Ask for a run once the answers stop, or for one more after the one under way.

        ``new`` is whether the batch brought an answer not recorded before: one that
        did puts the start off, up to the limit; one that did not only asks.
        """
        with self._lock:
            now = self.clock()
            if not self._pending:
                self._asked = self._latest = now
            elif new:
                self._latest = now
            self._pending = True
            if self._busy:
                return
            self._busy = True
            # Not a daemon: a service told to stop waits for the run under way,
            # never leaving a write cut off halfway.
            self._thread = threading.Thread(
                target=self._loop, name="swipe-auto-apply", daemon=False
            )
            thread = self._thread
        thread.start()

    def _loop(self) -> None:
        while True:
            with self._lock:
                if not self._pending:
                    self._busy = False
                    return
                while (left := self._until()) > 0:
                    self._lock.wait(left)
                self._running = True
                # Under the lock a kick takes, so an answer that comes from here on asks again.
                self._pending = False
            done = None
            try:
                with self.guard:
                    done = self.run(self.cfg)
            except Exception as exc:  # noqa: BLE001 - one failed run never stops the service
                print(f"crate swipe serve: an unattended apply failed: {exc!r}", file=sys.stderr)
            finally:
                self.runs += 1
                with self._lock:
                    self._running = False
                    self._again(getattr(done, "reason", ""))

    def _again(self, reason: str) -> None:
        """Ask for one more run after one a backup held off (U1237), the lock held."""
        if reason != BACKING_UP or self._held_off >= BACKUP_TRIES:
            self._held_off = 0
            return
        self._held_off += 1
        if not self._pending and not self._ending:
            self._pending = True
            self._asked = self._latest = self.clock()

    def _until(self) -> float:
        """The seconds until the run asked for starts, none once the service is stopping."""
        if self._ending:
            return 0.0
        return min(self._latest + QUIET_SECONDS, self._asked + LIMIT_SECONDS) - self.clock()

    @property
    def waiting(self) -> bool:
        """Whether the run asked for still waits for the answers to stop (U1229)."""
        with self._lock:
            return self._busy and not self._running

    def starts_in(self) -> int | None:
        """The whole seconds until the run asked for starts, or None when none waits,
        for a phone to read the status again then (U1229)."""
        with self._lock:
            return max(1, math.ceil(self._until())) if self._busy and not self._running else None

    @property
    def busy(self) -> bool:
        """Whether a run is under way or asked for, so a phone's status says so (U1009)."""
        with self._lock:
            return self._busy

    def join(self, timeout: float | None = None) -> None:
        """Wait for the runs asked so far, for a test or a stopping service, which ends
        the wait for the answers to stop, now and for any run asked later."""
        with self._lock:
            self._ending = True
            self._lock.notify_all()
        while True:
            with self._lock:
                thread = self._thread
                busy = self._busy
            if thread is None or not busy:
                return
            thread.join(timeout)
            if thread.is_alive():
                return


__all__ = [
    "APPLIED", "APPLIED_KINDS", "AT_GATE", "BACKING_UP", "BACKUP", "BACKUP_TRIES", "BY_A_PERSON", "LIMIT_SECONDS", "OFF", "PARTLY", "PARTLY_SAID", "GATE", "NEXT_SYNC", "NOTHING", "OVER_LIMIT", "PLAN", "QUIET_SECONDS", "REHEARSAL",
    "REKORDBOX", "REMOVING", "Runner", "SAID", "SOON", "STALE", "TRASH", "VERB", "VOLUME", "WAITED", "Wiring", "attempt",
    "classify", "close_held", "keep", "over_limit", "run_once", "said", "waited",
]
