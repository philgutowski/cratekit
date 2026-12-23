"""``crate organize``'s database area on the rehearsal rule, always rehearsed (U1194).

Its plan cannot be read as adds only with certainty (CLAUDE.md), so every
change each step names is a change and a plan with none is required too. The
gate shows the rule's verdict on the rehearsals kept of the same steps, and
:mod:`cratekit.organize.cli` refuses an approved area no equal one covers
before either area writes.

``--rehearse`` WRITES THE PLAN ONCE MADE, STEP BY STEP, on a copy of the
database and the library state, each step by its own write: the adoption with
no job queued, the rotation, the INSPIRATION playlists, and an account edit
that writes no file, an INBOX batch joined or left among them, in the plan's
own order (R-2917). It asks no provider anything
and never plans the account area. A step it does not write whole says why, on
the screen, in the record and at the live gate; one that says neither how nor
why refuses as the defect it is. A STEP THE STEPS BEFORE IT LEAVE STALE is
refused alone on the copy as it is live, and the record names it.

Layer: modules.
"""

from __future__ import annotations

import dataclasses
import json
import shlex
from typing import Any

from cratekit.cli.output import digest_of
from cratekit.core import config
from cratekit.core.cause import CratekitError, Remedy, refuse
from cratekit.intake import rehearsal, rehearsal_rule, rehearsal_scoped, rehearsal_verbs
from cratekit.organize.steps import Area, Step, held_back

#: The verb on the rehearsal rule. Its write is this package's too, beside
#: every package the rule's verbs share.
VERB = rehearsal_verbs.Verb(
    name="organize",
    rehearse="crate organize --rehearse",
    sources=(*rehearsal_verbs.WRITE_SOURCES, "organize"),
)

#: Why an area whose plan names no change is rehearsed all the same.
ALWAYS = "organize rehearses every plan of its rekordbox side"

#: The fact, and the key of the record, naming each step a rehearsal leaves unwritten.
NOT_REHEARSED = "not written by a rehearsal"

#: What a rehearsal says of a step whose plan the steps before it moved from under it.
LEFT_STALE = (
    "a step before it changed what it was planned on or did not land, so the copy refused it "
    "alone and wrote nothing of it, as a live run does; organize plans it again once the "
    "others are written"
)

_ORIGIN = ("organize", "rehearsed")


def command(args: Any) -> str:
    """The command that rehearses this run's plan, with the flags that made the plan."""
    words = ["crate", "organize"]
    for kind in getattr(args, "only", None) or ():
        words += ["--only", str(kind)]
    if getattr(args, "as_of", None) is not None:
        words += ["--as-of", str(args.as_of)]
    if getattr(args, "rematch", False):
        words.append("--rematch")
    return shlex.join([*words, "--rehearse"])


def verb(args: Any) -> rehearsal_verbs.Verb:
    """The verb, its refusal naming this run's own command."""
    return dataclasses.replace(VERB, rehearse=command(args))


def _writing(area: Area) -> list[Step]:
    return [step for step in area.steps if step.writes]


def requirement(area: Area, cfg: config.Config) -> rehearsal_rule.Requirement:
    """What the rule asks of ``area``: a rehearsal, always, every change named."""
    changed = tuple(one for step in _writing(area) for one in (*step.changes, *step.moves))
    needed = rehearsal_verbs.requirement(
        VERB, rehearsal_rule.Classified(adds=0, changes=len(changed), changed=changed), cfg
    )
    return needed if needed.required else dataclasses.replace(needed, reasons=(ALWAYS,))


def scope_key(area: Area) -> dict[str, str]:
    """The scope a rehearsal is kept under: the steps ``--only`` chose, or every one."""
    return {"steps": "every step" if area.only is None else ",".join(area.only)}


def plan_lines(area: Area) -> list[str]:
    """The plan as lines, each step's state and each item of a step that writes."""
    lines = []
    for step in area.steps:
        lines.append(f"{step.key}: {json.dumps(step.identity()[1:])}")
        if step.writes:
            lines += [f"{step.key}: {json.dumps(one, sort_keys=True, default=str)}" for one in step.items]
            lines += [f"{step.key}: {one}" for one in step.moves]
    return lines


def digest(area: Area) -> str:
    """What a rehearsal is kept under: the gate's digest, and the held memberships its
    commits would move when there are any, as ``adopt apply`` keeps its own."""
    moved = [[step.key, *step.moves] for step in _writing(area) if step.moves]
    return digest_of({"plan": area.digest(), "moves": moved}) if moved else area.digest()


def unwritten(area: Area) -> list[str]:
    """Each step of the plan a rehearsal does not write whole, and why."""
    return [f"{step.title}: {step.unrehearsed}" for step in _writing(area) if step.unrehearsed]


def _bind(area: Area) -> None:
    """Read, once, what each step's commits would move of the memberships already held."""
    for step in _writing(area):
        if step.read_moves is not None:
            step.moves, step.read_moves = list(step.read_moves()), None


def judged(area: Area, cfg: config.Config) -> tuple[rehearsal_rule.Requirement, dict[str, Any]] | None:
    """The requirement and the verdict on the rehearsals kept, None for an area that writes nothing."""
    if not area.writes:
        return None
    _bind(area)
    needed = requirement(area, cfg)
    return needed, rehearsal_scoped.verdict(
        VERB, scope_key(area), digest=digest(area), plan=plan_lines(area), needed=needed
    )


def facts(area: Area, found: tuple[rehearsal_rule.Requirement, dict[str, Any]]) -> dict[str, Any]:
    """The rule's lines for the area's gate, and each step no rehearsal writes whole."""
    left = unwritten(area)
    return {**rehearsal_scoped.facts(*found), **({NOT_REHEARSED: left} if left else {})}


def _written(area: Area, area_cfg: config.Config) -> tuple[dict[str, Any], list[str]]:
    """Each step written on the copy in turn, and each the steps before it left stale."""
    done: dict[str, Any] = {}
    stale: list[str] = []
    refused: set[str] = set()
    wrote = False
    for step in _writing(area):
        if step.rehearse is not None:
            try:
                if step.waits_on is not None and step.waits_on.key in refused:
                    raise held_back(step)
                done[step.key] = step.rehearse(area_cfg)
            except CratekitError as exc:
                # ONLY WHERE A STEP BEFORE IT WROTE: over an untouched copy the same
                # refusal says the library moved, and the rehearsal is refused.
                if not (wrote and exc.cause.reason == "decision-stale"):
                    raise
                done[step.key] = {"written": 0}
                refused.add(step.key)
                stale.append(f"{step.title}: {LEFT_STALE}")
            else:
                wrote = wrote or not step.unrehearsed
        elif step.unrehearsed:
            done[step.key] = {"written": 0}
        else:
            raise refuse(
                "internal-error",
                f"the step {step.title!r} says neither how a rehearsal writes it nor why "
                f"none does, so this plan cannot be rehearsed; report it",
                remedy=Remedy.REPORT_DEFECT, origin=_ORIGIN, detail={"step": step.key},
            )
    return done, stale


def rehearse(area: Area, live: config.Config, run_id: str) -> dict[str, Any]:
    """Write ``area``'s plan on a copy, check it and record it; nothing live is written."""
    _bind(area)

    def body(scratch: rehearsal.Area) -> tuple[str, list[str], dict[str, Any]]:
        reading = rehearsal_scoped.reading_live_music(scratch, live)
        done, stale = _written(area, reading)
        rehearsal.assert_copy_sound(scratch.database, origin=_ORIGIN, after="the rehearsal's steps")
        return digest(area), plan_lines(area), {
            "steps": done, NOT_REHEARSED: [*unwritten(area), *stale], "integrity": "ok",
        }

    return rehearsal_scoped.rehearse(
        live, run_id, VERB, key=scope_key(area), body=body,
        needed=requirement(area, live), history=True,
    )


__all__ = [
    "ALWAYS", "LEFT_STALE", "NOT_REHEARSED", "VERB", "command", "digest", "facts", "judged", "plan_lines", "rehearse",
    "requirement", "scope_key", "unwritten", "verb",
]
