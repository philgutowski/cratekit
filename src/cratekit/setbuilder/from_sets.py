"""``crate setbuild --from-sets``: what DJs played around the anchor, and two playlists (U1087).

The anchor comes as setbuild takes it (a path, ``--named``, or ``--unowned``,
which needs no key here, since the evidence is the tracklists). set79 and
MixesDB are read (:mod:`.tracklists`), the anchor is found in every set and its
neighbours merged and ranked (:mod:`.pairings`), and each neighbour is marked
owned or missing through the acquisition match, never a filename search. A
neighbour whose source could not say which side is the artist (set79's
``title - artist`` rows with no version to tell by) is matched both ways
round, and turned round when the other order is matched better in the
library, or, still unmatched on the account, when only the other order is
matched in the catalogue (U1100).

1001TRACKLISTS FROM SAVED PAGES ONLY (U1147): ``--saved-pages PATH`` adds the
pages a person saved through the browser at an attended sitting as a third
source (:mod:`.tracklists1001`); nothing here fetches that site. AN OWNED
ANCHOR NO SOURCE FINDS under its full spelling is asked again under its first
artist and bare title (:func:`shortest`), said on the gate.

THE REPORT IS COMPLETE; THE PLAYLISTS ARE THE CURATED PART. Behind one
explicit gate, two private playlists in the account's ``Pairings`` folder:
``<anchor title>``, the anchor first and then every track played one position
from it, and ``<anchor title> related``, the tracks played two away and the
other tracks on the anchor's own release. Owned and missing alike go in.

THE VERSION RULE: the version a tracklist names, when it names one; else the
Extended Mix when the catalogue has it; else the original. Each is matched by
``export set``'s own row match (ISRC, a person's accepted answer, the search's
one exact candidate). A NEIGHBOUR IT LEAVES OUT is searched once more under its
first artist and bare title and picked loosely (:mod:`.loose`, U1147), the pick
and its alternates SHOWN ON THE GATE under ``loose picks``, so a featured
artist or a title on several releases is offered rather than dropped; one a
person settled in review is never picked again. Anything still unmatched is
named and left out.

QUEUED BY THE NEXT SYNC LIKE A HAND MADE PLAYLIST: the playlists are recorded in
:mod:`.pairing_record`, never the outbound ledger's set map, whose playlists
sync leaves out. ADD ONLY: a rerun reuses both, adds what is new, and never puts
back a track a person took off. Nothing here touches a set's playlist or an
INSPIRATION playlist.

Layer: modules.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from cratekit.acquire import match, match_cli
from cratekit.cli.output import Envelope, digest_of
from cratekit.core import config
from cratekit.core.cause import Outcome, Scope, refuse
from cratekit.core.exit_codes import Remedy
from cratekit.setbuilder import (
    loose,
    mixesdb,
    pairing_record,
    pairings,
    set79,
    tracklists,
    tracklists1001,
)

_ORIGIN = ("setbuilder", "from_sets")

#: What a neighbour is against the library.
OWNED = "owned"
MISSING = "missing"
UNSURE = "unsure"

#: How each account playlist is decided.
CREATE = "create"
REUSE = "reuse"

#: A ranked track on neither playlist: unmatched, refused, or taken off by a person.
NOWHERE = "neither"

#: The version asked for first when a tracklist names none.
EXTENDED = "Extended Mix"

#: The two playlists' names, from the anchor's title.
RELATED_SUFFIX = " related"

#: How many tracks one add carries, so each chunk is recorded as it lands.
CHUNK = 100


@dataclass(frozen=True, slots=True)
class Anchor:
    """The track the pairings are read around."""

    artist: str
    title: str
    owned: bool

    @property
    def key(self) -> str:
        return pairings.track_key(self.artist, self.title)

    @property
    def name(self) -> str:
        return pairings.split_version(self.title)[0]

    @property
    def display(self) -> str:
        return f"{self.artist} - {self.title}"


def unowned(label: str) -> Anchor:
    """An ``--unowned`` label as an anchor: it must name an artist and a title."""
    entry = tracklists.played(label)
    if not entry.identified:
        raise refuse(
            "setbuild-anchor-unknown",
            f"{label!r} does not name an artist and a title, and a tracklist is searched "
            f"by both",
            steps=("pass the anchor as --unowned 'Artist - Title'",),
            origin=_ORIGIN,
            detail={"label": label},
        )
    return Anchor(entry.artist, entry.title, owned=False)


# ── reading the sources ─────────────────────────────────────────────────────


def page_getter(cfg: config.Config) -> tracklists.Get:
    """The paced, cached page getter every source reads through. A test replaces it."""
    from cratekit.tagging import catalogues, searchers

    cache = tracklists.PageCache(config.state_path("setbuild_page_cache", cfg))
    return tracklists.cached_get(searchers.default_fetch(), catalogues.Pacer().wait, cache)


def readers(anchor: Anchor, saved: Sequence[Path] = ()) -> dict[str, tracklists.Reader]:
    """The sources, in the order they are asked and reported.

    1001tracklists only when a person passed the pages they saved, and read
    only from those files (U1147).
    """
    found: dict[str, tracklists.Reader] = {
        tracklists.SET79: set79.read, tracklists.MIXESDB: mixesdb.read,
    }
    if saved:
        found[tracklists.ONE001] = tracklists1001.reader(saved)
    return found


def shortest(anchor: Anchor) -> Anchor | None:
    """An owned anchor under its first artist and bare title, or None when that is no shorter.

    A library row names every artist and its mix, which a tracklist rarely
    spells; an unowned label is spelled by the person, so it is asked as given.
    """
    if not anchor.owned:
        return None
    short = Anchor(loose.first_artist(anchor.artist), loose.bare_title(anchor.title), owned=True)
    if not short.artist or not short.title:
        return None
    if (short.artist, short.title) == (anchor.artist, anchor.title):
        return None
    return short


def _sources_named(answers: Sequence[tracklists.SourceRead]) -> str:
    names = [tracklists.NAMES.get(one.source, one.source) for one in answers]
    if len(names) == 2:
        return f"neither {names[0]} nor {names[1]}"
    return f"none of {', '.join(names[:-1])} and {names[-1]}" if len(names) > 2 else names[0]


def _unread(answers: Sequence[tracklists.SourceRead]) -> str:
    return "; ".join(
        f"{one.source} ({one.failure}: {one.why})" for one in answers
        if one.failure in tracklists.UNREAD
    )


def found_or_refuse(
    anchor: Anchor, answers: Sequence[tracklists.SourceRead], *, also: Anchor | None = None,
) -> tuple[pairings.Found, ...]:
    """The sets that played the anchor, or the refusal that says why there are none.

    ``also`` is a second spelling a set may name it by: the full one, when the
    sites were asked for the short one (U1147), since a saved page was read
    whatever the spelling and may credit it in full.
    """
    found = tuple(
        hit for one in (s for a in answers for s in a.sets)
        for hit in (
            pairings.found_in([one], anchor.artist, anchor.title)
            or (pairings.found_in([one], also.artist, also.title) if also is not None else ())
        )
    )
    if found:
        return found
    # A source that lists no page for the anchor was read: its sets are not there.
    failed = [one for one in answers if one.failure in tracklists.UNREAD]
    if failed:
        raise refuse(
            "setbuild-sources-unread",
            f"no set that played {anchor.display} was found in what could be read, and "
            f"{_unread(answers)}, so its sets may be there and unread",
            steps=("run again later; a page the site answers is kept for a week",),
            remedy=Remedy.RETRY_LATER,
            origin=_ORIGIN,
            detail={"anchor": anchor.display, "sources": [one.said() for one in answers]},
        )
    raise refuse(
        "setbuild-no-sets",
        f"{_sources_named(answers)} lists a set that played {anchor.display}, so there is "
        f"nothing played around it to read",
        steps=("check the artist and title are spelled as the tracklists spell them",),
        origin=_ORIGIN,
        detail={"anchor": anchor.display, "sources": [one.said() for one in answers]},
    )


# ── owned or missing ────────────────────────────────────────────────────────


def wanted_for(artist: str, title: str, version: str, position: int) -> match.Wanted:
    """One track as the match engine reads a list line, the version in its title."""
    spelled = f"{title} ({version})" if version else title
    return match.read_row({"artist": artist, "title": spelled}, origin=match.TEXT, position=position)


#: The library states, best first, so a turned round order is taken only when it is better.
_RANK = {OWNED: 0, UNSURE: 1, MISSING: 2}


def turned(n: pairings.Neighbour) -> pairings.Neighbour:
    """A neighbour read the other way round, its order no longer a guess."""
    return replace(
        n, artist=n.title, title=n.artist, key=pairings.track_key(n.title, n.artist),
        either_way=False,
    )


def owned_states(
    cfg: config.Config, neighbours: Sequence[pairings.Neighbour]
) -> dict[str, str]:
    """Each neighbour's state against the library, by its key."""
    return marked(cfg, neighbours)[1]


def marked(
    cfg: config.Config, neighbours: Sequence[pairings.Neighbour]
) -> tuple[tuple[pairings.Neighbour, ...], dict[str, str]]:
    """Each neighbour the way round the library reads it, and its state, by its key.

    A neighbour whose order is a guess is matched both ways; it is turned round
    only when the other order is matched better, so a guess the library cannot
    tell keeps set79's usual order.
    """
    music = Path(cfg.library.root) / cfg.library.music_dir
    if not music.is_dir():
        raise refuse(
            "library-root-absent",
            f"the library's music folder {music} is not there, so no neighbour can be "
            f"called owned or missing",
            origin=_ORIGIN,
            detail={"music": str(music)},
        )
    if not neighbours:
        return (), {}
    asked = [*neighbours, *(turned(n) for n in neighbours if n.either_way)]
    wanted = [
        wanted_for(n.artist, n.title, n.version, position)
        for position, n in enumerate(asked, start=1)
    ]
    index, suppresses, identify = match_cli.library_view(cfg)
    result = match.resolve_all(wanted, index, suppresses=suppresses, suppression_id=identify)
    words = {
        match.MatchState.MATCHED: OWNED,
        match.MatchState.NEEDS_REVIEW: UNSURE,
    }
    states = [words.get(found.state, MISSING) for found in result.matches]
    other = iter(zip(asked[len(neighbours):], states[len(neighbours):], strict=True))
    kept: list[pairings.Neighbour] = []
    held: dict[str, str] = {}
    for n, state in zip(neighbours, states, strict=False):
        if n.either_way:
            swapped, swapped_state = next(other)
            if _RANK[swapped_state] < _RANK[state]:
                n, state = swapped, swapped_state
        kept.append(n)
        held[n.key] = state
    return tuple(kept), held


# ── the account plan ────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Pick:
    """One track the plan wants on a playlist, or why it is left out."""

    display: str
    playlist: str
    remote_id: str = ""
    #: How it was matched, ``export set``'s words, or ``release``.
    how: str = ""
    #: The version asked for when it was matched.
    version: str = ""
    reason: str = ""
    #: A loose pick's choice and its alternates, as the gate shows them (U1147).
    chosen: str = ""


def matched(cfg: config.Config, account, asks: Sequence[tuple[str, str, str]]) -> list[Any]:
    """Each ``(artist, title, version)`` as ``export set`` matches a row: one track or why not.

    An empty version asks for the Extended Mix first and the original after.
    """
    from cratekit.export import set_match

    first = [
        wanted_for(artist, title, version or EXTENDED, n)
        for n, (artist, title, version) in enumerate(asks, start=1)
    ]
    rows = list(set_match.match_rows(cfg, first, account))
    again = [n for n, (ask, row) in enumerate(zip(asks, rows, strict=True)) if not ask[2]
             and not row.matched]
    if again:
        second = [wanted_for(asks[n][0], asks[n][1], "", n + 1) for n in again]
        for n, row in zip(again, set_match.match_rows(cfg, second, account), strict=True):
            rows[n] = row
    return rows


def _row_versions(rows: Sequence[Any], asks: Sequence[tuple[str, str, str]]) -> list[str]:
    """The version each matched row was asked under: the named one, Extended, or original."""
    said = []
    for row, (_, title, version) in zip(rows, asks, strict=True):
        if version:
            said.append(version)
        elif row.matched and row.title != title:
            said.append(EXTENDED)
        else:
            said.append("original")
    return said


def release_mates(cfg: config.Config, anchor: Anchor, anchor_id: str) -> tuple[list[Any], str]:
    """The other tracks on the anchor's release, and why there are none when unread."""
    from cratekit.label import catalogue

    if not anchor_id:
        return [], "the anchor itself has no match in the catalogue"
    found = catalogue.resolve(cfg)
    rows = found.search_tracks(anchor.artist, pairings.split_version(anchor.title)[0], 0)
    albums = set()
    for row in rows:
        if str(getattr(row, "id", "")) == anchor_id:
            album = getattr(row, "album", None)
            held = album.get("id") if isinstance(album, Mapping) else getattr(album, "id", None)
            if held:
                albums.add(str(held))
    if len(albums) != 1:
        return [], "the search did not name the anchor's one release"
    try:
        tracks, _year, _short = found.release_tracks(albums.pop())
    except catalogue.ReleaseUnresolvable as exc:
        return [], f"the anchor's release could not be read ({exc})"
    return [one for one in tracks if str(getattr(one, "id", "")) != anchor_id], ""


@dataclass(frozen=True, slots=True)
class Playlist:
    """One pairing playlist decided against the record and the account."""

    which: str
    name: str
    action: str
    remote_id: str = ""
    wanted: tuple[str, ...] = ()
    add: tuple[str, ...] = ()
    on_playlist: tuple[str, ...] = ()
    taken_off: tuple[str, ...] = ()
    refused: tuple[str, ...] = ()
    #: Every track the account's playlist holds now; empty before it is made.
    held: frozenset[str] = frozenset()

    def identity(self) -> dict[str, Any]:
        return {
            "which": self.which, "name": self.name, "action": self.action,
            "remote_id": self.remote_id, "add": list(self.add),
        }

    def said(self) -> dict[str, Any]:
        return {
            **self.identity(), "wanted": len(self.wanted), "on_playlist": len(self.on_playlist),
            "taken_off": len(self.taken_off), "refused": len(self.refused),
        }


def decide(cfg: config.Config, account, anchor: Anchor, which: str, name: str,
           wanted: Sequence[str], *, elsewhere: frozenset[str] = frozenset()) -> Playlist:
    """One playlist against its record: made new, or reused with only what is new added.

    ``elsewhere`` is every track the other playlist holds by its record or this
    plan, so a track is in one of the two, never both, run after run. A playlist
    served stale refuses (R-2966), since a track it left out was not taken off, and so
    does an old list as long as its count that lacks one this would say was (R-2991).
    """
    from cratekit.modules.outbound import whole

    ids = tuple(dict.fromkeys(one for one in wanted if one and one not in elsewhere))
    kept = pairing_record.kept(cfg, anchor.key, which)
    if kept is None:
        return Playlist(which, name, CREATE, wanted=ids, add=ids)
    again = "run crate setbuild --from-sets again"
    held = set(whole.whole(
        account, kept.remote_id, kept.name or name, again, origin=_ORIGIN,
        leaving=kept.added.intersection(ids),
    ))
    asked = kept.added | kept.refused
    return Playlist(
        which, kept.name or name, REUSE, kept.remote_id, ids,
        add=tuple(one for one in ids if one not in asked and one not in held),
        on_playlist=tuple(one for one in ids if one in held),
        taken_off=tuple(one for one in ids if one in kept.added and one not in held),
        refused=tuple(one for one in ids if one in kept.refused and one not in held),
        held=frozenset(held),
    )


@dataclass
class Plan:
    """Everything the gate is asked over, and the report beside it."""

    anchor: Anchor
    picks: list[Pick]
    close: Playlist
    related: Playlist
    folder: Any
    release_note: str = ""
    warnings: list[dict[str, str]] = field(default_factory=list)
    #: Guessed neighbours the catalogue matched only the other way round, by their old key.
    turned: dict[str, pairings.Neighbour] = field(default_factory=dict)

    @property
    def writes(self) -> bool:
        return bool(self.close.add or self.related.add)

    def placed(self, remote_id: str) -> str:
        """The playlist a track is on or is being added to, or ``""`` for neither.

        READ OFF THE PLAN AND THE ACCOUNT, never the ranking: a track first heard
        two away stays related when a later set plays it one away.
        """
        for one in (self.close, self.related):
            if remote_id and (remote_id in one.held or remote_id in one.add):
                return one.which
        return ""

    def identity(self) -> dict[str, Any]:
        from cratekit.modules.outbound import kinds

        return {
            "kind": "setbuild-from-sets", "anchor": self.anchor.key,
            "folder": kinds.token(self.folder),
            "close": self.close.identity(), "related": self.related.identity(),
        }


def plan_account(
    cfg: config.Config, anchor: Anchor, neighbours: Sequence[pairings.Neighbour], account
) -> Plan:
    """Match the anchor and every neighbour, then decide both playlists and the folder."""
    picks, note, flipped = resolved(cfg, anchor, neighbours, account)
    return plan_picks(cfg, anchor, account, picks, note, turned=flipped)


def resolved(
    cfg: config.Config, anchor: Anchor, neighbours: Sequence[pairings.Neighbour], account
) -> tuple[list[Pick], str, dict[str, pairings.Neighbour]]:
    """Every provider search the plan rests on: each pick, the release's note, what turned.

    What the gate freezes on its run (U1111), so a continue writes these answers
    rather than searching again for answers that may come back otherwise.
    """
    close, related = pairings.split(neighbours)
    asks = [(anchor.artist, *pairings.split_version(anchor.title))]
    listed = [*close, *related]
    asks += [(n.artist, n.title, n.version) for n in listed]
    rows = matched(cfg, account, asks)
    # A guessed order the catalogue cannot match is asked the other way round.
    unmatched = [n for n, one in enumerate(listed, start=1) if one.either_way and not rows[n].matched]
    swapped = [turned(listed[n - 1]) for n in unmatched]
    again = matched(cfg, account, [(t.artist, t.title, t.version) for t in swapped]) if swapped else []
    flipped: dict[str, pairings.Neighbour] = {}
    for n, other, row in zip(unmatched, swapped, again, strict=True):
        if row.matched:
            flipped[listed[n - 1].key] = other
            listed[n - 1], rows[n], asks[n] = other, row, (other.artist, other.title, other.version)
    versions = _row_versions(rows, asks)
    places = [pairings.CLOSE] * (1 + len(close)) + [pairings.RELATED] * len(related)
    displays = [anchor.display] + [n.display for n in listed]
    picks = [
        Pick(shown, place, row.remote_id, row.how, version if row.matched else "", row.reason)
        for shown, place, row, version in zip(displays, places, rows, versions, strict=True)
    ]
    left = [n for n in range(1, len(picks)) if not picks[n].remote_id]
    for n, found in zip(left, loosely(cfg, [listed[n - 1] for n in left]), strict=True):
        if found is not None:
            picks[n] = replace(
                picks[n], remote_id=found.pick.ref, how=loose.OFFERED,
                version=found.pick.version or "original", reason="", chosen=found.said,
            )
    mates, note = release_mates(cfg, anchor, rows[0].remote_id)
    for position, one in enumerate(mates, start=1):
        try:
            listed = match.read_row(one, origin=match.TIDAL, position=position)
            shown = f"{listed.artist} - {listed.listed}"
        except match.UnreadableList:
            # Named by its identifier: the release lists it, whatever it is called.
            shown = f"release track {one.id}"
        picks.append(Pick(shown, pairings.RELATED, str(one.id), "release"))
    return picks, note, flipped


def loosely(
    cfg: config.Config, neighbours: Sequence[pairings.Neighbour]
) -> list[loose.Loose | None]:
    """Each neighbour the strict match left out, picked loosely for the gate, or None.

    ONE MORE SEARCH, under the first artist and the bare title, the version
    named only when the tracklist named one. A neighbour a person answered in
    review, under any spelling the strict match asked, is never picked again.
    """
    if not neighbours:
        return []
    from cratekit.core import review
    from cratekit.export import set_match
    from cratekit.intake import candidates
    from cratekit.label import catalogue

    found = catalogue.resolve(cfg)
    said: list[loose.Loose | None] = []
    with review.open_store(cfg) as items:
        for position, n in enumerate(neighbours, start=1):
            version = loose.named_version(n.title, n.version)
            short = (loose.first_artist(n.artist), loose.bare_title(n.title))
            asked = wanted_for(*short, version, position)
            strict = [
                wanted_for(n.artist, n.title, n.version or EXTENDED, position),
                wanted_for(n.artist, n.title, n.version, position),
            ]
            if any(candidates.settled(items, one) is not None for one in strict):
                said.append(None)
                continue
            # Review items are keyed by the row alone, so the loose search's own
            # spelling may be one a person answered too: a rejection holds, an
            # acceptance is the pick, an open question leaves the search to run.
            answered = [
                candidates.settled(items, one)
                for one in (asked, wanted_for(*short, version or EXTENDED, position))
            ]
            answered = [one for one in answered if one is not None
                        and one.state != candidates.WAITING]
            if answered:
                one = answered[0]
                said.append(loose.accepted(one.track) if one.state == candidates.ACCEPTED
                            and one.track is not None else None)
                continue
            answer = set_match.search_answer(found, asked)
            said.append(loose.pick(n.artist, n.title, version, answer.candidates))
    return said


def plan_picks(
    cfg: config.Config, anchor: Anchor, account, picks: Sequence[Pick], note: str = "",
    *, turned: Mapping[str, pairings.Neighbour] | None = None,
) -> Plan:
    """Both playlists and the folder decided from the picks against the record and account.

    No provider search: only the reads a write needs, the account's folders and
    a reused playlist's tracks, so a frozen plan is decided again as cheaply.
    """
    from cratekit.modules.outbound import kinds

    picks = list(picks)
    close_ids = [p.remote_id for p in picks if p.playlist == pairings.CLOSE and p.remote_id]
    related_ids = [
        p.remote_id for p in picks
        if p.playlist == pairings.RELATED and p.remote_id
    ]
    folder = kinds.decide(cfg, pairing_record.FOLDER, account.folders())
    if folder.why:
        raise refuse(
            "setbuild-pairings-folder-ambiguous",
            f"{folder.why}, so the pairing playlists have no one folder to go in and nothing "
            f"was written",
            steps=(f"rename or merge the extra {pairing_record.FOLDER} folders on the account",),
            scope=Scope.RUN,
            origin=_ORIGIN,
        )
    # NEVER BOTH, ACROSS RUNS: what one playlist's record holds stays out of the
    # other, so a track first heard two away and later one away stays related.
    on_related = _recorded(cfg, anchor, pairings.RELATED)
    close_plan = decide(cfg, account, anchor, pairings.CLOSE, anchor.name, close_ids,
                        elsewhere=on_related)
    related_plan = decide(
        cfg, account, anchor, pairings.RELATED, anchor.name + RELATED_SUFFIX, related_ids,
        elsewhere=_recorded(cfg, anchor, pairings.CLOSE) | frozenset(close_plan.wanted),
    )
    plan = Plan(anchor, picks, close_plan, related_plan, folder, note, turned=dict(turned or {}))
    plan.warnings += _taken_warnings(cfg, plan)
    return plan


def _recorded(cfg: config.Config, anchor: Anchor, which: str) -> frozenset[str]:
    """Every track the anchor's ``which`` playlist was given, by its record.

    A refused track is not held there, so it may still be asked for on the other.
    """
    kept = pairing_record.kept(cfg, anchor.key, which)
    return frozenset() if kept is None else kept.added


def _taken_warnings(cfg: config.Config, plan: Plan) -> list[dict[str, str]]:
    """A reused playlist sync already holds as taken does not download what is added to it."""
    from cratekit.sync import playlists as sync_playlists

    taken = sync_playlists.taken_ids(cfg)
    said = []
    for one in (plan.close, plan.related):
        if one.action == REUSE and one.add and one.remote_id in taken:
            said.append({
                "code": "setbuild-pairings-taken",
                "message": (
                    f"{one.name} was downloaded already and is held as taken, so the next "
                    f"sync will not queue the {len(one.add)} track(s) this run adds to it"
                ),
            })
    return said


# ── applying ────────────────────────────────────────────────────────────────


def apply(cfg: config.Config, account, plan: Plan) -> dict[str, Any]:
    """Make each playlist not recorded, file it in the folder, and add what the plan names."""
    from cratekit.modules.outbound import adds, kinds

    done: dict[str, Any] = {}
    folder_id = ""
    for one in (plan.close, plan.related):
        if not one.add:
            done[one.which] = {"remote_id": one.remote_id, "created": False, "added": 0}
            continue
        remote_id, made = pairing_record.reserve(
            cfg, plan.anchor.key, one.which, one.name, lambda one=one: account.create_playlist(one.name)
        )
        if made:
            folder_id = folder_id or kinds.reserve(cfg, account, plan.folder)
            account.move_to_folder(remote_id, folder_id)
        added: list[str] = []
        refused: list[str] = []
        unconfirmed: list[str] = []
        for start in range(0, len(one.add), CHUNK):
            chunk = one.add[start : start + CHUNK]
            came = adds.add(account, remote_id, chunk)
            pairing_record.record_tracks(
                cfg, plan.anchor.key, one.which, added=came.landed, refused=came.refused
            )
            added += came.landed
            refused += came.refused
            unconfirmed += came.unconfirmed
        done[one.which] = {
            "remote_id": remote_id, "created": made, "added": len(added), "refused": len(refused),
            "unconfirmed": len(unconfirmed),
        }
    return done


# ── the report ──────────────────────────────────────────────────────────────


def _set_said(one: pairings.Found) -> dict[str, Any]:
    played = one.played
    return {
        "source": played.source, "identified_by": tracklists.IDENTIFIED_BY[played.source],
        "dj": played.dj, "title": played.title, "date": played.date, "url": played.url,
        "position": one.position,
        "near": [
            {"offset": near.offset, "track": near.entry.display,
             "identified": near.entry.identified}
            for near in one.near
        ],
    }


def payload(
    anchor: Anchor, answers: Sequence[tracklists.SourceRead], found: Sequence[pairings.Found],
    neighbours: Sequence[pairings.Neighbour], states: Mapping[str, str], plan: Plan,
) -> dict[str, Any]:
    """The ``plan/1`` payload: the ranking as items, the sets and sources in totals."""
    by_display = {p.display: p for p in plan.picks}
    items = [
        {
            "track": n.display, "version": n.version, "sets": n.sets, "nearest": n.nearest,
            "playlist": NOWHERE,
            "library": states.get(n.key, MISSING),
            "sources": [
                {"source": s, "identified_by": tracklists.IDENTIFIED_BY[s]} for s in n.sources
            ],
            "remote_id": by_display[n.display].remote_id if n.display in by_display else "",
            "asked_as": by_display[n.display].version if n.display in by_display else "",
            "left_out": by_display[n.display].reason if n.display in by_display else "",
            "matched": by_display[n.display].how if n.display in by_display else "",
            "picked": by_display[n.display].chosen if n.display in by_display else "",
        }
        for n in neighbours
    ]
    return restated({
        "items": items,
        "totals": {
            "count": len(items),
            "from_sets": True,
            "anchor": {"track": anchor.display, "owned": anchor.owned},
            "sources": [one.said() for one in answers],
            "sets": [_set_said(one) for one in found],
            "release": plan.release_note or "read",
            "left_out": [
                {"track": p.display, "reason": p.reason} for p in plan.picks if not p.remote_id
            ],
            "loose": [
                {"track": p.display, "picked": p.chosen} for p in plan.picks
                if p.how == loose.OFFERED and p.remote_id
            ],
        },
        "chunk": None,
    }, plan)


def restated(data: Mapping[str, Any], plan: Plan) -> dict[str, Any]:
    """The payload with what the account decides said again from ``plan``: a fresh copy.

    The digest, each item's playlist and both playlists' totals, the parts a
    frozen report (U1111) has decided again on a continue. The digest is the
    write set alone, :meth:`Plan.identity`: a left out row's search wording,
    its hits and pages, never moves it.
    """
    data = json.loads(json.dumps(data, default=str))
    data["digest"] = digest_of(plan.identity())
    for item in data["items"]:
        item["playlist"] = plan.placed(item["remote_id"]) or NOWHERE
    data["totals"]["playlists"] = {
        "folder": pairing_record.FOLDER,
        pairings.CLOSE: plan.close.said(), pairings.RELATED: plan.related.said(),
    }
    return data


def shown(data: Mapping[str, Any]) -> dict[str, Any]:
    """What the gate shows beside the plan, one fact per line."""
    totals = data["totals"]
    return {
        "anchor": totals["anchor"]["track"],
        "sets": [
            f"{s['dj']}, {s['title']} ({s['date'] or 'undated'}, {s['source']}): "
            + ", ".join(f"{n['offset']:+d} {n['track']}" for n in s["near"])
            for s in totals["sets"]
        ],
        "ranking": [f"{i['track']} ({i['sets']} set(s), {i['library']})" for i in data["items"]],
        "unread": [
            f"{s['source']}: {s['why']}" for s in totals["sources"]
            if s["failure"] in tracklists.UNREAD
        ],
        "not listed": [
            f"{s['source']}: {s['why']}" for s in totals["sources"]
            if s["failure"] == tracklists.NOT_LISTED
        ],
        "playlists": [
            f"{p['name']}: {p['action']}, add {len(p['add'])}"
            for p in (totals["playlists"][pairings.CLOSE], totals["playlists"][pairings.RELATED])
        ],
        "left out": [f"{x['track']}: {x['reason']}" for x in totals["left_out"]],
        # A pick the strict match refused, written only by this gate's answer (U1147).
        "loose picks": [f"{x['track']}: {x['picked']}" for x in totals["loose"]],
        **({"asked as": totals["anchor"]["asked_as"]} if totals["anchor"].get("asked_as") else {}),
    }


# ── the plan the gate froze ─────────────────────────────────────────────────

#: The shape of what the gate freezes on its run (U1111). A record of another
#: shape is planned afresh: the answer still binds the digest, so nothing
#: unseen is written, it only costs the searches again.
FROZEN_VERSION = 2

#: The screen's line naming what the write set changed since the answer, or
#: with none yet, since it was last shown.
CHANGED = "changed since it was shown"


@dataclass(frozen=True, slots=True)
class Frozen:
    """What a planning run froze at its gate, read back off the run record."""

    picks: tuple[Pick, ...]
    report: dict[str, Any]
    warnings: list[dict[str, str]]
    #: Each write set the gate offered that is still worth naming against, by
    #: its digest: the one last offered and the one a recorded answer is bound
    #: to, so a stale screen names what moved since the answer however often
    #: the run is continued without a new one.
    writes: dict[str, dict[str, Any]]


#: The pick fields frozen, every one a string.
_PICK_FIELDS = ("display", "playlist", "remote_id", "how", "version", "reason", "chosen")

#: The report totals :func:`shown` reads, so a report missing one is not thawed.
_TOTALS_READ = ("anchor", "sources", "sets", "left_out", "loose")


def freeze(plan: Plan, data: Mapping[str, Any], warnings: Sequence[Mapping[str, str]],
           writes: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """The run's record of the plan its gate offers, as JSON: the searches' answers and the report."""
    return json.loads(json.dumps({
        "version": FROZEN_VERSION,
        "anchor": plan.anchor.key,
        "picks": [{name: getattr(p, name) for name in _PICK_FIELDS} for p in plan.picks],
        "report": {key: value for key, value in data.items() if key != "digest"},
        "warnings": list(warnings),
        "writes": dict(writes),
    }, default=str))


def _strings(one: Any, names: Sequence[str]) -> bool:
    return isinstance(one, dict) and all(isinstance(one.get(name), str) for name in names)


def thawed(held: Any, anchor: Anchor) -> Frozen | None:
    """The frozen plan for ``anchor``, or None for a record this build cannot read as one.

    Every field is checked for the shape :func:`freeze` writes, never coerced,
    so a damaged record is planned afresh rather than read as a plan.
    """
    if not isinstance(held, dict) or held.get("version") != FROZEN_VERSION:
        return None
    picks, report = held.get("picks"), held.get("report")
    warnings, writes = held.get("warnings"), held.get("writes")
    if not (
        held.get("anchor") == anchor.key
        and isinstance(picks, list) and all(_strings(p, _PICK_FIELDS) for p in picks)
        and isinstance(report, dict) and isinstance(report.get("items"), list)
        and all(isinstance(i, dict) and isinstance(i.get("remote_id"), str) for i in report["items"])
        and isinstance(report.get("totals"), dict)
        and all(name in report["totals"] for name in _TOTALS_READ)
        and isinstance(warnings, list) and all(_strings(w, ("code", "message")) for w in warnings)
        and isinstance(writes, dict) and all(isinstance(w, dict) for w in writes.values())
    ):
        return None
    return Frozen(
        tuple(Pick(**{name: p[name] for name in _PICK_FIELDS}) for p in picks),
        report, [dict(w) for w in warnings], {str(d): w for d, w in writes.items()},
    )


def differences(before: Mapping[str, Any], after: Mapping[str, Any],
                picks: Sequence[Pick]) -> list[str]:
    """Each playlist and track the write set changed, ``before`` the one answered, ``after`` now."""
    names = {p.remote_id: p.display for p in picks if p.remote_id}
    said = []
    for key in ("anchor", "folder"):
        if before.get(key) != after.get(key):
            said.append(f"the {key}: was {before.get(key)!r}, now {after.get(key)!r}")
    for which in (pairings.CLOSE, pairings.RELATED):
        was, now = before.get(which) or {}, after.get(which) or {}
        name = now.get("name") or was.get("name") or which
        for key in ("name", "action", "remote_id"):
            if was.get(key) != now.get(key):
                said.append(f"{name}: {key} was {was.get(key)!r}, now {now.get(key)!r}")
        old, new = list(was.get("add") or ()), list(now.get("add") or ())
        said += [f"{name}: now adds {names.get(one, one)}" for one in new if one not in old]
        said += [f"{name}: no longer adds {names.get(one, one)}" for one in old if one not in new]
        if old != new and sorted(old) == sorted(new):
            said.append(f"{name}: adds the same tracks in another order")
    if not said and before != after:
        said.append("the write set, in a field this build does not name")
    return said


def _read_warnings(anchor: Anchor, answers: Sequence[tracklists.SourceRead]) -> list[dict[str, str]]:
    """A source unread, or listing no page for the anchor, said beside the sets it gave."""
    return [
        {"code": "setbuild-source-unread",
         "message": f"{one.source} could not be read ({one.failure}: {one.why}), so its sets "
                    f"are missing from this report"}
        for one in answers if one.failure in tracklists.UNREAD
    ] + [
        {"code": "setbuild-source-not-listed",
         "message": f"{one.source} lists no page for {anchor.display} ({one.why}), so it has "
                    f"no sets in this report"}
        for one in answers if one.failure == tracklists.NOT_LISTED
    ]


def from_sets(
    ctx, cfg: config.Config, anchor: Anchor, *, get: Callable | None = None,
    saved: Sequence[Path] = (),
) -> Envelope:
    """The whole run: read, rank, mark, plan, ask, and write what was approved.

    A CONTINUE APPLIES THE PLAN ITS GATE SHOWED (U1111): the planning run freezes
    the searches' answers and the report on the run, beside the gate's offer,
    and a continued run decides only the write set again from them, against the
    record and the account, reading no set page and searching nothing. The
    digest is that write set, so it refuses only when what is written changed,
    and the screen names each playlist and track that did.
    """
    from cratekit.modules.outbound import account as account_module

    spec = ctx.entry.gates[0]
    held = ctx.run.frozen.get(spec.name)
    frozen = thawed(held, anchor) if held is not None else None
    if frozen is None:
        getter = get or page_getter(cfg)
        answers = tracklists.read_sources(
            anchor.artist, anchor.title, getter, readers(anchor, saved)
        )
        asked = anchor
        short = shortest(anchor)
        # THE SITES SEARCHED BY SPELLING are asked again when none of them found
        # the anchor; saved pages are read whatever the spelling, so are kept.
        searched = readers(anchor)
        if short is not None and not pairings.found_in(
            (one for a in answers if a.source in searched for one in a.sets),
            anchor.artist, anchor.title,
        ):
            asked = short
            answers = (
                *tracklists.read_sources(short.artist, short.title, getter, searched),
                *(a for a in answers if a.source not in searched),
            )
        found = found_or_refuse(asked, answers, also=anchor if asked is not anchor else None)
        neighbours, states = marked(cfg, pairings.ranked(found))
        account = account_module.resolve(cfg)
        plan = plan_account(cfg, anchor, neighbours, account)
        for key, other in plan.turned.items():
            states[other.key] = states.get(key, MISSING)
        neighbours = tuple(plan.turned.get(n.key, n) for n in neighbours)
        data = payload(anchor, answers, found, neighbours, states, plan)
        read = _read_warnings(asked, answers)
        if asked is not anchor:
            data["totals"]["anchor"]["asked_as"] = asked.display
            read.append({
                "code": "setbuild-anchor-shortened",
                "message": f"neither set79 nor MixesDB lists {anchor.display} under that "
                           f"spelling, so they were asked for it as {asked.display}",
            })
    else:
        account = account_module.resolve(cfg)
        plan = plan_picks(cfg, anchor, account, frozen.picks)
        data = restated(frozen.report, plan)
        read = frozen.warnings
    warnings = read + plan.warnings
    context = shown(data)
    now = plan.identity()
    # NAMED AGAINST WHAT THE ANSWER BOUND, else what was last offered, so a
    # second continue with no new answer still names what moved since it.
    answered = ctx.run.decisions.get(spec.name)
    bound = answered.digest if answered is not None else None
    kept = frozen.writes if frozen is not None else {}
    before = kept.get(bound or "") or kept.get(ctx.run.offers.get(spec.name, ""))
    if before is not None and before != now:
        context[CHANGED] = differences(before, now, plan.picks)
    # Frozen before the gate is asked, so the record the refusal saves holds it
    # beside the offer, and a stale offer's next answer binds this write set.
    writes = {d: w for d, w in kept.items() if d == bound}
    writes[data["digest"]] = now
    ctx.run.frozen[spec.name] = freeze(plan, data, read, writes)
    option = ctx.gate.require(spec, plan=data, context=context)
    if option != "apply" or not plan.writes:
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=warnings)
    data["totals"]["applied"] = apply(cfg, account, plan)
    return ctx.envelope(data=data, outcome=Outcome.OK, warnings=warnings)


__all__ = [
    "CHANGED", "CREATE", "EXTENDED", "FROZEN_VERSION", "MISSING", "NOWHERE", "OWNED", "RELATED_SUFFIX",
    "REUSE", "UNSURE", "Anchor", "Frozen", "Pick", "Plan", "Playlist", "apply", "decide", "differences",
    "found_or_refuse", "freeze", "from_sets", "matched", "marked", "owned_states", "page_getter",
    "loosely", "payload", "plan_account", "plan_picks", "readers", "release_mates", "resolved",
    "restated", "shortest", "shown", "thawed", "turned", "unowned", "wanted_for",
]
