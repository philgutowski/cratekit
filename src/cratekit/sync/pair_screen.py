"""Every pair planned together, and what the gate shows: the facts, the payload and the warnings (U130, U304)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from cratekit.cli.output import digest_of
from cratekit.core import config, jobs, rb_writer, session
from cratekit.core.cause import CratekitError
from cratekit.sync import pair_calls, pair_forget, pair_merge, pair_orders, pair_rename, playlists
from cratekit.sync.pair_model import (
    AMBIGUOUS,
    AWAITING,
    BROUGHT_REASONS,
    FINISHING,
    FOLDER_ADOPT,
    FOLDER_CREATE,
    FOLDER_REUSE,
    LANDING_UNDONE,
    LANDING_UNDONE_ACTION,
    LANDING_UNREAD,
    LANDING_UNREAD_ACTION,
    LATER_CHANGE,
    LEFT_OUT,
    NOT_BROUGHT,
    NOT_DISCOVERED,
    ON_HOLD,
    ON_HOLD_ACTION,
    ORDER_FOLDER,
    PER_PAIR_REASONS,
    PLAN_STOPPED,
    QUEUED_HERE,
    RELINKED,
    RELINKED_ACTION,
    STOPPED_UNREAD,
    TIME_UNKNOWN,
    UNMATCHED,
    UNREAD,
    WITHDRAWN,
    WITHDRAWN_ACTION,
    WITHHELD,
    Named,
    PairPlan,
    Place,
    Relinked,
    Target,
    _scope_account,
    scoped_tops,
)
from cratekit.sync.pair_plan import plan_pair
from cratekit.sync.pair_read import _Reader
from cratekit.write import playlist_pair


@dataclass(frozen=True, slots=True)
class Unpaired:
    """A pair one of whose sides is gone (U149), forgotten, its survivor left and named, never removed."""

    account_id: str
    rekordbox_id: str
    name: str
    rekordbox_name: str
    #: U198. The side that is gone, and whether Cratekit made the account side.
    #: The default is ``pairs.ACCOUNT_SIDE`` written out, so the outbound module
    #: is imported only inside functions (U304).
    gone: str = "account"
    made: bool = False
    #: Why a rekordbox side still there is let go: moved under a skipped folder (U198).
    why: str = ""
    #: U1220. Its rekordbox playlist went with a database replaced since, by nobody's hand, so
    #: the account's is not kept from being made there again.
    again: bool = False

    def identity(self) -> dict[str, str]:
        block = {"account_id": self.account_id, "rekordbox_id": self.rekordbox_id}
        if self.made:
            block["gone"] = self.gone
        if self.again:
            block["again"] = "yes"
        return block



@dataclass
class Plan:
    """Every pair this invocation syncs, decided, and the marked pairs it could not."""

    pairs: tuple[PairPlan, ...] = ()
    #: A marked pair a sync of every pair could not plan, account id to why.
    left_out: dict[str, str] = field(default_factory=dict)
    #: Twin pairs whose account playlist is gone, forgotten when a gate is applied.
    unpaired: tuple[Unpaired, ...] = ()
    #: U198. Every rekordbox playlist a sync of every pair left out and named.
    listed: tuple[Any, ...] = ()
    #: U198, R-988. Misses asked fresh by this plan, and remembered misses that matched.
    misses: dict[str, Any] = field(default_factory=dict)
    matched: frozenset[str] = frozenset()
    #: U202. Every account playlist in a synced folder left out and named.
    listed_back: tuple[Any, ...] = ()
    #: U225. Runs' steps the plan could not read, so a stop in them went unseen.
    stopped_unread: tuple[str, ...] = ()
    #: R-1383. Unreadable session log entries, or the log itself when unlistable.
    landings_unread: tuple[str, ...] = ()
    #: U1115. The marked pairs a stop on the call ceiling or the hour left
    #: unread, each also in ``left_out``, and the calls reading them is
    #: expected to take; what the stop said; the held reads' warnings.
    not_read: tuple[str, ...] = ()
    not_read_calls: int = 0
    stopped: str = ""
    reads_said: tuple[tuple[str, str], ...] = ()

    #: U1115. The park that stopped this command's plan, NEVER A FIELD, so a
    #: held plan neither carries nor reads it back.
    stop = None

    @property
    def digest(self) -> str:
        # The unpaired only when there are any, so older digests still match.
        extra = (
            {"unpaired": [one.identity() for one in self.unpaired]} if self.unpaired else {}
        )
        return digest_of(
            {"kind": "sync.pair", "pairs": [one.identity() for one in self.pairs], **extra}
        )

    @property
    def writes(self) -> bool:
        return bool(self.unpaired) or any(
            one.rekordbox_writes or one.account_writes or one.acquire or not one.target.marked
            for one in self.pairs
        )



def plan(
    cfg: config.Config, wanted: Sequence[Target], *, store, every: bool = False
) -> Plan:
    """Read the account and the database once, and plan every pair.

    With ``every``, a pair whose own playlist is gone is left out and named
    rather than refusing the rest.
    """
    from cratekit.modules.outbound.pairs import REKORDBOX_SIDE
    if not wanted and not every:
        return Plan()
    from cratekit.label import catalogue
    from cratekit.modules.outbound import ledger, pairs
    from cratekit.sync import pair_discover

    store_of_pairs = pairs.PairStore(cfg)
    document = store_of_pairs._document()
    held = document.pairs
    # U198, U202. The account is listed only for a marked pair, or for a sync
    # of every pair with root folders recorded.
    reads_account = bool(wanted) or (every and bool(document.folders))
    found = catalogue.resolve(cfg) if reads_account else None
    listed = (
        {one.playlist_id: one for one in playlists._listed_or_refuse(found)}
        if reads_account
        else {}
    )
    label_owned = ledger.label_playlist_ids(cfg) | ledger.label_dated_ids(cfg)
    set_built = ledger.set_playlist_ids(cfg)
    db = rb_writer.open_db(
        rb_writer.live_db_path(cfg), require_closed=False, check_app_version=False, cfg=cfg
    )
    reader: _Reader | None = None
    try:
        # U1220. A COPY PUT BACK BY HAND leaves a memory of the database it replaced.
        document = pair_forget.current(store_of_pairs, document, db)
        held = document.pairs
        tops, catalog = scoped_tops(cfg, db)
        reader = _Reader(
            cfg=cfg,
            db=db,
            found=found,
            listed=listed,
            label_owned=label_owned,
            set_built=set_built,
            tops=tops,
            catalog=catalog,
            store=store,
            mirrored=ledger.mirror_playlist_ids(cfg),
            misses=dict(document.misses),
            sift=pair_discover.sift_marks(cfg),
        )
        planned: list[PairPlan] = []
        left_out: dict[str, str] = {}
        unpaired: list[Unpaired] = []

        def whole(target: Target, held_pair: Any, **kwargs: Any) -> PairPlan:
            """One pair planned, its read held only once its plan finished (U1115).

            A PAIR STOPPED PART WAY KEEPS NO READ AND NO PLAN; each miss it was
            told stands, since every one is a whole answer about its row.
            """
            one = plan_pair(reader, target, held_pair, **kwargs)
            reader.held_reads.keep(target.account_id)
            return one

        stop: CratekitError | None = None
        rest: list[Target] = []
        for index, target in enumerate(wanted):
            # U149. A twin or made pair whose account playlist is gone is
            # unpaired, never refused; its rekordbox playlist is left.
            pair = held.get(target.account_id)
            if pair is not None and (pair.twin or pair.made) and target.account_id not in listed:
                twin = playlist_pair.read_playlist(db, pair.rekordbox_id)
                unpaired.append(
                    Unpaired(
                        account_id=target.account_id,
                        rekordbox_id=pair.rekordbox_id,
                        name=pair.name,
                        rekordbox_name=twin.name if twin is not None else "",
                        made=pair.made,
                    )
                )
                continue
            if pair is not None and pair.made:
                # U198. A made pair whose rekordbox playlist is gone is unpaired.
                there = playlist_pair.read_playlist(db, pair.rekordbox_id)
                moved = ""
                if there is not None and not there.removed:
                    from cratekit.core import active_taxonomy as _taxonomy
                    from cratekit.favorites import placement
                    from cratekit.sync import pair_discover

                    moved = pair_discover.left_behind(
                        db,
                        there,
                        favorites=placement.source_name(_taxonomy.load(cfg)),
                        skip=cfg.outbound.pair_skip_folders,
                    )
                if moved:
                    # Moved where no pair is kept: let go as a gone rekordbox
                    # side, so nothing there is written.
                    unpaired.append(
                        Unpaired(
                            account_id=target.account_id,
                            rekordbox_id=pair.rekordbox_id,
                            name=pair.name,
                            rekordbox_name=there.name,
                            gone=REKORDBOX_SIDE,
                            made=True,
                            why=moved,
                        )
                    )
                    continue
                if there is None or there.removed:
                    unpaired.append(
                        Unpaired(
                            account_id=target.account_id,
                            rekordbox_id=pair.rekordbox_id,
                            name=pair.name,
                            rekordbox_name=there.name if there is not None else "",
                            gone=REKORDBOX_SIDE,
                            made=True,
                            again=there is None and bool(pair.forgotten),
                        )
                    )
                    continue
            try:
                planned.append(whole(target, held.get(target.account_id)))
            except CratekitError as exc:
                if every and planned and _budget(exc):
                    # U1115. THE CEILING OR THE HOUR PART WAY: the pairs read
                    # whole are planned and gated, and the rest left out.
                    stop, rest = exc, list(wanted[index:])
                    break
                # ONE PAIR WHOSE PLAYLIST IS GONE DOES NOT HOLD EVERY OTHER, only
                # in a sync of every pair; a named pair refuses as itself.
                if not every or exc.cause.reason not in PER_PAIR_REASONS:
                    raise
                left_out[target.account_id] = exc.cause.message
        listed_out: list[Any] = []
        listed_back: list[Any] = []
        looked = every and stop is None
        try:
            if looked:
                news, listed_out = _discovered(cfg, reader, db, document)
                for target, place in news:
                    one = whole(target, None)
                    one.place = place
                    planned.append(one)
                backs, listed_back = _discovered_back(cfg, reader, db, document)
                for target, home in backs:
                    try:
                        planned.append(whole(target, None, home=home))
                    except CratekitError as exc:
                        # U202. One account playlist the provider cannot list is
                        # named, never made, and holds no other pair.
                        if exc.cause.reason not in BROUGHT_REASONS:
                            raise
                        from cratekit.sync import pair_discover

                        listed_back.append(
                            pair_discover.Listed(
                                "",
                                target.title,
                                (target.folder, target.title),
                                pair_discover.TAKEN,
                                exc.cause.message,
                                account_id=target.account_id,
                            )
                        )
        except CratekitError as exc:
            if not (planned and _budget(exc)):
                raise
            # U1115. NEW PLAYLISTS PART WAY: those planned whole stand, the
            # rest are looked for again by the next run, and the run never
            # ends a clean no_op over them.
            stop, looked = exc, False
        # U1095. WHAT EACH REKORDBOX WRITE MOVES OF WHAT THE PLAYLIST HELD,
        # read with the plan on its own handle and held with it.
        for one in planned:
            if one.rekordbox_writes and not one.target.rekordbox_new:
                one.held_moves = playlist_pair.held_moves(db, one.change)
        pair_rename.decide(db, held, planned, twin_name=playlists.untaken_name)
        stopped = ""
        if stop is not None:
            stopped = (
                f"the plan stopped at {_budget_words(stop)} after planning "
                f"{len(planned)} pair(s) from reads made whole"
                + (
                    f", leaving {len(rest)} marked pair(s) unread"
                    if rest
                    else ""
                )
                + ("" if looked else ", and new playlists to pair were not all looked for")
                + "; the next crate sync pair reads only what is left, taking each pair "
                "read whole here from its held read"
            )
            why = (
                f"not read, since the plan stopped at {_budget_words(stop)}; the next "
                f"crate sync pair reads it"
            )
            for target in rest:
                left_out[target.account_id] = why
        # U1115. WHAT WAS READ WHOLE IS KEPT, a stop's included.
        reads_said: tuple[tuple[str, str], ...] = ()
        if "held_reads" in reader.__dict__:
            reader.held_reads.flush()
            reads_said = reader.held_reads.said(len(wanted))
        reads_said += pair_forget.said(held.get(target.account_id) for target in wanted)
        found = Plan(
            tuple(planned),
            left_out,
            tuple(unpaired),
            listed=tuple(listed_out),
            misses=dict(reader.fresh),
            matched=frozenset(reader.matched),
            listed_back=tuple(listed_back),
            stopped_unread=reader.stopped[1] if "stopped" in reader.__dict__ else (),
            landings_unread=(
                _landings_said(cfg, reader.landings[1]) if "landings" in reader.__dict__ else ()
            ),
            not_read=tuple(target.account_id for target in rest),
            not_read_calls=pair_calls.unread_pairs(
                getattr(listed.get(target.account_id), "tracks", None) for target in rest
            ),
            stopped=stopped,
            reads_said=reads_said,
        )
        found.stop = stop
        return found
    finally:
        if reader is not None and "held_reads" in reader.__dict__:
            # A REFUSAL PART WAY KEEPS WHAT WAS READ WHOLE BEFORE IT.
            reader.held_reads.flush()
        rb_writer.close_db(db)


def budget_parks() -> dict[str, str]:
    """The parks a plan stops part way on and keeps what it read whole (U1115), each in words.

    The call ceiling and the hour's budget, as the card asks; the night's
    line, a cooldown or any other refusal stops the plan as it did.
    """
    from cratekit.core import provider_gate  # noqa: PLC0415 - as pair_cli's _ceiling does

    return {
        provider_gate.CEILING: "the call ceiling",
        provider_gate.BUDGET: "the hour's call budget",
    }


def _budget(exc: CratekitError) -> bool:
    """Whether a refusal is a park on the calls a command or the hour may make."""
    return isinstance(exc, jobs.Parked) and exc.cause.reason in budget_parks()


def _budget_words(exc: CratekitError) -> str:
    return budget_parks().get(exc.cause.reason, exc.cause.reason)



def _landings_said(cfg: config.Config, unread: Sequence[Path]) -> tuple[str, ...]:
    """The log's unread entries as a warning names them: the log itself, or each record (R-1383)."""
    if session.log_unlisted(unread, cfg):
        return (
            f"the session log at {unread[0]}, which exists and cannot be listed "
            f"by this account, and reads once this account may list it",
        )
    return tuple(
        f"the record {Path(path).name} in {Path(path).parent}, which reads under the "
        f"later build that wrote it, or is torn and is a defect to report"
        for path in unread
    )



def _discovered(cfg: config.Config, reader: _Reader, db: Any, document) -> tuple[list, list]:
    """Every discovered playlist to pair, each with its account place, and every one left out.

    U198. The account is read only when something was found. The root folder
    is the recorded one, else the one of the name, else a new one; an
    ambiguous or foreign folder, or a title already in it, is left and named.
    """
    from cratekit.core import active_taxonomy
    from cratekit.favorites import placement
    from cratekit.modules.outbound import ledger
    from cratekit.sync import pair_discover

    discovery = pair_discover.discover(
        db,
        tops=reader.tops,
        favorites=placement.source_name(active_taxonomy.load(cfg)),
        skip=cfg.outbound.pair_skip_folders,
        paired=(pair.rekordbox_id for pair in document.pairs.values()),
        released=document.released.rekordbox,
        mirrored=pair_discover.mirrored_wip(cfg),
        catalog=reader.catalog,
        sift=reader.sift,
        twin_tops=cfg.outbound.twin_homes.values(),
        word_tops=cfg.outbound.twin_name_homes.values(),
    )
    listed = list(discovery.listed)
    if not discovery.found:
        return [], listed

    def left(one, why: str) -> None:
        listed.append(
            pair_discover.Listed(one.rekordbox_id, one.name, one.path, pair_discover.TAKEN, why)
        )

    root = reader.root_folders
    others = ledger.recorded_folder_ids(cfg)
    by_folder: dict[str, list] = {}
    for one in discovery.found:
        by_folder.setdefault(one.folder, []).append(one)
    news: list[tuple[Target, Place]] = []
    for folder, found in sorted(by_folder.items()):
        recorded = document.folders.get(folder)
        stale = ""
        if recorded is not None and recorded.folder_id in root:
            action, folder_id = FOLDER_REUSE, recorded.folder_id
        else:
            stale = recorded.folder_id if recorded is not None else ""
            named = sorted(fid for fid, name in root.items() if name == folder)
            why = ""
            if len(named) > 1:
                why = (
                    f"the account holds {len(named)} root folders named {folder!r}, so which "
                    f"one it goes in is not something a name decides; rename or merge them"
                )
            elif named and named[0] in others:
                why = (
                    f"the account's root folder {folder!r} is one Cratekit fills with another "
                    f"list, so nothing of a pair is made in it; rename the rekordbox folder"
                )
            if why:
                for one in found:
                    left(one, why)
                continue
            action, folder_id = (FOLDER_ADOPT, named[0]) if named else (FOLDER_CREATE, "")
        inside = reader.folder_listing(folder_id) if folder_id else {}
        taken = set(inside.values())
        for one in found:
            if one.title in taken:
                left(
                    one,
                    f"the account's {folder!r} folder already holds a playlist titled "
                    f"{one.title!r} that no pair made for this one, so it is left as it is "
                    f"and nothing is made beside it; pair the two by hand with crate sync "
                    f"pair, or rename one",
                )
                continue
            news.append(
                (
                    Target("", one.rekordbox_id, False, folder=folder, title=one.title),
                    Place(
                        folder,
                        one.title,
                        action,
                        folder_id,
                        stale,
                        # U216. An adopted folder's playlists before any sync.
                        held=frozenset(inside) if action == FOLDER_ADOPT else None,
                    ),
                )
            )
    return news, listed



def _discovered_back(cfg: config.Config, reader: _Reader, db: Any, document) -> tuple[list, list]:
    """Every account playlist in a recorded root folder to bring to rekordbox, and every one left.

    U202. Only recorded root folders still listed are read. Named and never
    made: a released playlist, one a pair may not hold, one with no home,
    two taking one rekordbox name, and (U216) one held before adoption or a
    ``DOWNLOADED `` copy.
    """
    from cratekit.core import active_taxonomy
    from cratekit.favorites import placement
    from cratekit.sync import pair_discover

    if not document.folders:
        return [], []
    listed: list[Any] = []

    def left(account_id: str, title: str, folder: str, kind: str, why: str) -> None:
        listed.append(
            pair_discover.Listed("", title, (folder, title), kind, why, account_id=account_id)
        )

    root = reader.root_folders
    paired_ids = set(document.pairs)
    # U242. Taken ids, so a copy stripped of its prefix still reads as a copy.
    taken = playlists.taken_ids(cfg)
    released = document.released.account
    favorites = placement.source_name(active_taxonomy.load(cfg))
    wanted: list[tuple[str, str, str, Any]] = []
    for folder, recorded in sorted(document.folders.items()):
        if recorded.folder_id not in root:
            continue
        inside = reader.folder_listing(recorded.folder_id)
        # U216. An adoption with no record of what it held is dated by its
        # earliest made pair's mark.
        unrecorded = recorded.held is None and not recorded.created
        adopted = (
            pair_discover.adoption_moment(
                pair.marked
                for pair in document.pairs.values()
                if pair.made and pair.folder == folder
            )
            if unrecorded
            else None
        )
        paired_titles = [
            title for account_id, title in inside.items() if account_id in paired_ids
        ]
        fresh: list[tuple[str, str]] = []
        for account_id, title in sorted(inside.items(), key=lambda one: (one[1], one[0])):
            if account_id in paired_ids:
                continue
            if account_id in released:
                left(
                    account_id,
                    title,
                    folder,
                    pair_discover.RELEASED,
                    "its rekordbox playlist was deleted, so it was unpaired and is not made "
                    "again; pair it by hand with crate sync pair to sync it once more",
                )
                continue
            # U216. Only a playlist made after adoption comes in; an older one
            # is the account's own.
            before = pair_discover.before_adoption(
                account_id,
                held=recorded.held,
                created=recorded.created,
                folder=folder,
                made=(
                    reader.folder_dates(recorded.folder_id).get(account_id)
                    if unrecorded and adopted is not None
                    else None
                ),
                adopted=adopted,
            )
            if before:
                left(account_id, title, folder, pair_discover.BEFORE, before)
                continue
            fresh.append((account_id, title))
        for account_id, title in fresh:
            # U216. A downloaded copy of a playlist held or brought in here would
            # put it in rekordbox twice.
            beside = pair_discover.copy_candidates(fresh, account_id, title, taken)
            copied = pair_discover.downloaded_copy(
                folder, title, [*paired_titles, *beside], taken=account_id in taken
            )
            if copied:
                whose = (
                    "a pair in the same folder already holds"
                    if copied in paired_titles
                    else "this sync brings in from the same folder"
                )
                left(
                    account_id,
                    title,
                    folder,
                    pair_discover.COPY,
                    f"it is a downloaded copy of {copied!r}, which {whose}, so it is not "
                    f"made in rekordbox; {pair_discover.BY_HAND}",
                )
                continue
            try:
                _scope_account(
                    account_id, reader.listed, reader.label_owned, reader.set_built, reader.mirrored
                )
            except CratekitError as exc:
                left(account_id, title, folder, pair_discover.TAKEN, exc.cause.message)
                continue
            home = pair_discover.home_of(
                db,
                folder,
                title,
                tops=reader.tops,
                favorites=favorites,
                skip=cfg.outbound.pair_skip_folders,
                twin_homes=cfg.outbound.twin_homes,
                twin_name_homes=cfg.outbound.twin_name_homes,
            )
            if isinstance(home, str):
                left(account_id, title, folder, pair_discover.TAKEN, home)
                continue
            wanted.append((account_id, title, folder, home))
    # TWO ACCOUNT PLAYLISTS TAKING ONE REKORDBOX NAME REFUSE THAT NAME only.
    counted: dict[tuple[str, str], int] = {}
    for _account_id, _title, _folder, home in wanted:
        place = (home.parent_id, home.name)
        counted[place] = counted.get(place, 0) + 1
    news: list[tuple[Target, Any]] = []
    for account_id, title, folder, home in wanted:
        many = counted[(home.parent_id, home.name)]
        if many > 1:
            left(
                account_id,
                title,
                folder,
                pair_discover.TWICE,
                f"{many} account playlists would take the rekordbox name {home.where!r}, so "
                f"which one it copies is not something a name decides; rename one of them "
                f"on the account",
            )
            continue
        news.append((Target(account_id, "", False, folder=folder, title=title), home))
    return news, listed



# ---------------------------------------------------------------------------
# The screen
# ---------------------------------------------------------------------------


def _items(one: PairPlan) -> list[dict[str, Any]]:
    """Every change one pair's sync makes, by name, both sides, in the order it is written."""
    by_content, by_remote = pair_orders.named(one)

    def row(side: str, action: str, named: Named | None, **extra: Any) -> dict[str, Any]:
        return {
            "pair": one.target.key,
            "side": side,
            "action": action,
            **(named.shown() if named is not None else {}),
            **extra,
        }

    items: list[dict[str, Any]] = []
    if one.place is not None:
        items.append(
            row(
                "account",
                "create",
                None,
                title=one.place.title,
                folder=one.place.folder,
                folder_action=one.place.action,
                rekordbox_id=one.target.rekordbox_id,
                rekordbox_name=one.rekordbox_name,
            )
        )
    if one.home is not None:
        items.append(
            row(
                "rekordbox",
                "create",
                None,
                name=one.home.name,
                where=one.home.where,
                account_id=one.target.account_id,
                account_name=one.name,
            )
        )
    items.extend(pair_rename.items(one))
    for content_id in one.change.removes:
        items.append(row("rekordbox", "remove", by_content.get(content_id)))
    for content_id in one.change.adds:
        items.append(row("rekordbox", "add", by_content.get(content_id), content_id=content_id))
    if one.change.order and not one.change.empty and _reordered(one):
        items.append(
            row(
                "rekordbox", "order", None,
                tracks=len(one.change.order), moved=pair_orders.rekordbox_moves(one),
            )
        )
    for remote_id in one.account_removes:
        items.append(row("account", "remove", by_remote.get(remote_id)))
    broken = {named.remote_id for named in one.tied}
    for remote_id in one.account_adds:
        items.append(
            row(
                "account",
                "add",
                by_remote.get(remote_id),
                **({"tied": True} if remote_id in broken else {}),
            )
        )
    if one.account_order:
        items.append(
            row(
                "account", "order", None,
                tracks=len(one.account_order), moved=pair_orders.account_moves(one),
            )
        )
    for remote_id in one.acquire:
        items.append(row("library", "acquire", by_remote.get(remote_id)))
    for named in one.awaiting:
        items.append(row("library", "awaiting", named))
    for named in one.on_hold:
        items.append(row("library", ON_HOLD_ACTION, named))
    for named in one.landing_unread:
        items.append(row("library", LANDING_UNREAD_ACTION, named))
    for named in one.landing_undone:
        items.append(row("library", LANDING_UNDONE_ACTION, named))
    for named in one.unmatched:
        items.append(row("account", "unmatched", named))
    for named in one.ambiguous:
        items.append(row("rekordbox", "ambiguous", named))
    # U1112. Each row kept where the account no longer lists its track, and why.
    for kept in one.relinked:
        items.append(row("rekordbox", RELINKED_ACTION, kept.named, was=list(kept.was)))
    for named in one.withdrawn:
        items.append(row("rekordbox", WITHDRAWN_ACTION, named))
    for named in one.unread:
        items.append(row("account", "unread", named))
    # U202. Every call between an addition and a removal, with its moments.
    for call in one.merged.calls:
        items.append(
            row(
                "merge",
                call.outcome,
                one.names.get(call.key),
                added_on=call.added_on,
                added_at=call.added_at.isoformat() if call.added_at else "",
                removed_at=call.removed_at.isoformat() if call.removed_at else "",
            )
        )
    return items



def _reordered(one: PairPlan) -> bool:
    before = [content_id for content_id, _row in one.change.before]
    expected = pair_merge.appended(before, one.change.removes, one.change.adds)
    return tuple(expected) != one.change.order



def payload(planned: Plan) -> dict[str, Any]:
    """The plan as both gates show it: one item per change, both sides named."""
    items = [item for one in planned.pairs for item in _items(one)]
    items.extend(
        {
            "pair": one.account_id,
            "side": "pairs",
            "action": "unpair",
            "name": one.name,
            "rekordbox_id": one.rekordbox_id,
            "rekordbox_name": one.rekordbox_name,
            **({"gone": one.gone} if one.made else {}),
        }
        for one in planned.unpaired
    )
    # U198. EVERY PLAYLIST LEFT OUT IS LISTED, never written.
    items.extend(
        {"pair": "", "side": "discovery", "action": one.kind, **one.shown()}
        for one in planned.listed
    )
    # U202. And every account playlist in a synced folder not brought over.
    items.extend(
        {"pair": one.account_id, "side": "account-discovery", "action": one.kind, **one.shown()}
        for one in planned.listed_back
    )

    def count(side: str, action: str) -> int:
        return sum(1 for item in items if item["side"] == side and item["action"] == action)

    return {
        "digest": planned.digest,
        "items": items,
        "totals": {
            "count": len(items),
            "pairs": len(planned.pairs),
            "first": sum(1 for one in planned.pairs if one.first),
            "rekordbox_adds": count("rekordbox", "add"),
            "rekordbox_removes": count("rekordbox", "remove"),
            "rekordbox_renames": count("rekordbox", pair_rename.ACTION),
            "account_adds": count("account", "add"),
            "account_removes": count("account", "remove"),
            # U1224. Tracks each side holds that change place, the fewest that have to move.
            "rekordbox_moves": sum(pair_orders.rekordbox_moves(one) for one in planned.pairs),
            "account_moves": sum(pair_orders.account_moves(one) for one in planned.pairs),
            "acquire": count("library", "acquire"),
            "awaiting": count("library", "awaiting"),
            # U221. A twin's tracks held for the author's choice.
            "on_hold": count("library", ON_HOLD_ACTION),
            # R-1383. Tracks an unread landing record may have brought in.
            "landing_unread": count("library", LANDING_UNREAD_ACTION),
            # R-3304. Tracks whose landed file is there with no row.
            "landing_undone": count("library", LANDING_UNDONE_ACTION),
            "unmatched": count("account", "unmatched"),
            "ambiguous": count("rekordbox", "ambiguous"),
            "unpaired": count("pairs", "unpair"),
            "created": count("account", "create"),
            "not_discovered": sum(1 for item in items if item["side"] == "discovery"),
            "created_in_rekordbox": count("rekordbox", "create"),
            "not_brought": sum(1 for item in items if item["side"] == "account-discovery"),
            "later_change": sum(
                1
                for item in items
                if item["side"] == "merge" and item["action"] != pair_merge.TIME_UNKNOWN
            ),
            "time_unknown": count("merge", pair_merge.TIME_UNKNOWN),
            # U208. Rows matched as one of several releases that all agree.
            "tied": sum(len(one.tied) for one in planned.pairs),
            # R-1264. Account tracks listed with no title or no artist.
            "unread": count("account", "unread"),
            # U1112. Rows kept for a release the service swapped or withdrew.
            "relinked": count("rekordbox", RELINKED_ACTION),
            "withdrawn": count("rekordbox", WITHDRAWN_ACTION),
        },
        "chunk": None,
    }



#: U1089. The screen's facts a pass and the menu bar app read: each pair's
#: changes with both playlists named, the pairs left for the next sync, and
#: the call ceiling the writing command needs.
PAIRS_FACT = "pairs to sync"
WAITING_FACT = "pairs waiting"
LEFT_OUT_FACT = "left out"
CALLS_FACT = "calls to continue"
#: U1224. How many tracks change place on each side, over every pair.
MOVED_FACT = "tracks that change place"
#: U1115. Where a plan the call ceiling or the hour stopped part way stopped.
STOPPED_FACT = "plan stopped"
#: U1112. The screen's headings for each row kept where the account no longer
#: lists its track: a release the service swapped in, and a track it withdrew.
RELINKED_FACT = "kept, relinked to a new release"


def _relink_said(kept: Relinked) -> str:
    """One kept row's releases as the gate says them (U1112, R-2648).

    A row kept beside another's relink is not linked to the new release, so
    it is said as folded into it and kept, never as relinked.
    """
    was = ", ".join(kept.was)
    if kept.kept_off:
        return f"{was} folded into {kept.named.remote_id} with another row, kept"
    return f"{was} to {kept.named.remote_id}"
WITHDRAWN_FACT = "kept, withdrawn by the service"

#: The item actions that write a side or queue a track, and the item sides
#: that only list (a merge's call, a playlist left out of discovery, a pair
#: unpaired, which :func:`waiting` counts apart).
_WRITES = frozenset({"add", "remove", "order", "create", "acquire", pair_rename.ACTION})
_LISTED_ONLY = frozenset({"merge", "discovery", "account-discovery", "pairs"})


def _unplaced(one: PairPlan) -> str:
    """The rows of ``one`` that keep no place of their own there, as rekordbox names them (R-3080)."""
    return "; ".join(f"{named.artist or '?'} - {named.title or '?'}" for named in one.unread_unplaced)


def unsettled(planned: Plan, store: Any) -> frozenset[str]:
    """The pairs whose record a sync applied now would move, by key (U1089).

    An approved sync records both sides as the next merge's base, the links
    it made and the account's added dates, even with nothing to write; the
    base is what tells a later removal from an addition. A pair is settled
    only when that record already holds exactly what this plan would write;
    a pair with no record, or one that cannot be read, is unsettled.
    """
    keys: set[str] = set()
    for one in planned.pairs:
        try:
            kept = store.get(one.target.account_id)
        except Exception:  # noqa: BLE001 - an unread record is never read as settled
            kept = None
        if kept is None or not _settled(one, kept):
            keys.add(one.target.key)
    return frozenset(keys)


def _settled(one: PairPlan, kept: Any) -> bool:
    """Whether ``kept`` already holds what applying ``one`` would record (``pair_write._record``)."""
    links = dict(kept.links or {})
    if any(links.get(remote_id) != content_id for remote_id, content_id in one.links.items()):
        return False
    if one.withheld:
        # A short listing records the links alone, and says a kept order again (R-3038).
        return _as_the_snapshot(kept) or _said_again(one, kept)
    if not (_as_the_snapshot(kept) or (one.own_adds_awaited and _said_again(one, kept))):
        # R-3038. BOTH SIDES CAN STAND AS THE SNAPSHOT SAYS, put back there since a sync
        # that skipped one, or stopped. The order it kept goes only as this sync records, or
        # is said again by one that waits with nothing recorded (R-3035).
        return False
    # U1112. With every withdrawn track kept, as ``pair_write._record`` keeps it.
    held = tuple(pair_merge.distinct((*one.account_now, *one.kept_off)))
    # The record keeps the listed order, unread tracks among it (R-1264), which
    # the plan's own list leaves out, so they are set aside. R-3054. BUT A MOVE OF ONE THE
    # MERGE COUNTED is recorded though it left nothing to write, or it reads as new for good.
    if one.unread_reordered:
        return False
    unread = {named.remote_id for named in one.unread}
    if kept.account is None or tuple(x for x in kept.account if x not in unread) != held:
        return False
    rows = tuple((member.content_id, member.row_id) for member in kept.rekordbox or ())
    if kept.rekordbox is None or rows != tuple(tuple(row) for row in one.rekordbox_before):
        return False
    dated = {one_id: one.account_dates[one_id] for one_id in held if one_id in one.account_dates}
    if set(kept.kept_off) != set(one.kept_off) or set(kept.returned) != set(one.returned):
        return False
    return dict(kept.account_added or {}) == dated


def _as_the_snapshot(kept: Any) -> bool:
    """Whether the order kept on a pair, if any, says no more than its snapshot does (R-3044).

    As a stop at its first request leaves it, so a pair put back since has nothing to record.
    NEVER ONE A SYNC THAT SKIPPED A SIDE KEPT, which finished, so what it left is still to record.
    A TRACK IT HOLDS ON THE ACCOUNT ALONE says more: taken off and put back elsewhere later,
    it would read as a reorder made there, over one made in rekordbox. So does one the
    account did not place at that sync, whose move is still to be told (R-3042).
    """
    left = kept.order_left
    if left is None:
        return True
    if kept.side_skipped:
        return False
    account = kept.account or ()
    rows = [member.content_id for member in kept.rekordbox or ()]
    return (
        not left.unseen
        and set(left.account) == set(account)
        and set(rows) <= set(left.rekordbox)
        and not pair_merge.order_changed(left.account, account)
        and not pair_merge.order_changed(left.rekordbox, rows)
    )


def _said_again(one: PairPlan, kept: Any) -> bool:
    """Whether the order kept on a pair is the one applying ``one`` would keep, whenever it was kept (R-3038)."""
    from dataclasses import replace

    from cratekit.sync import pair_write

    # R-3053. WHAT IS OWED IS NO DIFFERENCE where nothing else is one: a record from before it
    # was kept says nothing of it, and a list served short only guesses at it anew. R-3108. NOR IS
    # WHAT MAY LEAD where a list is short: one let go of that it leaves out stands where it was kept.
    said = kept.order_left
    again = replace(pair_write.order_left(one, kept), at=said.at, owed=said.owed)
    return (replace(again, leading=said.leading) if one.withheld else again) == said


def moved(planned: Plan, *, rekordbox: bool = True) -> dict[str, int]:
    """The tracks that change place on each side written (U1224), ``rekordbox`` False where it was skipped."""
    account = sum(pair_orders.account_moves(one, rekordbox=rekordbox) for one in planned.pairs)
    if not rekordbox:
        return {"account": account}
    return {
        "rekordbox": sum(pair_orders.rekordbox_moves(one) for one in planned.pairs),
        "account": account,
    }


def per_pair(
    planned: Plan, unsettled: frozenset[str] = frozenset(), *, rekordbox: bool = True
) -> list[dict[str, Any]]:
    """Each pair's changes counted, both playlists named (U1089).

    ``writes`` is whether approving it changes anything: a side's track
    written, a playlist made, an order sent, a track queued, the pair's first
    sync, its marking or a stopped write it finishes, or a record that would
    move (``unsettled``, :func:`unsettled`'s keys). A pair whose ``writes``
    is false is already the same list on both sides, as last recorded, or stands as
    last recorded while it waits for a stopped write's own add to show (R-3035).
    ``rekordbox`` False counts no track moved on that side, skipped at its gate (U1224).
    """
    rows: list[dict[str, Any]] = []
    for one in planned.pairs:
        items = _items(one)

        def count(side: str, action: str, items: list[dict[str, Any]] = items) -> int:
            return sum(1 for item in items if item["side"] == side and item["action"] == action)

        changes = any(
            item["action"] in _WRITES and item["side"] not in _LISTED_ONLY for item in items
        )
        rows.append(
            {
                "pair": one.target.key,
                "account": one.name,
                "twin": one.home.name if one.home is not None else one.rekordbox_name,
                "rekordbox_adds": count("rekordbox", "add"),
                "rekordbox_removes": count("rekordbox", "remove"),
                "account_adds": count("account", "add"),
                "account_removes": count("account", "remove"),
                "rekordbox_moves": pair_orders.rekordbox_moves(one) if rekordbox else 0,
                "account_moves": pair_orders.account_moves(one, rekordbox=rekordbox),
                "acquire": count("library", "acquire"),
                "on_hold": len(one.on_hold),
                # U1238, ONLY FOR A RENAME, on the gate whose side it is.
                **({"renamed_to": one.change.rename} if rekordbox and one.change.rename else {}),
                "writes": bool(
                    changes
                    or one.first
                    or not one.target.marked
                    or (one.finishing and not one.own_adds_awaited)
                    or one.target.key in unsettled
                ),
            }
        )
    return rows


def waiting(planned: Plan, unsettled: frozenset[str] = frozenset()) -> int:
    """How many pairs this plan writes or unpairs: none means no gate is asked (U1089)."""
    rows = per_pair(planned, unsettled)
    return sum(1 for row in rows if row["writes"]) + len(planned.unpaired)


def _rows_go(one: PairPlan) -> str:
    """Where the rows of ``one.unread_placed`` go, as the gate and the warning say it (R-3043, R-3052, R-3081)."""
    if one.unread_behind:
        return "the account lists it, behind any row put just before it here that a sync added after it there"
    if not one.finishing_order:
        return "the account lists it"
    if not one.stop_unread_moved:
        return "the stopped order has it"
    if not one.stop_unread_others:
        return "it was moved to on the account"
    return "the stopped order has it, or it was moved to on the account since"


def _goes_behind(one: PairPlan) -> str:
    """What the account's order does to a track not read whose place it changes, or nothing (R-3081, R-3131)."""
    if one.adds_before:
        return (
            "the account's order puts a row a sync adds there before the one it stands just "
            "before in rekordbox, unless rekordbox is skipped, where it goes behind that one"
        )
    if not (one.unread_behind and one.account_order):
        return ""
    return (
        "the account's order puts a row put just before it in rekordbox, which an earlier sync "
        "added after it there, before it"
    )


def facts(planned: Plan, unsettled: frozenset[str] = frozenset()) -> dict[str, Any]:
    """The facts beside the items on the gate screen, one line per pair."""
    from cratekit.modules.outbound.pairs import REKORDBOX_SIDE
    shown: dict[str, Any] = {"pairs": len(planned.pairs)}
    for one in planned.pairs:
        lead = "the account's" if (one.finish_led or one.merged.leader) == pair_merge.ACCOUNT else "rekordbox's"
        made = ""
        if one.place is not None:
            folder = {
                FOLDER_CREATE: "a new root folder",
                FOLDER_REUSE: "its root folder",
                FOLDER_ADOPT: "the root folder already of that name",
            }[one.place.action]
            made = f"made on the account in {folder} {one.place.folder!r}, "
        if one.home is not None:
            # U202. The rekordbox side has no identifier yet.
            head = (
                f"{one.name!r} on the account, made in rekordbox as {one.home.where!r}; "
            )
        else:
            head = (
                f"{one.name!r} {made}on the account with {one.rekordbox_name!r} "
                f"({one.target.rekordbox_id}) in rekordbox; "
            )
        shown[f"pair {one.target.key}"] = (
            head
            + (
                "first sync, additions only, and it completes only when both sides "
                "are applied; "
                if one.first
                else ""
            )
            + ("not yet marked, approving marks it; " if not one.target.marked else "")
            + (
                f"finishes run {one.finishing}'s write, stopped part way through its "
                f"order, "
                + (
                    # R-1446. Only its unread tracks were moved since, by hand.
                    (
                        "and the account stands off its moves' path only by where tracks "
                        "the account lists with no title or no artist stand, "
                        if one.stop_unread_unsent
                        else "and only tracks the account lists with no title or no artist "
                        "were moved since the stop, "
                    )
                    + "which neither side's order reads, so each one moved stays where "
                    "it was put, "
                    + (
                        "any other goes where the stopped order was taking it or else "
                        "behind the track it follows, "
                        if one.stop_unread_others
                        else ""
                    )
                    + "and the rest of its order is finished; "
                    if one.stop_unread_moved
                    else "and the account stands where none of its moves leaves it, which "
                    "is the provider's partial state as often as an edit, so its order "
                    "is not read as anybody's; "
                    if one.finishing_off_path
                    else "so its moves are not read as anybody's; "
                    if one.finishing_order
                    else (
                        "whose additions and removals are read as that write's; "
                        if one.finishing_folded
                        else ""
                    )
                    + (
                        "a sync since skipped one side of the pair or stopped, so each side's "
                        "order is read against the one that sync left it in; "
                        if one.stop_passed
                        else "none of its moves was sent, so the account's order is read "
                        "as yours; "
                        if one.stop_moved_nothing
                        else "the account was reordered since syncs after the stop read "
                        "it settled, so its order is read as yours; "
                    )
                )
                + (
                    f"what run {one.finishing_over} left in rekordbox, stopped too, is read "
                    f"as that write's, so a track taken off since is read as taken off; "
                    if one.finishing_over
                    else ""
                )
                if one.finishing
                else ""
            )
            + f"order follows {lead}"
            + (
                f"; the account's order is kept only for pairs under {ORDER_FOLDER}, so "
                f"it is left as it is there"
                if one.order_unkept
                else ""
            )
            + (
                f"; the account withheld {one.withheld.get('withheld', 0)} track(s), so "
                f"nothing is removed or reordered there"
                if one.withheld
                else ""
            )
            + (
                f"; the account lists {len(one.unread)} track(s) with no title or no "
                f"artist, so each is left where it is on both sides"
                + (
                    # R-3043. Its order leads, so a linked row takes its place there.
                    f", except that rekordbox holds {len(one.unread_placed)} of them where "
                    + _rows_go(one)
                    if one.unread_placed and not one.change.empty
                    else ""
                )
                + (f", except that {behind}" if (behind := _goes_behind(one)) else "")
                + (
                    # R-3080. One that keeps rekordbox's place, which the new order has not.
                    f", and {len(one.unread_unplaced)} of them could not be placed in "
                    + ("the finished" if one.finishing_order else "the account's")
                    + f" order where rekordbox has them, so each goes behind the nearest track before "
                    f"it in rekordbox that stays: {_unplaced(one)}"
                    if one.unread_unplaced
                    else ""
                )
                + (
                    # R-1432. A finish puts one back where the stopped order
                    # was taking it, not where an interrupted move left it.
                    ", and the account's order puts each where the stopped order was "
                    "taking it, or else behind the track it follows"
                    if one.finishing_order
                    and one.account_order
                    and (not one.stop_unread_moved or one.stop_unread_others)
                    else ""
                )
                if one.unread
                else ""
            )
            + (
                # R-3099. It follows the account's but for these, whose place there nobody gave them.
                f"; the account withdrew {len(back)} track(s) and lists each again, so the row of each "
                f"keeps its place in rekordbox and the account's order is written to match"
                if one.account_order and (
                    back := set(one.rows_held).intersection(one.account_now).difference(one.places_kept)
                )
                else ""
            )
            + (
                # R-3114. Nor these, which a person placed there while the account gave no title.
                f"; {len(one.places_sent)} track(s) the account listed with no title or no artist read "
                f"now, so the row of each keeps its place in rekordbox and the account's "
                f"order is written to match"
                if one.account_order and one.places_sent
                else ""
            )
            + (
                f"; {len(one.tied)} row(s) matched as one of several releases that all "
                f"agree with it, the hearted one or else the lowest numbered"
                if one.tied
                else ""
            )
            + pair_rename.said(one)
        )
    for gone in planned.unpaired:
        if gone.gone == REKORDBOX_SIDE:
            shown[f"pair {gone.account_id}"] = (
                f"the rekordbox playlist {gone.rekordbox_name or gone.rekordbox_id!r} is "
                f"{gone.why or 'gone'}, so {gone.name!r} is unpaired and left on the account"
            )
            continue
        shown[f"pair {gone.account_id}"] = (
            f"{gone.name!r} is gone from the account, so its "
            f"{'playlist' if gone.made else 'twin'} "
            f"{gone.rekordbox_name or gone.rekordbox_id!r} is unpaired and left in rekordbox"
        )
    if planned.listed:
        from cratekit.sync import pair_discover

        # U1132. SIFT'S PLAYLISTS BY NAME, each with why, since nobody expects them gone.
        shown["not paired"] = "; ".join(
            f"{len(rows)} {kind}"
            + (
                " (" + "; ".join(f"{one.where}: {one.why}" for one in rows) + ")"
                if kind == pair_discover.SIFT
                else ""
            )
            for kind, rows in pair_discover.by_kind(planned.listed).items()
        )
    if planned.listed_back:
        shown["not made in rekordbox"] = f"{len(planned.listed_back)} account playlist(s)"
    # U1112. WHY A REMOVAL WAS NOT PLANNED, each row under its own heading.
    relinked = [
        f"{one.name!r}: {kept.named.artist} - {kept.named.title}, {_relink_said(kept)}"
        for one in planned.pairs
        for kept in one.relinked
    ]
    if relinked:
        shown[RELINKED_FACT] = relinked
    withdrawn = [
        f"{one.name!r}: {named.artist} - {named.title} ({named.remote_id}), {named.reason}"
        for one in planned.pairs
        for named in one.newly_withdrawn
    ]
    if withdrawn:
        shown[WITHDRAWN_FACT] = withdrawn
    # U1089. What a pass and the app's approval window read, by name.
    shown[PAIRS_FACT] = per_pair(planned, unsettled)
    shown[WAITING_FACT] = waiting(planned, unsettled)
    shown[MOVED_FACT] = moved(planned)
    if planned.left_out:
        shown[LEFT_OUT_FACT] = [
            f"{account_id}: {why}" for account_id, why in planned.left_out.items()
        ]
    if planned.stopped:
        shown[STOPPED_FACT] = planned.stopped
    return shown



def _warnings(planned: Plan) -> list[dict[str, str]]:
    """What the plan could not do, said by name, one warning per kind."""
    said: list[dict[str, str]] = []
    if planned.stopped:
        said.append({"code": PLAN_STOPPED, "message": planned.stopped})
    # U1115. Each pair planned from a held read, and the store refused.
    said.extend({"code": code, "message": message} for code, message in planned.reads_said)
    if planned.left_out:
        said.append(
            {
                "code": LEFT_OUT,
                "message": (
                    f"{len(planned.left_out)} marked pair(s) were not synced: "
                    + "; ".join(
                        f"{account_id}: {why}" for account_id, why in planned.left_out.items()
                    )
                ),
            }
        )

    def listed(rows: Sequence[Named]) -> str:
        return "; ".join(
            f"{row.artist} - {row.title}" + (f" ({row.reason})" if row.reason else "")
            for row in rows
        )

    unmatched = [row for one in planned.pairs for row in one.unmatched]
    if unmatched:
        said.append(
            {
                "code": UNMATCHED,
                "message": (
                    f"{len(unmatched)} rekordbox track(s) have no match on the account "
                    f"and stay in rekordbox only: {listed(unmatched)}"
                ),
            }
        )
    awaiting = [row for one in planned.pairs for row in one.awaiting]
    if awaiting:
        # R-1385. One another pair of this plan queues is said apart, since no
        # job holds it until that pair's rekordbox side is applied.
        here = [row for row in awaiting if row.reason.startswith(QUEUED_HERE)]
        before = [row for row in awaiting if not row.reason.startswith(QUEUED_HERE)]
        parts: list[str] = []
        if before:
            parts.append(
                f"{len(before)} account track(s) were queued for acquisition, by an "
                f"earlier sync or for another pair, and are not in the library yet: "
                f"{listed(before)}"
            )
        if here:
            parts.append(
                f"{len(here)} account track(s) another pair of this sync lists are "
                f"queued once, for that pair, when its rekordbox side is applied: "
                f"{listed(here)}"
            )
        said.append({"code": AWAITING, "message": "; ".join(parts)})
    # Each once, however many pairs list it, since its command is run once.
    undone = list({row.remote_id: row for one in planned.pairs for row in one.landing_undone}.values())
    if undone:
        said.append(
            {
                "code": LANDING_UNDONE,
                "message": (
                    f"{len(undone)} account track(s) were landed before and the rekordbox "
                    f"database no longer holds their rows, as after a restore, while their "
                    f"files are still in the library, so none is downloaded again; land each "
                    f"with the command beside it, and the next crate sync pair puts it in its "
                    f"rekordbox playlist: {listed(undone)}"
                ),
            }
        )
    holding = [one for one in planned.pairs if one.on_hold]
    if holding:
        said.append(
            {
                "code": ON_HOLD,
                "message": (
                    f"{sum(len(one.on_hold) for one in holding)} account track(s) the "
                    f"library lacks are held for your choice and were not queued, each "
                    f"named on the gate: "
                    + "; ".join(
                        f"{one.name}: {len(one.on_hold)} (crate sync release "
                        f"{one.target.account_id})"
                        for one in holding
                    )
                    + "; crate sync release --all lets every twin's go"
                ),
            }
        )
    ambiguous = [row for one in planned.pairs for row in one.ambiguous]
    if ambiguous:
        said.append(
            {
                "code": AMBIGUOUS,
                "message": (
                    f"{len(ambiguous)} account track(s) are carried by more than one "
                    f"library row, so none was added to rekordbox: {listed(ambiguous)}"
                ),
            }
        )
    relinked = [kept for one in planned.pairs for kept in one.relinked]
    if relinked:
        said.append(
            {
                "code": RELINKED,
                "message": (
                    f"{len(relinked)} account track(s) were put in place of another release "
                    f"of the same recording, which no person does, so each row stays in "
                    f"rekordbox and is relinked to the new release, or kept where that "
                    f"release took the place of another row too: "
                    + "; ".join(
                        f"{kept.named.artist} - {kept.named.title} ({_relink_said(kept)})"
                        for kept in relinked
                    )
                ),
            }
        )
    withdrawn = [row for one in planned.pairs for row in one.newly_withdrawn]
    if withdrawn:
        said.append(
            {
                "code": WITHDRAWN,
                "message": (
                    f"{len(withdrawn)} account track(s) are gone from the playlist and "
                    f"were not taken off by a person, so each row stays in rekordbox and "
                    f"the track is never put back on the account: {listed(withdrawn)}"
                ),
            }
        )
    if planned.listed:
        from cratekit.sync import pair_discover

        parts = []
        for kind, rows in pair_discover.by_kind(planned.listed).items():
            if kind == pair_discover.SKIPPED:
                reasons: dict[str, int] = {}
                for one in rows:
                    reasons[one.why] = reasons.get(one.why, 0) + 1
                parts.extend(
                    f"{count} playlist(s) skipped: {why}" for why, count in reasons.items()
                )
                continue
            parts.append(
                f"{len(rows)} {pair_discover.SAID[kind]}: "
                + "; ".join(f"{one.where} ({one.why})" for one in rows)
            )
        said.append(
            {
                "code": NOT_DISCOVERED,
                "message": "rekordbox playlists not paired with the account: " + "; ".join(parts),
            }
        )
    if planned.listed_back:
        said.append(
            {
                "code": NOT_BROUGHT,
                "message": (
                    f"{len(planned.listed_back)} account playlist(s) in a synced folder were "
                    f"not made in rekordbox: "
                    + "; ".join(f"{one.where} ({one.why})" for one in planned.listed_back)
                ),
            }
        )

    def called(one: PairPlan, call: pair_merge.Call) -> str:
        named = one.names.get(call.key)
        words = f"{named.artist} - {named.title}" if named is not None else call.key
        added = "the account" if call.added_on == pair_merge.ACCOUNT else "rekordbox"
        removed = "rekordbox" if call.added_on == pair_merge.ACCOUNT else "the account"
        return f"{words} in {one.name!r} (added on {added}, taken off {removed})"

    by_time = [
        (one, call)
        for one in planned.pairs
        for call in one.merged.calls
        if call.outcome != pair_merge.TIME_UNKNOWN
    ]
    if by_time:
        said.append(
            {
                "code": LATER_CHANGE,
                "message": (
                    f"{len(by_time)} track(s) were added on one side and taken off the other "
                    f"since the last sync, and the later change is applied to both: "
                    + "; ".join(
                        called(one, call)
                        + (
                            ", kept, the removal was not later"
                            if call.kept
                            else ", taken off both, the removal was later"
                        )
                        for one, call in by_time
                    )
                ),
            }
        )
    unknown = [
        (one, call)
        for one in planned.pairs
        for call in one.merged.calls
        if call.outcome == pair_merge.TIME_UNKNOWN
    ]
    if unknown:
        said.append(
            {
                "code": TIME_UNKNOWN,
                "message": (
                    f"{len(unknown)} track(s) were added on one side and taken off the other "
                    f"since the last sync, and when one of the two was done is not known, so "
                    f"each stays on both: "
                    + "; ".join(called(one, call) for one, call in unknown)
                ),
            }
        )
    withheld = [one for one in planned.pairs if one.withheld]
    if withheld:
        said.append(
            {
                "code": WITHHELD,
                "message": (
                    "the account withheld tracks it counts on "
                    + ", ".join(
                        f"{one.name!r} ({one.withheld.get('withheld', 0)})" for one in withheld
                    )
                    + ", so nothing there was read as removed and nothing is removed "
                    "from or reordered on the account until it serves the whole list"
                ),
            }
        )
    unread = [(one, named) for one in planned.pairs for named in one.unread]
    if unread:
        # R-1432, R-1446. A finish places unread tracks by the stopped order,
        # unless the person moved them all.
        finished_unread = any(
            one.finishing_order
            and one.account_order
            and (not one.stop_unread_moved or one.stop_unread_others)
            for one, _named in unread
        )
        rows_go = sorted(
            {_rows_go(one) for one, _named in unread if one.unread_placed and not one.change.empty}
        )
        said.append(
            {
                "code": UNREAD,
                "message": (
                    f"the account lists {len(unread)} track(s) that cannot be read, so each "
                    f"stays where it is on both sides until it reads"
                    + "".join(
                        ", except that where the account's order leads rekordbox holds one "
                        f"it already has where {there}"
                        for there in rows_go
                    )
                    + "".join(
                        f", except that {behind}"
                        for behind in sorted({_goes_behind(one) for one, _named in unread} - {""})
                    )
                    + "".join(
                        # R-3080.
                        f", and in {one.name!r} {len(one.unread_unplaced)} could not be placed in that "
                        f"order where rekordbox has them, so each goes behind the nearest track before "
                        f"it in rekordbox that stays: {_unplaced(one)}"
                        for one in planned.pairs
                        if one.unread_unplaced
                    )
                    + (
                        ", except that a pair finishing a stopped order puts each where "
                        "that order was taking it, or else behind the track it follows"
                        if finished_unread
                        else ""
                    )
                    + ": "
                    + "; ".join(
                        f"{one.name!r}: {named.artist or '?'} - {named.title or '?'} "
                        f"({named.reason})"
                        for one, named in unread
                    )
                ),
            }
        )
    finishing = [one for one in planned.pairs if one.finishing]
    if finishing:
        said.append(
            {
                "code": FINISHING,
                "message": (
                    f"{len(finishing)} pair(s) finish a write stopped part way through its "
                    f"order, so that write's own moves, additions and removals are not "
                    f"read as anybody's edit: "
                    + "; ".join(
                        f"{one.name!r} (run {one.finishing}, "
                        + (
                            (
                                "the account stands off its path only by where tracks the "
                                "account cannot read stand, so it is not read as a reorder; "
                                if one.stop_unread_unsent
                                else "only tracks the account cannot read were moved since, "
                                "so it is not read as a reorder; "
                            )
                            if one.stop_unread_moved
                            else "the account stands where none of its moves leaves it, so "
                            "it is not read as a reorder; "
                            if one.finishing_off_path
                            else ""
                        )
                        + (
                            f"order follows {'the account' if (one.finish_led or one.merged.leader) == pair_merge.ACCOUNT else 'rekordbox'})"
                            if one.finishing_order
                            else "a sync since skipped one side of the pair or stopped, so each side's "
                            "order is read against the one that sync left it in; order "
                            f"follows {'the account' if one.merged.leader == pair_merge.ACCOUNT else 'rekordbox'})"
                            if one.stop_passed
                            else "the account was reordered since; order follows rekordbox)"
                            if one.merged.leader == pair_merge.REKORDBOX
                            else "none of its moves was sent, so the account's order "
                            "leads)"
                            if one.stop_moved_nothing
                            else "the account was reordered since syncs after the stop "
                            "read it settled, so its order leads)"
                        )
                        for one in finishing
                    )
                ),
            }
        )
    said.extend(pair_rename.warnings(planned.pairs))
    if planned.landings_unread:
        waiting = [(one, named) for one in planned.pairs for named in one.landing_unread]
        said.append(
            {
                "code": LANDING_UNREAD,
                "message": (
                    "the session log could not be read whole, so a landing it records may "
                    "have brought in a track the library lacks, and "
                    + (
                        f"{len(waiting)} account track(s) that carry an ISRC were held and "
                        f"not queued until it reads: "
                        + "; ".join(
                            f"{one.name!r}: {named.artist or '?'} - {named.title or '?'}"
                            for one, named in waiting
                        )
                        if waiting
                        # THE SCAN WAS READ AND NOTHING WAITED ON IT, never zero held.
                        else "no track this plan would queue waited on it"
                    )
                    + ". Unread: "
                    + "; ".join(planned.landings_unread)
                    + ". This verb never moves or repairs a record"
                ),
            }
        )
    if planned.stopped_unread:
        said.append(
            {
                "code": STOPPED_UNREAD,
                "message": (
                    f"{len(planned.stopped_unread)} run(s)' steps could not be read, so a "
                    f"write stopped part way in them was not looked for, and a pair it "
                    f"left part ordered is planned as if nothing stopped: "
                    + "; ".join(planned.stopped_unread)
                ),
            }
        )
    return said
