"""The plan held across the two gates, and the check before the write that refuses a moved list (U209, U304)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any

from cratekit.acquire import listing as provider_listing
from cratekit.core import config, rb_writer
from cratekit.core.cause import CratekitError, refuse
from cratekit.intake import cli as intake_cli
from cratekit.sync import pair_merge, pair_plan, pair_rename, pair_stopped, unavailable
from cratekit.sync.pair_model import (
    _ORIGIN,
    ACCOUNT_GATE,
    BROUGHT_REASONS,
    FOLDER_CREATE,
    REKORDBOX_GATE,
    STEP_ACCOUNT,
    STEP_DONE,
    STEP_MADE,
    STEP_MAKING,
    STEP_MOVING,
    STEP_ORDERING,
    STEP_QUEUED,
    STEP_REKORDBOX,
    Named,
    PairPlan,
    Place,
    Relinked,
    Target,
    UnreadMove,
    _synced_said,
    scoped_tops,
)
from cratekit.sync.pair_read import pair_jobs
from cratekit.sync.pair_screen import Plan, Unpaired
from cratekit.sync.pair_write import PairSteps, _made_here
from cratekit.write import playlist_pair

#: The kind a held plan is filed under.
HELD_KIND = "sync.pair"


#: The warning a command carries when it planned again instead of using its run's held plan.
REPLANNED = "sync-pair-replanned"


#: The two gates whose offers a held plan must match.
GATES = (REKORDBOX_GATE, ACCOUNT_GATE)



def _held_classes() -> dict[str, type]:
    """Every class a plan holds, by name: the closed registry the held plan reads back through."""
    from cratekit.modules.outbound import pairs
    from cratekit.sync import pair_discover

    classes = (
        Plan,
        PairPlan,
        Target,
        Named,
        Place,
        Relinked,
        Unpaired,
        UnreadMove,
        pair_merge.Merged,
        pair_merge.Call,
        playlist_pair.Change,
        pair_discover.Home,
        pair_discover.Listed,
        pairs.Miss,
    )
    return {kind.__name__: kind for kind in classes}



def _spent() -> int:
    """The provider calls this process has made, read around each phase."""
    from cratekit.core import provider_gate

    return provider_gate.process_spend().calls



def _asked(wanted: Sequence[Target], every: bool) -> dict[str, Any]:
    """What a plan was made for: the pairs asked and whether every pair was, as plain JSON."""
    return {
        "every": every,
        "targets": [[one.account_id, one.rekordbox_id, one.marked] for one in wanted],
    }



#: U1095. The held plan's mark that its pairs' held moves were read with it.
MOVES_READ = "held_moves_read"


def _held_plan(
    run_id: str, offered: Mapping[str, str], asked: Mapping[str, Any]
) -> tuple[Plan | None, int, str]:
    """The plan held for this run, the calls its plan took, and why not when there is none.

    It answers only when it digests to EVERY offer this run recorded and was
    made for the pairs this command asks for; otherwise the plan is made
    again and the gates refuse it stale if it moved.
    """
    from cratekit.sync import held_plan

    planned, digest, extra, why = held_plan.load(
        run_id, HELD_KIND, registry=_held_classes(), digest_of=lambda one: one.digest
    )
    if planned is None:
        return None, 0, why
    if not isinstance(planned, Plan):
        return None, 0, "the held plan is not a plan of this verb"
    if extra.get(MOVES_READ) is not True:
        # U1095. HELD BEFORE ITS HELD MOVES WERE READ, so its rekordbox half
        # would read as adds only though it may move rows already there.
        return None, 0, "the held plan was made before it read what its write moves"
    moved = sorted(gate for gate, offer in offered.items() if offer != digest)
    if moved:
        return None, 0, f"the held plan is not the plan {', '.join(moved)} showed"
    if extra.get("asked") != dict(asked) and extra.get("asked") != _asked_before(
        run_id, asked, planned, digest
    ):
        # THE SAME RUN, OTHER PAIRS: another playlist named, or a pair marked or forgotten.
        return None, 0, "the held plan was made for other pairs than this command asks for"
    calls = extra.get("plan_calls")
    return planned, calls if isinstance(calls, int) and calls >= 0 else 0, ""



def _asked_before(
    run_id: str, asked: Mapping[str, Any], planned: Plan, digest: str
) -> dict[str, Any]:
    """What this command asks for, read as it was before this run's own write began (U210).

    A write stopped part way has made and marked pairs, so a sync of every
    pair would no longer ask what the held plan was made for though only this
    run moved it. The pairs its recorded steps account for are read back as
    the plan read them: a made side's new pair left out, a touched pair with
    the plan's mark.
    """
    from cratekit.sync import held_plan

    steps, _why = held_plan.load_steps(run_id, digest)
    if not steps.started():
        return dict(asked)
    made_for: set[str] = set()
    made_from: set[str] = set()
    marked: dict[str, bool] = {}
    for one in planned.pairs:
        record = _steps_of(steps, one)
        if one.target.new and record.has(STEP_MAKING):
            made_for.add(one.target.rekordbox_id)
        elif one.target.rekordbox_new and record.has(STEP_REKORDBOX):
            made_from.add(one.target.account_id)
        elif one.target.account_id and steps.done.get(one.target.key):
            marked[one.target.account_id] = one.target.marked
    targets = []
    for account_id, rekordbox_id, mark in asked.get("targets") or ():
        if rekordbox_id in made_for or account_id in made_from:
            continue
        targets.append([account_id, rekordbox_id, marked.get(account_id, mark)])
    return {**dict(asked), "targets": targets}



def _hold(run_id: str, planned: Plan, calls: int, asked: Mapping[str, Any]) -> str:
    """Hold this command's plan under its run, and answer why not, or the empty string."""
    from cratekit.sync import held_plan

    return held_plan.hold(
        run_id,
        HELD_KIND,
        planned,
        registry=_held_classes(),
        digest=planned.digest,
        extra={"plan_calls": calls, "asked": dict(asked), MOVES_READ: True},
    )



def _release(run_id: str) -> None:
    from cratekit.sync import held_plan

    held_plan.release(run_id)



#: The side a made rekordbox playlist's home is named on when it moved.
HOME_SIDE = "rekordbox-home"



#: R-2964. Added where only the first track differs and the pair was synced lately.
OPENING_UNSURE = (
    ", its first track alone, which is either an old read or a change made on the "
    "account since, and nothing it serves tells which"
)


@dataclass(frozen=True, slots=True)
class Moved:
    """One list the check before the write found other than the plan read it (U209)."""

    side: str
    playlist_id: str
    name: str
    why: str
    #: U1144. The account listing read now holds other tracks than the plan
    #: read, so the read the plan was made from no longer stands.
    listed: bool = False
    #: R-2926. The provider served it out of step and it holds no track put there
    #: since the plan (R-3094), so nothing says it moved and
    #: the run goes on once it is served as it stands.
    lags: bool = False

    def shown(self) -> dict[str, str]:
        return {
            "side": self.side,
            "playlist_id": self.playlist_id,
            "name": self.name,
            "why": self.why,
        }

    def said(self) -> str:
        from cratekit.modules.outbound.pairs import ACCOUNT_SIDE
        if self.side == HOME_SIDE:
            return f"the rekordbox playlist to be made at {self.name!r}: {self.why}"
        where = "the account playlist" if self.side == ACCOUNT_SIDE else "the rekordbox playlist"
        if self.side == "account-folder":
            where = "the account folder"
        if self.side == "library":
            where = "the acquisitions queued for"
        named = f"{where} {self.name!r} ({self.playlist_id})" if self.playlist_id else (
            f"{where} {self.name!r}"
        )
        return f"{named} {self.why}"



def check(
    cfg: config.Config, planned: Plan, steps: Any = None, *, store, unread: str = "",
    continues: str = "", planned_at: str = "",
) -> dict[str, tuple[str, ...]]:
    """Refuse a write whose lists moved since the plan the gates showed, before anything is written.

    U209. A held plan is not made again, so this reads every list the write
    is merged from against what the plan read: rekordbox memberships, account
    listings with their shortfall, rows to add, a made side's folder or home,
    and where a product paired playlist stands. EVERY PAIR, whichever gate
    applied, since each side's writes were merged from both. It never matches
    a track. Anything moved refuses ``decision-stale`` naming every list,
    and the held read of each account playlist read other than the plan read
    it is let go (U1144), so the next plan is made from the account. ``continues``
    is the command that continues this run, named when only the provider is waited on, and
    ``planned_at`` when its plan was held, which tells a track put on the account since.

    Answers each account listing as read, every unread track in its place
    (R-1264), so a pair with nothing to write there keeps it as its snapshot.

    ``steps`` (U210) is what an earlier command of the run wrote. A done pair
    is not read; a part written pair is read only for what its own write
    could not have done.
    """
    from cratekit.label import catalogue
    from cratekit.modules.outbound import pairs
    from cratekit.modules.outbound.pairs import ACCOUNT_SIDE, REKORDBOX_SIDE
    from cratekit.sync import pair_held, pair_read

    def of(one: PairPlan) -> PairSteps:
        return PairSteps(steps, one.target.key)

    # THE PAIRS DOCUMENT AS THE WRITE WILL FIND IT, read once.
    document = pairs.PairStore(cfg)._document()
    todo = [one for one in planned.pairs if not of(one).has(STEP_DONE)]
    begun = steps is not None and steps.started()
    # U210. THE ACCOUNT PLAYLISTS THIS RUN MADE, recorded made or begun and reserved here.
    ours: dict[str, str] = {}
    for one in planned.pairs:
        if not one.target.new:
            continue
        made_id = of(one).get(STEP_MADE)
        if isinstance(made_id, str) and made_id:
            ours[one.target.key] = made_id
        elif of(one).has(STEP_MAKING):
            for pair in document.pairs.values():
                if _made_here(pair, one):
                    ours[one.target.key] = pair.account_id
                    break
    # And the root folders it made: a folder a made pair began in, recorded.
    our_folders = {
        one.place.folder: document.folders[one.place.folder].folder_id
        for one in planned.pairs
        if one.target.new
        and one.place is not None
        and one.place.action == FOLDER_CREATE
        and of(one).has(STEP_MAKING)
        and one.place.folder in document.folders
    }
    moved: list[Moved] = []
    listed: dict[str, tuple[str, ...]] = {}
    on_account = [one for one in todo if not one.target.new or one.target.key in ours]
    if on_account:
        found = catalogue.resolve(cfg)
        for one in on_account:
            account_id = one.target.account_id or ours[one.target.key]
            there = _left_there(one, of(one), document.pairs.get(account_id))
            doubt = _as_planned(one, of(one), document.pairs.get(account_id), there)
            try:
                # READ AS THE PLAN READ IT (R-1264), with its unpaged read beside (U226).
                listing = intake_cli.list_playlist_readable(
                    found, account_id, current=True, doubt=doubt
                )
            except CratekitError as exc:
                if exc.cause.reason not in BROUGHT_REASONS:
                    raise
                moved.append(
                    Moved(
                        ACCOUNT_SIDE,
                        account_id,
                        one.name,
                        f"could not be listed ({exc.cause.message})",
                    )
                )
                continue
            if listing.window == provider_listing.WINDOW_LAGS:
                # U226. Neither read is the playlist as it stands: read as moved.
                moved.append(
                    Moved(
                        ACCOUNT_SIDE,
                        account_id,
                        one.name,
                        "reads one way through its pages and another through the "
                        "provider's unpaged read, so it may lag a recent change",
                        lags=True,
                    )
                )
                continue
            if listing.window == provider_listing.WINDOW_STALE and _old_place_alone(
                one, document.pairs.get(account_id), there, listing
            ):
                # R-3111. NO MOVE, so the write goes on from the order the plan read.
                listing = replace(
                    listing, window=provider_listing.WINDOW_AGREES, order=one.account_listed
                )
            if listing.window == provider_listing.WINDOW_STALE:
                # R-2926. Served from before a recent change, so never read as withheld.
                written = pair_read.moment(_last_write(of(one), document.pairs.get(account_id)))
                gained = _gained(one, listing, pair_read.moment(planned_at))
                moved.append(
                    Moved(
                        ACCOUNT_SIDE,
                        account_id,
                        one.name,
                        _old_said(one, listing, there, written)
                        + (f", and it has gained {gained} track(s) since the plan" if gained else ""),
                        # R-3094. A CONTINUE WOULD BE REFUSED over a track put there since.
                        listed=bool(gained),
                        lags=not gained,
                    )
                )
                continue
            now = pair_merge.distinct(listing.tracks)
            again = _put_back(one, listing)
            if again:
                moved.append(
                    Moved(
                        ACCOUNT_SIDE,
                        account_id,
                        one.name,
                        f"holds {len(again)} track(s) put there again since the plan, which takes them off",
                        listed=True,
                    )
                )
                continue
            withheld = listing.short.block() if listing.short is not None else None
            # AS A SET (R-1264): where an unread track sits decides nothing the merge did,
            # but for one whose row goes where the plan read it listed (R-3043), and one
            # whose move would have the account's order lead a new plan (R-3111), below.
            unread_moved = set(listing.unread) != {named.remote_id for named in one.unread}
            #: R-1264. Said when only the tracks it cannot read moved.
            unread_said = "lists a different set of tracks it cannot read than the plan read"
            #: R-2995. SAID, NOT WAITED ON, as a list not yet written over is below.
            unsure = (
                "holds a track this pair's own write took off" + OPENING_UNSURE
                if there is not None and there.opening_alone(listing.order)
                else ""
            )
            if one.target.new or of(one).has(STEP_ACCOUNT):
                # U210. PART WRITTEN BY THIS RUN: only its own write's doing.
                why = _beyond(one, now, ordering=_ordered_by_this_run(one, of(one))) or unsure
                if why:
                    moved.append(Moved(ACCOUNT_SIDE, account_id, one.name, why, listed=True))
                elif not one.target.new and withheld != one.withheld:
                    moved.append(
                        Moved(
                            ACCOUNT_SIDE,
                            account_id,
                            one.name,
                            "withholds a different number of tracks than the plan read",
                            listed=True,
                        )
                    )
                elif unread_moved:
                    moved.append(
                        Moved(ACCOUNT_SIDE, account_id, one.name, unread_said, listed=True)
                    )
                else:
                    # U220. The listing a refused order is checked against (R-1264).
                    listed[account_id] = tuple(listing.order)
            elif now != tuple(one.account_now):
                # R-2964. SAID, NOT WAITED ON: a new run reads it again and leaves the pair out.
                swapped = doubt is not None and pair_held.opening_alone(
                    listing.order, doubt, one.account_now
                )
                moved.append(
                    Moved(
                        ACCOUNT_SIDE,
                        account_id,
                        one.name,
                        _differs(one.account_now, now)
                        + (OPENING_UNSURE if swapped else ""),
                        listed=True,
                    )
                )
            elif unsure:
                # The run's steps are gone, so only the pair says this list was written over.
                moved.append(Moved(ACCOUNT_SIDE, account_id, one.name, unsure, listed=True))
            elif withheld != one.withheld:
                moved.append(
                    Moved(
                        ACCOUNT_SIDE,
                        account_id,
                        one.name,
                        "withholds a different number of tracks than the plan read",
                        listed=True,
                    )
                )
            elif unread_moved:
                moved.append(
                    Moved(ACCOUNT_SIDE, account_id, one.name, unread_said, listed=True)
                )
            elif _unread_replaced(one, listing.order):
                moved.append(
                    Moved(
                        ACCOUNT_SIDE,
                        account_id,
                        one.name,
                        "lists a track it cannot read in another place than the plan read",
                        listed=True,
                    )
                )
            elif _unread_leads(one, document.pairs.get(account_id), listing.order, listing.dates):
                moved.append(
                    Moved(
                        ACCOUNT_SIDE,
                        account_id,
                        one.name,
                        "lists a track with no title or no artist in another place than the "
                        "plan read, so it may have been moved there since",
                        listed=True,
                    )
                )
            else:
                # EVERY ID IN ITS PLACE (R-1264), the snapshot a pair with nothing to write keeps.
                listed[account_id] = tuple(listing.order)
    brought = [one for one in todo if one.target.rekordbox_new and one.home is not None]
    folders = document.folders
    made = [
        one
        for one in todo
        if one.target.new and one.place is not None and one.target.key not in ours
    ]
    if brought:
        from cratekit.modules.outbound import account as outbound_account

        remote = outbound_account.resolve(cfg)
        seen: dict[str, dict[str, str]] = {}
        for one in brought:
            recorded = folders.get(one.target.folder)
            listing: dict[str, str] = {}
            if recorded is not None:
                if recorded.folder_id not in seen:
                    seen[recorded.folder_id] = dict(remote.folder_playlists(recorded.folder_id))
                listing = seen[recorded.folder_id]
            if listing.get(one.target.account_id) != one.target.title:
                # TAKEN OUT OF THE SYNCED FOLDER OR RETITLED since the plan.
                moved.append(
                    Moved(
                        ACCOUNT_SIDE,
                        one.target.account_id,
                        one.name,
                        f"is no longer titled {one.target.title!r} in the account folder "
                        f"{one.target.folder!r}",
                    )
                )
    # U210. A JOB THIS RUN QUEUED is its own, never another sync's.
    asking = [one for one in todo if one.acquire and not of(one).has(STEP_QUEUED)]
    if asking:
        # R-1385. EVERY PAIR'S JOBS, since a plan made now would name a track
        # any of them holds as awaiting.
        now = {
            str(item)
            for job in pair_jobs(cfg, store)
            for item in (job.payload or {}).get(intake_cli.TRACKS) or {}
        }
        for one in asking:
            owner = one.target.account_id
            again = sorted(set(one.acquire) & now)
            if again:
                # ANOTHER SYNC QUEUED THEM SINCE THE PLAN; never queued twice.
                moved.append(
                    Moved(
                        "library",
                        owner,
                        one.name,
                        f"include {len(again)} track(s) another sync queued since the plan",
                    )
                )
    if made:
        from cratekit.modules.outbound import account as outbound_account

        remote = outbound_account.resolve(cfg)
        root: dict[str, str] | None = None
        inside: dict[str, dict[str, str]] = {}
        for one in made:
            place = one.place
            assert place is not None
            # U210. A FOLDER THIS RUN MADE for an earlier pair counts as found.
            folder_id = place.folder_id or our_folders.get(place.folder, "")
            if folder_id:
                if root is None:
                    root = dict(remote.folders())
                if folder_id not in root:
                    moved.append(
                        Moved(
                            "account-folder",
                            folder_id,
                            place.folder,
                            "is no longer a root folder on the account",
                        )
                    )
                    continue
                if folder_id not in inside:
                    inside[folder_id] = dict(remote.folder_playlists(folder_id))
                if place.title in inside[folder_id].values():
                    moved.append(
                        Moved(
                            "account-folder",
                            folder_id,
                            place.folder,
                            f"now holds a playlist titled {place.title!r}",
                        )
                    )
            elif place.action == FOLDER_CREATE:
                if root is None:
                    root = dict(remote.folders())
                if place.folder in root.values():
                    moved.append(
                        Moved(
                            "account-folder",
                            "",
                            place.folder,
                            "is now a root folder on the account, which the plan was to make",
                        )
                    )
    from cratekit.core import active_taxonomy
    from cratekit.favorites import placement
    from cratekit.sync import pair_discover, pair_reverse

    taxonomy = active_taxonomy.load(cfg)
    favorites = placement.source_name(taxonomy)
    skip = cfg.outbound.pair_skip_folders
    twin_homes = cfg.outbound.twin_homes
    db = rb_writer.open_db(
        rb_writer.live_db_path(cfg), require_closed=False, check_app_version=False, cfg=cfg
    )
    try:
        tops, catalog = scoped_tops(cfg, db)
        discovered: dict[str, Any] = {}
        if any(one.place is not None for one in planned.pairs):
            made_here = set(ours.values())
            discovered = {
                found.rekordbox_id: found
                for found in pair_discover.discover(
                    db,
                    tops=tops,
                    favorites=favorites,
                    skip=skip,
                    # U210. NOT THE PAIRS THIS RUN MADE, found unpaired by the plan.
                    paired=(
                        pair.rekordbox_id
                        for pair in document.pairs.values()
                        if pair.account_id not in made_here
                    ),
                    released=document.released.rekordbox,
                    mirrored=pair_discover.mirrored_wip(cfg),
                    catalog=catalog,
                    sift=pair_discover.sift_marks(cfg),
                    twin_tops=twin_homes.values(),
                    word_tops=cfg.outbound.twin_name_homes.values(),
                ).found
            }
        for one in todo:
            landed = of(one).get(STEP_REKORDBOX)
            landed = landed if isinstance(landed, dict) and landed.get("playlist_id") else None
            if landed is not None:
                # U210. A COMMIT THIS RUN LANDED is read against what it left.
                _landed_moved(db, one, landed, moved)
                continue
            if one.target.rekordbox_new:
                # U202. THE HOME IT IS MADE AT, read now so a change stops the
                # sync before any pair is written.
                try:
                    pair_reverse.recheck(db, one.home, one.change.order)
                except CratekitError as exc:
                    if exc.cause.reason != "decision-stale":
                        raise
                    moved.append(Moved(HOME_SIDE, "", one.home.where, _reworded(exc.cause.message)))
                    continue
                now = pair_discover.home_of(
                    db, one.target.folder, one.target.title, tops=tops, favorites=favorites,
                    skip=skip, twin_homes=twin_homes,
                    twin_name_homes=cfg.outbound.twin_name_homes,
                )
                if now != one.home:
                    moved.append(
                        Moved(
                            HOME_SIDE,
                            "",
                            one.home.where,
                            "its place moved since the plan"
                            + (f" ({now})" if isinstance(now, str) else f", it now goes at {now.where!r}"),
                        )
                    )
                continue
            there = playlist_pair.read_playlist(db, one.target.rekordbox_id)
            if there is None or there.removed or not there.plain:
                moved.append(
                    Moved(
                        REKORDBOX_SIDE,
                        one.target.rekordbox_id,
                        one.rekordbox_name,
                        "is no longer a live plain playlist",
                    )
                )
                continue
            if there.memberships() != tuple(tuple(row) for row in one.rekordbox_before):
                moved.append(
                    Moved(
                        REKORDBOX_SIDE,
                        one.target.rekordbox_id,
                        one.rekordbox_name,
                        _differs(
                            [content for content, _row in one.rekordbox_before],
                            [content for content, _row in there.memberships()],
                            rows=True,
                        ),
                    )
                )
                continue
            if why := pair_rename.moved(db, one):
                moved.append(Moved(REKORDBOX_SIDE, one.target.rekordbox_id, one.rekordbox_name, why))
                continue
            if one.place is not None:
                # A DISCOVERED PLAYLIST IS READ AS DISCOVERY READS IT NOW, still
                # found under the same account folder and title.
                now_found = discovered.get(one.target.rekordbox_id)
                if now_found is None or (now_found.folder, now_found.title) != (
                    one.place.folder,
                    one.place.title,
                ):
                    moved.append(
                        Moved(
                            REKORDBOX_SIDE,
                            one.target.rekordbox_id,
                            one.rekordbox_name,
                            "was moved since the plan, and "
                            + (
                                f"would now be made as {now_found.title!r} in "
                                f"{now_found.folder!r}"
                                if now_found is not None
                                else "is no longer one a sync of every pair would make"
                            ),
                        )
                    )
                    continue
            held = document.pairs.get(one.target.account_id)
            if held is not None and held.made:
                # A PLAYLIST THE PRODUCT PAIRS BY ITSELF IS KEPT ONLY WHERE
                # DISCOVERY WOULD FIND IT (U198); one moved away since is never written.
                why = pair_discover.left_behind(db, there, favorites=favorites, skip=skip)
                if why:
                    moved.append(
                        Moved(
                            REKORDBOX_SIDE,
                            one.target.rekordbox_id,
                            one.rekordbox_name,
                            f"was moved since the plan and is now {why}",
                        )
                    )
                    continue
            gone = sorted(set(one.change.adds) - set(playlist_pair.content(db, one.change.adds)))
            if gone:
                moved.append(
                    Moved(
                        REKORDBOX_SIDE,
                        one.target.rekordbox_id,
                        one.rekordbox_name,
                        f"would gain {len(gone)} row(s) that are no longer live rows of the "
                        f"collection",
                    )
                )
        for lost in planned.unpaired:
            if lost.gone != REKORDBOX_SIDE:
                continue
            # A MADE PAIR LET GO FOR ITS REKORDBOX SIDE is let go only while
            # that side is still gone or still where no pair is kept.
            there = playlist_pair.read_playlist(db, lost.rekordbox_id)
            if there is None or there.removed or not there.plain:
                continue
            if not pair_discover.left_behind(db, there, favorites=favorites, skip=skip):
                moved.append(
                    Moved(
                        REKORDBOX_SIDE,
                        lost.rekordbox_id,
                        lost.rekordbox_name or there.name,
                        "is back where its pair is kept since the plan, which unpaired it",
                    )
                )
    finally:
        rb_writer.close_db(db)
    if moved:
        raise _stale(cfg, moved, begun=begun, unread=unread, continues=continues)
    return listed



#: U1144. The remedy of a stale refusal, true once the moved lists' reads are let go.
AGAIN = (
    "run crate sync pair again as a new run, without --run, and answer both gates over "
    "the plan it shows now; a continue of this run reads its held plan and refuses again"
)


def _put_back(one: PairPlan, listing: intake_cli.Readable) -> list[str]:
    """The tracks the plan takes off that a person put on the account again since, in this run's stop or before its write.

    TOLD BY THE ACCOUNT'S OWN DATE of each one still listed, against the date the plan read
    (R-3065). A LATER ONE ALONE, and with no date on either side it is not told, so a removal
    that never landed, or was never dated, is made as the gates showed. ONE A SYNC PUT THERE
    ITSELF was planned off for the date of that add, so any other date refuses, none among
    them (R-3057).
    """
    from cratekit.favorites import placeholders

    def anew(track: str) -> bool:
        said, was = listing.dates.get(track), one.account_dates.get(track)
        if track in one.own_adds_off:
            return said != was
        now, then = placeholders.parse_hearted(said), placeholders.parse_hearted(was)
        return now is not None and then is not None and now > then

    return [track for track in one.account_removes if track in listing.tracks and anew(track)]


def refused_stale(exc: CratekitError) -> bool:
    """Whether ``exc`` is the check's refusal of a moved list, so its command adds its calls (U1144)."""
    return exc.cause.reason == "decision-stale"



def _stale(
    cfg: config.Config, moved: Sequence[Moved], *, begun: bool, unread: str, continues: str = ""
) -> CratekitError:
    """The ``decision-stale`` refusal naming every moved list, their held reads let go (U1144).

    A LIST PROVED MOVED ON THE ACCOUNT loses its held read, so the next plan
    reads it from the account and digests to what the account holds now.
    When the store cannot be written that is said, and the remedy names the
    file to delete, since a plan made from the old read would refuse again.

    LISTS THE PROVIDER SERVED OUT OF STEP ARE NOT KNOWN TO HAVE MOVED (R-2926), but for
    one that holds a track put there since the plan (R-3094), so
    when nothing else refused, the remedy is a wait and a continue, which refuses
    by the list's name and asks for a new run if one did. A new run now would
    leave behind what this one recorded its own writes left, which an order over
    a stale count needs (U1201).
    """
    from cratekit.sync import pair_held, removed_kept

    gone = list(dict.fromkeys(one.playlist_id for one in moved if one.listed and one.playlist_id))
    refused = pair_held.let_go(cfg, gone)
    waits = all(one.lags for one in moved)
    message = (
        f"{len(moved)} list(s) "
        + ("were not served as they stand now" if waits else "moved since the plan the gates showed")
        + ", so nothing "
        f"{'more ' if begun else ''}was written: "
        + "; ".join(one.said() for one in moved)
        # U210. Unreadable steps are why every list was read as the plan read it.
        + (f"; {unread}, so every list was read as the plan read it" if unread else "")
    )
    steps = [
        f"wait a few minutes for the provider to serve them as they stand, then continue "
        f"the run{f': {continues}' if continues else ''}"
        if waits
        else AGAIN
    ]
    if gone and refused:
        store = config.state_path(removed_kept.STATE_KEY, cfg)
        message += (
            f"; the held reads of the {len(gone)} account playlist(s) that moved could "
            f"not be let go ({refused}), so a plan made now may read them from "
            f"{store.name} and refuse again"
        )
        steps.insert(0, f"delete {store} so every paired playlist is read from the account")
    elif gone:
        message += (
            f"; the held reads of the {len(gone)} account playlist(s) that moved were "
            f"let go, so the next crate sync pair reads them from the account"
        )
    return refuse(
        "decision-stale",
        message,
        steps=tuple(steps),
        origin=_ORIGIN,
        detail={
            "moved": [one.shown() for one in moved],
            "let_go": gone,
            **({"let_go_refused": refused} if gone and refused else {}),
        },
    )



def _landed_moved(db: Any, one: PairPlan, landed: Mapping[str, Any], moved: list[Moved]) -> None:
    """Read a rekordbox playlist this run's commit landed against what it left (U210)."""
    from cratekit.modules.outbound.pairs import REKORDBOX_SIDE
    playlist_id = str(landed["playlist_id"])
    there = playlist_pair.read_playlist(db, playlist_id)
    expected = tuple(tuple(row) for row in landed.get("rows") or ())
    if there is None or there.removed or not there.plain:
        moved.append(
            Moved(REKORDBOX_SIDE, playlist_id, one.rekordbox_name, "is no longer a live plain playlist")
        )
    elif there.memberships() != expected:
        said = _differs(
            [content for content, _row in expected],
            [content for content, _row in there.memberships()],
            rows=True,
        )
        moved.append(
            Moved(
                REKORDBOX_SIDE,
                playlist_id,
                one.rekordbox_name,
                said.replace("since the plan", "since this run wrote it"),
            )
        )



def _unread_replaced(one: PairPlan, now: Sequence[str]) -> bool:
    """Whether a track whose row the plan puts where the account lists it stands elsewhere there now (R-3043).

    Or one whose row it leaves because the track had not moved (R-3072). Written anyway, the
    snapshot would hold the new place beside rekordbox's old one, and the move be undone
    once the track reads.
    """
    judged = (*one.unread_placed, *one.unread_held)
    others = {named.remote_id for named in one.unread} - set(judged)
    was = [track for track in one.account_listed if track not in others]
    return bool(pair_merge.out_of_run(was, now, judged))


def _unread_leads(
    one: PairPlan, held: Any, now: Sequence[str], dates: Mapping[str, str] | None = None
) -> bool:
    """Whether a track it cannot read moved on the account since a plan rekordbox's order leads, so a new one is led by the account's (R-3111).

    Written anyway, the snapshot would hold the new place beside rekordbox's order, and the
    move be undone once the track reads. ``dates`` is when the account says each track was
    added, or None where the list is only asked about, never refused by.
    """
    from cratekit.sync import held_plan, pair_read

    if held is None or one.unread_move is None:
        return False
    # Read only for an order still owed, over which a move leads where the list is newer (R-3110).
    records = held_plan.carried()[0] if held.order_left is not None else ()
    asked = pair_read.asked_rows(records, held.account_id, held)
    return pair_plan.unread_move_leads(one, held, now, asked=asked, dates=dates)


def _old_place_alone(one: PairPlan, held: Any, there: Any, listing: intake_cli.Readable) -> bool:
    """Whether an old listing differs from the plan's only in where such a track stands (R-3111).

    It was asked about again for that alone (:func:`_as_planned`), so where the track stands
    in it says nothing of a move since the plan. Not where every such plan's list is asked
    about, since a track put back may be what it hides (R-3067). NOR WHERE IT IS FROM BEFORE
    A WRITE THE PAIR RECORDS (``there``), another sync's while the gate waited, whose order
    the plan's would undo.
    """
    return (
        listing.short is None
        and not one.taken_off_there
        and (there is None or there.doubt(listing.order) is None)
        and pair_merge.distinct(listing.tracks) == tuple(one.account_now)
        and _unread_leads(one, held, listing.order)
    )


def _ordered_by_this_run(one: PairPlan, steps: PairSteps) -> bool:
    """Whether a part written pair's account order can be this run's own doing, so the check leaves it unread.

    U210. Once moves were sent its order is theirs. R-1420. AN ORDER WHOSE
    MOVES NEVER BEGAN (no ``moving`` step) moved nothing, so it is judged,
    and a person's reorder before a continue refuses rather than being
    written over. A FINISH OF A STOPPED ORDER is held at the adapter instead
    (R-1411), since the check's listing can lag the earlier moves.
    """
    return steps.has(STEP_ORDERING) and (steps.has(STEP_MOVING) or one.finishing_order)



def _beyond(one: PairPlan, now: Sequence[str], *, ordering: bool = False) -> str:
    """What an account playlist part written by this run holds beyond its own write, or ``""``.

    U210. Only the plan's tracks less its removals, plus its additions, may
    be there. Until ``ordering``, the order is read too, the plan's order then
    the additions, so a person's reorder refuses rather than being written over.
    """
    before = set(one.account_now)
    held = set(now)
    added = set(one.account_adds) - before
    gained = held - before - added
    lost = (before - set(one.account_removes)) - held
    parts = []
    if gained:
        parts.append(f"holds {len(gained)} track(s) this run neither read nor added")
    if lost:
        parts.append(f"lost {len(lost)} track(s) this run was not taking off")
    if not parts and not ordering:
        kept = [track for track in now if track not in added]
        tail = [track for track in now if track in added]
        if kept != [track for track in one.account_now if track in held] or (
            list(now) != kept + tail
        ):
            parts.append("was reordered")
    return " and ".join(parts) + (" since the plan" if parts else "")



@dataclass(frozen=True, slots=True)
class LeftThere:
    """What a write of this pair that stopped is known to have left on the account (R-2995).

    HELD TO BY ITS TRACKS, never its order: the run's own moves change that, and
    :func:`_beyond` reads it where they had not begun. A track the plan adds may be
    there beside it, since whether an unconfirmed one landed is not known.
    """

    tracks: tuple[str, ...]
    #: The plan's removals that write is known to have landed, never one it asked to add (R-3026).
    off: frozenset[str]
    #: The plan's removals it is not, which a right list may hold or lack.
    owed: frozenset[str]
    #: What a right list may hold beside ``tracks``: the plan's additions, its unread
    #: tracks, and those it takes off that this pair's own add may have landed (R-3026).
    beside: frozenset[str]
    #: Whether this run's account write began, so its moves, or those of a run between
    #: its stop and this continue, may have changed the order.
    moved: bool = False

    def doubt(self, ids: Sequence[str]) -> int | None:
        """Where a listing of ``ids`` shows a track that write took off or lacks one it left, else None.

        Past the first track, as :func:`cratekit.sync.pair_held.first_difference`
        answers: at the first track no right list holds, which a right read from there
        never opens with, whatever the moves did since.
        """
        from cratekit.sync import pair_held

        there = set(ids)
        if not self.off & there and set(self.tracks) - self.owed <= there:
            return None
        known = self.beside.union(self.tracks)
        return next(
            (at for at, track in enumerate(ids) if at and track not in known),
            pair_held.first_difference(ids, self.tracks),
        )

    def opening_alone(self, ids: Sequence[str]) -> bool:
        """Whether ``ids`` is that but for a first track the write took off, which no read tells (R-2964)."""
        from cratekit.sync import pair_held

        rest = list(ids[1:])
        if not ids or ids[0] not in self.off or not set(rest) <= set(self.tracks):
            return False
        # TO A NEW PLAN, only the first track it left can stand there: any other order is
        # a person's, which the read from the second track told. WITH NONE LEFT, an
        # addition not known to have landed can.
        members = (self.tracks if self.moved else self.tracks[:1]) or tuple(self.beside)
        order = [track for track in self.tracks[1:] if track in rest]
        return (self.moved or rest == order) and pair_held.opening_alone(ids, self.doubt, members)



def _left_there(one: PairPlan, steps: PairSteps, held: Any) -> LeftThere | None:
    """What this pair's own stopped write left, as a new plan reads it, or None when it kept nothing or is old (R-2995).

    The latest of what the pair keeps (R-2941), what this run's order began from
    (U225), all a run stopped among its moves has, and the snapshot of a later sync
    that finished the pair, told by its lacking a track this plan takes off.
    """
    from cratekit.sync import held_plan, pair_held, pair_read

    # R-3026. A TRACK A STOPPED WRITE ASKED FOR IS IN NO RECORD OF WHAT IT LEFT, which
    # would read as that write having taken it off, and its list as one from before it.
    # NOT ONE A WRITE SINCE IS KNOWN TO HAVE TAKEN OFF, an earlier command of this run
    # among them: a list holding that one is from before it, or a person put it back.
    own = frozenset(one.own_adds_off)
    if own:
        records, _problems = held_plan.carried()
        own -= pair_stopped.known_off(pair_read.asked_rows(records, one.target.account_id, held))
    removes = frozenset(one.account_removes) - own

    def step(name: str) -> Any:
        return steps.get(name) or steps.carried(name)

    moved = step(STEP_ACCOUNT) is not None
    kept: list[tuple[Any, tuple[str, ...]]] = []
    if held is not None and held.left is not None:
        kept.append((pair_read.moment(held.left_at), tuple(held.left)))
    elif held is not None and held.account is not None:
        kept_off = set(held.kept_off)
        account = tuple(track for track in held.account if track not in kept_off)
        if removes.difference(account):
            kept.append((pair_read.moment(held.synced), account))
    ordering = pair_stopped.began_from(step(STEP_ORDERING))
    if ordering is not None:
        kept.append(ordering)
    lately = [each for each in kept if pair_held.lately(each[0])]
    if not lately:
        return None
    # A MOMENT THAT DOES NOT READ is taken as now, as a new plan takes it.
    _at, tracks = max(lately, key=lambda each: each[0] or unavailable.now())
    return LeftThere(
        tracks=tracks,
        off=removes.difference(tracks),
        owed=removes.intersection(tracks),
        beside=own.union(one.account_adds, (named.remote_id for named in one.unread)),
        moved=moved,
    )



def _last_write(steps: PairSteps, held: Any) -> Any:
    """When this pair was last written, as recorded: by this run, or else by a sync before it."""
    from cratekit.sync import pair_held

    if steps.has(STEP_ACCOUNT):
        return steps.get(STEP_ACCOUNT)
    return pair_held.recorded_at(held)


def _gained(one: PairPlan, listing: intake_cli.Readable, planned: datetime | None) -> int:
    """How many tracks a list read as old holds that were put there since the plan, which refuses a continue (R-3094).

    TOLD BY THE ACCOUNT'S OWN DATE ALONE, later than ``planned``, when the plan was held: a
    track from before that and not in the plan was gone again by it, so it is on a list from
    before the plan, which a continue waits out. With no date nothing tells the two apart.
    """
    from cratekit.favorites import placeholders

    def anew(track: str) -> bool:
        put = placeholders.parse_hearted(listing.dates.get(track))
        return put is not None and planned is not None and put > planned

    known = {*one.account_listed, *one.account_adds}
    return sum(track not in known and anew(track) for track in listing.order)


def _old_said(
    one: PairPlan, listing: intake_cli.Readable, there: LeftThere | None, written: datetime | None
) -> str:
    """What the check says of a list served from before a recent change, with the hours since the
    pair's last sync on record once they are past six (R-3094)."""
    from cratekit.sync import pair_held

    hours = pair_held.hours_past(written)
    short, count = listing.short, len(listing.order)
    if short is not None:
        served = f"it declares {short.declared} track(s) and served {short.listed}"
    elif one.taken_off_there and tuple(listing.order) == tuple(one.account_listed):
        served = f"it served the {count} track(s) the plan read" + (
            f", {hours} hours after the pair's last sync on record" if hours else ""
        )
    elif there is None or there.doubt(listing.order) is None:
        served = f"{_synced_said(hours)} served {count} track(s) other than the plan's"
    else:
        served = f"this pair was written lately and it served {count} track(s) other than that write left"
    return (
        f"was served stale: {served}, and a read from further on does "
        f"not agree with them, so they are from before a recent change"
    )


def _as_planned(
    one: PairPlan, steps: PairSteps, held: Any, there: LeftThere | None = None
) -> Any:
    """What tells where the check's listing is not one it would write over, None for a pair not written lately (R-2942).

    A LISTING THE CHECK WOULD REFUSE is asked about once more, since one served from
    before the pair's last write, as long as its count, would be said to have moved
    and send the person to a new run, leaving behind what this one still owes. One
    the check takes asks nothing, so a write costs no more than it did.

    ``there`` (R-2995) is what a stopped write of this pair left: one from before that
    write reads as the plan read it, so it is held to that as well, as a new plan is.

    A PLAN THAT TAKES A ROW OUT FOR A TRACK GONE FROM THE ACCOUNT (R-3067) has the list it
    checks read again on every page past the first track, however long ago the pair was
    written: one from before a person put that track back is the plan's own.
    """
    from cratekit.sync import pair_held, pair_read

    if one.taken_off_there and not steps.has(STEP_ACCOUNT):
        return lambda ids: provider_listing.every_page(len(ids) + 1)
    written = _last_write(steps, held)
    if written is None or not pair_held.lately(pair_read.moment(written)):
        return None if there is None else there.doubt
    unread = {named.remote_id for named in one.unread}

    def doubt(ids: Sequence[str]) -> int | None:
        differs = None if there is None else there.doubt(ids)
        if differs is not None:
            return differs
        now = tuple(track for track in dict.fromkeys(ids) if track not in unread)
        if one.target.new or steps.has(STEP_ACCOUNT):
            return 0 if _beyond(one, now, ordering=_ordered_by_this_run(one, steps)) else None
        differs = pair_held.first_difference(now, one.account_now)
        if differs is None and _unread_leads(one, held, ids):
            # R-3111. ONE THAT DOES NOT READ ALONE STANDS ELSEWHERE, as an old list has it too.
            return pair_held.first_difference(tuple(dict.fromkeys(ids)), one.account_listed)
        return differs

    return doubt



def _reworded(message: str) -> str:
    """A recheck's refusal as a line of the check's own, without its closing advice."""
    head = message.split("; sync the pairs again", 1)[0]
    return head.replace(", so nothing was made", "")



def _differs(before: Sequence[str], now: Sequence[str], *, rows: bool = False) -> str:
    """How a list moved, in words: what it gained, what it lost, or that it was reordered."""
    gained = len(set(now) - set(before))
    lost = len(set(before) - set(now))
    parts = []
    if gained:
        parts.append(f"gained {gained} track(s)")
    if lost:
        parts.append(f"lost {lost} track(s)")
    if parts:
        return "has " + " and ".join(parts) + " since the plan"
    if list(before) != list(now):
        return "was reordered since the plan"
    return (
        "holds the same tracks in other membership rows than the plan read"
        if rows
        else "changed since the plan"
    )



def _with_calls(data: Mapping[str, Any], calls: Mapping[str, int]) -> dict[str, Any]:
    """The plan payload with each phase's provider calls in its totals, since ``plan/1`` is closed."""
    return {**data, "totals": {**data["totals"], "calls": dict(calls)}}



def _calls_said(calls: Mapping[str, int], *, held: bool) -> str:
    plan = f"{calls['plan']} to plan" + (" (in the command that planned)" if held else "")
    return (
        f"provider calls: {plan}, {calls['check']} to check the lists before writing, "
        f"{calls['write']} to write"
    )



def _steps_of(steps: Any, one: PairPlan) -> PairSteps:
    return PairSteps(steps, one.target.key)
