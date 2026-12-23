"""R-2917: an account edit to an INBOX batch the same organize files away is taken first, and a
playlist whose batch left with an edit not taken is named and never removed. D1 applies."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import pytest

from cratekit.adopt import collection
from cratekit.core import active_taxonomy, rb_writer, tree_registry
from cratekit.core.cause import CratekitError, refuse
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import rotate, rotate_cli
from cratekit.modules.outbound import account, ledger, mirror, tidal_account
from cratekit.modules.outbound.service import ABSENT, PlaylistListing
from cratekit.organize import account_mirror, mirror_edits, rehearsed, rekordbox
from cratekit.organize import cli as organize_cli
from cratekit.organize.steps import LISTED, NOTHING, PLANNED, REFUSED, Area, planned_step
from tests import _rehearse_witness as witness
from tests.cli_drive import drive
from tests.test_organize_mirror_edits_u204 import BATCH_A, BATCH_B
from tests.test_organize_mirror_edits_u204 import _field_policies as _field_policies  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import _release_process_locks as _release_process_locks
from tests.test_organize_mirror_edits_u204 import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import configured as configured  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import library as library  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import world as world  # noqa: PLC0414
from tests.test_outbound_tidal_account import FakeClient, HTTPFailure, ObjectNotFound, no_sleep
from tests.test_outbound_workers import bind

OK = int(ExitCode.OK)
EDITS, ROTATE = mirror_edits.KIND, rekordbox.ROTATE
#: The day batch A, landed 2026-10-20, is past the threshold and batch B, 2026-10-31, is not.
AS_OF = "2026-11-20"
VERB = ["organize", "--only", ROTATE, "--only", EDITS, "--as-of", AS_OF]
A, B = f"INBOX {BATCH_A}", f"INBOX {BATCH_B}"


@pytest.fixture(autouse=True)
def _account(world, monkeypatch):
    bind(monkeypatch, world.account)


def _drive(argv: list[str]) -> tuple[int, dict]:
    collection.reset_cache()
    return drive(argv)


def _parent(world, playlist_id: str) -> str:
    ((found,),) = world.sql("SELECT ParentID FROM djmdPlaylist WHERE ID = ?", playlist_id)
    return str(found)


def _written_in_order(monkeypatch) -> list[str]:
    """The name of each engine write as it is entered, live or on a copy."""
    ran: list[str] = []
    for module, name, said in ((mirror_edits, "write", EDITS), (rotate, "apply_rotation", ROTATE)):
        real = getattr(module, name)

        def entered(*args, real=real, said=said, **kwargs):
            ran.append(said)
            return real(*args, **kwargs)

        monkeypatch.setattr(module, name, entered)
    return ran


def _rehearsed() -> dict:
    code, done = _drive([*VERB, "--rehearse"])
    assert code == OK, done
    return done["data"]["summary"]["rehearsal"]


def _approved() -> tuple[int, dict, dict]:
    """The live plan brought to its gate and approved: the code, the answer and what the gate showed."""
    code, asked = _drive(VERB)
    shown = asked["cause"]["detail"]["shown"]
    code, said = _drive(
        ["run", "decide", asked["run_id"], organize_cli.REKORDBOX_GATE, "approve",
         "--actor", "session", "--expect-digest", shown["digest"]]
    )
    assert code == OK, said
    code, applied = _drive(["--run", asked["run_id"], *VERB])
    return code, applied, shown


def _planned(world, only=(ROTATE, EDITS)) -> Area:
    return rekordbox.plan_area(
        world.cfg, None, gate=organize_cli.REKORDBOX_GATE, today=date.fromisoformat(AS_OF), labels=(),
        report=True, only=frozenset(only), shared=world.shared(),
    )


def _mirror_step(world):
    area, step, shared = world.plan()
    (inbox,) = [one for one in area.steps if one.key == f"{account_mirror.MIRROR}:INBOX"]
    return area, inbox, step, shared


# The edits first, live and rehearsed.


@pytest.mark.parametrize(
    ("put", "taken", "held"),
    [(("r2",), (), {"1", "2"}), ((), ("r1",), set()), (("r2",), ("r1",), {"2"})],
    ids=["joined", "taken-off", "one-of-each"],
)
def test_an_edit_to_a_batch_due_to_rotate_is_in_the_batch_after_one_organize(
        world, monkeypatch, put, taken, held):
    for one in put:
        world.put_in(A, one)
    for one in taken:
        world.take_off(A, one)
    ran = _written_in_order(monkeypatch)
    before = witness.live(world.cfg)

    kept = _rehearsed()

    assert list(kept["steps"]) == ran == [EDITS, ROTATE], (kept, ran)
    assert kept[rehearsed.NOT_REHEARSED] == [] and kept["steps"][ROTATE]["moved"] == 1
    assert witness.live(world.cfg) == before and witness.areas_left(world.cfg) == []

    ran.clear()
    code, applied, shown = _approved()
    assert code == OK, applied
    assert shown["rehearsal_verdict"]["verdict"] == "equal", shown
    assert ran == [EDITS, ROTATE]
    assert world.members(world.batch_a) == held
    assert _parent(world, world.batch_a) != str(world.inbox)
    # THE EDIT IS THE LIBRARY'S NOW, so the playlist goes as any filed batch's does.
    _area, inbox, step, _shared = _mirror_step(world)
    assert inbox.counts["remove playlist"] == 1 and step.state == NOTHING and step.items == []


def test_an_organize_with_no_edit_to_a_due_batch_plans_as_it_did(world):
    """No edit, and an edit to a batch the rotation keeps: the order, the digest and the wait as before."""
    declared = active_taxonomy.load(world.cfg)

    def alone() -> str:
        return rotate_cli.planned(world.cfg, declared, date.fromisoformat(AS_OF)).digest

    for state in (NOTHING, PLANNED):
        if state == PLANNED:
            world.take_off(B, "r2")
        area = _planned(world)
        assert [step.key for step in area.steps] == [ROTATE, EDITS]
        rotation, edited = area.steps
        assert rotation.state == PLANNED and edited.state == state
        assert rotation.digest == alone() and rotation.waits_on is None


def test_every_other_step_keeps_its_place_when_the_edits_go_first(world):
    world.put_in(A, "r2")
    kinds = tuple(kind for kind in rekordbox.STEPS if kind != rekordbox.INSPIRATION)
    area = _planned(world, kinds)
    assert [step.key for step in area.steps] == [
        rekordbox.ADOPT, EDITS, ROTATE, rekordbox.RECORD_LABELS, rekordbox.MIRROR_DOWNLOADS, rekordbox.YOURS
    ]
    # The rotation is planned for ``yours`` too, and is no step to wait there.
    area = _planned(world, (EDITS, rekordbox.YOURS))
    assert [step.key for step in area.steps] == [EDITS, rekordbox.YOURS]


def test_the_rotation_is_refused_when_the_edits_do_not_land(world, monkeypatch):
    """One joined and one taken off leave the count as it was, so the count alone would let it go."""
    world.put_in(A, "r2")
    world.take_off(A, "r1")
    _rehearsed()

    def failing(*_args, **_kwargs):
        raise refuse("tree-unconverged", "the tree is latched", origin=("test",))

    monkeypatch.setattr(mirror_edits, "write", failing)
    code, applied, _shown = _approved()
    assert code != OK and applied["cause"]["reason"] == "tree-unconverged", applied
    assert _parent(world, world.batch_a) == str(world.inbox)
    assert world.members(world.batch_a) == {"1"}
    steps = {one["step"]: one for one in applied["cause"]["detail"]["organize"]["summary"]["areas"]["rekordbox"]["steps"]}
    assert "which did not land" in steps[ROTATE]["failed"]["message"]
    # And the next run takes the edit and files the batch.
    assert [step.key for step in _planned(world).steps] == [EDITS, ROTATE]


def test_a_rehearsal_holds_back_the_step_that_waits_on_one_refused_there(world):
    def stale(_cfg):
        raise refuse("decision-stale", "moved", origin=("test",))

    ran: list[str] = []
    steps = [
        planned_step(key, key, True, "", apply=lambda _step: {}, rehearse=rehearse)
        for key, rehearse in (("a", lambda _cfg: {}), ("b", stale), ("c", lambda _cfg: ran.append("c") or {}))
    ]
    steps[2].waits_on = steps[1]
    kept = rehearsed.rehearse(Area(name=rekordbox.AREA, steps=steps, only=None), world.cfg, "a-run")
    assert kept["steps"] == {"a": {}, "b": {"written": 0}, "c": {"written": 0}} and ran == []
    assert len(kept[rehearsed.NOT_REHEARSED]) == 2


def test_an_edit_that_writes_a_file_beside_a_join_is_named_and_the_join_is_rehearsed(world):
    world.put_in(A, "r2")
    world.take_off("Deep House Low", "r1")
    world.put_in("Tech House Med", "r1")
    files = {one: path.read_bytes() for one, path in world.files.items()}

    kept = _rehearsed()

    assert kept["steps"][EDITS]["planned again"] == 2 and kept["steps"][EDITS]["written"] == 1, kept
    assert kept["steps"][ROTATE]["moved"] == 1
    (left,) = kept[rehearsed.NOT_REHEARSED]
    assert mirror_edits.PARTLY_WRITTEN in left
    assert {one: path.read_bytes() for one, path in world.files.items()} == files
    code, applied, shown = _approved()
    assert code == OK, applied
    assert shown["rehearsal_verdict"]["verdict"] == "equal" and shown[rehearsed.NOT_REHEARSED] == [left]
    assert world.members(world.batch_a) == {"1", "2"}
    assert world.places("1") == {("Tech House", "Med")}


def test_a_membership_rekordbox_marks_removed_is_not_counted(world):
    handle = rb_writer.open_db(world.db, unlock=False, cfg=world.cfg)
    try:
        batch = handle.get_playlist(ID=world.batch_a)
        handle.add_to_playlist(batch, "2").rb_local_deleted = 1
        handle.session.commit()
    finally:
        rb_writer.close_db(handle)
    world.take_off(A, "r1")
    edited, rotation = _planned(world).steps
    assert edited.rows_after == {str(world.batch_a): 0}
    edited.applied = edited.apply()
    assert rotation.apply()["moved"] == 1


def test_a_track_the_batch_holds_twice_is_counted_as_the_rotation_counts_it(world):
    handle = rb_writer.open_db(world.db, unlock=False, cfg=world.cfg)
    try:
        batch = handle.get_playlist(ID=world.batch_a)
        for content_id in ("1", "2"):
            handle.add_to_playlist(batch, content_id)
        handle.session.commit()
    finally:
        rb_writer.close_db(handle)
    world.put_in(A, "r2")
    world.run_all()
    world.take_off(A, "r1")
    area = _planned(world)
    edited, rotation = area.steps
    assert edited.rows_after == {str(world.batch_a): 1}
    (move,) = [one for one in rotation.items if one.get("action") == rotate.MOVE]
    assert move["tracks"] == 1
    edited.applied = edited.apply()
    assert rotation.apply()["moved"] == 1


def test_an_edit_the_library_cannot_take_is_named_and_its_playlist_kept(world):
    """A track the library lacks: queued, held, the batch filed away, and the playlist left."""
    world.put_in(A, "r3")
    _rehearsed()
    code, applied, _shown = _approved()
    assert code == OK, applied
    assert _parent(world, world.batch_a) != str(world.inbox)
    area, inbox, _step, _shared = _mirror_step(world)
    assert inbox.counts["remove playlist"] == 0 and area.deletes == []
    assert "Artist of r3 - Title of r3" in inbox.detail


# A batch filed away with an edit not taken: named, and its playlist never removed.


@pytest.mark.parametrize(
    ("put", "taken", "said"),
    [
        (("r2",), (), "1 track(s) were put in it on the account (Artist of r2 - Title of r2)"),
        ((), ("r1",), "1 track(s) were taken off it on the account"),
        (("r2",), ("r1",), "Artist of r2 - Title of r2) and 1 track(s) were taken off it"),
    ],
    ids=["put", "taken-off", "both"],
)
def test_a_playlist_holding_an_edit_not_taken_is_named_and_not_removed(world, put, taken, said):
    for one in put:
        world.put_in(A, one)
    for one in taken:
        world.take_off(A, one)
    now = world.held(A)
    world.into_old(world.batch_a)
    for _run in range(2):
        area, inbox, step, shared = _mirror_step(world)
        assert inbox.state == NOTHING and inbox.counts["remove playlist"] == 0 and area.deletes == []
        assert said in inbox.detail and "delete this playlist on the account" in inbox.detail
        assert any(said in one["playlist"] for one in inbox.items if one.get("action") == mirror.LEFT)
        # THE EDITS STEP AND THE AREA'S FACT NAME IT TOO, never "nothing was changed".
        (named,) = step.items
        assert step.state == NOTHING and named["playlist"] == A and said in named["why"]
        assert "1 edit(s) named and not taken" in step.detail
        assert area.facts[account_mirror.EDITS_FACT].startswith("1 playlist(s) with no batch in INBOX any more")
        world.run_all()
        assert world.held(A) == now and world.members(world.batch_a) == {"1"}
    # UNDONE ON THE ACCOUNT, it goes as any other.
    for one in put:
        world.take_off(A, one)
    for one in taken:
        world.put_in(A, one)
    area, inbox, step, _shared = _mirror_step(world)
    assert inbox.counts["remove playlist"] == 1 and step.items == [] and len(area.deletes) == 1


def test_a_filed_batch_with_no_edit_is_removed_as_before_and_read_once(world, monkeypatch):
    world.into_old(world.batch_a)
    gone = world.remote(A)
    asked: list[str] = []
    real = world.account.playlist_listing
    monkeypatch.setattr(world.account, "playlist_listing", lambda one, **_doubts: asked.append(one) or real(one))
    area, inbox, step, _shared = _mirror_step(world)
    assert inbox.counts["remove playlist"] == 1 and asked.count(gone) == 1
    assert step.items == [] and "no mirrored playlist was changed" in step.detail
    inbox.apply()
    assert gone not in ledger.mirror_playlist_ids(world.cfg)


@pytest.mark.parametrize("placed", [True, False], ids=["in-its-folder", "moved-out"])
def test_a_playlist_that_could_not_be_read_is_kept_wherever_it_is(world, monkeypatch, placed):
    """An outage and a timeout carry the reason a deleted playlist does, and are no evidence of one."""
    world.put_in(A, "r2")
    world.into_old(world.batch_a)
    gone, real = world.remote(A), world.account.playlist_listing
    if not placed:
        world.account.placed.pop(gone)

    def listing(one, **_doubts):
        if one == gone:
            raise account.provider_failure(TimeoutError("no answer"), "open the playlist")
        return real(one)

    monkeypatch.setattr(world.account, "playlist_listing", listing)
    area, inbox, step, _shared = _mirror_step(world)
    assert inbox.counts["remove playlist"] == 0 and area.deletes == []
    assert "whether it holds an edit is not known" in inbox.detail and "no answer" in inbox.detail
    assert [one["playlist"] for one in step.items] == [A]


@pytest.mark.parametrize("placed", [True, False], ids=["in-its-folder", "out-of-it"])
def test_a_playlist_the_account_answers_it_does_not_have_is_forgotten(world, placed):
    world.into_old(world.batch_a)
    gone = world.remote(A)
    world.account.playlists.pop(gone)
    if not placed:
        world.account.placed.pop(gone)
    _area, inbox, step, _shared = _mirror_step(world)
    assert inbox.counts["remove playlist"] == 1 and step.items == []


def test_a_playlist_moved_out_of_its_folder_and_emptied_is_kept(world):
    world.take_off(A, "r1")
    world.into_old(world.batch_a)
    world.account.placed.pop(world.remote(A))
    _area, inbox, _step, _shared = _mirror_step(world)
    assert inbox.counts["remove playlist"] == 0 and "1 track(s) were taken off it" in inbox.detail


@pytest.mark.parametrize(
    ("failure", "marked"),
    [
        (ObjectNotFound("p"), True), (HTTPFailure(404), True), (HTTPFailure(503), False),
        (TimeoutError("timed out"), False), (ConnectionError("no route to /playlists/a404b"), False),
    ],
    ids=["not-found", "404", "503", "timeout", "digits-in-the-address"],
)
def test_the_adapter_marks_a_playlist_absent_only_on_the_providers_answer(
        failure, marked):
    client = FakeClient()

    def playlist(_playlist_id):
        raise failure

    client.playlist = playlist
    with pytest.raises(CratekitError) as caught:
        tidal_account.TidalAccount(client, sleep=no_sleep).playlist_listing("p")
    cause = caught.value.cause
    assert cause.reason == "unavailable-transient"
    assert (cause.detail.get("problem") == ABSENT) is marked


def test_a_playlist_still_in_inbox_or_in_a_folder_that_keeps_its_own_is_not_left_behind():
    entry = _entry("a")
    recorded = ledger.MirrorFolder(name="f", folder_id="f", playlists={"one": entry, "two": entry})
    folder = mirror.Folder(name="f", playlists=(), retire=True, present=frozenset({"one"}))
    assert mirror.departed(folder, recorded) == (("two", entry),)
    assert mirror.departed(replace(folder, retire=False), recorded) == ()
    assert mirror.departed(folder, None) == ()


def test_a_batch_is_held_while_the_step_that_would_take_its_edit_is_refused(world, monkeypatch):
    """A genre edit's calibration refuses the whole edits step, an INBOX edit's with it."""
    from cratekit.write import metadata_cli

    def broken(_cfg):
        raise refuse("tree-unconverged", "the calibration cannot be read", origin=("test",))

    monkeypatch.setattr(metadata_cli, "load_vocal_threshold", broken)
    world.take_off("Deep House Low", "r1")
    world.put_in("Tech House Med", "r1")
    # AN EDIT TO A BATCH IT KEEPS HOLDS NOTHING.
    world.take_off(B, "r2")
    rotation, edited = _planned(world).steps
    assert (rotation.key, rotation.state) == (ROTATE, PLANNED) and edited.state == REFUSED
    world.put_in(A, "r2")
    rotation, edited = _planned(world).steps
    assert (rotation.key, rotation.state) == (ROTATE, LISTED) and rotation.apply is None
    assert f"{BATCH_A} would be filed away with an edit" in rotation.detail
    assert edited.key == EDITS and edited.state == REFUSED


def test_a_batch_is_held_when_the_edits_cannot_be_planned(world, monkeypatch):
    def broken(*_args, **_kwargs):
        raise refuse("tree-unconverged", "the tree cannot be read", origin=("test",))

    monkeypatch.setattr(mirror_edits, "plan", broken)
    world.put_in(A, "r2")
    rotation, edited = _planned(world).steps
    assert (rotation.key, rotation.state) == (ROTATE, LISTED) and edited.state == REFUSED


def test_a_playlist_moved_out_of_its_folder_with_an_edit_is_kept(world):
    world.put_in(A, "r2")
    world.into_old(world.batch_a)
    world.account.placed.pop(world.remote(A))
    _area, inbox, _step, _shared = _mirror_step(world)
    assert inbox.counts["remove playlist"] == 0 and "Artist of r2" in inbox.detail


def _entry(agreed) -> ledger.MirrorPlaylist:
    return ledger.MirrorPlaylist(
        name=A, remote_id="p", refused=frozenset(), agreed=None if agreed is None else frozenset(agreed)
    )


def _listing(names: str, *, listed: int | None = None, declared: int | None) -> PlaylistListing:
    return PlaylistListing(
        names={one: (one.upper(), "T") for one in names},
        listed=len(names) if listed is None else listed, declared=declared,
    )


@pytest.mark.parametrize(
    ("agreed", "listing", "said"),
    [
        ("ab", _listing("ab", declared=2), ""),
        # A track the provider counts and does not list is the one the listing lacks.
        ("ab", _listing("a", declared=2), ""),
        ("ab", _listing("ab", declared=3), "does not list every track"),
        ("ab", _listing("ab", declared=None), "does not list every track"),
        ("abc", _listing("a", declared=2), "1 track(s) were taken off"),
        ("a", _listing("ac", declared=2), "1 track(s) were put in it on the account (C - T)"),
        # A repeat is counted and is no other track, and a count told too low is no removal.
        ("ab", _listing("ab", listed=3, declared=3), ""),
        ("ab", _listing("ab", declared=1), ""),
        (None, _listing("ab", declared=2), "no snapshot says"),
    ],
)
def test_an_edit_is_told_by_the_snapshot(agreed, listing, said):
    found = mirror.untaken(_entry(agreed), listing)
    assert (found == "") if not said else (said in found)


def test_the_plan_under_the_rotation_counts_only_the_playlists_named(world):
    declared = active_taxonomy.load(world.cfg)
    plan = rotate_cli.planned(world.cfg, declared, date.fromisoformat(AS_OF))
    assert rotate.holding(plan, {}) == plan
    held = rotate.holding(plan, {world.batch_a: 7, world.batch_b: 9, "other": 3})
    assert [one.tracks for one in held.moves] == [7] and [one.tracks for one in held.kept] == [9]
    assert held.digest != plan.digest


def test_a_write_with_no_file_half_refuses_a_favourite(world):
    """Only a peak move and an INBOX change are admitted on a copy; a favourite is neither."""
    from cratekit.modules.outbound import mirror_edits as edits

    change = mirror_edits.Change("1", "r1", edits.FAVOURITE, "t", tree=edits.FAVORITES)
    declared = active_taxonomy.load(world.cfg)
    with pytest.raises(ValueError, match="INBOX joins and leaves"):
        mirror_edits.write(
            world.cfg, None, mirror_edits.Planned(changes=(change,)), tree_id=declared.tree.id,
            registry=tree_registry.read(world.cfg), files=False,
        )


def test_the_refusal_of_a_waiting_step_names_both(world):
    from cratekit.organize.steps import held_back

    first, second = (planned_step(key, key.upper(), True, "", apply=lambda _step: {}) for key in "ab")
    second.waits_on = first
    found = held_back(second)
    assert isinstance(found, CratekitError)
    assert "'B' was planned to run after 'A', which did not land" in found.cause.message


def test_a_playlist_whose_batch_left_is_not_removed_on_a_stale_listing():
    """R-2939. What it lacks reads as withheld there, so a track put on since would go with it."""
    entry = _entry(frozenset({"r1", "r2"}))
    listing = PlaylistListing(names={"r1": ("Probe", "One")}, listed=1, declared=2)
    assert mirror.left_behind("two", "INBOX", entry, lambda _one: listing) == ""
    line = mirror.left_behind("two", "INBOX", entry, lambda _one: replace(listing, stale=True))
    assert "declares 2 track(s) and served 1" in line and "run crate organize again" in line
    assert "delete this playlist" not in line
