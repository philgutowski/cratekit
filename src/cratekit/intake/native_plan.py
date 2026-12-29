"""The plan of a native landing, and the readers of INBOX, the collection and
the log it shares; every name here is reached through :mod:`cratekit.intake.native`."""

from __future__ import annotations

import os
import unicodedata
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Any, Iterable, Mapping, Sequence

from cratekit.acquire import export_rates
from cratekit.cli.output import digest_of
from cratekit.core import config, locations, rb_writer, session, tags, tree_registry
from cratekit.core.cause import CratekitError, Remedy, refuse
from cratekit.intake import drift, inbox_order, ingest, label_filing, native, set_playlist
from cratekit.intake.native import (
    _ORIGIN,
    ADD,
    ALBUM_ARTIST,
    ANALYZE,
    BATCH_PLAYLIST_KEY,
    DYN_NO_CATEGORY,
    DYN_VALUE,
    FILED_BATCH_KEY,
    INBOX_JOB_KEY,
    NOT_LANDED,
    PASS_KEY,
    PRESENT,
    UNSUPPORTED,
    VOX_NO_CATEGORY,
    VOX_UNCALIBRATED,
    VOX_UNREADABLE,
    WORKFLOW,
    FavoritesPlan,
    HeartItem,
    NativePlan,
    OwnedHeartItem,
    PlaylistPlan,
    RowPlan,
    Word,
)
from cratekit.write import metadata, metadata_cli, numbers, routing_pass, row_link, trees

if TYPE_CHECKING:
    from datetime import datetime

    from cratekit.favorites import colour as colour_mod
    from cratekit.intake.account_playlists import Left


def _property(db: Any) -> Any:
    from pyrekordbox.db6 import tables

    return db.session.query(tables.DjmdProperty).first()


def choose_device(db: Any) -> tuple[str, str]:
    """The device whose ``MasterDBID`` is the library's own, as (device id, master id).

    ASSERTED, NEVER TRUSTED: ``add_content`` stamps the first device the query
    returns, and a library holds one per machine that opened it. Several
    matches take the lowest identifier, so query order cannot decide.
    """
    from pyrekordbox.db6 import tables

    property_row = _property(db)
    dbid = None if property_row is None else str(getattr(property_row, "DBID", "") or "")
    devices = list(db.session.query(tables.DjmdDevice).all())
    matching = sorted(
        (device for device in devices if dbid and str(device.MasterDBID) == dbid),
        key=lambda device: str(device.ID),
    )
    if not matching:
        raise refuse(
            "collection-unreadable",
            f"no device row in the database carries the library's own identifier "
            f"{dbid!r}, so a content row could not be stamped with the device that "
            f"owns this library; {len(devices)} device row(s) were read",
            remedy=Remedy.REPORT_DEFECT,
            origin=_ORIGIN,
            detail={"dbid": dbid, "devices": [str(device.ID) for device in devices]},
        )
    return str(matching[0].ID), str(matching[0].MasterDBID)


def stored_folder_path(path: Path, *, base_drive: str | None, current_drive: str | None) -> str:
    """The ``FolderPath`` rekordbox's own rows would carry for a mounted ``path``.

    UNDER THE BASE DRIVE, NOT THE MOUNTED ONE: rekordbox remaps the drive the
    database was made on at runtime, so a path under the current drive takes
    the base drive's prefix. NFC, as rekordbox stores, since one byte of
    difference is a second row for one file (KTD27).
    """
    text = locations.norm_for_compare(str(path))
    if base_drive and current_drive and base_drive != current_drive:
        current = locations.norm_for_compare(current_drive).rstrip("/\\")
        if text == current or text.startswith(current + os.sep):
            return locations.norm_for_compare(base_drive).rstrip("/\\") + text[len(current) :]
    return text


def file_type_of(path: Path) -> int | None:
    """The binding's file type for ``path``'s suffix, or None when it has none.

    Asked at plan time, since the binding raises the wrong exception class on
    an unknown suffix. None rather than a refusal: the file is planned as
    :data:`UNSUPPORTED` and stays in staging, and the batch still lands.
    """
    from pyrekordbox.db6.tables import FileType

    name = path.suffix.lstrip(".").upper()
    found = getattr(FileType, name, None) if name else None
    return None if found is None else int(found.value)


def anchored_intake_root(db: Any, tree_id: str, registry: tree_registry.Registry) -> str:
    """The intake tree's adopted root, or the refusal that names ``tree cutover``.

    THROUGH THE SHARED ASSERTION. A tree still on the bridge is rephrased with
    the verb that fixes it, since here it means the person has not cut over yet.
    """
    try:
        return tree_registry.anchored_root(
            tree_id, registry, root_exists=lambda root_id: db.get_playlist(ID=root_id) is not None
        )
    except tree_registry.TreeModeRefused as exc:
        if exc.cause.reason != "tree-unconverged" or exc.mode != tree_registry.Mode.XML:
            raise
        raise refuse(
            "tree-unconverged",
            f"the intake tree {tree_id!r} is still on the xml bridge, so a landing "
            f"adds nothing to the collection through the database; the xml landing "
            f"takes --export, or cut the intake tree over first",
            remedy=Remedy.COMPLETE_PENDING_ACTION,
            steps=(
                f"run crate tree cutover {tree_id} --export with a Fresh Export to "
                f"move the intake tree to the database",
                "or land with --export to splice the batch into that export as before",
            ),
            origin=_ORIGIN,
            detail={"tree_id": tree_id, "mode": str(exc.mode)},
            inner=exc.cause,
        ) from exc


def plan_rows(
    cfg: config.Config, db: Any, *, tree_id: str, registry: tree_registry.Registry, batch: str,
    files: Sequence[tuple[Path, Path]], split: Sequence[PlaylistPlan] = (),
    unplanned_left: Sequence[tuple[str, Left]] = (), pass_name: str | None = None,
    hearts: Sequence[HeartItem] = (), favorites_source: str | None = None,
    owned_hearts: Sequence[OwnedHeartItem] = (),
    set_plan: set_playlist.SetPlaylistPlan | None = None, batch_playlist_id: str = "",
    set_job_id: str = "", inbox_leftovers: Sequence[str] = (), inbox_found_by_name: bool = False,
    labels: label_filing.LabelPlan | None = None, twins: Sequence[Any] = (),
    old_display: str | None = None, batch_without_hearts: str = "",
    raised: Mapping[str, datetime] | None = None,
) -> NativePlan:
    """Plan one row per file and one playlist, against the open database.

    ``files`` pairs each staged file with its target, for which the row is
    planned. What the caller planned on this handle is digested, less what this
    plan leaves in staging; a hearts home that cannot be resolved SKIPS the
    placement and says why, never refusing the landing.

    A FILE THE COLLECTION HOLDS IS PRESENT, NOT ADDED TWICE, matched through
    one index resolved on this machine; two active rows on one path count as
    present too, since a third is not the answer to a duplicate.

    A ROW WHOSE HOME THE PLAN PLACES IT IN IS KEPT OUT OF THE BATCH (U1121):
    ``homed`` holds it, and when no heart is left for the batch it takes
    ``batch_without_hearts``, the name a default named batch has without
    ``Favorites``, where one is given.
    """
    # THE QUEUE'S NAME IS RESERVED (U166): a batch of it would be rotated into
    # Archive with every row still waiting in it.
    if batch == ANALYZE:
        raise refuse(
            "intake-list-unusable",
            f"the batch name {batch!r} is the playlist under INBOX every landing "
            f"fills with the rows awaiting analysis, so no batch may take it and "
            f"nothing was planned; land with another --name, or rename the file",
            origin=_ORIGIN,
            detail={"batch": batch},
        )
    root_id = anchored_intake_root(db, tree_id, registry)
    root = db.get_playlist(ID=root_id)
    device_id, master_db_id = choose_device(db)
    base_drive, current_drive = rb_writer.recorded_db_drives(db)
    prefix_map = [locations.PrefixRule(a, b) for a, b in cfg.resolved_prefix_map()]
    index = trees.index_active_rows(
        routing_pass.content_rows(db), root=cfg.library.root, prefix_map=prefix_map
    )
    matches = trees.match_indexed_rows(
        [target for _source, target in files], index, root=cfg.library.root, prefix_map=prefix_map
    )
    rows: list[RowPlan] = []
    for (source, target), match in zip(files, matches):
        if match.outcome is trees.MatchOutcome.UNRESOLVED:
            # NOT ABSENT, UNASKED (R-770): the matcher never looked for a row,
            # so an add here could be a second row for a file already held.
            raise refuse(
                "intake-list-unusable",
                f"{target} resolves nowhere under the library at "
                f"{cfg.library.root} or its prefix rules, so the collection could "
                f"not be asked whether it already holds that file and no row was "
                f"planned for it",
                origin=_ORIGIN,
                detail={"target": str(target), "root": str(cfg.library.root)},
            )
        held = _holding(match)
        file_type = file_type_of(target)
        # Read off the staged file, which is the one that moves (U1077).
        rate = export_rates.held_rate(source)
        if file_type is None:
            action = UNSUPPORTED
            why = (
                f"{target.name} has a suffix rekordbox's database has no file type "
                f"for, so no content row can name it and it was left in staging; "
                f"convert it, or land it through the xml bridge"
            )
        elif rate is not None:
            # In the plan, so the gate and the rehearsal both read it (U1077).
            action, why = UNSUPPORTED, export_rates.held_sentence(target.name, rate)
        else:
            action, why = (ADD if held is None else PRESENT), ""
        rows.append(
            RowPlan(
                source=source, target=target, action=action,
                title=str(ingest.file_meta(source, cfg=cfg)["name"]),
                folder_path=stored_folder_path(
                    target, base_drive=base_drive, current_drive=current_drive
                ),
                file_name=target.name, file_size=source.stat().st_size,
                file_type=file_type or 0, content_link=None, content_id=held, why=why,
            )
        )
    # ONLY WHEN A ROW IS ADDED (U126): a landing of memberships alone needs no value.
    link = (
        row_link.library_link(db) if any(row.action == ADD for row in rows) else None
    )
    if link is not None:
        rows = [
            replace(row, content_link=link.value) if row.action == ADD else row for row in rows
        ]
    rows, vox_cut, vox_blocked = _vox_plan(cfg, db, rows)
    rows, drift_cut, dyn_blocked = _dyn_plan(cfg, db, rows)
    rows = _words_plan(db, rows)
    kept, dropped = _supported_only(split, rows)
    written_for = {one.account for one in kept}
    if labels is not None:
        labels = label_filing.supported_only(
            labels, {str(row.target) for row in rows if row.action != UNSUPPORTED}
        )
    found = analyze_playlist(db, str(root_id))
    favorites = _favorites_plan(db, hearts, rows, source=favorites_source, owned=owned_hearts)
    homed = () if set_plan is not None else _homed(favorites, labels)
    if batch_without_hearts and set_plan is None:
        writable = {str(row.target) for row in rows if row.action != UNSUPPORTED}
        if not any(str(item.target) in writable and str(item.target) not in homed for item in hearts):
            batch = batch_without_hearts
    planned = NativePlan(
        tree_id=tree_id, root_id=str(root_id), root_name=str(getattr(root, "Name", "") or ""),
        playlist=batch, database=Path(rb_writer.handle_path(db) or rb_writer.live_db_path(cfg)),
        device_id=device_id, master_db_id=master_db_id, base_drive=base_drive,
        current_drive=current_drive, rows=tuple(rows), link=link, digest="", playlists=kept,
        unplanned_left=(*unplanned_left, *dropped), pass_name=pass_name,
        favorites=favorites, homed=homed, set_playlist=set_plan, labels=labels, batch_playlist_id=batch_playlist_id,
        set_job_id=set_job_id, inbox_leftovers=tuple(inbox_leftovers),
        inbox_found_by_name=inbox_found_by_name, vox_cut=vox_cut, vox_blocked=vox_blocked,
        drift_cut=drift_cut, dyn_blocked=dyn_blocked,
        twins=tuple(one for one in twins if one.account_id in written_for),
        analyze_playlist_id=str(found.ID) if found is not None else "",
        old_display=old_display, raised=dict(raised or {}),
    )
    planned = replace(planned, gaps=gap_closing(db, planned))
    planned = replace(planned, inbox_moves=inbox_moves(db, planned))
    return replace(planned, digest=digest_of(native.identity(planned)))


def _homed(
    favorites: FavoritesPlan | None, labels: label_filing.LabelPlan | None
) -> tuple[str, ...]:
    """The targets whose home this commit places them in (U1121), each once, hearts first.

    A heart when its home resolved (a skipped placement leaves its hearts in
    the batch), a label row when a year playlist holds it (a row with no label
    or year is unfiled, and stays).
    """
    found: list[str] = []
    if favorites is not None and not favorites.skipped:
        found.extend(str(item.target) for item in favorites.items)
    if labels is not None:
        found.extend(target for one in labels.years for target in one.targets)
    return tuple(dict.fromkeys(found))


def added_to(db: Any, plan: NativePlan) -> tuple[str, ...]:
    """Every playlist already there that ``plan``'s commit may add a membership to (R-2585).

    Each found by the write's own find: the batch playlist, recorded or by
    name under the root; Analyze when a row is added; All Favorites and every
    month the hearts go to, under the folder or beside a source at the root;
    the set's playlist, recorded or by name under its folder; each label year
    playlist. A twin and a new account playlist are made, so they hold no row
    yet, and a joined one (U1217) is numbered whole by its own write, which the
    plan names beside it. A WIDER NET COUNTS MORE, NEVER LESS: a playlist named here that
    the write then leaves alone only asks a rehearsal it did not need.
    """
    found: list[Any] = []
    if plan.batch_playlist_id:
        found.append(plan.batch_playlist_id)
    else:
        named = native.batch_playlist_named(db, plan, plan.root_id)
        found.append(named.ID if named is not None else "")
    if plan.to_add() and plan.analyze_playlist_id:
        found.append(plan.analyze_playlist_id)
    found.extend(hearts_added_to(db, plan.favorites))
    chosen = plan.set_playlist
    if chosen is not None:
        if chosen.playlist_id:
            found.append(chosen.playlist_id)
        elif chosen.folder_id:
            row = set_playlist.named_playlist_found(db, chosen.name, chosen.folder_id)
            found.append(row.ID if row is not None else "")
    if plan.labels is not None:
        found.extend(one.playlist_id for one in plan.labels.years)
    return tuple(dict.fromkeys(str(one) for one in found if one))


def inbox_moves(db: Any, plan: NativePlan) -> tuple[tuple[str, int], ...]:
    """Each live INBOX row already there that the landing's putting INBOX in order may move (U1119).

    ``(playlist id, place now)``, sorted by place. The new rows are newest, so
    they sit under Analyze; how many the write makes is known only then (the
    batch playlist is made only for what no account playlist claims), so every
    count from none to all is read and a row any of them moves is named. A
    WIDER NET COUNTS MORE, NEVER LESS, as :func:`added_to` says.
    """
    from datetime import datetime  # noqa: PLC0415 - beside its one use

    stamp = datetime.now()
    joins = {
        one.joined.playlist_id: settled
        for one in plan.playlists
        if one.joined is not None and (settled := one.settled()) is not None
    }
    raised = {**plan.raised, **{key: stamp for key, one in joins.items() if one.adds}}
    found = [
        one for _row, one in native.inbox_children(db, plan.root_id, plan.old_display, raised=raised)
    ]
    now = {one.playlist_id: one.seq for one in found}
    makes = sum(1 for one in plan.playlists if not one.deleted) - len(joins) + (
        0 if plan.batch_playlist_id or native.batch_playlist_named(db, plan, plan.root_id) else 1
    )
    analyze = bool(plan.to_add()) and not plan.analyze_playlist_id
    top = max(now.values(), default=0)
    # ONE BACK FROM ARCHIVE JOINS THE FOLDER (U1217), at its end until the order.
    back = [
        inbox_order.Child(key, inbox_order.SORTED, stamp, top + at)
        for at, key in enumerate((key for key, one in joins.items() if one.returns), start=1)
    ]
    found, top = [*found, *back], top + len(back)
    moved: set[str] = set()
    for count in range(makes + 1):
        made = [
            inbox_order.Child(f"<new {at}>", inbox_order.SORTED, stamp, top + 1 + at)
            for at in range(count)
        ]
        if analyze:
            made.append(inbox_order.Child("<new analyze>", inbox_order.FIRST, stamp, top + 1 + count))
        order = inbox_order.target([*found, *made])
        moved.update(key for key in inbox_order.repositioned(found, order) if key in now)
    return tuple(sorted(((key, now[key]) for key in moved), key=lambda one: (one[1], one[0])))


def hearts_added_to(db: Any, hearts: FavoritesPlan | None) -> tuple[str, ...]:
    """All Favorites and every month already there that ``hearts`` are placed into (R-2585).

    The month by the write's own find, under the folder or beside a source at
    the root. Empty for no hearts, or a home the plan skipped. Shared with the
    owned hearts alone, which place through the same home.
    """
    if hearts is None or hearts.skipped or not (hearts.items or hearts.owned):
        return ()
    from cratekit.favorites import placement  # noqa: PLC0415 - favorites is toggleable

    found = [hearts.source_id]
    for month in hearts.months:
        row = placement.month_found(db, month, hearts.folder_id)
        found.append(row.ID if row is not None else "")
    return tuple(str(one) for one in found if one)


def gap_closing(db: Any, plan: NativePlan) -> tuple[tuple[str, str, int, int], ...]:
    """Each membership already held that ``plan``'s commit would renumber, read from SQL (R-2585).

    The guarded commit closes up every playlist a membership joined, 1 to N,
    its marked rows at 0 (U958). A row the landing appends goes past every
    row there, so what moves of the rows already held is what the rule moves
    of them alone (:func:`cratekit.write.numbers.held_moves`). Each is
    ``(playlist id, membership id, place now, place after)``, sorted.
    """
    return numbers.held_moves(db, added_to(db, plan))


def _vox_plan(
    cfg: config.Config, db: Any, rows: list[RowPlan]
) -> tuple[list[RowPlan], float | None, str]:
    """Each row to be added with its file's score and whether it is given the vox My Tag (U127).

    THE TAG OWNS THE VOCAL SUB (R-841), so it takes the vocals verb's cut and
    comparison; only on a row this landing adds. NEVER A GUESS: no calibration
    or no My Tag category plans no tag and says why. Answers rows, cut and reason.
    """
    if not any(row.action == ADD for row in rows):
        return rows, None, ""
    try:
        cut = metadata_cli.load_vocal_threshold(cfg)
    except CratekitError as exc:
        # AN UNREADABLE CALIBRATION BLOCKS THE TAG, NOT THE LANDING. The
        # vocals verb is where it is repaired; holding the batch over it
        # would cost the whole intake.
        return rows, None, VOX_UNREADABLE.format(why=exc.cause.message)
    if cut is None:
        return rows, None, VOX_UNCALIBRATED
    if not rb_writer.my_tag_writable(db):
        return rows, cut, VOX_NO_CATEGORY
    scored: list[RowPlan] = []
    for row in rows:
        if row.action != ADD:
            scored.append(row)
            continue
        level, detector = metadata_cli.read_vocal_level(row.source)
        values = metadata_cli.vocal_tag_values(level, None, cut, detector=detector)
        scored.append(replace(row, voxlevel=level, vox=metadata_cli.VALUE_VOX in values))
    return scored, cut, ""


#: The tags a row's words are read from, in one container open (U163).
_WORD_TAGS: tuple[str, ...] = ("artist", "album", "albumartist", "genre", "date")

#: The two file tags a drift reading is read from (U157).
_DRIFT_TAGS = ("driftlevel", "drift")


def _dyn_plan(
    cfg: config.Config, db: Any, rows: list[RowPlan]
) -> tuple[list[RowPlan], float | None, str]:
    """Each row to be added with its file's drift, its verdict and whether it is tagged dyn (U157).

    AGAINST THE CUT CONFIGURED NOW, ``analysis.drift_cut``, so a changed cut
    moves the digest. Too little pulse reads steady; no reading reads unscored
    and gets no tag. Only on a row this landing adds, and the category is
    asked only when a row reads variable. Answers rows, cut and reason.
    """
    if not any(row.action == ADD for row in rows):
        return rows, None, ""
    cut = float(cfg.analysis.drift_cut)

    def judged(row: RowPlan) -> RowPlan:
        values = tags.read_tags(row.source, _DRIFT_TAGS)
        score, verdict = drift.reading(values["driftlevel"], values["drift"], cut)
        return replace(row, drift=score, drift_verdict=verdict)

    read = [judged(row) if row.action == ADD else row for row in rows]
    if not any(row.drift_verdict == drift.VARIABLE for row in read):
        return read, cut, ""
    if not rb_writer.my_tag_writable(db):
        return read, cut, DYN_NO_CATEGORY
    return [replace(row, dyn=row.drift_verdict == drift.VARIABLE) for row in read], cut, ""


def _words_plan(db: Any, rows: list[RowPlan]) -> list[RowPlan]:
    """Each row to be added with its artist, album and genre words and its year (U163).

    THE LANDING WRITES WHAT RELOAD TAGS WROTE (R-921), so the visit is Analyze
    Tracks alone. Never ``KeyID``, which is rekordbox's analysis. Only on a row
    this landing adds; a held row is ``crate tag rows``' to repair.
    """
    if not any(row.action == ADD for row in rows):
        return rows
    resolver = _Resolver(db)

    def worded(row: RowPlan) -> RowPlan:
        read = tags.read_tags(row.source, _WORD_TAGS)
        artist = resolver.word(rb_writer.ARTIST_TABLE, _word(read["artist"]))
        album_artist = resolver.word(rb_writer.ARTIST_TABLE, _word(read["albumartist"]))
        return replace(
            row,
            artist=artist,
            album=resolver.album(_word(read["album"]), album_artist),
            genre=resolver.word(rb_writer.GENRE_TABLE, _word(read["genre"])),
            year=year_of(read["date"]),
        )

    return [worded(row) if row.action == ADD else row for row in rows]


def _word(value: str | None) -> str:
    """A tag's first value as a lookup row's name, empty for a tag that holds only space.

    THE FIRST VALUE IN EVERY CONTAINER: ID3 joins a multi-value frame on NUL,
    and a NUL joined name is a lookup row no other row will ever share.
    """
    first = (value or "").split("\x00")[0]
    return first if first.strip() else ""


def year_of(date: str | None) -> int | None:
    """The year a date tag opens with, as rekordbox's ``ReleaseYear`` holds it, else None (U163).

    The first four characters when they are digits naming a year after zero;
    anything else is no year rather than a guess.
    """
    head = (date or "").strip()[:4]
    if len(head) != 4 or not head.isdigit() or int(head) == 0:
        return None
    return int(head)


class _Resolver:
    """The plan's lookup reads for one handle: each word resolved once, each table's convention read once (U163)."""

    def __init__(self, db: Any) -> None:
        self._db = db
        self._found: dict[tuple[str, str, str], str] = {}
        self._search: dict[str, str] = {}

    def word(self, table: str, name: str) -> Word | None:
        """The word for ``name`` in ``table``, linked or minted, or None for no name."""
        if not name:
            return None
        row_id = self._resolved((table, name, ""), lambda: _active_id(self._db, table, name))
        return self._shaped(Word(table=table, name=name, row_id=row_id))

    def album(self, name: str, album_artist: Word | None) -> Word | None:
        """The album word for ``name`` by ``album_artist``, or None for no name."""
        if not name:
            return None
        key = (rb_writer.ALBUM_TABLE, name, album_artist.name if album_artist else "")
        row_id = self._resolved(key, lambda: _active_album_id(self._db, name, album_artist))
        return self._shaped(
            Word(table=rb_writer.ALBUM_TABLE, name=name, row_id=row_id, album_artist=album_artist)
        )

    def _resolved(self, key: tuple[str, str, str], find: Any) -> str:
        if key not in self._found:
            self._found[key] = find()
        return self._found[key]

    def _shaped(self, word: Word) -> Word:
        """A mint given what its table stores in ``SearchStr``, a link as it is."""
        if word.row_id or word.table == rb_writer.GENRE_TABLE:
            return word
        if word.table not in self._search:
            self._search[word.table] = search_convention(self._db, word.table)
        convention = self._search[word.table]
        return replace(word, search=word.name if convention == SEARCH_NAME else convention)


def _lookup_class(table: str) -> Any:
    from pyrekordbox.db6 import tables

    return {
        rb_writer.ARTIST_TABLE: tables.DjmdArtist,
        rb_writer.ALBUM_TABLE: tables.DjmdAlbum,
        rb_writer.GENRE_TABLE: tables.DjmdGenre,
    }[table]


def _active_id(db: Any, table: str, name: str) -> str:
    """The first active row of ``table`` named exactly ``name``, as text, else empty."""
    rows = db.session.query(_lookup_class(table)).filter_by(Name=name)
    found = metadata.first_active_id(rows, table=table, name=name)
    return "" if found is None else str(found)


def _active_album_id(db: Any, name: str, album_artist: Word | None) -> str:
    """The first active album named ``name`` whose album artist is ``album_artist``'s row, else empty.

    An album artist the commit mints has no album yet, so its album is minted
    too. No album artist matches an album whose artist is empty.
    """
    if album_artist is not None and not album_artist.row_id:
        return ""
    want = album_artist.row_id if album_artist is not None else ""
    rows = [
        row
        for row in db.session.query(_lookup_class(rb_writer.ALBUM_TABLE)).filter_by(Name=name)
        if str(getattr(row, ALBUM_ARTIST, None) or "") == want
    ]
    found = metadata.first_active_id(rows, table=rb_writer.ALBUM_TABLE, name=name)
    return "" if found is None else str(found)


#: The ``SearchStr`` conventions :func:`search_convention` answers (U163), or NULL.
SEARCH_NAME = "name"
SEARCH_EMPTY = ""


def search_convention(db: Any, table: str) -> str | None:
    """What most active rows of ``table`` store in ``SearchStr``: their name, empty, or NULL (U163).

    UNMEASURED IN REKORDBOX, SO THE LIBRARY IS ASKED: a mint follows the
    majority of its rows, tombstones included. A tie or no counted row
    answers NULL, the binding's own default.
    """
    from collections import Counter

    counted: Counter[str | None] = Counter()
    for row in db.session.query(_lookup_class(table)):
        stored = getattr(row, "SearchStr", None)
        if stored is None:
            counted[None] += 1
        elif stored == "":
            counted[SEARCH_EMPTY] += 1
        elif stored == getattr(row, "Name", None):
            counted[SEARCH_NAME] += 1
    ranked = counted.most_common()
    if not ranked or (len(ranked) > 1 and ranked[0][1] == ranked[1][1]):
        return None
    return ranked[0][0]


def _favorites_plan(
    db: Any,
    hearts: Sequence[HeartItem],
    rows: Sequence[RowPlan],
    *,
    source: str | None,
    owned: Sequence[OwnedHeartItem] = (),
) -> FavoritesPlan | None:
    """Where the landing's hearts go, or None when it places none (U120, U146).

    AN OWNED HEART JOINS WHEN ALL FAVORITES DOES NOT HOLD IT LIVE (U146): one
    taken out by hand and still hearted joins again, since dropping a
    favourite takes both hand steps.
    """
    from cratekit.favorites import colour as colour_mod  # noqa: PLC0415 - favorites is toggleable
    from cratekit.favorites import placement  # noqa: PLC0415 - favorites is toggleable

    writable = {str(row.target) for row in rows if row.action != UNSUPPORTED}
    kept = tuple(item for item in hearts if str(item.target) in writable)
    if not (kept or owned) or not source:
        return None
    try:
        home = placement.resolve_home(db, source)
    except CratekitError as exc:
        # THE ONE REFUSAL A LANDING ABSORBS: no source, or two. Anything else
        # refuses, or a fail closed check would become a note.
        if exc.cause.reason != placement.SOURCE_MISSING:
            raise
        return FavoritesPlan(
            source_name=source, source_id="", folder_id="", folder_name="", items=(),
            skipped=exc.cause.message,
        )
    in_source = placement.members(db, home.source_id) if owned else frozenset()
    joining: list[OwnedHeartItem] = []
    seen: set[str] = set()
    for one in owned:
        if one.content_id in in_source or one.content_id in seen:
            continue
        seen.add(one.content_id)
        joining.append(one)
    if not kept and not joining:
        return None
    # THE COLOUR, READ NOW (U153): only a row with none takes Pink, and a row
    # a person coloured is held.
    pink, colour_skipped = placement.read_pink(db)
    to_colour: tuple[str, ...] = ()
    held: tuple[colour_mod.Held, ...] = ()
    if pink and joining:
        sorted_rows = colour_mod.sort_rows(db, pink, [one.content_id for one in joining])
        to_colour, held = sorted_rows.to_colour, sorted_rows.held
    return FavoritesPlan(
        source_name=home.source_name, source_id=home.source_id, folder_id=home.folder_id,
        folder_name=home.folder_name, items=kept, present=tuple(sorted(home.present)),
        owned=tuple(joining), pink=pink, colour_skipped=colour_skipped, colour=to_colour,
        held=held,
    )


def _supported_only(
    split: Sequence[PlaylistPlan], rows: Sequence[RowPlan]
) -> tuple[tuple[PlaylistPlan, ...], tuple[tuple[str, Left], ...]]:
    """The account playlists over only the targets a row can be written for, and what was dropped.

    An ``UNSUPPORTED`` file stays in staging, so it is listed as left. A
    playlist holding nothing else is not planned, and its left rows are
    answered by its name, so the landing still names it.
    """
    unsupported = {str(row.target) for row in rows if row.action == UNSUPPORTED}
    kept: list[PlaylistPlan] = []
    dropped: list[tuple[str, Left]] = []
    for one in split:
        members = tuple(
            member
            for member in one.members
            if member.target is None or str(member.target) not in unsupported
        )
        left = (
            *one.left,
            *(
                member.member.left(NOT_LANDED)
                for member in one.members
                if member.target is not None
                and str(member.target) in unsupported
                and member.member is not None
            ),
        )
        if members:
            kept.append(replace(one, members=members, left=left))
        else:
            dropped.extend((one.name, row) for row in left)
    return tuple(kept), tuple(dropped)


def with_filing(plan: NativePlan, predicted: Sequence[Any], reading: Any = None) -> NativePlan:
    """``plan`` with where adoption would file its rows, digested again (U165).

    ``reading``, a :class:`cratekit.adopt.filing_rule.Reading` made on the
    plan's own handle, adds the gaps the filing's commits close to the
    landing's and says what of the filing could not be read (U1096).
    """
    filed = replace(plan, filing=tuple(predicted))
    if reading is not None:
        filed = replace(
            filed,
            gaps=tuple(sorted({*filed.gaps, *reading.gaps})),
            filing_unread=tuple(reading.unread),
        )
    return replace(filed, digest=digest_of(native.identity(filed)))


def _committed(record: session.SessionRecord) -> bool:
    """Whether ``record`` is closed and its source committed."""
    return (
        record.state is session.SessionState.CLOSED
        and str(session.SourceState.COMMITTED) in record.sources.values()
    )


def _live_child(db: Any, playlist_id: str, root_id: str) -> Any | None:
    """The playlist ``playlist_id`` when it is live and directly under the root, else None."""
    row = db.get_playlist(ID=playlist_id)
    if (
        row is None
        or rb_writer.is_folder(row)
        or rb_writer.node_removed(row)
        or str(getattr(row, "ParentID", "") or "") != root_id
    ):
        return None
    return row


def recorded_inbox_playlist(
    cfg: config.Config, db: Any, job_id: str, root_id: str
) -> tuple[str, str] | None:
    """The INBOX playlist an earlier landing made for this set job, its id and name.

    THE SESSION RECORD IS THE JOB'S MEMORY OF IT (U135): the newest committed
    landing whose batch playlist names this job. One gone, removed or moved
    from under the root is no answer, and the write finds or makes one by name.
    """
    records, _unreadable = session.scan_log(cfg)
    found = [
        record
        for record in records
        if _committed(record)
        and isinstance(record.detail.get(BATCH_PLAYLIST_KEY), Mapping)
        and record.detail[BATCH_PLAYLIST_KEY].get(INBOX_JOB_KEY) == job_id
    ]
    for record in sorted(found, key=lambda one: one.session_id, reverse=True):
        kept = record.detail[BATCH_PLAYLIST_KEY]
        playlist_id = str(kept.get("id") or "")
        row = _live_child(db, playlist_id, root_id) if playlist_id else None
        if row is not None:
            return playlist_id, str(getattr(row, "Name", "") or kept.get("name") or "")
    return None


def leftover_set_inbox(
    cfg: config.Config,
    db: Any,
    job_id: str,
    root_id: str,
    set_name: str,
    *,
    keep_id: str = "",
) -> tuple[str, ...]:
    """INBOX playlist names that look like earlier parts of this set from before U135.

    A numbered twin of the set's name (``Name 2``) under the root, or a batch
    playlist an earlier ``--set`` landing of this job wrote before the record
    carried the job key. Shown to the author, never joined automatically.
    """
    named: list[str] = []
    prefix = set_name + " "
    for held in inbox_held(db, root_id):
        if held == set_name:
            continue
        if held.startswith(prefix) and held[len(prefix) :].isdigit():
            named.append(held)
    records, _unreadable = session.scan_log(cfg)
    for record in records:
        if not _committed(record):
            continue
        kept_set = record.detail.get(set_playlist.RECORD_KEY)
        batch = record.detail.get(BATCH_PLAYLIST_KEY)
        if not isinstance(kept_set, Mapping) or kept_set.get("job") != job_id:
            continue
        if not isinstance(batch, Mapping) or batch.get(INBOX_JOB_KEY):
            continue
        playlist_id = str(batch.get("id") or "")
        name = str(batch.get("name") or "")
        if not name or name == set_name or playlist_id == keep_id:
            continue
        if playlist_id:
            row = _live_child(db, playlist_id, root_id)
            if row is None:
                continue
            name = str(getattr(row, "Name", "") or name)
        if name and name not in named:
            named.append(name)
    return tuple(named)


def analyze_playlist(db: Any, root_id: str) -> Any | None:
    """The live, ordinary :data:`ANALYZE` playlist directly under the root, or None (U166).

    THE ONE FIND, for the landing that fills it and the clear that empties it.
    A removed node, a folder or a smart playlist of the name is not it; of two
    live ones the first the table lists is taken.
    """
    for row in list(db.get_playlist(Name=ANALYZE)):
        if str(getattr(row, "ParentID", "") or "") != str(root_id):
            continue
        if rb_writer.node_removed(row) or not rb_writer.is_plain_playlist(row):
            continue
        return row
    return None


def inbox_held(db: Any, root_id: str) -> tuple[str, ...]:
    """Every name a live node anywhere under the intake root carries (U113).

    What account playlists are named against: every descendant, so a batch
    rotated into ``Archive`` still holds its name. A removed node holds none, since
    an account playlist is created and never found by name.
    """
    return tuple(str(getattr(row, "Name", "") or "") for row in inbox_nodes(db, root_id))


def inbox_nodes(db: Any, root_id: str) -> tuple[Any, ...]:
    """Every live node anywhere under the intake root, folders included, in walk order.

    THE ONE WALK of what INBOX holds, for :func:`inbox_held` and the refill
    (U134), from one read of the table.
    """
    children: dict[str, list[Any]] = {}
    for row in list(db.get_playlist()):
        if not rb_writer.node_removed(row):
            children.setdefault(str(getattr(row, "ParentID", "") or ""), []).append(row)
    found: list[Any] = []
    pending = [str(root_id)]
    while pending:
        for row in children.get(pending.pop(), ()):
            found.append(row)
            pending.append(str(row.ID))
    return tuple(found)


def _holding(match: trees.RowMatch) -> str | None:
    """The active row a match names, the first of several when two claim it."""
    if match.content_id:
        return str(match.content_id)
    if match.content_ids:
        return str(match.content_ids[0])
    return None


def candidate_rows(db: Any, names: Iterable[str]) -> list[trees.ContentRow]:
    """The active rows whose stored path ends in one of ``names``, as the matcher reads them.

    A CANDIDATE SET, NOT THE ANSWER: found by the file name, the one part of a
    path the base drive and the mounted spelling share, then put through the
    plan's resolver, so a handful of rows is read instead of the collection.

    ASKED UNDER BOTH SPELLINGS OF AN ACCENT (U1206): a landing stores the path
    composed, and the file's name on disk may be decomposed, which the
    resolver reads as one name and the database's own comparison does not.
    """
    from pyrekordbox.db6 import tables

    # IN A FIXED ORDER, so a caller that takes the first of two rows takes one row every run.
    spelled = dict.fromkeys(
        form for name in names
        for form in (name, unicodedata.normalize("NFC", name), unicodedata.normalize("NFD", name))
    )
    found: dict[str, trees.ContentRow] = {}
    for name in spelled:
        query = db.session.query(tables.DjmdContent).filter(
            tables.DjmdContent.FolderPath.like(f"%{name}")
        )
        for row in query.all():
            # ONCE EACH: a row two names end in would read as two rows on one path.
            found[str(row.ID)] = trees.ContentRow(
                content_id=str(row.ID), recorded=str(getattr(row, "FolderPath", "") or ""),
                deleted=trees.soft_delete_marker(row),
            )
    return list(found.values())


def _matches(db: Any, cfg: config.Config, paths: Sequence[Path]) -> list[trees.RowMatch]:
    """Each of ``paths`` matched against its candidate rows, by the one rule for a path."""
    prefix_map = [locations.PrefixRule(a, b) for a, b in cfg.resolved_prefix_map()]
    return trees.match_active_rows(
        list(paths),
        candidate_rows(db, (path.name for path in paths)),
        root=cfg.library.root,
        prefix_map=prefix_map,
    )


def content_ids_for(db: Any, cfg: config.Config, paths: Sequence[Path]) -> dict[str, str]:
    """The active row holding each of ``paths``, by path, paths no row holds left out.

    Two active rows on one path answer the first, which the matcher surfaces
    for the person to tidy.
    """
    found = {str(path): _holding(match) for path, match in zip(paths, _matches(db, cfg, paths))}
    return {path: held for path, held in found.items() if held is not None}


def single_rows_for(db: Any, cfg: config.Config, paths: Sequence[Path]) -> dict[str, str]:
    """The one active row holding each of ``paths``, by path, a path two rows claim left out.

    :func:`content_ids_for` WITHOUT ITS FALLBACK, for a reader that must not
    guess: an owned playlist member (U128) or heart (U146) never takes
    whichever duplicate came first.
    """
    return {
        str(path): str(match.content_id)
        for path, match in zip(paths, _matches(db, cfg, paths))
        if match.outcome is trees.MatchOutcome.MATCHED and match.content_id
    }


def every_row_on(db: Any, cfg: config.Config, paths: Sequence[Path]) -> tuple[str, ...]:
    """Every active row holding any of ``paths``, each once, in the paths' order (U1206).

    Two rows claiming one path are both answered, for a reader that chooses
    between them nowhere: a twin names such a track and holds neither (U149).
    """
    found: dict[str, None] = {}
    for match in _matches(db, cfg, paths):
        for held in match.content_ids or ((match.content_id,) if match.content_id else ()):
            found.setdefault(str(held), None)
    return tuple(found)


def dyn_marked(db: Any) -> frozenset[str]:
    """Every content row carrying a live My Tag value named :data:`DYN_VALUE`.

    THE ONE READER OF THE MARK, for ``crate analyze check`` and the landing's
    read back, so the two agree on what is marked.
    """

    def removed(row: Any, what: str, key: str) -> bool:
        return rb_writer.soft_deleted(
            row,
            message=(
                f"the My Tag {what} {getattr(row, 'ID', '?')!r} cannot say whether rekordbox "
                f"removed it, so which rows are marked {DYN_VALUE} was not read"
            ),
            origin=_ORIGIN,
            detail={key: str(getattr(row, "ID", ""))},
        )

    return frozenset(
        str(song.ContentID)
        for tag in db.get_my_tag(Name=DYN_VALUE)
        if not removed(tag, "row", "my_tag_id")
        for song in db.get_my_tag_songs(MyTagID=str(tag.ID))
        if not removed(song, "membership", "song_my_tag_id")
    )


def live_inbox_named(db: Any, name: str, root_id: str) -> bool:
    """Whether a live (not removed) playlist of ``name`` sits under the intake root."""
    for row in list(db.get_playlist(Name=name)):
        if rb_writer.is_folder(row) or rb_writer.node_removed(row):
            continue
        if str(getattr(row, "ParentID", "") or "") == str(root_id):
            return True
    return False


def recorded_batch_playlist(
    cfg: config.Config, db: Any, batch: str, root_id: str
) -> tuple[str, str] | None:
    """The INBOX playlist an earlier native landing of the batch ``batch`` made, its id and live name.

    THE RECORD TIES THE FOLDER TO ITS PLAYLIST BY IDENTIFIER (U1162), since the
    two are named differently and ``playlist redate`` renames the playlist: the
    newest committed landing filed under ``batch`` whose batch playlist is live
    directly under the root, read under the name it carries now. A set's batch
    playlist is the set's own (U135). Every record is read, REFUSING an
    unreadable one, which may be the batch's.
    """
    from cratekit.intake import batch_name  # noqa: PLC0415 - batch_name imports the landing

    found = [
        record
        for record in batch_name.records(cfg)
        if record.workflow == WORKFLOW
        and _committed(record)
        and isinstance(record.detail.get(FILED_BATCH_KEY), Mapping)
        and record.detail[FILED_BATCH_KEY].get("batch") == batch
        and isinstance(record.detail.get(BATCH_PLAYLIST_KEY), Mapping)
        and record.detail[BATCH_PLAYLIST_KEY].get("id")
        and not record.detail[BATCH_PLAYLIST_KEY].get(INBOX_JOB_KEY)
    ]
    for record in sorted(found, key=lambda one: one.session_id, reverse=True):
        kept = record.detail[BATCH_PLAYLIST_KEY]
        playlist_id = str(kept["id"])
        row = _live_child(db, playlist_id, root_id)
        if row is not None:
            return playlist_id, str(getattr(row, "Name", "") or kept.get("name") or "")
    return None


def batch_inbox_name(
    cfg: config.Config, db: Any, batch: str, root_id: str, *, base: str
) -> tuple[str, str, bool]:
    """The INBOX playlist a batch lands in: its name, its recorded id, and whether it was chosen free (U1162).

    In order: the playlist a landing of this batch recorded, added to by id
    under its live name; a live playlist named ``batch`` directly under the
    root, added to by name as before, a batch made before U1162 landed into
    again; else ``base``, the month at the end form :func:`batch_name.inbox_base`
    read off a date first name, numbered past every name live anywhere under
    the root, Archive included, so it is a new playlist no other batch shares;
    else ``batch`` itself, a person's own name.
    """
    from cratekit.intake import batch_name  # noqa: PLC0415 - batch_name imports the landing

    recorded = recorded_batch_playlist(cfg, db, batch, root_id)
    if recorded is not None:
        return recorded[1], recorded[0], False
    if not base or live_inbox_named(db, batch, root_id):
        return batch, "", False
    return batch_name.free_inbox(base, inbox_held(db, root_id)), "", True


def landed_passes(cfg: config.Config) -> tuple[str, ...]:
    """Every pass name a closed native landing committed, in name order (U174).

    The native counterpart of the intake files ``crate organize`` reads
    (R-915), by the rule :func:`landings_of_pass` proves. Every pass's name,
    a label's or a set's too: which a sync pass owns is the mark's to decide.
    Read through :func:`cratekit.core.session.records`, so a log this account
    cannot list refuses rather than reading as no landing (R-1255).
    """
    records = session.records(cfg)
    return tuple(
        sorted(
            {
                str(record.detail.get(PASS_KEY))
                for record in records
                if record.workflow == WORKFLOW
                and record.state is session.SessionState.CLOSED
                and str(session.SourceState.COMMITTED) in record.sources.values()
                and record.detail.get(PASS_KEY)
            }
        )
    )


def landings_of_pass(cfg: config.Config, name: str) -> tuple[str, ...]:
    """The session ids of every closed native landing that committed ``name``.

    THE PROOF ``sync mark --pass`` WAITS FOR (R-777): a landing refused after
    its moves records no pass, so its files cannot mark a playlist by being on
    disk. A log this account cannot list refuses (R-1255): read as no landing,
    ``sync mark --pass`` would send a person to
    land the pass again.
    """
    records = session.records(cfg)
    return tuple(
        sorted(
            record.session_id
            for record in records
            if record.workflow == WORKFLOW
            and record.state is session.SessionState.CLOSED
            and str(session.SourceState.COMMITTED) in record.sources.values()
            and record.detail.get(PASS_KEY) == name
        )
    )
