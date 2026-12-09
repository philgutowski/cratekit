"""``sync.unmark``: let go what a pass took, and put back a title a mark wrote, behind one gate (R-838).

SINCE U242 A MARK IS A TAKEN ENTRY, not a title, so undoing one is a release
in the record and nothing on the account. The title rule below still holds for
legacy prefix marks and for ``crate sync strip``'s renames (``--pass
prefix-strip``).

THE RECORD SAYS WHAT A PASS MARKED, AND NOTHING ELSE DOES, since a title cannot
say who wrote a prefix. A playlist the record does not hold under the named
pass is never planned, and naming one with ``--playlist`` is refused.

ONLY THE TITLE THE MARK WROTE IS PUT BACK. A title changed since is somebody's
later decision and is listed and left, as is a playlist no longer listed.

THE PASS IS NAMED, NOT FOUND, by its name or the intake file ``sync mark`` was
handed. A name with no mark is a gated plan of nothing, decided before the
account is listed.

The plan is shown first, and the apply rechecks each title against a fresh
listing. IDEMPOTENT BY THE RECORD: each landed rename is stamped as it lands,
so a second run plans nothing without listing the account.

A PLAYLIST LET GO LEAVES THE LEFTOVERS LOG (U1088): its entries go once it is
put back or released, and a log that cannot be read refuses before the first
write, as the record does.

Layer: modules. The builder's parameters are unannotated so this file does not
import the CLI registry (KTD23).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from cratekit.cli.output import Envelope, digest_of
from cratekit.core.cause import CratekitError, Outcome, Scope, refuse
from cratekit.intake import land_cli
from cratekit.sync import cli as sync_cli
from cratekit.sync import leftovers, mark_cli, mark_record, marks, playlists

_ORIGIN = ("sync.unmark",)

#: What a planned item carries, and what the apply turns it into.
UNMARK = "unmark"
UNMARKED = "unmarked"
SKIP = mark_cli.SKIP

#: Why a playlist the pass marked is not planned, one word each.
ALREADY_UNMARKED = "already-unmarked"
NOT_LISTED = mark_cli.NOT_LISTED
RENAMED_SINCE = "renamed-since-mark"
#: A later pass marked the playlist again, so only that pass's unmark takes it off.
MARKED_AGAIN = "marked-again"
#: Why a planned playlist was not renamed after all: the recheck.
CHANGED_SINCE = mark_cli.CHANGED_SINCE
#: A taken playlist with no title to change, where the release is the whole undo.
RELEASE = "release"
RELEASED = "released"

#: What the gate screen and the warning say about a pass the record has no mark of.
NO_MARK_SAID = (
    "the mark record holds no playlist this pass took or renamed on this library, "
    "so there is nothing to let go or put back"
)


def build_unmark(parser, entry) -> None:
    del entry
    parser.add_argument(
        "--pass",
        required=True,
        dest="pass_name",
        metavar="PASS",
        help=(
            "the pass whose marks to take off: its name, <run>_synced, or the "
            "intake file crate sync mark was given"
        ),
    )
    parser.add_argument(
        "--playlist",
        action="append",
        default=[],
        metavar="ID",
        help="only this playlist the pass marked, by its account identifier; repeatable",
    )
    parser.set_defaults(_handler=sync_unmark)


def _blocked(message: str, *steps: str, **detail: Any) -> CratekitError:
    return marks.blocked(_ORIGIN, message, *steps, **detail)


def _pass_name(given: str) -> str:
    """The pass's name, read off an intake file's name when one was given."""
    name = land_cli.unretired_name(Path(given).name)
    if name.endswith(land_cli.INTAKE_SUFFIX):
        name = name[: -len(land_cli.INTAKE_SUFFIX)]
    if not name:
        raise _blocked(
            f"{given!r} names no pass, so there is no mark to put back",
            "pass the name crate intake missing --run printed, or the intake file "
            "crate sync mark was given",
            given=given,
        )
    return name


def _narrowed(
    found: tuple[mark_record.Marked, ...], named: list[str], name: str, took: frozenset[str]
) -> tuple[mark_record.Marked, ...]:
    """``--playlist`` narrows and never widens, and refuses what the pass did not mark."""
    if not named:
        return found
    held = {entry.playlist_id for entry in found} | took
    strangers = [identity for identity in dict.fromkeys(named) if identity not in held]
    if strangers:
        raise _blocked(
            f"pass {name} did not mark {', '.join(strangers)}, so this verb will not "
            f"let it go or rename it, whatever its title says",
            "name only playlists the pass marked, or leave --playlist out",
            not_marked=strangers,
            pass_name=name,
        )
    narrowed = set(named)
    return tuple(entry for entry in found if entry.playlist_id in narrowed)


def _later(entry: mark_record.Marked, every: tuple[mark_record.Marked, ...]) -> str:
    """The pass that marked the same playlist after ``entry``'s did, or ``""``.

    The record's timestamps share one zone and clock, so they order as text.
    OF THE SAME KIND ONLY, since a strip's rename is not a pass marking again
    and the earlier mark is still decided by the title.
    """
    later = [
        other.pass_name
        for other in every
        if other.playlist_id == entry.playlist_id
        and other.pass_name != entry.pass_name
        and other.of_the_prefix == entry.of_the_prefix
        and other.marked > entry.marked
    ]
    return later[-1] if later else ""


def _item(
    entry: mark_record.Marked,
    listed: dict[str, str] | None,
    every: tuple[mark_record.Marked, ...],
) -> dict[str, Any]:
    """One playlist the pass marked, decided against the account's titles now.

    ``listed`` is ``None`` only when every mark is already put back or superseded.
    """
    current = None if listed is None else listed.get(entry.playlist_id)
    base: dict[str, Any] = {
        "id": entry.playlist_id,
        "name": current or "",
        "marked_as": entry.to,
        "to": entry.name,
    }
    if entry.unmarked:
        return {
            **base,
            "action": SKIP,
            "reason": ALREADY_UNMARKED,
            "why": f"an unmark already put its title back or let it go, {entry.unmarked}",
        }
    later = _later(entry, every)
    if later:
        return {
            **base,
            "action": SKIP,
            "reason": MARKED_AGAIN,
            "why": (
                f"pass {later} marked it again after this one did, so the title "
                f"is that pass's to put back"
            ),
        }
    if current is None:
        return {
            **base,
            "action": SKIP,
            "reason": NOT_LISTED,
            "why": "the account no longer lists it, so there is no title to put back",
        }
    if current == entry.name:
        # PUT BACK ALREADY, by hand or by an unmark whose stamp did not land.
        return {
            **base,
            "action": SKIP,
            "reason": ALREADY_UNMARKED,
            "why": "its title is already the one it had before the mark",
        }
    if current != entry.to:
        how = (
            "still carries the prefix under another title"
            if playlists.is_swept_name(current)
            else "no longer carries the prefix"
        )
        return {
            **base,
            "action": SKIP,
            "reason": RENAMED_SINCE,
            "why": (
                f"it was retitled since the mark wrote {entry.to!r} and {how}, "
                f"so the later title is left as it is"
            ),
        }
    return {**base, "action": UNMARK}


def _with_taken(
    item: dict[str, Any] | None, identity: str, held: mark_record.Taken | None
) -> dict[str, Any]:
    """One playlist of the pass: its title's undo and its taken entry's, as one item (U242).

    ``item`` is the title's decision or ``None``; ``held`` is the pass's taken
    entry or ``None``. A title put back lets its entry go too; a held entry
    with no title to put back is a release alone.

    A TITLE STILL CARRYING A PREFIX THIS PASS DOES NOT OWN IS LEFT ALONE, since
    releasing it would say it is no longer taken while its title says it is.
    """
    taken_held = held is not None and held.held
    if item is not None and item["action"] == UNMARK:
        return {**item, "release": taken_held}
    if (
        item is not None
        and item["action"] == SKIP
        and (
            item.get("reason") == MARKED_AGAIN
            or (item.get("reason") == RENAMED_SINCE and playlists.is_swept_name(item.get("name")))
        )
    ):
        return {**item, "release": False}
    if taken_held:
        return {
            "id": identity,
            "name": (item or {}).get("name") or held.name,
            "marked_as": (item or {}).get("marked_as", ""),
            "to": (item or {}).get("to", ""),
            "action": RELEASE,
            "release": True,
            "why": "Cratekit holds it as taken under this pass, and lets it go; no title changes",
        }
    if item is not None:
        return {**item, "release": False}
    return {
        "id": identity,
        "name": held.name if held is not None else "",
        "marked_as": "",
        "to": "",
        "action": SKIP,
        "reason": ALREADY_UNMARKED,
        "release": False,
        "why": f"an unmark already let it go, {held.released if held is not None else ''}",
    }


def _payload(items: list[dict[str, Any]], *, name: str) -> dict[str, Any]:
    identity: dict[str, Any] = {
        "kind": "sync-unmark",
        "pass": name,
        "unmarks": sorted(
            (item["id"], item["marked_as"], item["to"])
            for item in items
            if item["action"] == UNMARK
        ),
    }
    releases = sorted(item["id"] for item in items if item.get("release"))
    if releases:
        # LEFT OUT WHEN NONE, so a legacy pass's digest is unchanged.
        identity["releases"] = releases
    return {
        "digest": digest_of(identity),
        "items": items,
        "totals": {
            "count": len(items),
            UNMARK: sum(1 for item in items if item["action"] == UNMARK),
            RELEASE: sum(1 for item in items if item["action"] == RELEASE),
            SKIP: sum(1 for item in items if item["action"] == SKIP),
        },
        "chunk": None,
    }


def _shown(payload: dict[str, Any], *, name: str, passes: tuple[str, ...]) -> dict[str, Any]:
    """What the gate screen puts in front of the person, one line per fact."""
    shown: dict[str, Any] = {
        "pass": name,
        "put back on the account": [
            f"{item['marked_as']} -> {item['to']}"
            for item in payload["items"]
            if item["action"] == UNMARK
        ],
        "no longer held as taken": [
            item["name"] or item["id"] for item in payload["items"] if item.get("release")
        ],
        "left alone": [
            f"{item['name'] or item['marked_as']}: {item['why']}"
            for item in payload["items"]
            if item["action"] == SKIP
        ],
    }
    if not payload["items"]:
        shown["nothing to put back"] = NO_MARK_SAID
        shown["passes the record holds"] = list(passes)
    return shown


def _failed_part_way(
    exc: Exception,
    landed: list[str],
    titles: dict[str, str],
    planned: list[str],
    released: list[str] | None = None,
) -> CratekitError:
    """The failure, naming what was already put back.

    An account refusal keeps its reason and remedy; anything else is this
    build's own defect.
    """
    back = [titles.get(identity, identity) for identity in landed]
    said = (
        f"{len(back)} playlist(s) had their title put back before this failed: "
        + ", ".join(back)
        if back
        else "no playlist had its title put back before this failed"
    )
    if released:
        said += (
            f", and {len(released)} playlist(s) were let go, no longer held as taken: "
            + ", ".join(released)
        )
    detail = {
        "unmarked": list(landed),
        "still_marked": [identity for identity in planned if identity not in landed],
        "released": list(released or ()),
    }
    again = "run crate sync unmark again; a playlist already put back is skipped"
    if isinstance(exc, CratekitError):
        cause = exc.cause
        return refuse(
            cause.reason,
            f"{said}. {cause.message}",
            remedy=cause.remediation.remedy,
            steps=(*cause.remediation.steps, again),
            scope=Scope.SOURCE,
            retryable=cause.retryable,
            origin=_ORIGIN,
            detail={**dict(cause.detail), **detail},
            inner=cause,
        )
    return refuse(
        "internal-error",
        f"{said}. The unmark step failed in a way this build does not expect "
        f"({type(exc).__name__}: {exc})",
        scope=Scope.SOURCE,
        origin=_ORIGIN,
        detail={**detail, "kind": type(exc).__name__},
    )


def sync_unmark(ctx) -> Envelope:
    cfg = sync_cli._load()
    name = _pass_name(str(ctx.args.pass_name))
    record = mark_record.MarkRecord(cfg)
    # THE RECORD FIRST, before the account is listed or a credential asked for.
    every = record.all()
    taken = record.taken()
    # A PLAYLIST THE MIGRATION FOUND PREFIXED IS NO PASS'S, and once stripped
    # only its entry keeps it from being offered as new, so no unmark releases one.
    took = frozenset(
        identity
        for identity, entry in taken.items()
        if entry.by == name and entry.how != mark_record.FOUND_PREFIXED
    )
    named = list(ctx.args.playlist or ())
    found = _narrowed(
        tuple(entry for entry in every if entry.pass_name == name), named, name, took
    )
    if named:
        took = took & set(named)
    standing = [entry for entry in found if not entry.unmarked and not _later(entry, every)]
    catalogue_found = None
    listed: dict[str, str] | None = None
    if standing:
        from cratekit.label import catalogue

        catalogue_found = catalogue.resolve(cfg)
        listed = playlists.account_names(catalogue_found)

    titles = {entry.playlist_id: _item(entry, listed, every) for entry in found}
    order = list(dict.fromkeys([*(entry.playlist_id for entry in found), *sorted(took)]))
    items = [
        _with_taken(titles.get(identity), identity, taken.get(identity) if identity in took else None)
        for identity in order
    ]
    payload = _payload(items, name=name)
    option = ctx.gate.require(
        ctx.entry.gates[0],
        digest=payload["digest"],
        context=_shown(
            payload,
            name=name,
            passes=()
            if items
            else tuple(
                dict.fromkeys(
                    [
                        *(e.pass_name for e in every),
                        *(
                            e.by
                            for e in taken.values()
                            if e.how != mark_record.FOUND_PREFIXED
                        ),
                    ]
                )
            ),
        ),
    )
    if not items:
        return ctx.envelope(
            data=payload,
            outcome=Outcome.NO_OP,
            warnings=[{"code": "sync-unmark-no-mark", "message": f"{name}: {NO_MARK_SAID}"}],
        )
    by_id = {entry.playlist_id: entry for entry in found}
    planned = [item["id"] for item in items if item["action"] == UNMARK]
    letting = [item["id"] for item in items if item["action"] == RELEASE]
    if option != "apply" or not (planned or letting):
        return ctx.envelope(data=payload, outcome=Outcome.NO_OP)

    # THE RECORD IS LOCKABLE BEFORE THE FIRST WRITE, so a stamp that cannot
    # land refuses while nothing has changed.
    record.ready()
    # SO IS THE LEFTOVERS LOG (U1088): a playlist let go keeps no entry there.
    log = leftovers.LeftoversLog(cfg)
    log.read()
    titles_put = {identity: by_id[identity].to for identity in planned}
    landed: list[str] = []
    changed: list[str] = []
    released: list[str] = []
    try:
        # THE RELEASES FIRST, since they write nothing on the account and a
        # failing provider cannot then leave one undone.
        for identity in letting:
            record.release(name, identity)
            released.append(identity)
            # THE PASS'S LEGACY MARK IS STAMPED WITH IT, or the next migration
            # or strip would take it again.
            if identity in by_id and not by_id[identity].unmarked:
                record.record_unmarked(name, identity)
        if planned:
            from cratekit.modules.outbound import account

            remote = account.resolve(cfg)
            # THE RECHECK, against a listing taken after the answer, read once.
            now = playlists.account_names(catalogue_found)
            for identity in planned:
                entry = by_id[identity]
                if now.get(identity) != entry.to:
                    changed.append(identity)
                    continue
                remote.rename_playlist(identity, entry.name)
                landed.append(identity)
                record.record_unmarked(name, identity)
                if identity in took and taken[identity].held:
                    record.release(name, identity)
                    released.append(identity)
        if landed or released:
            log.drop_playlists([*landed, *released])
    except Exception as exc:
        raise _failed_part_way(exc, landed, titles_put, planned, released) from exc

    done: list[dict[str, Any]] = []
    warnings: list[dict[str, str]] = []
    for item in items:
        if item["id"] in landed:
            done.append({**item, "action": UNMARKED})
        elif item["id"] in changed:
            done.append(
                {
                    **item,
                    "action": SKIP,
                    "reason": CHANGED_SINCE,
                    "why": (
                        "the account lists it under another title, or not at all, "
                        "since the plan was shown, so it was not renamed and stays taken"
                    ),
                }
            )
            warnings.append(
                {
                    "code": "sync-unmark-changed-since-plan",
                    "message": f"{item['marked_as']} changed on the account since the "
                    f"plan was shown and was not renamed",
                }
            )
        elif item["id"] in released:
            done.append({**item, "action": RELEASED})
        else:
            done.append(item)
    totals = {
        "count": len(done),
        UNMARKED: len(landed),
        RELEASED: sum(1 for item in done if item["action"] == RELEASED),
        SKIP: sum(1 for item in done if item["action"] == SKIP),
    }
    return ctx.envelope(
        data={**payload, "items": done, "totals": totals},
        outcome=Outcome.OK if (landed or released) else Outcome.NO_OP,
        warnings=warnings,
    )


__all__ = ["build_unmark", "sync_unmark"]
