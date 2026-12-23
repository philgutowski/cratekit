"""The rows of a tracklist ``export set`` already put on its playlist (U1166).

``intake missing --list`` over a tracklist that ``export set`` has made a
playlist from offers only the rows that set left out. A missing row is matched
as the set's own rerun matches it (:func:`.set_match.match_rows`, then
:func:`.sets.plan_set`, the one ledger lookup and playlist read), and is passed
over ONLY when the track it matches is one the outbound ledger records the set
as having added AND the playlist holds now. A track a person took off, one the
provider refused, and a row matched to nothing are offered as before; a
tracklist with no recorded set asks nothing of the account.

One difference from the set's own match: a row's OPEN review item does not
leave it out here, since an item opened for a row the set had matched is what
this closes, by :func:`close` once nothing can refuse. It is answered accepted with the matched track, and only when
that track is one of the candidates it offers, so the set's next run reads
the row as the same track rather than as waiting. A rejected or stalled answer
still leaves the row out and offered as now.

THE LEDGER IS READ, NEVER WRITTEN.

Layer: modules.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace

from cratekit.acquire import match
from cratekit.core import config, review
from cratekit.core.cause import CratekitError, refuse
from cratekit.core.exit_codes import Remedy
from cratekit.export.set_common import _SET, _Deferred, set_name
from cratekit.export.set_match import match_rows
from cratekit.intake import candidates
from cratekit.modules.outbound import ledger, sets

#: The actor an item closed here carries.
ACTOR = "intake missing"

#: How a listing whose set playlist was served stale is run again (R-2966).
AGAIN = "run crate intake missing again"


@dataclass(frozen=True, slots=True)
class OnSet:
    """What the recorded set of a tracklist said about its missing rows."""

    #: The set playlist's name, as recorded and looked up.
    name: str
    #: Whether the ledger records a playlist under it.
    recorded: bool = False
    #: The rows passed over, each with the track the set holds for it.
    skipped: tuple[tuple[match.Wanted, str], ...] = ()
    #: The open review items closed as answered by that track.
    closed: tuple[str, ...] = ()
    #: Open items left open: the matched track is not a candidate they offer.
    left_open: tuple[str, ...] = ()

    def rest(self, missing: Sequence[match.Wanted]) -> list[match.Wanted]:
        """``missing`` without the rows passed over, in order."""
        passed = {id(one) for one, _track in self.skipped}
        return [one for one in missing if id(one) not in passed]


def _playlist_unread(name: str, remote_id: str, exc: Exception) -> CratekitError:
    return refuse(
        "unavailable-transient",
        f"the set playlist {remote_id} recorded under {name!r} could not be read on the "
        f"account ({exc}), so no row could be told from one the set already holds; "
        f"nothing was offered and no list was written",
        remedy=Remedy.RETRY_LATER,
        steps=("run it again later",),
        origin=_SET,
        detail={"name": name, "playlist_id": remote_id},
    )


def close(cfg: config.Config, found: OnSet) -> OnSet:
    """Answer each skipped row's open item with its track, where the item offers it.

    THE CALLER'S LAST WRITE, after every path that can refuse, so a refused run
    has answered nothing it does not say.
    """
    if not found.skipped:
        return found
    closed: list[str] = []
    left: list[str] = []
    with review.open_store(cfg) as items:
        for one, track in found.skipped:
            held = review.find(items, candidates.item_id(one))
            if held is None or held.resolved:
                continue
            if track not in {option.option_id for option in held.options}:
                left.append(held.item_id)
                continue
            review.resolve(items, held.item_id, review.Verdict.ACCEPTED, option=track, actor=ACTOR)
            closed.append(held.item_id)
    return replace(found, closed=tuple(closed), left_open=tuple(left))


def on_set(cfg: config.Config, given: str, missing: Sequence[match.Wanted]) -> OnSet:
    """The missing rows the set recorded under ``given`` already holds. Writes nothing.

    Each row is searched here as the set's rerun searches it, so a row not
    passed over is searched again by the caller's own offer (a residual).
    """
    name = set_name(given)
    recorded = ledger.set_playlist(cfg, name) if name else None
    if recorded is None:
        return OnSet(name)
    if not missing or not recorded.added:
        return OnSet(name, recorded=True)
    account = _Deferred(cfg)
    # AS THE RERUN MATCHES, preferring the release the set already added (U1163).
    rows = match_rows(cfg, missing, account, prefer=recorded.added, open_items_block=False)
    try:
        planned = sets.plan_set(cfg, name, rows, account, year=recorded.year, again=AGAIN)
    except CratekitError:
        raise
    except Exception as exc:  # noqa: BLE001 - refused whole, never swallowed
        raise _playlist_unread(name, recorded.remote_id, exc) from exc
    # RECORDED AND ON THE PLAYLIST BOTH: one put there by hand was never this
    # set's match, and one taken off by hand is offered again.
    held = planned.on_playlist & recorded.added
    skipped = tuple(
        (one, row.remote_id)
        for one, row in zip(missing, rows, strict=True)
        if row.matched and row.remote_id in held
    )
    return OnSet(name, recorded=True, skipped=skipped)


__all__ = ["ACTOR", "OnSet", "close", "on_set"]
