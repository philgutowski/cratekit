"""U113 on the native medium: each account playlist is its own INBOX playlist row, D1 applying.

The bridge suite's scenarios on the disposable database, and the rotation, which ages an
account playlist by its landing record, not its name."""

from __future__ import annotations

import shutil
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path

import pytest

from cratekit.acquire import match
from cratekit.cli import jobs as cli_jobs
from cratekit.core import config, jobs, preflight, rb_writer, session, tags, tree_registry
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import account_playlists, batch_name, missing_cli, native, rotate
from cratekit.intake import cli as intake_cli
from cratekit.sync import playlists
from tests import adopt_fixtures, cutover_fixtures
from tests import test_intake_land_native as land
from tests import test_intake_land_native as land_native
from tests._containers import synth_container
from tests.cli_drive import drive
from tests.test_config import valid_data
from tests.test_rb_writer_db import RECORDED_APP_VERSION

# The native landing suite's fixtures, bound so pytest finds them here.
_platform_seams = land_native._platform_seams
_release_process_locks = land_native._release_process_locks
acknowledged, library = land_native.acknowledged, land_native.library

DAY = date(2026, 10, 3)
RUN = "2026-10-03T101500Z-cd34"
PASS = missing_cli.synced_name(RUN)
BATCH = "2026-10-03 Tidal playlists"
#: The batch's INBOX playlist, the month at the end (U1162); its folder keeps ``BATCH``.
INBOX_BATCH = "Tidal playlists oct 26"


@pytest.fixture(autouse=True)
def pinned_day(monkeypatch):
    monkeypatch.setattr(batch_name, "today", lambda: DAY)
    # THE CALENDAR TOO (U1146), which a landing's twins read their year from.
    monkeypatch.setattr(batch_name, "calendar_today", lambda: DAY)


# The native landing suite's machine, its database built once and copied after

#: What a key's first build left in the database file, and what it answered.
_BUILT: dict[str, tuple[bytes, str | None]] = {}


def _templated(key: str, cfg: config.Config, build) -> str | None:
    """Build ``cfg``'s database once and copy its bytes after, unless a sidecar makes it more."""
    db = Path(cfg.library.db_path)
    if key in _BUILT:
        data, answer = _BUILT[key]
        db.write_bytes(data)
        return answer
    answer = build()
    if not list(db.parent.glob(f"{db.name}-*")):
        _BUILT[key] = (db.read_bytes(), answer)
    return answer


def _machine(library: Path, monkeypatch, **data) -> config.Config:
    """A set-up machine: a disposable database, the binding rows, the identity seams."""
    pinned = {"pinned_app_version": RECORDED_APP_VERSION, "validated_on": "2026-08-01"}
    resolved = config.from_dict(valid_data(library, rekordbox=pinned, **data))
    config.save(resolved)
    config.reset_cache()

    def build() -> None:
        adopt_fixtures.build(resolved, ())
        land._seed_binding_rows(resolved)
    _templated(f"machine {resolved.profile.name}", resolved, build)
    monkeypatch.setattr(
        preflight, "default_identity_provider", lambda: (lambda _path: resolved.library.volume_id))
    monkeypatch.setattr(preflight, "local_mount_points", lambda: ())
    return resolved


def _cut_over(cfg: config.Config) -> tuple[config.Config, str]:
    """The intake tree recorded native, anchored to a root folder: ``_cut_over_intake``'s."""
    made = lambda: cutover_fixtures.add_folder(cfg, land.DECLARED.intake.display)
    root_id = str(_templated(f"native {cfg.profile.name}", cfg, made))
    record = tree_registry.TreeRecord(
        tree_id=land.INTAKE, mode=tree_registry.Mode.DATABASE, cutover_on=land.TODAY,
        root_id=root_id, source=tree_registry.DerivationSource.TAXONOMY)
    tree_registry.write(cfg, tree_registry.Registry().with_record(record))
    return cfg, root_id


@pytest.fixture
def machine(library, monkeypatch):
    return _machine(library, monkeypatch)


@pytest.fixture
def native_library(acknowledged):
    """The acknowledged machine with its intake tree cut over. Answers (cfg, root id)."""
    return _cut_over(acknowledged)


@pytest.fixture(scope="session")
def silence(tmp_path_factory) -> Path:
    """One second of silence, made once: every test copies it and none writes it."""
    return synth_container(tmp_path_factory.mktemp("scratch"), ".flac")


def _stage(cfg: config.Config, silence: Path, title: str) -> Path:
    path = Path(cfg.paths.download_staging) / f"{title}.flac"
    shutil.copyfile(silence, path)
    assert tags.write_tags(path, {"title": title, "artist": "Probe", "genre": "Deep House"})
    return path


def swept(
        cfg: config.Config, listed: dict[str, tuple[str | None, tuple[str, ...]]], *,
        run_id: str = RUN, source_id: str = playlists.SOURCE_ID) -> None:
    """One job per playlist, ``id -> (account name, titles)``, queued as a sweep does and run."""
    def track(title: str) -> dict:
        return {"artist": "Probe", "title": title, "origin": match.TIDAL, "ref": f"tid-{title}"}
    with jobs.open_store() as store:
        queued = [
            intake_cli.queue_playlist(
                store, cfg, handler_key="intake.playlist", reference=playlist_id,
                tracks={f"tid-{title}": track(title) for title in titles}, run_id=run_id,
                source_id=source_id, name=name)
            for playlist_id, (name, titles) in listed.items()
        ]
    for job in queued:
        code, resumed = drive(cli_jobs.argv_for(job))
        assert code == int(ExitCode.OK), resumed
        assert resumed["data"]["state"] == str(jobs.JobState.SUCCEEDED), resumed


def _land(pass_name: str = PASS) -> list[str]:
    return ["intake", "land", "--pass", pass_name]


def _inbox(cfg: config.Config, root_id: str) -> dict[str, list[str]]:
    """Every live playlist under the intake root and its titles, but INBOX / Analyze (U166)."""
    rows = land._query(cfg, "SELECT ID, Name FROM djmdPlaylist WHERE ParentID = ? AND "
                  "rb_local_deleted = 0 AND Name != ? ORDER BY Seq", root_id, native.ANALYZE)
    held = land._query(cfg, "SELECT ID, Title FROM djmdContent")
    titles = {str(i): str(title) for i, title in held}
    return {str(name): [titles[m] for m in land._members(cfg, str(playlist_id))]
            for playlist_id, name in rows}


def _landed(cfg: config.Config) -> dict:
    code, acted, _refused = land._two_acts(_land())
    assert code == int(ExitCode.OK), acted
    return acted


def _staged(cfg: config.Config, silence: Path, *titles: str) -> None:
    for title in titles:
        _stage(cfg, silence, title)


def _written(acted: dict) -> list[dict]:
    return [item for item in acted["data"]["items"] if item["action"] == "playlist"]


def _left(acted: dict) -> list[dict]:
    return [w for w in acted["warnings"] if w["code"] == account_playlists.LEFT_OUT]


@contextmanager
def _opened(cfg: config.Config, **kwargs):
    handle = rb_writer.open_db(rb_writer.live_db_path(cfg), cfg=cfg, **kwargs)
    try:
        yield handle
    finally:
        rb_writer.close_db(handle)


def _made(cfg: config.Config, root_id: str, name: str) -> str:
    """A playlist of ``name`` made under INBOX before the landing, as a person makes one."""
    with _opened(cfg) as handle:
        made = handle.create_playlist(name, parent=handle.get_playlist(ID=root_id))
        handle.session.commit()
        return str(made.ID)


def _plans(cfg: config.Config, *days: date) -> list[rotate.RotationPlan]:
    """What the rotation would do on each of ``days``, planned on one handle."""
    with _opened(cfg) as handle:
        registry = tree_registry.read(cfg)
        return [
            rotate.plan_rotation(cfg, handle, declared=land.DECLARED, registry=registry, today=day)
            for day in days
        ]


def _actions(plan: rotate.RotationPlan) -> dict[str, str]:
    return {b.name: b.action for b in (*plan.moves, *plan.kept)}


# The scenarios the brief names, on this medium
def test_two_swept_playlists_land_as_two_playlist_rows_under_their_exact_names(
        native_library, silence):
    """A track both playlists brought in is a member of both, and one row."""
    cfg, root_id = native_library
    swept(cfg, {"pl-a": ("Sunset Warmup", ("One", "Two")), "pl-b": ("Deep Cuts", ("Three", "Two"))})
    _staged(cfg, silence, "One", "Two", "Three")
    acted = _landed(cfg)
    folder = land._music(cfg, BATCH)
    assert sorted(p.name for p in folder.iterdir()) == ["One.flac", "Three.flac", "Two.flac"]
    assert _inbox(cfg, root_id) == {
        "Sunset Warmup oct 26": ["One", "Two"], "Deep Cuts oct 26": ["Three", "Two"]
    }
    assert [(item["playlist"], item["account"], item["count"]) for item in _written(acted)] == [
        ("Sunset Warmup oct 26", "pl-a", 2), ("Deep Cuts oct 26", "pl-b", 2)
    ]
    assert acted["data"]["totals"]["memberships"] == 4
    assert len(land._query(cfg, "SELECT ID FROM djmdContent WHERE Title = 'Two'")) == 1


def test_a_second_landing_of_one_playlist_joins_the_one_it_has_whatever_the_month(
        native_library, silence, monkeypatch):
    """U1217: a pass that lists only the new track keeps the held one after it."""
    cfg, root_id = native_library
    swept(cfg, {"pl-a": ("Sunset Warmup", ("One",))})
    _stage(cfg, silence, "One")
    _landed(cfg)
    run = "2026-10-10T101500Z-ef56"
    swept(cfg, {"pl-a": ("Sunset Warmup", ("Two",))}, run_id=run)
    _stage(cfg, silence, "Two")
    monkeypatch.setattr(batch_name, "today", lambda: date(2026, 10, 10))
    code, acted, _ = land._two_acts(_land(missing_cli.synced_name(run)))
    assert code == int(ExitCode.OK), acted
    assert _inbox(cfg, root_id) == {"Sunset Warmup oct 26": ["Two", "One"]}
    # Nor does a landing in the next month make another.
    run = "2026-11-02T101500Z-ab12"
    swept(cfg, {"pl-a": ("Sunset Warmup", ("Three",))}, run_id=run)
    _stage(cfg, silence, "Three")
    monkeypatch.setattr(batch_name, "today", lambda: date(2026, 11, 2))
    code, acted, _ = land._two_acts(_land(missing_cli.synced_name(run)))
    assert code == int(ExitCode.OK), acted
    assert _inbox(cfg, root_id) == {"Sunset Warmup oct 26": ["Three", "Two", "One"]}


def test_a_file_no_account_playlist_claimed_stays_in_the_batch_playlist(native_library, silence):
    cfg, root_id = native_library
    swept(cfg, {"pl-a": ("Sunset Warmup", ("One",))})
    swept(cfg, {"favorites": (None, ("Hearted",))}, source_id=intake_cli.FAVORITES_SOURCE_ID)
    _staged(cfg, silence, "One", "Hearted")
    acted = _landed(cfg)
    batch = "Tidal playlists and Favorites oct 26"
    assert _inbox(cfg, root_id) == {batch: ["Hearted"], "Sunset Warmup oct 26": ["One"]}
    (warning,) = [w for w in acted["warnings"] if w["code"] == "rows-await-analysis"]
    # U166: the warning names the one playlist the visit selects, holding every row, not the two.
    assert f"the {land.DECLARED.intake.display} / {native.ANALYZE} playlist" in warning["message"]
    assert batch not in warning["message"] and "Sunset Warmup" not in warning["message"]


def test_a_job_queued_with_no_name_lands_in_the_batch_playlist_as_before(native_library, silence):
    cfg, root_id = native_library
    swept(cfg, {"pl-a": (None, ("One",))})
    _stage(cfg, silence, "One")
    acted = _landed(cfg)
    assert _inbox(cfg, root_id) == {INBOX_BATCH: ["One"]}
    assert [item["playlist"] for item in _written(acted)] == [INBOX_BATCH]


def test_a_name_inbox_came_to_hold_after_the_plan_is_refused_and_nothing_is_written(
        native_library, silence, monkeypatch):
    cfg, root_id = native_library
    swept(cfg, {"pl-a": ("Sunset Warmup", ("One",))})
    _stage(cfg, silence, "One")
    # That name sits under INBOX, so only the engine's check stops a second playlist of it.
    _made(cfg, root_id, "Sunset Warmup oct 26")
    chosen = account_playlists.named
    monkeypatch.setattr(
        account_playlists, "named", lambda claimed, held, batch: chosen(claimed, (), batch=batch))
    # THE REHEARSAL REFUSES IT FIRST (U1119: the new playlist pushes that one
    # down, a change), and the live apply then has no equal rehearsal.
    rehearsed, said = drive([*_land(), "--rehearse", "--if-required"])
    assert said["cause"]["reason"] == "decision-stale", said
    code, acted, _ = land._two_acts(_land())
    assert code != int(ExitCode.OK), acted
    assert acted["cause"]["reason"] == "rehearsal-required", acted
    assert "nothing was moved or written" in acted["cause"]["message"]
    # Refused before the first move, so the landing can simply be run again.
    assert (Path(cfg.paths.download_staging) / "One.flac").is_file()
    assert land._query(cfg, "SELECT ID FROM djmdContent WHERE Title = 'One'") == []
    assert list(_inbox(cfg, root_id)) == ["Sunset Warmup oct 26"]


# The record, and the rotation ageing what the landing wrote
def test_the_record_names_each_account_playlist_by_identifier(native_library, silence):
    """And the rotation ages that playlist by its landing date, read off the record."""
    cfg, root_id = native_library
    swept(cfg, {"pl-a": ("Sunset Warmup", ("One",))})
    _stage(cfg, silence, "One")
    (written,) = _written(_landed(cfg))
    landings = [r for r in session.records(cfg) if native.INBOX_PLAYLISTS_KEY in r.detail]
    (record,) = landings
    assert record.detail[native.INBOX_PLAYLISTS_KEY] == [
        {"id": written["id"], "name": "Sunset Warmup oct 26", "account": "pl-a", "pass": PASS}
    ]
    # Every row went into the account playlist, so no batch playlist was written.
    assert native.BATCH_PLAYLIST_KEY not in record.detail
    landed = rotate.landings(cfg).by_id[written["id"]]
    (planned,) = _plans(cfg, landed + timedelta(days=cfg.reports.intake_stale_days + 1))
    (batch,) = [b for b in planned.moves if b.name == "Sunset Warmup oct 26"]
    assert batch.recognised_by == rotate.BY_RECORD
    assert batch.aged_from == rotate.AGED_FROM_RECORD
    assert batch.landed == landed
    assert batch.action == rotate.MOVE


def test_a_pass_batch_and_its_dated_playlists_move_together_and_stay_archived_together(
        native_library, silence):
    """U175, Phillip's answer 2 read flat: a pass's playlists age as one."""
    cfg, root_id = native_library
    swept(cfg, {"pl-a": ("Sunset Warmup", ("One",)), "pl-b": ("Deep Cuts", ("Two",))})
    _staged(cfg, silence, "One", "Two", "Loose")
    written = _written(_landed(cfg))[0]
    landed = rotate.landings(cfg).by_id[written["id"]]
    pass_playlists = {INBOX_BATCH, "Sunset Warmup oct 26", "Deep Cuts oct 26"}
    stale = cfg.reports.intake_stale_days
    # Every day from the landing to past staleness, the three are planned alike.
    days = [landed + timedelta(days=age) for age in range(0, stale + 2)]
    for age, plan in enumerate(_plans(cfg, *days)):
        planned = _actions(plan)
        assert set(planned) == pass_playlists, age
        assert len({planned[name] for name in pass_playlists}) == 1, (age, planned)
    (moving,) = _plans(cfg, landed + timedelta(days=stale + 1))
    assert set(_actions(moving).values()) == {rotate.MOVE}
    # Moved into Archive's year together, they go together on their 90th day (U1232).
    with _opened(cfg, require_closed=True) as handle:
        done = rotate.apply_rotation(
            cfg, handle, moving, declared=land.DECLARED, analysis_roots=[Path(cfg.library.root)])
    assert len(done.moved) == 3 and not pass_playlists & set(_inbox(cfg, root_id))
    before, after = _plans(cfg, landed + timedelta(days=89), landed + timedelta(days=90))
    aged = {one.name for one in before.removals if one.holder is None}
    assert not aged and {one.name for one in after.removals} == pass_playlists


def test_the_gate_screen_names_each_playlist_as_the_bridge_does(native_library, silence):
    cfg, root_id = native_library
    _made(cfg, root_id, "Sunset Warmup oct 26")
    swept(cfg, {"pl-a": ("Sunset Warmup", ("One",))})
    _staged(cfg, silence, "One", "Loose")
    shown = land_native._shown(_land())
    assert shown["account playlists"] == [
        "Sunset Warmup oct 26 2 (1 file(s)), the account's Sunset Warmup"
    ]
    assert shown["batch playlist holds"] == "1 file(s) no account playlist claimed"


def test_an_undated_playlist_from_before_u175_is_left_as_it_is(native_library, silence):
    """Phillip's answer 4: nothing INBOX already holds is renamed, and the landing still lands."""
    cfg, root_id = native_library
    before_id = _made(cfg, root_id, "Sunset Warmup")
    swept(cfg, {"pl-a": ("Sunset Warmup", ("One",))})
    _stage(cfg, silence, "One")
    _landed(cfg)
    assert _inbox(cfg, root_id) == {"Sunset Warmup": [], "Sunset Warmup oct 26": ["One"]}
    assert land._query(cfg, "SELECT Name FROM djmdPlaylist WHERE ID = ?", before_id) == [
        ("Sunset Warmup",)
    ]


def test_a_playlist_the_rotation_removed_never_takes_a_new_landings_tracks(native_library, silence):
    cfg, root_id = native_library
    gone_id = _made(cfg, root_id, "Sunset Warmup oct 26")
    # Soft removed, as rekordbox removes a playlist; the rotation removes none since U1120.
    land._execute(cfg, f"UPDATE djmdPlaylist SET {rb_writer.SOFT_DELETE_COLUMN} = 1 WHERE ID = ?",
             gone_id)
    swept(cfg, {"pl-a": ("Sunset Warmup", ("One",))})
    _stage(cfg, silence, "One")
    _landed(cfg)
    # A removed node holds no name, so the new live row takes it and the removed gains nothing.
    assert _inbox(cfg, root_id) == {"Sunset Warmup oct 26": ["One"]}
    assert land._members(cfg, gone_id) == []


# U128: the INBOX playlist mirrors the whole account playlist, owned rows too
def _owned(cfg: config.Config, silence: Path, titles: tuple[str, ...]) -> None:
    """Land ``titles`` first under a name of their own and no pass, so each is a row."""
    for title in titles:
        _stage(cfg, silence, title)
    code, acted, _ = land._two_acts(["intake", "land", "--name", "older batch"])
    assert code == int(ExitCode.OK), acted


def test_a_playlist_of_three_owned_and_two_new_lands_all_five_in_account_order(
        native_library, silence):
    """And an owned track in two account playlists is in both."""
    cfg, root_id = native_library
    _owned(cfg, silence, ("Held1", "Held2", "Held3"))
    swept(cfg, {
        "pl-a": ("Sunset Warmup", ("Held1", "New1", "Held2", "New2", "Held3")),
        "pl-b": ("Deep Cuts", ("New1", "Held1")),
    })
    _staged(cfg, silence, "New1", "New2")
    acted = _landed(cfg)
    inbox = _inbox(cfg, root_id)
    assert inbox["Sunset Warmup oct 26"] == ["Held1", "New1", "Held2", "New2", "Held3"]
    assert inbox["Deep Cuts oct 26"] == ["New1", "Held1"]
    # The owned rows are the library's own, never a second row for one file.
    assert len(land._query(cfg, "SELECT ID FROM djmdContent WHERE Title = 'Held1'")) == 1
    (written,) = [item for item in acted["data"]["items"] if item.get("account") == "pl-a"]
    assert written["count"] == 5
    assert not _left(acted)


def test_an_owned_track_whose_row_cannot_be_found_by_path_is_warned(native_library, silence):
    cfg, root_id = native_library
    # Under the music folder, so the sweep calls it owned, and never landed, so it has no row.
    loose = Path(cfg.library.root) / cfg.library.music_dir / "by hand"
    loose.mkdir(parents=True)
    _stage(cfg, silence, "Held1").rename(loose / "Held1.flac")
    swept(cfg, {"pl-a": ("Sunset Warmup", ("Held1", "New1"))})
    _stage(cfg, silence, "New1")
    acted = _landed(cfg)
    assert _inbox(cfg, root_id) == {"Sunset Warmup oct 26": ["New1"]}
    (warning,) = _left(acted)
    assert "Sunset Warmup oct 26 1. Probe - Held1" in warning["message"]
    assert account_playlists.NO_ROW in warning["message"]


def test_a_rerun_of_the_same_pass_adds_nothing_twice(native_library, silence, monkeypatch):
    cfg, root_id = native_library
    _owned(cfg, silence, ("Held1",))
    swept(cfg, {"pl-a": ("Sunset Warmup", ("Held1", "New1", "Late"))})
    _stage(cfg, silence, "New1")
    first = _landed(cfg)
    # Late never arrived the first time, so the first landing named it.
    (warning,) = _left(first)
    assert "Probe - Late" in warning["message"]
    # Nothing staged: the same pass again is a plan of nothing and writes nothing.
    code, again = drive(_land())
    assert code == int(ExitCode.OK), again
    assert again["outcome"] == "no_op", again
    # Late arrives and the same pass lands again: it joins the mirror (U1217).
    _stage(cfg, silence, "Late")
    later = _landed(cfg)
    inbox = _inbox(cfg, root_id)
    assert inbox["Sunset Warmup oct 26"] == ["Held1", "New1", "Late"]
    assert "Sunset Warmup oct 26 2" not in inbox
    assert not _left(later)


def test_another_pass_of_the_playlist_joins_it_with_its_own_list(native_library, silence):
    """U1217: the second pass's order first, and the track it no longer lists kept after."""
    cfg, root_id = native_library
    _owned(cfg, silence, ("Held1",))
    swept(cfg, {"pl-a": ("Sunset Warmup", ("Held1", "New1"))})
    _stage(cfg, silence, "New1")
    code, acted, refused = land._two_acts(_land())
    assert code == int(ExitCode.OK), acted
    assert refused["cause"]["detail"]["shown"]["account playlists"] == [
        "Sunset Warmup oct 26 (2 file(s), 1 already in the library), the account's Sunset Warmup"
    ]
    run = "2026-10-03T201500Z-ab78"
    swept(cfg, {"pl-a": ("Sunset Warmup", ("Held1", "New2"))}, run_id=run)
    _stage(cfg, silence, "New2")
    code, acted, _ = land._two_acts(_land(missing_cli.synced_name(run)))
    assert code == int(ExitCode.OK), acted
    assert _inbox(cfg, root_id)["Sunset Warmup oct 26"] == ["Held1", "New2", "New1"]
    assert "Sunset Warmup oct 26 2" not in _inbox(cfg, root_id)


def test_another_owned_row_is_another_plan():
    """The digest names each owned row, so an answer for one row is stale for another."""
    target = Path("/library/music/b/New1.flac")
    new = native.PlaylistMember(target=target)

    def planned(*members: native.PlaylistMember) -> dict:
        one = native.PlaylistPlan(name="Sunset Warmup", account="pl-a", members=members)
        return native._playlist_identity(one)
    first = planned(native.PlaylistMember(content_id="101"), new)
    assert first != planned(native.PlaylistMember(content_id="102"), new)
    assert first["members"] == ["row 101", str(target)]
    # A playlist of new files alone keeps the keys it had before U128.
    assert planned(new) == {"name": "Sunset Warmup", "account": "pl-a", "targets": [str(target)]}


def test_a_playlist_whose_only_file_is_unsupported_still_names_it_as_left():
    """A playlist dropped for holding nothing writable keeps its left rows, by its name."""
    target = Path("/library/music/b/Odd.xyz")
    member = account_playlists.Member(position=3, file=Path("Odd.xyz"), artist="Probe", title="Odd")
    row = native.RowPlan(
        source=Path("/staging/Odd.xyz"), target=target, action=native.UNSUPPORTED, title="Odd",
        folder_path=str(target), file_name=target.name, file_size=1, file_type=0, content_link=None)
    members = (native.PlaylistMember(target=target, member=member),)
    one = native.PlaylistPlan(name="Deep Cuts", account="pl-b", members=members)
    kept, dropped = native._supported_only([one], [row])
    assert kept == ()
    assert dropped == (("Deep Cuts", member.left(account_playlists.NOT_LANDED)),)
