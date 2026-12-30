"""A twin follows its account playlist's name, unless a person named the twin (U1238).

A pair keeps the account's name as its last sync read it. THE TWIN IS OURS TO
RENAME ONLY WHILE IT STILL CARRIES THAT NAME: then nobody renamed it in
rekordbox, so a name that differs on the account now was changed there. Any
other name on the twin is a person's, or one nobody here can say who gave. It
stands, it is said once, and the pair keeps it as theirs
(``outbound.pairs.Pair.own_name``), so it stands where the account later takes
that name too. A twin given its account name back follows again.

A RENAME IS NOTED ON THE PAIR BEFORE ITS COMMIT (``Pair.naming``), so one that landed in a
command that then failed or was killed is known for ours by the next plan.

AN OLDER DATABASE PUT BACK GIVES THE TWIN THE NAME IT HAD THEN (R-3336). So each rename keeps
the twin's row, under the name it had and the one it was given (``Pair.given``), and a twin
whose row is one of those again follows from that name, kept on the pair with the row's state
(``Pair.name_state``). THE NAME ALONE NEVER TELLS, since a person may type one Cratekit gave, so
from then until a sync names the twin any other row is a person's, at a plan and at the write.

Decided once a plan, over every pair, since two twins of one folder may want
one name. ``write/playlist_pair.py`` writes it, beside the pair's own change.

Layer: sync.
"""

from __future__ import annotations

import unicodedata
from collections import Counter
from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from contextlib import contextmanager, suppress
from dataclasses import replace
from typing import Any

from cratekit.write import playlist_pair

#: ``pair_model.PairPlan``, by name alone, as ``pair_orders`` does: importing that module
#: here would join the largest circle of modules (U1227).
PairPlan = Any

#: The item each rename is on both gates, and the warnings of a name not taken.
ACTION = "rename"
REFUSED = "sync-pair-name-refused"
KEPT = "sync-pair-name-kept"


def _nfc(name: str) -> str:
    return unicodedata.normalize("NFC", name)


def decide(
    db: Any, held: Mapping[str, Any], pairs: Sequence[PairPlan], *, twin_name: Callable[[str], str]
) -> None:
    """Say on each twin's plan whether it is renamed, refused the name, or keeps its own.

    ``twin_name`` gives a twin's name for its account playlist's.
    """
    wants: dict[str, tuple[str, str]] = {}
    for one in pairs:
        pair = held.get(one.target.account_id)
        if pair is None or not pair.twin or one.target.new or one.target.rekordbox_new:
            continue
        wanted, now = twin_name(one.name), one.rekordbox_name
        landed = bool(pair.naming) and _nfc(now) == _nfc(twin_name(pair.naming))
        if pair.naming:
            one.name_landed = pair.naming if landed else ""
        last = twin_name(pair.naming if landed else pair.name)
        # A NAME AN OLDER DATABASE BROUGHT BACK is ours on the row it came with alone (R-3336).
        theirs = not landed and (bool(pair.name_state) or _nfc(now) != _nfc(last))
        if theirs and (state := _brought_back(db, one, pair)):
            one.name_landed, one.name_state, last, theirs = now, state, now, False
        if not last and _nfc(wanted) == _nfc(now):
            continue
        if theirs or (not landed and _nfc(now) == _nfc(pair.own_name)):
            _keep(one, pair, wanted)
        elif _nfc(wanted) != _nfc(now):
            wants[one.target.key] = (playlist_pair.parent_of(db, one.target.rekordbox_id), wanted)
    asked = Counter((parent, _nfc(name)) for parent, name in wants.values())
    # A playlist this plan makes in rekordbox (U202) takes its name in its folder too.
    asked.update((one.home.parent, _nfc(one.home.name)) for one in pairs if one.home is not None)
    for one in pairs:
        if one.target.key not in wants:
            continue
        parent, wanted = wants[one.target.key]
        why = refusal(wanted, playlist_pair.names_beside(db, one.target.rekordbox_id))
        if not why and asked[parent, _nfc(wanted)] > 1:
            why = f"{asked[parent, _nfc(wanted)]} playlists of its folder would take the name {wanted!r}"
        if why:
            one.name_refused = why
        else:
            one.change = replace(one.change, named=one.rekordbox_name, rename=wanted)


def _brought_back(db: Any, one: PairPlan, pair: Any) -> str:
    """The state of the twin's row where it is one kept under a name of Cratekit's, or ``""``.

    NEVER ON A PAIR THAT KEEPS A PERSON'S NAME, who named the twin after whatever is kept of it.
    Not asked of :attr:`Pair.forgotten`, which the first sync clears, the name refused or not.
    """
    row = playlist_pair.row_state(db, one.target.rekordbox_id)
    return row[1] if row in pair.given and not pair.own_name else ""


def refusal(name: str, beside: Collection[str]) -> str:
    """Why a twin cannot take ``name`` among the names ``beside`` it, or ``""``."""
    if not name.strip():
        return "its account playlist's name leaves none for it"
    if _nfc(name) in {_nfc(one) for one in beside}:
        return f"its folder already holds a playlist or folder named {name!r}"
    return ""


def _keep(one: PairPlan, pair: Any, wanted: str) -> None:
    """The twin's name stands. SAID ONCE for each name either side has."""
    if one.rekordbox_name == pair.own_name and one.name == pair.name:
        return
    one.name_own = one.rekordbox_name
    one.name_kept = wanted if _nfc(wanted) != _nfc(one.rekordbox_name) else ""


def recorded(pair: Any, one: PairPlan) -> str | None:
    """The account name a sync of ``one`` records beside its lists, None for a twin.

    A TWIN'S IS KEPT BY :func:`remember` AND :func:`noted` ALONE. A run continued after a later
    sync would put back the name it planned with, and one skipped or refused would be lost.
    """
    return None if pair is not None and pair.twin else one.name


def remember(store: Any, pairs: Sequence[PairPlan]) -> None:
    """Keep each name a plan let stand, before any gate, so no later sync says it again.

    And settle a rename an earlier command noted: recorded where it landed, forgotten where not.
    """
    for one in pairs:
        if one.name_own:
            store.named(one.target.account_id, name=one.name, own=one.name_own)
        elif one.name_landed:
            store.named(one.target.account_id, name=one.name_landed, state=one.name_state)
        elif one.name_landed is not None:
            store.naming(one.target.account_id, "")


@contextmanager
def noted(store: Any, db: Any, one: PairPlan) -> Iterator[None]:
    """Write ``one`` with its rename noted on the pair first and recorded as soon as it landed.

    A write that failed with the twin's name as it was takes the note back. One whose name
    landed, or that a kill cut short, leaves it for the next plan to settle (:func:`remember`).
    """
    if not one.change.rename:
        yield
        return
    store.naming(one.target.account_id, one.name, given=_given(db, one, one.change.named))
    try:
        yield
    except BaseException:
        with suppress(Exception):
            if playlist_pair.name_of(db, one.target.rekordbox_id) == one.change.named:
                store.naming(one.target.account_id, "")
        raise
    store.named(one.target.account_id, name=one.name, given=_given(db, one, one.change.rename))


def _given(db: Any, one: PairPlan, name: str) -> tuple[tuple[str, str], ...]:
    """The twin's row while it carries ``name``, one Cratekit gave it, as the pair keeps it, or none."""
    now, state = playlist_pair.row_state(db, one.target.rekordbox_id)
    return ((now, state),) if state and now == name else ()


def items(one: PairPlan) -> list[dict[str, str]]:
    """The rename as both gates list it."""
    if not one.change.rename:
        return []
    from cratekit.modules.outbound.pairs import REKORDBOX_SIDE

    return [{
        "pair": one.target.key, "side": REKORDBOX_SIDE, "action": ACTION,
        "was": one.change.named, "name": one.change.rename, "rekordbox_id": one.target.rekordbox_id,
    }]


def said(one: PairPlan) -> str:
    """What the pair's line on the gate says of the name."""
    if one.change.rename:
        return f"; renamed in rekordbox from {one.change.named!r} to {one.change.rename!r}, as on the account"
    if one.name_refused:
        return f"; not renamed as on the account, since {one.name_refused}"
    if one.name_kept:
        return f"; keeps its own name in rekordbox, where the account's would make it {one.name_kept!r}"
    return ""


def warnings(pairs: Sequence[PairPlan]) -> list[dict[str, str]]:
    """Each name the plan could not take, and each it let stand, by name."""
    found = []
    refused = [one for one in pairs if one.name_refused]
    if refused:
        found.append({
            "code": REFUSED,
            "message": (
                f"{len(refused)} custom playlist twin(s) could not take the name their account "
                f"playlist has now, so each keeps the one it has: "
                + "; ".join(f"{one.rekordbox_name!r}, since {one.name_refused}" for one in refused)
                + "; rename or move the other in rekordbox, and the next sync renames it"
                + (
                    ". Where the other is itself one of these, give it its own account name once "
                    "that sync has run"
                    if len(refused) > 1
                    else ""
                )
            ),
        })
    kept = [one for one in pairs if one.name_kept]
    if kept:
        found.append({
            "code": KEPT,
            "message": (
                f"{len(kept)} custom playlist twin(s) have a name in rekordbox that is not the one "
                f"their account playlist last gave them, so each keeps it and no sync renames it: "
                + "; ".join(f"{one.rekordbox_name!r}, on the account {one.name!r}" for one in kept)
                + "; to have one follow the account again, give it that name in rekordbox"
            ),
        })
    return found


def moved(db: Any, one: PairPlan) -> str:
    """Why the rename the plan read cannot be written now, or ``""``."""
    if not one.change.rename:
        return ""
    now = playlist_pair.name_of(db, one.target.rekordbox_id)
    if now == one.change.rename:
        return "already has the name the plan gives it"
    state = one.name_state
    if now != one.change.named or state and state != playlist_pair.row_state(db, one.target.rekordbox_id)[1]:
        return "was renamed in rekordbox since the plan, which renames it"
    why = refusal(one.change.rename, playlist_pair.names_beside(db, one.target.rekordbox_id))
    return f"cannot be renamed as the plan read, since {why}" if why else ""


__all__ = [
    "ACTION", "KEPT", "REFUSED", "decide", "items", "moved", "noted", "recorded", "refusal", "remember",
    "said", "warnings",
]
