"""The tag verbs that write a genre on the rehearsal rule, EVERY WRITE (U1179, U1195).

Every item ``tag rows``, ``tag suggest``, ``tag set`` and ``tag campaign`` write
rewrites a genre that was there, on a row, on a file or on both, or the
campaign's taxonomy copy, so every plan that writes is a change and its apply needs an
equal rehearsal of today's write code. The rule, its engine and its records
are :mod:`cratekit.intake.rehearsal_verbs`'; this is the part the four
handlers share, each holding its own ``VERB``.

THE REFUSAL IS THE HANDLER'S, never the shared apply's: ``tag campaign`` calls
``tag rows``' and ``tag suggest``'s apply under its own gate and refusal, and
``swipe apply`` reaches ``tag set``'s writer.

``--rehearse`` runs the verb's own row half on the copy with its file half left
out, held off besides (:mod:`cratekit.tagging.file_half`), and witnesses each
written row's music folder and the live state folder before and after. The
digests name no path, so the copy's plan compares with the live one, and THE
ANSWER IS PINNED TO THE DATABASE FILE instead (U161).

Layer: modules. It names :mod:`cratekit.cli.output` and nothing else from the
command-line layer, for the reason ``adopt.apply_cli`` gives.
"""

from __future__ import annotations

import dataclasses
import shlex
from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from cratekit.cli.output import Envelope, approving_actor
from cratekit.core import config, rb_writer
from cratekit.core.cause import CratekitError, Outcome, refuse
from cratekit.intake import rehearsal_rule, rehearsal_verbs
from cratekit.tagging import file_half
from cratekit.tagging.plan_verbs import warning

_ORIGIN = ("tagging", "rehearsed")

#: The packages whose code writes for these verbs: the rule's own net and this one.
SOURCES: tuple[str, ...] = (*rehearsal_verbs.WRITE_SOURCES, "tagging")

#: What a gate's answer is pinned to outside its digest, as the landing's is (U161).
DATABASE_PIN = "database"

#: The flag each verb declares, and what its help says of it.
FLAG = "--rehearse"
HELP = (
    "rehearse the plan instead of asking to apply it: write its genres on a copy of the "
    "database in a scratch area of this run's own, read them back, check the copy and "
    "record the plan's digest, which an apply needs; no music file and nothing in the "
    "library is written"
)


def add_flag(parser, *, more: str = "") -> None:
    """Declare ``--rehearse`` on ``parser``, ``more`` the verb's own word on it."""
    parser.add_argument(FLAG, action="store_true", help=HELP + more)


def flags(name: str, values: Iterable[str]) -> list[str]:
    """One flag repeated for each value, as the run was given it; a value that starts
    with a hyphen is joined to its flag, or the parser would read it as a flag."""
    return [
        word
        for value in map(str, values)
        for word in ((f"{name}={value}",) if value.startswith("-") else (name, value))
    ]


@dataclasses.dataclass(frozen=True, slots=True)
class Standing:
    """One plan against the rule: whether it must be rehearsed, and what rehearsal it has."""

    verb: rehearsal_verbs.Verb
    gate: str
    digest: str
    needed: rehearsal_rule.Requirement
    found: dict[str, Any]
    database: str
    #: The rehearsal under a run of its own, for a run whose earlier one was kept.
    afresh: str

    @property
    def pinned(self) -> dict[str, str]:
        """What the gate's answer is pinned to outside its digest."""
        return {DATABASE_PIN: self.database}

    def facts(self) -> dict[str, Any]:
        """The lines the gate shows: what the plan writes, the rule's word on it, the database."""
        return {**rehearsal_verbs.facts(self.needed, self.found), **self.pinned}

    def assert_may_apply(self, ctx: Any, spec: Any) -> None:
        """Refuse, for every actor, an apply no equal rehearsal of today's code covers."""
        rehearsal_verbs.assert_may_apply(
            self.verb, self.gate, self.found, self.needed, actor=approving_actor(ctx, spec)
        )

    def approved(self, ctx: Any, spec: Any, data: dict[str, Any], facts: dict[str, Any]) -> bool:
        """The gate asked of the plan, its own ``facts`` and the rule's shown, and answered."""
        shown = {**facts, **self.facts()}
        return ctx.gate.require(spec, plan=data, context=shown, pinned=self.pinned) == "apply"

    def proven(self, ctx: Any, written: Any, *, whole: bool) -> Any:
        """``written``, the live apply after an equal rehearsal, recorded as the verb's
        proof ONLY WHERE THE PLAN WAS WHOLLY WRITTEN: a file that did not take is none."""
        if whole:
            rehearsal_verbs.prove(self.verb, ctx.run.run_id, self.found, self.needed)
        return written


def standing(
    ctx: Any, cfg: config.Config, verb: rehearsal_verbs.Verb, gate: str, words: Sequence[str],
    *, digest: str, said: Iterable[str],
) -> Standing:
    """The plan of ``digest`` against the rule, ``said`` naming each item it writes in words.

    EVERY ITEM IS A CHANGE. ``words`` is the verb with the run's own flags, which
    a refusal names whole, so what it says to run rehearses this plan.
    """
    changed = tuple(said)
    named = dataclasses.replace(
        verb, rehearse=shlex.join(["crate", "--run", ctx.run.run_id, *words, FLAG])
    )
    needed = rehearsal_verbs.requirement(
        named, rehearsal_rule.Classified(adds=0, changes=len(changed), changed=changed), cfg
    )
    return Standing(
        verb=named, gate=gate, digest=digest, needed=needed,
        found=rehearsal_verbs.verdict(named, digest, needed),
        database=str(rb_writer.live_db_path(cfg)), afresh=shlex.join(["crate", *words, FLAG]),
    )


def _assert_the_gates_plan(ctx: Any, stands: Standing) -> None:
    """Refuse a rehearsal under a run whose gate offered another plan than the one read now."""
    offered = ctx.run.offers.get(stands.gate)
    if offered is None or offered == stands.digest:
        return
    raise refuse(
        "decision-stale",
        f"the plan read now is not the plan the gate {stands.gate} of run {ctx.run.run_id} "
        f"showed, so nothing was rehearsed; run the verb again, read its plan, and rehearse "
        f"that one",
        steps=("run the verb again without --run, read its plan, and rehearse it",),
        origin=_ORIGIN,
        detail={"offered": offered, "now": stands.digest},
    )


@contextmanager
def _naming_the_way_past_a_kept_area(ctx: Any, stands: Standing) -> Iterator[None]:
    """A rehearsal that failed keeps its area, one to a run, so another under the run
    is refused: SAY WHAT REHEARSES THIS PLAN INSTEAD, which this run then applies on."""
    try:
        yield
    except CratekitError as exc:
        if exc.cause.reason != "output-exists" or "area" not in exc.cause.detail:
            raise
        raise refuse(
            "output-exists",
            f"an earlier rehearsal under run {ctx.run.run_id} did not finish and its copy is "
            f"kept at {exc.cause.detail['area']}, so nothing was rehearsed; rehearse the same "
            f"plan under a run of its own with {stands.afresh}, then continue this run",
            steps=(stands.afresh,),
            origin=_ORIGIN,
            detail=dict(exc.cause.detail),
        ) from exc


def rehearse(
    ctx: Any, cfg: config.Config, stands: Standing, data: dict[str, Any], items: Sequence[Any],
    *, write: Callable[[config.Config], dict[str, Any]], code: str,
    said: Callable[[dict[str, Any]], str], nothing: dict[str, str],
    advisories: Sequence[dict[str, str]],
    after: Callable[[dict[str, Any]], Sequence[dict[str, str]]] = lambda _facts: (),
) -> Envelope:
    """``--rehearse``: the plan's row half written on a copy, WITH NO MUSIC FILE
    WRITTEN, and recorded; a plan that writes nothing rehearses nothing.

    ``write`` is the verb's own apply with its file half left out, given the
    area's config, and answers the facts it read back. ``items`` are what the
    plan writes, whose files' folders are witnessed before and after. ``after`` is
    what the verb says of the facts once the copy is checked, what it could not
    rehearse above all.
    """
    _assert_the_gates_plan(ctx, stands)
    if not items:
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=[nothing, *advisories])

    def on_copy(area_cfg: config.Config, _db: Any) -> dict[str, Any]:
        with file_half.held():
            return write(area_cfg)

    with _naming_the_way_past_a_kept_area(ctx, stands):
        facts = rehearsal_verbs.rehearse(
            cfg, ctx.run.run_id, stands.verb, digest=stands.digest,
            plan=[str(one) for one in data["items"]], needed=stands.needed, write=on_copy,
            own_handles=True,
            folders=sorted({Path(item.path).parent for item in items if item.path}),
            witness_state=True,
        )
    did = (
        f"the plan was rehearsed on a copy: {said(facts)}, read back, and the copy checked; "
        f"no music file and nothing in the library was written, so run the verb again, the "
        f"same flags without {FLAG}, and answer its gate to write it"
    )
    return ctx.envelope(
        data={**data, "totals": {**data["totals"], "rehearsal": facts}},
        warnings=[warning(code, did), *after(facts), *advisories],
    )


__all__ = [
    "DATABASE_PIN", "FLAG", "SOURCES", "Standing", "add_flag", "flags", "rehearse", "standing",
]
