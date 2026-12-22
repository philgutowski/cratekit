"""What a gated verb whose rehearsal is kept by its plan's digest says alike (U1180).

:mod:`cratekit.intake.rehearsal_verbs` holds the rule: the requirement, the
verdict, the refusal, the copy and the record. What six verbs would each have
spelled around it is here once: the two flags, the plan judged, the facts its
gate shows, and what ``--rehearse`` answers. A verb gives its own plan, its
own classification of it, its own write and its own words.

A PLAN THAT WRITES NOTHING IS NOT JUDGED (``classified`` None): its gate is
asked as it always was, no apply of it is refused, and ``--rehearse`` copies
nothing and says so, ``skipped``, so a caller that rehearses only when required
reads an answer and never a rehearsal that failed.

A REHEARSAL IS KEPT UNDER WHAT THE CLASSIFICATION READ, not the gate's digest
alone (:func:`rehearsal_digest`): a playlist's gap opened since moves rows the
rehearsal never moved, though no item of the plan did, so it is no rehearsal of
this plan. The gate's own digest is unchanged.

THE WITNESS IS THE WHOLE LIBRARY: the live database hashed, the live library
state folder listed to the file, and every folder under the music folder
listed, before and after, Cratekit's own state folder left to the state listing. None of these verbs writes a file, so there is no
file half to switch off, and the witness is what holds that.

Layer: modules.
"""

from __future__ import annotations

import dataclasses
import os
import shlex
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from cratekit.cli.output import Envelope, approving_actor, digest_of
from cratekit.core import config
from cratekit.core.cause import Outcome
from cratekit.intake import rehearsal_rule, rehearsal_verbs

#: The two flags, as a caller spells them.
REHEARSE = "--rehearse"
IF_REQUIRED = "--if-required"


def add_arguments(parser: Any, *, writes: str) -> None:
    """Declare ``--rehearse`` and ``--if-required``; ``writes`` names what is written on the copy."""
    parser.add_argument(
        REHEARSE, action="store_true",
        help=(
            f"rehearse instead of asking to apply: write {writes} on a copy of the "
            f"database in a scratch area of this run's own, check the copy, record the "
            f"plan's digest and remove the area; nothing in the library is written"
        ),
    )
    parser.add_argument(
        IF_REQUIRED, action="store_true",
        help=(
            "rehearse only when the rehearsal rule requires it: the plan changes what "
            "the library already holds, holds more items than gates.rehearsal_threshold, "
            "or its write is unproven or changed since its last equal rehearsal; "
            "otherwise nothing is copied and the answer says skipped and why; implies "
            "--rehearse"
        ),
    )


def wanted(args: Any) -> bool:
    """Whether a rehearsal was asked for; ``--if-required`` alone asks for one."""
    return bool(getattr(args, "rehearse", False) or getattr(args, "if_required", False))


def named(verb: rehearsal_verbs.Verb, *words: str) -> rehearsal_verbs.Verb:
    """``verb`` whose refusal names the command that rehearses THIS plan, its own words with it."""
    return dataclasses.replace(
        verb, rehearse=shlex.join(["crate", *verb.name.split(), *words, REHEARSE])
    )


def applies(verb: rehearsal_verbs.Verb) -> str:
    """The command that shows the gate again after a rehearsal: ``verb``'s own, less the flag."""
    return verb.rehearse.removesuffix(f" {REHEARSE}")


@dataclasses.dataclass(frozen=True, slots=True)
class Judged:
    """A plan and what the rule says of it; both None for a plan that writes nothing."""

    verb: rehearsal_verbs.Verb
    #: What its rehearsal is kept under, :func:`rehearsal_digest`'s; the gate's own
    #: for a plan that writes nothing.
    digest: str
    needed: rehearsal_rule.Requirement | None = None
    found: dict[str, Any] | None = None

    @property
    def adds_only(self) -> bool:
        """Whether the live handle is marked adds only: a plan that writes nothing
        changes nothing, so its handle is marked too."""
        return self.needed is None or self.needed.classified.adds_only

    def facts(self) -> dict[str, Any]:
        """The rule's lines for the gate's screen; none for a plan that writes nothing."""
        if self.needed is None or self.found is None:
            return {}
        return rehearsal_verbs.facts(self.needed, self.found)

    def prove(self, run_id: str) -> None:
        """Record a live apply that read back after an equal rehearsal of today's code."""
        if self.needed is not None and self.found is not None:
            rehearsal_verbs.prove(self.verb, run_id, self.found, self.needed)


def rehearsal_digest(
    digest: str, classified: rehearsal_rule.Classified, written: Sequence[str] = ()
) -> str:
    """What a rehearsal of this plan is kept under: its digest, its adds counted and
    each change in words, a held membership's move among them, and ``written``, what
    it writes that its digest does not say."""
    return digest_of({
        "plan": digest, "adds": classified.adds, "changed": list(classified.changed),
        "written": list(written),
    })


def judged(
    cfg: config.Config,
    verb: rehearsal_verbs.Verb,
    digest: str,
    classified: rehearsal_rule.Classified | None,
    *,
    written: Sequence[str] = (),
) -> Judged:
    """The rule's requirement and verdict over one plan; ``classified`` None when it writes nothing."""
    if classified is None:
        return Judged(verb, digest)
    key = rehearsal_digest(digest, classified, written)
    needed = rehearsal_verbs.requirement(verb, classified, cfg)
    return Judged(verb, key, needed, rehearsal_verbs.verdict(verb, key, needed))


def assert_may_apply(ctx: Any, spec: Any, plan: Judged) -> None:
    """Refuse, for every actor, an apply the rule requires a rehearsal for and none equals."""
    if plan.needed is None or plan.found is None:
        return
    rehearsal_verbs.assert_may_apply(
        plan.verb, spec.name, plan.found, plan.needed, actor=approving_actor(ctx, spec)
    )


def music_folders(cfg: config.Config) -> tuple[Path, ...]:
    """Every folder under the live music folder, itself first; itself alone when it is not there.

    Never Cratekit's own state folder, which a music folder set to the library root
    holds: the rehearsal's area is made there, and the state listing witnesses it.
    """
    root = Path(cfg.library.root) / cfg.library.music_dir
    state = config.library_state_dir(cfg)
    found = {root}
    for base, inside, _files in os.walk(root):
        inside[:] = [one for one in inside if Path(base, one) != state]
        found.add(Path(base))
    return tuple(sorted(found))


def answer(
    ctx: Any,
    cfg: config.Config,
    plan: Judged,
    *,
    data: Mapping[str, Any],
    lines: Sequence[str],
    write: Callable[[config.Config, Any], dict[str, Any]],
    nothing: Mapping[str, str],
    done: Callable[[Mapping[str, Any]], Mapping[str, str]],
    notes: Sequence[Mapping[str, str]] = (),
) -> Envelope:
    """What ``--rehearse`` answers: nothing to rehearse, none required, or the plan written on a copy.

    ``lines`` is the plan as its record keeps it, ``write`` the verb's own write
    given the area's config and a handle on the copy, ``nothing`` its note when
    the plan writes nothing, and ``done`` its note over the rehearsal's facts.
    """

    def said(rehearsal: Mapping[str, Any]) -> dict[str, Any]:
        return {**data, "totals": {**data["totals"], "rehearsal": dict(rehearsal)}}

    if plan.needed is None:
        skipped = {
            "verdict": rehearsal_verbs.VERDICT_SKIPPED, "plan_digest": plan.digest,
            "reason": nothing["message"], "required": False,
        }
        return ctx.envelope(
            data=said(skipped), outcome=Outcome.NO_OP, warnings=[dict(nothing), *notes]
        )
    if getattr(ctx.args, "if_required", False) and not plan.needed.required:
        return ctx.envelope(
            data=said(rehearsal_verbs.skipped(plan.digest, plan.needed)), warnings=list(notes)
        )
    facts = rehearsal_verbs.rehearse(
        cfg, ctx.run.run_id, plan.verb, digest=plan.digest, plan=lines, needed=plan.needed,
        write=write, folders=music_folders(cfg), witness_state=True,
    )
    return ctx.envelope(data=said(facts), warnings=[*notes, dict(done(facts))])


__all__ = [
    "IF_REQUIRED", "REHEARSE", "Judged", "add_arguments", "answer", "applies", "assert_may_apply",
    "judged", "music_folders", "named", "rehearsal_digest", "wanted",
]
