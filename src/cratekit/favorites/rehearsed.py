"""What the four favourites verbs share on the rehearsal rule, written once (U1193).

``favorites refresh``, ``backfill``, ``split`` and ``order`` each write the
live playlists behind an explicit gate. :class:`Rule` puts one run of such a
verb on the rule (U1092): its gate shows what the plan adds and changes, the
requirement and the verdict; ``--rehearse`` writes the approved plan by the
verb's own engine on a copy and records it; and an apply that followed an equal
rehearsal and read back whole proves the verb. The refusal is each verb's own
``admit``, at its handler.

**A REHEARSAL IS KEPT UNDER WHAT WILL BE WRITTEN**, never under the gate's
digest alone: a digest leaves out what an apply already moved (R-788), so a
membership or a position moved after a rehearsal can leave it equal.
:func:`key` adds a :class:`Reading`, taken on the handle the plan was made on.
The same key is taken again on the handle that writes, live and on the copy
alike, and a write whose key moved is refused before anything is written.

Layer: modules.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Iterable
from typing import Any

from cratekit.cli.output import Envelope, digest_of
from cratekit.core import config, session
from cratekit.core.cause import Outcome, refuse
from cratekit.favorites import placement, spine
from cratekit.intake import rehearsal_rule, rehearsal_verbs
from cratekit.write import numbers

#: The plan was written on a copy and recorded, nothing in the library.
REHEARSED = "favorites-rehearsed"

_ORIGIN = ("favorites", "rehearsed")

#: A held membership a commit's closing up moves, as ``numbers.held_moves`` reads one.
Gap = tuple[str, str, int, int]


@dataclasses.dataclass(frozen=True, slots=True)
class Reading:
    """What a plan's digest leaves out of what its apply writes, read beside the plan."""

    #: What the apply adds, by the playlist or the folder it adds to.
    adds: tuple[Any, ...] = ()
    #: The held memberships the commit's closing up would move. Not in the key,
    #: since ``places`` says every place they are read from.
    gaps: tuple[Gap, ...] = ()
    #: Every membership of the playlists the apply may write to: its id, its
    #: playlist, its place and whether it is live.
    places: tuple[numbers.Place, ...] = ()
    #: Every live child of a folder the apply may renumber, and its position.
    seats: tuple[tuple[str, int], ...] = ()


def seats(db: Any, folder_id: str) -> tuple[tuple[str, int], ...]:
    """Every live child of the folder and its position, none for the playlist root.

    A month made at the root is appended and renumbers nothing (U180).
    """
    if not folder_id:
        return ()
    return tuple((str(row.ID), placement.seq_of(row)) for row in placement.children(db, folder_id))


def key(plan: Any, read: Reading) -> str:
    """What a rehearsal of ``plan`` is kept under: its digest and what the digest leaves out."""
    return digest_of(
        {
            "plan": plan.digest,
            "adds": list(read.adds),
            "places": [list(one) for one in read.places],
            "seats": [list(one) for one in read.seats],
        }
    )


def every_change(changed: Iterable[str]) -> rehearsal_rule.Classified:
    """A plan none of whose items only adds, each change in words."""
    said = tuple(changed)
    return rehearsal_rule.Classified(adds=0, changes=len(said), changed=said)


def options(parser: Any, writes: str, *, if_required: bool = False) -> None:
    """The verb's ``--rehearse``, which writes ``writes`` on the copy, and ``--if-required``."""
    parser.add_argument(
        "--rehearse", action="store_true",
        help=(
            f"rehearse the plan instead of asking to apply it: write {writes} on a copy "
            "of the database in a scratch area of this run's own, check the copy, record "
            "the plan with the places it was read at, and remove the area; nothing in "
            "the library is written"
        ),
    )
    if if_required:
        parser.add_argument(
            "--if-required", action="store_true",
            help=(
                "rehearse only when the rehearsal rule requires it: the plan changes a "
                "row or playlist already there, holds more items than "
                "gates.rehearsal_threshold, or the verb's write is unproven or changed "
                "since its last equal rehearsal; otherwise nothing is copied and the "
                "answer says skipped, adds only, and why; implies --rehearse"
            ),
        )


class Rule:
    """One run of one verb on the rule, each plan held with its :class:`Reading`.

    ``classify(plan, gaps)`` splits the plan into adds and changes,
    ``beside(db, plan)`` reads what its digest leaves out, and
    ``again(cfg, db, plan)`` plans it again on the handle that writes, asking
    the account nothing.
    """

    def __init__(
        self,
        ctx: Any,
        cfg: config.Config,
        verb: rehearsal_verbs.Verb,
        *,
        classify: Callable[[Any, tuple[Gap, ...]], rehearsal_rule.Classified],
        beside: Callable[[Any, Any], Reading],
        again: Callable[[config.Config, Any, Any], Any],
    ) -> None:
        self.ctx, self.cfg, self.verb = ctx, cfg, verb
        self.classify, self.beside, self.again = classify, beside, again
        #: Each plan by its identity, the plan held so its identity stays its own.
        self._read: dict[int, tuple[Any, Reading]] = {}

    def seen(self, db: Any, plan: Any) -> None:
        """Take ``plan``'s reading, on the handle it was planned on."""
        self._read[id(plan)] = (plan, self.beside(db, plan))

    def judged(self, plan: Any) -> tuple[dict[str, Any], rehearsal_rule.Requirement]:
        """``plan``'s verdict on its newest rehearsal, and whether the rule requires one."""
        _plan, read = self._read[id(plan)]
        needed = rehearsal_verbs.requirement(self.verb, self.classify(plan, read.gaps), self.cfg)
        return rehearsal_verbs.verdict(self.verb, key(plan, read), needed), needed

    def settle(self, cfg: config.Config, db: Any, approved: Any) -> None:
        """Refuse, on the handle that writes, a plan that would write other than was judged."""
        now = self.again(cfg, db, approved)
        was = key(approved, self._read[id(approved)][1])
        found = key(now, self.beside(db, now))
        if found != was:
            raise refuse(
                "decision-stale",
                f"the playlists {self.verb.name} writes are not as its plan read them, so "
                f"nothing was written; run it again and answer what it shows now",
                origin=_ORIGIN,
                detail={"approved": was, "now": found},
            )

    def run(
        self,
        gate: str,
        engine: Any,
        *,
        planned: Callable[[], Any],
        written: Callable[[Any, bool], Any],
        copied: Callable[[config.Config, Any, Any], Any],
        idle: Callable[[Any], dict[str, str]],
        done: Callable[[Any, Any], tuple[dict[str, Any], dict[str, str]]],
        admit: Callable[[Any, str], None],
        told: Callable[[Any], list[dict[str, str]]] = lambda plan: [],
        payload: Callable[[Any], dict[str, Any]] | None = None,
        gate_first: bool = False,
    ) -> Envelope:
        """:func:`spine.run` with the rule's facts, refusal and proof, or the rehearsal alone.

        ``written(plan, adds_only)`` is the live write, its handle marked adds
        only when the plan is; ``copied(cfg, db, plan)`` is the same engine on
        a rehearsal's copy.
        """
        shows = payload or engine.payload
        args = self.ctx.args
        # --if-required ALONE IS A REHEARSAL ONLY WHEN THE RULE REQUIRES ONE.
        if getattr(args, "rehearse", False) or getattr(args, "if_required", False):
            return self._rehearsal(
                engine, planned=planned, copied=copied, idle=idle, done=done, told=told,
                payload=shows,
            )
        verdicts: list[tuple[dict[str, Any], rehearsal_rule.Requirement]] = []

        def shown(plan: Any) -> dict[str, Any]:
            if not plan.writes:
                return engine.facts(plan)
            found, needed = self.judged(plan)
            return {**engine.facts(plan), **rehearsal_verbs.facts(needed, found)}

        def write(plan: Any) -> Any:
            verdicts.append(self.judged(plan))
            return written(plan, verdicts[-1][1].classified.adds_only)

        def proven(plan: Any, result: Any) -> tuple[dict[str, Any], dict[str, str]]:
            # AFTER THE READ BACK, which spine.run asks before this.
            found, needed = verdicts[-1]
            rehearsal_verbs.prove(self.verb, self.ctx.run.run_id, found, needed)
            return done(plan, result)

        return spine.run(
            self.ctx, self.cfg, gate, engine, planned=planned, written=write, idle=idle,
            done=proven, told=told, payload=shows, gate_first=gate_first, shown=shown, admit=admit,
        )

    def _rehearsal(
        self, engine: Any, *, planned: Any, copied: Any, idle: Any, done: Any, told: Any,
        payload: Any,
    ) -> Envelope:
        """``--rehearse``: the plan written on a copy and recorded, or skipped when not required."""
        # BEFORE THE PLAN IS BUILT (R-733), as the apply asks it.
        session.assert_backup_acknowledged(self.cfg)
        plan = planned()
        data = payload(plan)
        warnings = told(plan)
        if not plan.writes:
            return self.ctx.envelope(
                data=data, outcome=Outcome.NO_OP, warnings=[*warnings, idle(plan)]
            )
        found, needed = self.judged(plan)
        kept_under = found["plan_digest"]

        def answer(said: dict[str, Any], *more: dict[str, str]) -> Envelope:
            totals = {**data["totals"], "rehearsal": said}
            return self.ctx.envelope(data={**data, "totals": totals}, warnings=[*warnings, *more])

        if getattr(self.ctx.args, "if_required", False) and not needed.required:
            return answer(rehearsal_verbs.skipped(kept_under, needed))
        wrote: dict[str, Any] = {}

        def write(area_cfg: config.Config, db: Any) -> dict[str, Any]:
            # THE COPY WAS TAKEN AFTER THE PLAN, so it is asked whether it is what the plan read.
            self.settle(area_cfg, db, plan)
            result = copied(area_cfg, db, plan)
            engine.assert_read_back(result)
            wrote.update(done(plan, result)[0])
            return wrote

        facts = rehearsal_verbs.rehearse(
            self.cfg, self.ctx.run.run_id, self.verb, digest=kept_under,
            plan=[str(item) for item in data["items"]], needed=needed, write=write,
            witness_state=True,
        )
        counted = ", ".join(f"{count} {what}" for what, count in wrote.items())
        return answer(
            facts,
            spine.note(
                REHEARSED,
                f"the plan was rehearsed on a copy: {counted}, read back and checked; "
                f"nothing in the library was written, so run crate {self.verb.name} again, "
                f"without --rehearse, to write it",
            ),
        )


__all__ = [
    "REHEARSED",
    "Reading",
    "Rule",
    "every_change",
    "key",
    "options",
    "seats",
]
