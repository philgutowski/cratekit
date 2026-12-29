"""U201: an account edit to a mirrored genre playlist changes the library. D1 applies."""

from __future__ import annotations

import dataclasses
import json
import os
import shutil
import sqlite3
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from cratekit.core import active_taxonomy, config, rb_writer, tags, taxonomy, tree_registry
from cratekit.core.cause import CratekitError, refuse
from cratekit.modules.outbound import ledger, mirror
from cratekit.modules.outbound import mirror_edits as edits
from cratekit.organize import account_mirror, mirror_edits, rekordbox
from cratekit.organize.steps import LISTED, NOTHING, PLANNED, REFUSED, Area
from cratekit.write import routing_cli
from tests import outbound_fakes
from tests._beside_a_rehearsal import assert_said_to_have_moved, watched
from tests._containers import synth_container
from tests.test_active_taxonomy import write_active
from tests.test_label_workers import installed as installed  # noqa: PLC0414
from tests.test_rb_writer_db import _build_disposable_database
from tests.test_routing_workers import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_routing_workers import _release_process_locks as _release_process_locks
from tests.test_routing_workers import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_routing_workers import configured as configured  # noqa: PLC0414
from tests.test_routing_workers import library as library  # noqa: PLC0414

ROOT = "BY GENRE + ENERGY"
BANDS = ("Low", "Med", "High", "Unsorted", "with vox")
GENRES = {"Deep House": "100", "Tech House": "101"}
#: Two library tracks, each its collection row, its file and where it starts.
TRACKS = {"1": ("Deep House", "Low", 2), "2": ("Deep House", "Med", 5)}


#: Each class's disposable library, built once per process and copied after (U309).
_BUILT: dict[str, tuple[bytes, dict[str, bytes], str, dict]] = {}
_SILENCE: list[bytes] = []


def silence(scratch: Path) -> Path:
    """One second of silence, synthesized once per process and copied after."""
    if not _SILENCE:
        _SILENCE.append(synth_container(scratch, ".flac").read_bytes())
    path = scratch / "probe.flac"
    path.write_bytes(_SILENCE[0])
    return path


def without_fsync(monkeypatch) -> None:
    """Nothing here asks whether a write reached the disk, so no write waits for it to (U309)."""
    monkeypatch.setattr(os, "fsync", lambda _fd: None)


def tree(tree_id: str, root_id: str) -> tree_registry.TreeRecord:
    """A tree cut over to the database on 2026-08-01, rooted at ``root_id``."""
    return tree_registry.TreeRecord(
        tree_id=tree_id, mode=tree_registry.Mode.DATABASE, cutover_on=date(2026, 8, 1),
        root_id=root_id, source=tree_registry.DerivationSource.TAXONOMY,
    )


def _query(db: Path, sql: str, *args) -> list:
    conn = sqlite3.connect(db)
    try:
        found = conn.execute(sql, args).fetchall()
        conn.commit()
    finally:
        conn.close()
    return found


class Machine:
    """The disposable library and the faked account, and one organize run at a time."""

    def __init__(self, cfg: config.Config, scratch: Path) -> None:
        self.cfg = cfg
        self.account = outbound_fakes.StrictAccount(catalog={"1": "r1", "2": "r2"})
        self.runs = 0
        write_active(cfg, taxonomy.shipped_template_text(taxonomy.DEFAULT_TEMPLATE_NAME))
        self.db = Path(cfg.library.db_path)
        root, music = str(cfg.library.root), Path(cfg.library.root) / "Music"
        self.files = {cid: music / f"Track {cid}.flac" for cid in TRACKS}
        key = f"{type(self).__module__}.{type(self).__qualname__}"
        if key in _BUILT:
            data, files, was, names = _BUILT[key]
            self.db.write_bytes(data)
            for name, body in files.items():
                (music / name).write_bytes(body)
            _query(self.db, "UPDATE djmdContent SET FolderPath = replace(FolderPath, ?, ?)", was, root)
        else:
            names = self.build(scratch)
            if not any(Path(f"{self.db}{end}").exists() for end in ("-wal", "-shm", "-journal")):
                files = {one.name: one.read_bytes() for one in music.iterdir()}
                _BUILT[key] = (self.db.read_bytes(), files, root, names)
        vars(self).update(names)
        self.register()

    def build(self, scratch: Path) -> dict:
        """The library on disk; answers the ids the test reads, kept with the copy."""
        _build_disposable_database(self.db)
        for name, genre_id in GENRES.items():
            _query(
                self.db, "INSERT INTO djmdGenre (ID, Name, rb_local_deleted, created_at, updated_at) "
                "VALUES (?, ?, 0, '2026-01-01', '2026-01-01')", genre_id, name,
            )
        for content_id, (genre, _band, energy) in TRACKS.items():
            path = self.files[content_id]
            shutil.copyfile(silence(scratch), path)
            fields = {"title": f"Track {content_id}", "artist": "Probe", "genre": genre, "energylevel": energy}
            assert tags.write_tags(path, fields)
            _query(
                self.db,
                f"UPDATE djmdContent SET FolderPath = ?, GenreID = ?, {rb_writer.ISRC_COLUMN} = ? WHERE ID = ?",
                str(path), GENRES[genre], f"ISRC0000000{content_id}", content_id,
            )
        handle = rb_writer.open_db(self.db, unlock=False, cfg=self.cfg)
        try:
            root = rb_writer.ensure_folder(handle, ROOT)
            playlists: dict[tuple[str, str], str] = {}
            for genre in GENRES:
                folder = rb_writer.ensure_folder(handle, genre, root)
                for band in BANDS:
                    playlists[(genre, band)] = str(rb_writer.ensure_playlist(handle, band, folder).ID)
            for content_id, (genre, band, _energy) in TRACKS.items():
                rb_writer.add_memberships(handle, handle.get_playlist(ID=playlists[(genre, band)]), [content_id])
            handle.session.commit()
            return {"playlists": playlists, "root_id": str(root.ID)}
        finally:
            rb_writer.close_db(handle)

    def register(self) -> None:
        """The state a library's trees are read by, written for every test."""
        tree_registry.write(self.cfg, tree_registry.Registry((tree(taxonomy.default_taxonomy().tree.id, self.root_id),)))

    def shared(self) -> account_mirror.Shared:
        self.runs += 1
        run = account_mirror.Run(run_id=f"run-{self.runs}", record=True)
        return account_mirror.Shared(self.cfg, lambda: self.account, run)

    def plan(self) -> tuple[Area, object, account_mirror.Shared]:
        shared = self.shared()
        declared = active_taxonomy.load(self.cfg)
        registry = tree_registry.read(self.cfg)
        step = mirror_edits.add_step(self.cfg, declared, registry, shared)
        area = Area(name="account")
        account_mirror.add_steps(self.cfg, area, shared.account, shared._run, shared=shared)
        return area, step, shared

    def run(self) -> tuple[Area, object]:
        """Plan both, then write the rekordbox step first and the mirror after, as organize does."""
        area, step, _shared = self.plan()
        if step.apply is not None:
            step.applied = step.apply()
        for one in area.steps:
            if one.apply is not None:
                one.applied = one.apply()
        return area, step

    def plans_nothing(self) -> None:
        """The next run plans nothing on either side and decides nothing."""
        area, step, shared = self.plan()
        assert step.state == NOTHING
        assert {one.state for one in area.steps} <= {NOTHING, LISTED}
        assert shared.reading().decided.decisions == ()

    def remote(self, title: str) -> str:
        (found,) = [pid for pid, name in self.account.titles.items() if name == title]
        return found

    def held(self, title: str) -> list[str]:
        return list(self.account.playlists[self.remote(title)])

    def take_off(self, title: str, track: str) -> None:
        self.account.playlists[self.remote(title)].remove(track)

    def put_in(self, title: str, track: str, *, at: str = "") -> None:
        self.account.playlists[self.remote(title)].append(track)
        if at:
            self.account.added_at[(self.remote(title), track)] = at

    def move_on_account(self, at: str = "") -> None:
        """Track 1 moved on the account from Deep House Low into Tech House Med, at ``at`` if given."""
        self.take_off("Deep House Low", "r1")
        self.put_in("Tech House Med", "r1", at=at)

    def sql(self, statement: str, *args) -> list:
        return _query(self.db, statement, *args)

    def places(self, content_id: str) -> set[tuple[str, str]]:
        found = _query(
            self.db,
            "SELECT PlaylistID FROM djmdSongPlaylist WHERE ContentID = ? AND COALESCE(rb_local_deleted, 0) = 0",
            content_id,
        )
        by_id = {pid: names for names, pid in self.playlists.items()}
        return {by_id[str(one[0])] for one in found if str(one[0]) in by_id}

    def genre_row(self, content_id: str) -> str:
        ((found,),) = _query(self.db, "SELECT GenreID FROM djmdContent WHERE ID = ?", content_id)
        return str(found)

    def move_in_rekordbox(self, content_id: str, to: tuple[str, str], at: str) -> None:
        """A person's move in rekordbox: out of every band, into one, at a time."""
        _query(self.db, "UPDATE djmdSongPlaylist SET rb_local_deleted = 1 WHERE ContentID = ?", content_id)
        _query(
            self.db,
            "INSERT INTO djmdSongPlaylist (ID, PlaylistID, ContentID, TrackNo, "
            "rb_local_deleted, created_at, updated_at) VALUES (?, ?, ?, 1, 0, ?, ?)",
            f"moved-{content_id}",
            self.playlists[to],
            content_id,
            at,
            at,
        )

    def forget_snapshots(self) -> None:
        path = config.state_path("outbound_writes", self.cfg)
        document = json.loads(path.read_text(encoding="utf-8"))
        for record in document["mirrors"].values():
            for entry in record["playlists"].values():
                entry.pop("agreed", None)
        path.write_text(json.dumps(document), encoding="utf-8")


@pytest.fixture(autouse=True)
def _field_policies():
    """The genre operation the write registers is the process's, so it is undone after each test."""
    yield
    rb_writer.reset_field_policies()


@pytest.fixture
def machine(acknowledged, tmp_path, monkeypatch) -> Machine:
    without_fsync(monkeypatch)
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    built = Machine(acknowledged, scratch)
    built.run()
    return built


def _writes(account) -> tuple:
    return (list(account.created), list(account.chunks), list(account.taken))


def refused(step) -> str:
    """The reason the step's apply refuses with."""
    with pytest.raises(CratekitError) as caught:
        step.apply()
    return caught.value.cause.reason


def latched(monkeypatch) -> list[str]:
    """Every tree's latch refuses; answers the trees it was asked for."""
    from cratekit.core import convergence
    from cratekit.core.cause import refuse
    asked: list[str] = []
    def refusing(_cfg, _db, tree_id, _registry, **_kwargs):
        asked.append(tree_id)
        raise refuse("tree-unconverged", "the tree is latched", origin=("test",))
    monkeypatch.setattr(convergence, "assert_tree_writable", refusing)
    return asked


def test_the_first_run_mirrors_one_way_and_records_every_playlists_snapshot(machine):
    assert machine.held("Deep House Low") == ["r1"]
    assert machine.held("Deep House Med") == ["r2"]
    recorded = ledger.mirror_folders(machine.cfg)
    agreed = {title: entry.agreed for folder in recorded.values() for title, entry in folder.playlists.items()}
    assert agreed["Deep House Low"] == {"r1"}
    assert agreed["Tech House Med"] == frozenset()
    assert all(value is not None for value in agreed.values())


def test_a_second_run_with_nothing_changed_plans_nothing_on_either_side(machine):
    machine.plans_nothing()


def test_an_edit_on_a_playlist_never_agreed_is_put_back_and_nothing_in_the_library_changes(machine):
    machine.forget_snapshots()
    machine.move_on_account()
    area, step = machine.run()
    assert step.state == NOTHING
    assert machine.places("1") == {("Deep House", "Low")}
    assert machine.held("Deep House Low") == ["r1"]
    assert machine.held("Tech House Med") == []
    assert tags.read_genre_from_file(machine.files["1"]) == "Deep House"


def test_a_track_moved_on_the_account_is_retagged_refiled_and_the_next_run_plans_nothing(machine):
    machine.move_on_account()
    before = _writes(machine.account)
    area, step = machine.run()
    assert step.state == PLANNED
    (change,) = [one for one in step.items if one.get("edit")]
    assert change["genre"] == ["Deep House", "Tech House"]
    assert change["energy"] == [2, 4]
    assert change["leaves"] == ["Deep House / Low"]
    assert change["joins"] == ["Tech House / Med"]
    # THE FILE, THE ROW AND THE TREE, read back from each.
    assert tags.read_genre_from_file(machine.files["1"]) == "Tech House"
    assert tags.read_energy_from_file(machine.files["1"]) == 4
    assert machine.genre_row("1") == GENRES["Tech House"]
    assert machine.places("1") == {("Tech House", "Med")}
    # THE ACCOUNT KEPT THE EDIT: nothing written back over it.
    assert machine.held("Tech House Med") == ["r1"]
    assert machine.held("Deep House Low") == []
    assert _writes(machine.account) == before
    machine.plans_nothing()


def test_a_move_in_rekordbox_after_an_edit_was_taken_is_rekordboxs(machine):
    machine.move_on_account()
    machine.run()
    machine.move_in_rekordbox("1", ("Deep House", "Low"), "2026-11-05 10:00:00.000 +00:00")
    _area, step = machine.run()
    assert step.state == NOTHING
    assert machine.places("1") == {("Deep House", "Low")}
    assert machine.held("Deep House Low") == ["r1"]
    assert machine.held("Tech House Med") == []


def test_a_move_within_a_genre_keeps_the_genre_and_moves_the_energy_to_the_nearest(machine):
    machine.take_off("Deep House Low", "r1")
    machine.put_in("Deep House High", "r1")
    _area, step = machine.run()
    (change,) = [one for one in step.items if one.get("edit")]
    assert change["genre"] == ["Deep House", "Deep House"]
    assert change["energy"] == [2, 7]
    assert machine.places("1") == {("Deep House", "High")}
    assert machine.genre_row("1") == GENRES["Deep House"]


def test_a_band_moved_on_the_account_is_the_one_a_phone_is_dealt_as_now(machine):
    from cratekit.swipe import deal_cli
    machine.take_off("Deep House Low", "r1")
    machine.put_in("Deep House High", "r1")
    machine.run()
    items, _left = deal_cli.deal_items(machine.cfg, "phone-a", count=9, playlist=None, seed=1)
    (dealt,) = [one for one in items if one["content_id"] == "1"]
    assert (dealt["energy_band"], dealt["hand_energy"]) == ("high", None)
    assert tags.read_tag(machine.files["1"], "energyhand") is None, "nothing says a person chose it"


def test_a_move_to_unsorted_clears_the_energy(machine):
    machine.take_off("Deep House Med", "r2")
    machine.put_in("Deep House Unsorted", "r2")
    machine.run()
    assert tags.read_energy_from_file(machine.files["2"]) is None
    assert tags.read_genre_from_file(machine.files["2"]) == "Deep House"
    assert machine.places("2") == {("Deep House", "Unsorted")}


def test_a_track_removed_on_the_account_and_added_nowhere_is_unfiled_and_listed(machine):
    machine.take_off("Deep House Low", "r1")
    _area, step = machine.run()
    (change,) = [one for one in step.items if one.get("edit")]
    assert change["edit"] == edits.UNFILE and change["genre"] == ["Deep House", None]
    assert tags.read_genre_from_file(machine.files["1"]) is None
    assert tags.read_energy_from_file(machine.files["1"]) is None
    assert machine.places("1") == set()
    unplaced, totals = routing_cli.unplaced_items(machine.cfg)
    assert totals["compared"] is True
    assert "1" in {one.get("content_id") or one.get("id") for one in unplaced}
    # IT STAYS IN THE COLLECTION.
    assert machine.sql("SELECT rb_local_deleted FROM djmdContent WHERE ID = '1'") == [(0,)]
    machine.plans_nothing()


def test_an_unfile_clears_the_genres_hand_mark_and_a_move_keeps_it(machine):
    """U1025: a mark never outlives the genre it marked, so a genre a later
    pass fills in is not read as one a person set; a move is a person's own act."""
    assert tags.write_tags(machine.files["1"], {"genrehand": "2026-11-30"})
    assert tags.write_tags(machine.files["2"], {"genrehand": "2026-11-30"})
    machine.take_off("Deep House Low", "r1")
    machine.take_off("Deep House Med", "r2")
    machine.put_in("Deep House Unsorted", "r2")
    machine.run()
    assert tags.read_genre_from_file(machine.files["1"]) is None
    assert tags.read_tag(machine.files["1"], "genrehand") is None
    assert tags.read_genre_from_file(machine.files["2"]) == "Deep House"
    assert tags.read_tag(machine.files["2"], "genrehand") == "2026-11-30"


def test_the_gate_names_every_membership_the_step_takes_away(machine):
    machine.take_off("Deep House Low", "r1")
    _area, step, _shared = machine.plan()
    lines = mirror_edits.deletes(step.items)
    assert lines == ["a track leaves Deep House / Low, and its genre and energy tags are cleared with any hand mark"]


def test_a_short_listing_changes_nothing_in_the_library_and_undoes_nothing(machine):
    machine.move_on_account()
    machine.account.hidden[machine.remote("Deep House Low")] = ("r9",)
    machine.account.playlists[machine.remote("Deep House Low")].append("r9")
    area, step = machine.run()
    assert step.state == NOTHING
    assert machine.places("1") == {("Deep House", "Low")}
    assert "r1" not in machine.held("Deep House Low")
    assert machine.held("Tech House Med") == ["r1"]


def test_a_track_the_library_lacks_added_on_the_account_is_held_there(machine):
    machine.put_in("Tech House Med", "r9")
    _area, step = machine.run()
    assert step.state == NOTHING
    (named,) = step.items
    assert named["outcome"] == edits.HELD and named["acquire"] is True
    assert "queued for download" in named["why"]
    assert machine.held("Tech House Med") == ["r9"]


def test_two_moves_follow_the_later_rekordbox_move(machine):
    machine.move_on_account(at="2026-11-04T09:00:00+00:00")
    machine.move_in_rekordbox("1", ("Deep House", "High"), "2026-11-04 10:00:00.000 +00:00")
    _area, step = machine.run()
    assert step.state == NOTHING
    assert machine.places("1") == {("Deep House", "High")}
    assert tags.read_genre_from_file(machine.files["1"]) == "Deep House"
    assert machine.held("Deep House High") == ["r1"]
    assert machine.held("Tech House Med") == []


def test_two_moves_follow_the_later_account_move(machine):
    machine.move_on_account(at="2026-11-04T11:00:00+00:00")
    machine.move_in_rekordbox("1", ("Deep House", "High"), "2026-11-04 10:00:00.000 +00:00")
    _area, step = machine.run()
    assert step.state == PLANNED
    assert machine.places("1") == {("Tech House", "Med")}
    assert machine.held("Tech House Med") == ["r1"]
    machine.plans_nothing()


def test_two_moves_with_the_account_time_unknown_keep_rekordboxs(machine):
    machine.move_on_account()
    machine.move_in_rekordbox("1", ("Deep House", "High"), "2026-11-04 10:00:00.000 +00:00")
    _area, step = machine.run()
    assert step.state == NOTHING
    (named,) = step.items
    assert named["outcome"] == edits.REKORDBOX and "unknown" in named["why"]
    assert machine.places("1") == {("Deep House", "High")}


def test_a_library_moved_since_the_plan_writes_nothing(machine):
    machine.move_on_account()
    _area, step, _shared = machine.plan()
    machine.sql(
        "INSERT INTO djmdSongPlaylist (ID, PlaylistID, ContentID, TrackNo, rb_local_deleted, "
        "created_at, updated_at) VALUES ('late', ?, '1', 2, 0, '2026-11-04', '2026-11-04')",
        machine.playlists[("Tech House", "High")],
    )
    assert refused(step) == "decision-stale"
    assert tags.read_genre_from_file(machine.files["1"]) == "Deep House"


def test_without_the_backup_acknowledgment_the_rekordbox_area_is_not_planned(machine, monkeypatch):
    from cratekit.core.cause import refuse
    monkeypatch.setattr(
        rekordbox, "acknowledgment",
        lambda _cfg: refuse("backup-acknowledgment-missing", "no backup", origin=("test",)),
    )
    machine.take_off("Deep House Low", "r1")
    area = rekordbox.plan_area(
        machine.cfg, None, gate="organize.rekordbox.approve", today=date(2026, 11, 4), labels=(),
        report=False, only=frozenset({rekordbox.MIRROR_EDITS}), shared=machine.shared(),
    )
    assert area.cause is not None and area.steps == []
    assert tags.read_genre_from_file(machine.files["1"]) == "Deep House"


def test_the_step_is_a_kind_the_rekordbox_area_names_and_listed_with_no_reading(acknowledged):
    assert rekordbox.MIRROR_EDITS in rekordbox.STEPS
    area = rekordbox.plan_area(
        acknowledged, None, gate="organize.rekordbox.approve", today=date(2026, 11, 4), labels=(),
        report=False, only=frozenset({rekordbox.MIRROR_EDITS}),
    )
    (step,) = area.steps
    assert (step.key, step.state) == (mirror_edits.KIND, LISTED)


def test_an_account_that_cannot_be_read_refuses_the_step_alone(machine):
    from cratekit.core.cause import refuse
    def unreachable():
        raise refuse("credential-missing", "no account", origin=("test",))
    shared = account_mirror.Shared(machine.cfg, unreachable, None)
    step = mirror_edits.add_step(machine.cfg, active_taxonomy.load(machine.cfg), tree_registry.read(machine.cfg), shared)
    assert step.state == REFUSED and step.cause.reason == "credential-missing"


def test_a_reading_whose_edits_went_unread_lists_the_step_and_says_why(machine, monkeypatch):
    """U309. A reading that could not read the account's edits lists the step, never plans it."""
    from cratekit.core.cause import refuse
    declared, registry = active_taxonomy.load(machine.cfg), tree_registry.read(machine.cfg)
    loads = []
    def unreadable_for_the_edits(cfg):
        # The library's read loads it first; the edits' read is the second load.
        loads.append(cfg)
        if len(loads) > 1:
            raise refuse("config-unusable", "not json", origin=("test",))
        return declared
    monkeypatch.setattr(active_taxonomy, "load", unreadable_for_the_edits)
    step = mirror_edits.add_step(machine.cfg, declared, registry, machine.shared())
    assert step.state == LISTED and "edits made on the account were not read" in step.detail


def test_of_two_membership_times_for_one_track_the_newest_is_kept():
    """U309. Of two times one track was put in a playlist, the newer is the one held."""
    newest: dict[str, str] = {}
    for said in ("2026-11-01T10:00:00+00:00", "2026-11-04T10:00:00+00:00"):
        account_mirror.keep_newest(newest, "r1", said)
    assert newest == {"r1": "2026-11-04T10:00:00+00:00"}


@pytest.mark.parametrize(
    "folder, playlist, genre, energy, expected",
    [
        ("Tech House", "Med", "Deep House", 2, ("Tech House", 4)),
        ("Deep House", "Med", "Deep House", 5, ("Deep House", 5)),
        ("Deep House", "High", "Deep House", None, ("Deep House", 7)),
        ("Deep House", "Unsorted", "Deep House", 5, ("Deep House", None)),
        ("Tech House", None, "Deep House", 5, ("Tech House", 5)),
        ("No Such Genre", "Low", "Deep House", 5, None),
        ("Minimal / Deep Tech", "Low Energy", "Deep House", 9, ("Minimal / Deep Tech", 3)),
    ],
)
def test_the_tags_are_the_nearest_pair_routing_files_into_the_place(folder, playlist, genre, energy, expected):
    declared = taxonomy.default_taxonomy()
    assert mirror_edits.target_tags(declared, folder, playlist, genre, energy) == expected


def test_a_genre_folder_places_only_what_routing_files_into():
    declared = taxonomy.default_taxonomy()
    sources = tuple(mirror.Source(name=f"Deep House {one}") for one in ("Low", "Unsorted", "with vox", "Favorites", "Candy"))
    folder = mirror.Folder(name="Deep House", playlists=sources, edits=edits.GENRE)
    found = mirror_edits.places(declared, [folder, mirror.Folder(name="Not A Genre", edits=edits.GENRE)])
    assert {title: place.primary for title, place in found.items()} == {
        "Deep House Low": True, "Deep House Unsorted": True, "Deep House with vox": False,
    }


def test_a_folder_that_is_not_a_genre_folder_is_mirrored_one_way(installed, monkeypatch):
    account = outbound_fakes.StrictAccount(catalog={"c1": "r1"})
    favorites = mirror.Folder(
        name="Favorites",
        playlists=(mirror.Source(name="All Favorites", rows=(mirror.Row(content_id="c1", isrc="ISRC00001"),)),),
    )
    monkeypatch.setattr(account_mirror, "read_library", lambda _cfg, **_: account_mirror.Library(folders=(favorites,)))
    def run() -> None:
        area = Area(name="account")
        account_mirror.add_steps(installed, area, lambda: account, account_mirror.Run(run_id="r", record=True))
        for one in area.steps:
            if one.apply is not None:
                one.apply()
    run()
    (pid,) = [one for one, name in account.titles.items() if name == "All Favorites"]
    assert ledger.mirror_folders(installed)["Favorites"].playlists["All Favorites"].agreed == {"r1"}
    account.playlists[pid].remove("r1")
    run()
    assert account.playlists[pid] == ["r1"]


def _dated_adapter(cfg, members, *, hidden=0, declared=True, times=None):
    """The real adapter over the prune suite's stand in client, holding playlist ``p``."""
    from cratekit.modules.outbound import tidal_account
    from tests import test_prune
    store = test_prune._Store()
    store.members["p"], store.hidden["p"], store.added = list(members), hidden, dict(times or {})
    if not declared:
        store.undeclared.add("p")
    return tidal_account.TidalAccount(test_prune._Client(store), sleep=lambda seconds: None, cfg=cfg)


def test_the_adapter_lists_each_track_with_its_added_time_and_the_declared_count(installed):
    listing = _dated_adapter(
        installed, ["a", "b", "a"], times={"a": "2026-11-04T10:00:00+00:00", "b": "2026-11-04T11:00:00"},
    ).playlist_listing("p")
    assert listing.names == {"a": ("Artist a", "Title a"), "b": ("Artist b", "Title b")}
    # A TIME WITH NO ZONE IS UNKNOWN, never guessed.
    assert listing.added == {"a": "2026-11-04T10:00:00+00:00"}
    assert (listing.listed, listing.declared, listing.short) == (3, 3, False)
    # One the provider counts and does not list is short.
    listing = _dated_adapter(installed, ["a"], hidden=1).playlist_listing("p")
    assert (listing.listed, listing.declared, listing.short) == (1, 2, True)


def test_a_listing_with_no_declared_count_is_short(installed):
    listing = _dated_adapter(installed, ["a"], declared=False).playlist_listing("p")
    assert listing.declared is None and listing.short


def test_the_ledger_keeps_a_snapshot_apart_from_none_and_only_on_its_own_playlist(installed):
    ledger.reserve_mirror_folder(installed, "Deep House", lambda: "f1")
    ledger.reserve_mirror_playlist(installed, "Deep House", "Deep House Low", lambda: "p1")
    ledger.reserve_mirror_playlist(installed, "Deep House", "Deep House Med", lambda: "p2")
    assert ledger.mirror_folders(installed)["Deep House"].playlists["Deep House Low"].agreed is None
    ledger.record_mirror_agreed(
        installed,
        "Deep House",
        {"Deep House Low": ("p1", {"r1", "r2"}, set()), "Deep House Med": ("another", {"r3"}, set())},
    )
    held = ledger.mirror_folders(installed)["Deep House"].playlists
    assert held["Deep House Low"].agreed == {"r1", "r2"}
    assert held["Deep House Med"].agreed is None
    # A HELD TRACK KEEPS THE WORD THE RECORD HOLDS NOW, settled or not.
    ledger.settle_mirror_tracks(installed, [("Deep House", "Deep House Low", "r9", True)])
    ledger.record_mirror_agreed(installed, "Deep House", {"Deep House Low": ("p1", {"r1"}, {"r9", "r2"})})
    assert ledger.mirror_folders(installed)["Deep House"].playlists["Deep House Low"].agreed == {"r1", "r2", "r9"}
    ledger.record_mirror_agreed(installed, "Deep House", {"Deep House Low": ("p1", set(), set())})
    assert ledger.mirror_folders(installed)["Deep House"].playlists["Deep House Low"].agreed == frozenset()


def test_a_short_playlists_snapshot_advances_so_a_rekordbox_move_is_never_read_as_an_edit(machine):
    """Finding 1: Deep House Low lists short, rekordbox moves the track, nobody touches the account."""
    low = machine.remote("Deep House Low")
    machine.account.playlists[low].append("r9")
    machine.account.hidden[low] = ("r9",)
    machine.move_in_rekordbox("1", ("Deep House", "Med"), "2026-11-05 10:00:00.000 +00:00")
    machine.run()
    assert machine.held("Deep House Med") == ["r2", "r1"]
    machine.plans_nothing()
    # AND A REAL EDIT ON A WHOLE PLAYLIST IS CARRIED, not held.
    machine.take_off("Deep House Med", "r1")
    _area, step = machine.run()
    assert step.state == PLANNED
    assert machine.places("1") == set()


def test_a_track_moved_to_its_own_genres_with_vox_is_held_and_nothing_is_written(machine):
    """Finding 3: no genre changed, so no write and no false gate line."""
    machine.take_off("Deep House Low", "r1")
    machine.put_in("Deep House with vox", "r1")
    _area, step = machine.run()
    assert step.state == NOTHING
    (named,) = step.items
    assert named["outcome"] == edits.HELD
    assert machine.places("1") == {("Deep House", "Low")}
    assert machine.held("Deep House with vox") == ["r1"]
    assert machine.held("Deep House Low") == []


def test_a_tree_the_product_latched_refuses_the_write_before_any_file_is_tagged(machine, monkeypatch):
    """Finding 2: the tree's own latch, before a tag, a row or a membership."""
    asked = latched(monkeypatch)
    machine.move_on_account()
    _area, step, _shared = machine.plan()
    assert refused(step) == "tree-unconverged"
    assert asked == [taxonomy.default_taxonomy().tree.id]
    assert tags.read_genre_from_file(machine.files["1"]) == "Deep House"
    assert machine.places("1") == {("Deep House", "Low")}


def test_a_row_whose_genre_disagrees_with_its_file_takes_the_new_genre(machine):
    """The row is asked whatever its file said before (round one, finding 7)."""
    assert tags.write_tags(machine.files["1"], {"genre": "Tech House"})
    machine.move_on_account()
    machine.run()
    assert machine.genre_row("1") == GENRES["Tech House"]


def test_a_track_whose_file_is_gone_is_named_and_nothing_of_it_is_written(machine):
    machine.files["1"].unlink()
    machine.move_on_account()
    _area, step = machine.run()
    assert step.state == NOTHING
    (named,) = step.items
    assert named["outcome"] == "not taken" and "could not be found" in named["why"]
    assert machine.places("1") == {("Deep House", "Low")}
    assert machine.held("Tech House Med") == ["r1"]


def test_a_track_whose_row_left_the_collection_is_named_and_nothing_is_written(machine):
    machine.sql("UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = '1'")
    machine.move_on_account()
    _area, step, _shared = machine.plan()
    assert step.state == NOTHING
    (named,) = step.items
    assert named["outcome"] == "not taken" and "no longer a live row" in named["why"]
    assert tags.read_genre_from_file(machine.files["1"]) == "Deep House"


def test_a_file_that_does_not_take_its_tags_keeps_its_row_and_tree_as_they_were(machine, monkeypatch):
    machine.move_on_account()
    _area, step, _shared = machine.plan()
    monkeypatch.setattr(tags, "write_tags", lambda _path, _fields, **_clear: False)
    done = step.apply()
    assert done["tagged"] == 0 and len(done["untagged"]) == 1
    assert machine.places("1") == {("Deep House", "Low")}
    assert machine.genre_row("1") == GENRES["Deep House"]
    assert step.warnings[0]["code"] == "organize-mirror-edits-untagged"


def test_a_read_back_that_differs_from_the_plan_is_refused():
    change = mirror_edits.Change(
        content_id="1", track="r1", outcome=edits.MOVE, shown="a track", path="x",
        genre_was="Deep House", genre="Tech House", energy_was=2, energy=4,
        leave=(("p-low", "Deep House", "Low"),), join=(("p-med", "Tech House", "Med"),), tree=edits.GENRE,
    )
    held = SimpleNamespace(fetchall=lambda: [("p-low",)])
    db = SimpleNamespace(session=SimpleNamespace(execute=lambda *_args, **_kwargs: held))
    with pytest.raises(CratekitError) as caught:
        mirror_edits.assert_read_back(db, [change])
    assert caught.value.cause.reason == "session-committed-unverified"
    assert caught.value.cause.detail == {"content_id": "1", "stayed": ["p-low"], "absent": ["p-med"]}


def test_a_vocal_calibration_that_cannot_be_read_refuses_the_step_alone(machine, monkeypatch):
    from cratekit.core.cause import refuse
    from cratekit.write import metadata_cli
    def unreadable(_cfg):
        raise refuse("vocal-calibration-unreadable", "not json", origin=("test",))
    monkeypatch.setattr(metadata_cli, "load_vocal_threshold", unreadable)
    machine.move_on_account()
    _area, step, _shared = machine.plan()
    assert step.state == REFUSED and step.cause.reason == "vocal-calibration-unreadable"


def test_a_mirror_made_before_u201_is_agreed_by_its_first_run_and_an_edit_after_it_is_taken(machine):
    """Every playlist equal and never agreed, so nothing is written and the plan records it."""
    machine.forget_snapshots()
    _area, step = machine.run()
    assert step.state == NOTHING
    agreed = ledger.mirror_folders(machine.cfg)["Deep House"].playlists["Deep House Low"].agreed
    assert agreed == {"r1"}
    machine.move_on_account()
    _area, step = machine.run()
    assert step.state == PLANNED
    assert machine.places("1") == {("Tech House", "Med")}


# R-2939: a mirrored playlist served stale is left as it is


def test_the_adapter_says_a_stale_listing_is_stale_and_keeps_nothing_of_it(installed):
    from tests.test_outbound_order import _adapter
    from tests.test_outbound_stale_count import Behind, BehindClient, SwappedClient, _names

    provider = Behind(_names(0, 58))
    provider.served_first = 8
    account = _adapter(installed, provider, client=SwappedClient)
    listing = account.playlist_listing("mine")
    assert (listing.listed, listing.declared, listing.short, listing.stale) == (8, 58, True, True)
    assert provider.reads == 2
    provider.served_first = None
    assert account.playlist_tracks("mine") == tuple(provider.members)
    hidden = Behind(_names(0, 58))
    hidden.hidden = {"t4"}
    listing = _adapter(installed, hidden, client=BehindClient).playlist_listing("mine")
    assert (listing.listed, listing.short, listing.stale) == (57, True, False)
    # TWO MORE FOR A SHORT PAGE AND NONE FOR A WHOLE ONE, spent before organize's
    # estimate reads what its plan spent.
    assert hidden.reads == 3
    whole = Behind(_names(0, 58))
    assert not _adapter(installed, whole, client=BehindClient).playlist_listing("mine").stale
    assert whole.reads == 1


def test_a_mirrored_playlist_served_stale_is_left_and_the_next_run_carries_its_edit(
    machine, monkeypatch
):
    low = machine.remote("Deep House Low")
    machine.move_on_account()
    real, stale = machine.account.playlist_listing, {low}

    def listing(playlist_id, **_doubts):
        read = real(playlist_id)
        if playlist_id not in stale:
            return read
        # Served from before the change: a track since taken off, the others not there.
        return dataclasses.replace(
            read, names={"old": ("Probe", "Old")}, added={}, listed=1, declared=2, stale=True
        )

    monkeypatch.setattr(machine.account, "playlist_listing", listing)
    before = ledger.mirror_folders(machine.cfg)["Deep House"].playlists["Deep House Low"].agreed
    held = machine.held("Deep House Low")
    area, _step = machine.run()
    assert machine.held("Deep House Low") == held, "written from a stale listing"
    after = ledger.mirror_folders(machine.cfg)["Deep House"].playlists["Deep House Low"].agreed
    assert after == before, "a stale listing moved the snapshot"
    (left,) = [
        item for one in area.steps for item in one.items
        if item.get("playlist") == "Deep House Low" and item.get("why")
    ]
    assert left["action"] == mirror.UNREADABLE
    assert "declares 2 track(s) and served 1" in left["why"]
    assert "run crate organize again" in left["why"]
    stale.clear()
    machine.run()
    machine.plans_nothing()


def _served(machine, monkeypatch, title: str, how: str, *, without: tuple[str, ...] = ()) -> dict:
    """``title`` listed stale without ``without``, or not at all, while ``on`` holds."""
    remote_id, real, state = machine.remote(title), machine.account.playlist_listing, {"on": True}

    def listing(playlist_id, **_doubts):
        read = real(playlist_id)
        if playlist_id != remote_id or not state["on"]:
            return read
        if how == "failed once":
            state["on"] = False
        if how.startswith("failed"):
            raise refuse("unavailable-transient", "the playlist could not be listed")
        names = {one: name for one, name in read.names.items() if one not in without}
        return dataclasses.replace(
            read, names=names, listed=len(names), declared=len(read.names), stale=True
        )

    monkeypatch.setattr(machine.account, "playlist_listing", listing)
    return state


@pytest.mark.parametrize("how", ["stale", "failed", "failed once"])
def test_a_track_moved_into_a_playlist_not_read_is_not_unfiled(machine, monkeypatch, how):
    """R-2939. Its new playlist's silence read as a removal, clearing the genre and energy tags."""
    places, genre = machine.places("1"), tags.read_genre_from_file(machine.files["1"])
    machine.move_on_account()
    state = _served(machine, monkeypatch, "Tech House Med", how, without=("r1",))
    _area, step = machine.run()
    (held,) = [one for one in step.items if one.get("outcome") == edits.HELD]
    assert "Tech House Med" in held["why"] and "is not known until the next run" in held["why"]
    assert machine.places("1") == places
    assert tags.read_genre_from_file(machine.files["1"]) == genre
    assert "r1" in machine.held("Tech House Med") and "r1" not in machine.held("Deep House Low")
    state["on"] = False
    _area, step = machine.run()
    assert [one.get("edit") or one["outcome"] for one in step.items] == [edits.MOVE]
    assert machine.places("1") == {("Tech House", "Med")}


def test_no_edit_is_read_off_a_stale_listing(machine, monkeypatch):
    """R-2939. Served from before the track left it, the playlist would move the track back."""
    machine.move_in_rekordbox("1", ("Tech House", "Med"), "2026-11-05 10:00:00.000 +00:00")
    assert tags.write_tags(machine.files["1"], {"genre": "Tech House", "energylevel": 4})
    machine.run()
    settled = machine.places("1")
    remote_id, real = machine.remote("Deep House Low"), machine.account.playlist_listing
    monkeypatch.setattr(
        machine.account, "playlist_listing",
        lambda one, **_doubts: dataclasses.replace(
            real(one), names={"r1": ("Probe", "Track 1")}, listed=1, declared=2, stale=True
        ) if one == remote_id else real(one),
    )
    _area, step = machine.run()
    assert not [one for one in step.items if one.get("edit") in edits.CARRIED]
    assert machine.places("1") == settled


def test_the_mirror_reads_no_edit_off_an_old_list_as_long_as_the_count(machine, monkeypatch):
    """R-2991. The old list lacks the track the mirror put there last, which would be unfiled as taken off."""
    from tests.test_prune_stale_start import _behind

    title = "Deep House Low"
    machine.take_off("Deep House Med", "r2")
    machine.put_in(title, "r2")
    machine.run()
    now, filed = machine.held(title), machine.places("2")
    assert now == ["r1", "r2"] and filed == {("Deep House", "Low")}
    provider = _behind(
        machine.cfg, monkeypatch, machine.account, machine.remote(title), now,
        ["gone-1", "r1"],
    )
    area, _step = machine.run()
    assert machine.places("2") == filed, "unfiled as a track a person took off"
    (left,) = [
        item for one in area.steps for item in one.items
        if item.get("playlist") == title and item.get("why")
    ]
    assert left["action"] == mirror.UNREADABLE and "served stale" in left["why"]
    provider.old, provider.reads = None, 0
    machine.plans_nothing()
    assert provider.reads == 1, "a playlist lacking nothing agreed was asked for once more"


def _month_move(silent: str) -> edits.Decision:
    """Track r2 taken off All Favorites, its month's account side as ``silent`` says."""
    both = frozenset({"r2"})
    source = edits.Place("All Favorites", "Favorites", "All", primary=True, tree=edits.FAVORITES)
    month = edits.Place("May Favorites", "Favorites", "May", primary=False, tree=edits.FAVORITES)
    (decision,) = edits.decide(
        [
            edits.Mirrored(place=source, agreed=both, rekordbox=both),
            edits.Mirrored(place=month, agreed=frozenset(), short=bool(silent), silent=silent),
        ],
        {"r2": ["2"]},
    ).decisions
    return decision


def test_a_favourite_taken_off_beside_a_month_served_stale_is_held():
    held = _month_move(edits.SERVED_STALE)
    assert held.outcome == edits.HELD and "May Favorites was served stale" in held.why
    assert _month_move("").outcome == edits.UNFAVOURITE


def test_a_playlist_deleted_on_the_account_holds_no_edit(machine):
    """No track was put on a playlist that is gone, so none waits for it to be read."""
    machine.account.playlists.pop(machine.remote("Tech House Med"))
    machine.take_off("Deep House Low", "r1")
    _area, step = machine.run()
    assert [one.get("edit") or one["outcome"] for one in step.items] == [edits.UNFILE]
    assert machine.places("1") == set()


def test_a_genre_the_account_names_written_beside_a_rehearsal_is_said_to_have_moved_its_folder(machine):
    """R-3000: the mirror's edit writes the file, noted in its own session's record."""
    before = watched(machine.cfg)
    machine.take_off("Deep House Low", "r1")
    machine.put_in("Deep House High", "r1")
    machine.run()
    assert_said_to_have_moved(before, machine.files["1"])
