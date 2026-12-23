"""An account playlist read whole, or a refusal because it was served stale (R-2939, R-2966).

Right after a change the provider can serve a playlist from before it, short of
the count it declares. A track missing from that read is still on the playlist,
so no reader may call it taken off, plan an add from it, or remove a playlist on
it. Each reads here, and a stale read refuses naming the reader's own retry.

A PLAYLIST SHORT ONLY OF TRACKS THE PROVIDER WITHHOLDS IS NOT STALE and reads as
the adapter reads it.

Layer: modules.
"""

from __future__ import annotations

from collections.abc import Sequence

from cratekit.acquire import listing
from cratekit.core.cause import Scope, refuse
from cratekit.core.exit_codes import Remedy
from cratekit.modules.outbound.service import PlaylistListing, RemoteAccount


def listed(
    account: RemoteAccount, playlist_id: str, name: str, again: str, *, origin: Sequence[str]
) -> PlaylistListing:
    """The playlist's listing, read now, or a refusal when it was served stale.

    ``again`` is the caller's retry, as ``run crate label heard again``.
    """
    served = account.playlist_listing(playlist_id)
    if served.stale:
        way_on = f"wait a few minutes, then {again}"
        raise refuse(
            "label-playlist-unreadable",
            f"the playlist {name!r} was served stale: it declares {served.declared} track(s) "
            f"and served {served.listed}, and a read from further on does not agree with "
            f"them, so they are from before a recent change; no track is read as taken off it "
            f"and nothing was written from that read; {way_on}",
            # RETRYABLE, or a job whose items it failed could not be resumed as it says.
            remedy=Remedy.RETRY_LATER,
            steps=(way_on,),
            retryable=True,
            scope=Scope.RUN,
            origin=origin,
            detail={
                "playlist": playlist_id, "problem": listing.READ_STALE,
                "declared": served.declared, "listed": served.listed,
            },
        )
    return served


def whole(
    account: RemoteAccount, playlist_id: str, name: str, again: str, *, origin: Sequence[str]
) -> tuple[str, ...]:
    """The playlist's tracks in order, or :func:`listed`'s refusal.

    The tracks are the ones the listing remembered, so a whole playlist asks
    nothing more, and one the account already remembers from such a listing, or
    made itself, is not listed again: a second read could be served from before
    this run's own additions.
    """
    if not account.remembers(playlist_id):
        listed(account, playlist_id, name, again, origin=origin)
    return tuple(account.playlist_tracks(playlist_id))


__all__ = ["listed", "whole"]
