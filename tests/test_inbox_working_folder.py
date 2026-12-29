"""U1239: an account playlist that lives in a working folder gets no INBOX playlist.

Every scenario the brief names, driven through ``crate intake land`` on a
disposable library, its account a fake whose folders the landing reads. D1 applies.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from types import MappingProxyType, SimpleNamespace

import pytest

from cratekit.core import config, rb_writer, session
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import inbox_join, land_cli, land_native, native, native_plan, rekordbox_check
from cratekit.modules.outbound import pairs
from cratekit.sync import twins
from tests import test_delete_landed_removed as removals
from tests import test_inbox_join as joins
from tests import test_intake_land_account_playlists_native as acct
from tests import test_intake_land_native as land
from tests.cli_drive import drive
from tests.test_intake_land_twins import FOLDER, _make, _twins
from tests.test_twin_homes_landing import _account, _held

_platform_seams = acct._platform_seams
_release_process_locks = acct._release_process_locks
acknowledged, library, machine = acct.acknowledged, acct.library, acct.machine
native_library, pinned_day, silence = acct.native_library, acct.pinned_day, acct.silence
inbox = joins.inbox

SET, TOOLS, YEAR = "pl-set", "pl-tools", "pl-year"
GIG = "GIG READY"


def _paired(inbox, account: str, name: str, *folders: str) -> str:
    """A playlist made by hand in the folders named and paired with ``account``. Answers its row."""
    above = ""
    for folder in folders:
        above = _make(inbox.cfg, folder, parent=above, folder=True)
    row = _make(inbox.cfg, name, parent=above)
    pairs.PairStore(inbox.cfg).mark(account, row, name=name)
    return row


def _said(envelope: dict, code: str) -> list[str]:
    return [one["message"] for one in envelope.get("warnings") or () if one["code"] == code]


def _newest(cfg) -> session.SessionRecord:
    return max(session.records(cfg), key=lambda one: one.started)


def _configured(cfg, monkeypatch, **outbound) -> None:
    settings = {key: MappingProxyType(value) for key, value in outbound.items()}
    moved = replace(cfg, outbound=replace(cfg.outbound, **settings))
    monkeypatch.setattr(config, "load", lambda *args, **kwargs: moved)


# Made in rekordbox, and paired

def test_a_set_made_in_rekordbox_gains_a_track_and_inbox_gets_no_playlist_of_it(inbox):
    row = _paired(inbox, SET, "Harbour Night", GIG)
    acted, shown = inbox.lands({SET: ("Harbour Night on Tidal", ("One",))}, "One")
    assert inbox.reads() == {}, "a second playlist, or a batch, was made in INBOX"
    assert shown["kept out of INBOX"] == [
        f"Harbour Night on Tidal (lives in {GIG} / Harbour Night; 1 new track(s): Probe - One)"]
    assert shown["account playlists"] == [] and "nothing" in shown["batch playlist holds"]
    (said,) = _said(acted, land_native.INBOX_WORKING)
    assert f"at {GIG} / Harbour Night," in said and "1 new track(s): Probe - One" in said
    assert "the next crate sync pair adds them to that playlist" in said
    assert _said({"warnings": shown["warnings"]}, land_native.INBOX_WORKING) == [said]
    # The track joined the collection and Analyze, and the pair is as it was.
    assert land._members(inbox.cfg, inbox.id_of(native.ANALYZE)) == [inbox.content("One")]
    assert pairs.PairStore(inbox.cfg).get(SET).rekordbox_id == row
    assert land._members(inbox.cfg, row) == [] and _twins(inbox.cfg) == {}


def test_the_record_names_its_rows_for_the_analysis_check_and_the_next_sync(inbox):
    acct._owned(inbox.cfg, inbox.silence, ("Held",))
    _paired(inbox, SET, "Harbour Night", GIG)
    inbox.lands({SET: ("Harbour Night", ("Held", "One"))}, "One")
    record = _newest(inbox.cfg)
    assert record.detail[inbox_join.WORKING_KEY] == [{
        "account": SET, "name": "Harbour Night", "added": [inbox.content("One")],
        "owned": [inbox.content("Held")], "lives": f"{GIG} / Harbour Night"}]
    assert native.INBOX_PLAYLISTS_KEY not in record.detail
    assert inbox_join.DELETED_KEY not in record.detail
    assert rekordbox_check._joined_rows(record) == [inbox.content("One")]
    assert inbox_join.outside([record]) == {SET: (inbox.content("One"), inbox.content("Held"))}


@pytest.mark.parametrize("folders", [("TOOLBOX", "Openers"), ("ARCHIVE",)])
def test_one_a_person_moved_deeper_or_into_a_keep_folder_still_lives_there(inbox, folders):
    _paired(inbox, SET, "Harbour Night", *folders)
    _acted, shown = inbox.lands({SET: ("Harbour Night", ("One",))}, "One")
    assert inbox.reads() == {}
    assert f"lives in {' / '.join(folders)} / Harbour Night;" in shown["kept out of INBOX"][0]


def test_an_inbox_playlist_from_before_is_never_joined_and_a_person_moves_the_copy_in(inbox):
    """The twin a first landing made in its year folder is moved into a working one by hand."""
    made = joins._first(inbox, "One")
    held = pairs.PairStore(inbox.cfg).get(joins.A).rekordbox_id
    toolbox = _make(inbox.cfg, "TOOLBOX", folder=True)
    with acct._opened(inbox.cfg) as db:
        db.move_playlist(db.get_playlist(ID=held), parent=db.get_playlist(ID=toolbox))
        # One taken off the INBOX playlist is no matter of a landing that joins none.
        db.remove_from_playlist(made, db.get_playlist_songs(PlaylistID=made).one())
        db.session.commit()
    acted, shown = inbox.lands({joins.A: ("Late Warmup", ("One", "Two"))}, "Two")
    assert inbox.reads() == {joins.WARMUP: []} and inbox.id_of(joins.WARMUP) == made
    assert "lives in TOOLBOX / Sunset Warmup; 1 new" in shown["kept out of INBOX"][0]
    assert "account-playlist-left-out" not in {one["code"] for one in acted["warnings"]}
    assert len(inbox.entries()) == 1, "the landing recorded joining it"


def test_one_whose_inbox_playlist_a_person_deleted_is_said_to_live_there_and_not_deleted(inbox):
    joins._first(inbox, "One")
    joins._deletes(inbox, joins.WARMUP)
    _paired_again(inbox)
    _acted, shown = inbox.lands({joins.A: ("Sunset Warmup", ("One", "Two"))}, "Two")
    assert "INBOX playlists you deleted" not in shown and len(shown["kept out of INBOX"]) == 1


def _paired_again(inbox) -> None:
    """The pair of ``A`` taken off its twin and put on a playlist in a working folder."""
    store = pairs.PairStore(inbox.cfg)
    store.unmark(joins.A, store.get(joins.A).rekordbox_id)
    _paired(inbox, joins.A, "Sunset Warmup", "TOOLBOX")


# Made on Tidal

def test_a_new_playlist_whose_copy_lands_in_toolbox_gets_no_inbox_one_nor_does_the_next_landing(
        inbox, monkeypatch):
    toolbox = _make(inbox.cfg, "TOOLBOX", folder=True)
    _account(monkeypatch, **{TOOLS: "TOOLBOX"})
    acted, shown = inbox.lands({TOOLS: ("Warm Up Grooves", ("One", "Two"))}, "One", "Two")
    assert inbox.reads() == {}
    assert _held(inbox.cfg, toolbox) == {"Warm Up Grooves": ["One", "Two"]}
    assert shown["custom playlist twins"] == "TOOLBOX / Warm Up Grooves"
    (said,) = _said(acted, land_native.INBOX_WORKING)
    assert "and that playlist, which this landing makes" in said and "2 new track(s)" in said
    # An old one there gaining a track, by its pair now.
    acted, shown = inbox.lands({TOOLS: ("Warm Up Grooves", ("One", "Three"))}, "Three")
    assert inbox.reads() == {} and "custom playlist twins" not in shown
    assert "1 new track(s): Probe - Three" in shown["kept out of INBOX"][0]
    assert "the next crate sync pair" in _said(acted, land_native.INBOX_WORKING)[0]


def test_a_copy_the_landing_makes_of_tracks_all_held_already_is_recorded_as_a_commit(
        inbox, monkeypatch):
    """No row, no INBOX membership: the twin alone is what the landing wrote."""
    toolbox = _make(inbox.cfg, "TOOLBOX", folder=True)
    joins._first(inbox, "One")
    target = Path(land._query(
        inbox.cfg, "SELECT FolderPath FROM djmdContent WHERE Title = 'One'")[0][0])
    recorded = _landed_alone(inbox, target, toolbox)
    assert recorded.detail[twins.RECORD_KEY] == [
        {"id": inbox.id_of("Warm Up Grooves"), "name": "Warm Up Grooves", "account": TOOLS}]


def _landed_alone(inbox, target: Path, toolbox: str) -> session.SessionRecord:
    """A plan of one row already held, for one playlist whose twin goes to ``toolbox``, applied."""
    from cratekit.core import tree_registry

    member = native.PlaylistMember(target=target)
    split = [native.PlaylistPlan(
        name="Warm Up Grooves", account=TOOLS, account_name="Warm Up Grooves",
        members=(member,), working="TOOLBOX / Warm Up Grooves")]
    folder = twins.Folder(year="2026", name="TOOLBOX", folder_id=toolbox, account_folder="TOOLBOX")
    twin = twins.LandingTwin(TOOLS, "Warm Up Grooves", "Warm Up Grooves", folder, twins.CREATE)
    with acct._opened(inbox.cfg, unlock=False) as db:
        plan = native.plan_rows(
            inbox.cfg, db, tree_id=land.INTAKE, registry=tree_registry.read(inbox.cfg),
            batch="Batch oct 26", files=[(target, target)], split=split, twins=[twin])
        assert [row.action for row in plan.rows] == [native.PRESENT]
        native.apply_rows(inbox.cfg, db, plan, analysis_roots=[inbox.cfg.library.root])
    return _newest(inbox.cfg)


def test_the_copy_proves_the_landing_stood_so_its_removed_track_is_offered(inbox, monkeypatch):
    """With no INBOX playlist made, the copy is what no database from before the landing holds."""
    _make(inbox.cfg, "TOOLBOX", folder=True)
    _account(monkeypatch, **{TOOLS: "TOOLBOX"})
    inbox.lands({TOOLS: ("Warm Up Grooves", ("One",))}, "One")
    assert _newest(inbox.cfg).detail[native.LANDED_ROWS_KEY]["playlists"] == [
        inbox.id_of("Warm Up Grooves")]
    removals._deletion_on(inbox.cfg, monkeypatch)
    removals._baseline(inbox.cfg)
    removals._remove_outright(inbox.cfg, inbox.content("One"))
    assert removals._shown(removals._gated())["offered"] == 1


# Not a working folder

@pytest.mark.parametrize(
    ("setting", "top"),
    [
        ({}, FOLDER),
        ({"twin_homes": {"Guest Inbox": "GUEST"}}, "GUEST"),
        ({"twin_name_homes": {"guest": "GUEST"}}, "GUEST"),
    ],
)
def test_a_year_folder_and_a_folder_a_setting_names_keep_the_inbox_playlist(
        inbox, monkeypatch, setting, top):
    _paired(inbox, YEAR, "Deep Cuts", top)
    _configured(inbox.cfg, monkeypatch, **setting)
    acted, shown = inbox.lands({YEAR: ("Deep Cuts", ("One",))}, "One")
    assert inbox.reads() == {"Deep Cuts oct 26": ["One"]}
    assert "kept out of INBOX" not in shown and "warnings" not in shown
    assert _said(acted, land_native.INBOX_UNHOMED) == []


def test_a_new_playlist_whose_copy_goes_to_a_folder_a_setting_names_keeps_its_inbox_one(
        inbox, monkeypatch):
    """``GUEST / TOOLBOX`` is there already, and its top folder is what the setting names."""
    home = _make(inbox.cfg, "TOOLBOX", parent=_make(inbox.cfg, "GUEST", folder=True), folder=True)
    _configured(inbox.cfg, monkeypatch, twin_homes={"TOOLBOX": "GUEST"})
    _account(monkeypatch, **{TOOLS: "TOOLBOX"})
    _acted, shown = inbox.lands({TOOLS: ("Warm Up Grooves", ("One",))}, "One")
    assert inbox.reads() == {"Warm Up Grooves oct 26": ["One"]}
    assert _held(inbox.cfg, home) == {"Warm Up Grooves": ["One"]}
    assert "kept out of INBOX" not in shown


def test_one_at_the_root_or_under_a_cratekit_tree_keeps_the_inbox_playlist(inbox):
    _paired(inbox, SET, "Harbour Night")
    under = _make(inbox.cfg, "Deep Cuts", parent=_make(
        inbox.cfg, "Mine", parent=inbox.root_id, folder=True))
    pairs.PairStore(inbox.cfg).mark(YEAR, under, name="Deep Cuts")
    _acted, shown = inbox.lands(
        {SET: ("Harbour Night", ("One",)), YEAR: ("Deep Cuts", ("Two",))}, "One", "Two")
    assert {"Harbour Night oct 26", "Deep Cuts oct 26"} <= set(inbox.reads())
    assert "kept out of INBOX" not in shown


def test_a_tree_hung_in_a_persons_folder_is_no_working_folder():
    shut = twins.Shut(roots=frozenset({"7"}), names=frozenset({"GENRES"}), mapped=("GUEST",))
    mine = ("9", "TOOLBOX")
    assert shut.working([mine])
    assert shut.working([("3", "Openers"), mine])
    assert not shut.working([("7", "Label Lists"), mine])
    assert not shut.working([("9", "GENRES")]) and not shut.working([])
    assert not shut.working([("9", "GUEST")])


# Every kind in one landing

def test_a_landing_holding_every_kind_gives_inbox_only_the_ones_with_no_working_folder(
        inbox, monkeypatch):
    toolbox = _make(inbox.cfg, "TOOLBOX", folder=True)
    _paired(inbox, SET, "Harbour Night", GIG)
    _account(monkeypatch, **{TOOLS: "TOOLBOX", YEAR: "2026"})
    # Two of one name: the one kept out takes no name, so the other is not counted past it.
    _acted, shown = inbox.lands(
        {SET: ("Harbour Night", ("One", "Two")), TOOLS: ("Deep Cuts", ("Two",)),
         YEAR: ("Deep Cuts", ("Two", "Three"))},
        "One", "Two", "Three", "Loose")
    assert inbox.reads() == {
        acct.INBOX_BATCH: ["Loose"], "Deep Cuts oct 26": ["Two", "Three"]}
    assert _held(inbox.cfg, toolbox) == {"Deep Cuts": ["Two"]}
    assert _twins(inbox.cfg) == {"Deep Cuts": ["Two", "Three"]}
    assert [one.partition(";")[0] for one in shown["kept out of INBOX"]] == [
        f"Harbour Night (lives in {GIG} / Harbour Night", "Deep Cuts (lives in TOOLBOX / Deep Cuts"]
    assert shown["batch playlist holds"].startswith("1 file(s)")
    assert [one["account"] for one in _newest(inbox.cfg).detail[inbox_join.WORKING_KEY]] == [
        SET, TOOLS]


@pytest.mark.parametrize("named", ["Harbour Night oct 26", "Harbour Night"])
def test_jobs_named_outright_land_past_a_hand_made_playlist_of_the_name(inbox, named):
    """No INBOX playlist is planned, so one a person made of the name is not in the way."""
    from tests.test_inbox_split import _hand_jobs

    _paired(inbox, SET, "Harbour Night", GIG)
    acct._made(inbox.cfg, inbox.root_id, named)
    jobs = _hand_jobs(inbox.cfg, {SET: ("Harbour Night", ("One",))})
    acct._staged(inbox.cfg, inbox.silence, "One")
    _acted, shown = inbox.land(["intake", "land", "--jobs", *jobs])
    assert inbox.reads() == {named: []} and len(shown["kept out of INBOX"]) == 1


def test_a_batch_takes_the_name_of_one_kept_out(inbox):
    """The name it is claimed under is written nowhere, so two of one name are no defect."""
    kept = native.PlaylistPlan(
        name="Loose Ends", account=SET, members=(), working=f"{GIG} / Loose Ends")
    plan = SimpleNamespace(
        playlist="Loose Ends", makes_batch=lambda: True, playlists=(kept,),
        playlist_named_free=False, root_id=inbox.root_id)
    with acct._opened(inbox.cfg) as db:
        native.assert_names_still_free(db, plan)
        with pytest.raises(CratekitError):
            native.assert_names_still_free(
                db, SimpleNamespace(**{**vars(plan), "playlists": (replace(kept, working=""),)}))


def test_one_that_gained_nothing_new_is_on_the_gate_and_warns_of_nothing(inbox):
    acct._owned(inbox.cfg, inbox.silence, ("Held",))
    _paired(inbox, SET, "Harbour Night", GIG)
    acted, shown = inbox.lands({SET: ("Harbour Night", ("Held",))}, "Loose")
    assert inbox.reads()[acct.INBOX_BATCH] == ["Loose"]
    assert shown["kept out of INBOX"] == [
        f"Harbour Night (lives in {GIG} / Harbour Night; 0 new track(s))"]
    assert _said(acted, land_native.INBOX_WORKING) == []


# The real playlist gone, or the pairs unread

def _gone(inbox, table_id: str) -> None:
    land._execute(
        inbox.cfg,
        f"UPDATE djmdPlaylist SET {rb_writer.SOFT_DELETE_COLUMN} = 1 WHERE ID = ?", table_id)


@pytest.mark.parametrize("what", ["playlist", "folder", "row", "folder row", "kind"])
def test_one_whose_real_playlist_is_gone_gets_its_inbox_playlist_and_why(inbox, what):
    row = _paired(inbox, SET, "Harbour Night", GIG)
    if what == "row":
        land._execute(inbox.cfg, "DELETE FROM djmdPlaylist WHERE ID = ?", row)
    elif what == "folder row":
        land._execute(inbox.cfg, "DELETE FROM djmdPlaylist WHERE ID = ?", inbox.id_of(GIG))
    elif what == "kind":
        land._execute(inbox.cfg, "UPDATE djmdPlaylist SET Attribute = 1 WHERE ID = ?", row)
    else:
        _gone(inbox, row if what == "playlist" else inbox.id_of(GIG))
    acted, shown = inbox.lands({SET: ("Harbour Night", ("One",))}, "One")
    assert inbox.reads() == {"Harbour Night oct 26": ["One"]}
    assert "kept out of INBOX" not in shown
    (said,) = _said(acted, land_native.INBOX_UNHOMED)
    assert "Harbour Night keeps an INBOX playlist, Harbour Night oct 26, since" in said
    assert {"playlist": "it is paired with is gone", "row": "it is paired with is gone",
            "kind": "is no ordinary playlist"}.get(what, "the folder that held") in said
    assert _said({"warnings": shown["warnings"]}, land_native.INBOX_UNHOMED) == [said]


def test_one_deleted_from_inbox_whose_real_playlist_is_gone_too_is_said_once_as_deleted(inbox):
    joins._first(inbox, "One")
    joins._deletes(inbox, joins.WARMUP)
    _gone(inbox, pairs.PairStore(inbox.cfg).get(joins.A).rekordbox_id)
    acted, _shown = inbox.lands({joins.A: ("Sunset Warmup", ("One", "Two"))}, "Two")
    assert inbox.reads() == {} and _said(acted, land_native.INBOX_UNHOMED) == []
    assert len(_said(acted, land_native.INBOX_DELETED)) == 1


def test_pairs_that_cannot_be_read_land_every_inbox_playlist_and_make_no_copy(inbox, monkeypatch):
    toolbox = _make(inbox.cfg, "TOOLBOX", folder=True)
    _paired(inbox, SET, "Harbour Night", GIG)
    _account(monkeypatch, **{TOOLS: "TOOLBOX"})
    path = pairs.PairStore(inbox.cfg).path
    path.write_text("not a document")
    acted, shown = inbox.lands(
        {SET: ("Harbour Night", ("One",)), TOOLS: ("Warm Up Grooves", ("Two",))}, "One", "Two")
    assert inbox.reads() == {"Harbour Night oct 26": ["One"], "Warm Up Grooves oct 26": ["Two"]}
    assert _held(inbox.cfg, toolbox) == {} and _twins(inbox.cfg) == {}
    said = _said(acted, land_native.INBOX_UNHOMED)
    assert len(said) == 2 and all("which playlists are paired could not be read" in one for one in said)
    assert "Harbour Night gets none: which playlists are paired" in shown["custom playlist twins"]
    assert _said(acted, land_cli.TWINS_LEFT) and path.read_text() == "not a document"


# The gate, the digest and the sync's report

def test_the_syncs_own_report_names_the_playlist_where_it_lives_and_what_it_gained(inbox):
    from cratekit.cli import tail

    _paired(inbox, SET, "Harbour Night", GIG)
    verb = inbox.pass_of({SET: ("Harbour Night", ("One",))}, "One")
    chain = tail.Chain(None, "sync.land", "sync land", ("land",), ("sync",), "again")
    with pytest.raises(tail.Attend):
        tail.land(chain, Path(inbox.cfg.paths.download_staging), verb[2:])
    (said,) = [w["message"] for w in chain.warnings if w["code"] == land_native.INBOX_WORKING]
    assert f"{GIG} / Harbour Night" in said and "Probe - One" in said


def test_an_answer_is_stale_once_the_real_playlist_moved_out_of_the_working_folder(inbox):
    row = _paired(inbox, SET, "Harbour Night", GIG)
    year = _make(inbox.cfg, FOLDER, folder=True)
    verb = inbox.pass_of({SET: ("Harbour Night", ("One",))}, "One")
    _refused, run_id = land._answered(verb)
    with acct._opened(inbox.cfg) as db:
        db.move_playlist(db.get_playlist(ID=row), parent=db.get_playlist(ID=year))
        db.session.commit()
    code, acted = drive(["--run", run_id, *verb])
    assert code != int(ExitCode.OK) and acted["cause"]["reason"] in (
        "decision-stale", "rehearsal-required"), acted
    assert inbox.reads() == {}


def test_where_it_lives_and_why_it_does_not_are_in_the_digest_only_when_set():
    plain = native.PlaylistPlan(name="Harbour Night", account=SET, members=())
    assert {"lives", "unhomed"}.isdisjoint(native._playlist_identity(plain))
    lives = replace(plain, working=f"{GIG} / Harbour Night")
    assert native._playlist_identity(lives)["lives"] == f"{GIG} / Harbour Night"
    assert native._playlist_identity(replace(plain, unhomed="it is gone"))["unhomed"] == "it is gone"
    assert not lives.in_inbox and not replace(plain, deleted=True).in_inbox and plain.in_inbox


def test_a_landing_with_one_in_a_working_folder_only_adds(inbox):
    """No INBOX row moves for it, so the rule asks no rehearsal."""
    plan = SimpleNamespace(
        rows=(), favorites=None, gaps=(), inbox_moves=(), filing_unread=(),
        playlists=(native.PlaylistPlan(
            name="Harbour Night", account=SET, members=(), working=f"{GIG} / Harbour Night"),))
    assert land_native.classify(plan).changes == 0


def test_one_kept_out_pushes_no_inbox_playlist_down(inbox):
    joins._first(inbox, "One")
    kept = native.PlaylistPlan(
        name="Harbour Night", account=SET, members=(), working=f"{GIG} / Harbour Night")
    plan = SimpleNamespace(
        root_id=inbox.root_id, old_display=None, raised={}, playlists=(kept,),
        batch_playlist_id="a batch there already", to_add=lambda: (), analyze_playlist_id="")
    with acct._opened(inbox.cfg) as db:
        assert native_plan.inbox_moves(db, plan) == ()
        made = SimpleNamespace(**{**vars(plan), "playlists": (replace(kept, working=""),)})
        assert native_plan.inbox_moves(db, made)


def test_rows_no_inbox_playlist_holds_are_read_off_standing_landings_alone():
    def record(state=session.SessionState.CLOSED, workflow="intake", **detail):
        return session.SessionRecord(
            session_id="s", workflow=workflow, state=state, detail=detail,
            started="2026-10-03T10:00:00Z")

    entry = {"account": SET, "name": "n", "added": ["1"], "owned": ["2", "1"]}
    other = {"account": TOOLS, "name": "n", "added": ["3"]}
    assert inbox_join.outside([
        record(inbox_working=[entry], inbox_deleted=[other, "x", {"added": ["9"]}]),
        record(state=session.SessionState.ABANDONED, inbox_working=[{**entry, "added": ["8"]}]),
        record(workflow="other", inbox_working=[{**entry, "added": ["7"]}]),
    ]) == {SET: ("1", "2"), TOOLS: ("3",)}
