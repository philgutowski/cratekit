"""Mirror vocal file tags into library My Tags.

My Tags are not content columns, so U21's per-field policy does not govern
them; the writers are :func:`cratekit.core.rb_writer.ensure_my_tag_value` and
:func:`cratekit.core.rb_writer.add_my_tag`, add-only and idempotent. The one
removal is a person's No vocals answer applied by ``swipe apply`` (R-2277),
through :func:`commit_vocal_tags`; this verb never asks for one. The open
names the configured database path explicitly (R-15), and the analysis watch
names ``watch_roots``.

Layer: write.
"""

from __future__ import annotations

import json
import math
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from cratekit.cli import output
from cratekit.cli.output import Envelope, confirm_gate, digest_of, load_config
from cratekit.core import analysis_store, config, locations, rb_writer, routing, session, tags
from cratekit.core.cause import Cause, Outcome, refuse
from cratekit.core.exit_codes import Remedy
from cratekit.write import routing_pass, trees

_ORIGIN = ("write", "metadata_cli")

WORKFLOW = "mytags-vocals"

#: The refusal the plan, the apply and doctor's ``library.paths_resolved`` share
#: when most of the collection records a path no prefix rule maps (R-372).
PATHS_MAJORITY_UNRESOLVED = "library-paths-majority-unresolved"

#: How many recorded prefixes the refusal names, rather than a wall of paths.
_NAMED_PREFIXES = 3

#: The explicit gate ``--apply`` stops at before any association is written (U1030).
CONFIRM_GATE = "metadata.mytags-vocals.confirm"

#: What this verb's write is filed under in a session record's change summary,
#: stable, unlike ``CATEGORY``, a display name a person can rename (R19).
CHANGE_KEY = "my-tags.vocals"

#: The My Tag category the vocal values sit in, a display name a person can rename.
CATEGORY = "Vocals"
#: The value that says a track has vocals, and so belongs in its bucket's vocal sub.
VALUE_VOX = "vox"
VALUE_MALE = "male vox"
VALUE_FEMALE = "female vox"

#: Matches ``cratekit.analysis.cli.DEFAULT_VOCAL_THRESHOLD``; this layer may not
#: import the analysis package.
DEFAULT_VOCAL_THRESHOLD = 12.0

STATE_KEY_VOCAL_CALIBRATION = "vocal_calibration"

#: The detector a level rekordbox scored names in ``voxdetector``, and the one
#: answer to whether a level clears the cut for its detector (U973), handed on
#: here so a feature package asks the vocals verb rather than the core.
DETECTOR_REKORDBOX = routing.DETECTOR_REKORDBOX
clears_vocal_cut = routing.clears_vocal_cut


def read_vocal_level(path: Path) -> tuple[int | None, str | None]:
    """The file's ``voxlevel`` and what scored it, through one container open (U973).

    A level that is not a whole number is None, as :func:`tags.read_vox_from_file`
    reads it; no ``voxdetector`` is None, a level the model scored.
    """
    values = tags.read_tags(path, ("voxlevel", "voxdetector"))
    level = tags.whole_number(values["voxlevel"], field="voxlevel", path=path)
    return level, values["voxdetector"]


def mark_model_scored(path: Path) -> bool:
    """Take ``voxdetector`` off a file whose level the model has just written (U973)."""
    return tags.clear_tags(path, ("voxdetector",))


def with_rekordbox(cfg: config.Config, model: float | None) -> float | None:
    """The model's cut carrying rekordbox's beside it, from the settings (U973); None stays None."""
    if model is None:
        return None
    return routing.VocalCut(model, rekordbox=cfg.analysis.rekordbox_vocal_cut)


#: A person's two vocals answers, as the phone sends them (U999).
HAND_YES = "yes"
HAND_NO = "no"


class HandAnswers(dict):
    """Each row's standing hand answer by content id; how many rows had no
    baseline to tell a hand change in rekordbox by (U1026), which the plan's
    totals carry as ``unjudged``; and each row's vocal values a person took off
    by hand in rekordbox, which the plan never adds back."""

    unjudged: int = 0
    withheld: Mapping[str, frozenset[str]] = {}


def vocal_tag_values(
    voxlevel: int | None,
    voxgender: str | None,
    cut: float,
    hand: str | None = None,
    *,
    detector: str | None = None,
) -> list[str]:
    """The My Tag values a track should carry: the one answer to whether it has vocals.

    A PERSON'S ANSWER OUTRANKS THE MODEL (U999, decision 8 of idea #1148): a hand
    ``yes`` gives ``vox`` whatever the score, a hand ``no`` gives none of the
    three. With no hand answer, nothing below the with-vox cut. Gender stays the
    model's, read only for a with-vox track, so a gendered value always comes
    with vox. Any other hand value is no hand answer. The level is held to its
    ``detector``'s cut by :func:`clears_vocal_cut` (U973).
    """
    if hand == HAND_NO:
        return []
    if hand != HAND_YES and not clears_vocal_cut(voxlevel, detector, cut):
        return []
    values = [VALUE_VOX]
    if voxgender == "M":
        values.append(VALUE_MALE)
    elif voxgender == "F":
        values.append(VALUE_FEMALE)
    return values


def vocal_cut(cfg: config.Config) -> float:
    """The with-vox threshold for tagging: the fitted cut, or the default when none
    was fitted. An unreadable file refuses in :func:`load_vocal_threshold`.
    """
    threshold = load_vocal_threshold(cfg)
    if threshold is None:
        return with_rekordbox(cfg, DEFAULT_VOCAL_THRESHOLD)
    return threshold


def load_vocal_threshold(cfg: config.Config) -> float | None:
    """The fitted with-vox cut from :func:`load_vocal_calibration`, or None, carrying
    rekordbox's cut beside it (U973)."""
    record = load_vocal_calibration(cfg)
    return None if record is None else with_rekordbox(cfg, record["threshold"])


def load_vocal_calibration(cfg: config.Config) -> dict[str, Any] | None:
    """The library's vocal calibration record, or None when there is none.

    The one reader, so a corrupt file refuses alike on every surface; the record
    comes back whole with ``threshold`` checked and a float (U90). A missing file
    is None, not the default cut, so routing leaves the vocal dimension
    uncompared (R-276). An unreadable file refuses.
    """
    path = config.state_path(STATE_KEY_VOCAL_CALIBRATION, cfg)
    if not path.is_file():
        return None
    # A non-object payload raises TypeError at the subscript. A NaN cut would
    # tag every scored track as vox, so a threshold that is not finite, a JSON
    # boolean (a cut of 1.0) and an overflowing integer are unreadable too.
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
        raw = record["threshold"]
        if isinstance(raw, bool):
            raise TypeError(f"threshold {raw} is a boolean, not a number")
        threshold = float(raw)
        if not math.isfinite(threshold):
            raise ValueError(f"threshold {threshold} is not a finite number")
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as exc:
        raise refuse(
            "vocal-calibration-unreadable",
            f"this library's vocal calibration at {path} could not be read "
            f"({type(exc).__name__}: {exc}), so no with-vox cut can be taken from it",
            steps=(
                "calibrate again over the whole library, the library root walked "
                "recursively, which rewrites it from every scored track",
                f"or delete {path}, after which My Tags use the default cut of "
                f"{DEFAULT_VOCAL_THRESHOLD} and the routing passes file nothing "
                f"under the vocal sub-playlist until a calibration is written",
            ),
            origin=_ORIGIN,
            detail={"calibration": str(path), "kind": type(exc).__name__},
        ) from exc
    return {**record, "threshold": threshold}


def _prefix_rules(cfg: config.Config) -> list[locations.PrefixRule]:
    return list(locations.prefix_rules(cfg.resolved_prefix_map()))


@dataclass(frozen=True, slots=True)
class ResolutionTotals:
    """How the collection's active rows resolve on this machine (R-372).

    ``unresolved`` is every row with no readable file. ``unmapped`` is those
    under no rule alone, the only ones a prefix rule fixes, and is what the
    majority rule reads. ``prefixes`` groups them so the refusal names the drive.
    """

    active: int
    unresolved: int
    unmapped: int
    prefixes: Mapping[str, int] = field(default_factory=dict)

    @property
    def majority_unmapped(self) -> bool:
        """Strictly more than half of the active rows are unmapped; never over none."""
        return self.active > 0 and self.unmapped * 2 > self.active

    def as_dict(self) -> dict[str, int]:
        return {"active": self.active, "unresolved": self.unresolved, "unmapped": self.unmapped}


@dataclass(frozen=True, slots=True)
class _Survey:
    """One walk of the collection: the totals and the rows that resolved to a file."""

    totals: ResolutionTotals
    resolved: tuple[tuple[trees.ContentRow, Path], ...]


def _survey(cfg: config.Config, db: Any) -> _Survey:
    """The one walk of the collection, for the plan and doctor alike.

    Rows are located by ``trees.located`` and counted in one place, so the plan's
    totals and the doctor check cannot disagree. A path counts only when it
    exists as a file.
    """
    root = Path(cfg.library.root)
    prefix_map = _prefix_rules(cfg)
    active = unresolved = unmapped = 0
    prefixes: Counter[str] = Counter()
    resolved: list[tuple[trees.ContentRow, Path]] = []
    for row in routing_pass.content_rows(db):
        if row.deleted:
            continue
        active += 1
        try:
            _, outcome = trees.located(row.recorded, root=root, prefix_map=prefix_map)
        except locations.LocationDecodeError:
            # Another host or an undecodable location: unresolved, not unmapped,
            # and not a defect that ends the walk.
            unresolved += 1
            continue
        if outcome.resolution is locations.Resolution.UNMAPPED:
            unmapped += 1
            prefixes[outcome.prefix or "?"] += 1
        path = Path(outcome.path) if outcome.path is not None else None
        if path is None or not _is_a_file(path):
            unresolved += 1
            continue
        resolved.append((row, path))
    return _Survey(
        ResolutionTotals(
            active=active,
            unresolved=unresolved,
            unmapped=unmapped,
            prefixes=dict(prefixes.most_common()),
        ),
        tuple(resolved),
    )


def survey(cfg: config.Config, db: Any) -> _Survey:
    """The one walk, for a reader outside this module: the two whole library
    audits (U1017) walk the collection exactly as this verb does, so the three
    never disagree about which rows resolve.
    """
    return _survey(cfg, db)


def _is_a_file(path: Path) -> bool:
    """Whether a file is there, a refusal to answer read as no.

    ``Path.is_file`` raises on an unenterable directory, a refused name, an input
    error or a null byte, and one such row must not end the walk.
    """
    try:
        return path.is_file()
    except (OSError, ValueError):
        return False


def resolution_totals(cfg: config.Config, db: Any) -> ResolutionTotals:
    """How the collection resolves, for doctor's ``library.paths_resolved``."""
    return _survey(cfg, db).totals


#: What the majority refusal says cannot be done, for the verb it was written for.
_VOCALS_BLOCKED = "nothing about its vocals can be reported or written"


def majority_unmapped_cause(
    cfg: config.Config, totals: ResolutionTotals, *, blocked: str = _VOCALS_BLOCKED
) -> Cause:
    """The refusal every surface raises when most rows record an unmapped path.

    ``blocked`` is the clause naming what cannot be done, the raising verb's
    own. ``RUN_SETUP``, since setup reads rekordbox's drive names and offers the
    rule.
    """
    named = list(totals.prefixes.items())[:_NAMED_PREFIXES]
    listed = ", ".join(f"{count} under {prefix}" for prefix, count in named)
    more = len(totals.prefixes) - len(named)
    if more > 0:
        listed += f", and {more} other prefix{'es' if more > 1 else ''}"
    current = [{"from": source, "to": target} for source, target in cfg.resolved_prefix_map()]
    return refuse(
        PATHS_MAJORITY_UNRESOLVED,
        (
            f"{totals.unmapped} of {totals.active} active rows record a path "
            f"under no library.location_prefix_map rule ({listed}), so this "
            f"library cannot be read from here and {blocked} until the rule exists"
        ),
        remedy=Remedy.RUN_SETUP,
        steps=(
            "run setup again with the database present; it reads the drive "
            "rekordbox recorded the library under and where it is mounted today, "
            "and offers the rule",
            "or add library.location_prefix_map = [{ from = \"<recorded prefix>\", "
            "to = \"<where it is mounted>\" }] to the configuration by hand, with "
            "from equal to to when the folder is exactly where the rows say",
        ),
        origin=_ORIGIN,
        detail={**totals.as_dict(), "prefixes": dict(totals.prefixes), "prefix_map": current},
    ).cause


def _refused_plan(ctx, plan: dict[str, Any], cause: Cause) -> Envelope:
    """The plan, whole, under a failed outcome naming why it may not be acted on.

    The totals stay as the evidence. Built through ``output.build`` because the
    context's envelope helper takes no cause; no warning, since this is no success.
    """
    return output.build(
        verb=ctx.entry.name,
        run_id=ctx.run.run_id,
        schema=ctx.entry.output_schema or output.current_schema("plan"),
        started=ctx.started,
        outcome=Outcome.FAILED,
        code=cause.code,
        data=plan,
        cause=cause,
    )


def _open(cfg: config.Config, *, writing: bool) -> Any:
    target = rb_writer.live_db_path(cfg)
    return rb_writer.open_db(
        target,
        require_closed=writing,
        cfg=cfg,
    )


def _rollback_quietly(db: Any) -> None:
    try:
        db.session.rollback()
    except Exception:  # noqa: BLE001 - a failed cleanup must not hide its cause
        return


def plan_mytags(
    cfg: config.Config, db: Any, hand: Mapping[str, str] | None = None
) -> dict[str, Any]:
    """The plan this verb shows: which existing rows would receive which values."""
    return _plan_from(cfg, _survey(cfg, db), hand)


def _plan_from(
    cfg: config.Config, survey: _Survey, hand: Mapping[str, str] | None = None
) -> dict[str, Any]:
    """The plan over one walk, so the verb can keep the walk's grouping beside it.

    ``hand`` is each row's standing vocals answer by content id (U999), read
    first. A row a person decided is an item whatever it gains, its answer under
    ``decided``, so the screen says which rows a person decided and the digest
    covers the answer; a hand ``no`` is an item with no values.
    """
    cut = vocal_cut(cfg)
    unjudged = hand.unjudged if isinstance(hand, HandAnswers) else 0
    withheld = hand.withheld if isinstance(hand, HandAnswers) else {}
    hand = hand or {}
    items: list[dict[str, Any]] = []
    for row, path in survey.resolved:
        answer = hand.get(str(row.content_id))
        if answer not in (HAND_YES, HAND_NO):
            answer = None
        level, detector = read_vocal_level(path)
        values = vocal_tag_values(
            level, tags.read_voxgender_from_file(path), cut, answer, detector=detector
        )
        taken_off = withheld.get(str(row.content_id), frozenset())
        values = [value for value in values if value not in taken_off]
        if values or answer is not None:
            item: dict[str, Any] = {"content_id": row.content_id, "values": values, "path": str(path)}
            if answer is not None:
                item["decided"] = answer
            items.append(item)
    return {
        "digest": digest_of({"kind": WORKFLOW, "cut": cut, "items": items}),
        "items": items,
        "totals": {
            "count": len(items),
            **survey.totals.as_dict(),
            "cut": cut,
            "decided": sum(1 for item in items if "decided" in item),
            "unjudged": unjudged,
            "written": 0,
            "already": 0,
        },
        "chunk": None,
    }


def apply_mytags(cfg: config.Config, db: Any, plan: dict[str, Any]) -> dict[str, int]:
    """Ensure the Vocals category and add missing associations. Does not commit."""
    written = 0
    already = 0
    by_value: dict[str, list[str]] = {}
    for item in plan["items"]:
        for value_name in item["values"]:
            by_value.setdefault(value_name, []).append(item["content_id"])
    for value_name, content_ids in by_value.items():
        value_row = rb_writer.ensure_my_tag_value(db, CATEGORY, value_name)
        for content_id in content_ids:
            if rb_writer.add_my_tag(db, value_row, content_id):
                written += 1
            else:
                already += 1
    return {"written": written, "already": already}


#: The vocal values a removal may take off, and no other My Tag (R-2277).
VALUES = (VALUE_VOX, VALUE_MALE, VALUE_FEMALE)

#: The one table the vocal write asks its commit to admit an untagging in.
UNTAGS = (rb_writer.MYTAG_LINK_TABLE,)


def _live(row: Any, what: str) -> bool:
    """Whether one My Tag row is live, through the one read of the marker."""
    return not rb_writer.soft_deleted(
        row,
        message=(
            f"the {what} row {getattr(row, 'ID', '?')!r} cannot say whether rekordbox "
            f"removed it, and treating it either way could take off a tag nobody asked to"
        ),
        origin=_ORIGIN,
        detail={"row": str(getattr(row, "ID", "")), "kind": what},
    )


def remove_mytags(db: Any, plan: Mapping[str, Any]) -> int:
    """Take each item's ``removes`` off its row, a soft delete of each live association. Does not commit.

    R-2277: a person's No vocals answer on a row already tagged. ONLY THE THREE
    VOCAL VALUES, inside a live category of :data:`CATEGORY`, as
    :mod:`cratekit.write.vox_tag` reads them; any other name refuses before a
    row is touched. Returns the associations marked.
    """
    asked = {name for item in plan["items"] for name in item.get("removes", ())}
    stray = sorted(asked - set(VALUES))
    if stray:
        raise refuse(
            "internal-error",
            f"a vocal My Tag removal named {stray}, which are not vocal values, so nothing was taken off",
            origin=_ORIGIN,
            detail={"names": stray},
        )
    if not asked:
        return 0
    categories = {str(tag.ID) for tag in db.get_my_tag(Name=CATEGORY) if _live(tag, "My Tag")}
    rows = {
        name: [
            value
            for value in db.get_my_tag(Name=name)
            if str(getattr(value, "ParentID", "") or "") in categories and _live(value, "My Tag")
        ]
        for name in sorted(asked)
    }
    return sum(
        len(rb_writer.remove_my_tags(db, rows[name], str(item["content_id"])))
        for item in plan["items"]
        for name in item.get("removes", ())
    )


def _record_mytags_commit(
    record: session.SessionRecord, written: int, cfg: config.Config, removed: int = 0
) -> None:
    """Record this verb's commit on its session record, when it wrote anything.

    A second apply writes nothing and claims no commit. Keyed on ``CHANGE_KEY``,
    never the category's display name (R19). An association taken off is
    counted ``updated``, since its row is marked and kept (R-2277).
    """
    if written <= 0 and removed <= 0:
        return
    session.record_commit(
        record,
        CHANGE_KEY,
        session.ChangeSummary(
            (session.TreeChange(tree=CHANGE_KEY, created=written, updated=removed),)
        ),
        cfg,
    )


#: The vocals verb's commit record, for a verb that writes ``vox`` in its own commit (U973).
record_mytags_commit = _record_mytags_commit


def commit_vocal_tags(
    cfg: config.Config, db: Any, plan: Mapping[str, Any], *, workflow: str
) -> dict[str, int]:
    """Add the plan's values, and take off its ``removes``, through the guarded commit, behind the
    session gates, with its undo.

    The one writer of the vocal My Tags on an existing row, shared by this verb
    and ``swipe apply`` (U999). Only ``swipe apply`` plans a ``removes``, for a
    No vocals answer (R-2277), and only then is the commit asked to admit an
    untagging, in the link table alone. The capture is attached to the session
    record before it is judged, as ``trees.attached_capture`` says, and the
    commit is recorded the instant it returns, or on an exception when the
    witness says it landed. ``removed`` is in the counts.
    """
    from cratekit.write import row_baseline

    # BEFORE ANY WRITE: a baseline this write could not record into refuses now,
    # never after the commit (U1026).
    row_baseline.assert_readable(cfg)
    with session.assert_gates(
        cfg,
        workflow=workflow,
        analysis_roots=analysis_store.watch_roots(cfg),
        keep=session.Keep.RECORD,
    ) as gates, rb_writer.commit_witness(db) as witness:
        # The record is what makes the capture an undo (R-375).
        record, _capture = trees.attached_capture(gates, cfg, db)
        held = _carried(db)
        counts = {"written": 0, "already": 0, "removed": 0}
        try:
            counts = {**apply_mytags(cfg, db, plan), "removed": remove_mytags(db, plan)}
            rb_writer.commit_guarded(db, untags=UNTAGS if counts["removed"] else ())
        except BaseException:
            _rollback_quietly(db)
            # An exception is not proof nothing landed; the witness answers.
            if witness.landed:
                _record_mytags_commit(record, counts["written"], cfg, counts["removed"])
            raise
        # Recorded the instant the commit returns.
        _record_mytags_commit(record, counts["written"], cfg, counts["removed"])
        # AFTER THE COMMIT AND THE CAPTURE, so a restore takes it back and this
        # write is never read as a hand change (U1026).
        # ONLY THE ROWS IT CHANGED: a row it wrote nothing on, a hand change
        # in rekordbox among them, keeps its baseline, so stays judged as it was.
        now = _carried(db)
        record_vocals(
            cfg,
            db,
            [one for one in {*held, *now} if held.get(one, ()) != now.get(one, ())],
            now,
        )
    return counts


def _carried(db: Any) -> dict[str, tuple[str, ...]]:
    """Every row's vocal tags, sorted, for the whole library. Imported here so the
    doctor's help, which loads this module, loads nothing more."""
    from cratekit.write import row_baseline, vox_tag

    return {
        key: row_baseline.vocals(value)
        for key, value in (vox_tag.vocal_carriers(db) or {}).items()
    }


def record_vocals(
    cfg: config.Config, db: Any, content_ids: Any, carried: Mapping[str, Any] | None = None
) -> None:
    """Record each named row's vocal tags as the database now holds them (or as
    ``carried`` says, read after the commit), as the baseline a hand change is told
    by (U1026). After a commit, by every writer of the tags."""
    from cratekit.write import row_baseline

    now = _carried(db) if carried is None else carried
    row_baseline.record(
        cfg, db, row_baseline.VOCALS, {str(one): now.get(str(one), ()) for one in content_ids}
    )


def build_mytags_vocals(parser, entry) -> None:
    del entry
    parser.add_argument(
        "--apply",
        action="store_true",
        default=False,
        help="write the planned My Tags (default: plan only, nothing is written)",
    )
    parser.set_defaults(_handler=mytags_vocals)


def _facts(plan: Mapping[str, Any]) -> dict[str, Any]:
    """What the gate puts beside the plan's digest and items: the counts a person approves.

    ``values`` is how many associations each vocal value would add at most, so
    the size of the write is read before it is approved (U1030).
    """
    values: Counter[str] = Counter(
        name for item in plan["items"] for name in item["values"]
    )
    totals = plan["totals"]
    return {
        "rows": totals["count"],
        "decided": totals["decided"],
        "cut": totals["cut"],
        "values": {name: values.get(name, 0) for name in (VALUE_VOX, VALUE_MALE, VALUE_FEMALE)},
        # The rows the walk could not resolve to a file are counted at the gate too, as
        # ``analyze adopt`` shows its unread rows; a file whose tags read as nothing
        # is in no count (the tag readers fold a failed read into None).
        "collection": {key: totals[key] for key in ("active", "unresolved", "unmapped")},
    }


def _moved(approved: Mapping[str, Any], again: Mapping[str, Any]) -> list[str]:
    """The content ids whose item differs between two plans, sorted."""
    was = {str(item["content_id"]): item for item in approved["items"]}
    now = {str(item["content_id"]): item for item in again["items"]}
    return sorted(cid for cid in set(was) | set(now) if was.get(cid) != now.get(cid))


def assert_plan_unchanged(approved: Mapping[str, Any], again: Mapping[str, Any]) -> None:
    """Refuse, writing nothing, when the plan taken again on the write handle is not
    the plan the gate showed: a vocal reading, a hand answer or the cut moved between.

    Both digests are named, so a session reading the refusal can tell the plan it
    approved from the one the library holds now (U1030).
    """
    if again["digest"] == approved["digest"]:
        return
    moved = _moved(approved, again)
    raise refuse(
        "decision-stale",
        f"the vocal My Tag plan is {again['digest']} now, not the {approved['digest']} "
        f"the gate showed, so nothing was written; "
        + (f"{len(moved)} row(s) moved: {', '.join(moved[:5])}" if moved else "the cut moved"),
        steps=("run the verb again and approve the plan as it is now",),
        origin=_ORIGIN,
        detail={"approved": approved["digest"], "now": again["digest"], "moved": moved},
    )


def _planned(cfg: config.Config, db: Any, hand: Any) -> tuple[dict[str, Any], Cause | None]:
    """The plan off ``db``, and the cause a majority unmapped refuses with, or None.

    One walk, kept beside the plan so the refusal names its prefixes. A majority
    unmapped plans no items (R-372), so no tag is read.
    """
    answers = hand(cfg, db) if hand is not None else {}
    survey = _survey(cfg, db)
    if survey.totals.majority_unmapped:
        empty = _plan_from(cfg, _Survey(survey.totals, ()), answers)
        return empty, majority_unmapped_cause(cfg, survey.totals)
    return _plan_from(cfg, survey, answers), None


def mytags_vocals(ctx, *, hand: Any = None) -> Envelope:
    """Plan, and with ``--apply`` add, the vocal My Tags.

    ``hand`` reads each row's standing vocals answer for a configuration and
    this handle (U999); the modules layer passes it, since this layer may not
    read the answers store.

    U1030, THE ORDER IS ``analyze adopt``'S: with ``--apply``, the backup
    acknowledgment first (R-733); the plan on a handle closed before the gate; a
    plan that names no value writes nothing and asks nothing; ``--apply`` stops at
    :data:`CONFIRM_GATE`, explicit, so it takes no inline answer and is answered
    by a separate recorded decision, its digest the plan's; ``abort`` writes nothing;
    ``apply`` opens the database to write, takes the plan again on that handle
    and refuses ``decision-stale`` if its digest moved, before the session gates.
    """
    cfg = load_config(_ORIGIN)
    writing = bool(getattr(ctx.args, "apply", False))
    spec = confirm_gate(ctx.entry, CONFIRM_GATE, origin=_ORIGIN) if writing else None
    if writing:
        # BEFORE THE PLAN IS BUILT AND BEFORE THE GATE, so a lapsed acknowledgment is
        # met before an approval is asked (R-733); the session gates' other checks
        # are still met after it.
        session.assert_backup_acknowledged(cfg)
    # Opened as the write will be, so a running rekordbox refuses before the gate.
    db = _open(cfg, writing=writing)
    try:
        plan, refused = _planned(cfg, db, hand)
    finally:
        rb_writer.close_db(db)
    # A majority unmapped refuses plan and apply alike, before the gate (R-372).
    if refused is not None:
        return _refused_plan(ctx, plan, refused)
    # A plan whose items name no value (a hand No alone) writes nothing, so no gate.
    if spec is None or not any(item["values"] for item in plan["items"]):
        return ctx.envelope(data=plan, outcome=Outcome.OK)
    if ctx.gate.require(spec, plan=plan, context=_facts(plan)) != "apply":
        return ctx.envelope(data=plan, outcome=Outcome.NO_OP)
    db = _open(cfg, writing=True)
    try:
        again, _refused = _planned(cfg, db, hand)
        assert_plan_unchanged(plan, again)
        counts = commit_vocal_tags(cfg, db, again, workflow=WORKFLOW)
    finally:
        rb_writer.close_db(db)
    again["totals"]["written"] = counts["written"]
    again["totals"]["already"] = counts["already"]
    return ctx.envelope(data=again, outcome=Outcome.OK)
