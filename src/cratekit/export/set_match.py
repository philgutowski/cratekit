"""``export set``'s rows matched to provider tracks, writing nothing (R-837, R-879).

A row takes the first that applies: a list document's provider identifier; its
ISRC, or its library file's ISRC and album, through the account's own match; a
candidate a person accepted in review; the search's one distinct exact
candidate, or the earliest of several releases proven one recording (U1163);
the one exact candidate of a search that filled its page bound, only when the
account's own ISRC route names it alone (U1163). Never a score. Anything else
is left out with its reason.

Layer: modules.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

from cratekit.acquire import match, match_cli
from cratekit.core import config, review, tags
from cratekit.core.cause import CratekitError, refuse
from cratekit.core.exit_codes import Remedy
from cratekit.export.set_common import _SET
from cratekit.intake import candidates
from cratekit.modules.outbound import sets

if TYPE_CHECKING:
    from cratekit.label import catalogue

#: How a row was matched when the ISRC came off the library's own file.
LIBRARY_ISRC = "library-isrc"

#: How a row was matched when its search held several releases of one recording (U1163).
SAME_RECORDING = "same-recording"

#: How a row was matched when its search filled its page bound with one exact
#: candidate and the account's ISRC route named that candidate alone (U1163).
NARROWED = "narrowed"

#: Where a person can answer a row the search did not settle.
_REVIEW_ROUTE = (
    "; crate intake missing --list over this tracklist offers its candidates for "
    "review when the library lacks the track, and one accepted there is used on "
    "the next run"
)


class _Library:
    """The library as ``intake missing`` sees it, built the first time a row asks.

    A music folder that is not there is SAID, never read as holding nothing.
    """

    def __init__(self, cfg: config.Config) -> None:
        self._cfg = cfg
        self._view: tuple[Any, ...] | None = None
        self.music = Path(cfg.library.root) / cfg.library.music_dir

    def file_isrc(self, one: match.Wanted) -> tuple[str, str, str]:
        """The ISRC and album the library's own file of this row carries, or empties and why.

        ONLY A ROW THE LIBRARY HOLDS, and ONE ISRC OR NONE. The why is empty for a row
        the library does not hold.
        """
        if not self.music.is_dir():
            return "", "", (
                f"the library's music folder {str(self.music)!r} is not there, so "
                f"no file's ISRC could be read for it"
            )
        if self._view is None:
            self._view = match_cli.library_view(self._cfg)
        index, suppresses, identify = self._view
        found = match.resolve_one(one, index, suppresses=suppresses, suppression_id=identify)
        if found.state is not match.MatchState.MATCHED:
            return "", "", ""
        paths = set(found.paths)
        carrying = [
            held
            for held in index.held(one.artist, one.title)
            if str(held.path) in paths and held.isrc
        ]
        codes = {held.isrc for held in carrying}
        if len(codes) == 1:
            return next(iter(codes)), _album_of(carrying), ""
        if codes:
            return "", "", (
                f"the library holds it in {len(paths)} file(s) carrying {len(codes)} "
                f"different ISRCs, so none was asked about"
            )
        return "", "", "the library holds it and its file carries no ISRC"


def _album_of(carrying: Sequence[Any]) -> str:
    """The one album tag the matched files agree on, stripped, or ``""`` (R-572)."""
    albums = {
        str(tags.read_tags(held.path, ("album",))["album"] or "").strip() for held in carrying
    }
    return next(iter(albums)) if len(albums) == 1 else ""


def _searched(found: catalogue.Catalogue, one: match.Wanted) -> candidates.Answer:
    """One search answer, page by page, or the refusal ``intake missing`` gives when none came."""
    title = candidates.query_title(one)
    try:
        return candidates.search_pages(
            lambda offset: found.search_tracks(one.artist, title, offset=offset), one
        )
    except CratekitError:
        raise
    except Exception as exc:  # noqa: BLE001 - refused whole, never swallowed
        raise refuse(
            "unavailable-transient",
            f"the streaming provider could not answer a search for {one.artist} - "
            f"{one.listed} ({exc}), so the set could not be matched; nothing was "
            f"written",
            remedy=Remedy.RETRY_LATER,
            origin=_SET,
            detail={"artist": one.artist, "title": one.listed},
        ) from exc


def search_answer(found: catalogue.Catalogue, one: match.Wanted) -> candidates.Answer:
    """One row's search answer, every candidate kept, for a caller that offers its own pick.

    ``setbuild --from-sets`` reads it to pick loosely for a person to see at its
    gate (U1147); :func:`match_rows` itself never lists anything but the one
    exact candidate.
    """
    return _searched(found, one)


def _not_chosen(answer: candidates.Answer, left: str = "") -> str:
    """Why a search answer named no track, in words for a person (R-879).

    ``left`` is the check that left a row at the page bound open (U1163).
    """
    if not answer.hits:
        return "the provider's search returned nothing for it"
    read = f"the provider's search returned {answer.hits} hit(s) over {answer.pages} page(s)"
    exact = len(answer.exact_refs)
    one = exact > 1 and bool(candidates.one_recording(candidates.releases(answer)))
    if answer.ambiguous and (exact or answer.full):
        said = (
            f"{read} and its title reads two ways, as a version or as the end of "
            f"the title, so no candidate can be called the exact one"
        )
    elif exact > 1 and not (one and answer.full):
        said = f"{read} and several match it exactly, {exact} distinct tracks, so none was chosen"
    elif answer.unreadable:
        said = (
            f"{read} and {answer.unreadable} of them could not be read, so an exact "
            f"match among them cannot be ruled out"
        )
    elif any(one.exact and not one.track.ref for one in answer.candidates):
        said = f"{read} and an exact match among them carries no identifier, so none was chosen"
    elif answer.full:
        reached = (
            f"{exact} releases of one recording that may not be all that match"
            if one
            else "one exact match that may not be the only one"
            if exact
            else "no exact match found"
        )
        said = (
            f"{read}, the most read for one row, and the listing goes on past them, "
            f"so the page bound was reached with {reached}" + (f", {left}" if left else "")
        )
    else:
        said = f"{read} and none matches it exactly"
    if not candidates.shown(answer):
        if any(one.exact for one in answer.candidates):
            return said
        return f"{said}, and none resembles it"
    return said + _REVIEW_ROUTE


def _isrc_match(
    account, identity: str, one: match.Wanted, code: str, *, agree: bool, album: str = "",
    whose: str = "",
) -> tuple[str, str]:
    """The provider track the account's own ISRC match names, or ``""`` and why not.

    ``agree`` for a code off the library's file, which must agree with the row;
    ``album`` is that file's album, for the release tie break (R-572). ``whose``
    names where the code came from when it is neither the row's nor its file's.
    """
    remote = account.match_track(
        identity=identity, isrc=code, title=one.listed, artist=one.artist, agree=agree, album=album
    )
    if remote:
        return str(remote), ""
    whose = whose or ("its library file's ISRC" if agree else "its ISRC")
    return "", account.unmatched_reason(identity) or (
        f"the provider names no single track under {whose} {code}"
    )


def _among_releases(
    answer: candidates.Answer, sole: candidates.Candidate, prefer: frozenset[str]
) -> str:
    """The gate's words for a row taken from several releases of one recording."""
    held = candidates.releases(answer)
    proven = (
        f"all under the ISRC {sole.isrc}"
        if candidates.one_recording(held) == candidates.BY_ISRC
        else f"with the same artists, title and version and lengths within "
        f"{candidates.SAME_LENGTH:g} seconds"
    )
    rule = (
        "the release this set already added"
        if sole.track.ref in prefer
        else "the earliest release, then the lowest provider id"
    )
    return f"chosen from {len(held)} releases of one recording, {proven}: {rule}"


def _narrowed(
    account, identity: str, one: match.Wanted, answer: candidates.Answer
) -> tuple[candidates.Candidate | None, str]:
    """The one exact candidate at the page bound that the account's ISRC route names alone.

    ONE PROVIDER CALL, ONLY FOR A ROW THE BOUND ALONE LEFT OPEN (U1163), with
    ``agree`` so another release must be the row's version to count. Returns the
    candidate and ``""``; ``None`` and the check that left it open; or ``None``
    and ``""`` for a row this does not apply to. A LOOKUP THAT FAILS IS NEVER
    TAKEN: the real account raises every failure as a refusal, which refuses
    the run whole as a search's does; anything else raised leaves the row out.
    """
    sole = candidates.bound_exact(answer)
    if sole is None:
        return None, ""
    code = sole.isrc
    if not code:
        return None, "and its one exact match carries no ISRC to narrow the search by"
    lookup = f"the provider's ISRC lookup of {code}"
    try:
        remote, said = _isrc_match(
            account, identity, one, code, agree=True, whose="its one exact match's ISRC"
        )
    except CratekitError:
        raise
    except Exception as exc:  # noqa: BLE001 - the row is left out and the failure said
        return None, f"and {lookup} failed ({exc}), so it was not taken"
    if remote == sole.track.ref:
        return sole, ""
    if remote:
        return None, f"and {lookup} names another track, {remote}, so it was not taken"
    return None, f"and {lookup} did not name it alone ({said}), so it was not taken"


def _narrowed_said(sole: candidates.Candidate) -> str:
    return (
        f"the one exact match when the search reached its page bound, taken because the "
        f"provider's ISRC lookup of {sole.isrc} names it alone among the releases agreeing "
        f"with the row"
    )


def match_rows(
    cfg: config.Config, wanted: Sequence[match.Wanted], account, *,
    prefer: frozenset[str] = frozenset(), open_items_block: bool = True,
) -> tuple[sets.SetRow, ...]:
    """Each row of the set, matched to one provider track or left out with why.

    The catalogue is resolved only when a row has to be searched for.
    ``prefer`` is what the set already added, so a rerun takes the release of
    one recording it took before rather than a second one (U1163).
    ``open_items_block`` False matches past a row's unanswered review item, for
    ``intake missing`` closing an item the set had matched (U1166); an answer
    still decides the row.
    """
    held: list[catalogue.Catalogue] = []
    library = _Library(cfg)
    decided: list[sets.SetRow] = []
    with review.open_store(cfg) as items:
        for position, one in enumerate(wanted, start=1):
            row = {"position": position, "artist": one.artist, "title": one.listed}
            # ONLY THE PROVIDER'S OWN IDENTIFIER: another origin's names nothing there.
            if one.ref and one.origin == match.TIDAL:
                decided.append(sets.SetRow(**row, remote_id=str(one.ref), how="ref"))
                continue
            said = ""
            identity = f"set-row-{position}"
            if one.isrc:
                remote, said = _isrc_match(account, identity, one, one.isrc, agree=False)
                if remote:
                    decided.append(sets.SetRow(**row, remote_id=remote, how="isrc"))
                    continue
            # A PERSON'S ANSWER BEFORE THE LIBRARY'S FILE, never overridden by a tag.
            answered = candidates.settled(items, one)
            if answered is not None and not open_items_block and answered.state == candidates.WAITING:
                answered = None
            if answered is not None:
                if answered.state == candidates.ACCEPTED and answered.track is not None:
                    decided.append(sets.SetRow(**row, remote_id=answered.track.ref, how="accepted"))
                else:
                    decided.append(sets.SetRow(**row, reason=answered.reason))
                continue
            if not one.isrc:
                code, album, said = library.file_isrc(one)
                if code:
                    remote, said = _isrc_match(
                        account, identity, one, code, agree=True, album=album
                    )
                    if remote:
                        decided.append(sets.SetRow(**row, remote_id=remote, how=LIBRARY_ISRC))
                        continue
            if not held:
                from cratekit.label import catalogue

                held.append(catalogue.resolve(cfg))
            answer = _searched(held[0], one)
            sole = candidates.sole_exact(answer, prefer=prefer)
            if sole is not None and len(answer.exact_refs) > 1:
                decided.append(sets.SetRow(
                    **row, remote_id=sole.track.ref, how=SAME_RECORDING,
                    chosen=_among_releases(answer, sole, prefer),
                ))
                continue
            if sole is not None:
                decided.append(sets.SetRow(**row, remote_id=sole.track.ref, how="search"))
                continue
            sole, left = _narrowed(account, identity, one, answer)
            if sole is not None:
                decided.append(sets.SetRow(
                    **row, remote_id=sole.track.ref, how=NARROWED, chosen=_narrowed_said(sole)
                ))
                continue
            reason = _not_chosen(answer, left)
            decided.append(sets.SetRow(**row, reason=f"{said}; {reason}" if said else reason))
    return tuple(decided)
