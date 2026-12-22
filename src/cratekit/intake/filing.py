"""A native landing files the rows it made into the library tree, under the landing's one answer (U165).

Two commits, one answer. A landing's rows have no content id until it commits,
so the gate digests a PREDICTION, :func:`cratekit.adopt.plan.predicted_place`,
of where adoption would file each; after the commit the run plans adoption over
the landed ids and files them through
:func:`cratekit.adopt.apply_cli.file_plan` only when every entry equals its
prediction. When they differ nothing is filed and nothing rolled back: the
landing stands, and the run names the rows and ``crate adopt apply``.

Layer: modules, writing through adoption's own writers.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Mapping, Sequence

from cratekit.adopt import apply_cli, collection, filing_rule
from cratekit.adopt import plan as plan_engine
from cratekit.adopt import scan as adopt_scan
from cratekit.adopt.scan import Disposition
from cratekit.core import config, tags, taxonomy
from cratekit.core.cause import CratekitError, refuse

if TYPE_CHECKING:
    from cratekit.intake import native, rehearsal

_ORIGIN = ("intake", "filing")

#: What :func:`file_landed` did, in one word each.
FILED = "filed"
FILED_DIFFERENTLY = "filed-differently"
NOT_FILED = "not-filed"
NOTHING_TO_FILE = "nothing-to-file"

#: The warning a landing carries when the filing did not follow it.
FILED_DIFFERENTLY_WARNING = "landing-filed-differently"
NOT_FILED_WARNING = "landing-not-filed"
#: The warning a landing carries when its rows were filed and their genre
#: Favorites were not (U1096): refused, the adds only mark among the causes.
FAVORITES_NOT_FILED_WARNING = "landing-favorites-not-filed"

#: The verb a person runs to file what a landing could not.
ADOPT_APPLY = "crate adopt apply"

#: Who a rehearsal's filing records as approving it on the copy (U1096): a
#: rehearsal asks no gate, and the copy's ledger is removed with its area.
REHEARSAL_ACTOR = "rehearsal"

#: The warning a rehearsal carries when its filing on the copy did not file.
REHEARSAL_NOT_FILED_WARNING = "intake-rehearsal-not-filed"


@dataclass(frozen=True, slots=True)
class Prediction:
    """One file to be added and where adoption would file its row."""

    target: Path
    place: plan_engine.Predicted

    def identity(self) -> list[str]:
        return [str(self.target), *self.place.identity()]

    def shown(self) -> str:
        """The place on the gate screen, by the taxonomy's identifiers."""
        return shown_place(self.place)


def shown_place(place: plan_engine.Predicted) -> str:
    """One prediction in words: its bucket and sub, or why it is placed nowhere."""
    if place.disposition is Disposition.ROUTE:
        vocal = f", and its vocal sub {place.vocal_sub}" if place.vocal_sub else ""
        return f"{place.bucket} / {place.sub}{vocal}"
    if place.disposition is Disposition.NEEDS_GENRE:
        return "placed nowhere: no genre adoption can file"
    if place.disposition is Disposition.EXCLUDED:
        # The one exclusion a prediction makes (U1169).
        return "placed nowhere: left alone, the genre tree does not file it"
    return f"placed nowhere: {place.disposition}"


def predict(
    declared: taxonomy.Taxonomy, rows: Sequence[native.RowPlan], *, tools: str | None
) -> tuple[Prediction, ...]:
    """Where adoption would file each row to be added, read off the plan and its file.

    The genre is the row's (U163), the word adoption reads; the energy and
    the peak hand mark (U1125) the file's, through one open, unreadable
    predicting as none and unmarked, as the scan records it. ``tools`` is the
    configured tools folder, so a row the genre tree leaves alone (U1169) is
    predicted as the scan will carry it, excluded.
    """
    predicted: list[Prediction] = []
    for row in rows:
        genre = row.genre.name if row.genre is not None else ""
        try:
            energy, peak = adopt_scan.read_level_and_mark(row.source)
        except (tags.TagReadFailed, OSError):
            energy, peak = None, False
        predicted.append(
            Prediction(
                target=row.target,
                place=plan_engine.predicted_place(
                    declared, genre, energy, vox=row.vox, peak=peak,
                    path=str(row.target), tools=tools,
                ),
            )
        )
    return tuple(predicted)


def read(
    cfg: config.Config,
    db: Any,
    declared: taxonomy.Taxonomy,
    predicted: Sequence[Prediction],
    *,
    hearted: frozenset[str] = frozenset(),
    hearted_targets: frozenset[str] = frozenset(),
    source_fills: bool,
) -> filing_rule.Reading:
    """What filing ``predicted`` after the commit writes, read on the plan's handle (U1096).

    Every place the filing files into and every genre Favorites its additive
    half adds to, read for the gaps their commits close; ``hearted`` the rows
    already held that the landing's hearts make favourites, ``hearted_targets``
    the new files they make favourites, which join their genre's Favorites,
    and ``source_fills`` when the hearts fill the favourites' source before it.
    """
    filed: dict[str, list[str | None]] = {}
    for one in predicted:
        if one.place.disposition is Disposition.ROUTE and str(one.target) in hearted_targets:
            filed.setdefault(one.place.bucket, []).append(None)
    return filing_rule.read(
        cfg, db, declared,
        pairs=filing_rule.pairs_of_places(declared, (one.place for one in predicted)),
        filed=filed, hearted=hearted, source_fills=source_fills,
    )


def fact(predicted: Sequence[Prediction] | None, *, why: str, tree: str) -> str:
    """The gate screen's one line on the filing after the landing."""
    if predicted is None:
        return f"nothing, {why}" if why else "nothing"
    nowhere = sum(1 for one in predicted if one.place.disposition is not Disposition.ROUTE)
    placed = len(predicted) - nowhere
    said = f"{placed} new row(s) into {tree} under this answer"
    if nowhere:
        said += f", {nowhere} placed nowhere"
    return said + ", when adoption plans each as shown; otherwise nothing is filed"


def identity(predicted: Sequence[Prediction]) -> list[list[str]]:
    """What the landing's digest covers of the filing: every prediction."""
    return [one.identity() for one in predicted]


@dataclass(frozen=True, slots=True)
class Filed:
    """What the filing after a landing did, and why when it did not."""

    state: str
    #: Each row whose plan after the commit is not its prediction, in words.
    differing: tuple[str, ...] = ()
    #: The landed rows adoption places nowhere, by file name, and why.
    nowhere: tuple[str, ...] = ()
    #: The rows filed, the memberships the tree writer added, and the Favorites.
    filed: int = 0
    memberships: int = 0
    favorites: Mapping[str, object] | None = None
    #: The refusal that stopped the filing, in a sentence, when one did.
    why: str = ""
    #: Why the genre Favorites were not added whole after the rows were filed,
    #: when a live run would not skip them the same way (U1096).
    favorites_skipped: str = ""


def file_landed(
    cfg: config.Config,
    declared: taxonomy.Taxonomy,
    predicted: Sequence[Prediction],
    landed: native.NativeLanded,
    *,
    actor: str,
    adds_only: bool = False,
) -> Filed:
    """Plan adoption over the rows the landing made and file them when every one is as predicted.

    After the landing's handle closes, the collection cache forgotten since it
    may predate the commit. A refusal is a filing that did not happen
    (:data:`NOT_FILED`), never a landing that failed; ``adds_only`` marks both
    of the filing's handles (U1096), so a commit of it that would change what
    was there is one such refusal, rolled back.
    """
    by_target = {str(row.target): row.content_id for row in landed.added}
    expected = {
        by_target[str(one.target)]: one for one in predicted if str(one.target) in by_target
    }
    if not expected:
        return Filed(state=NOTHING_TO_FILE)
    collection.reset_cache()
    try:
        plan = apply_cli.current_plan(cfg, declared, scope=frozenset(expected))
    except CratekitError as exc:
        return Filed(state=NOT_FILED, why=exc.cause.message)
    found = {entry.content_id: entry for entry in plan.firsts()}
    differing: list[str] = []
    for content_id, one in expected.items():
        entry = found.get(content_id)
        now = plan_engine.Predicted.of(entry) if entry is not None else None
        if now != one.place:
            said = shown_place(now) if now is not None else "not in the census at all"
            differing.append(f"{one.target.name}: predicted {one.shown()}, planned {said}")
    if differing:
        return Filed(state=FILED_DIFFERENTLY, differing=tuple(differing))
    nowhere = tuple(
        f"{one.target.name}: {one.shown()}"
        for one in expected.values()
        if one.place.disposition is not Disposition.ROUTE
    )
    if not plan.applicable():
        return Filed(state=FILED, nowhere=nowhere)
    try:
        membership, report, _gathered, favorites = apply_cli.file_plan(
            cfg, plan, declared, actor=actor, refuse_unplaced=_refuse_unplaced,
            adds_only=adds_only,
        )
    except CratekitError as exc:
        return Filed(state=NOT_FILED, nowhere=nowhere, why=exc.cause.message)
    if report.failed:
        return Filed(
            state=NOT_FILED,
            nowhere=nowhere,
            memberships=membership.added,
            why=(
                f"{len(report.failed)} of the landed rows could not be recorded as "
                f"filed: {', '.join(sorted(report.failed))}"
            ),
        )
    return Filed(
        state=FILED,
        nowhere=nowhere,
        filed=len(report.applied) + len(report.already_applied),
        memberships=membership.added,
        favorites=favorites,
        favorites_skipped=_favorites_skipped(favorites),
    )


def _favorites_skipped(favorites: Mapping[str, object]) -> str:
    """Why the additive half did not add whole, or empty when it did or skipped as live would."""
    if not favorites or apply_cli.favorites_read_back(favorites):
        return ""
    said = str(favorites.get("skipped") or "") or "; ".join(
        str(one) for one in favorites.get("disagreements") or ()
    )
    cause = str(favorites.get("cause") or "")
    return f"{said} ({cause})" if cause else said


def _refuse_unplaced(membership: Any) -> None:
    """Refuse before the ledger is marked when a landed row could not be placed (R-148)."""
    if not membership.skipped:
        return
    unplaced = sorted({str(match.requested) for match in membership.skipped})
    raise refuse(
        "adopt-entries-failed",
        f"{len(unplaced)} landed row(s) could not be placed in the library tree, "
        f"so nothing was recorded as filed: {', '.join(unplaced)}",
        origin=_ORIGIN,
        detail={"unplaced": unplaced},
    )


def warnings(filed: Filed) -> list[dict[str, str]]:
    """What a landing says about its filing, when there is something to say."""
    if filed.state == FILED_DIFFERENTLY:
        return [
            {
                "code": FILED_DIFFERENTLY_WARNING,
                "message": (
                    f"the rows landed and none was filed, because adoption plans "
                    f"{len(filed.differing)} of them differently from what this "
                    f"landing's answer approved: {'; '.join(filed.differing)}; run "
                    f"{ADOPT_APPLY} to file them as they are planned now"
                ),
            }
        ]
    if filed.favorites_skipped:
        return [
            {
                "code": FAVORITES_NOT_FILED_WARNING,
                "message": (
                    f"the rows landed and were filed, and their genre Favorites were not "
                    f"added: {filed.favorites_skipped}; crate favorites refresh adds what "
                    f"is owed"
                ),
            }
        ]
    if filed.state == NOT_FILED:
        return [
            {
                "code": NOT_FILED_WARNING,
                "message": (
                    f"the rows landed and were not filed: {filed.why}; run "
                    f"{ADOPT_APPLY} to file them"
                ),
            }
        ]
    return []


def file_rehearsed(
    area: rehearsal.Area,
    declared: taxonomy.Taxonomy,
    predicted: Sequence[Prediction] | None,
    landed: native.NativeLanded,
    *,
    adds_only: bool,
) -> Filed | None:
    """The filing after a rehearsal's landing, on its copy, as the live run files (U1096).

    Under the area's redirected config and installation state, its handles
    marked as the live filing's will be; None when the landing files nothing.
    The collection cache is forgotten after, since it read the copy.
    """
    from cratekit.intake import rehearsal  # noqa: PLC0415 - the landing's own area

    if predicted is None:
        return None
    with rehearsal.redirected(area):
        try:
            return file_landed(
                area.cfg, declared, predicted, landed, actor=REHEARSAL_ACTOR, adds_only=adds_only
            )
        finally:
            collection.reset_cache()


def rehearsed_facts(filed: Filed | None) -> dict[str, Any]:
    """What a rehearsal's record says of its filing on the copy."""
    if filed is None:
        return {"filing": "none"}
    facts: dict[str, Any] = {
        "filing": filed.state, "filed": filed.filed, "filing memberships": filed.memberships,
    }
    if filed.why or filed.differing:
        facts["filing why"] = filed.why or "; ".join(filed.differing)
    if filed.favorites_skipped:
        facts["filing favorites skipped"] = filed.favorites_skipped
    return facts

