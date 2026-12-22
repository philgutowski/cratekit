"""U1121: favourites and label releases skip INBOX, landing only in their own homes.

A row the landing places in the same commit, a heart into All Favorites and its
month or a label row into its year, is kept out of the INBOX batch playlist; a
row left unplaced still goes in it, every new row still joins Analyze, and a
landing that leaves nothing for a batch makes none. Driven through the native
landing on a fixture library, read back from SQL."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from cratekit.core import config, session, tree_registry
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import batch_name, land_cli, native
from cratekit.intake import rekordbox_check as rc
from tests import test_intake_land_labels_native as labels
from tests.test_intake_land_account_playlists_native import PASS, _inbox, _stage, swept
from tests.test_intake_land_account_playlists_native import pinned_day as pinned_day
from tests.test_intake_land_hearts_native import (
    DECLARED,
    NOV,
    SOURCE,
    _favorites,
    _hearted,
    _home,
    _land,
    _rehearse,
    _two_acts,
)
from tests.test_intake_land_hearts_native import cfg as cfg  # noqa: PLC0414 - the fixture
from tests.test_intake_land_native import _members, _query
from tests.test_intake_land_native import _platform_seams as _platform_seams
from tests.test_intake_land_native import _release_process_locks as _release_process_locks
from tests.test_intake_land_native import acknowledged as acknowledged
from tests.test_intake_land_native import library as library
from tests.test_intake_land_native import machine as machine
from tests.test_intake_land_native import native_library as native_library
from tests.test_intake_land_native import silence as silence


def _analyze(cfg: config.Config, root_id: str) -> list[str]:
    """The titles INBOX / Analyze holds, in its order."""
    ((playlist_id,),) = _query(
        cfg, "SELECT ID FROM djmdPlaylist WHERE ParentID = ? AND Name = ? AND rb_local_deleted = 0",
        root_id, native.ANALYZE)
    titles = {str(i): str(t) for i, t in _query(cfg, "SELECT ID, Title FROM djmdContent")}
    return [titles[one] for one in _members(cfg, str(playlist_id))]


def _acted(verb: list[str]) -> tuple[dict, dict]:
    """The landing rehearsed, then both acts, which must succeed."""
    _rehearse(verb)
    code, acted, refused = _two_acts(verb)
    assert code == int(ExitCode.OK), acted
    return acted, refused


def _record() -> session.SessionRecord:
    (record,) = [one for one in session.records(config.load()) if one.workflow == native.WORKFLOW]
    return record


def test_a_favourites_pass_whose_hearts_are_all_placed_makes_no_inbox_playlist(
        native_library, silence):
    cfg, root_id = native_library
    folder_id, _source_id = _home(cfg)
    _hearted(cfg, silence, {"Hearted": NOV, "Loved": NOV})
    acted, refused = _acted(_land())
    assert _inbox(cfg, root_id) == {}, "no batch playlist repeats the hearts"
    assert _favorites(cfg, folder_id) == {
        SOURCE: ["Hearted", "Loved"], "2026-11": ["Hearted", "Loved"],
    }
    assert sorted(_analyze(cfg, root_id)) == ["Hearted", "Loved"], "both still wait for analysis"
    shown = refused["cause"]["detail"]["shown"]
    assert shown["playlist"].startswith("none: every row goes to its own home")
    assert not [item for item in acted["data"]["items"] if item["action"] == "playlist"]
    # The record says why no batch, and names the rows that went home.
    record = _record()
    assert native.BATCH_PLAYLIST_KEY not in record.detail
    assert record.detail[native.NO_BATCH_KEY]["why"] == native.NO_BATCH_WHY
    homed = record.detail[native.HOMED_KEY]
    titles = {str(i): str(t) for i, t in _query(cfg, "SELECT ID, Title FROM djmdContent")}
    assert sorted(titles[one] for one in homed) == ["Hearted", "Loved"]
    # The month it made proves the landing stands for sync removed (R-1037).
    ((month_id,),) = _query(cfg, "SELECT ID FROM djmdPlaylist WHERE Name = '2026-11'")
    assert record.detail[native.LANDED_ROWS_KEY]["playlists"] == [str(month_id)]


def test_analyze_check_by_pass_reads_the_rows_a_landing_sent_home(native_library, silence):
    cfg, _root_id = native_library
    _home(cfg)
    _hearted(cfg, silence, {"Hearted": NOV})
    _acted(_land())
    from cratekit.core import rb_writer

    handle = rb_writer.open_db(rb_writer.live_db_path(cfg), cfg=cfg)
    try:
        scope = rc.resolve_scope(
            cfg, handle, declared=DECLARED, registry=tree_registry.read(cfg), pass_name=PASS)
        titles = {str(i): str(t) for i, t in _query(cfg, "SELECT ID, Title FROM djmdContent")}
        assert [titles[one] for one in scope.content_ids] == ["Hearted"]
    finally:
        rb_writer.close_db(handle)


def test_a_homed_row_rekordbox_removed_is_out_of_the_check_by_pass(native_library, silence):
    cfg, _root_id = native_library
    _home(cfg)
    _hearted(cfg, silence, {"Hearted": NOV, "Gone": NOV})
    _acted(_land())
    from tests.test_intake_land_native import _execute

    _execute(cfg, "UPDATE djmdContent SET rb_local_deleted = 1 WHERE Title = 'Gone'")
    from cratekit.core import rb_writer

    handle = rb_writer.open_db(rb_writer.live_db_path(cfg), cfg=cfg)
    try:
        scope = rc.resolve_scope(
            cfg, handle, declared=DECLARED, registry=tree_registry.read(cfg), pass_name=PASS)
        titles = {str(i): str(t) for i, t in _query(cfg, "SELECT ID, Title FROM djmdContent")}
        assert [titles[one] for one in scope.content_ids] == ["Hearted"]
    finally:
        rb_writer.close_db(handle)


def test_a_batch_the_person_named_keeps_its_name_when_its_hearts_go_home(
        native_library, silence):
    cfg, root_id = native_library
    _home(cfg)
    _hearted(cfg, silence, {"Hearted": NOV})
    _stage(cfg, silence, "Plain")
    _acted([*_land(), "--name", "Kept Name"])
    assert _inbox(cfg, root_id) == {"Kept Name": ["Plain"]}


def test_a_pass_with_no_live_all_favorites_keeps_its_hearts_in_the_batch(native_library, silence):
    cfg, root_id = native_library
    _hearted(cfg, silence, {"Hearted": NOV})
    folder = batch_name.readable(cfg, pass_name=PASS)
    acted, _refused = _acted(_land())
    assert folder.endswith(batch_name.FAVORITES), "the batch holds a heart, so says so"
    # U1162: its INBOX playlist reads the month at the end.
    batch = f"{batch_name.FAVORITES} {batch_name.month_word(batch_name.today())}"
    assert _inbox(cfg, root_id) == {batch: ["Hearted"]}
    assert [w for w in acted["warnings"] if w["code"] == land_cli.FAVORITES_SKIPPED]
    assert native.HOMED_KEY not in _record().detail


def test_a_mixed_pass_writes_the_account_playlist_places_the_hearts_and_batches_the_rest(
        native_library, silence):
    cfg, root_id = native_library
    folder_id, _source_id = _home(cfg)
    swept(cfg, {"pl-a": ("Sunset Warmup", ("One",))})
    _stage(cfg, silence, "One")
    _hearted(cfg, silence, {"Hearted": NOV})
    _stage(cfg, silence, "Plain")
    named = batch_name.readable(cfg, pass_name=PASS)
    assert named.endswith(f"{batch_name.PLAYLISTS} and {batch_name.FAVORITES}")
    acted, refused = _acted(_land())
    assert refused["cause"]["detail"]["shown"]["batch playlist holds"] == (
        "1 file(s) no account playlist claimed; 1 more go only to their own home"
    )
    # U1162: the batch drops the hearts' word and reads the month at the end.
    batch = f"{batch_name.PLAYLISTS} {batch_name.month_word(batch_name.today())}"
    assert _inbox(cfg, root_id) == {batch: ["Plain"], "Sunset Warmup oct 26": ["One"]}
    assert _favorites(cfg, folder_id) == {SOURCE: ["Hearted"], "2026-11": ["Hearted"]}
    assert sorted(_analyze(cfg, root_id)) == ["Hearted", "One", "Plain"]
    assert _record().detail[native.BATCH_PLAYLIST_KEY]["name"] == batch
    # The folder keeps the landing's own name: it holds the hearts' files too.
    assert _record().detail[native.FILED_BATCH_KEY]["batch"] == named
    assert acted["data"]["totals"]["memberships"] == 2, "one in the batch, one in the account's"
    # The INBOX playlists alone prove it stood: the month it made is not asked to stay (R-1037).
    made = {str(i) for (i,) in _query(cfg, "SELECT ID FROM djmdPlaylist WHERE ParentID = ? AND Name != ?",
                                       root_id, native.ANALYZE)}
    assert set(_record().detail[native.LANDED_ROWS_KEY]["playlists"]) == made


def test_a_label_pass_whose_files_all_carry_a_year_makes_no_inbox_playlist(
        native_library, silence):
    cfg, root_id = native_library
    labels._dated(cfg, silence, "One.flac", "2025-03-01")
    labels._dated(cfg, silence, "Two.flac", "2024-05-01")
    _acted(labels.land._land("--label", "Kompakt"))
    assert _inbox(cfg, root_id) == {}
    assert labels._filed(cfg) == {"Kompakt": {"Kompakt 2025": ["One"], "Kompakt 2024": ["Two"]}}
    assert len(_analyze(cfg, root_id)) == 2
    assert native.NO_BATCH_KEY in _record().detail
    # With no INBOX playlist, the year playlists it made prove it stood (R-1037).
    years = {str(i) for (i,) in _query(
        cfg, "SELECT ID FROM djmdPlaylist WHERE Name IN ('Kompakt 2025', 'Kompakt 2024')")}
    assert set(_record().detail[native.LANDED_ROWS_KEY]["playlists"]) == years


def test_a_label_pass_with_one_file_lacking_a_year_batches_that_one_file(
        native_library, silence):
    cfg, root_id = native_library
    labels._dated(cfg, silence, "One.flac", "2025-03-01")
    labels._dated(cfg, silence, "Undated.flac", None)
    _acted(labels.land._land("--label", "Kompakt"))
    titles = {str(i): str(t) for i, t in _query(cfg, "SELECT ID, Title FROM djmdContent")}
    (batch,) = _inbox(cfg, root_id).values()
    assert [title.rsplit(" - ", 1)[-1] for title in batch] == ["Undated"]
    assert labels._filed(cfg) == {"Kompakt": {"Kompakt 2025": ["One"]}}
    assert len(_analyze(cfg, root_id)) == 2
    assert [titles[one].rsplit(" - ", 1)[-1] for one in _record().detail[native.HOMED_KEY]] == ["One"]


def test_the_rehearsal_digest_equals_the_live_one_for_a_landing_with_no_batch(
        native_library, silence):
    cfg, _root_id = native_library
    _home(cfg)
    _hearted(cfg, silence, {"Hearted": NOV})
    _rehearse(_land())
    code, acted, refused = _two_acts(_land())
    assert code == int(ExitCode.OK), acted
    verdict = refused["cause"]["detail"]["shown"]["rehearsal_verdict"]
    assert verdict["verdict"] == "equal", verdict
    assert native.NO_BATCH_KEY in _record().detail, "and the live landing made no batch either"


def test_the_homed_targets_are_in_the_digest_only_when_there_are_any():
    plan = native.NativePlan(
        tree_id="inbox", root_id="1", root_name="INBOX", playlist="b", database=Path("db"),
        device_id="d", master_db_id="m", base_drive=None, current_drive=None, rows=(),
        link=None, digest="",
    )
    assert "homed" not in native.identity(plan), "a plan without homes digests as before"
    homed = replace(plan, homed=("/music/One.flac",))
    assert native.identity(homed)["homed"] == ["/music/One.flac"]


def test_the_name_without_hearts_is_given_only_when_the_pass_listed_hearts(native_library):
    cfg, _root_id = native_library
    assert batch_name.without_hearts(cfg, "2026-11-03 Downloads") == ""
    assert batch_name.without_hearts(cfg, "x", pass_name="no such pass") == ""


def test_a_homes_only_landing_whose_row_is_removed_keeps_its_file_and_says_why(
        native_library, silence, monkeypatch):
    """U1121: a landing into a month already there makes no playlist of its own, so with
    its row removed outright nothing tells the removal from a rollback. Its file is kept,
    as a rolled back landing's is, and the gate counts it apart rather than as rolled back."""
    from tests import test_delete_landed_removed as dl
    from tests import test_intake_land_account_playlists_native as accounts

    cfg, _root_id = native_library
    folder_id, _source = _home(cfg)
    with accounts._opened(cfg) as handle:
        handle.create_playlist("2026-11", parent=handle.get_playlist(ID=folder_id))
        handle.session.commit()
    _hearted(cfg, silence, {"Hearted": NOV})
    _acted(_land())
    assert _record().detail[native.LANDED_ROWS_KEY]["playlists"] == []
    dl._deletion_on(cfg, monkeypatch)
    dl._baseline(cfg)
    ((content_id,),) = _query(cfg, "SELECT ID FROM djmdContent WHERE Title = 'Hearted'")
    dl._remove_outright(cfg, str(content_id))
    shown = dl._shown(dl._gated())
    assert shown["offered"] == 0, shown
    assert "landings read as rolled back" not in shown, shown
    from cratekit.deletion import cli as deletion_cli

    assert shown[deletion_cli.UNPROVEN_LINE] == 1, shown
    assert str(content_id) not in dl._candidates(cfg)


def test_a_restore_to_before_a_homes_only_landing_offers_nothing_and_reads_as_its_removal(
        native_library, silence, monkeypatch):
    """R-2699: the database copied back from before a landing into a month already there
    takes its row as Remove from Collection does, and nothing the deletion pass reads tells
    the two apart. Nothing is offered, the file stays, and the gate counts it on the line a
    removal of it reads."""
    from cratekit.deletion import cli as deletion_cli
    from tests import test_delete_landed_removed as dl
    from tests import test_intake_land_account_playlists_native as accounts

    cfg, _root_id = native_library
    folder_id, _source = _home(cfg)
    with accounts._opened(cfg) as handle:
        handle.create_playlist("2026-11", parent=handle.get_playlist(ID=folder_id))
        handle.session.commit()
    _hearted(cfg, silence, {"Hearted": NOV})
    database = Path(cfg.library.db_path)
    before = database.read_bytes()
    _acted(_land())
    landed = _record().detail[native.LANDED_ROWS_KEY]
    assert landed["playlists"] == []
    ((entry,),) = (landed["rows"],)
    music = Path(entry["columns"]["FolderPath"])
    assert music.exists()
    dl._deletion_on(cfg, monkeypatch)
    dl._baseline(cfg)
    database.write_bytes(before)
    dl._count_at(cfg, landed["sequence"] + 50)
    shown = dl._shown(dl._gated())
    assert shown["offered"] == 0, shown
    assert shown[deletion_cli.UNPROVEN_LINE] == 1, shown
    assert "landings read as rolled back" not in shown, shown
    assert entry["content_id"] not in dl._candidates(cfg)
    assert music.exists()


def test_a_landing_that_joins_a_batch_already_there_keeps_the_month_it_made_as_its_proof(
        native_library, silence, monkeypatch):
    """The review's round two: a batch joined proves nothing, so the month this landing
    made is its proof, and its removed rows are offered while that month is held."""
    from tests import test_delete_landed_removed as dl
    from tests import test_intake_land_account_playlists_native as accounts

    cfg, root_id = native_library
    _home(cfg)
    # The batch an earlier landing of the name left in INBOX, made here as it would be.
    with accounts._opened(cfg) as handle:
        handle.create_playlist("Kept Name", parent=handle.get_playlist(ID=root_id))
        handle.session.commit()
    _hearted(cfg, silence, {"Hearted": NOV})
    _stage(cfg, silence, "Plain")
    _acted([*_land(), "--name", "Kept Name"])
    assert list(_inbox(cfg, root_id)) == ["Kept Name"], "joined, not made again"
    ((month_id,),) = _query(cfg, "SELECT ID FROM djmdPlaylist WHERE Name = '2026-11'")
    assert _record().detail[native.LANDED_ROWS_KEY]["playlists"] == [str(month_id)]
    dl._deletion_on(cfg, monkeypatch)
    dl._baseline(cfg)
    removed = []
    for title in ("Hearted", "Plain"):
        ((content_id,),) = _query(cfg, "SELECT ID FROM djmdContent WHERE Title = ?", title)
        dl._remove_outright(cfg, str(content_id))
        removed.append(str(content_id))
    shown = dl._shown(dl._gated())
    assert shown["offered"] == 2, shown
    assert set(removed) <= set(dl._candidates(cfg))


def test_an_account_playlist_named_as_the_batch_s_source_never_shares_its_inbox_name(
        native_library, silence):
    """U1162: the batch drops the hearts' word once they go home, and the account's names are
    numbered past that name too, so no two INBOX playlists of one landing share a name."""
    cfg, root_id = native_library
    _home(cfg)
    swept(cfg, {"pl-a": (batch_name.PLAYLISTS, ("One",))})
    _stage(cfg, silence, "One")
    _hearted(cfg, silence, {"Hearted": NOV})
    _stage(cfg, silence, "Plain")
    _acted(_land())
    month = batch_name.month_word(batch_name.today())
    assert _inbox(cfg, root_id) == {
        f"{batch_name.PLAYLISTS} {month}": ["Plain"],
        f"{batch_name.PLAYLISTS} {month} 2": ["One"],
    }
    names = [row[0] for row in _query(cfg, "SELECT Name FROM djmdPlaylist WHERE ParentID = ?", root_id)]
    assert len(names) == len(set(names)), names


def test_a_pass_whose_only_unplaced_heart_stays_in_staging_names_its_batch_without_hearts(
        native_library, silence, monkeypatch):
    """U1189, R-2700: a heart held in staging leaves no heart in the batch, so its name drops Favorites.

    The heart's file has a sample rate rekordbox will not export (U1077), stood
    in for at ``export_rates.held_rate`` so no conversion runs: the plan holds it
    in staging, and only the placed heart and that held one are the pass's.
    """
    from cratekit.acquire import export_rates
    from cratekit.intake import native_plan

    cfg, root_id = native_library
    folder_id, _source_id = _home(cfg)
    swept(cfg, {"pl-a": ("Sunset Warmup", ("One",))})
    _stage(cfg, silence, "One")
    _hearted(cfg, silence, {"Hearted": NOV, "Held": NOV})
    _stage(cfg, silence, "Plain")
    real = export_rates.held_rate
    monkeypatch.setattr(
        native_plan.export_rates, "held_rate",
        lambda source: 192000 if Path(source).name == "Held.flac" else real(source),
    )
    acted, refused = _acted(_land())
    (held,) = [
        one for one in refused["cause"]["detail"]["shown"]["items"]
        if one["action"] == native.UNSUPPORTED
    ]
    assert "Held.flac" in held["why"]
    batch = f"{batch_name.PLAYLISTS} {batch_name.month_word(batch_name.today())}"
    assert _inbox(cfg, root_id) == {batch: ["Plain"], "Sunset Warmup oct 26": ["One"]}
    assert _favorites(cfg, folder_id) == {SOURCE: ["Hearted"], "2026-11": ["Hearted"]}
    assert (Path(cfg.paths.download_staging) / "Held.flac").is_file()
