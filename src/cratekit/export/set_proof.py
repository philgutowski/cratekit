"""Whether a set's download is proven, the one answer two verbs ask (U142, U1202).

``crate organize``'s set step and ``crate export archive`` with no name both
file a set's account playlist only once its download is proven, and both ask
here, so the two never disagree. In order: an intake file named for the set,
the archive's own standing mark, an INSPIRATION playlist of its name, and last
THE LIBRARY ITSELF, for a typed list landed from a folder, which neither of
the first two is ever made for. The library is not asked while an earlier
proof holds.

THE LIBRARY'S READING IS A PASS'S OWN, never a new match: the listing a
pass queues a playlist from (:func:`intake_cli.list_playlist_readable`) and
the reading ``sync mark`` settles its tracks by (:class:`mark_cli.OwnedNow`).

ONE TRACK SHORT IS NOT PROVEN: the set waits, naming each track the library
lacks. Four kinds of track are never waited for, and are named: one deleted
on purpose, one a person took off the playlist, one the service answers it no
longer offers, and one it would not add when the set was made. A track the
service counts and does not list, which nothing here can name, is waited for,
since what it is cannot be told, and so is one ``export set`` stopped before
adding.

A SET A PERSON PUT IN A FOLDER OF THEIR OWN IS LEFT THERE by the library's
proof, which reads sets nobody named a download for.

UNREAD IS NEVER PROVEN: a library or a playlist that cannot be read keeps the
set waiting with that refusal's cause. Nothing here writes.

Layer: modules.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING, Any

from cratekit.acquire import listing as provider_listing
from cratekit.acquire import match
from cratekit.cli.output import digest_of
from cratekit.core import config, secrets
from cratekit.core.cause import Cause, CratekitError, refuse
from cratekit.core.exit_codes import Remedy
from cratekit.export.set_common import _ARCHIVE, set_name
from cratekit.modules.outbound import ledger, sets
from cratekit.sync import mark_cli, mark_record

if TYPE_CHECKING:
    from cratekit.intake import cli as intake_cli

#: What answers for a set, one word each. The first three are proofs.
INTAKE = "intake"
INSPIRATION = "inspiration"
LIBRARY = "library"
#: Filed already, and held as taken by the archive's own mark.
ARCHIVED = "archived"
WAITING = "waiting"

#: Why a track the library does not hold is not waited for.
DELETED = "deleted on purpose, so it is not downloaded again"
WITHDRAWN = "the service no longer offers it"
TAKEN_OFF = "taken off the playlist since it was made"
NOT_ADDED = "the service would not add it when the set was made"

#: A payload item's action for a track the set is filed without.
WITHOUT = "without"


@dataclass(frozen=True, slots=True)
class Track:
    """One track of a set the library does not hold, and why."""

    remote_id: str
    name: str
    why: str

    def said(self) -> str:
        return f"{self.name} ({self.why})"


@dataclass(frozen=True, slots=True)
class Proof:
    """What answers for one set: its proof, or what it waits for."""

    name: str
    kind: str
    #: The proof in words, or the whole sentence saying what the set waits for.
    said: str = ""
    xml: Path | None = None
    #: The library's reading, when it was asked: the tracks held, how many the
    #: playlist lists, those waited for, and those not waited for.
    held: tuple[str, ...] = ()
    listed: int = 0
    lacks: tuple[Track, ...] = ()
    without: tuple[Track, ...] = ()
    #: Why the library or the playlist could not be read, when it could not.
    cause: Cause | None = None

    @property
    def proven(self) -> bool:
        return self.kind in (INTAKE, INSPIRATION, LIBRARY)

    @property
    def counts(self) -> dict[str, int]:
        """The library's reading in numbers, or nothing when it was not read."""
        if not self.listed:
            return {}
        return {
            "held": len(self.held), "listed": self.listed,
            "lacks": len(self.lacks), "without": len(self.without),
        }


class Proofs:
    """The proofs of every set one plan asks about, each reading taken once.

    Making it reads the mark record, so an unreadable one refuses here. The
    database, the library, the catalogue and the account are read only for a
    set that needs them, and a refusal of one is kept and raised again.
    """

    def __init__(self, cfg: config.Config, *, one_read: Any = None) -> None:
        self._cfg = cfg
        self._one_read = one_read
        self._kept: dict[str, tuple[Any, CratekitError | None]] = {}
        # A MARK ``sync unmark`` PUT BACK IS NO MARK. Since U242 the archive's
        # mark is a taken entry of its own kind, a legacy one a prefix mark; a
        # title ``sync strip`` wrote, or a prefix the migration found, is neither.
        record = mark_record.MarkRecord(cfg)
        self._marked = {
            entry.playlist_id for entry in mark_record.standing_prefix_marks(record.all())
        } | {
            identity
            for identity, entry in record.taken().items()
            if entry.held and entry.how == mark_record.BY_SET
        }

    def __enter__(self) -> Proofs:
        return self

    def __exit__(self, *_raised: object) -> None:
        reading, _error = self._kept.get("library", (None, None))
        if reading is not None:
            reading.close()

    def _once(self, what: str, read: Callable[[], Any]) -> Any:
        if what not in self._kept:
            try:
                self._kept[what] = (read(), None)
            except CratekitError as exc:
                self._kept[what] = (None, exc)
        value, error = self._kept[what]
        if error is not None:
            raise error
        return value

    def of(self, name: str) -> Proof:
        """What answers for the set recorded under ``name``.

        Raises only what the INSPIRATION folder's read raises, as it always
        did: the library's own refusals are an answer, waiting.
        """
        from cratekit.export import set_cli  # noqa: PLC0415 - it imports this module
        from cratekit.organize.account import intake_by_pass  # noqa: PLC0415 - one rule

        xml = intake_by_pass(self._cfg).get(set_name(name))
        if xml is not None:
            return Proof(name, INTAKE, xml.name, xml=xml)
        recorded = ledger.set_playlist(self._cfg, name)
        if recorded is not None and recorded.remote_id in self._marked:
            return Proof(name, ARCHIVED, "already archived and marked")
        inspired = self._once(
            "inspiration", lambda: set_cli.inspiration_names(self._cfg, one_read=self._one_read)
        )
        if inspired is not None and name in inspired:
            return Proof(name, INSPIRATION, f"the INSPIRATION playlist {name}")
        second = (
            "no INSPIRATION playlist of its name"
            if inspired is not None
            else "no INSPIRATION folder declared in the taxonomy to hold a playlist of its name"
        )
        lead = f"waiting: no intake file named for this set and {second}"
        if recorded is None:
            return Proof(name, WAITING, f"{lead}, and no playlist is recorded for it")
        try:
            return self._owned(name, recorded, lead)
        except (CratekitError, secrets.CredentialError) as raised:
            exc = _cause_of(raised)
            said = (
                f"{lead}, and whether the library holds its tracks could not be read, so "
                f"nothing is planned: {exc.message}; {_way_on(name)}"
            )
            return Proof(name, WAITING, said, cause=exc)

    def _owned(self, name: str, recorded: ledger.SetPlaylist, lead: str) -> Proof:
        """The library's answer for one set, read against its playlist as it is now."""
        from cratekit.intake import cli as intake_cli  # noqa: PLC0415 - only a waiting set lists
        from cratekit.label import catalogue  # noqa: PLC0415 - labels is toggleable

        # THE MUSIC FOLDER FIRST, so an unmounted library asks the account nothing.
        _mounted(self._cfg)
        found = self._once("catalogue", lambda: catalogue.resolve(self._cfg))
        # A TRACK EXPORT SET ADDED AND IT LACKS IS CALLED TAKEN OFF, so an old list as
        # long as the count is asked about there (R-2998).
        again = "run crate organize again"
        listing = intake_cli.list_playlist_readable(
            found, recorded.remote_id, again=again, doubt=provider_listing.lacking(recorded.added),
        )
        proof = self._judged(name, recorded, lead, listing)
        if not proof.proven or recorded.added - set(listing.order):
            return proof
        # ONE THAT LACKS NOTHING ADDED CAN STILL BE FROM BEFORE A TRACK WAS PUT ON
        # (R-3008), so a set about to be proven is listed again and asked about.
        again_listed = intake_cli.list_playlist_readable(
            found, recorded.remote_id, again=again,
            doubt=lambda ids: provider_listing.every_page(len(ids)),
        )
        return proof if again_listed == listing else self._judged(name, recorded, lead, again_listed)

    def _judged(
        self, name: str, recorded: ledger.SetPlaylist, lead: str, listing: intake_cli.Readable
    ) -> Proof:
        """The library's answer over one listing of the set's playlist."""
        from cratekit.intake import cli as intake_cli  # noqa: PLC0415 - only a waiting set lists

        if not listing.order:
            said = f"{lead}, and its playlist lists no track, so nothing says it was downloaded"
            return Proof(name, WAITING, f"{said}; {_way_on(name)}")
        reading = self._once("library", lambda: _reading(self._cfg))
        held: list[str] = []
        lacks: list[Track] = []
        without: list[Track] = []
        for ref in listing.order:
            refused = listing.unread.get(ref)
            if refused is not None:
                lacks.append(Track(ref, _named(refused.artist, refused.title, ref), refused.why))
                continue
            wanted = intake_cli.thawed(listing.tracks[ref])
            read, _item = reading.read(wanted)
            if read.state is match.MatchState.MATCHED:
                held.append(ref)
                continue
            track = Track(ref, _named(wanted.artist, wanted.listed, ref), f"{read.state}, {read.why}")
            if read.state is match.MatchState.SUPPRESSED:
                without.append(replace(track, why=DELETED))
            else:
                lacks.append(track)
        # ASKED ONE BY ONE AND ONLY UNTIL ONE IS STILL OFFERED, which alone keeps
        # the set waiting, so a list not landed yet costs one question a pass.
        while lacks and self._offered(lacks[0].remote_id) is False:
            without.append(replace(lacks.pop(0), why=WITHDRAWN))
        counted = f"the library holds {len(held)} of the {len(listing.order)} track(s) on its playlist"
        proof = Proof(
            name, WAITING, held=tuple(held), listed=len(listing.order), lacks=tuple(lacks),
            without=tuple(without),
        )
        if lacks:
            named = "; ".join(one.said() for one in lacks)
            said = f"{lead}, and {counted} and lacks {len(lacks)}: {named}{_left_out(without)}"
            return replace(proof, said=f"{said}; {_way_on(name)}")
        # WHAT IT WAS TO HOLD AND DOES NOT LIST. Never reached is waited for: the
        # apply that was adding it stopped, and its next run adds the rest.
        missing = [
            one for one in sorted({*recorded.added, *recorded.refused, *recorded.names})
            if one not in listing.order
        ]
        unsent = [one for one in missing if one not in recorded.added | recorded.refused]
        unreached = [one for one in unsent if self._offered(one) is not False]
        if unreached:
            named = "; ".join(recorded.names[one] for one in unreached)
            said = (
                f"{lead}, and {counted}, but crate export set stopped before adding "
                f"{len(unreached)}: {named}; run it again on the set's tracklist"
            )
            return replace(proof, said=f"{said}; {_way_on(name)}")
        withdrawn = {
            one for one in missing if one in recorded.added and self._offered(one) is False
        }
        for one in missing:
            why = WITHDRAWN if one in withdrawn or one in unsent else TAKEN_OFF if one in recorded.added else NOT_ADDED
            without.append(Track(one, recorded.names.get(one) or f"track {one}", why))
        proof = replace(proof, without=tuple(without))
        withheld = listing.short.withheld if listing.short is not None else 0
        unnamed = withheld - len(withdrawn)
        if unnamed > 0:
            said = (
                f"{lead}, and {counted}, but the service counts {unnamed} more it does not "
                f"list, so what they are cannot be told; take a track it will not play off the "
                f"playlist{_left_out(without)}"
            )
            return replace(proof, said=f"{said}; {_way_on(name)}")
        if not held:
            return replace(proof, said=f"{lead}, and {counted}{_left_out(without)}; {_way_on(name)}")
        folder = self._own_folder(recorded)
        if folder:
            said = (
                f"waiting: {counted}{_left_out(without)}, and its playlist is in the folder "
                f"{folder!r}, where a person put it, so it is left there; move it to the top of "
                f"the account for crate organize --only sets to file it"
            )
            return replace(proof, said=said)
        whole = f"the library, which holds {len(held)} of the {len(listing.order)} track(s) on its playlist"
        if withheld:
            whole += (
                f", the service counting {withheld} more it does not list, taken to be among "
                f"those it no longer offers"
            )
        return replace(proof, kind=LIBRARY, said=whole + _left_out(without))

    def _own_folder(self, recorded: ledger.SetPlaylist) -> str:
        """The folder a person put the set's playlist in, nested ones read, or nothing.

        Nothing at the root, and in a ``Downloaded Sets <year>`` folder at the
        root, where an archive that failed before its mark leaves it.
        """
        from cratekit.modules.outbound import account  # noqa: PLC0415 - one module's path
        from cratekit.organize import filing  # noqa: PLC0415 - one walk

        remote = self._once("account", lambda: account.resolve(self._cfg))
        where = self._once("places", lambda: filing.folder_of_each(remote)).get(recorded.remote_id, "")
        ours = where.startswith(sets.folder_name("")) and " / " not in where
        return "" if ours else where

    def _offered(self, remote_id: str) -> bool | None:
        from cratekit.modules.outbound import account  # noqa: PLC0415 - one module's path

        return self._once("account", lambda: account.resolve(self._cfg)).track_offered(remote_id)


def _cause_of(raised: Exception) -> Cause:
    """A refusal's cause; a credential store that cannot be read carries none of its own."""
    if isinstance(raised, CratekitError):
        return raised.cause
    return refuse(
        "credential-missing", str(raised), remedy=Remedy(str(raised.remedy)), origin=_ARCHIVE,
        detail={"kind": type(raised).__name__},
    ).cause


def _named(artist: str, title: str, ref: str) -> str:
    return " - ".join(one for one in (artist, title) if one) or f"track {ref}"


def _left_out(without: list[Track]) -> str:
    if not without:
        return ""
    return "; not waited for: " + "; ".join(one.said() for one in without)


def _way_on(name: str) -> str:
    return (
        f"crate organize --only sets files it once that is so, or crate export archive "
        f"{name!r} --xml INTAKE once it has landed with an intake file"
    )


def _mounted(cfg: config.Config) -> Path:
    """The music folder, or the refusal: AN ABSENT LIBRARY IS NOT AN EMPTY ONE."""
    music = Path(cfg.library.root) / cfg.library.music_dir
    if not music.is_dir():
        raise _unread(f"this library's music folder {str(music)!r} is not there", music)
    return music


def _reading(cfg: config.Config) -> mark_cli.OwnedNow:
    """The library read once for every set, refused when it cannot be, or holds no file at all."""
    music = _mounted(cfg)
    try:
        reading = mark_cli.OwnedNow(cfg)
    except OSError as exc:
        raise _unread(
            f"this library's music folder {str(music)!r} could not be read "
            f"({type(exc).__name__}: {exc})", music,
        ) from exc
    if not reading.files:
        # A FOLDER NOBODY MAY LIST WALKS AS AN EMPTY ONE, so no file is unread.
        reading.close()
        raise _unread(f"no audio file could be read under {str(music)!r}", music)
    return reading


def _unread(said: str, music: Path) -> CratekitError:
    return refuse(
        "library-volume-unmounted",
        said,
        remedy=Remedy.MOUNT_LIBRARY_VOLUME,
        origin=_ARCHIVE,
        detail={"music": str(music)},
    )


def plan(cfg: config.Config, proof: Proof):
    """The archive of a proven set, its library proof part of the plan's digest.

    WHAT THE SET IS FILED WITHOUT IS PART OF THE ANSWER, as a mark's leftovers
    are (U1088), so a gate answered over one reading never applies another.
    """
    from cratekit.export import set_cli  # noqa: PLC0415 - it imports this module

    if proof.xml is not None:
        return set_cli.plan_archive(cfg, proof.name, proof.xml)
    # THE SET'S OWN NAME IS THE PASS, so ``sync unmark --pass <set>`` undoes it.
    archived = set_cli.plan_archive_named(cfg, proof.name, pass_name=proof.name)
    if proof.kind != LIBRARY:
        return archived
    payload = archived.payload
    identity = {
        "kind": "set-held-in-library", "archive": payload["digest"], "held": sorted(proof.held),
        "without": sorted([one.remote_id, one.why] for one in proof.without),
    }
    items = [
        {"id": one.remote_id, "kind": "track", "name": one.name, "action": WITHOUT, "why": one.why}
        for one in proof.without
    ]
    return replace(
        archived,
        payload={**payload, "digest": digest_of(identity), "items": [*payload["items"], *items]},
    )


__all__ = [
    "ARCHIVED", "DELETED", "INSPIRATION", "INTAKE", "LIBRARY", "NOT_ADDED", "TAKEN_OFF", "WAITING", "WITHDRAWN",
    "Proof", "Proofs", "Track", "plan",
]
