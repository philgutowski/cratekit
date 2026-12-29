"""The native medium of ``intake land`` (R-746): its gate screen, payload, write order and report.

``land_cli._land_native`` runs these steps in order: the planner, the write in
:func:`ask_then_write`'s order, the account archive, the owned hearts and the
notes a person reads after. ONE WORDING FOR EVERY VERB THAT ADDS A ROW (R-770):
``intake file`` reads the facts and the warnings here, through :mod:`land_cli`,
which answers every name of this module.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any, Callable, Iterable, TypeVar

from cratekit.acquire import match_cli
from cratekit.cli.output import Envelope, approving_actor, digest_of
from cratekit.core import analysis_store, config, jobs, rb_writer, session
from cratekit.core.cause import CratekitError, Outcome, Remedy, refuse
from cratekit.intake import (
    account_playlists,
    batch_name,
    drift,
    filing,
    inbox_join,
    inbox_order,
    ingest,
    label_filing,
    landing,
    native,
    rehearsal_rule,
    rehearsal_verbs,
    rotate,
    set_playlist,
    shelve,
)

_ORIGIN = ("intake.land_cli",)

#: What the apply marks each planned file.
LANDED = "landed"
REFUSED = "refused"

#: The one item a native landing appends for the batch playlist it wrote.
PLAYLIST = "playlist"

#: The item a native landing appends for each custom playlist twin it wrote (U149).
TWIN = "twin"

#: A planned twin the landing could not make, named with why (U149).
TWINS_LEFT = "custom-playlist-twins-left"

#: The account's folders could not be read, so no twin's home was looked for (U1133).
TWINS_HOMES_UNREAD = "custom-playlist-twins-homes-unread"

#: A folder ``outbound.twin_homes`` names is not on the account (U1204).
TWINS_FOLDER_ABSENT = "custom-playlist-twins-folder-absent"

#: The item a native write appends for each favourites playlist it placed hearts in (U120).
FAVORITES = "favorites"

#: The notes a native landing carries about its hearts (U120).
FAVORITES_PLACED = "favorites-placed"
FAVORITES_SKIPPED = "favorites-placement-skipped"

#: A heart's row a person coloured otherwise, left and named (U153).
FAVORITES_COLOUR_HELD = "favorites-colour-held"

#: The rows are in the collection and rekordbox has not analysed them, which
#: it does on request and not on sight.
AWAITING_ANALYSIS = "rows-await-analysis"

#: The vox My Tag (U127): a landing that wrote no tag at all, or a tag that
#: does not read back.
VOX_NOT_WRITTEN = "vox-not-written"

#: Where a row landed with no vocal level gets one (U974), said once on the gate
#: screen and once on the applied envelope, never as a warning: a sync pass runs
#: no vocal model, so every batch lands so.
VOCAL_LEVELS_LATER = native.VOCAL_LEVELS_LATER
#: The applied envelope's total that says it.
VOCAL_LEVELS_TOTAL = "vocal levels"

#: A variable row with no dyn My Tag after the commit (U157), named so the
#: person still runs it with Dynamic.
DYN_NOT_WRITTEN = "dyn-not-written"

#: Why a set landing's account archive did not finish after the rows wrote (U129).
LAND_ARCHIVE_FAILED = "intake-land-archive-failed"

#: U1217. An account playlist whose INBOX playlist a person deleted gained tracks.
INBOX_DELETED = "intake-inbox-playlist-deleted"
#: U1239. An account playlist that lives in a working folder gained tracks and got
#: no INBOX playlist, and one got one since where it lives could not be read.
INBOX_WORKING = "intake-playlist-in-a-working-folder"
INBOX_UNHOMED = "intake-working-folder-not-found"

#: What a native write's answer is pinned to outside its digest (U161): the
#: database file the handle opened.
DATABASE_PIN = "database"


#: A live landing's verdict on its newest rehearsal (U964): its digest equals
#: the plan's, they differ only where a scratch path was mapped back, they
#: differ in what is written, or no rehearsal was kept.
VERDICT_EQUAL = "equal"
VERDICT_PATHS = "differs-in-paths"
VERDICT_WRITES = "differs-in-writes"
VERDICT_NONE = "none"

#: The verdict of a plan no kept rehearsal covers and none was required for (U1092).
VERDICT_SKIPPED = rehearsal_rule.VERDICT_SKIPPED

#: The verdicts an answer recorded as the app may apply over (U964), and
#: ``skipped`` (U1092), which the rehearsal rule alone gives.
APP_MAY_APPLY: frozenset[str] = frozenset({VERDICT_EQUAL, VERDICT_PATHS, VERDICT_SKIPPED})

#: The verdicts any answer may apply over when the rule requires a rehearsal (U1092).
REHEARSED: frozenset[str] = frozenset({VERDICT_EQUAL, VERDICT_PATHS})


def no_rehearsal(plan_digest: str) -> dict[str, Any]:
    """The verdict of a plan no kept rehearsal covers."""
    return {
        "verdict": VERDICT_NONE, "rehearsal_run": None, "rehearsal_digest": None,
        "plan_digest": plan_digest, "at": None, "lines": [], "fields": [], "more_lines": 0,
    }


def skipped_rehearsal(plan_digest: str, requirement: rehearsal_rule.Requirement) -> dict[str, Any]:
    """The verdict of a plan that went straight to its gate, its reason beside it (U1092)."""
    return {
        **no_rehearsal(plan_digest), "verdict": VERDICT_SKIPPED, "reason": requirement.sentence(),
    }


#: The refusal an answer, by any actor, meets when the rehearsal rule requires
#: a rehearsal and none equals the plan or differs from it in a path alone (U1092).
REHEARSAL_REQUIRED = "rehearsal-required"


def refuse_unrehearsed(
    gate: str, verdict: dict[str, Any], requirement: rehearsal_rule.Requirement, *, actor: str
) -> CratekitError:
    """The refusal of an apply the rule requires a rehearsal for, naming every reason."""
    if verdict["verdict"] == VERDICT_NONE:
        found = "no rehearsal of this plan was kept"
    else:
        found = (
            f"the rehearsal under run {verdict.get('rehearsal_run')} differs from this plan "
            f"in what is written, in {', '.join(verdict.get('fields') or ()) or 'its digest alone'}"
        )
    return refuse(
        REHEARSAL_REQUIRED,
        f"{requirement.sentence()}; {found}, so nothing was moved or written; rehearse "
        f"the landing with --rehearse, then plan and answer it again",
        remedy=Remedy.ANSWER_DECISION,
        origin=_ORIGIN,
        detail={
            "gate": gate, "actor": actor, "rehearsal_verdict": verdict,
            "rehearsal_requirement": requirement.facts(),
        },
    )


#: The refusal an answer recorded as the menu bar app meets when the landing's
#: rehearsal neither equals its plan nor differs from it in a path alone (U964).
REHEARSAL_VERDICT_REFUSED = "rehearsal-verdict-refused"


def refuse_app_apply(gate: str, verdict: dict[str, Any], why: str, *, actor: str) -> CratekitError:
    """The refusal of the app's answer over ``verdict``, saying a person at a terminal decides.

    ``why`` says, in words, what the verdict means for this plan; ``actor`` is
    the answer's recorded actor.
    """
    return refuse(
        REHEARSAL_VERDICT_REFUSED,
        f"the answer to {gate} was recorded by {_recorder(actor)}, which applies a landing only "
        f"when its rehearsal equals the plan or differs from it in a path alone; "
        f"{why}, so nothing was moved or written; a person at a terminal reads the "
        f"plan and decides with crate run decide",
        remedy=Remedy.ANSWER_DECISION,
        origin=_ORIGIN,
        detail={"gate": gate, "actor": actor, "rehearsal_verdict": verdict},
    )


#: What a paired phone's id begins with (U1010), spelled here as ``unland_cli`` spells it.
_PHONE_PREFIX = "phone-"


def _recorder(actor: str) -> str:
    """Who recorded an answer the app's rule judged, in words: the app, or a paired phone (U1187)."""
    return f"the paired phone {actor}, under the app's rule" if actor.startswith(_PHONE_PREFIX) else "the app"


def _note(code: str, message: str) -> dict[str, str]:
    """One warning a person reads, by its code."""
    return {"code": code, "message": message}


def _plan(identity: dict[str, Any], items: list, count: int) -> dict[str, Any]:
    """A plan payload, closed at the four keys of ``plan/1``."""
    return {"digest": digest_of(identity), "items": items, "totals": {"count": count}, "chunk": None}


def split_facts(
    entries: list[tuple[str, str, int, int]], rest: int, *, left: int = 0, homed: int = 0,
    joined: Mapping[int, str] | None = None,
) -> dict[str, Any]:
    """The account playlists on a gate screen, each by the name it lands as (U113).

    ``entries`` are (name, account name, tracks, already owned); ``rest`` is
    what the batch playlist keeps, ``left`` the rows no INBOX playlist holds,
    and ``homed`` the unclaimed rows the batch leaves to their own home
    (U1121), which only the native medium places. ONE WORDING FOR BOTH MEDIA.
    ``joined`` words the entries, by place, that join the INBOX playlist they
    have (U1217), which only the native medium does.
    """
    said = joined or {}
    facts: dict[str, Any] = {
        "account playlists": [
            f"{name} ("
            + (
                said[at]
                if at in said
                else f"{count} file(s)" + (f", {owned} already in the library" if owned else "")
            )
            + ")"
            + (f", the account's {account}" if account and name != account else "")
            for at, (name, account, count, owned) in enumerate(entries)
        ],
        "batch playlist holds": (
            f"{rest} file(s) no account playlist claimed"
            if rest
            else "nothing, so it is not written"
        )
        + (f"; {homed} more go only to their own home" if homed else ""),
    }
    if left:
        facts["account playlist tracks left out"] = (
            f"{left} no INBOX playlist will hold, each named with why after the landing"
        )
    return facts


def deleted_facts(rows: native.NativePlan) -> dict[str, Any]:
    """Each account playlist whose INBOX playlist a person deleted, and what it gained (U1217)."""
    said = [
        f"{one.account_name} (none is made again; {_gained(one, one.targets)})"
        for one in rows.playlists if one.deleted
    ]
    return {"INBOX playlists you deleted": said} if said else {}


def working_facts(rows: native.NativePlan) -> dict[str, Any]:
    """Each account playlist that lives in a working folder, where, and what it gained (U1239)."""
    said = [
        f"{one.account_name} (lives in {one.working}; {_gained(one, one.targets)})"
        for one in rows.playlists if one.working
    ]
    return {"kept out of INBOX": said} if said else {}


def outside_notes(plan: native.NativePlan, landed: Iterable[Path]) -> list[dict[str, str]]:
    """What is said of each account playlist INBOX does not hold as a first landing would, on the
    gate's screen, the only warnings the sync's report lifts (U181), and after the landing."""
    landed = list(landed)
    return [*deleted_note(plan, landed), *working_note(plan, landed), *unhomed_note(plan)]


def _titles(one: native.PlaylistPlan, landed: Iterable[Path]) -> list[str]:
    """Each file of ``landed`` this account playlist lists, by title."""
    kept = {str(target) for target in landed}
    return [
        f"{each.member.artist} - {each.member.title}" if each.member is not None else each.identity()
        for each in one.members if each.target is not None and str(each.target) in kept
    ]


def _gained(one: native.PlaylistPlan, landed: Iterable[Path]) -> str:
    """What an account playlist with no INBOX playlist gained."""
    titles = _titles(one, landed)
    return f"{len(titles)} new track(s)" + (f": {'; '.join(titles)}" if titles else "")


def deleted_note(plan: native.NativePlan, landed: Iterable[Path]) -> list[dict[str, str]]:
    """One warning for each account playlist whose INBOX playlist a person deleted
    and which gained a track (U1217), on the gate's screen and after the landing."""
    return [
        _note(
            INBOX_DELETED,
            f"the INBOX playlist of the account's {one.account_name} was deleted by hand, so none "
            f"is made again: its {_gained(one, landed)} join the collection and INBOX / "
            f"{native.ANALYZE}, and no INBOX playlist",
        )
        for one in plan.playlists if one.deleted and _titles(one, landed)
    ]


def working_note(plan: native.NativePlan, landed: Iterable[Path]) -> list[dict[str, str]]:
    """One warning for each account playlist in a working folder that gained a track (U1239)."""
    made = {one.account_id for one in plan.twins if not one.why}
    return [
        _note(
            INBOX_WORKING,
            f"the account's {one.account_name} lives in rekordbox at {one.working}, so it gets no "
            f"INBOX playlist: its {_gained(one, landed)} join the collection and INBOX / "
            f"{native.ANALYZE}, and "
            + (
                "that playlist, which this landing makes"
                if one.account in made
                else "the next crate sync pair adds them to that playlist"
            ),
        )
        for one in plan.playlists if one.working and _titles(one, landed)
    ]


def unhomed_note(plan: native.NativePlan) -> list[dict[str, str]]:
    """Why an INBOX playlist is made or joined though the account playlist may live elsewhere (U1239)."""
    return [
        _note(
            INBOX_UNHOMED,
            f"the account's {one.account_name} keeps an INBOX playlist, {one.name}, since "
            f"{one.unhomed}",
        )
        for one in plan.playlists if one.unhomed and one.in_inbox
    ]


def _folder(rows: native.NativePlan) -> Path:
    """The folder a native landing's plan chose for its files (U164)."""
    if rows.folder is None:
        raise refuse(
            "internal-error",
            "a native landing's plan carries no folder to land in, so nothing was moved",
            remedy=Remedy.REPORT_DEFECT,
            origin=_ORIGIN,
        )
    return rows.folder


def _native_identity(
    planned: landing.Plan, rows: native.NativePlan, *, target: Path
) -> dict[str, Any]:
    """What the native gate digests: the folder, batch, target, files and rows."""
    return {
        "kind": "land-native",
        "folder": str(planned.folder),
        "batch": planned.batch,
        "target": str(target),
        "files": planned.digest,
        "collection": rows.digest,
    }


def _native_payload(planned: landing.Plan, rows: native.NativePlan, *, target: Path) -> dict:
    """The plan as the approval gate shows it: one item per file, with every column of its row.

    The digest covers the files, folder, batch and collection plan together,
    so an answer for one is stale for another. The database's path is not in
    it but on the screen and pinned (U161).
    """
    by_target = {str(row.target): row for row in rows.rows}
    hearts = (
        {str(one.target): one.month for one in rows.favorites.items}
        if rows.favorites is not None
        else {}
    )
    filed = label_filing.label_of(rows.labels) if rows.labels is not None else {}
    # U165: where adoption files each new row after the commit, by target.
    sorted_into = {str(one.target): one for one in rows.filing or ()}
    items = []
    for item in planned.items:
        row = by_target[str(target / item.name)]
        entry: dict[str, Any] = {
            "action": row.action, "from": str(item), "to": str(row.target), "row": row.columns()
        }
        if row.content_id is not None:
            entry["content_id"] = row.content_id
        if row.why:
            entry["why"] = row.why
        if str(row.target) in hearts:
            entry["heart"] = hearts[str(row.target)] or "month left to the backfill"
        if rows.labels is not None:
            # U156: the label playlist each file is filed in, or none.
            entry["label"] = filed.get(str(row.target), "none")
        if row.action == native.ADD and rows.vox_cut is not None and not rows.vox_blocked:
            # U127: the score each added row was read at and whether it is tagged.
            entry.update(voxlevel=row.voxlevel, vox=row.vox)
        if row.action == native.ADD and row.drift_verdict not in ("", drift.UNSCORED):
            # U157: the drift reading, its verdict and dyn tag; a file with no
            # reading is the fact line's to count.
            entry.update(drift=row.drift, drift_verdict=row.drift_verdict, dyn=row.dyn)
        if str(row.target) in sorted_into:
            entry["files into"] = sorted_into[str(row.target)].shown()
        items.append(entry)
    if rows.favorites is not None and rows.favorites.skipped:
        # THE SKIP IS AN ITEM OF THE PLAN, since ``plan/1``'s keys are closed.
        skipped = rows.favorites
        items.append(
            {"action": FAVORITES, "playlist": skipped.source_name, "skipped": skipped.skipped}
        )
    return _plan(_native_identity(planned, rows, target=target), items, len(planned.items))


def favorites_facts(plan: native.FavoritesPlan) -> dict[str, Any]:
    """The hearts on a gate screen, one line per fact (U120)."""
    if plan.skipped:
        return {"hearts": f"none placed, {plan.skipped}"}
    where = f"{plan.source_name!r} under {plan.folder_name!r}" if plan.folder_name else repr(plan.source_name)

    def counted(month: str) -> str:
        files = sum(1 for item in plan.items if item.month == month)
        held = sum(1 for one in plan.owned if one.month == month)
        said = f"{files} file(s)" + (f", {held} owned" if held else "")
        return f"{month} ({said})" + (", made" if month in plan.creates else "")

    hearts = f"{len(plan.items)} file(s) the account hearts"
    if plan.owned:
        hearts += f" and {len(plan.owned)} owned track(s)"
    facts: dict[str, Any] = {
        "hearts": f"{hearts}, into {where} and their month",
        "month playlists": [counted(month) for month in plan.months],
    }
    if plan.owned:
        # U146: the hearts on tracks the library already held, by title.
        facts["owned hearts"] = [f"{one.title}, {one.month}" for one in plan.owned]
    if plan.unknown:
        facts["month left to the backfill"] = (
            f"{plan.unknown} file(s) whose job froze no date, which join "
            f"{plan.source_name!r} here and take their month from crate favorites backfill"
        )
    # THE COLOUR (U153): landed hearts and uncoloured owned ones take Pink.
    if plan.colour_skipped:
        facts["rows to colour Pink"] = f"none, {plan.colour_skipped}"
    else:
        facts["rows to colour Pink"] = len(plan.items) + len(plan.colour)
    if plan.held:
        facts["colour held"] = [one.said() for one in plan.held]
    return facts


def collection_facts(rows: native.NativePlan) -> dict[str, Any]:
    """What a native plan writes, one line per fact, shared with ``intake file`` (R-770)."""
    stored = (
        f"under the base drive {rows.base_drive}, which rekordbox maps to {rows.current_drive}"
        if rows.base_drive and rows.current_drive and rows.base_drive != rows.current_drive
        else "under the mounted path"
    )
    analyze = f"found (row {rows.analyze_playlist_id})" if rows.analyze_playlist_id else "made"
    facts = {
        "playlist": (
            f"{rows.playlist} under {rows.root_name} (row {rows.root_id})"
            if rows.makes_batch()
            else "none: every row goes to its own home or an account playlist"
        ),
        "reads and writes": str(rows.database),
        "device": f"{rows.device_id} (master {rows.master_db_id})",
        "paths stored": stored,
        # U126: the value every added row is given, and the count behind it.
        "content link": (
            f"{rows.link.value}, carried by {rows.link.carriers} of the library's "
            f"{rows.link.rows} live rows"
            if rows.link is not None
            else "none, since no row is added"
        ),
        "left empty for rekordbox": list(native.LEFT_EMPTY),
        "adds": len(rows.to_add()),
        "already present": len(rows.present()),
        "vox My Tag": vox_fact(rows),
        "dyn My Tag": dyn_fact(rows),
        # U166: the one playlist every added row joins for the rekordbox visit.
        "analyze": (
            f"{rows.root_name} / {native.ANALYZE}, every added row, {analyze}"
            if rows.to_add()
            else "nothing, since no row is added"
        ),
    }
    if rows.inbox_moves:
        # U1248: at most these, since how many playlists the write makes is known only then.
        facts["inbox order"] = "up to " + inbox_order.order_said(
            rows.root_name, rows.inbox_moves, last=rows.old_display, bottom=native.ANALYZE
        )
    if rows.set_job_id:
        facts["inbox playlist"] = rows.playlist
        if rows.batch_playlist_id:
            facts["inbox"] = (
                f"adds to the playlist an earlier landing of this set made "
                f"(row {rows.batch_playlist_id})"
            )
        elif rows.inbox_found_by_name:
            facts["inbox"] = "found live by name, not recorded"
        else:
            facts["inbox"] = "made"
    if rows.inbox_leftovers:
        facts["inbox leftovers"] = (
            "not joined automatically: "
            + ", ".join(repr(name) for name in rows.inbox_leftovers)
        )
    return facts


def vox_fact(rows: native.NativePlan) -> str:
    """The vox My Tag a native plan writes, in one line, for any verb's gate screen (U127)."""
    adding = rows.to_add()
    if not adding:
        return "none, since no row is added"
    if rows.vox_blocked:
        return f"none, {rows.vox_blocked}"
    unscored = len(rows.vox_unscored())
    return (
        f"{len(rows.vox_tagged())} of {len(adding)} added row(s), each whose voxlevel "
        f"is at or above the cut {rows.vox_cut:g}"
        + (f"; {unlevelled(unscored)}" if unscored else "")
    )


def unlevelled(count: int) -> str:
    """The one line a landing says about rows with no vocal level (U974)."""
    return f"{count} file(s) carry no vocal level and get no tag, since {VOCAL_LEVELS_LATER}"


def with_vocal_levels(totals: dict[str, Any], collection: native.NativeLanded) -> dict[str, Any]:
    """The applied totals, saying where the rows landed with no level get one (U974).

    A BLOCKED TAG READS NO LEVEL, so its rows are counted as untagged with the
    block named as the cause, never called unscored.
    """
    if collection.vox_unscored:
        totals[VOCAL_LEVELS_TOTAL] = unlevelled(len(collection.vox_unscored))
    elif collection.vox_blocked and collection.added:
        totals[VOCAL_LEVELS_TOTAL] = (
            f"{len(collection.added)} added row(s) get no vox My Tag at this landing, "
            f"as {VOX_NOT_WRITTEN} says; a level a file does not carry yet comes from "
            f"rekordbox through crate analyze adopt after the visit"
        )
    return totals


def dyn_fact(rows: native.NativePlan) -> str:
    """The dyn My Tag a native plan writes, in one line, for any verb's gate screen (U157)."""
    adding = rows.to_add()
    if not adding:
        return "none, since no row is added"
    variable = len(rows.drift_variable())
    unscored = len(rows.drift_unscored())
    said = (
        f"{len(rows.dyn_tagged())} of {len(adding)} added row(s), each whose drift is at "
        f"or above the cut {rows.drift_cut:g} percent"
    )
    if rows.dyn_blocked:
        said = f"none of the {variable} variable row(s), {rows.dyn_blocked}"
    if unscored:
        said += f"; {unscored} file(s) carry no drift reading and get no tag"
    return said


def playlist_item(collection: native.NativeLanded) -> dict[str, Any]:
    """The one item a native write appends for the batch playlist it wrote."""
    return {
        "action": PLAYLIST, "playlist": collection.playlist, "id": collection.playlist_id,
        "tree": collection.tree_id, "session": collection.session_id,
    }


def _native_shown(rows: native.NativePlan, *, folder: Path, target: Path) -> dict[str, Any]:
    """The facts beside the items on the gate screen, one line per fact."""
    shown = {
        "folder": str(folder),
        "lands in": str(target),
        **collection_facts(rows),
        "left in staging": len(rows.unsupported()),
    }
    if rows.set_playlist is not None:
        shown.update(set_playlist.facts(rows.set_playlist))
    if rows.playlists:
        claimed = {str(t) for one in rows.playlists for t in one.targets}
        rest = rows.batch_targets()
        shows = [one for one in rows.playlists if one.in_inbox]
        settled = [one.settled() for one in shows]
        shown.update({**deleted_facts(rows), **working_facts(rows)})
        noted = outside_notes(rows, [row.target for row in rows.rows])
        if noted:
            shown["warnings"] = noted
        shown.update(
            split_facts(
                [
                    (each.name if each else one.name, one.account_name, len(one.members), one.owned)
                    for one, each in zip(shows, settled, strict=True)
                ],
                len(rest),
                joined={
                    at: one.joined.said(each)
                    for at, (one, each) in enumerate(zip(shows, settled, strict=True))
                    if one.joined is not None and each is not None
                },
                left=sum(len(one.left) for one in rows.playlists) + len(rows.unplanned_left),
                homed=sum(1 for one in dict.fromkeys(rows.homed) if one not in claimed),
            )
        )
    if rows.favorites is not None:
        shown.update(favorites_facts(rows.favorites))
    if rows.labels is not None:
        shown.update(label_filing.facts(rows.labels))
    if rows.twins:
        shown["custom playlist twins"] = twin_facts(rows.twins)
    return shown


def twin_facts(planned) -> str:
    """The landing's custom playlist twins (U149), one line: each made, each left and why.

    Each made names its home (U1133), ``TOOLBOX / Warm Up Grooves``, and a
    year folder twin whose account folder was no home says why.
    """
    said = [one.said() for one in planned if not one.why]
    said.extend(f"{one.account_name} gets none: {one.why}" for one in planned if one.why)
    return "; ".join(said)


def twin_planned(
    fact: str, account_name: str, homes: Mapping[str, str] | None = None
) -> bool:
    """Whether :func:`twin_facts`'s line names ``account_name``'s twin as made (U1139).

    Read back beside the line that writes it: a made twin is ``folder / name``,
    one left is ``account gets none: why``. Anything else reads as not planned,
    and so does a name another account playlist of the line gets none under,
    since the line cannot say which of the two was made. ``homes`` is
    ``outbound.twin_homes``: a twin in a mapped home is ``top / folder / name``
    (U1204), read by its whole folder since a name may hold a slash.
    """
    from cratekit.sync import twins

    name = twins.twin_name(account_name)
    entries = str(fact or "").split("; ")
    if any(twins.twin_name(entry.partition(" gets none: ")[0]) == name for entry in entries):
        return False
    for folder, top in (homes or {}).items():
        inside = f"{top} / {folder} / "
        if f"{inside}{name}" in entries:
            return True
        # NOR IS IT ANOTHER'S whose own name begins as the inner folder's does.
        entries = [entry for entry in entries if not entry.startswith(inside)]
    return any(
        sep and made == name
        for _folder, sep, made in (entry.partition(" / ") for entry in entries)
    )


def _twin_notes(cfg: config.Config, rows, collection: native.NativeLanded) -> list[dict[str, str]]:
    """Pair each twin the commit wrote (U149), and name each planned twin it could not make."""
    from cratekit.sync import twins

    notes = twins.pair_landed(cfg, collection.twins)
    planned = rows.twins if rows is not None else ()
    unread = next((one.unread for one in planned if one.unread), "")
    if unread and collection.twins:
        notes.append(
            _note(
                TWINS_HOMES_UNREAD,
                f"the account's folders could not be read ({unread}), so every twin went to "
                f"its year folder; crate sync twins moves each to its home once they can be",
            )
        )
    absent = next((one.absent for one in planned if one.absent), ())
    if absent:
        notes.append(_note(TWINS_FOLDER_ABSENT, twins.absent_said(absent)))
    left = [one for one in planned if one.why]
    if left:
        notes.append(
            _note(
                TWINS_LEFT,
                f"{len(left)} account playlist(s) got no custom playlist twin: "
                + "; ".join(f"{one.account_name}: {one.why}" for one in left),
            )
        )
    return notes


def _native_reported(payload: dict, landed: landing.LandedNative) -> dict:
    """The plan, each item marked with what the apply actually did to it."""
    collection = landed.collection
    session_id = collection.session_id
    refused = {str(entry.path): entry for entry in landed.refused}
    added = {str(row.target): row for row in collection.added}
    present = {str(row.target): row for row in collection.present}
    items: list[dict[str, Any]] = []
    for item in payload["items"]:
        if item.get("action") == FAVORITES or item.get("area") == "account-archive":
            # Favourites (U120) and the archive (U129) are not file moves.
            items.append(item)
            continue
        entry = refused.get(item["from"])
        if entry is not None:
            items.append(
                {**item, "action": REFUSED, "reason": entry.reason, "why": entry.sentence}
            )
            continue
        row = added.get(item["to"])
        if row is not None:
            columns = {
                **item["row"], "Title": row.title, "FolderPath": row.folder_path,
                rb_writer.FILE_ID_COLUMN: row.file_id,
                rb_writer.CONTENT_LINK_COLUMN: row.content_link,
            }
            items.append(
                {
                    **item, "action": LANDED, "content_id": row.content_id, "row": columns,
                    "left_empty": sorted(row.empty),
                    **({"vox": row.vox} if "vox" in item else {}),
                    **({"dyn": row.dyn} if "dyn" in item else {}),
                }
            )
            continue
        held = present.get(item["to"])
        held_id = held.content_id if held is not None else item.get("content_id")
        items.append({**item, "action": LANDED, "content_id": held_id, "already_present": True})
    totals = {
        "count": payload["totals"]["count"], "landed": len(landed.moved),
        "refused": len(landed.refused), "added": len(collection.added),
        "already present": len(collection.present), "memberships": collection.memberships_added,
    }
    # WHAT ADOPTION READS BACK, not what the writer counted (U127, U157).
    voxed = sum(1 for row in landed.collection.added if row.vox)
    if voxed:
        totals["vox tagged"] = voxed
    dyned = sum(1 for row in collection.added if row.dyn)
    if dyned:
        totals["dyn tagged"] = dyned
    with_vocal_levels(totals, collection)
    if collection.playlist_id:
        items.append(playlist_item(collection))
    items.extend(
        {
            "action": PLAYLIST, "playlist": written.name, "id": written.playlist_id,
            "account": written.account, "count": written.tracks, "tree": collection.tree_id,
            "session": session_id,
            **({"joined": True, "added": len(written.settled.adds)} if written.settled else {}),
        }
        for written in collection.playlists
    )
    items.extend(
        {
            "action": TWIN, "playlist": f"{twin.folder} / {twin.name}", "id": twin.playlist_id,
            "account_id": twin.account_id, "count": twin.tracks, "session": session_id,
        }
        for twin in collection.twins
    )
    placed = collection.favorites
    if placed is not None:
        totals["hearts placed"] = placed.added
        items.append(
            {
                "action": FAVORITES, "playlist": placed.source_name, "id": placed.source_id,
                "count": placed.added_source, "session": session_id,
            }
        )
        items.extend(
            {
                "action": FAVORITES, "playlist": name, "id": row, "count": count,
                "created": name in placed.created, "session": session_id,
            }
            for name, row, count in placed.months
        )
    kept = collection.set_playlist
    if kept is not None:
        if kept.playlist_id:
            items.append(set_playlist_item(kept, session_id=session_id))
        totals["set playlist tracks"] = kept.members
        totals["set playlist left out"] = len(kept.left)
    filed = collection.labels
    if filed is not None:
        items.extend(
            label_filing.item(one, tree=filed.tree_id, session_id=session_id)
            for one in filed.years
        )
        totals["label playlists"] = len(filed.years)
        totals["label memberships"] = filed.added()
        totals["filed under no label"] = len(filed.left)
    return {**payload, "items": items, "totals": totals}


def set_playlist_item(kept: set_playlist.Written, *, session_id: str) -> dict[str, Any]:
    """The one item a write appends for the set's permanent playlist (U121)."""
    return {
        "action": PLAYLIST, "playlist": kept.name, "id": kept.playlist_id,
        "folder": kept.folder_id, "folder_created": kept.folder_created,
        "playlist_created": kept.playlist_created, "count": kept.members, "added": kept.added,
        "left": [one.identity() for one in kept.left], "session": session_id,
    }


def _with_filing(reported: dict, filed: filing.Filed) -> dict:
    """The landed payload with what the filing after it did, in its totals (U165);
    each item already says where it files in its ``files into``."""
    totals = {**reported["totals"], "filing": filed.state}
    if filed.state == filing.FILED:
        totals.update(
            {
                "filed": filed.filed,
                "filing memberships": filed.memberships,
                "placed nowhere": len(filed.nowhere),
            }
        )
    return {**reported, "totals": totals}


def favorites_notes(payload: dict, collection: native.NativeLanded) -> list[dict[str, str]]:
    """What a person reads about the hearts a landing placed, or did not (U120).

    ON THE WARNINGS CHANNEL, since the default renderer prints no json block
    (R-424).
    """
    skipped = next(
        (
            str(item.get("skipped") or "")
            for item in payload.get("items", ())
            if item.get("action") == FAVORITES and item.get("skipped")
        ),
        "",
    )
    if skipped:
        return [
            {
                "code": FAVORITES_SKIPPED,
                "message": (
                    f"the batch landed and no heart was placed: {skipped}; run crate "
                    f"favorites backfill once the playlist exists"
                ),
            }
        ]
    placed = collection.favorites
    if placed is None:
        return []
    return [_note(FAVORITES_PLACED, placed.said()), *_colour_notes(placed)]


def _colour_notes(placed) -> list[dict[str, str]]:
    """The colour's notes (U153): the held rows and the missing Pink row the
    gate screen showed, with files or owned hearts alone."""
    from cratekit.favorites import colour as colour_mod  # noqa: PLC0415 - favorites is toggleable

    notes = []
    if placed.colour_skipped:
        notes.append(
            {
                "code": colour_mod.PINK_COLOUR_MISSING,
                "message": (
                    f"no row is coloured: {placed.colour_skipped}; the hearts are "
                    f"placed all the same, and crate favorites backfill colours them "
                    f"once the library carries Pink again"
                ),
            }
        )
    if placed.held:
        notes.append(
            _note(
                FAVORITES_COLOUR_HELD,
                f"{len(placed.held)} row(s) carry a colour a person chose and keep it: "
                + "; ".join(one.said() for one in placed.held),
            )
        )
    return notes


#: The visit's short path (U319): with Auto Analysis on, a launch in front
#: raises one dialog whose OK analyses every waiting row on the preference's
#: own mode, so a dyn row still takes Dynamic, and a closing Normal run on one
#: other row leaves the mode the next launch reads Normal (U954). Said after
#: the selections, so
#: "as above" names them. ``cli.tail`` spells the same, held to this by a test.
AUTO_ANALYSIS_STEP = (
    "or, with Auto Analysis on, open rekordbox with its window in front and press OK "
    "on its Auto Analysis dialog only when it shows every one of those Normal "
    "settings and no field set otherwise, else Cancel it and "
    "select as above; Auto Analysis runs on its preference's own mode, so the rows "
    f"carrying the dyn My Tag, if any, still take Analyze Tracks with "
    f"{drift.DYNAMIC_SETTINGS}, and then, when they did and a row lacks the tag, one "
    f"row without it takes Analyze Tracks with {drift.NORMAL_SETTINGS} again, so the "
    f"visit ends on Normal"
)


def awaiting_analysis(collection: native.NativeLanded) -> list[dict[str, str]]:
    """The warning a native write carries when rows joined the collection, else none.

    ONE PLAYLIST, ANALYZE (U166), holding every waiting row; TWO SELECTIONS in
    it, Dynamic first and Normal last by the dyn My Tag (U157), so the last
    run leaves the mode Normal (U954); and the Auto Analysis path beside them
    (U319).
    """
    if not collection.added:
        return []
    dyned = sum(1 for row in collection.added if row.dyn)
    normal = len(collection.added) - dyned
    if not dyned:
        selections = (
            f"run Analyze Tracks on its {normal} row(s), none carrying the dyn My "
            f"Tag, with {drift.NORMAL_SETTINGS}"
        )
    elif not normal:
        # No row to end on Normal (U954): the visit ends on Dynamic, said so.
        selections = (
            f"run Analyze Tracks on its {dyned} row(s), every one carrying the dyn "
            f"My Tag, with the Normal settings, {drift.NORMAL_SETTINGS}, but Analysis "
            f"Mode Dynamic; with no row left to run Normal last, the visit ends on "
            f"Dynamic and the visit after it cancels its launch dialog"
        )
    else:
        selections = (
            f"run Analyze Tracks first on the {dyned} row(s) carrying the dyn My Tag "
            f"with {drift.DYNAMIC_SETTINGS} as the Normal run's, then last on the "
            f"{normal} row(s) without it with {drift.NORMAL_SETTINGS}, so the mode "
            f"the next launch reads is Normal"
        )
    return [
        {
            "code": AWAITING_ANALYSIS,
            "message": (
                f"{len(collection.added)} row(s) joined the collection with no "
                f"tempo, grid, key or waveform, and rekordbox analyses nothing on its "
                f"own with Auto Analysis off; open rekordbox, select the "
                f"{collection.analyze_name} playlist, which holds every row waiting "
                f"for analysis, and {selections}; {AUTO_ANALYSIS_STEP}; then "
                f"crate inbox analyzed takes out each row rekordbox analysed"
            ),
        }
    ]


def dyn_warnings(collection: native.NativeLanded) -> list[dict[str, str]]:
    """What a person reads when a variable row did not get the dyn My Tag (U157), else none.

    Such a row would take Normal from a person selecting by the mark, so each
    is named with why. A file with no drift reading is the screen's to count.
    """
    if not collection.added:
        return []
    untagged = set(collection.dyn_missing)
    if collection.dyn_blocked:
        untagged.update(collection.dyn_variable)
    if not untagged:
        return []
    if collection.dyn_blocked:
        why = collection.dyn_blocked
    elif collection.dyn_unread:
        why = f"the tag could not be read back as crate analyze check reads it: {collection.dyn_unread}"
    else:
        why = (
            f"the {native.DYN_VALUE} value it was written under is one rekordbox removed; "
            f"check the {native.DYN_CATEGORY} My Tag category in rekordbox"
        )
    names = ", ".join(path.name for path in collection.dyn_variable if path in untagged)
    return [
        _note(
            DYN_NOT_WRITTEN,
            f"{len(untagged)} row(s) whose tempo moves do not carry the dyn My Tag, "
            f"so select them by name and run Analyze Tracks on them with "
            f"{drift.DYNAMIC_SETTINGS}, before any Normal run and left out of it, "
            f"and with no other row to run Normal the visit ends on Dynamic: "
            f"{names}; {why}",
        )
    ]


def vox_warnings(collection: native.NativeLanded) -> list[dict[str, str]]:
    """What a person reads about the vox My Tag a native write gave its rows, or did not (U127).

    A landing that could tag nothing says why and names the step owed. A file
    with no level is never tagged on a guess and NEVER WARNED ABOUT (U974): the
    applied totals say where its level comes from (:func:`with_vocal_levels`).
    """
    if not collection.added:
        return []
    warnings: list[dict[str, str]] = []
    if collection.vox_missing:
        # PLANNED, WRITTEN, AND NOT WHAT ADOPTION READS: said, never reported.
        why = (
            f"the tag could not be read back as adoption reads it: {collection.vox_unread}"
            if collection.vox_unread
            else (
                "the Vocals My Tag category or its vox value it was written under "
                "is one rekordbox removed; check the Vocals category in rekordbox"
            )
        )
        names = ", ".join(path.name for path in collection.vox_missing)
        warnings.append(
            _note(
                VOX_NOT_WRITTEN,
                f"{len(collection.vox_missing)} row(s) planned for the vox My Tag "
                f"do not carry it, so they reach no with vox playlist: {names}; {why}",
            )
        )
    if collection.vox_blocked:
        said = "no row joined with the vox My Tag, so none reaches a with vox playlist: "
        return [*warnings, _note(VOX_NOT_WRITTEN, said + collection.vox_blocked)]
    return warnings


def unfiled_reason(ctx, medium: ingest.IntakeMedium) -> str:
    """Why the landing files nothing after it, empty when it files (U165).

    Asked with ``--land-only``, or a routing tree still on the bridge, where no
    database writer may write its membership and a filing could only end refused.
    """
    declared = medium.declared
    return (
        "asked with --land-only"
        if getattr(ctx.args, "land_only", False)
        else (
            ""
            if medium.files_natively
            else (
                f"the tree {declared.tree.id!r} is on the xml bridge; cut it over with "
                f"crate tree cutover {declared.tree.id}"
            )
        )
    )


def read_set(ctx) -> tuple[jobs.Job | None, set_playlist.SetWords | None, tuple[dict, ...]]:
    """The set job, its words and its reports, read before the gate (U121).

    A job that is not a finished set, and a name the page and the flags cannot
    complete, refuse with the files still in staging and nothing shown.
    """
    if not ctx.args.set_job:
        return None, None, ()
    with jobs.open_store() as store:
        set_job = set_playlist.set_job_or_refuse(store, str(ctx.args.set_job))
        words = set_playlist.words_for(
            set_job, dj=ctx.args.dj, set_name=ctx.args.set_name, set_date=ctx.args.set_date
        )
        return set_job, words, set_playlist.reports_of(store, set_job)


def native_planner(
    ctx, medium: ingest.IntakeMedium, *, manifest: landing.LabelManifest | None,
    label: str | None, label_from_tags: bool, claims: tuple[account_playlists.Claim, ...],
    hearted: tuple[account_playlists.Hearted, ...], owned: tuple[account_playlists.HeartRow, ...],
    unfiled: str, set_job: jobs.Job | None, words: set_playlist.SetWords | None,
    reports: tuple[dict[str, Any], ...], set_planned: list[set_playlist.SetPlaylistPlan],
    batch_without_hearts: str = "", inbox_base: str = "", inbox_base_without_hearts: str = "",
) -> Callable[..., Callable[[Any], native.NativePlan]]:
    """The landing's planner: given a library and its staged files, a plan made on a handle.

    ONE PLANNER, TWO PLACES (U162): the live landing and its rehearsal's
    scratch area plan through this same code. Each set plan made is appended
    to ``set_planned``. The planner it answers takes a keyword ``records``,
    the library whose session records and files the set's reads ask, the
    config planned on unless given: a rehearsal's area holds neither, so its
    plan is given the live library's (R-2689).

    ``inbox_base`` and ``inbox_base_without_hearts`` are the month at the end
    names the batch's INBOX playlist takes (U1162), read off its folder's name
    once on the live library, so the rehearsal and the live plan name alike;
    each handle numbers them past what its own INBOX holds.
    """
    declared, registry = medium.declared, medium.registry
    tree_id = declared.intake.id
    #: U1133. The account's folders, read once per set of account playlists.
    homes: dict[tuple[str, ...], Any] = {}

    def planner(
        cfg: config.Config, planned: landing.Plan, *, records: config.Config | None = None
    ) -> Callable[[Any], native.NativePlan]:
        # THE SET'S EARLIER LANDINGS AND THE TRACKS THE LIBRARY HOLDS ARE READ
        # HERE, never written: what the plan writes is ``cfg``'s alone.
        reads = cfg if records is None else records

        def set_plan(db, files) -> set_playlist.SetPlaylistPlan | None:
            if set_job is None or words is None:
                return None
            made = set_playlist.plan_for_landing(
                cfg, db, declared, set_job, words, reports, files=files,
                posted=getattr(ctx.args, "posted", None), records=reads,
            )
            set_planned.append(made)
            return made

        def label_plan(db, files) -> label_filing.LabelPlan | None:
            # A MANIFEST WITH NO LABEL ROW FILES NOTHING, as on the bridge.
            if manifest is not None and manifest.rows:
                return label_filing.plan_for_manifest(
                    cfg, db, medium, manifest=manifest, files=files
                )
            if label is not None:
                return label_filing.plan_for_label(db, medium, label=label, files=files)
            if label_from_tags:
                return label_filing.plan_for_tags(db, medium, files=files)
            return None

        def plan(db) -> native.NativePlan:
            # THE FILED FOLDER, CHOSEN ON THIS HANDLE (U164), so every row
            # carries its final FolderPath from the first commit.
            target = shelve.landing_target(cfg, db, planned.batch, on=batch_name.today())
            files = [(item, target / item.name) for item in planned.items]
            # THE INBOX PLAYLIST FOR A SET (U135): named for the set, and an
            # earlier landing's playlist of the job is added to; the batch
            # folder keeps the landing's own name, so only the playlist joins.
            inbox_name, batch_playlist_id, set_job_id = planned.batch, "", ""
            leftovers: tuple[str, ...] = ()
            inbox_found_by_name = False
            # THE BATCH'S OWN INBOX PLAYLIST (U1162): the one its record names by
            # identifier, else the month at the end name chosen free on this
            # handle; the folder keeps the date first name.
            without, chosen_free = batch_without_hearts, set()
            if set_job is None:
                root_id = native.anchored_intake_root(db, tree_id, registry)
                inbox_name, batch_playlist_id, free = native.batch_inbox_name(
                    reads, db, planned.batch, root_id, base=inbox_base
                )
                if free:
                    chosen_free.add(inbox_name)
                if batch_playlist_id:
                    # Added to by identifier, so the name is that playlist's.
                    without = ""
                elif inbox_base_without_hearts:
                    without = batch_name.free_inbox(
                        inbox_base_without_hearts, native.inbox_held(db, root_id)
                    )
                    chosen_free.add(without)
            if set_job is not None and words is not None:
                set_job_id = set_job.job_id
                root_id = native.anchored_intake_root(db, tree_id, registry)
                recorded = native.recorded_inbox_playlist(reads, db, set_job_id, root_id)
                if recorded is not None:
                    batch_playlist_id, inbox_name = recorded
                else:
                    inbox_name = set_playlist.name_found(
                        set_job, words, lambda one: native.live_inbox_named(db, one, root_id)
                    ) or set_playlist.playlist_name(words)
                    inbox_found_by_name = native.live_inbox_named(db, inbox_name, root_id)
                leftovers = native.leftover_set_inbox(
                    reads, db, set_job_id, root_id, inbox_name, keep_id=batch_playlist_id
                )
            # THE INBOX PLAYLIST EACH ACCOUNT PLAYLIST HAS (U1217), by the records.
            landed = inbox_join.read(
                batch_name.records(reads) if claims else session.scan_log(reads)[0]
            )
            wanted = account_playlists.one_each(claims)
            root_id = native.anchored_intake_root(db, tree_id, registry)
            display = inbox_order.archive_display(declared)
            places = rotate.places(db, root_id, display)
            from cratekit.favorites import backfill, placement  # noqa: PLC0415 - toggleable
            from cratekit.sync import twins

            # WHAT LIVES IN A WORKING FOLDER GETS NO INBOX PLAYLIST (U1239), by
            # where its pair's playlist sits, never by its title.
            shut = twins.shut_for(cfg, declared, registry)
            paired, unread = _paired(cfg)
            working: dict[str, str] = {}
            unhomed: dict[str, str] = {}
            for one in wanted:
                account = one.source.playlist_id
                if account in paired:
                    lives, why = shut.lives_in(db, paired[account].rekordbox_id)
                    working.update({account: lives} if lives else {})
                else:
                    why = unread
                unhomed.update({account: why} if why else {})

            def split_now():
                joins = {
                    account: found for one in wanted
                    if (account := one.source.playlist_id) in landed.by_account
                    and account not in working
                    and (found := inbox_join.find(db, landed.by_account[account], places))
                }
                # ONE A PERSON DELETED IS NEVER MADE AGAIN, unless asked for by name.
                gone = frozenset(
                    account for one in wanted
                    if (account := one.source.playlist_id) in landed.by_account
                    and account not in joins and account not in working
                    and inbox_join.deleted(db, landed.by_account[account], landed.removals)
                    and not account_playlists.asked_by_name(
                        one.source.job_id, ctx.args.pass_name or "", landed.by_account[account]
                    )
                )
                return {*joins, *gone}, *_native_split(
                    db, cfg, wanted, root_id=root_id, batch=inbox_name, target=target,
                    reserved=(without,) if without and set_job is None else (),
                    joins=joins, gone=gone, records=reads, working=working, unhomed=unhomed,
                )

            known, split, emptied = split_now()
            # EACH UNPAIRED ACCOUNT PLAYLIST'S TWIN (U149), on this handle.
            accounts = [(one.account, one.account_name or one.name) for one in split]
            # THE CALENDAR'S YEAR, NEVER THE PASS'S DAY (U1146), so a twin
            # lands in the year folder ``sync twins`` and the account read.
            year = batch_name.calendar_today().year
            # EACH TWIN'S HOME BY THE ONE RULE (U1133), the account's folders
            # read once for this landing whichever handle plans it.
            unpaired = tuple(sorted({key for key, _name in accounts if key not in paired}))
            if unpaired not in homes and not unread:
                homes[unpaired] = twins.read_places(cfg, db, unpaired)
            landing_twins = twins.plan_landing(
                db, accounts, year=year, paired=paired, places=homes.get(unpaired), shut=shut,
                unread=unread,
            )
            # AND ONE WHOSE TWIN THIS LANDING PUTS IN ONE, known only now, so the
            # INBOX names are given again without it.
            made_in = {one.account_id: one.lives for one in landing_twins if one.lives}
            if made_in:
                working.update(made_in)
                known, split, emptied = split_now()
            if wanted and getattr(ctx.args, "job_ids", None):
                # A PLAYLIST OF THE NAME MADE BY HAND IS NEVER DOUBLED (U1171).
                from cratekit.intake import split as inbox_split  # noqa: PLC0415 - the verb's engine

                inbox_split.refuse_hand_made(
                    reads, db, root_id,
                    [one for one in wanted if one.source.playlist_id not in {*known, *working}],
                )
            made = native.plan_rows(
                cfg, db, tree_id=tree_id, registry=registry, batch=inbox_name, files=files,
                split=split, unplanned_left=emptied, pass_name=ctx.args.pass_name,
                hearts=tuple(
                    native.HeartItem(target=target / one.path.name, month=one.month, ref=one.ref)
                    for one in hearted
                ),
                favorites_source=placement.source_name(declared),
                owned_hearts=tuple(
                    native.OwnedHeartItem(
                        content_id=one.content_id, month=one.month, ref=one.ref, title=one.title
                    )
                    for one in backfill.owned_in_library(cfg, db, owned)
                ),
                set_plan=set_plan(db, files), batch_playlist_id=batch_playlist_id,
                set_job_id=set_job_id, inbox_leftovers=leftovers,
                inbox_found_by_name=inbox_found_by_name, labels=label_plan(db, files),
                twins=landing_twins,
                old_display=display, raised=landed.raised,
                # THE BATCH NAMED FOR WHAT IT HOLDS (U1121), never a set's.
                batch_without_hearts=without if set_job is None else "",
            )
            made = replace(
                made, folder=target, batch=planned.batch,
                playlist_named_free=made.playlist in chosen_free,
            )
            # WHERE EACH NEW ROW WILL BE FILED (U165), digested, so the one
            # answer covers the filing after the commit.
            if unfiled:
                return made
            predicted = filing.predict(declared, made.to_add(), tools=cfg.library.tools_folder)
            # WHAT THE FILING WRITES, READ ON THIS HANDLE (U1096): its gaps join
            # the landing's, and a source the hearts fill is not read as empty.
            hearts = made.favorites
            fills = hearts is not None and not hearts.skipped and bool(hearts.items or hearts.owned)
            return native.with_filing(
                made, predicted,
                filing.read(
                    cfg, db, declared, predicted, hearted=_hearted(made) if fills else frozenset(),
                    hearted_targets=(
                        frozenset(str(item.target) for item in hearts.items) if fills else frozenset()
                    ),
                    source_fills=fills,
                ),
            )

        return plan

    return planner


def _paired(cfg: config.Config) -> tuple[Mapping[str, Any], str]:
    """Every pair by account playlist, and why none could be read, which stops no landing (U1239)."""
    from cratekit.modules.outbound import pairs

    try:
        return pairs.PairStore(cfg).all(), ""
    except CratekitError as exc:
        return {}, f"which playlists are paired could not be read ({exc.cause.message})"


def _hearted(rows: native.NativePlan) -> frozenset[str]:
    """The rows already held that the landing's hearts make favourites: owned, and landed again."""
    hearts = rows.favorites
    if hearts is None:
        return frozenset()
    held = {str(row.target): row.content_id for row in rows.rows if row.action == native.PRESENT}
    again = {held[str(item.target)] for item in hearts.items if held.get(str(item.target))}
    return frozenset({*(one.content_id for one in hearts.owned), *map(str, again)})


def landed_warnings(
    cfg: config.Config, payload: dict, landed: landing.LandedNative, *,
    applied: list[native.NativePlan], archive_notes: list[dict[str, str]],
    set_planned: list[set_playlist.SetPlaylistPlan],
) -> list[dict[str, str]]:
    """What a person reads after a native landing wrote, in the order it is said."""
    warnings = [_note(entry.reason, entry.sentence) for entry in landed.refused]
    warnings.extend(account_playlists.left_warning(landed.collection.left))
    if applied:
        moved = (*landed.collection.added, *landed.collection.present)
        warnings.extend(outside_notes(applied[-1], [row.target for row in moved]))
    warnings.extend(_twin_notes(cfg, applied[-1] if applied else None, landed.collection))
    warnings.extend(awaiting_analysis(landed.collection))
    warnings.extend(vox_warnings(landed.collection))
    warnings.extend(dyn_warnings(landed.collection))
    warnings.extend(favorites_notes(payload, landed.collection))
    warnings.extend(archive_notes)
    if set_planned:
        # ONCE PER RUN, from the first plan: the write takes the plan again.
        warnings.extend(set_playlist.ignored_note(set_planned[0]))
    kept = landed.collection.set_playlist
    if kept is not None and kept.playlist_id:
        set_playlist.assert_read_back(kept)
        warnings.extend(set_playlist.written_note(kept))
        warnings.extend(set_playlist.left_warning(kept.left))
    elif kept is not None and set_planned:
        # NOTHING WRITTEN; the left rows are the write's own answer.
        warnings.extend(set_playlist.nothing_note(set_planned[0], left=len(kept.left)))
        warnings.extend(set_playlist.left_warning(kept.left))
    filed = landed.collection.labels
    if filed is not None:
        label_filing.assert_read_back(filed)
        warnings.extend(label_filing.unfiled_warning(filed.left))
    return warnings


def _native_split(
    db, cfg: config.Config, claims: tuple[account_playlists.Claim, ...], *, root_id: str,
    batch: str, target: Path, reserved: tuple[str, ...] = (),
    joins: Mapping[str, inbox_join.Found], gone: Collection[str], records: config.Config,
    working: Mapping[str, str], unhomed: Mapping[str, str],
) -> tuple[tuple[native.PlaylistPlan, ...], tuple[tuple[str, account_playlists.Left], ...]]:
    """Each account playlist joined to the INBOX playlist it has, or named against INBOX, on the write handle.

    Numbered past ``batch`` and every name ``reserved``, the name the batch
    takes once its hearts went home (U1162), so no two share a name whichever
    the plan keeps.

    AND EACH OWNED TRACK'S ROW FOUND BY PATH ON THE SAME HANDLE (U128), so the
    digest names the rows the apply adds. Answers the playlists and the left
    rows of the ones left holding nothing.

    ``joins`` is the live INBOX playlist each account playlist has (U1217), whose
    claim takes that playlist's name and rows; the others are named past every
    name those take too, so a claim that joins none is planned as it was before
    any joined. ``gone`` are the account playlists whose INBOX playlist a person
    deleted, claimed under the account's own name and never written, and
    ``working`` those in a working folder, by where they live, claimed so too
    (U1239). ``unhomed`` says why one of the rest is not read as living in one.
    ``records`` is the library whose jobs and files are read.
    """
    if not claims:
        return (), ()
    held = [*native.inbox_held(db, root_id), *reserved]
    unwritten = {*gone, *working}
    given: dict[str, tuple[str, str]] = {}
    for claim in claims:
        account = claim.source.playlist_id
        if account in joins:
            given[account] = batch_name.joined_name(
                joins[account], claim.source.name, [*held, batch]
            )
            held.append(given[account][0])
    fresh = iter(account_playlists.named(
        [one for one in claims if one.source.playlist_id not in {*joins, *unwritten}],
        held, batch=batch,
    ))

    def kept_name(one: account_playlists.Claim, name: str) -> account_playlists.Claimed:
        return replace(account_playlists.named([one], (), batch="")[0], name=name)

    named = tuple(
        kept_name(one, given[one.source.playlist_id][0]) if one.source.playlist_id in joins
        else kept_name(one, one.source.name) if one.source.playlist_id in unwritten
        else next(fresh)
        for one in claims
    )
    names = {Path(path).name for one in named for member in one.members for path in member.paths}
    resolved, emptied = account_playlists.resolve_owned(
        cfg, named, native.candidate_rows(db, names)
    )
    earlier = account_playlists.Earlier(records)
    rows = {one.source.playlist_id: one.source.rows for one in claims}
    planned: list[native.PlaylistPlan] = []
    for claimed in resolved:
        joined = None
        if claimed.playlist_id in joins:
            found = joins[claimed.playlist_id]
            on_rows = native.content_ids_for(db, cfg, [target / one.name for one in claimed.files])
            claimed, joined = account_playlists.joining(
                records, db, found, claimed, rows[claimed.playlist_id],
                listed=earlier.of(claimed.playlist_id, found.recorded),
                landing={
                    one: on_rows[str(target / one.name)]
                    for one in claimed.files if str(target / one.name) in on_rows
                },
                given=given[claimed.playlist_id][1],
                template=match_cli.library_template(records),
            )
        planned.append(
            native.PlaylistPlan(
                name=claimed.name, account=claimed.playlist_id, account_name=claimed.account_name,
                left=claimed.left,
                job_id=claimed.job_id, joined=joined,
                deleted=claimed.playlist_id in gone,
                working=working.get(claimed.playlist_id, ""),
                unhomed=unhomed.get(claimed.playlist_id, ""), members=tuple(
                    native.PlaylistMember(
                        target=target / member.file.name, member=member, content_id=member.row
                    )
                    if member.file is not None
                    else native.PlaylistMember(content_id=member.row, member=member)
                    for member in claimed.members
                ),
            )
        )
    return tuple(planned), emptied


def _apply_landing_archive(cfg, archived) -> list[dict[str, str]]:
    """Apply the account archive after the landing wrote. Failures are warnings,
    since the rows are already in the library."""
    if archived is None or not archived.writes:
        return []
    from cratekit.export import set_cli

    try:
        _data, warnings, _wrote = set_cli.apply_archive(cfg, archived)
    except Exception as exc:
        message = (
            exc.cause.message if isinstance(exc, CratekitError) else f"{type(exc).__name__}: {exc}"
        )
        return [
            {
                "code": LAND_ARCHIVE_FAILED,
                "message": (
                    f"the account archive could not finish after the landing wrote "
                    f"({message}); the batch is in the library, run crate export "
                    f"archive over the set once the account can be reached"
                ),
            }
        ]
    return list(warnings)


def _with_archive(payload: dict, archived) -> dict:
    """Fold the archive plan into the landing's digest and items so one approval covers both."""
    if archived is None:
        return payload
    identity = {
        "land": payload["digest"],
        "archive": archived.payload["digest"],
    }
    items = list(payload.get("items") or [])
    items.extend({**item, "area": "account-archive"} for item in archived.payload.get("items") or [])
    totals = {**(payload.get("totals") or {}), "archive_writes": bool(archived.writes)}
    return {**payload, "digest": digest_of(identity), "items": items, "totals": totals}


#: What a native write plans: a landing's rows, or the owned hearts alone (U146).
_Planned = TypeVar("_Planned")


def ask_then_write(
    ctx, cfg: config.Config, spec, *, plan: Callable[[Any], _Planned],
    payload: Callable[[_Planned], dict], shown: Callable[[_Planned], dict[str, Any]],
    write: Callable[[Any, _Planned], Any],
) -> tuple[dict, Any | None]:
    """The order every native intake write keeps, held once. Answers (payload, written).

    Shared by the landing, its owned hearts (U146) and ``intake file`` (R-770),
    because the order is the contract:

    * THE DATABASE IS OPENED WITH WRITE INTENT BEFORE THE PLAN, so a running
      rekordbox refuses before anything is shown;
    * THE ACKNOWLEDGMENT IS READ BEFORE THE GATE (R-733), so an approval is
      never refused by what could have been read first;
    * only ``apply`` writes, and the handle is closed whatever happened;
    * THE ANSWER IS PINNED TO THE FILE THE HANDLE OPENED (U161), since the
      digest names the library, not the file.

    ``written`` is None when the answer was not ``apply``.
    """
    db = rb_writer.open_db(rb_writer.live_db_path(cfg), require_closed=True, cfg=cfg)
    try:
        rows = plan(db)
        data = payload(rows)
        session.assert_backup_acknowledged(cfg)
        opened = rb_writer.handle_path(db) or rb_writer.live_db_path(cfg)
        option = ctx.gate.require(
            spec, plan=data, context=shown(rows), pinned={DATABASE_PIN: str(opened)}
        )
        if option != "apply":
            return data, None
        return data, write(db, rows)
    finally:
        rb_writer.close_db(db)


#: The owned hearts alone on the rehearsal rule (U1093): their own verb, so a
#: proof of the landing never stands for them, nor theirs for the landing.
OWNED_VERB = rehearsal_verbs.Verb(
    name="intake land, owned hearts",
    rehearse="crate intake land over the same folder and pass with --rehearse",
)


def _owned_plan(ctx, cfg: config.Config, *, declared, owned, empty: dict):
    """The owned hearts planned on a read handle: ``(source, plan, gaps)``, or the envelope that ends the run.

    ``gaps`` are the memberships already held that the commit's closing up
    would move (R-2585, :func:`owned_gaps`), read on the same handle.

    A library with no All Favorites, or two, is not a refusal: the pass ends
    NO_OP and says why; a pass whose hearts are all placed opens nothing to
    write and ends NO_OP.
    """
    from cratekit.favorites import backfill, placement  # noqa: PLC0415 - favorites is toggleable

    source = placement.source_name(declared)
    db = rb_writer.open_db(
        rb_writer.live_db_path(cfg), require_closed=False, check_app_version=False, cfg=cfg
    )
    try:
        first = backfill.plan_owned(cfg, db, source=source, rows=owned)
        gaps = owned_gaps(db, first)
    except CratekitError as exc:
        if exc.cause.reason != placement.SOURCE_MISSING:
            raise
        return ctx.envelope(
            data=empty,
            outcome=Outcome.NO_OP,
            warnings=[
                _note(
                    FAVORITES_SKIPPED,
                    f"nothing to land and no owned heart was placed: "
                    f"{exc.cause.message}; run crate favorites backfill once the "
                    f"playlist exists",
                )
            ],
        )
    finally:
        rb_writer.close_db(db)
    if not first.writes:
        return ctx.envelope(data=empty, outcome=Outcome.NO_OP)
    return source, first, gaps


def owned_gaps(db: Any, planned) -> tuple[tuple[str, str, int, int], ...]:
    """Each membership already held that placing the owned hearts would move (R-2585).

    The placement adds to All Favorites and to each month already there, and
    the guarded commit closes up every playlist a membership joined, so a row
    already held past a gap moves; read from SQL by the landing's own rule.
    """
    from cratekit.write import numbers  # noqa: PLC0415 - the landing's own rule, read at the plan

    shown = getattr(planned, "placements", None)
    if shown is None:
        return ()
    home = shown.home
    wanted = [home.source_id] if any(one.into_source for one in shown.placements) else []
    wanted.extend(
        home.present[one.month]
        for one in shown.placements
        if one.into_month and one.month in home.present
    )
    return numbers.held_moves(db, wanted)


def owned_requirement(cfg: config.Config, planned, gaps=()) -> rehearsal_rule.Requirement:
    """Whether the owned hearts' plan must be rehearsed before its apply (U1093)."""
    return rehearsal_verbs.requirement(OWNED_VERB, classify_owned(planned, gaps), cfg)


def _place_owned(
    ctx, cfg: config.Config, spec, *, declared, owned: tuple[account_playlists.HeartRow, ...],
    empty: dict,
) -> Envelope:
    """The pass's owned hearts All Favorites lacks, placed when no file was downloaded (U146).

    THE LANDING'S GATE AND THE BACKFILL'S WRITER. Asked first of a read handle,
    so a pass whose hearts are all placed opens nothing to write and ends
    NO_OP; otherwise in :func:`ask_then_write`'s order. ON THE REHEARSAL RULE
    (U1093): the gate shows what the plan adds and changes and its verdict, an
    apply the rule requires a rehearsal for is refused without an equal one,
    and the handle is marked adds only when the plan is.
    """
    from cratekit.favorites import backfill  # noqa: PLC0415 - favorites is toggleable

    first = _owned_plan(ctx, cfg, declared=declared, owned=owned, empty=empty)
    if not isinstance(first, tuple):
        return first
    source = first[0]
    # EACH PLAN WITH THE GAPS ITS COMMIT WOULD CLOSE, read on the handle it was planned on.
    gapped: dict[int, tuple] = {}

    def planned_on(db) -> backfill.BackfillPlan:
        planned = backfill.plan_owned(cfg, db, source=source, rows=owned)
        gapped[id(planned)] = owned_gaps(db, planned)
        return planned

    def judged(planned: backfill.BackfillPlan) -> tuple[rehearsal_rule.Requirement, dict]:
        needed = owned_requirement(cfg, planned, gapped.get(id(planned), ()))
        digest = backfill.payload(planned, cfg)["digest"]
        return needed, rehearsal_verbs.verdict(OWNED_VERB, digest, needed)

    def shown(planned: backfill.BackfillPlan) -> dict[str, Any]:
        return {**backfill.landing_facts(planned), **rehearsal_verbs.facts(*judged(planned))}

    def written(db, approved: backfill.BackfillPlan) -> backfill.Backfilled:
        needed, found = judged(approved)
        actor = approving_actor(ctx, spec)
        # THE APP APPLIES ONLY OVER AN EQUAL REHEARSAL OR A SKIPPED ONE (U964,
        # U1093), and any answer only over one the rule requires.
        if ctx.gate.answered_by_app(spec.name) and found["verdict"] not in (
            rehearsal_verbs.APP_MAY_APPLY
        ):
            raise refuse_app_apply(
                spec.name, found,
                "the pass's owned hearts are placed with no file landed, and no equal "
                "rehearsal of them was kept",
                actor=actor,
            )
        rehearsal_verbs.assert_may_apply(OWNED_VERB, spec.name, found, needed, actor=actor)
        with rb_writer.adds_only(db, needed.classified.adds_only):
            done = backfill.apply(
                cfg, db, approved, source=source, analysis_roots=analysis_store.watch_roots(cfg)
            )
        # PROVEN ONLY BY A WRITE THAT READ BACK (U1094).
        backfill.assert_read_back(done)
        rehearsal_verbs.prove(OWNED_VERB, ctx.run.run_id, found, needed)
        return done

    payload, done = ask_then_write(
        ctx, cfg, spec, plan=planned_on,
        payload=lambda planned: backfill.payload(planned, cfg), shown=shown,
        write=written,
    )
    if done is None:
        return ctx.envelope(data=payload, outcome=Outcome.NO_OP)
    backfill.assert_read_back(done)
    placed = done.placed
    totals = {**payload["totals"], "hearts placed": placed.added}
    said = (
        f"{placed.said()}, for {len(payload['items'])} owned heart(s); no file "
        f"was landed; undo with a restore of session {done.session_id}"
    )
    warnings = [_note(FAVORITES_PLACED, said), *_colour_notes(placed)]
    return ctx.envelope(data={**payload, "totals": totals}, warnings=warnings)


def rehearse_owned(
    ctx, cfg: config.Config, *, declared, owned: tuple[account_playlists.HeartRow, ...],
    empty: dict, if_required: bool,
) -> Envelope:
    """The owned hearts alone rehearsed on a copy, or skipped when the rule requires none (U1093).

    Planned on a read handle, as the live run plans them, then written on a
    copy in a scratch area under the same adds only mark, read back, checked,
    and recorded by digest, so the live run's gate reads ``equal``.
    """
    from cratekit.favorites import backfill  # noqa: PLC0415 - favorites is toggleable

    first = _owned_plan(ctx, cfg, declared=declared, owned=owned, empty=empty)
    if not isinstance(first, tuple):
        return first
    source, planned, gaps = first
    payload = backfill.payload(planned, cfg)
    needed = owned_requirement(cfg, planned, gaps)
    if if_required and not needed.required:
        said = rehearsal_verbs.skipped(payload["digest"], needed)
        return ctx.envelope(data={**payload, "totals": {**payload["totals"], "rehearsal": said}})

    def write(area_cfg: config.Config, db: Any) -> dict[str, Any]:
        done = backfill.apply(
            area_cfg, db, planned, source=source,
            analysis_roots=analysis_store.watch_roots(area_cfg),
        )
        backfill.assert_read_back(done)
        return {"hearts placed": done.placed.added, "colours": done.placed.colour_writes}

    facts = rehearsal_verbs.rehearse(
        cfg, ctx.run.run_id, OWNED_VERB, digest=payload["digest"],
        plan=[str(item) for item in payload["items"]], needed=needed, write=write,
    )
    return ctx.envelope(data={**payload, "totals": {**payload["totals"], "rehearsal": facts}})


# The rehearsal rule's classification (U1092)


def gap_changes(gaps: Iterable[tuple[str, str, int, int]]) -> list[str]:
    """Each held membership a commit's closing up moves, as a change in words (R-2585).

    ``gaps`` as :func:`cratekit.intake.native_plan.gap_closing` reads them,
    ``(playlist id, membership id, place now, place after)``. Shared by every
    classification of a write that adds to a playlist already there.
    """
    return [
        f"the membership {key} already held in the playlist {playlist} moves from place "
        f"{before} to {after}, as the commit closes that playlist's gaps"
        for playlist, key, before, after in gaps
    ]


def classify(rows: native.NativePlan) -> rehearsal_rule.Classified:
    """A native landing's plan split into adds and changes, from its own rows (U1092).

    Adds: a row added over a file placed where none was, with its memberships,
    tags and lookup words; a row already held joining a playlist; an owned
    heart joining All Favorites and its month. Changes: the Pink colour put on
    a row that existed before the run (a heart on a row already held, an owned
    heart with no colour), a month playlist made in a Favorites folder
    that already holds months, which renumbers their order, and each row already
    held in a playlist the landing adds to that the commit's closing up of its
    gaps would move (R-2585, ``rows.gaps``), and so in each playlist the filing
    after it files into, its genre Favorites among them, with each part of that
    filing that could not be read before it runs (U1096), and each row already in
    INBOX that putting INBOX newest first moves (U1119), and each INBOX playlist
    an account playlist already has that the landing adds to, orders, renames or
    brings back from Archive (U1217). A file whose target
    is occupied is neither: the move asks again at the move and refuses it
    alone, never replacing what is there. Any other write the landing makes is
    to a row or playlist it made, and the guarded writer's adds only mark
    refuses one that is not.
    """
    adds = 0
    changed: list[str] = []
    held: dict[str, str | None] = {}
    for row in rows.rows:
        if row.action == native.PRESENT:
            held[str(row.target)] = row.content_id
            adds += 1
        elif row.action == native.ADD and not (row.target.exists() or row.target.is_symlink()):
            adds += 1
    hearts = rows.favorites
    if hearts is not None and not hearts.skipped and (hearts.items or hearts.owned):
        adds += len(hearts.owned)
        if hearts.pink:
            changed.extend(
                f"the row {held[str(item.target)]} already held takes the Pink colour"
                for item in hearts.items
                if str(item.target) in held
            )
            changed.extend(f"the owned row {one} takes the Pink colour" for one in hearts.colour)
        if hearts.present:
            changed.extend(
                f"the month playlist {month!r} is made among the months already there, "
                f"which renumbers their order"
                for month in hearts.creates
            )
    changed.extend(gap_changes(rows.gaps))
    # EVERY JOINED PLAYLIST IT WRITES (U1217): its rows, name, place and order.
    for one in getattr(rows, "playlists", ()):
        settled = one.settled()
        if one.joined is not None and settled is not None:
            changed.extend(one.joined.changes(settled))
    # INBOX NEWEST FIRST (U1119): a row already in INBOX the new playlists push down.
    changed.extend(inbox_order.moves_said(getattr(rows, "inbox_moves", ())))
    changed.extend(getattr(rows, "filing_unread", ()))
    return rehearsal_rule.Classified(adds=adds, changes=len(changed), changed=tuple(changed))


def classify_owned(planned, gaps: Iterable[tuple[str, str, int, int]] = ()) -> rehearsal_rule.Classified:
    """The owned hearts' plan split into adds and changes, as the landing reads its hearts (U1093).

    Adds: each membership in All Favorites or its month. Changes: a colour put
    on a row that existed before the run (Pink on an owned row with none, and a
    favourite colour moved by whose favourite it is), and a month playlist made
    among the months already there, which renumbers their order, and each
    membership already held that the commit's closing up of a gap moves
    (R-2585, ``gaps`` as :func:`owned_gaps` reads them).
    """
    shown = planned.placements
    changed = [f"the owned row {one} takes the Pink colour" for one in shown.to_colour]
    changed.extend(
        f"the owned row {content_id} takes the colour {name}"
        for content_id, _colour, name in shown.moves
    )
    if shown.home.present:
        changed.extend(
            f"the month playlist {month!r} is made among the months already there, "
            f"which renumbers their order"
            for month in shown.creates
        )
    changed.extend(gap_changes(gaps))
    return rehearsal_rule.Classified(adds=shown.adds, changes=len(changed), changed=tuple(changed))
