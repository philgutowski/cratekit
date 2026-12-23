"""The visit's verbs rehearse themselves, on the shared area, kept by their scope (U1138).

``analyze adopt``, ``inbox analyzed`` and ``route resort`` each rewrite, remove
or move what the library holds in every item, so the rehearsal rule requires
a rehearsal of every plan that writes. Each used to be rehearsed on a copy a
session built by hand; each now takes ``--rehearse``, which opens the same
scratch area ``sync pair`` and ``inbox rotate`` use
(:func:`cratekit.intake.rehearsal.open_area`), runs the verb's own body on
it, names what was copied and its size, REMOVES THE AREA ON SUCCESS AND ON
FAILURE (and, reading it after, names where it was left when the removal
failed), and records the plan's digest under the verb's scope.

A RECORD IS KEPT BY SCOPE, NOT BY DIGEST, so the live gate finds the newest
rehearsal of the same scope (the adopt's rows, the Analyze playlist, the
routed trees) and shows ``equal`` or the lines that differ, as the landing
and ``sync pair`` do. A rehearsal of other rows, or of other write code,
reads ``differs-in-writes``, and the apply is refused ``rehearsal-required``
for every actor, naming the command that rehearses this plan.

NOTHING LIVE IS WRITTEN: the live database's content is read (U1209, a reader
beside it moves nothing), and the live library state folder listed to the file,
before and after, leaving out the
area's own root, the locks, and the backup facts another process writes
(:data:`STATE_NOT_WITNESSED`) with its writer's temporary file. The phones'
answers store in that folder is read by its content too (R-2961), and what another
verb wrote there meanwhile is told apart by its own session record (R-3001), one it
made or one it added to (R-3015).
"""

from __future__ import annotations

import dataclasses
import json
import os
from collections.abc import Callable, Iterable, Mapping, Sequence
from contextlib import suppress
from pathlib import Path
from typing import Any

from cratekit.core import analysis_store, config, locations, session
from cratekit.core.cause import CratekitError, refuse
from cratekit.core.exit_codes import Remedy
from cratekit.intake import file_steps, rehearsal, rehearsal_rule, rehearsal_verbs
from cratekit.intake.rehearsal_content import LOG_SUFFIX, committed_content

_ORIGIN = ("intake", "rehearsal_scoped")

#: The verdicts, the rule's own words.
VERDICT_EQUAL = rehearsal_verbs.VERDICT_EQUAL
VERDICT_WRITES = rehearsal_verbs.VERDICT_WRITES
VERDICT_NONE = rehearsal_verbs.VERDICT_NONE

#: At most this many differing lines are shown; ``more_lines`` counts the rest.
LINES_SHOWN = 20

#: The refusal of a copy that does not hold what the live library holds for
#: the plan, so a rehearsal never plans differently over a short copy.
COPY_INCOMPLETE = "rehearsal-copy-incomplete"

#: The field a differing digest with no differing line is named by.
DIGEST_FIELD = "plan digest"


# The verdict the live gate reads


def verdict(
    verb: rehearsal_verbs.Verb,
    key: Mapping[str, str],
    *,
    digest: str,
    plan: Sequence[str],
    needed: rehearsal_rule.Requirement,
) -> dict[str, Any]:
    """This plan's verdict on the rehearsals kept of its scope.

    ``equal`` when one was kept of this digest and today's write code, the
    newest such; else, against the newest of the scope, ``differs-in-writes``
    with every differing line named (a digest that differs with no line
    differing is named by its digest); ``none`` when none of this scope was
    kept. AN EQUAL ONE IS LOOKED FOR AMONG ALL, since two kept in one second
    carry one time and the newest cannot be told from them.
    """
    every = rehearsal.kept(verb=verb.name, key=key)
    newest = lambda found: str(found.get("at") or "")  # noqa: E731
    equal = [
        one for one in every
        if one.get("digest") == digest and one.get("fingerprint") == needed.fingerprint
    ]
    found = max(equal or every, key=newest, default=None)
    base: dict[str, Any] = {
        "verdict": VERDICT_NONE, "rehearsal_run": None, "rehearsal_digest": None,
        "plan_digest": digest, "at": None, "lines": [], "more_lines": 0,
    }
    if found is None:
        return base
    lines: list[str] = []
    if found.get("digest") != digest:
        lines = rehearsal.differing(found.get("plan") or [], plan) or [
            f"- {DIGEST_FIELD} = {json.dumps(found.get('digest'))}",
            f"+ {DIGEST_FIELD} = {json.dumps(digest)}",
        ]
    if found.get("fingerprint") != needed.fingerprint:
        # A REHEARSAL OF OTHER WRITE CODE IS NO REHEARSAL OF THIS (U1092).
        lines += [
            f"- {rehearsal_verbs.WRITE_CODE_FIELD} = {json.dumps(found.get('fingerprint'))}",
            f"+ {rehearsal_verbs.WRITE_CODE_FIELD} = {json.dumps(needed.fingerprint)}",
        ]
    return {
        **base,
        "verdict": VERDICT_WRITES if lines else VERDICT_EQUAL,
        "rehearsal_run": found.get("run_id"), "rehearsal_digest": found.get("digest"),
        "at": found.get("at"), "fingerprint": found.get("fingerprint"),
        "lines": lines[:LINES_SHOWN], "more_lines": max(len(lines) - LINES_SHOWN, 0),
    }


def facts(needed: rehearsal_rule.Requirement, found: dict[str, Any]) -> dict[str, Any]:
    """What a gate screen shows: the rule's lines, and the lines that differ when they do."""
    shown = rehearsal_verbs.facts(needed, found)
    if found["verdict"] == VERDICT_WRITES:
        shown["rehearsal"] = (
            f"run {found['rehearsal_run']} at {found['at']}: digest "
            f"{found['rehearsal_digest']}, which differs from this plan, so it is no "
            f"rehearsal of it"
        )
        more = found.get("more_lines") or 0
        shown["rehearsal differs"] = [
            *found["lines"], *([f"and {more} more line(s)"] if more else []),
        ]
    return shown


def asked(
    ctx: Any, spec: Any, verb: rehearsal_verbs.Verb, key: Mapping[str, str], *, digest: str,
    plan: Sequence[str], needed: rehearsal_rule.Requirement | None, data: dict[str, Any],
    shown: dict[str, Any],
) -> tuple[bool, dict[str, Any] | None]:
    """The verb's gate asked with its rehearsal verdict on the screen (U1138, U1171).

    Answers whether ``apply`` was given and the verdict, None when the plan
    writes nothing and so needs no rehearsal. ONE HOME for every verb that
    keeps its rehearsals by scope, so none shows the gate without the verdict.
    """
    found = None
    if needed is not None:
        found = verdict(verb, key, digest=digest, plan=plan, needed=needed)
        shown.update(facts(needed, found))
    return ctx.gate.require(spec, plan=data, context=shown) == "apply", found


def assert_may_apply(
    verb: rehearsal_verbs.Verb, gate: str, found: dict[str, Any],
    needed: rehearsal_rule.Requirement, *, actor: str, again: str = "plan and answer it again",
) -> None:
    """Refuse, for every actor, an apply the rule requires a rehearsal for and none equals.

    ``again`` is what follows the rehearsal, said otherwise by a verb that asks nothing.
    """
    if not needed.required or found["verdict"] == VERDICT_EQUAL:
        return
    kept = (
        "no rehearsal of this scope was kept"
        if found["verdict"] == VERDICT_NONE
        else f"the rehearsal under run {found.get('rehearsal_run')} differs from this plan "
        f"({'; '.join(found['lines'][:3])})"
    )
    raise refuse(
        rehearsal_verbs.REHEARSAL_REQUIRED,
        f"{needed.sentence()}; {kept}, so nothing was written; rehearse it with "
        f"{verb.rehearse}, then {again}",
        remedy=Remedy.ANSWER_DECISION,
        origin=_ORIGIN,
        detail={
            "gate": gate, "actor": actor, "verb": verb.name, "rehearsal_verdict": found,
            "rehearsal_requirement": needed.facts(), "rehearse": verb.rehearse,
        },
    )


def reading_live_music(area: rehearsal.Area, live: config.Config) -> config.Config:
    """The area's config reading THE LIVE MUSIC FOLDER, which a verb that places
    memberships reads and never writes; every other library path is the area's (U1194)."""
    library = dataclasses.replace(area.cfg.library, music_dir=live.library.music_dir)
    return dataclasses.replace(area.cfg, library=library)


# What the area holds, and the live state around it


def _bytes_under(path: Path) -> int:
    if path.is_file():
        return path.stat().st_size
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += (Path(root) / name).lstat().st_size
            except OSError:
                continue
    return total


def megabytes(count: int) -> str:
    """A size as a person reads it on the screen."""
    return f"{count / 1_000_000:.1f} MB"


def copied(area: rehearsal.Area) -> dict[str, Any]:
    """What the area holds, by part, and its size: the database file set, the
    library state, and the analysis folders in the copy's ``share``."""
    database = sum(
        one.stat().st_size for one in area.database.parent.iterdir() if one.is_file()
    )
    share = area.database.parent / analysis_store.SHARE_DIRNAME
    folders = (
        sum(1 for root, _dirs, files in os.walk(share) if files) if share.is_dir() else 0
    )
    analysis = _bytes_under(share) if share.is_dir() else 0
    state = _bytes_under(area.volume / "state")
    return {
        "database bytes": database,
        "library state bytes": state,
        "analysis folders": folders,
        "analysis bytes": analysis,
        "total bytes": database + state + analysis,
    }


def copied_sentence(sizes: Mapping[str, Any]) -> str:
    """The copy named on the screen: each part and its size."""
    return (
        f"the database ({megabytes(sizes['database bytes'])}), the library state "
        f"({megabytes(sizes['library state bytes'])}) and {sizes['analysis folders']} "
        f"analysis folder(s) ({megabytes(sizes['analysis bytes'])}), "
        f"{megabytes(sizes['total bytes'])} in all"
    )


#: Live library state another process writes while a rehearsal runs, read by
#: none of these verbs' writes: the locks, and the backup facts the menu bar
#: app writes when rekordbox quits, as a visit begins (review round one).
STATE_NOT_WITNESSED = ("backup_facts",)

#: What :func:`state_listing` answers: a file's name, size and time, or the name
#: of the phones' answers store and the digest of what it holds.
StateListing = tuple[tuple[str | int, ...], ...]


def _not_witnessed(cfg: config.Config) -> frozenset[Path]:
    return frozenset(config.state_path(key, cfg) for key in STATE_NOT_WITNESSED)


def _answers_files(cfg: config.Config) -> tuple[Path, ...]:
    """The phones' answers store, then the log and the shared memory file SQLite keeps beside it."""
    from cratekit.swipe import store  # noqa: PLC0415 - a toggle owns the package

    path = store.store_path(cfg)
    return path, *(path.with_name(path.name + suffix) for suffix in (LOG_SUFFIX, "-shm"))


def state_listing(cfg: config.Config) -> StateListing:
    """Every file under the live library state folder, its size and time, the
    rehearsal areas' own root, the locks and the state another process writes
    left out, so a rehearsal that wrote any other is named.

    THE PHONES' ANSWERS STORE IS LISTED BY WHAT IT HOLDS (R-2961), its log laid
    over it, since the swipe service opens it for each request: opening and
    closing it moves nothing here, and what a request writes, an answer or a
    deal, moves it wherever it is held.
    A store that is not there or cannot be read is listed as any other file is,
    and so are the two beside it, never passed over.
    """
    root = config.library_state_dir(cfg)
    areas = rehearsal.volume_root(cfg)
    if not root.is_dir():
        return ()
    others = _not_witnessed(cfg)
    by_content = _answers_files(cfg)
    try:
        held = committed_content(by_content[0])
    except OSError:
        held = None
    # THE ATOMIC WRITER'S TEMPORARY FILE beside each, which it renames over it (round two).
    beside = frozenset(path.parent for path in others)
    found = []
    for folder, dirs, files in os.walk(root):
        here = Path(folder)
        dirs[:] = sorted(
            one for one in dirs if here / one != areas and not one.endswith("locks")
        )
        for name in sorted(files):
            path = here / name
            if path in others or name.endswith(".lock"):
                continue
            if here in beside and name.endswith(".tmp"):
                continue
            if held is not None and path in by_content:
                if path == by_content[0]:
                    found.append((path.relative_to(root).as_posix(), held))
                continue
            try:
                stat = path.lstat()
            except OSError:
                continue
            found.append((path.relative_to(root).as_posix(), stat.st_size, stat.st_mtime_ns))
    return tuple(found)


def _by_a_request(cfg: config.Config, moved: Iterable[str]) -> list[str]:
    """Of the names that moved, the answers store's own files, which a request writes.

    The journal SQLite keeps while it first makes the store is among them. None
    where the store is gone, which no request does.
    """
    root, files = config.library_state_dir(cfg), _answers_files(cfg)
    if not files[0].is_file():
        return []
    files += (files[0].with_name(files[0].name + "-journal"),)
    return [name for name in moved if root / name in files]


def _minted_elsewhere(cfg: config.Config, moved: Iterable[str]) -> list[str]:
    """Of the names that moved, the backup acknowledgment, where another minted it (R-2973).

    The swipe service, the menu bar app, a session and a person at a terminal
    each mint one at any time. One this rehearsal's own thread minted is not among
    them (``Acknowledgment.minted_here``), nor one that is gone, which no mint
    does. One that cannot be read names nobody, so it is never called the rehearsal's.
    """
    root, path = config.library_state_dir(cfg), session.ack_path(cfg)
    found = [name for name in moved if root / name == path]
    try:
        held = session.read_acknowledgment(cfg) if found else None
    except (CratekitError, AttributeError, KeyError, RecursionError, TypeError, ValueError):
        return found
    return found if held is not None and not held.minted_here() else []


def _by_another_verb(
    cfg: config.Config, before: StateListing, after: StateListing, moved: Iterable[str]
) -> list[str]:
    """Of the names that moved, those the session record of another verb accounts for (R-3001).

    A hand mark leaves the database as it was, so its state files alone say a swipe
    pass, or ``tag set``, ran. ONLY A RECORD HOLDING A STEP TAKEN SINCE ``before`` VOUCHES,
    under its own id: nothing notes one while a rehearsal's body runs in the
    process (:mod:`cratekit.intake.file_steps`), so none is the rehearsal's. One this thread
    wrote too does not (``SessionRecord.written_here``), nor a new one abandoned, since any
    process may abandon a dead one's. It vouches for itself; for the snapshot it took,
    a folder no capture is made over, where it holds what it held at the first step;
    for a capture its close pruned, where it is gone; and for a state file its
    steps lead from what ``before`` lists to what is there now.

    A RECORD ``before`` LISTS is one a later pass added to, finishing a stopped removal's
    files (R-3015). Its steps since are read, and it vouches for itself and the state
    files they lead, only where they account for every write of it (``file_steps.since``);
    never for a snapshot or a capture, which were there or gone before.
    """
    root, log = config.library_state_dir(cfg), config.state_path("session_log", cfg)
    was, now = ({str(one[0]): one[1:] for one in rows} for rows in (before, after))
    paths = {name: root / name for name in moved}
    logged = {path.name: name for name, path in paths.items() if path.parent == log and name in now}
    found: set[str] = set()
    steps: dict[str, dict[Any, Any]] = {}
    for file, record in rehearsal.logged_records(cfg, logged):
        # One whose detail is not as written vouches for nothing.
        with suppress(AttributeError, IndexError, KeyError, TypeError, ValueError):
            name = logged[file]
            held_before = name in was
            if (
                f"{rehearsal.slug(record.session_id)}.json" != file
                or record.written_here()
                or (record.state is session.SessionState.ABANDONED and not held_before)
                or not (stepped := (
                    file_steps.since(record, was[name], now[name]) if held_before
                    else file_steps.taken([record])
                ))
            ):
                continue
            # ALL OF IT READ BEFORE ANY OF IT VOUCHES.
            held, took = record.detail.get(file_steps.CAPTURE_KEY), Path(record.snapshot_path or "")
            inside = {name for name, path in paths.items() if path.is_relative_to(took)}
            pruned = [Path(one) for one in record.detail.get(file_steps.PRUNED_KEY) or ()]
            found.add(name)
            if not held_before:
                found |= inside if held and held == file_steps.held_in(took) else set()
                found |= {
                    name for name, path in paths.items()
                    if name not in now and any(path.is_relative_to(one) for one in pruned)
                }
            for path, taken in stepped.items():
                # A listing holds a size and a time, and no inode.
                steps.setdefault(path, {}).update(
                    {was_at and was_at[:2]: is_at and is_at[:2] for was_at, is_at in taken.items()}
                )
    return [
        name for name, path in paths.items()
        if name in found
        or rehearsal.leads(
            steps.get(locations.norm_for_compare(str(path)), {}), was.get(name), now.get(name)
        )
    ]


def assert_state_untouched(
    cfg: config.Config, before: StateListing, *, kept: Iterable[Path] = ()
) -> None:
    """Refuse when the live library state moved under a rehearsal.

    WHAT A PHONE'S REQUEST WRITES (:func:`_by_a_request`) is refused as having
    moved, never as the rehearsal's write (R-2961): a request comes at any
    time, and who wrote the store cannot be read here. An answer the rehearsal
    wrote itself moves it the same, so it is refused too. So is a backup
    acknowledgment this thread did not mint (:func:`_minted_elsewhere`, R-2973):
    STILL REFUSED, since it lets a live write through, and never said to be the
    rehearsal's. So is what another verb's own record accounts for
    (:func:`_by_another_verb`, R-3001). Any other file, and one the rehearsal
    minted, is the defect it would be. ``kept`` is the area a caller leaves, named with either.
    """
    after = state_listing(cfg)
    if after == before:
        return
    moved = sorted({str(one[0]) for one in set(before) ^ set(after)})
    requested, minted = _by_a_request(cfg, moved), _minted_elsewhere(cfg, moved)
    left = [name for name in moved if name not in requested and name not in minted]
    passed = _by_another_verb(cfg, before, after, left)
    wrote = [name for name in left if name not in passed]
    named = [f"the phones' answers store {_answers_files(cfg)[0]}"] if requested else []
    if minted:
        named.append("the backup acknowledgment" + ("" if requested else f" {session.ack_path(cfg)}"))
    if passed:
        more = f" and {len(passed) - 5} more" if len(passed) > 5 else ""
        named.append(f"the library state another verb wrote ({', '.join(passed[:5])}{more})")
    if requested or passed:
        so = "what was rehearsed may no longer be what the library holds"
        unless = (
            "no phone and no swipe command was using it" if requested
            else "nothing else was writing the library"
        )
    else:
        so, unless = "this rehearsal was not recorded", "nothing else was minting one"
    elsewhere = f"{rehearsal._and(named)} moved while the rehearsal ran" if named else ""
    kept = [str(path) for path in kept]
    area = f"; the rehearsal area is kept at {', '.join(kept)}" if kept else ""
    detail = {"changed": moved, "kept": kept}
    if wrote:
        too = f"; {elsewhere} too" if named else ""
        raise refuse(
            "internal-error",
            f"a rehearsal changed the live library state ({', '.join(wrote[:5])}), which "
            f"rehearsal code must never touch; this is a defect, report it{too}{area}",
            origin=_ORIGIN,
            detail=detail,
        )
    raise refuse(
        rehearsal.LIBRARY_MOVED,
        f"{elsewhere}, so {so}; plan again, and report it if {unless}{area}",
        remedy=Remedy.PLAN_AGAIN,
        origin=_ORIGIN,
        detail=detail,
    )


#: The name the witness had before ``rehearsal_verbs`` read it too (U1178).
_assert_state_untouched = assert_state_untouched


# The analysis folders an adopt reads


def _copy_folder(source: Path, target: Path) -> None:
    """Clone every file of one analysis folder, never a link."""
    for one in sorted(source.iterdir()):
        if one.is_file():
            rehearsal.clone(one, target / one.name)


def _listing(folder: Path) -> tuple[tuple[str, int], ...] | None:
    if not folder.is_dir():
        return None
    return tuple(sorted((one.name, one.stat().st_size) for one in folder.iterdir() if one.is_file()))


def carry_analysis(
    cfg: config.Config, area: rehearsal.Area, stored: Iterable[str]
) -> dict[str, int]:
    """Copy each named row's analysis folder from the live ``share`` into the copy's.

    ``stored`` are the rows' ``AnalysisDataPath`` values. A folder the live
    library does not hold is not made, so the copy reads it missing as live
    does; one whose stored path climbs out of the share is read unreadable by
    both. EVERY FOLDER LIVE HOLDS MUST BE ON THE COPY, FILE FOR FILE, OR THE
    REHEARSAL REFUSES rather than plan differently (U1138).
    """
    folders: dict[Path, Path] = {}
    absent = 0
    for one in stored:
        if not str(one or "").strip():
            continue
        try:
            live = analysis_store.analysis_file(cfg, str(one))
            copy = analysis_store.analysis_file(area.cfg, str(one))
        except ValueError:
            continue
        if live is None or copy is None:
            continue
        if not live.parent.is_dir():
            absent += 1
            continue
        folders.setdefault(live.parent, copy.parent)
    for live, copy in folders.items():
        _copy_folder(live, copy)
    short = sorted(
        str(live) for live, copy in folders.items() if _listing(copy) != _listing(live)
    )
    if short:
        raise refuse(
            COPY_INCOMPLETE,
            f"{len(short)} analysis folder(s) the live library holds are not on the "
            f"rehearsal's copy file for file, so a plan on it would read rekordbox's "
            f"analysis differently from the live plan and nothing was planned: "
            f"{', '.join(short[:5])}",
            remedy=Remedy.REPORT_DEFECT,
            origin=_ORIGIN,
            detail={"folders": short},
        )
    return {"analysis folders": len(folders), "analysis folders absent live": absent}


# The rehearsal


def rehearse(
    cfg: config.Config,
    run_id: str,
    verb: rehearsal_verbs.Verb,
    *,
    key: Mapping[str, str],
    body: Callable[[rehearsal.Area], tuple[str, list[str], dict[str, Any]]],
    needed: rehearsal_rule.Requirement,
    history: bool = False,
) -> dict[str, Any]:
    """Run ``body`` on a scratch area of this run's own, record it, remove the area.

    ``body`` runs with the installation state redirected into the area and
    answers the plan's digest, its lines and the facts it read back; the
    record is kept under ``key``, the verb's scope. ``history`` carries the
    session log into the area. THE AREA IS REMOVED ON SUCCESS AND ON FAILURE,
    read after and named when the removal left it; NOTHING LIVE IS WRITTEN, witnessed before and after.
    """
    before = rehearsal.witness(cfg, ())
    state_before = state_listing(cfg)
    area = rehearsal.open_area(cfg, run_id, history=history)
    try:
        with rehearsal.redirected(area):
            session.assert_backup_acknowledged(area.cfg)
            digest, plan, done = body(area)
        sizes = copied(area)
    except CratekitError as exc:
        left = _removed_unmoved(cfg, area, before, state_before)
        inner = exc.cause
        raise refuse(
            inner.reason,
            f"{inner.message}; {removal_said(left)} and nothing in the library was written",
            remedy=inner.remediation.remedy,
            steps=inner.remediation.steps,
            origin=_ORIGIN,
            detail={**dict(inner.detail), "rehearsal_area_removed": left["area removed"]},
            inner=inner,
        ) from exc
    except Exception as exc:
        left = _removed_unmoved(cfg, area, before, state_before)
        raise refuse(
            "internal-error",
            f"the rehearsal failed ({type(exc).__name__}: {exc}); {removal_said(left)} and "
            f"nothing in the library was written",
            remedy=Remedy.REPORT_DEFECT,
            origin=_ORIGIN,
            detail={"rehearsal_area_removed": left["area removed"]},
        ) from exc
    gone = _removed_unmoved(cfg, area, before, state_before)
    kept: dict[str, Any] = {"run": area.run_id, **done, "copied": sizes, **gone, **needed.facts()}
    recorded = rehearsal.record(
        run_id, verb=verb.name, key=key, digest=digest, plan=list(plan), facts=kept,
        fingerprint=needed.fingerprint,
    )
    return {**kept, "verdict": "rehearsed", "plan_digest": digest, "record": str(recorded)}


def _removed(area: rehearsal.Area) -> dict[str, Any]:
    """Remove the area and say what is true after: READ, NEVER ASSUMED, since the
    removal ignores errors (review rounds one and two)."""
    rehearsal.remove(area)
    if area_removed(area):
        return {"area removed": True}
    return {"area removed": False, "area left": [str(path) for path in area.paths]}


def _removed_unmoved(
    cfg: config.Config, area: rehearsal.Area, before: rehearsal.Witness,
    state_before: StateListing,
) -> dict[str, Any]:
    """Remove the area a rehearsal ran in, passed or failed, prove the live library
    unmoved, any area the removal left named by the refusal, and say what is left."""
    gone = _removed(area)
    left = [Path(one) for one in gone.get("area left", ())]
    rehearsal.assert_untouched(before, kept=left)
    assert_state_untouched(cfg, state_before, kept=left)
    return gone


def removal_said(kept: Mapping[str, Any]) -> str:
    """What the screen says of the area: removed, or left and where, as read after."""
    if kept.get("area removed"):
        return "the rehearsal area was removed"
    return f"the rehearsal area could not be removed and is left at {', '.join(kept.get('area left') or ())}"


def area_removed(area: rehearsal.Area) -> bool:
    """Whether both halves of ``area`` are gone, as a test and a record read it."""
    return not any(path.exists() for path in area.paths)


__all__ = [
    "COPY_INCOMPLETE", "LINES_SHOWN", "VERDICT_EQUAL", "VERDICT_NONE", "VERDICT_WRITES",
    "area_removed", "assert_may_apply", "assert_state_untouched", "removal_said", "carry_analysis", "copied", "copied_sentence",
    "facts", "megabytes", "reading_live_music", "rehearse", "state_listing", "verdict",
]
