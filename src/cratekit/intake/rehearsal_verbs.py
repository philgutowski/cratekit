"""A gated verb beside the landing on the rehearsal rule (U1093).

The landing (:mod:`cratekit.intake.land_cli`) carries the rule its own way,
since its rehearsal plans again on the copy and maps paths back. A verb whose
plan names rows and playlists by id, never a path, is rehearsed more simply:
the approved plan is written on a copy of the database in a scratch area of
the run's own, under the same adds only mark the live write will carry, the
copy's integrity checked, and the plan's digest and the write code's
fingerprint recorded. Its live apply then reads that record by digest.

So every such verb answers alike: its gate shows ``plan writes``,
``rehearsal requirement`` and ``rehearsal_verdict``; an apply the rule
requires a rehearsal for is refused ``rehearsal-required`` for every actor
unless an equal rehearsal of today's code was kept; a plan that only adds,
of a verb proven, under the threshold, goes straight to its gate, read
``skipped``; and a live apply over an equal rehearsal records the verb proven.
"""

from __future__ import annotations

import dataclasses
import json
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any

from cratekit.core import config, rb_writer, session
from cratekit.core.cause import CratekitError, refuse
from cratekit.core.exit_codes import Remedy
from cratekit.intake import rehearsal, rehearsal_rule

_ORIGIN = ("intake", "rehearsal_verbs")

#: The verdicts a live plan reads against its rehearsal: one was kept of this
#: plan and today's write code, one was kept of other write code, none was
#: kept, or none was kept and none is required.
VERDICT_EQUAL = "equal"
VERDICT_WRITES = "differs-in-writes"
VERDICT_NONE = "none"
VERDICT_SKIPPED = rehearsal_rule.VERDICT_SKIPPED

#: The verdicts an app's answer may apply over.
APP_MAY_APPLY: frozenset[str] = frozenset({VERDICT_EQUAL, VERDICT_SKIPPED})

#: The refusal of an apply the rule requires a rehearsal for, the landing's own reason.
REHEARSAL_REQUIRED = "rehearsal-required"

#: The field a rehearsal of other write code differs in, as the landing names it.
WRITE_CODE_FIELD = "write code"

#: The packages whose code writes for every verb on the rule: the landing's
#: own net (:data:`cratekit.intake.land_cli.WRITE_SOURCES`), so one change
#: anywhere in the writer, the trees, the twins or the favourites rehearses
#: each verb again. A wider net rehearses more, never less.
WRITE_SOURCES: tuple[str, ...] = (
    "core", "intake", "favorites", "sync", "write", "adopt", "acquire",
)


@dataclasses.dataclass(frozen=True, slots=True)
class Verb:
    """A verb on the rule: the name its records carry and the words that rehearse it."""

    name: str
    #: The command a person runs to rehearse a plan, named by a refusal.
    rehearse: str
    sources: tuple[str, ...] = WRITE_SOURCES
    #: U1142. A small add is never rehearsed: an adds only plan at or under
    #: ``gates.rehearsal_threshold`` skips its rehearsal although the verb is
    #: unproven or its write code changed. Set by ``playlist add`` alone,
    #: decided by Phillip on 2026-12-17; every other verb keeps the rule whole.
    small_adds_unrehearsed: bool = False


def requirement(verb: Verb, classified: rehearsal_rule.Classified, cfg: config.Config):
    """Whether ``verb``'s plan, classified, must be rehearsed before its apply."""
    return rehearsal_rule.rehearsal_required(
        classified, verb.name, cfg=cfg, sources=verb.sources,
        small_adds=verb.small_adds_unrehearsed,
    )


def _key(digest: str) -> dict[str, str]:
    return {"digest": digest}


def verdict(
    verb: Verb, digest: str, needed: rehearsal_rule.Requirement
) -> dict[str, Any]:
    """This plan's verdict on its newest rehearsal, by its digest.

    ``equal`` when one was kept of this digest and today's write code,
    ``differs-in-writes`` when the one kept was of other write code, and
    ``none``, or ``skipped`` when the rule requires none, when none was kept.
    """
    found = rehearsal.latest(verb=verb.name, key=_key(digest))
    base: dict[str, Any] = {
        "verdict": VERDICT_NONE, "rehearsal_run": None, "rehearsal_digest": None,
        "plan_digest": digest, "at": None, "lines": [],
    }
    if found is None:
        if not needed.required:
            return {**base, "verdict": VERDICT_SKIPPED, "reason": needed.sentence()}
        return base
    kept = {
        **base, "rehearsal_run": found.get("run_id"), "rehearsal_digest": found.get("digest"),
        "at": found.get("at"), "fingerprint": found.get("fingerprint"),
    }
    if found.get("fingerprint") == needed.fingerprint:
        return {**kept, "verdict": VERDICT_EQUAL}
    # A REHEARSAL OF OTHER WRITE CODE IS NO REHEARSAL OF THIS (U1092).
    return {
        **kept,
        "verdict": VERDICT_WRITES,
        "lines": [
            f"- {WRITE_CODE_FIELD} = {json.dumps(found.get('fingerprint'))}",
            f"+ {WRITE_CODE_FIELD} = {json.dumps(needed.fingerprint)}",
        ],
    }


def facts(needed: rehearsal_rule.Requirement, found: dict[str, Any]) -> dict[str, Any]:
    """The lines a gate screen shows: what the plan writes, the requirement and the verdict."""
    shown: dict[str, Any] = {
        "plan writes": needed.classified.counts(),
        "rehearsal requirement": needed.sentence(),
        "rehearsal_verdict": found,
    }
    if found["verdict"] in (VERDICT_EQUAL, VERDICT_WRITES):
        shown["rehearsal"] = (
            f"run {found['rehearsal_run']} at {found['at']}: digest "
            f"{found['rehearsal_digest']}, "
            + ("of today's write code" if found["verdict"] == VERDICT_EQUAL
               else "of other write code, so it is no rehearsal of this")
        )
    return shown


def refuse_unrehearsed(
    verb: Verb, gate: str, found: dict[str, Any], needed: rehearsal_rule.Requirement,
    *, actor: str,
) -> CratekitError:
    """The refusal of an apply the rule requires a rehearsal for, naming every reason."""
    kept = (
        "no rehearsal of this plan was kept"
        if found["verdict"] == VERDICT_NONE
        else f"the rehearsal under run {found.get('rehearsal_run')} was of other write code"
    )
    return refuse(
        REHEARSAL_REQUIRED,
        f"{needed.sentence()}; {kept}, so nothing was written; rehearse it with "
        f"{verb.rehearse}, then plan and answer it again",
        remedy=Remedy.ANSWER_DECISION,
        origin=_ORIGIN,
        detail={
            "gate": gate, "actor": actor, "verb": verb.name, "rehearsal_verdict": found,
            "rehearsal_requirement": needed.facts(),
        },
    )


def assert_may_apply(
    verb: Verb, gate: str, found: dict[str, Any], needed: rehearsal_rule.Requirement,
    *, actor: str,
) -> None:
    """Refuse, for every actor, an apply the rule requires a rehearsal for and none equals."""
    if needed.required and found["verdict"] != VERDICT_EQUAL:
        raise refuse_unrehearsed(verb, gate, found, needed, actor=actor)


def prove(
    verb: Verb, run_id: str, found: dict[str, Any], needed: rehearsal_rule.Requirement
) -> None:
    """Record a live apply that followed an equal rehearsal of today's code."""
    if found["verdict"] != VERDICT_EQUAL or found.get("fingerprint") != needed.fingerprint:
        return
    rehearsal_rule.record_proven(
        verb.name, run_id=run_id, rehearsal_run=str(found.get("rehearsal_run") or ""),
        fingerprint=needed.fingerprint,
    )


def skipped(digest: str, needed: rehearsal_rule.Requirement) -> dict[str, Any]:
    """What ``--rehearse --if-required`` answers when no rehearsal is required."""
    return {
        "verdict": VERDICT_SKIPPED, "plan_digest": digest, "reason": needed.sentence(),
        **needed.facts(),
    }


def _written_on_copy(
    area: rehearsal.Area, needed: rehearsal_rule.Requirement,
    write: Callable[[config.Config, Any], dict[str, Any]],
) -> dict[str, Any]:
    """``write`` on one handle of the copy, marked as the live handle will be."""
    db = rb_writer.open_db(area.database, require_closed=True, cfg=area.cfg)
    try:
        with rb_writer.adds_only(db, needed.classified.adds_only):
            return write(area.cfg, db)
    finally:
        rb_writer.close_db(db)


def _untouched(
    cfg: config.Config,
    before: rehearsal.Witness,
    state_before: tuple[tuple[str | int, ...], ...] | None,
    area: rehearsal.Area,
) -> None:
    """The live database's content and folders unmoved, and the live state when it was listed."""
    from cratekit.intake import rehearsal_scoped  # noqa: PLC0415 - it imports this module

    rehearsal.assert_untouched(before, kept=area.paths)
    if state_before is not None:
        rehearsal_scoped.assert_state_untouched(cfg, state_before, kept=area.paths)


def rehearse(
    cfg: config.Config,
    run_id: str,
    verb: Verb,
    *,
    digest: str,
    plan: Sequence[str],
    needed: rehearsal_rule.Requirement,
    write: Callable[[config.Config, Any], dict[str, Any]],
    own_handles: bool = False,
    folders: Iterable[Path] = (),
    witness_state: bool = False,
) -> dict[str, Any]:
    """Write the approved plan on a copy in a scratch area, check it, record it. Answers the facts.

    ``write`` is the verb's own write, given the area's config and a handle
    on the copy, MARKED ADDS ONLY AS THE LIVE HANDLE WILL BE, and answers the
    facts it read back. ``own_handles`` is a write that opens its own handles
    on the area's database and marks them itself, as ``adopt apply``'s filing
    does (U1096); it is given None. NOTHING LIVE IS WRITTEN, witnessed before
    and after; a failure keeps the area and names it.

    U1178. ``folders`` are live folders listed before and after, each entry's
    name, size, time and inode, so a rehearsal that moved, renamed, trashed or
    rewrote a music file in one is refused as the defect it would be (R-1810,
    R-1927), and one only the files another verb noted moved in meanwhile as a
    library that moved (R-2971, R-2987, R-3000, R-3013). ``witness_state`` lists the
    live library state folder to the file too, as
    :func:`cratekit.intake.rehearsal_scoped.state_listing` does, so a rehearsal
    that wrote a live record is refused, and so is one a phone's answer arrived
    beside (R-2961), a backup acknowledgment another process minted (R-2973), or
    what another verb wrote there (R-3001), said as that. A folder named that is not
    there is witnessed as absent, and the facts name it under ``folders not found``, so a witness over nothing is never read as one over the files.
    """
    from cratekit.intake import rehearsal_scoped  # noqa: PLC0415 - it imports this module

    before = rehearsal.witness(cfg, tuple(dict.fromkeys(Path(one) for one in folders)))
    state_before = rehearsal_scoped.state_listing(cfg) if witness_state else None
    area = rehearsal.open_area(cfg, run_id)
    kept = [str(path) for path in area.paths]
    try:
        with rehearsal.redirected(area):
            session.assert_backup_acknowledged(area.cfg)
            if own_handles:
                done = write(area.cfg, None)
            else:
                done = _written_on_copy(area, needed, write)
        rehearsal.assert_copy_sound(area.database, origin=_ORIGIN, after="the rehearsal's write")
    except CratekitError as exc:
        _untouched(cfg, before, state_before, area)
        inner = exc.cause
        raise refuse(
            inner.reason,
            f"{inner.message}; the rehearsal area is kept at {', '.join(kept)}",
            remedy=inner.remediation.remedy,
            steps=inner.remediation.steps,
            origin=_ORIGIN,
            detail={**dict(inner.detail), "rehearsal_area": kept},
            inner=inner,
        ) from exc
    except Exception as exc:
        _untouched(cfg, before, state_before, area)
        raise refuse(
            "internal-error",
            f"the rehearsal failed ({type(exc).__name__}: {exc}); the rehearsal area is "
            f"kept at {', '.join(kept)}",
            remedy=Remedy.REPORT_DEFECT,
            origin=_ORIGIN,
            detail={"rehearsal_area": kept},
        ) from exc
    _untouched(cfg, before, state_before, area)
    rehearsal.remove(area)
    facts_kept: dict[str, Any] = {
        "run": area.run_id, **done, "integrity": "ok", "area removed": True,
        **needed.facts(),
    }
    if before.folders:
        facts_kept["folders witnessed"] = sum(1 for _f, listed in before.folders if listed is not None)
        facts_kept["folders not found"] = [name for name, listed in before.folders if listed is None]
    recorded = rehearsal.record(
        run_id, verb=verb.name, key=_key(digest), digest=digest, plan=list(plan),
        facts=facts_kept, fingerprint=needed.fingerprint,
    )
    return {**facts_kept, "verdict": "rehearsed", "plan_digest": digest, "record": str(recorded)}
