"""One area of ``crate organize`` and the steps it is made of (U112).

A STEP is one plan a composed verb made, of one KIND, the word ``--only``
selects it by (U137). It is ``planned`` (its plan writes, once its area is
approved), ``nothing`` (its plan writes nothing), ``refused`` (its own
precondition refused, hiding no other step) or ``listed`` (named, and nothing
planned for it).

THE AREA'S DIGEST IS TAKEN OVER EVERY STEP'S KEY, STATE AND OWN DIGEST, a
refused step's reason standing in, so an answer binds to the plans the screen
showed and is stale once a step moves.

Layer: modules.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from functools import partial
from typing import Any

from cratekit.cli.output import digest_of
from cratekit.core import config
from cratekit.core.cause import Cause, CratekitError, refuse

#: A step's states, one word each.
PLANNED = "planned"
NOTHING = "nothing"
REFUSED = "refused"
LISTED = "listed"

#: What an applied step became.
APPLIED = "applied"
FAILED = "failed"


@dataclass
class Step:
    """One composed plan, and what became of it."""

    key: str
    title: str
    state: str
    detail: str
    digest: str | None = None
    counts: dict[str, Any] = field(default_factory=dict)
    items: list[dict[str, Any]] = field(default_factory=list)
    cause: Cause | None = None
    #: What runs once the area is approved; ``None`` for every state but planned.
    apply: Callable[[], dict[str, Any]] | None = None
    applied: dict[str, Any] | None = None
    #: The refusal an apply raised, kept whole so a re-raise keeps its type.
    error: CratekitError | None = None
    warnings: list[dict[str, str]] = field(default_factory=list)
    #: Every change the step makes to what the library holds, in words, as the
    #: rehearsal rule counts them (U1194).
    changes: list[str] = field(default_factory=list)
    #: Each membership already held that the step's commits would move, in words:
    #: no part of its plan, so a rehearsal is bound to it beside the digest. Read by
    #: ``read_moves`` once, when the rule is asked.
    moves: list[str] = field(default_factory=list)
    read_moves: Callable[[], Iterable[str]] | None = None
    #: The step's write made on a rehearsal's copy, given the copy's config;
    #: ``None`` when nothing of it can be made there.
    rehearse: Callable[[config.Config], dict[str, Any]] | None = None
    #: Why a rehearsal does not write the step, or leaves part of it out; empty when it writes it whole.
    unrehearsed: str = ""
    #: How many rows each playlist this step joins or leaves holds once it wrote, by
    #: id, for a step planned to run after it (R-2917).
    rows_after: dict[str, int] = field(default_factory=dict)
    #: The playlists a step that REFUSED holds a change to, by name, so a step that
    #: would move one of them out of its reach is not planned (R-2917).
    owed: frozenset[str] = frozenset()
    #: The step this one was planned to run after, and never without (R-2917).
    waits_on: Step | None = None

    @property
    def writes(self) -> bool:
        return self.state == PLANNED

    @property
    def failed(self) -> Cause | None:
        return self.error.cause if self.error is not None else None

    def identity(self) -> list[Any]:
        """What the area's digest covers of this step."""
        said = self.digest if self.cause is None else f"refused:{self.cause.reason}"
        return [self.key, self.state, said]

    def item(self) -> dict[str, Any]:
        """The step as its area's gate shows it."""
        shown: dict[str, Any] = {
            "step": self.key, "title": self.title, "state": self.state, "detail": self.detail,
            "counts": dict(self.counts), "plan": list(self.items),
        }
        if self.digest is not None:
            shown["digest"] = self.digest
        if self.cause is not None:
            shown["reason"] = self.cause.reason
        return shown


def refused(key: str, title: str, cause: Cause) -> Step:
    """A step whose own precondition refused, shown with its reason."""
    return Step(key=key, title=title, state=REFUSED, detail=cause.message, cause=cause)


def held_back(step: Step) -> CratekitError:
    """The refusal of a step whose :attr:`Step.waits_on` did not land, with nothing of it written."""
    before = step.waits_on.title if step.waits_on is not None else "the step before it"
    return refuse(
        "decision-stale",
        f"{step.title!r} was planned to run after {before!r}, which did not land, so nothing "
        f"of it was written; run organize again and approve what it shows now",
        origin=("organize", "steps"), detail={"step": step.key},
    )


def planned_step(
    key: str, title: str, writes: bool, detail: str, *, digest: str | None = None,
    counts: dict[str, Any] | None = None, items: Iterable[dict[str, Any]] = (),
    apply: Callable[[Step], dict[str, Any]] | None = None,
    changes: Iterable[str] = (),
    read_moves: Callable[[], Iterable[str]] | None = None,
    rehearse: Callable[[config.Config], dict[str, Any]] | None = None,
) -> Step:
    """A step its verb planned: ``planned`` when it writes, else ``nothing``.

    ``apply`` is handed the step, so a write can add the warnings it raised.
    ``changes``, ``read_moves`` and ``rehearse`` are the rehearsal rule's (U1194), kept only when it writes.
    """
    state = PLANNED if writes else NOTHING
    step = Step(key, title, state, detail, digest, dict(counts or {}), list(items))
    if writes and apply is not None:
        step.apply = partial(apply, step)
        step.changes = list(changes)
        step.read_moves = read_moves
        step.rehearse = rehearse
    return step


#: The fact a narrowed area shows in front of its steps (U137).
ONLY_FACT = "only these steps"
#: The fact naming the mirrored folders ``--folder`` narrowed the mirror to (U1246).
FOLDERS_FACT = "only these mirrored folders"


def selection(kinds: tuple[str, ...], only: frozenset[str] | None) -> tuple[str, ...] | None:
    """The area's own kinds ``--only`` chose, in the area's order; ``None`` for every one."""
    if only is None:
        return None
    return tuple(kind for kind in kinds if kind in only)


@dataclass
class Area:
    """One side of the library: its steps, what the author made, and its own refusal."""

    name: str
    steps: list[Step] = field(default_factory=list)
    #: The author's own playlists and folders, listed and never written.
    yours: list[dict[str, Any]] = field(default_factory=list)
    #: Writes no verb owns, suggested and never made.
    suggested: list[dict[str, Any]] = field(default_factory=list)
    #: Facts the screen shows in front of the steps.
    facts: dict[str, Any] = field(default_factory=dict)
    #: A refusal of the whole area, before any step: the database area with no
    #: backup acknowledgment. Its gate is not asked, since it could write nothing.
    cause: Cause | None = None
    #: The step kinds ``--only`` selected (U137), or ``None`` for every step.
    only: tuple[str, ...] | None = None
    #: The mirrored folders ``--folder`` named (U1246), none for every one.
    folders: tuple[str, ...] = ()
    #: What the area says beside its steps' own warnings.
    warnings: list[dict[str, str]] = field(default_factory=list)
    #: Every removal a planned step would make, one line each (U143), shown on
    #: the gate in place of the line that says nothing is removed.
    deletes: list[str] = field(default_factory=list)
    #: What a stale answer on this area says beside the two digests (U222):
    #: each step that moved since its gate showed it, one sentence each. Never digested.
    stale: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.only is not None:
            self.facts[ONLY_FACT] = ", ".join(self.only)

    def wants(self, kind: str) -> bool:
        """Whether a step of this kind is planned here."""
        return self.only is None or kind in self.only

    @property
    def writes(self) -> bool:
        return self.cause is None and any(step.writes for step in self.steps)

    def counts(self) -> dict[str, int]:
        tally = {PLANNED: 0, NOTHING: 0, REFUSED: 0, LISTED: 0}
        for step in self.steps:
            tally[step.state] = tally.get(step.state, 0) + 1
        return tally

    def identity(self) -> dict[str, Any]:
        """The document the area's digest is taken over, every step's own digest in it.

        A NARROWED AREA NAMES ITS SELECTION (U137), so an answer over the steps
        ``--only`` chose is never read as one over the whole area; with no
        selection the key is absent and the full digest stays as it was. So with the
        folders ``--folder`` named (U1246).
        """
        identity: dict[str, Any] = {
            "kind": "organize", "area": self.name, "steps": [step.identity() for step in self.steps]
        }
        if self.only is not None:
            identity["only"] = list(self.only)
        if self.folders:
            identity["folders"] = list(self.folders)
        return identity

    def digest(self) -> str:
        return digest_of(self.identity())

    def payload(self) -> dict[str, Any]:
        """The area as its gate digests and shows it, every step an item."""
        return {"digest": self.digest(), "items": [step.item() for step in self.steps]}

    def shown(self) -> dict[str, Any]:
        """The facts in front of the steps, the author's own things among them."""
        tally = self.counts()
        shown: dict[str, Any] = {
            "area": self.name,
            "steps": (
                f"{tally[PLANNED]} to apply, {tally[NOTHING]} with nothing to do, "
                f"{tally[REFUSED]} refused, {tally[LISTED]} listed only"
            ),
            **self.facts,
            "yours, not moved": [_your_line(one) for one in self.yours],
            "deletes": (
                list(self.deletes)
                if self.deletes
                else "nothing: no playlist, folder or track is deleted by organize"
            ),
        }
        if self.suggested:
            shown["suggested, not written"] = [one["suggestion"] for one in self.suggested]
        if not self.writes:
            shown["nothing to do"] = (
                "no step in this area has anything to write; answering still records "
                "the decision"
            )
        return shown

    def block(self) -> dict[str, Any]:
        """The area as the envelope's summary carries it."""
        block: dict[str, Any] = {
            "digest": self.digest(),
            "counts": self.counts(),
            "steps": [
                {
                    **step.item(),
                    **({"applied": step.applied} if step.applied is not None else {}),
                    **({"failed": step.failed.to_json()} if step.failed is not None else {}),
                }
                for step in self.steps
            ],
            "yours": list(self.yours),
            "suggested": list(self.suggested),
            # THE FACTS RIDE THE REPORT TOO, since ``--report`` asks nothing and a
            # missing backup acknowledgment it notes would otherwise reach no one.
            "facts": dict(self.facts),
        }
        if self.cause is not None:
            block["refused"] = self.cause.to_json()
        return block


def _your_line(one: dict[str, Any]) -> str:
    home = one.get("suggested_home")
    return f"{one['name']} ({one['place']})" + (
        f": suggested home {home}, not moved" if home else ": not moved"
    )


def _with_steps(said: str, cause: Cause) -> str:
    """What a refusal says, with its remediation's steps after it."""
    steps = cause.remediation.steps
    return said + ("; " + "; ".join(steps) if steps else "")


def _row(key: str, title: str, status: str, detail: str, remedy: str | None) -> dict[str, Any]:
    return {"key": key, "title": title, "status": status, "detail": detail, "remedy": remedy}


def check(area: Area, step: Step) -> dict[str, Any]:
    """One step as a ``diagnostic/1`` check row, since the default output prints rows."""
    status = {PLANNED: "info", NOTHING: "ok", REFUSED: "fail", LISTED: "info"}[step.state]
    detail = step.detail
    remedy = None
    if step.cause is not None:
        remedy = str(step.cause.remediation.remedy)
        detail = _with_steps(step.detail, step.cause)
    if step.failed is not None:
        status = "fail"
        detail = f"failed on apply: {step.failed.message}"
        remedy = str(step.failed.remediation.remedy)
    elif step.applied is not None:
        status = "ok"
        detail = f"{APPLIED}: {step.detail}"
    key = f"organize.{area.name}.{step.key}"
    return _row(key, f"{area.name}: {step.title}", status, detail, remedy)


def area_check(area: Area) -> dict[str, Any]:
    """The area's own row: its refusal, or what the author made, listed."""
    key = f"organize.{area.name}"
    if area.cause is not None:
        detail = f"not planned: {_with_steps(area.cause.message, area.cause)}"
        return _row(key, area.name, "fail", detail, str(area.cause.remediation.remedy))
    facts = "; ".join(
        f"{name}: {value}" for name, value in area.facts.items() if isinstance(value, (str, int))
    )
    detail = (f"{facts}; " if facts else "") + f"{len(area.yours)} of your own listed and not moved"
    if area.yours:
        detail += ": " + "; ".join(_your_line(one) for one in area.yours)
    if area.suggested:
        detail += f"; {len(area.suggested)} suggestion(s) nothing writes: " + "; ".join(
            one["suggestion"] for one in area.suggested
        )
    return _row(key, area.name, "info", detail, None)


__all__ = [
    "APPLIED", "FAILED", "FOLDERS_FACT", "LISTED", "NOTHING", "ONLY_FACT", "PLANNED", "REFUSED", "Area", "Step",
    "area_check", "check", "held_back", "planned_step", "refused", "selection",
]
