"""U219: a resort after a genre sub is added writes only under the genre tree (R-789, R-746).

Expected values come from the brief or the fixture's database, never the code under test.
"""

from __future__ import annotations

import contextlib
import dataclasses
import io
import json
import shlex
import sqlite3
from datetime import date
from pathlib import Path

import pytest

from cratekit import cli
from cratekit.cli import output
from cratekit.core import (
    config,
    convergence,
    jobs,
    preflight,
    rb_writer,
    session,
    taxonomy,
    tree_registry,
)
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.modules.tools import backup_alone
from cratekit.write import rebuild, routing_cli
from tests import _rehearse_witness as witness
from tests.cli_drive import approve_and_queue, approved_not_run
from tests.test_config import valid_data
from tests.test_rb_writer_db import RECORDED_APP_VERSION, _build_disposable_database
from tests.test_restore import _refusal

GENRE_TREE = "BY GENRE + ENERGY"
INTAKE = "INBOX"
BATCH = "a landed batch"
BUCKET_FOLDER = "Minimal / Deep Tech"
GENRE_SUB = "Rominimal"

#: Two files tagged with the genre sub's one source, filing into their band and the sub.
FIRST = "Puls One.flac"
SECOND = "Puls Two.flac"


def _exited(result: tuple[int, dict], expected: ExitCode = ExitCode.OK) -> dict:
    """The envelope of a drive that exited ``expected``, OK unless told otherwise."""
    code, envelope = result
    assert code == int(expected), envelope
    return envelope


@pytest.fixture
def library(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "library"
    (root / "db").mkdir(parents=True)
    (root / "Music").mkdir(parents=True)
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(root))
    monkeypatch.setenv(config.ENV_CONFIG_DIR, str(tmp_path / "config"))
    return root


@pytest.fixture
def configured(library) -> config.Config:
    cfg = config.from_dict(
        valid_data(
            library,
            profile={"name": "full"},
            rekordbox={"pinned_app_version": RECORDED_APP_VERSION, "validated_on": "2026-08-01"},
        )
    )
    config.save(cfg)
    config.reset_cache()
    return cfg


@pytest.fixture(autouse=True)
def _platform_seams(monkeypatch):
    """The machine facts a temporary library cannot speak for, as the sibling suites patch them."""
    from pyrekordbox.db6 import database as binding

    monkeypatch.setattr(rb_writer, "rekordbox_running", lambda: False)
    monkeypatch.setattr(rb_writer, "rekordbox_agent_running", lambda: False)
    monkeypatch.setattr(binding, "get_rekordbox_pid", lambda *args, **kwargs: 0)
    monkeypatch.setattr(rb_writer, "read_installed_app_version", lambda **_: RECORDED_APP_VERSION)
    monkeypatch.setattr(
        rb_writer,
        "read_rekordbox_settings",
        lambda *args, **kwargs: {rb_writer.LIBRARY_SYNC_SETTING: 0},
    )
    monkeypatch.setattr(preflight, "local_mount_points", lambda: ())


@pytest.fixture(autouse=True)
def _release_process_locks():
    yield
    session._HELD.clear()


def _music(cfg: config.Config) -> Path:
    return Path(cfg.library.root) / "Music"


@contextlib.contextmanager
def _handle(cfg: config.Config):
    handle = rb_writer.open_db(Path(cfg.library.db_path), unlock=False, cfg=cfg)
    try:
        yield handle
    finally:
        rb_writer.close_db(handle)


@pytest.fixture
def tagged(configured, monkeypatch) -> config.Config:
    """Both files read as Rominimal at one energy, through ``declared_membership``'s seam."""
    for name in (FIRST, SECOND):
        (_music(configured) / name).write_bytes(b"")

    def readings(music: Path):
        return [
            rebuild.Truth(location=str(music / name), genre=GENRE_SUB, energy=5)
            for name in (FIRST, SECOND)
        ]

    monkeypatch.setattr(rebuild, "library_truth", readings)
    return configured


@pytest.fixture
def both_native(tagged, monkeypatch) -> dict[str, str]:
    """A disposable database, BOTH trees cut over (R-746): an empty genre root, one landed batch."""
    monkeypatch.setattr(
        preflight,
        "default_identity_provider",
        lambda: (lambda _path: tagged.library.volume_id),
    )
    path = Path(tagged.library.db_path)
    _build_disposable_database(path)
    with contextlib.closing(sqlite3.connect(path)) as conn:
        for content_id, name in (("1", FIRST), ("2", SECOND)):
            conn.execute(
                "UPDATE djmdContent SET FolderPath = ?, rb_local_deleted = 0 WHERE ID = ?",
                (str(_music(tagged) / name), content_id),
            )
        conn.commit()
    handle = rb_writer.open_db(path, unlock=False, cfg=tagged)
    try:
        genre_root = rb_writer.ensure_folder(handle, GENRE_TREE)
        intake_root = rb_writer.ensure_folder(handle, INTAKE)
        batch = rb_writer.ensure_playlist(handle, BATCH, intake_root)
        rb_writer.add_memberships(handle, batch, ["1", "2"])
        handle.session.commit()
        roots = {"genre": str(genre_root.ID), "intake": str(intake_root.ID)}
    finally:
        rb_writer.close_db(handle)
    declared = taxonomy.default_taxonomy()
    tree_registry.write(
        tagged,
        tree_registry.Registry(
            tuple(
                tree_registry.TreeRecord(
                    tree_id=tree_id,
                    mode=tree_registry.Mode.DATABASE,
                    cutover_on=date(2026, 8, 1),
                    root_id=root_id,
                    source=tree_registry.DerivationSource.TAXONOMY,
                )
                for tree_id, root_id in (
                    (declared.tree.id, roots["genre"]),
                    (declared.intake.id, roots["intake"]),
                )
            )
        ),
    )
    session.record_acknowledgment(tagged, terminal=lambda: True)
    return roots


def _drive(argv: list[str]) -> tuple[int, dict]:
    out, err = io.StringIO(), io.StringIO()
    code = cli.run(["--output", "json", *argv], stdout=out, stderr=err)
    assert out.getvalue().strip(), f"the verb printed nothing: {err.getvalue()}"
    document = json.loads(out.getvalue())
    assert output.envelope_problems(document) == [], document
    return code, document


def _below(cfg: config.Config, root_id: str) -> dict[str, set[str]]:
    """Every node under a root by path, with its rows, read with sqlite past the engine's depth."""
    with contextlib.closing(sqlite3.connect(Path(cfg.library.db_path))) as conn:
        found: dict[str, set[str]] = {}
        pending = [(root_id, "")]
        while pending:
            parent, prefix = pending.pop()
            for node_id, name in conn.execute(
                "SELECT ID, Name FROM djmdPlaylist WHERE ParentID = ? "
                "AND COALESCE(rb_local_deleted, 0) = 0",
                (parent,),
            ).fetchall():
                path = f"{prefix}{name}"
                found[path] = {
                    str(row[0])
                    for row in conn.execute(
                        "SELECT ContentID FROM djmdSongPlaylist WHERE PlaylistID = ? "
                        "AND COALESCE(rb_local_deleted, 0) = 0",
                        (node_id,),
                    ).fetchall()
                }
                pending.append((str(node_id), f"{path} / "))
        return found


GATE = "route.resort.apply"


def _resort() -> tuple[int, dict]:
    """Approve the plan, queue the resort and drive its job, as the engine would."""
    run_id, job_id = approve_and_queue(["route", "resort"], GATE, rehearse=True)
    return _drive(["--run", run_id, "route", "resort", "--job", job_id])


def _offered() -> dict:
    """The refusal the first ask ends in, which carries the plan it showed."""
    refused = _exited(_drive(["route", "resort"]), ExitCode.DECISION_REQUIRED)
    assert refused["cause"]["detail"]["gate"] == GATE
    return refused


def _decide(run_id: str, option: str) -> None:
    _exited(_drive(["run", "decide", run_id, GATE, option, "--actor", "a-person"]))


def test_a_resort_after_a_genre_sub_writes_nothing_under_the_intake_root(both_native):
    """Sitting 61 in one test: INBOX gains nothing, the genre tree gains the sub."""
    cfg = config.load()
    before = _below(cfg, both_native["intake"])
    assert before == {BATCH: {"1", "2"}}, before

    _exited(_resort())

    assert _below(cfg, both_native["intake"]) == before, "the resort wrote under INBOX"
    genre = _below(cfg, both_native["genre"])
    assert genre[f"{BUCKET_FOLDER} / {GENRE_SUB}"] == {"1", "2"}, genre


def test_the_gate_shows_every_add_and_only_the_routing_trees(both_native):
    """The brief's "the gate shows the adds": both bands and the genre sub, by file."""
    cfg = config.load()
    shown = _offered()["cause"]["detail"]["shown"]
    music = _music(cfg)
    expected = sorted(
        (BUCKET_FOLDER, playlist, str(music / name))
        for playlist in ("Med Energy", GENRE_SUB)
        for name in (FIRST, SECOND)
    )
    assert sorted((row["folder"], row["playlist"], row["path"]) for row in shown["items"]) == (
        expected
    ), shown
    assert {row["tree"] for row in shown["items"]} == {taxonomy.default_taxonomy().tree.id}
    assert shown["adds"] == 4 and shown["count"] == 4, shown
    assert any("INBOX" in line for line in shown["left alone"]), "INBOX left alone unsaid"
    assert _below(cfg, both_native["genre"]) == {}, "asking wrote something"


def test_the_digest_is_the_same_over_one_unchanged_library(both_native):
    """The rehearsal rule compares two digests, so two asks over one library agree."""
    first = _offered()["cause"]["detail"]["shown"]["digest"]
    second = _offered()["cause"]["detail"]["shown"]["digest"]
    assert first == second


def test_an_abort_queues_nothing_and_writes_nothing(both_native):
    cfg = config.load()
    run_id = _offered()["run_id"]
    _decide(run_id, "abort")
    declined = _exited(_drive(["--run", run_id, "route", "resort"]))
    assert declined["data"]["job_id"] == ""
    assert declined["data"]["state"] == "declined"
    assert _below(cfg, both_native["genre"]) == {}


def test_a_resort_with_no_change_plans_nothing_and_queues_nothing(both_native):
    """The second resort over a library the first one filed asks over nothing."""
    _exited(_resort())
    shown = _offered()["cause"]["detail"]["shown"]
    assert shown["items"] == [] and shown["adds"] == 0, shown
    run_id = _offered()["run_id"]
    _decide(run_id, "apply")
    again = _exited(_drive(["--run", run_id, "route", "resort"]))
    assert again["data"]["job_id"] == "", "a resort with nothing to add queued a job"
    assert again["data"]["state"] == "nothing-to-add"


def test_an_approved_resort_says_it_is_only_queued_and_the_old_job_refuses(both_native):
    """U1213: the warning names the run's own command, and a plan another run wrote refuses by name."""
    cfg = config.load()
    _run_a, old = approve_and_queue(["route", "resort"], GATE, rehearse=True)
    run_id = _offered()["run_id"]
    _decide(run_id, "apply")
    queued = _exited(_drive(["--run", run_id, "route", "resort"]))
    new = queued["data"]["job_id"]
    command = f"crate --run {run_id} route resort --job {new}"
    (warning,) = [one for one in queued["warnings"] if one["code"] == "approved-not-run"]
    assert "nothing is written yet" in warning["message"], warning
    assert warning["message"].endswith(command), warning
    by_job = {shlex.split(one["command"])[-1]: one["command"] for one in approved_not_run()}
    assert set(by_job) == {old, new} and by_job[new] == command

    _exited(_drive(shlex.split(by_job[new])[1:]))
    after = _below(cfg, both_native["genre"])
    assert after, "the resort wrote nothing, so the old job has nothing to repeat"
    code, refused = _drive(shlex.split(by_job[old])[1:])
    assert code != int(ExitCode.OK) and "resort-plan-stale" in json.dumps(refused), refused
    assert _below(cfg, both_native["genre"]) == after
    assert approved_not_run() == []


def _split(first: str, second: str):
    """Readings that tag the first file ``first`` and the second ``second``."""

    def readings(music: Path):
        return [
            rebuild.Truth(location=str(music / FIRST), genre=first, energy=5),
            rebuild.Truth(location=str(music / SECOND), genre=second, energy=5),
        ]

    return readings


@pytest.mark.parametrize(
    "approved_over, worked_over",
    [
        # The same two files, retagged to a genre the sub does not take.
        pytest.param((GENRE_SUB, GENRE_SUB), ("Minimal", "Minimal"), id="the library moved"),
        # Same count, same destinations, different files: the check reads the path.
        pytest.param((GENRE_SUB, "Minimal"), ("Minimal", GENRE_SUB), id="two files swapped"),
    ],
)
def test_a_library_that_moved_after_the_gate_refuses_before_writing(
    both_native, monkeypatch, approved_over, worked_over
):
    """The approved adds are what the worker may write, and nothing else."""
    cfg = config.load()
    monkeypatch.setattr(rebuild, "library_truth", _split(*approved_over))
    run_id, job_id = approve_and_queue(["route", "resort"], GATE, rehearse=True)
    monkeypatch.setattr(rebuild, "library_truth", _split(*worked_over))
    code, refused = _drive(["--run", run_id, "route", "resort", "--job", job_id])
    assert code != int(ExitCode.OK), refused
    assert "resort-plan-stale" in json.dumps(refused), refused
    assert _below(cfg, both_native["genre"]) == {}, "the worker wrote a plan nobody approved"


def test_a_resort_beside_a_backup_of_the_database_is_refused_and_runs_after(both_native):
    """U1237: it writes with the rebuild's engine and is no recovery."""
    cfg = config.load()
    run_id, job_id = approve_and_queue(["route", "resort"], GATE, rehearse=True)
    job = ["--run", run_id, "route", "resort", "--job", job_id]
    with backup_alone.held(cfg, job_id="job-9"):
        code, refused = _drive(job)
        assert code != int(ExitCode.OK), refused
        inner = refused["cause"]["inner"]
        assert (inner["reason"], inner["detail"]["job_id"]) == ("database-backup-running", "job-9")
        assert _below(cfg, both_native["genre"]) == {}, "the resort wrote beside a backup"
    _exited(_resort())
    assert _below(cfg, both_native["genre"])


def test_an_answer_over_one_database_file_does_not_approve_another(both_native):
    """An apply recorded over a copy refuses over the live file (U161), by the file pin alone."""
    cfg = config.load()
    live = Path(cfg.library.db_path)
    copy = live.with_name("rehearsal.db")
    copy.write_bytes(live.read_bytes())
    config.save(dataclasses.replace(cfg, library=dataclasses.replace(cfg.library, db_path=copy)))
    config.reset_cache()
    refused = _offered()
    run_id = refused["run_id"]
    _decide(run_id, "apply")

    config.save(cfg)
    config.reset_cache()
    assert _offered()["cause"]["detail"]["shown"]["digest"] == (
        refused["cause"]["detail"]["shown"]["digest"]
    ), "the copy and the live file planned differently"
    code, acted = _drive(["--run", run_id, "route", "resort"])
    assert code != int(ExitCode.OK), acted
    assert acted["cause"]["reason"] == "decision-stale", acted
    assert _below(cfg, both_native["genre"]) == {}


def test_the_resume_argv_names_the_gate_run():
    job = type("J", (), {"job_id": "job-1", "payload": {"gate_run_id": "run-1"}})()
    assert routing_cli.resort_argv(job) == ["--run", "run-1", "route", "resort", "--job", "job-1"]
    older = type("J", (), {"job_id": "job-1", "payload": {}})()
    assert routing_cli.resort_argv(older) == ["route", "resort", "--job", "job-1"]


def test_a_rebuild_naming_the_intake_tree_refuses_and_queues_nothing(both_native):
    refused = _exited(_drive(["rebuild", "--actor", "a-person", "--tree", "inbox"]), ExitCode.PRECONDITION)
    assert refused["cause"]["reason"] == "rebuild-tree-not-derivable"
    assert "INBOX" in refused["cause"]["message"]


def test_a_rebuild_of_every_tree_leaves_the_intake_tree_alone(both_native):
    cfg = config.load()
    queued = _exited(_drive(["rebuild", "--actor", "a-person"]))
    assert [w["code"] for w in queued["warnings"]] == ["tree-not-derived"], queued
    _exited(_drive(["rebuild", "--actor", "a-person", "--job", queued["data"]["job_id"]]))
    assert _below(cfg, both_native["intake"]) == {BATCH: {"1", "2"}}
    assert _below(cfg, both_native["genre"])[f"{BUCKET_FOLDER} / {GENRE_SUB}"] == {"1", "2"}


def test_a_rebuild_is_a_recovery_and_goes_on_beside_a_backup(both_native):
    cfg = config.load()
    queued = _exited(_drive(["rebuild", "--actor", "a-person"]))
    with backup_alone.held(cfg, job_id="job-9"):
        _exited(_drive(["rebuild", "--actor", "a-person", "--job", queued["data"]["job_id"]]))
    assert _below(cfg, both_native["genre"])


def test_converge_reads_the_intake_tree_as_not_compared(both_native):
    """Not hundreds of missing rows: the derivation does not describe that tree."""
    code, report = _drive(["converge", "--tree", "inbox"])
    (check,) = report["data"]["checks"]
    assert check["status"] == "not-compared", report
    assert "INBOX" in check["detail"]


def test_route_inbox_files_into_the_routing_tree_only(both_native, monkeypatch):
    """Route inbox filed into every native tree, the same shape one verb over."""
    cfg = config.load()
    intake = Path(cfg.library.root) / taxonomy.default_taxonomy().intake.display
    intake.mkdir(parents=True, exist_ok=True)
    arrived = intake / "Puls Three.flac"
    arrived.write_bytes(b"")
    with contextlib.closing(sqlite3.connect(Path(cfg.library.db_path))) as conn:
        conn.execute("UPDATE djmdContent SET FolderPath = ? WHERE ID = '2'", (str(arrived),))
        conn.commit()
    monkeypatch.setattr(
        rebuild,
        "read_truth",
        lambda path: rebuild.Truth(location=str(path), genre=GENRE_SUB, energy=5),
    )
    _exited(_drive(["route", "inbox", "--rehearse"]))
    _exited(_drive(["-d", "route.inbox.apply=apply", "route", "inbox"]))
    assert _below(cfg, both_native["intake"]) == {BATCH: {"1", "2"}}, "route inbox wrote INBOX"
    assert _below(cfg, both_native["genre"])[f"{BUCKET_FOLDER} / {GENRE_SUB}"] == {"2"}


def test_every_declared_place_but_the_routing_tree_is_not_derivable():
    declared = taxonomy.default_taxonomy()
    others = rebuild.other_declared_trees(declared)
    assert declared.tree.id not in others
    assert others[declared.intake.id] == declared.intake.display
    for node in (declared.intake_old, declared.inspiration, declared.catalog):
        if node is not None:
            assert others[node.id] == node.display
    assert rebuild.derivable(declared, declared.tree.id)
    assert not rebuild.derivable(declared, declared.intake.id)
    # A tree the declaration does not name is read as a routing tree.
    assert rebuild.derivable(declared, "shelf_stack")


def test_the_derivation_refuses_the_intake_tree_before_reading_a_file(configured, monkeypatch):
    declared = taxonomy.default_taxonomy()

    def unread(music):
        raise AssertionError("the derivation read the library before refusing")

    monkeypatch.setattr(rebuild, "library_truth", unread)
    cause = _refusal(
        rebuild.declared_membership,
        configured,
        declared,
        tree_id=declared.intake.id,
        source=tree_registry.DerivationSource.TAXONOMY,
        vocal_threshold=None,
    )
    assert cause.reason == "rebuild-tree-not-derivable"


FAVORITES_SOURCE = "All Favorites"


@pytest.fixture
def with_favourite(both_native):
    """Track 1's genre Favorites is derived only after the first write files it."""
    with _handle(config.load()) as handle:
        folder = handle.create_playlist_folder("Favorites")
        source = handle.create_playlist(FAVORITES_SOURCE, parent=folder)
        handle.add_to_playlist(source, "1")
        handle.session.commit()
    return both_native


def _landed(genre: dict[str, set[str]]) -> set[tuple[str, str]]:
    return {(path, content_id) for path, held in genre.items() for content_id in held}


def _shown(items: list[dict]) -> set[tuple[str, str]]:
    ids = {FIRST: "1", SECOND: "2"}
    return {(f"{row['folder']} / {row['playlist']}", ids[Path(row["path"]).name]) for row in items}


def test_a_resort_writes_no_favourite_its_gate_did_not_show(with_favourite):
    """Every membership the resort writes was a row on the screen it was approved over."""
    cfg = config.load()
    shown = _shown(_offered()["cause"]["detail"]["shown"]["items"])
    _exited(_resort())
    written = _landed(_below(cfg, with_favourite["genre"]))
    assert written == shown, f"the gate never showed {sorted(written - shown)}"


def test_the_favourite_a_resort_left_is_shown_and_filed_by_the_next(with_favourite):
    cfg = config.load()
    _exited(_resort())
    following = _shown(_offered()["cause"]["detail"]["shown"]["items"])
    assert following == {(f"{BUCKET_FOLDER} / Favorites", "1")}, following
    _exited(_resort())
    assert (f"{BUCKET_FOLDER} / Favorites", "1") in _landed(_below(cfg, with_favourite["genre"]))
    assert _offered()["cause"]["detail"]["shown"]["items"] == []


@pytest.fixture
def restored(both_native) -> dict[str, str]:
    """An out of band restore detected: every native tree is marked unconverged."""
    assert "inbox" in _restore(config.load(), 100, "2026-11-01T00:00:00Z").trees
    return both_native


def _restore(cfg: config.Config, ahead_by: int, taken_on: str):
    """The real detection over a fingerprint recorded ahead of the database."""
    with _handle(cfg) as handle:
        taken = convergence.probe(handle)
        ahead = convergence.Fingerprint(
            schema_version=taken.schema_version,
            active_rows=taken.active_rows,
            local_usn=taken.local_usn + ahead_by,
            taken=taken_on,
        )
        convergence.write(cfg, convergence.read(cfg).with_fingerprint(ahead))
        found = convergence.detect_out_of_band_restore(cfg, handle, tree_registry.read(cfg))
    assert found.regression is not None
    return found


def _landing_refuses(cfg: config.Config, tree_id: str = "inbox") -> bool:
    """Whether ``assert_tree_writable``, which runs the restore detection first, refuses."""
    with _handle(cfg) as handle:
        try:
            convergence.assert_tree_writable(cfg, handle, tree_id, tree_registry.read(cfg))
        except CratekitError as refused:
            assert refused.cause.reason == "tree-unconverged"
            return True
    return False


def _accept(actor: str = "the-dj") -> dict:
    verb = ["rebuild", "--actor", "a-person", "--tree", "inbox"]
    refused = _exited(_drive(verb), ExitCode.DECISION_REQUIRED)
    assert refused["cause"]["detail"]["gate"] == "rebuild.accept"
    run_id = refused["run_id"]
    _exited(_drive(["run", "decide", run_id, "rebuild.accept", "accept", "--actor", actor]))
    return _exited(_drive(["--run", run_id, *verb]))


def _restore_again(cfg: config.Config) -> None:
    """A second out of band restore of the same kind, through the real detection."""
    _restore(cfg, 50, "2026-11-02T00:00:00Z")


def test_a_restore_marked_inbox_is_accepted_by_a_named_person(restored):
    """The one way out for a tree no rebuild can reproduce, through R34's two acts."""
    cfg = config.load()
    assert _landing_refuses(cfg)
    accepted = _accept("the-dj")
    assert accepted["data"]["state"] == "accepted"
    record = convergence.read(cfg).tree("inbox")
    assert record.unconverged and record.disposition is not None
    assert record.disposition.actor == "the-dj", "the disposition names the argv's actor"
    assert not _landing_refuses(cfg)
    assert _below(cfg, restored["intake"]) == {BATCH: {"1", "2"}}, "accepting wrote INBOX"


def test_an_aborted_acceptance_leaves_the_inbox_refusing(restored):
    cfg = config.load()
    verb = ["rebuild", "--actor", "a-person", "--tree", "inbox"]
    run_id = _drive(verb)[1]["run_id"]
    _drive(["run", "decide", run_id, "rebuild.accept", "abort", "--actor", "the-dj"])
    declined = _exited(_drive(["--run", run_id, *verb]))
    assert declined["data"]["state"] == "declined"
    assert _landing_refuses(cfg)


def test_the_engine_never_accepts_a_tree_a_rebuild_can_repair(restored):
    """Acceptance is for a tree nothing derives; the routing tree is cleared on evidence."""
    cfg = config.load()
    declared = taxonomy.default_taxonomy()
    cause = _refusal(rebuild.accept_as_it_stands, cfg, declared, declared.tree.id, actor="the-dj")
    assert cause.reason == "refused-by-policy"
    assert convergence.read(cfg).tree(declared.tree.id).blocking


def test_a_rebuild_of_one_named_tree_names_nothing_it_left_alone(both_native):
    queued = _exited(_drive(["rebuild", "--actor", "a-person", "--tree", "genre_energy"]))
    assert queued["warnings"] == [], queued


def test_a_second_restore_clears_the_acceptance_of_the_first(restored):
    """Two restores of one kind carry one reason; the second is still not accepted."""
    cfg = config.load()
    _accept()
    assert not _landing_refuses(cfg)
    _restore_again(cfg)
    record = convergence.read(cfg).tree("inbox")
    assert record.disposition is None, "the first restore's acceptance stands over the second"
    assert _landing_refuses(cfg)


def test_the_routing_tree_stays_marked_after_inbox_is_accepted(restored):
    """Accepting INBOX records the database as it stands and blesses no other tree."""
    cfg = config.load()
    _accept()
    assert _landing_refuses(cfg, taxonomy.default_taxonomy().tree.id)


def test_a_resort_that_left_a_favourite_for_later_says_so(with_favourite):
    """Over a marked routing tree, the deferred favourite keeps the flag, and the report says why."""
    cfg = config.load()
    with _handle(cfg) as handle:
        convergence.record_fingerprint(cfg, handle)
    _restore_again(cfg)
    done = _exited(_resort())
    (warning,) = [w for w in done["warnings"] if w["code"] == "resort-again"]
    assert "run the resort again" in warning["message"]
    assert taxonomy.default_taxonomy().tree.id in warning["message"], warning
    again = _exited(_resort())
    assert [w for w in again["warnings"] if w["code"] == "resort-again"] == []
    assert not convergence.read(cfg).tree(taxonomy.default_taxonomy().tree.id).blocking


# U1138: the resort rehearses itself with --rehearse.


def _queued_jobs() -> list:
    with jobs.open_store() as store:
        return list(jobs.list_jobs(store))


def test_the_rehearsal_writes_nothing_live_records_the_live_digest_and_removes_its_area(
        both_native):
    cfg = config.load()
    before = witness.live(cfg)
    rehearsed = _exited(_drive(["route", "resort", "--rehearse"]))
    assert witness.live(cfg) == before, "the rehearsal wrote the live library"
    assert witness.areas_left(cfg) == []
    assert _queued_jobs() == [], "a rehearsal queued a job"
    assert rehearsed["data"]["state"] == "rehearsed", rehearsed
    facts = rehearsed["data"]["progress"]["rehearsal"]
    assert facts["added"] == 4 and facts["area removed"] is True, facts
    (said,) = [w for w in rehearsed["warnings"] if w["code"] == "resort-rehearsed"]
    assert "the database (" in said["message"] and "no job was queued" in said["message"]
    shown = _offered()["cause"]["detail"]["shown"]
    assert shown["rehearsal_verdict"]["verdict"] == "equal", shown
    assert facts["plan_digest"] == shown["digest"], (facts, shown)


def test_a_rehearsal_of_other_adds_is_refused_before_anything_is_queued(both_native, monkeypatch):
    cfg = config.load()
    _exited(_drive(["route", "resort", "--rehearse"]))
    # The files read at another energy after the rehearsal: other adds.
    monkeypatch.setattr(rebuild, "library_truth", lambda music: [
        rebuild.Truth(location=str(music / name), genre=GENRE_SUB, energy=9)
        for name in (FIRST, SECOND)
    ])
    refused = _offered()
    shown = refused["cause"]["detail"]["shown"]
    assert shown["rehearsal_verdict"]["verdict"] == "differs-in-writes", shown
    assert shown["rehearsal differs"], shown
    _decide(refused["run_id"], "apply")
    code, acted = _drive(["--run", refused["run_id"], "route", "resort"])
    assert code != int(ExitCode.OK), acted
    assert acted["cause"]["reason"] == "rehearsal-required", acted
    assert "crate route resort --rehearse" in acted["cause"]["message"], acted
    assert _queued_jobs() == []
    assert _below(cfg, both_native["genre"]) == {}


def test_an_apply_with_no_rehearsal_is_refused_and_queues_nothing(both_native):
    cfg = config.load()
    refused = _offered()
    assert refused["cause"]["detail"]["shown"]["rehearsal_verdict"]["verdict"] == "none"
    _decide(refused["run_id"], "apply")
    code, acted = _drive(["--run", refused["run_id"], "route", "resort"])
    assert code != int(ExitCode.OK), acted
    assert acted["cause"]["reason"] == "rehearsal-required", acted
    assert _queued_jobs() == [] and _below(cfg, both_native["genre"]) == {}


def test_a_queued_job_is_never_rehearsed(both_native, capsys):
    out, err = io.StringIO(), io.StringIO()
    code = cli.run(["route", "resort", "--job", "job-1", "--rehearse"], stdout=out, stderr=err)
    assert code != int(ExitCode.OK)
    said = capsys.readouterr().err + err.getvalue()
    assert "not allowed with argument --job" in said, said


# ── U1169: what routing leaves alone is named and filed nowhere ──

#: The brief's separator: a silent divider in the tools folder, its genre a row of hyphens.
SEPARATOR = "Tools/separator-false-start.flac"
HYPHENS = "-" * 10


def _second_as(cfg: config.Config, monkeypatch, relative: str, genre, energy) -> Path:
    """Move the second row's file to ``relative`` under Music and read it as ``genre``."""
    path = _music(cfg) / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"")
    with contextlib.closing(sqlite3.connect(Path(cfg.library.db_path))) as conn:
        conn.execute("UPDATE djmdContent SET FolderPath = ? WHERE ID = '2'", (str(path),))
        conn.commit()

    def readings(music: Path):
        return [
            rebuild.Truth(location=str(music / FIRST), genre=GENRE_SUB, energy=5),
            rebuild.Truth(location=str(path), genre=genre, energy=energy),
        ]

    monkeypatch.setattr(rebuild, "library_truth", readings)
    return path


def _first_only(cfg: config.Config) -> list[tuple[str, str, str]]:
    return sorted(
        (BUCKET_FOLDER, playlist, str(_music(cfg) / FIRST))
        for playlist in ("Med Energy", GENRE_SUB)
    )


def _items(shown: dict) -> list[tuple[str, str, str]]:
    return sorted((row["folder"], row["playlist"], row["path"]) for row in shown["items"])


def test_a_separator_under_the_tools_folder_is_left_alone_and_named(both_native, monkeypatch):
    """The sitting's plan, driven: the separator is planned nowhere, named, and never filed."""
    cfg = config.load()
    _second_as(cfg, monkeypatch, SEPARATOR, HYPHENS, None)
    shown = _offered()["cause"]["detail"]["shown"]
    assert _items(shown) == _first_only(cfg), shown
    assert (
        "left alone: Music/Tools/separator-false-start.flac, not filed into the genre "
        "tree, since it is in the tools folder"
    ) in shown["left alone"], shown["left alone"]

    _exited(_resort())
    genre = _below(cfg, both_native["genre"])
    assert not any("2" in rows for rows in genre.values()), genre
    assert genre[f"{BUCKET_FOLDER} / {GENRE_SUB}"] == {"1"}, genre


def test_a_hyphen_genre_track_outside_the_tools_folder_is_left_alone(both_native, monkeypatch):
    cfg = config.load()
    _second_as(cfg, monkeypatch, "hyphen-genre.flac", HYPHENS, 5)
    shown = _offered()["cause"]["detail"]["shown"]
    assert _items(shown) == _first_only(cfg), shown
    assert (
        "left alone: Music/hyphen-genre.flac, not filed into the genre tree, since its "
        "genre is punctuation alone"
    ) in shown["left alone"], shown["left alone"]


def test_a_track_with_no_genre_still_goes_to_the_fallback(both_native, monkeypatch):
    """Out of scope by the brief (U1117): the fallback for no genre is the design."""
    cfg = config.load()
    path = _second_as(cfg, monkeypatch, "no-genre.flac", None, None)
    shown = _offered()["cause"]["detail"]["shown"]
    assert _items(shown) == sorted(
        [*_first_only(cfg), ("Electronica / Other", "Unsorted", str(path))]
    ), shown
    assert not any("no-genre.flac" in line for line in shown["left alone"]), shown


def test_a_separator_adds_nothing_to_the_digest(both_native, monkeypatch):
    """The gate digests its adds alone, so a plan whose only change is a separator
    digests as the plan without it, and a plan with none keeps its digest."""
    cfg = config.load()

    def first_only(music: Path):
        return [rebuild.Truth(location=str(music / FIRST), genre=GENRE_SUB, energy=5)]

    monkeypatch.setattr(rebuild, "library_truth", first_only)
    without = _offered()["cause"]["detail"]["shown"]["digest"]
    _second_as(cfg, monkeypatch, SEPARATOR, HYPHENS, None)
    assert _offered()["cause"]["detail"]["shown"]["digest"] == without


def test_a_divider_with_a_real_genre_in_the_tools_folder_is_left_alone(both_native, monkeypatch):
    """The tools half alone: a genre the tree files, and still nothing planned."""
    cfg = config.load()
    _second_as(cfg, monkeypatch, "Tools/divider.flac", GENRE_SUB, 5)
    shown = _offered()["cause"]["detail"]["shown"]
    assert _items(shown) == _first_only(cfg), shown
    assert (
        "left alone: Music/Tools/divider.flac, not filed into the genre tree, since it "
        "is in the tools folder"
    ) in shown["left alone"], shown["left alone"]


def test_route_inbox_over_separators_alone_files_nothing_and_refuses_nothing(
    both_native, monkeypatch
):
    """Review round one, finding 2: every file left alone is an answer, not a walk that
    read nothing, so the verb neither refuses nor writes."""
    cfg = config.load()
    intake = Path(cfg.library.root) / taxonomy.default_taxonomy().intake.display
    intake.mkdir(parents=True, exist_ok=True)
    arrived = intake / "separator-false-start.flac"
    arrived.write_bytes(b"")
    with contextlib.closing(sqlite3.connect(Path(cfg.library.db_path))) as conn:
        conn.execute("UPDATE djmdContent SET FolderPath = ? WHERE ID = '2'", (str(arrived),))
        conn.commit()
    monkeypatch.setattr(
        rebuild, "read_truth", lambda path: rebuild.Truth(location=str(path), genre=HYPHENS)
    )
    _exited(_drive(["-d", "route.inbox.apply=apply", "route", "inbox"]))
    assert _below(cfg, both_native["genre"]) == {}, "a separator was filed"
    assert _below(cfg, both_native["intake"]) == {BATCH: {"1", "2"}}
