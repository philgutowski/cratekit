"""One add to an account playlist, split into what landed, what was refused and what is not known (R-2941).

``add_tracks`` answers the asked tracks the playlist holds. One it leaves out was
refused only when the playlist was read back right after the add; read back from
before it, whether the track landed is not known. A track recorded as refused is
never asked for again, so every caller that records one splits its answer here.

Layer: modules.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from cratekit.core.cause import CratekitError, Scope, refuse
from cratekit.core.exit_codes import Remedy
from cratekit.modules.outbound.service import RemoteAccount

#: What a cause over such a track carries as its ``problem``.
UNCONFIRMED = "unconfirmed"


@dataclass(frozen=True, slots=True)
class Added:
    """What one add came to, each asked track in one of the three, in the order asked."""

    landed: tuple[str, ...] = ()
    #: The provider would not add it: neither its answer nor a right read back holds it.
    refused: tuple[str, ...] = ()
    #: No answer named it and the read back was served stale, so it may be there.
    unconfirmed: tuple[str, ...] = ()


def add(account: RemoteAccount, playlist_id: str, asked: Sequence[str]) -> Added:
    """Add ``asked`` to the playlist and say what became of each."""
    held = {str(one) for one in account.add_tracks(playlist_id, tuple(asked))}
    left = [one for one in asked if one not in held]
    unknown = set(account.unconfirmed(playlist_id)) if left else set()
    return Added(
        landed=tuple(one for one in asked if one in held),
        refused=tuple(one for one in left if one not in unknown),
        unconfirmed=tuple(one for one in left if one in unknown),
    )


def tally(done: Any, name: str, came: Added) -> None:
    """Count one add to the playlist ``name`` into what an apply did, by outcome."""
    done.added[name] = done.added.get(name, 0) + len(came.landed)
    if came.refused:
        done.refused[name] = done.refused.get(name, 0) + len(came.refused)
    if came.unconfirmed:
        done.unconfirmed[name] = done.unconfirmed.get(name, 0) + len(came.unconfirmed)


def said(counts: Iterable[int], where: str, again: str) -> str:
    """The one sentence over tracks left unconfirmed, ``again`` the command that settles them."""
    return (
        f"whether {sum(counts)} track(s) were added to {where} is not known: the provider's "
        f"answer did not name them and it served the playlist from before the add, so they are "
        f"recorded neither as added nor as refused; wait a few minutes, then {again}, which "
        f"adds only what is not there"
    )


def not_known(track: str, playlist: str, again: str) -> CratekitError:
    """The cause of a job's item whose track was left unconfirmed, for the resume to settle."""
    way_on = f"wait a few minutes, then {again}"
    return refuse(
        "unavailable-transient",
        f"the provider's answer did not name the track {track} and it served the playlist "
        f"{playlist} from before the add, so whether it was added is not known and it is "
        f"recorded neither as added nor as refused; {way_on}",
        remedy=Remedy.RETRY_LATER,
        steps=(way_on,),
        retryable=True,
        scope=Scope.ITEM,
        origin=("outbound", "account"),
        detail={"playlist": playlist, "track": track, "problem": UNCONFIRMED},
    )


__all__ = ["UNCONFIRMED", "Added", "add", "not_known", "said", "tally"]
