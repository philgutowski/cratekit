"""Taking the heart off each favourite a dislike removed (U1002).

``swipe apply`` records each version a dislike took out of the collection, and
whether it was a favourite when it left (:func:`cratekit.swipe.store.off_account`),
read as ``sync favorites`` reads one, Pink, Blue or Purple or a member of All Favorites, and
kept by no other favourite of the same name (:func:`cratekit.swipe.apply.favourites_among`). Its
heart on the account then goes too, at the next attended sync (decision 11 of
the swipe app, #1148), so the account keeps no favourite the library gave up.

ONLY THOSE VERSIONS. A version that was no favourite, or one recorded before
this unit marked favourites, plans nothing, and no other heart is ever planned:
``sync favorites`` stays add only.

THE HEARTS ARE READ WHOLE OR LEFT, through ``intake``'s own reader of the
account's favourites. A listing the provider would not serve, or one short of
the count it declares by more than the provider withholds, is left and named,
and no version settles while it is, so the next pass reads it again. One short
only by what the provider withholds is read whole by ``sync removed``'s own
rule (U1038, :func:`cratekit.sync.removed.withheld_only`), since a heart the
provider will not serve is not one the account shows.

WHICH HEART, by :func:`cratekit.swipe.unlist.matched`, the playlist removal's
three tests in order: the provider id, a lone ISRC, a lone folded artist and
full title that no ISRC contradicts. Two candidates is a doubt: the heart stays
and the plan says so.

THE PLAN READS AND WRITES NOTHING. Its digest binds the explicit gate. The apply
reserves each heart in the outbound ledger before the call, the one record the
client takes as vouching for taking a heart off, and records what the account
said, releasing the reservation either way. One heart at most is ever taken
off for a version: once one is, the version is not matched again, since a
heart there now was put back by a person or is another release's. Two
versions matching one heart take it off once.

A FAVOURITE THE LIBRARY KEEPS UNDER THE SAME NAME keeps the heart: ``swipe apply``
records such a version as no favourite. A heart taken off also leaves the
ledger's recorded hearts, so should another favourite still match it, the next
``sync favorites`` hearts it again rather than reading it as hearted already.

Layer: swipe. It opens no database and calls no account itself; the verb hands
it the read and the client.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any

from cratekit.core import config
from cratekit.core.cause import CratekitError, refuse
from cratekit.intake import cli as intake_cli
from cratekit.modules.outbound import ledger
from cratekit.modules.outbound.service import RemoteAccount
from cratekit.swipe import store, unlist
from cratekit.sync import playlists, removed

_ORIGIN = ("swipe", "unheart")

#: The name the hearts are read and shown under.
HEARTS = "the account's favourites"

#: What a step does to one version's heart.
TAKE = unlist.TAKE
LEFT = unlist.LEFT

#: Why a version's heart is left when one was taken off for it before: the heart
#: there now was put back by a person, or is another release's.
PUT_BACK = (
    "a heart was taken off before for this dislike, so no other is taken for it; one "
    "there now was put back by a person"
)
#: Why a version's heart is left when an earlier version of this pass takes it.
TAKEN_ALREADY = "an earlier disliked favourite of this pass takes this heart off"


@dataclass(frozen=True, slots=True)
class Step:
    """What the plan does about one version's heart."""

    version: unlist.Version
    action: str
    heart: str = ""
    why: str = ""


@dataclass(frozen=True, slots=True)
class Plan(unlist.Taking):
    """Every step, the hearts' read when it was left, and the versions an apply settles."""

    steps: tuple[Step, ...] = ()
    left: unlist.Read | None = None
    settles: tuple[int, ...] = ()
    queued: int = 0

    def identity(self) -> dict[str, Any]:
        """What the digest covers: every step, the read left, every settlement."""
        return {
            "kind": "swipe.unheart",
            "steps": [
                [one.version.arrival, one.action, one.heart, one.why] for one in self.steps
            ],
            "left": [self.left.state, self.left.why] if self.left is not None else None,
            "settles": sorted(self.settles),
        }


@dataclass
class Unhearted:
    """What an apply took off, for the report and a failure part way."""

    taken: list[str] = field(default_factory=list)
    settled: tuple[int, ...] = ()


def queued(
    records: Sequence[store.OffAccount], settled: Iterable[int]
) -> tuple[store.OffAccount, ...]:
    """Every recorded favourite no pass settled the heart of, in arrival order."""
    done = frozenset(settled)
    return tuple(one for one in records if one.favourite and one.arrival not in done)


def read(found: Any) -> unlist.Read:
    """The account's hearts through ``intake``'s reader, or why they are left."""
    try:
        frozen, short = intake_cli.list_favorites(found)
    except CratekitError as exc:
        if exc.cause.reason not in playlists.PER_PLAYLIST_REASONS:
            raise
        return unlist.Read("", HEARTS, unlist.UNREADABLE, exc.cause.message)
    if short is not None and not removed.withheld_only(short):
        return unlist.Read(
            "", HEARTS, unlist.SHORT,
            f"the provider listed fewer hearts than it counts ({short.summary()}), and not "
            f"only by hearts it withholds, so a heart past the cut cannot be told from one "
            f"the account does not hold",
        )
    return unlist.Read(
        "", HEARTS, unlist.READ, "" if short is None else (
            f"{short.summary()}; read whole, since a heart the provider will not serve "
            f"is not one the account shows"
        ),
        tracks={str(ref): intake_cli.thawed(one) for ref, one in frozen.items()},
    )


def plan(
    waiting: Sequence[unlist.Version],
    hearts: unlist.Read,
    *,
    removed_before: Callable[[int], Sequence[str]] = lambda _arrival: (),
) -> Plan:
    """Each waiting version against the hearts read whole; nothing settles when they were left.

    ``removed_before`` is the hearts the ledger records as taken off for an arrival.
    """
    if not hearts.whole:
        return Plan(left=hearts, queued=len(waiting))
    steps: list[Step] = []
    taking: set[str] = set()
    for version in waiting:
        # ONE HEART PER DISLIKE, EVER: a version that had one taken off is not
        # matched again, so a rerun after a failure never takes a second.
        if removed_before(version.arrival):
            steps.append(Step(version, LEFT, why=PUT_BACK))
            continue
        take, why = unlist.matched(version, hearts.tracks)
        if take and take[0] in taking:
            steps.append(Step(version, LEFT, heart=take[0], why=TAKEN_ALREADY))
        elif take:
            taking.add(take[0])
            steps.append(Step(version, TAKE, heart=take[0]))
        elif why:
            steps.append(Step(version, LEFT, why=why.replace("listed tracks", "hearts")))
    return Plan(
        steps=tuple(steps),
        settles=tuple(one.arrival for one in waiting),
        queued=len(waiting),
    )


def apply(
    cfg: config.Config, account: RemoteAccount, planned: Plan, done: Unhearted
) -> Unhearted:
    """Take each planned heart off, reserving it first and recording what landed, into ``done``.

    ``done`` is the caller's, so a raise part way leaves in it what came off.
    The versions settle only once every planned heart is off.
    """
    for step in planned.takes:
        ledger.reserve_heart_removal(cfg, step.version.arrival, step.heart)
        gone = False
        try:
            gone = account.remove_heart(step.heart) is True
        finally:
            ledger.record_heart_removal(cfg, step.version.arrival, step.heart, gone=gone)
        if not gone:
            raise refuse(
                "internal-error",
                f"the account answered the removal of the heart on {step.heart} without "
                f"saying it is off, so it is not recorded as taken off and no disliked "
                f"favourite is settled",
                origin=_ORIGIN,
                detail={"heart": step.heart, "arrival": step.version.arrival},
            )
        done.taken.append(step.heart)
    ledger.settle_hearts(cfg, planned.settles)
    done.settled = planned.settles
    return done


def payload(planned: Plan, digest: Callable[[Any], str]) -> dict[str, Any]:
    """The ``plan/1`` payload the gate is asked over: one item per version, and the read left.

    ``digest`` is the CLI layer's, handed in so this module imports nothing from it.
    """
    items: list[dict[str, Any]] = []
    if planned.left is not None:
        items.append({"id": "", "kind": "hearts", "name": HEARTS, "action": LEFT,
                      "state": planned.left.state, "why": planned.left.why})
    for step in planned.steps:
        item = {
            "id": step.heart, "kind": "heart", "arrival": step.version.arrival,
            "artist": step.version.artist, "title": step.version.title, "action": step.action,
        }
        if step.action != TAKE:
            item["why"] = step.why
        items.append(item)
    return {
        "digest": digest(planned.identity()),
        "items": items,
        "totals": {
            "count": len(items),
            "queued": planned.queued,
            "take_off": len(planned.takes),
            "settles": len(planned.settles),
            "writes": planned.writes,
        },
        "chunk": None,
    }


def shown(planned: Plan) -> dict[str, Any]:
    """What the gate screen says: each heart taken off, each doubt, and the read left."""
    said: dict[str, Any] = {
        "take the heart off": [one.version.said() for one in planned.takes]
        or "nothing: the account hearts no disliked favourite",
        "removes only": (
            "the heart on a favourite a dislike took out of the collection; never another "
            "heart, a playlist, or anything in the library"
        ),
    }
    kept = [f"{one.version.said()}: {one.why}" for one in planned.steps if one.action != TAKE]
    if kept:
        said["heart left"] = kept
    if planned.left is not None:
        said["left alone"] = {HEARTS: planned.left.why}
        said["settles"] = (
            "nothing: while the hearts cannot be read whole, every disliked favourite is "
            "asked about again at the next pass"
        )
    return said


__all__ = [
    "HEARTS", "LEFT", "PUT_BACK", "Plan", "Step", "TAKE", "TAKEN_ALREADY", "Unhearted", "apply", "payload",
    "plan", "queued", "read", "shown",
]
