"""A write is rehearsed on a copy only when it can touch what the library holds, or is large or new (U1092).

The rule (:mod:`cratekit.core.rehearsal_rule`), the native landing's
classification of its own plan, the gate that refuses an apply the rule
requires a rehearsal for, ``--rehearse --if-required``, and the guarded
writer's adds only mark, the backstop for a wrong classification. The landings
run on the disposable native database; every other test reads each verb as
proven by today's code, so the ones here that read the real record are marked
``rehearsal_unproven``.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from cratekit.core import config, rb_writer
from cratekit.core.config_validate import validate
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import land_cli, land_native, landing, native, rehearsal, rehearsal_rule
from tests import test_intake_land_native as land
from tests.cli_drive import drive
from tests.test_intake_land_native import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_intake_land_native import _release_process_locks as _release_process_locks
from tests.test_intake_land_native import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_intake_land_native import library as library  # noqa: PLC0414
from tests.test_intake_land_native import machine as machine  # noqa: PLC0414
from tests.test_intake_land_native import native_library as native_library  # noqa: PLC0414
from tests.test_intake_land_native import silence as silence  # noqa: PLC0414

VERB = land_cli.REHEARSAL_VERB
REQUIRED = land_native.REHEARSAL_REQUIRED


@pytest.fixture(autouse=True)
def _inbox_order_out_of_scope(monkeypatch):
    """INBOX put newest first is out of this file's scope (U1119): a landing that
    pushes a playlist already there down is a change of its own, which
    ``tests/test_intake_land_inbox_order.py`` reads, so the gaps and filings read
    here are classified alone."""
    from cratekit.intake import native_plan

    monkeypatch.setattr(native, "put_inbox_in_order", lambda *_args: ())
    monkeypatch.setattr(native_plan, "inbox_moves", lambda *_args: ())


@pytest.fixture
def cfg(native_library, silence) -> config.Config:
    """The native library with One.flac staged."""
    cfg, _root = native_library
    land._stage(cfg, silence, "One.flac")
    return cfg


def _cfg(threshold: int = 300):
    return SimpleNamespace(gates=SimpleNamespace(rehearsal_threshold=threshold))


def _proven(monkeypatch, fingerprint: str | None = None) -> str:
    """The verb read as proven under ``fingerprint``, today's by default; answers it."""
    now = rehearsal_rule.fingerprint(land_cli.WRITE_SOURCES)
    said = now if fingerprint is None else fingerprint
    monkeypatch.setattr(
        rehearsal_rule, "last_proven",
        lambda verb: {"verb": verb, "fingerprint": said, "rehearsal_run": "r1"},
    )
    return now


def _database(cfg: config.Config) -> str:
    return hashlib.sha256(Path(cfg.library.db_path).read_bytes()).hexdigest()


def _shown(verb: list[str]) -> dict:
    return land._shown(verb)


def _applied(verb: list[str]) -> tuple[int, dict]:
    _refused, run_id = land._answered(verb)
    return drive(["--run", run_id, *verb])


# The rule


def test_an_adds_only_plan_under_the_threshold_of_a_proven_verb_is_skipped(monkeypatch):
    _proven(monkeypatch)
    needed = rehearsal_rule.rehearsal_required(
        rehearsal_rule.Classified(adds=4, changes=0), VERB, cfg=_cfg(),
        sources=land_cli.WRITE_SOURCES,
    )
    assert not needed.required and needed.reasons == ()
    assert needed.sentence() == "adds only, not rehearsed: 4 add(s), 0 change(s)"


def test_one_change_requires_a_rehearsal_and_says_so(monkeypatch):
    _proven(monkeypatch)
    needed = rehearsal_rule.rehearsal_required(
        rehearsal_rule.Classified(adds=4, changes=1, changed=("x",)), VERB, cfg=_cfg(),
        sources=land_cli.WRITE_SOURCES,
    )
    assert needed.required
    assert needed.reasons == ("the plan holds 1 change(s) to what the library already holds",)


@pytest.mark.parametrize(("adds", "required"), [(300, False), (301, True)])
def test_three_hundred_items_skip_and_three_hundred_and_one_are_rehearsed(monkeypatch, adds, required):
    _proven(monkeypatch)
    needed = rehearsal_rule.rehearsal_required(
        rehearsal_rule.Classified(adds=adds, changes=0), VERB, cfg=_cfg(),
        sources=land_cli.WRITE_SOURCES,
    )
    assert needed.required is required
    if required:
        assert needed.reasons == (
            "the plan holds 301 items, more than gates.rehearsal_threshold, 300",
        )


def test_the_threshold_is_the_setting_s(monkeypatch):
    _proven(monkeypatch)
    needed = rehearsal_rule.rehearsal_required(
        rehearsal_rule.Classified(adds=2, changes=0), VERB, cfg=_cfg(1),
        sources=land_cli.WRITE_SOURCES,
    )
    assert needed.required and "more than gates.rehearsal_threshold, 1" in needed.reasons[0]


@pytest.mark.rehearsal_unproven
def test_a_verb_with_no_proven_apply_requires_a_rehearsal():
    needed = rehearsal_rule.rehearsal_required(
        rehearsal_rule.Classified(adds=1, changes=0), VERB, cfg=_cfg(),
        sources=land_cli.WRITE_SOURCES,
    )
    assert needed.reasons == (f"{VERB} has no recorded live apply that followed an equal rehearsal",)


def test_write_code_changed_since_its_last_equal_rehearsal_requires_one(monkeypatch):
    _proven(monkeypatch, fingerprint="an older write")
    needed = rehearsal_rule.rehearsal_required(
        rehearsal_rule.Classified(adds=1, changes=0), VERB, cfg=_cfg(),
        sources=land_cli.WRITE_SOURCES,
    )
    assert needed.required
    assert needed.reasons[0].startswith(f"the code that writes for {VERB} has changed")


# The small add exemption (U1142)


def _small(adds: int, changes: int = 0, *, small_adds: bool = True, threshold: int = 300):
    return rehearsal_rule.rehearsal_required(
        rehearsal_rule.Classified(adds=adds, changes=changes, changed=("x",) * changes),
        "playlist add", cfg=_cfg(threshold), sources=land_cli.WRITE_SOURCES,
        small_adds=small_adds,
    )


@pytest.mark.rehearsal_unproven
@pytest.mark.parametrize("adds", [1, 300])
def test_a_small_adds_only_plan_of_an_exempt_verb_with_no_proof_is_skipped(adds):
    needed = _small(adds)
    assert not needed.required and needed.reasons == ()
    assert needed.sentence().startswith("adds only, not rehearsed")


def test_a_small_adds_only_plan_of_an_exempt_verb_whose_code_changed_is_skipped(monkeypatch):
    _proven(monkeypatch, fingerprint="an older write")
    assert not _small(3).required


@pytest.mark.rehearsal_unproven
def test_the_exemption_moves_nothing_over_the_threshold_or_for_a_change():
    over = _small(301)
    assert over.reasons[0] == "the plan holds 301 items, more than gates.rehearsal_threshold, 300"
    assert any("no recorded live apply" in one for one in over.reasons)
    changed = _small(2, 1)
    assert changed.reasons[0].startswith("the plan holds 1 change(s)")
    assert any("no recorded live apply" in one for one in changed.reasons)
    assert _small(2, threshold=1).required


@pytest.mark.rehearsal_unproven
def test_without_the_exemption_the_same_small_plan_still_requires_a_rehearsal():
    assert _small(3, small_adds=False).required


def _every_verb() -> list:
    """Every :class:`rehearsal_verbs.Verb` a module of the package declares at its top."""
    import importlib

    from cratekit.intake import rehearsal_verbs

    root = Path(rehearsal_rule.__file__).resolve().parents[1]
    found = []
    for path in sorted(root.rglob("*.py")):
        if "rehearsal_verbs.Verb(" not in path.read_text(encoding="utf-8"):
            continue
        dotted = ".".join(("cratekit", *path.relative_to(root).with_suffix("").parts))
        module = importlib.import_module(dotted)
        found.extend(
            (dotted, name, value) for name, value in vars(module).items()
            if isinstance(value, rehearsal_verbs.Verb)
        )
    return found


def test_playlist_add_alone_sets_the_small_add_exemption():
    verbs = _every_verb()
    assert len(verbs) >= 10
    exempt = [(module, name) for module, name, verb in verbs if verb.small_adds_unrehearsed]
    assert exempt == [("cratekit.intake.playlist_add_cli", "VERB")]


@pytest.mark.rehearsal_unproven
def test_every_other_verb_with_no_proof_still_requires_a_rehearsal_of_a_small_add():
    from cratekit.intake import rehearsal_verbs

    small = rehearsal_rule.Classified(adds=1, changes=0)
    for module, name, verb in _every_verb():
        needed = rehearsal_verbs.requirement(verb, small, _cfg())
        assert needed.required is (not verb.small_adds_unrehearsed), (module, name)


@pytest.mark.write_code_changes
def test_the_fingerprint_reads_every_file_under_a_named_folder(tmp_path, monkeypatch):
    root = tmp_path / "pkg"
    (root / "core" / "deep").mkdir(parents=True)
    (root / "__init__.py").write_text("")
    (root / "core" / "rb_positions.py").write_text("order = 'by position'\n")
    (root / "core" / "deep" / "more.py").write_text("x = 1\n")
    monkeypatch.setattr(rehearsal_rule, "cratekit", SimpleNamespace(__file__=str(root / "__init__.py")))
    before = rehearsal_rule.fingerprint(("core",))
    assert before == rehearsal_rule.fingerprint(("core",))
    (root / "core" / "rb_positions.py").write_text("order = 'by membership id'\n")
    moved = rehearsal_rule.fingerprint(("core",))
    assert moved != before
    (root / "core" / "deep" / "more.py").write_text("x = 2\n")
    assert rehearsal_rule.fingerprint(("core",)) != moved
    assert rehearsal_rule.fingerprint(("absent",)) != rehearsal_rule.fingerprint(("other",))


def _package(root: Path) -> SimpleNamespace:
    """A package of one source at ``root``, as the rule finds its own."""
    (root / "core").mkdir(parents=True)
    (root / "core" / "write.py").write_text("x = 1\n")
    return SimpleNamespace(__file__=str(root / "__init__.py"))


def test_the_suite_hashes_the_write_code_once_and_says_what_the_product_says(
    tmp_path, monkeypatch
):
    """U1222: a second read answers from the first, and the first is the product's own."""
    spec = importlib.util.spec_from_file_location("rule_as_shipped", rehearsal_rule.__file__)
    shipped = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, shipped)
    spec.loader.exec_module(shipped)
    said = rehearsal_rule.fingerprint(land_cli.WRITE_SOURCES)
    assert said == shipped.fingerprint(land_cli.WRITE_SOURCES)
    assert rehearsal_rule.fingerprint(("core",)) == shipped.fingerprint(("core",)) != said

    monkeypatch.setattr(rehearsal_rule, "cratekit", _package(tmp_path / "pkg"))
    first = rehearsal_rule.fingerprint(("core",))
    assert first != shipped.fingerprint(("core",)), "a root pointed elsewhere is its own entry"
    (tmp_path / "pkg" / "core" / "write.py").write_text("x = 2\n")
    assert rehearsal_rule.fingerprint(("core",)) == first


@pytest.mark.write_code_changes
def test_a_test_that_changes_the_write_code_is_answered_by_the_product_itself(
    tmp_path, monkeypatch
):
    """U1222: the marker leaves the product's own function in place, so a change is seen."""
    assert rehearsal_rule.fingerprint.__module__ == rehearsal_rule.__name__
    monkeypatch.setattr(rehearsal_rule, "cratekit", _package(tmp_path / "pkg"))
    first = rehearsal_rule.fingerprint(("core",))
    (tmp_path / "pkg" / "core" / "write.py").write_text("x = 2\n")
    assert rehearsal_rule.fingerprint(("core",)) != first


def test_every_module_a_landing_s_write_runs_is_under_a_fingerprinted_folder():
    """The review's trace of a landing's apply, each module it ran held to the list (U1092)."""
    root = Path(rehearsal_rule.__file__).resolve().parents[1]
    traced = (
        "core/rb_positions.py", "core/rb_removal.py", "core/rb_dates.py", "core/rb_probes.py",
        "core/rb_copies.py", "core/rb_call_time.py", "core/rb_writer.py", "core/rb_adds_only.py",
        "write/vox_tag.py", "write/trees.py", "intake/ingest.py", "core/convergence.py",
        "intake/native.py", "intake/land_cli.py", "favorites/placement.py", "sync/twins.py",
    )
    for one in traced:
        assert (root / one).is_file(), one
        assert one.split("/", 1)[0] in land_cli.WRITE_SOURCES, one


@pytest.mark.rehearsal_unproven
def test_a_proven_record_round_trips_and_an_unreadable_one_proves_nothing():
    assert rehearsal_rule.last_proven(VERB) is None
    path = rehearsal_rule.record_proven(VERB, run_id="run", rehearsal_run="r", fingerprint="f")
    body = rehearsal_rule.last_proven(VERB)
    assert body is not None and body["fingerprint"] == "f" and body["rehearsal_run"] == "r"
    # Never a rehearsal record: those are read by their own glob.
    assert path.parent.parent == rehearsal.local_root()
    assert rehearsal.latest(verb=VERB, key={}) is None
    path.write_text("{not json")
    assert rehearsal_rule.last_proven(VERB) is None
    path.write_text(json.dumps({"verb": "another verb", "fingerprint": "f"}))
    assert rehearsal_rule.last_proven(VERB) is None


def test_the_threshold_setting_defaults_to_three_hundred_and_refuses_nonsense():
    assert config.GatesConfig().rehearsal_threshold == 300
    for bad in (-1, True, "300", 100_001):
        problems = validate({"gates": {"rehearsal_threshold": bad}})
        assert any("gates.rehearsal_threshold" in one for one in problems), (bad, problems)


# The native landing's classification


def _row(action: str, target: Path, content_id: str | None = None):
    return SimpleNamespace(action=action, target=target, content_id=content_id)


def _plan(*rows, favorites=None, gaps=()):
    return SimpleNamespace(rows=rows, favorites=favorites, gaps=gaps)


def _hearts(items=(), *, pink="9", colour=(), owned=(), present=(), creates=()):
    return SimpleNamespace(
        items=items, owned=owned, pink=pink, colour=colour, skipped="", present=present,
        creates=creates,
    )


def test_new_rows_and_a_held_row_joining_a_playlist_are_adds(tmp_path):
    found = land_native.classify(
        _plan(
            _row(native.ADD, tmp_path / "new.flac"),
            _row(native.PRESENT, tmp_path / "held.flac", "7"),
            _row(native.UNSUPPORTED, tmp_path / "odd.xyz"),
        )
    )
    assert (found.adds, found.changes, found.adds_only) == (2, 0, True)


def test_an_occupied_target_is_neither_since_the_move_refuses_it(tmp_path):
    occupied = tmp_path / "there.flac"
    occupied.write_bytes(b"x")
    found = land_native.classify(_plan(_row(native.ADD, occupied)))
    assert (found.adds, found.changes) == (0, 0)


def test_pink_on_a_row_already_held_and_on_an_owned_heart_are_changes(tmp_path):
    held = tmp_path / "held.flac"
    hearts = _hearts(
        items=(SimpleNamespace(target=held),), colour=("42",), owned=(SimpleNamespace(),)
    )
    found = land_native.classify(_plan(_row(native.PRESENT, held, "7"), favorites=hearts))
    assert found.changes == 2 and found.adds == 2
    assert found.changed == (
        "the row 7 already held takes the Pink colour", "the owned row 42 takes the Pink colour",
    )
    unpinked = land_native.classify(
        _plan(_row(native.PRESENT, held, "7"), favorites=_hearts(items=hearts.items, pink=""))
    )
    assert unpinked.adds_only


def test_a_month_made_among_the_months_there_is_a_change(tmp_path):
    new = tmp_path / "new.flac"
    hearts = _hearts(
        items=(SimpleNamespace(target=new),), pink="", present=("2026-11",), creates=("2026-12",)
    )
    found = land_native.classify(_plan(_row(native.ADD, new), favorites=hearts))
    assert found.changes == 1 and "'2026-12' is made among the months" in found.changed[0]
    first = land_native.classify(
        _plan(_row(native.ADD, new), favorites=_hearts(items=hearts.items, pink="", creates=("2026-12",)))
    )
    assert first.adds_only


# The gate


def test_an_adds_only_landing_goes_straight_to_its_gate_and_lands_unrehearsed(cfg):
    shown = _shown(land._land())
    assert shown["plan writes"] == {"adds": 1, "changes": 0}
    assert shown["rehearsal requirement"] == "adds only, not rehearsed: 1 add(s), 0 change(s)"
    verdict = shown["rehearsal_verdict"]
    assert verdict["verdict"] == "skipped" and verdict["rehearsal_run"] is None
    assert verdict["reason"] == shown["rehearsal requirement"]
    code, acted = _applied(land._land())
    assert code == int(ExitCode.OK), acted
    assert [row[1].rsplit(" - ", 1)[-1] for row in land._landed_rows(cfg)] == ["One"]
    assert not rehearsal.local_root().exists() or not any(rehearsal.local_root().glob("*.json"))


def test_the_run_record_keeps_the_skipped_verdict_and_its_reason(cfg):
    asked = land._asked(land._land())
    code, document = drive(["run", "show", asked["run_id"]])
    assert code == int(ExitCode.OK), document
    verdict = document["data"]["summary"]["gate"]["shown"]["rehearsal_verdict"]
    assert verdict["verdict"] == "skipped"
    assert verdict["reason"].startswith("adds only, not rehearsed")


@pytest.mark.rehearsal_unproven
def test_a_first_apply_is_refused_unrehearsed_then_lands_rehearsed_and_proves_the_verb(cfg, silence):
    staged, database = land._staged_names(cfg), _database(cfg)
    code, refused = _applied(land._land())
    assert code == int(ExitCode.REFUSED_BY_POLICY), refused
    assert refused["cause"]["reason"] == REQUIRED
    assert refused["cause"]["detail"]["rehearsal_verdict"]["verdict"] == "none"
    assert "no recorded live apply" in refused["cause"]["message"]
    assert land._staged_names(cfg) == staged and _database(cfg) == database
    assert land._landed_rows(cfg) == []
    assert rehearsal_rule.last_proven(VERB) is None

    rehearsed = land._rehearse(land._land())
    code, acted = _applied(land._land())
    assert code == int(ExitCode.OK), acted
    proven = rehearsal_rule.last_proven(VERB)
    assert proven is not None
    assert proven["fingerprint"] == rehearsal_rule.fingerprint(land_cli.WRITE_SOURCES)
    assert proven["rehearsal_run"] == rehearsed["run_id"]

    # The next landing that only adds, a batch of its own, goes straight to its gate.
    land._stage(cfg, silence, "Two.flac")
    again = ["intake", "land", "--name", "2026-12-09 next"]
    assert _shown(again)["rehearsal_verdict"]["verdict"] == "skipped"


def test_write_code_changed_since_the_proof_refuses_an_unrehearsed_apply(cfg, monkeypatch):
    _proven(monkeypatch, fingerprint="an older write")
    code, refused = _applied(land._land())
    assert code == int(ExitCode.REFUSED_BY_POLICY), refused
    assert refused["cause"]["reason"] == REQUIRED
    assert "has changed since its last equal rehearsal" in refused["cause"]["message"]
    assert land._landed_rows(cfg) == []


def test_a_plan_over_the_threshold_is_refused_unrehearsed(cfg, monkeypatch):
    monkeypatch.setattr(rehearsal_rule, "threshold", lambda _cfg: 0)
    shown = _shown(land._land())
    assert shown["rehearsal_verdict"]["verdict"] == "none"
    assert "more than gates.rehearsal_threshold, 0" in shown["rehearsal requirement"]
    code, refused = _applied(land._land())
    assert code == int(ExitCode.REFUSED_BY_POLICY) and refused["cause"]["reason"] == REQUIRED
    assert land._landed_rows(cfg) == []


def test_a_plan_with_a_change_is_refused_unrehearsed_and_lands_rehearsed(cfg, monkeypatch):
    real = land_native.classify

    def with_a_change(rows):
        found = real(rows)
        return rehearsal_rule.Classified(found.adds, 1, ("an existing row's field rewritten",))

    monkeypatch.setattr(land_native, "classify", with_a_change)
    shown = _shown(land._land())
    assert shown["plan writes"] == {"adds": 1, "changes": 1}
    code, refused = _applied(land._land())
    assert code == int(ExitCode.REFUSED_BY_POLICY) and refused["cause"]["reason"] == REQUIRED
    assert refused["cause"]["detail"]["rehearsal_requirement"]["changed"] == [
        "an existing row's field rewritten"
    ]
    assert land._landed_rows(cfg) == []
    land._rehearse(land._land())
    code, acted = _applied(land._land())
    assert code == int(ExitCode.OK), acted
    assert len(land._landed_rows(cfg)) == 1


# --rehearse --if-required


def test_if_required_on_an_adds_only_plan_copies_nothing_and_says_skipped(cfg):
    database = _database(cfg)
    code, answered = drive([*land._land(), "--rehearse", "--if-required"])
    assert code == int(ExitCode.OK), answered
    said = answered["data"]["totals"]["rehearsal"]
    assert said["verdict"] == "skipped" and said["required"] is False
    assert said["reason"].startswith("adds only, not rehearsed")
    assert (said["adds"], said["changes"]) == (1, 0)
    assert answered["data"]["digest"] == _shown(land._land())["digest"]
    assert _database(cfg) == database and land._landed_rows(cfg) == []
    assert not rehearsal.local_root().exists() or not any(rehearsal.local_root().glob("*.json"))


@pytest.mark.rehearsal_unproven
def test_if_required_rehearses_a_plan_the_rule_requires_one_for(cfg):
    code, answered = drive([*land._land(), "--rehearse", "--if-required"])
    assert code == int(ExitCode.OK), answered
    facts = answered["data"]["totals"]["rehearsal"]
    assert facts["area removed"] is True and facts["integrity"] == "ok"
    assert _shown(land._land())["rehearsal_verdict"]["verdict"] == "equal"


def test_if_required_without_rehearse_is_refused(cfg):
    code, refused = drive([*land._land(), "--if-required"])
    assert code != int(ExitCode.OK), refused
    assert "--if-required" in refused["cause"]["message"]
    assert land._landed_rows(cfg) == []


# The guarded writer's backstop


def test_an_adds_only_landing_whose_commit_renames_a_playlist_there_is_rolled_back(
    cfg, native_library, monkeypatch
):
    """A wrong classification never reaches the library: the writer refuses, its cause named."""
    _cfg_, root_id = native_library
    real = landing.apply_native

    def renaming(planned, *, cfg, db, rows, declared):
        db.get_playlist(ID=root_id).Name = "INBOX renamed"
        return real(planned, cfg=cfg, db=db, rows=rows, declared=declared)

    monkeypatch.setattr(landing, "apply_native", renaming)
    before = land._query(cfg, "SELECT Name FROM djmdPlaylist WHERE ID = ?", root_id)
    code, refused = _applied(land._land())
    assert code == int(ExitCode.REFUSED_BY_POLICY), refused
    message = json.dumps(refused["cause"])
    assert rb_writer.ADDS_ONLY_VIOLATED in message
    assert "rewrites ['Name'] on a row of 'djmdPlaylist' that existed before this run" in message
    assert land._query(cfg, "SELECT Name FROM djmdPlaylist WHERE ID = ?", root_id) == before
    assert land._query(cfg, "SELECT COUNT(*) FROM djmdContent WHERE Title LIKE '%One%'") == [(0,)]


def test_the_mark_is_held_only_for_its_body_and_admits_real_adds(native_library):
    cfg, root_id = native_library
    db = rb_writer.open_db(Path(cfg.library.db_path), require_closed=True, cfg=cfg)
    try:
        with rb_writer.adds_only(db) as mark:
            assert rb_writer.marked_adds_only(db) is mark
            made = db.create_playlist("U1092 made", parent=db.get_playlist(ID=root_id))
            made.Name = "U1092 made and named"
            rb_writer.commit_guarded(db)
        assert rb_writer.marked_adds_only(db) is None
        with rb_writer.adds_only(db, False) as none:
            assert none is None and rb_writer.marked_adds_only(db) is None
    finally:
        rb_writer.close_db(db)
    assert land._query(cfg, "SELECT COUNT(*) FROM djmdPlaylist WHERE Name = ?", "U1092 made and named") == [(1,)]


class _Row:
    def __init__(self, table: str) -> None:
        self.__table__ = SimpleNamespace(name=table)


def test_the_violations_name_every_way_a_commit_is_not_adds_only():
    made, kept, gone, marked, touched = (_Row(t) for t in ("a", "b", "c", "d", "e"))
    bookkeeping = frozenset({"updated_at", "usn"})
    objects = [
        (made, "modify", frozenset({"Title"})),
        (_Row("f"), "create", frozenset({"Title"})),
        (kept, "modify", frozenset({"Name", "usn"})),
        (gone, "delete", frozenset()),
        (marked, "modify", frozenset({rb_writer.SOFT_DELETE_COLUMN})),
        (touched, "modify", bookkeeping),
    ]
    found = rb_writer.adds_only_violations(
        objects, [id(made)], admitted=[("remove", ["djmdSongPlaylist"]), ("delete", [])]
    )
    assert found == [
        "asks to remove rows in ['djmdSongPlaylist'], which an adds only write never does",
        "rewrites ['Name'] on a row of 'b' that existed before this run",
        "deletes a row of 'c' that existed before this run",
        "sets the soft delete marker of a row of 'd' that existed before this run",
    ]
    assert rb_writer.adds_only_violations([(made, "delete", frozenset())], [id(made)]) == []


def test_a_direct_update_of_a_row_there_under_the_mark_is_refused_and_rolled_back(native_library):
    """A statement run straight through the session is kept by the mark, never passed (U1092)."""
    from sqlalchemy import text

    cfg, root_id = native_library
    before = land._query(cfg, "SELECT Name FROM djmdPlaylist WHERE ID = ?", root_id)
    db = rb_writer.open_db(Path(cfg.library.db_path), require_closed=True, cfg=cfg)
    try:
        with rb_writer.adds_only(db):
            db.session.execute(
                text("UPDATE djmdPlaylist SET Name = 'INBOX renamed' WHERE ID = :id"), {"id": root_id}
            )
            with pytest.raises(rb_writer.RekordboxUnavailable) as refused:
                rb_writer.commit_guarded(db)
    finally:
        rb_writer.close_db(db)
    assert refused.value.cause.reason == rb_writer.ADDS_ONLY_VIOLATED
    assert "runs a statement that writes directly" in refused.value.cause.message
    assert land._query(cfg, "SELECT Name FROM djmdPlaylist WHERE ID = ?", root_id) == before


@pytest.mark.rehearsal_unproven
def test_a_rehearsal_of_other_write_code_does_not_stand_for_this_code(cfg):
    """An upgrade between the rehearsal and the apply rehearses again (U1092)."""
    land._rehearse(land._land())
    (record,) = rehearsal.local_root().glob("*.json")
    body = json.loads(record.read_text())
    body["fingerprint"] = "older write code"
    record.write_text(json.dumps(body))
    shown = _shown(land._land())
    verdict = shown["rehearsal_verdict"]
    assert verdict["verdict"] == "differs-in-writes", verdict
    assert verdict["lines"][-2:] == [
        '- write code = "older write code"',
        f'+ write code = "{rehearsal_rule.fingerprint(land_cli.WRITE_SOURCES)}"',
    ]
    code, refused = _applied(land._land())
    assert code == int(ExitCode.REFUSED_BY_POLICY), refused
    assert refused["cause"]["reason"] == REQUIRED
    assert "in write code" in refused["cause"]["message"]
    assert land._landed_rows(cfg) == [] and rehearsal_rule.last_proven(VERB) is None


def test_the_rehearsal_s_copy_is_marked_adds_only_too(cfg, native_library, monkeypatch):
    """A plan read as adds only that changes what is there fails on the copy first (U1092)."""
    _cfg_, root_id = native_library
    real = landing.apply_native

    def renaming(planned, *, cfg, db, rows, declared):
        db.get_playlist(ID=root_id).Name = "INBOX renamed"
        return real(planned, cfg=cfg, db=db, rows=rows, declared=declared)

    monkeypatch.setattr(landing, "apply_native", renaming)
    database = _database(cfg)
    code, refused = drive([*land._land(), "--rehearse"])
    assert code != int(ExitCode.OK), refused
    assert rb_writer.ADDS_ONLY_VIOLATED in json.dumps(refused["cause"])
    assert _database(cfg) == database


def test_an_app_answer_over_an_adds_only_landing_lands_with_no_rehearsal(cfg):
    """The app applies over skipped, as the engine lets it (U1092)."""
    from cratekit.core import session

    refused = land._asked(land._land())
    assert refused["cause"]["detail"]["shown"]["rehearsal_verdict"]["verdict"] == "skipped"
    digest = refused["cause"]["detail"]["shown"]["digest"]
    code, decided = drive([
        "run", "decide", refused["run_id"], land.GATE, "apply", "--actor", session.APP_ACTOR,
        "--expect-digest", digest,
    ])
    assert code == int(ExitCode.OK), decided
    code, acted = drive(["--run", refused["run_id"], *land._land()])
    assert code == int(ExitCode.OK), acted
    assert len(land._landed_rows(cfg)) == 1


# A gapped playlist the landing adds to (R-2585)

NEXT = ["intake", "land", "--name", "2026-12-09 next"]


def _analyze(cfg: config.Config) -> list[tuple]:
    """(membership id, TrackNo, live) of every row in Analyze, by TrackNo."""
    return land._query(
        cfg, f'SELECT s.ID, s.TrackNo, s.{rb_writer.SOFT_DELETE_COLUMN} FROM djmdSongPlaylist s '
        'JOIN djmdPlaylist p ON p.ID = s.PlaylistID WHERE p.Name = ? ORDER BY s.TrackNo, s.ID',
        native.ANALYZE,
    )


def _one_landed_then_two_staged(cfg, silence, *, gap: bool) -> list[tuple]:
    """One landed into Analyze, its place made 3 with SQL when ``gap``, Two staged."""
    code, acted = _applied(land._land())
    assert code == int(ExitCode.OK), acted
    if gap:
        land._execute(
            cfg, "UPDATE djmdSongPlaylist SET TrackNo = 3 WHERE PlaylistID = "
            "(SELECT ID FROM djmdPlaylist WHERE Name = ?)", native.ANALYZE,
        )
    land._stage(cfg, silence, "Two.flac")
    return _analyze(cfg)


def test_the_closing_up_of_a_gap_in_analyze_is_counted_and_refused_unrehearsed(cfg, silence):
    """A gap made in Analyze with SQL, then a landing that only adds: required, refused, rehearsed."""
    before = _one_landed_then_two_staged(cfg, silence, gap=True)
    (held, place, _live), = before
    assert place == 3
    shown = _shown(NEXT)
    assert shown["plan writes"] == {"adds": 1, "changes": 1}
    assert "1 change(s) to what the library already holds" in shown["rehearsal requirement"]
    assert shown["rehearsal_verdict"]["verdict"] == "none"
    code, refused = _applied(NEXT)
    assert code == int(ExitCode.REFUSED_BY_POLICY), refused
    assert refused["cause"]["reason"] == REQUIRED
    changed = refused["cause"]["detail"]["rehearsal_requirement"]["changed"]
    assert len(changed) == 1
    assert f"the membership {held} already held in the playlist" in changed[0]
    assert "moves from place 3 to 1, as the commit closes that playlist's gaps" in changed[0]
    assert _analyze(cfg) == before

    land._rehearse(NEXT)
    code, acted = _applied(NEXT)
    assert code == int(ExitCode.OK), acted
    after = _analyze(cfg)
    assert [row[1] for row in after] == [1, 2] and after[0][0] == held


def test_a_landing_into_analyze_with_no_gap_is_still_skipped(cfg, silence):
    before = _one_landed_then_two_staged(cfg, silence, gap=False)
    assert [row[1] for row in before] == [1]
    shown = _shown(NEXT)
    assert shown["plan writes"] == {"adds": 1, "changes": 0}
    assert shown["rehearsal_verdict"]["verdict"] == "skipped"
    code, acted = _applied(NEXT)
    assert code == int(ExitCode.OK), acted
    assert [row[1] for row in _analyze(cfg)] == [1, 2]


def test_a_gap_the_plan_did_not_count_is_refused_by_the_writer_and_rolled_back(
    cfg, silence, monkeypatch
):
    """The backstop: a closing up that moves a held row under the mark never commits (R-2585)."""
    from cratekit.intake import native_plan

    before = _one_landed_then_two_staged(cfg, silence, gap=True)
    monkeypatch.setattr(native_plan, "gap_closing", lambda _db, _plan: ())
    assert _shown(NEXT)["rehearsal_verdict"]["verdict"] == "skipped"
    code, refused = _applied(NEXT)
    assert code == int(ExitCode.REFUSED_BY_POLICY), refused
    message = json.dumps(refused["cause"])
    assert rb_writer.ADDS_ONLY_VIOLATED in message
    assert "which existed before this run, from place 3 to 1" in message
    assert _analyze(cfg) == before
    assert land._query(cfg, "SELECT COUNT(*) FROM djmdContent WHERE Title LIKE '%Two%'") == [(0,)]


def _gapped_playlist(cfg, root_id: str, *, marked: bool = False) -> str:
    """A playlist under the root holding one row at place 2, or a marked one at 2 and a live at 1."""
    db = rb_writer.open_db(Path(cfg.library.db_path), require_closed=True, cfg=cfg)
    try:
        made = db.create_playlist("R-2585 gapped", parent=db.get_playlist(ID=root_id))
        content = [str(row.ID) for row in db.get_content()][:2]
        rb_writer.add_memberships(db, made, content)
        rb_writer.commit_guarded(db)
        playlist = str(made.ID)
    finally:
        rb_writer.close_db(db)
    if marked:
        land._execute(
            cfg, f"UPDATE djmdSongPlaylist SET {rb_writer.SOFT_DELETE_COLUMN} = 1 WHERE PlaylistID = ? "
            "AND TrackNo = 2", playlist,
        )
    else:
        land._execute(
            cfg, "UPDATE djmdSongPlaylist SET TrackNo = TrackNo + 1 WHERE PlaylistID = ?", playlist
        )
        land._execute(
            cfg, "DELETE FROM djmdSongPlaylist WHERE PlaylistID = ? AND TrackNo = 3", playlist
        )
    return playlist


def _members_of(cfg, playlist: str) -> list[tuple]:
    return land._query(
        cfg, f"SELECT ID, TrackNo, {rb_writer.SOFT_DELETE_COLUMN} FROM djmdSongPlaylist WHERE PlaylistID = ? "
        "ORDER BY ID", playlist,
    )


@pytest.mark.parametrize("marked", [False, True], ids=["live-gap", "marked-row-placed"])
def test_an_add_under_the_mark_into_a_gapped_playlist_is_refused_and_rolled_back(
    native_library, marked
):
    cfg, root_id = native_library
    playlist = _gapped_playlist(cfg, root_id, marked=marked)
    before = _members_of(cfg, playlist)
    db = rb_writer.open_db(Path(cfg.library.db_path), require_closed=True, cfg=cfg)
    try:
        held = {
            str(row.ContentID) for row in db.get_playlist_songs(PlaylistID=playlist)
            if not rb_writer.membership_removed(row)
        }
        other = next(str(row.ID) for row in db.get_content() if str(row.ID) not in held)
        with rb_writer.adds_only(db):
            assert rb_writer.add_memberships(db, db.get_playlist(ID=playlist), [other]) == [other]
            with pytest.raises(rb_writer.RekordboxUnavailable) as raised:
                rb_writer.commit_guarded(db)
        # ROLLED BACK, so a later commit on the same handle carries none of it.
        rb_writer.commit_guarded(db)
    finally:
        rb_writer.close_db(db)
    assert raised.value.cause.reason == rb_writer.ADDS_ONLY_VIOLATED
    assert "which existed before this run" in raised.value.cause.message
    assert _members_of(cfg, playlist) == before


def test_an_add_under_the_mark_into_a_playlist_with_no_gap_commits(native_library):
    cfg, root_id = native_library
    db = rb_writer.open_db(Path(cfg.library.db_path), require_closed=True, cfg=cfg)
    try:
        made = db.create_playlist("R-2585 whole", parent=db.get_playlist(ID=root_id))
        content = [str(row.ID) for row in db.get_content()][:2]
        rb_writer.add_memberships(db, made, content[:1])
        rb_writer.commit_guarded(db)
        with rb_writer.adds_only(db):
            rb_writer.add_memberships(db, made, content[1:])
            rb_writer.commit_guarded(db)
        playlist = str(made.ID)
    finally:
        rb_writer.close_db(db)
    assert sorted(row[1] for row in _members_of(cfg, playlist)) == [1, 2]


def test_the_gap_closing_violations_name_only_rows_the_run_did_not_make():
    planned = {"m1": ("p1", 3, 1), "m2": ("p1", 4, 2), "m3": ("p2", 2, 0)}
    assert rb_writer.gap_closing_violations(planned, ["m2"]) == [
        "closes the gaps of the playlist 'p1' by moving its membership 'm1', which existed "
        "before this run, from place 3 to 1",
        "closes the gaps of the playlist 'p2' by moving its membership 'm3', which existed "
        "before this run, from place 2 to 0",
    ]
    assert rb_writer.gap_closing_violations(planned, ["m1", "m2", "m3"]) == []
    assert rb_writer.gap_closing_violations({}, []) == []


def test_each_gap_the_plan_read_is_a_change_in_words(tmp_path):
    gaps = (("p1", "m1", 3, 1), ("p1", "m2", 5, 2))
    found = land_native.classify(_plan(_row(native.ADD, tmp_path / "new.flac"), gaps=gaps))
    assert (found.adds, found.changes) == (1, 2)
    assert found.changed == (
        "the membership m1 already held in the playlist p1 moves from place 3 to 1, "
        "as the commit closes that playlist's gaps",
        "the membership m2 already held in the playlist p1 moves from place 5 to 2, "
        "as the commit closes that playlist's gaps",
    )


def _found(*rows):
    return [
        SimpleNamespace(ID=one[0], ParentID=one[1], Attribute=0, removed=False, Name=one[2])
        for one in rows
    ]


def test_the_plan_reads_every_playlist_there_it_adds_to_by_the_write_s_own_finds(monkeypatch):
    """Batch by name under the root, Analyze when a row is added, hearts, set, label years."""
    from cratekit.intake import native_plan

    monkeypatch.setattr(rb_writer, "is_folder", lambda row: row.Attribute == 1)
    monkeypatch.setattr(rb_writer, "node_removed", lambda row: row.removed)
    named = {
        "batch": _found(("b1", "root", "batch"), ("b2", "elsewhere", "batch")),
        "2026-12": _found(("mo1", "fav", "2026-12"), ("mo9", "", "2026-12")),
        "2026-11": _found(("mo0", "elsewhere", "2026-11"), ("mo8", "0", "2026-11")),
        "the set": _found(("s1", "insp", "the set"), ("s2", "elsewhere", "the set")),
    }
    db = SimpleNamespace(get_playlist=lambda Name: named.get(Name, []))
    hearts = SimpleNamespace(
        skipped="", items=(1,), owned=(), source_id="af", folder_id="fav",
        months=("2026-11", "2026-12"),
    )
    chosen = SimpleNamespace(playlist_id="", name="the set", folder_id="insp")
    years = (SimpleNamespace(playlist_id="y1"), SimpleNamespace(playlist_id=""))
    plan = SimpleNamespace(
        batch_playlist_id="", root_id="root", playlist="batch", analyze_playlist_id="an",
        to_add=lambda: (1,), favorites=hearts, set_playlist=chosen,
        labels=SimpleNamespace(years=years),
    )
    assert native_plan.added_to(db, plan) == ("b1", "an", "af", "mo1", "s1", "y1")

    def but(**changed):
        return SimpleNamespace(**{**vars(plan), **changed})

    at_root = but(favorites=SimpleNamespace(**{**vars(hearts), "folder_id": ""}))
    assert native_plan.added_to(db, at_root) == ("b1", "an", "af", "mo8", "mo9", "s1", "y1")
    recorded = but(
        batch_playlist_id="rec", to_add=lambda: (), favorites=None,
        set_playlist=SimpleNamespace(playlist_id="set1", name="the set", folder_id="insp"),
        labels=None,
    )
    assert native_plan.added_to(db, recorded) == ("rec", "set1")
    skipped = but(favorites=SimpleNamespace(**{**vars(hearts), "skipped": "no home"}))
    assert "af" not in native_plan.added_to(db, skipped)
    unfoldered = but(set_playlist=SimpleNamespace(playlist_id="", name="the set", folder_id=""))
    assert "s1" not in native_plan.added_to(db, unfoldered)


def test_a_landing_whose_closing_up_moves_only_its_own_row_lands_unrehearsed(cfg, silence):
    """Analyze after a removal holds a marked row at 0: the append past it moves, and is the run's."""
    _one_landed_then_two_staged(cfg, silence, gap=False)
    land._execute(
        cfg, f"UPDATE djmdSongPlaylist SET {rb_writer.SOFT_DELETE_COLUMN} = 1, TrackNo = 0 "
        "WHERE PlaylistID = (SELECT ID FROM djmdPlaylist WHERE Name = ?)", native.ANALYZE,
    )
    shown = _shown(NEXT)
    assert shown["plan writes"] == {"adds": 1, "changes": 0}
    assert shown["rehearsal_verdict"]["verdict"] == "skipped"
    code, acted = _applied(NEXT)
    assert code == int(ExitCode.OK), acted
    assert sorted((row[1], row[2]) for row in _analyze(cfg)) == [(0, 1), (1, 0)]


def test_a_gap_made_after_the_rehearsal_makes_it_stale(cfg, silence):
    """The gaps are digested: a rehearsal kept before one appeared does not stand for the plan."""
    _one_landed_then_two_staged(cfg, silence, gap=False)
    land._rehearse(NEXT)
    land._execute(
        cfg, "UPDATE djmdSongPlaylist SET TrackNo = 3 WHERE PlaylistID = "
        "(SELECT ID FROM djmdPlaylist WHERE Name = ?)", native.ANALYZE,
    )
    code, refused = _applied(NEXT)
    assert code == int(ExitCode.REFUSED_BY_POLICY), refused
    assert refused["cause"]["reason"] == REQUIRED
    assert refused["cause"]["detail"]["rehearsal_verdict"]["verdict"] != "equal"
