"""``intake.shelve``: an imported batch is filed into the processed tree behind one gate (U154).

The order is the landing's, ``land_cli.ask_then_write``: opened to write before
the plan, so a running rekordbox refuses first; no inline answer (R34).
``--report`` plans on a read only copy and writes nothing. ``--as`` names ONE
batch's subject, since one subject for many would be a guess.

ON THE REHEARSAL RULE, ALWAYS REHEARSED (U1194): every batch renames a folder
and rewrites its rows' paths, so each is a change, and an apply no equal
rehearsal covers is refused for every actor. ``--rehearse`` writes THE ROW HALF
ALONE on a copy of the database, since the copy's config keeps the library's own
root and a rename there would move the real folder; the music folder, the
processed tree and each batch folder are listed before and after, and the
answer says the folder half was not rehearsed.

Layer: modules. The builder's parameters are unannotated so this file does not
import the CLI registry (KTD23).
"""

from __future__ import annotations

import dataclasses
import os
import shlex
from pathlib import Path
from typing import Any

from cratekit.cli.output import Envelope, approving_actor, digest_of
from cratekit.core import analysis_store, config, rb_writer, session
from cratekit.core.cause import Outcome, Remedy, refuse
from cratekit.intake import (
    batch_name,
    land_cli,
    landing,
    rehearsal_rule,
    rehearsal_verbs,
    shelve,
)
from cratekit.intake import cli as intake_cli

#: The gate the verb asks. Looked up by name, as the landing's are.
SHELVE_GATE = "intake.shelve.native"

#: The verb on the rehearsal rule, as its records and refusals name it (U1194).
VERB = rehearsal_verbs.Verb(name="intake shelve", rehearse="crate intake shelve --rehearse")

#: The row half written on a copy and recorded.
REHEARSED = "shelve-rehearsed"

#: What the answer says of the half no rehearsal makes.
FOLDERS_NOT_REHEARSED = (
    "the folder half was not rehearsed: a rehearsal renames and makes no folder, since "
    "its copy names the library's own files"
)

#: What an item on the plan is marked, and what it becomes on the report.
SHELVE = "shelve"
SHELVED = "shelved"
SKIPPED = "skipped"

#: The warning a plan carries for each batch it left where it was.
BATCH_SKIPPED = "batch-skipped"
#: What a named batch a native landing already filed is marked (U164), and
#: the warning a plan carries for it beside batches that are shelved.
ALREADY_FILED = "already-filed"
BATCH_ALREADY_FILED = "batch-already-filed"

_ORIGIN = ("intake.shelve_cli",)


def build_shelve(parser, entry) -> None:
    parser.add_argument(
        "batch",
        nargs="*",
        metavar="BATCH",
        help="the name of a batch folder directly under the music folder; repeat for more",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="every batch folder under the music folder that can be shelved",
    )
    parser.add_argument(
        "--as",
        dest="subject",
        default=None,
        metavar="SUBJECT",
        help="the words after the date in the filed folder's name, for one batch",
    )
    shown = parser.add_mutually_exclusive_group()
    shown.add_argument(
        "--report",
        action="store_true",
        help="show the plan against a read only copy and write nothing; no question is asked",
    )
    shown.add_argument(
        "--rehearse",
        action="store_true",
        help=(
            "rehearse the shelve instead of asking to apply it: write each row's new path "
            "on a copy of the database in a scratch area of this run's own, check the copy, "
            "record the plan's digest and remove the area; no folder is renamed or made and "
            "nothing in the library is written"
        ),
    )
    parser.set_defaults(_handler=intake_shelve)


def _payload(planned: shelve.ShelfPlan) -> dict:
    """The plan as the gate shows it: every batch, where it goes, every row it moves."""
    items: list[dict[str, Any]] = [
        {
            "action": SHELVE,
            "batch": one.batch,
            "from": str(one.source),
            "to": str(one.target),
            "filed_on": one.filed_on.isoformat(),
            "subject": one.subject,
            "rows": [
                {
                    "content_id": row.content_id,
                    "file": row.file_name,
                    "from": row.recorded,
                    "to": row.folder_path,
                }
                for row in one.rows
            ],
        }
        for one in planned.batches
    ]
    items.extend({"action": SKIPPED, "batch": one.batch, "why": one.why} for one in planned.skipped)
    return {
        "digest": planned.digest,
        "items": items,
        "totals": {
            "count": len(planned.batches) + len(planned.skipped),
            "batches": len(planned.batches),
            "rows": planned.rows(),
            "skipped": len(planned.skipped),
        },
        "chunk": None,
    }


def command(args: Any) -> str:
    """The command that rehearses this run's shelve, naming its batches and its flags."""
    words = ["crate", "intake", "shelve", *args.batch]
    if args.all:
        words.append("--all")
    if args.subject is not None:
        words += ["--as", args.subject]
    return shlex.join([*words, "--rehearse"])


def classify(planned: shelve.ShelfPlan) -> rehearsal_rule.Classified:
    """Every batch folder renamed and every row's path rewritten a change; nothing is an add."""
    changed = [f"rename the folder {one.source} {one.target}" for one in planned.batches]
    changed += [
        f"point the row {row.content_id} for {row.file_name} at {row.folder_path}"
        for one in planned.batches
        for row in one.rows
    ]
    return rehearsal_rule.Classified(adds=0, changes=len(changed), changed=tuple(changed))


def _judged(cfg: config.Config, planned: shelve.ShelfPlan) -> tuple[Any, dict[str, Any]]:
    """The rule's requirement over ``planned`` and its verdict on the rehearsals kept."""
    needed = rehearsal_verbs.requirement(VERB, classify(planned), cfg)
    return needed, rehearsal_verbs.verdict(VERB, planned.digest, needed)


def _folders(cfg: config.Config, planned: shelve.ShelfPlan) -> list[Path]:
    """Every folder a shelve of ``planned`` could change, those there to be listed."""
    asked = [
        Path(cfg.library.root) / cfg.library.music_dir,
        shelve.processed_root(cfg),
        *(one.source for one in planned.batches),
        *(one.target.parent for one in planned.batches),
    ]
    return [folder for folder in dict.fromkeys(asked) if folder.is_dir()]


def _rehearse(ctx, cfg: config.Config, planned: shelve.ShelfPlan, warnings: list) -> Envelope:
    """``--rehearse``: the row half written on a copy and recorded; no folder is touched."""

    def write(area_cfg: config.Config, db: Any) -> dict[str, Any]:
        done = shelve.apply(
            area_cfg, db, planned, analysis_roots=analysis_store.watch_roots(area_cfg), files=False
        )
        return {
            "rows pointed at their new folder": len(done.rows),
            "folders renamed": 0,
            "not rehearsed": FOLDERS_NOT_REHEARSED,
        }

    data = _payload(planned)
    facts = rehearsal_verbs.rehearse(
        cfg, ctx.run.run_id, VERB, digest=planned.digest,
        plan=[str(item) for item in data["items"]],
        needed=rehearsal_verbs.requirement(VERB, classify(planned), cfg), write=write,
        folders=_folders(cfg, planned), witness_state=True,
    )
    said = (
        f"the shelve was rehearsed on a copy: {len(planned.batches)} batch(es), "
        f"{facts['rows pointed at their new folder']} row(s) pointed at their new folder, "
        f"read back and the copy checked; {FOLDERS_NOT_REHEARSED}; nothing in the library "
        f"was written, so run the same shelve without --rehearse to apply it"
    )
    return ctx.envelope(
        data={**data, "totals": {**data["totals"], "rehearsal": facts}},
        warnings=[*warnings, {"code": REHEARSED, "message": said}],
    )


def _shown(planned: shelve.ShelfPlan) -> dict[str, Any]:
    return {
        "batches": len(planned.batches),
        "rows": planned.rows(),
        "skipped": len(planned.skipped),
        "to": [str(one.target) for one in planned.batches],
    }


def _reported(payload: dict, shelved: shelve.Shelved) -> dict:
    """The plan, each moved item marked with what the commit did and read back."""
    read = {row.content_id: row for row in shelved.rows}

    def done(row: dict) -> dict:
        back = read[row["content_id"]]
        return {**row, "to": back.folder_path, **back.kept}

    items = [
        item
        if item["action"] != SHELVE
        else {**item, "action": SHELVED, "rows": [done(row) for row in item["rows"]]}
        for item in payload["items"]
    ]
    return {
        **payload,
        "items": items,
        "totals": {
            **payload["totals"],
            "shelved": len(shelved.batches),
            "session": shelved.session_id,
        },
    }


def _skipped(batch: str, why: str) -> dict[str, str]:
    return {"code": BATCH_SKIPPED, "message": f"{batch!r} was left where it is: {why}"}


def _assert_nothing_to_ask(planned: shelve.ShelfPlan) -> None:
    """Refuse a plan of nothing before a gate is asked over it."""
    if planned.batches:
        return
    raise refuse(
        "intake-list-unusable",
        "no batch under the music folder can be shelved, so nothing was moved: "
        + "; ".join(f"{one.batch!r}: {one.why}" for one in planned.skipped),
        origin=_ORIGIN,
        detail={"skipped": [[one.batch, one.why] for one in planned.skipped]},
    )


def _already_filed(cfg, names: list[str]) -> dict[str, str]:
    """Each named batch a native landing filed and the music folder holds no folder of, by its folder."""
    if not names:
        return {}
    folders = batch_name.filed_folders(cfg)
    return {
        name: folders[name]
        for name in dict.fromkeys(names)
        if name in folders and not os.path.lexists(landing.target_dir(cfg, name))
    }


def _misused(message: str, **detail: Any):
    """A command line that names no shelve, refused before anything is read."""
    return refuse(
        "intake-list-unusable",
        message,
        remedy=Remedy.FIX_COMMAND_LINE,
        origin=_ORIGIN,
        detail=detail,
    )


def intake_shelve(ctx) -> Envelope:
    cfg = intake_cli._load()
    names: list[str] = list(ctx.args.batch)
    everything: bool = bool(ctx.args.all)
    subject: str | None = ctx.args.subject
    if everything and names:
        raise _misused(
            "--all shelves every batch under the music folder, so a batch is not also "
            "named; give one or the other",
            batches=names,
        )
    if not everything and not names:
        raise _misused("name a batch folder under the music folder, or give --all")
    if subject is not None and (everything or len(names) != 1):
        raise _misused(
            "--as names one batch's subject, so it goes with exactly one batch and not with --all",
            batches=names,
            subject=subject,
        )
    if subject is not None and not subject.strip():
        raise _misused(
            "--as was given no words; a subject is the words after the date in the "
            "filed folder's name"
        )
    if subject is not None and not landing.plain_name(subject.strip()):
        raise _misused(
            f"--as {subject!r} is not one plain folder name; a slash or a path part "
            f"would file the batch somewhere other than its year folder",
            subject=subject,
        )

    # A BATCH LANDED STRAIGHT INTO THE PROCESSED TREE HAS NOTHING TO SHELVE
    # (U164), which is said, never refused as a missing folder.
    filed = _already_filed(cfg, names)
    names = [name for name in names if name not in filed]
    filed_warnings = [
        {
            "code": BATCH_ALREADY_FILED,
            "message": f"{name!r} was landed straight into {folder}, so there is nothing to shelve",
        }
        for name, folder in filed.items()
    ]
    if filed and not names:
        return ctx.envelope(
            data={
                "digest": digest_of({"kind": "shelve", "already_filed": sorted(filed.items())}),
                "items": [
                    {"action": ALREADY_FILED, "batch": name, "folder": folder}
                    for name, folder in filed.items()
                ],
                "totals": {"count": len(filed), "batches": 0, "rows": 0, "already filed": len(filed)},
                "chunk": None,
            },
            outcome=Outcome.NO_OP,
            warnings=filed_warnings,
        )

    def make_plan(db) -> shelve.ShelfPlan:
        return shelve.plan(cfg, db, names, subject=subject, everything=everything)

    if ctx.args.report:
        with rb_writer.read_only_copy(rb_writer.live_db_path(cfg), cfg=cfg) as db:
            planned = make_plan(db)
        return ctx.envelope(
            data=_payload(planned),
            outcome=Outcome.OK,
            warnings=[*filed_warnings, *(_skipped(one.batch, one.why) for one in planned.skipped)],
        )

    def plan_then_check(db) -> shelve.ShelfPlan:
        planned = make_plan(db)
        _assert_nothing_to_ask(planned)
        return planned

    if ctx.args.rehearse:
        # BEFORE THE PLAN IS BUILT (R-733), as the apply asks it before its gate.
        session.assert_backup_acknowledged(cfg)
        with rb_writer.read_only_copy(rb_writer.live_db_path(cfg), cfg=cfg) as db:
            planned = plan_then_check(db)
        skips = [_skipped(one.batch, one.why) for one in planned.skipped]
        return _rehearse(ctx, cfg, planned, [*filed_warnings, *skips])

    spec = land_cli.gate_named(ctx.entry, SHELVE_GATE)

    def write(db, planned: shelve.ShelfPlan) -> shelve.Shelved:
        needed, found = _judged(cfg, planned)
        # ANY ANSWER ONLY OVER AN EQUAL REHEARSAL, before a folder or a row moves (U1194).
        rehearsal_verbs.assert_may_apply(
            dataclasses.replace(VERB, rehearse=command(ctx.args)), spec.name, found, needed,
            actor=approving_actor(ctx, spec),
        )
        done = shelve.apply(cfg, db, planned, analysis_roots=analysis_store.watch_roots(cfg))
        rehearsal_verbs.prove(VERB, ctx.run.run_id, found, needed)
        return done

    payload, shelved = land_cli.ask_then_write(
        ctx,
        cfg,
        spec,
        plan=plan_then_check,
        payload=_payload,
        shown=lambda planned: {**_shown(planned), **rehearsal_verbs.facts(*_judged(cfg, planned))},
        write=write,
    )
    skips = [
        _skipped(item["batch"], item["why"])
        for item in payload["items"]
        if item["action"] == SKIPPED
    ]
    planned_warnings = [*filed_warnings, *skips]
    if shelved is None:
        return ctx.envelope(data=payload, outcome=Outcome.NO_OP, warnings=planned_warnings)
    return ctx.envelope(data=_reported(payload, shelved), warnings=planned_warnings)
