"""``route inbox`` and ``route pending`` on the rehearsal rule, always rehearsed (U1194).

An apply no equal rehearsal covers is refused before it writes, for every
actor; ``--rehearse`` makes the same pass on a copy with the library state
redirected, the live database, routing ledger and session log left as they
were; and an apply after an equal rehearsal writes and proves the verb. What
writes nothing is never refused.
"""

from __future__ import annotations

import contextlib
import dataclasses
import sqlite3
from pathlib import Path

import pytest

from cratekit.cli.verbs import route_inbox, route_pending
from cratekit.core import config, rb_writer, session
from cratekit.core.cause import refuse
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import rehearsal_rule
from cratekit.write import filing, rebuild, routing_cli, routing_pass
from tests import _rehearse_witness as witness
from tests.test_resort_scope import BATCH, GENRE_SUB, _below, _drive, _exited
from tests.test_resort_scope import _platform_seams as _platform_seams  # noqa: PLC0414 - fixture
from tests.test_resort_scope import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_resort_scope import both_native as both_native  # noqa: PLC0414 - fixture
from tests.test_resort_scope import configured as configured  # noqa: PLC0414 - fixture
from tests.test_resort_scope import library as library  # noqa: PLC0414 - fixture
from tests.test_resort_scope import tagged as tagged  # noqa: PLC0414 - fixture
from tests.test_tree_write_intent import FILED, PENDING_SESSION
from tests.test_tree_write_intent import arrived as arrived  # noqa: PLC0414 - fixture
from tests.test_tree_write_intent import intended as intended  # noqa: PLC0414 - fixture

GATE = "route.inbox.apply"
INBOX = ["route", "inbox"]
PENDING = ["route", "pending", "--session", PENDING_SESSION]


def _other_write_code(monkeypatch) -> None:
    real = rehearsal_rule.fingerprint
    monkeypatch.setattr(rehearsal_rule, "fingerprint", lambda sources: real(sources) + "-changed")


def _unrehearsed(answer: tuple[int, dict], command: str) -> dict:
    """The refusal of an apply no equal rehearsal covers, its verdict and command read."""
    code, out = answer
    assert code != int(ExitCode.OK), out
    assert out["cause"]["reason"] == "rehearsal-required", out
    assert command in out["cause"]["message"], out["cause"]["message"]
    assert out["cause"]["detail"]["rehearse"] == command
    return out["cause"]["detail"]["rehearsal_verdict"]


def _answered(actor: str) -> tuple[int, dict]:
    code, refused = _drive(INBOX)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    digest = refused["cause"]["detail"]["shown"]["digest"]
    decided, said = _drive(["run", "decide", refused["run_id"], GATE, "apply", "--actor", actor,
                            "--expect-digest", digest])
    assert decided == int(ExitCode.OK), said
    return _drive(["--run", refused["run_id"], *INBOX])


def _facts(envelope: dict) -> dict:
    assert envelope["data"]["totals"]["reason"] == "rehearsed", envelope
    return envelope["data"]["totals"]["rehearsal"]


# ── route inbox ──


@pytest.mark.parametrize("actor", ["session", "app"])
def test_an_unrehearsed_inbox_is_refused_after_the_answer_and_files_nothing(arrived, actor):
    cfg = config.load()
    before = _below(cfg, arrived["genre"])
    found = _unrehearsed(_answered(actor), "crate route inbox --rehearse")
    assert found["verdict"] == "none"
    assert _below(cfg, arrived["genre"]) == before


@pytest.mark.rehearsal_unproven
def test_an_inbox_rehearsal_files_on_the_copy_alone_then_the_apply_files_and_proves(arrived):
    cfg = config.load()
    before = witness.live(cfg)
    rehearsed = _exited(_drive([*INBOX, "--rehearse"]))
    assert witness.live(cfg) == before, "the rehearsal wrote the live library"
    assert witness.areas_left(cfg) == []
    facts = _facts(rehearsed)
    assert facts["added"] == 2 and facts["skipped"] == 0 and facts["area removed"] is True, facts
    (said,) = [w for w in rehearsed["warnings"] if w["code"] == route_inbox.REHEARSED]
    assert "the database (" in said["message"]
    assert rehearsal_rule.last_proven(route_inbox.VERB.name) is None

    _code, asked = _drive(INBOX)
    shown = asked["cause"]["detail"]["shown"]
    assert shown["rehearsal_verdict"]["verdict"] == "equal", shown
    assert shown["digest"] == facts["plan_digest"]
    _exited(_answered("session"))
    assert _below(cfg, arrived["genre"])[FILED] == {"2"}
    assert _below(cfg, arrived["intake"]) == {BATCH: {"1", "2"}}
    assert rehearsal_rule.last_proven(route_inbox.VERB.name)["rehearsal_run"] == facts["run"]


def test_an_inbox_rehearsed_over_other_files_or_by_other_write_code_is_refused(arrived, monkeypatch):
    cfg = config.load()
    _exited(_drive([*INBOX, "--rehearse"]))
    with monkeypatch.context() as patched:
        _other_write_code(patched)
        found = _unrehearsed(_answered("session"), "crate route inbox --rehearse")
        assert found["verdict"] == "differs-in-writes" and found["lines"]
    monkeypatch.setattr(
        rebuild, "read_truth",
        lambda path: rebuild.Truth(location=str(path), genre=GENRE_SUB, energy=9),
    )
    found = _unrehearsed(_answered("session"), "crate route inbox --rehearse")
    assert found["verdict"] == "differs-in-writes" and found["lines"]
    assert _below(cfg, arrived["genre"]) == {}


def test_an_empty_intake_folder_answers_as_it_did_and_rehearses_nothing(arrived, monkeypatch):
    monkeypatch.setattr(routing_cli, "_inbox_files", lambda folder: [])
    applied = _exited(_drive(["-d", f"{GATE}=apply", *INBOX]))
    assert applied["outcome"] == "no_op"
    assert applied["data"]["totals"]["reason"] == "inbox-empty"
    rehearsed = _exited(_drive([*INBOX, "--rehearse"]))
    assert rehearsed["outcome"] == "no_op"
    assert rehearsed["data"]["totals"]["reason"] == "inbox-empty"


def _sql(cfg, statement: str, *values) -> list:
    with contextlib.closing(sqlite3.connect(Path(cfg.library.db_path))) as conn:
        found = conn.execute(statement, values).fetchall()
        conn.commit()
    return found


def test_a_file_imported_after_the_rehearsal_is_no_rehearsal_of_filing_it(arrived):
    """Skipped on the copy for want of a row, so the apply that would file it is refused."""
    cfg = config.load()
    ((path,),) = _sql(cfg, "SELECT FolderPath FROM djmdContent WHERE ID = '2'")
    _sql(cfg, "UPDATE djmdContent SET FolderPath = '/nowhere/Puls.flac' WHERE ID = '2'")
    facts = _facts(_exited(_drive([*INBOX, "--rehearse"])))
    assert facts["added"] == 0 and facts["skipped"] > 0, facts
    # THE SAME LIBRARY is covered, and the apply files nothing, as its rehearsal did.
    _code, asked = _drive(INBOX)
    assert asked["cause"]["detail"]["shown"]["rehearsal_verdict"]["verdict"] == "equal"
    _sql(cfg, "UPDATE djmdContent SET FolderPath = ? WHERE ID = '2'", path)
    before = _below(cfg, arrived["genre"])
    found = _unrehearsed(_answered("session"), "crate route inbox --rehearse")
    assert found["verdict"] == "differs-in-writes"
    assert "a new membership" in str(found["lines"]), found
    assert _below(cfg, arrived["genre"]) == before


def test_a_membership_or_a_gap_that_moved_after_the_rehearsal_is_no_rehearsal(arrived):
    cfg = config.load()
    _exited(_drive([*INBOX, "--rehearse"]))
    _exited(_answered("session"))
    # EVERY PLACEMENT IS HELD NOW, so the plan's own digest covers another write.
    _code, asked = _drive(INBOX)
    found = asked["cause"]["detail"]["shown"]["rehearsal_verdict"]
    assert found["verdict"] == "differs-in-writes" and "already there" in str(found["lines"])
    # A NEW MEMBERSHIP BESIDE A HELD ONE OUT OF PLACE names the move its commit makes.
    ((sub_id,),) = _sql(
        cfg, "SELECT PlaylistID FROM djmdSongPlaylist WHERE ContentID = '2' AND PlaylistID IN "
        "(SELECT ID FROM djmdPlaylist WHERE Name = ?)", GENRE_SUB,
    )
    _sql(cfg, "UPDATE djmdSongPlaylist SET ContentID = '1', TrackNo = 7 WHERE PlaylistID = ?", sub_id)
    facts = _facts(_exited(_drive([*INBOX, "--rehearse"])))
    assert "moves from place 7 to 1" in str(facts["changed"]), facts


def test_a_write_that_would_do_otherwise_than_was_judged_writes_nothing(arrived, monkeypatch):
    """The row lands between the plan and the write, so the write's own check stops it."""
    cfg = config.load()
    _exited(_drive([*INBOX, "--rehearse"]))
    real = routing_cli._inbox_filing
    asked = []

    def moved(*args):
        asked.append(1)
        found = real(*args)
        return filing.Filing(found.lines[:1]) if len(asked) == 3 else found

    monkeypatch.setattr(routing_cli, "_inbox_filing", moved)
    code, out = _answered("session")
    assert code != int(ExitCode.OK) and out["cause"]["reason"] == "decision-stale", out
    assert len(asked) == 3 and _below(cfg, arrived["genre"]) == {}


# ── route pending ──


def _outstanding(cfg: config.Config) -> list[str]:
    return [one.location for one in routing_pass.read(cfg).outstanding(PENDING_SESSION)]


def test_an_unrehearsed_pending_pass_is_refused_before_it_writes(intended):
    cfg = config.load()
    before = witness.live(cfg)
    command = f"crate route pending --session {PENDING_SESSION} --rehearse"
    code, out = _drive(PENDING)
    found = _unrehearsed((code, out), command)
    assert found["verdict"] == "none"
    assert out["cause"]["message"].endswith(f"rehearse it with {command}, then run it again")
    assert witness.live(cfg) == before, "a refused pass wrote the live library"
    assert _below(cfg, intended["genre"]) == {} and len(_outstanding(cfg)) == 1


@pytest.mark.rehearsal_unproven
def test_a_pending_rehearsal_leaves_the_ledger_outstanding_then_the_pass_places_and_proves(intended):
    cfg = config.load()
    before = witness.live(cfg)
    rehearsed = _exited(_drive([*PENDING, "--rehearse"]))
    assert witness.live(cfg) == before, "the rehearsal wrote the live library or its ledger"
    assert witness.areas_left(cfg) == [] and len(_outstanding(cfg)) == 1
    facts = _facts(rehearsed)
    assert (facts["placed"], facts["runs"], facts["integrity"]) == (1, 1, "ok")
    (said,) = rehearsed["warnings"]
    assert said["code"] == route_pending.REHEARSED and "no run was closed" in said["message"]

    passed = _exited(_drive(PENDING))
    assert passed["data"]["totals"]["rehearsal_verdict"]["verdict"] == "equal"
    assert {"1"} in _below(cfg, intended["genre"]).values() and _outstanding(cfg) == []
    assert rehearsal_rule.last_proven(route_pending.VERB.name)["rehearsal_run"] == facts["run"]


def test_a_pending_pass_of_another_scope_or_other_write_code_is_refused(intended, monkeypatch):
    cfg = config.load()
    _exited(_drive([*PENDING, "--rehearse"]))
    # EVERY OPEN RUN is another scope than the one run rehearsed.
    found = _unrehearsed(_drive(["route", "pending"]), "crate route pending --rehearse")
    assert found["verdict"] == "none"
    _other_write_code(monkeypatch)
    found = _unrehearsed(_drive(PENDING), f"crate route pending --session {PENDING_SESSION} --rehearse")
    assert found["verdict"] == "differs-in-writes"
    assert _below(cfg, intended["genre"]) == {} and len(_outstanding(cfg)) == 1


def test_a_track_filed_by_hand_after_the_rehearsal_is_no_rehearsal_of_the_pass(intended):
    """The rehearsal placed it; the pass would find it there, so the pass is another one."""
    cfg = config.load()
    _exited(_drive([*PENDING, "--rehearse"]))
    live = routing_cli.plan_pending(cfg, (PENDING_SESSION,))
    held = dataclasses.replace(
        live, filing=filing.Filing(tuple((*line[:3], filing.HELD) for line in live.filing.lines))
    )
    gapped = dataclasses.replace(
        live, filing=filing.Filing(live.filing.lines, (("pl-1", "song-1", 3, 1),))
    )
    assert len({live.digest, held.digest, gapped.digest}) == 3
    assert "moves from place 3 to 1" in str(route_pending.classify(gapped).changed)
    assert route_pending.classify(gapped).changes == route_pending.classify(live).changes + 1


def test_a_pass_that_places_nothing_is_never_refused(intended, monkeypatch):
    """No imported row to place: the pass runs unrehearsed, writes nothing and refuses nothing."""
    cfg = config.load()
    monkeypatch.setattr(routing_pass, "content_rows", lambda handle: [])
    opened = []
    real = rb_writer.commit_guarded
    monkeypatch.setattr(
        rb_writer, "commit_guarded", lambda *a, **k: opened.append(a) or real(*a, **k)
    )
    _exited(_drive(PENDING))
    assert opened == [] and len(_outstanding(cfg)) == 1
    rehearsed = _exited(_drive([*PENDING, "--rehearse"]))
    assert rehearsed["outcome"] == "no_op"
    assert rehearsed["data"]["totals"]["reason"] == "nothing-to-place"


def test_a_run_that_cannot_be_placed_stops_only_itself_and_the_runs_after_it(intended, monkeypatch):
    """A second run naming a tree still on the bridge: the first is rehearsed and placed."""
    cfg = config.load()
    (first,) = routing_pass.read(cfg).outstanding(PENDING_SESSION)
    stuck = f"{PENDING_SESSION}-stuck"
    routing_pass.record_intents(cfg, [dataclasses.replace(first, session_id=stuck)])
    real = routing_pass.writable
    planned = []

    def one_stuck(cfg_, db, placed, **more):
        if placed and placed[0].intent.session_id == stuck:
            planned.append(1)
            raise refuse("tree-unconverged", "that tree is on the bridge", origin=("test",))
        return real(cfg_, db, placed, **more)

    monkeypatch.setattr(routing_pass, "writable", one_stuck)
    rehearsed = _exited(_drive(["route", "pending", "--rehearse"]))
    assert _facts(rehearsed)["runs"] == 1
    assert stuck in rehearsed["warnings"][0]["message"], rehearsed["warnings"]

    code, out = _drive(["route", "pending"])

    assert code != int(ExitCode.OK) and out["cause"]["reason"] == "tree-unconverged", out
    assert {"1"} in _below(cfg, intended["genre"]).values() and _outstanding(cfg) == []
    assert len(routing_pass.read(cfg).outstanding(stuck)) == 1
    # AND ALONE it is refused as it always was, rehearsed or not.
    for more in ([], ["--rehearse"]):
        code, out = _drive(["route", "pending", "--session", stuck, *more])
        assert code != int(ExitCode.OK) and out["cause"]["reason"] == "tree-unconverged", out


def test_a_pending_rehearsal_closes_the_copys_run_and_leaves_the_live_one_open(intended, monkeypatch):
    """The session log is carried, so the close is rehearsed too, on the copy alone."""
    cfg = config.load()
    log = session.log_dir(cfg)
    log.mkdir(parents=True, exist_ok=True)
    (log / "kept-by-hand.txt").write_text("")
    seen = []
    monkeypatch.setattr(
        routing_cli, "_close_if_settled",
        lambda area_cfg, one: seen.append((one, sorted(p.name for p in session.log_dir(area_cfg).glob("*")))),
    )
    before = witness.live(cfg)
    _exited(_drive([*PENDING, "--rehearse"]))
    ((one, names),) = seen
    assert one == PENDING_SESSION and "kept-by-hand.txt" in names
    assert witness.live(cfg) == before


def test_nothing_outstanding_is_a_no_op_rehearsed_or_not(both_native):
    for argv in (["route", "pending"], ["route", "pending", "--rehearse"]):
        answered = _exited(_drive(argv))
        assert answered["outcome"] == "no_op" and answered["data"]["items"] == []


def test_a_settled_run_still_closes_with_no_rehearsal(intended, monkeypatch):
    """A run whose every track is settled closes and writes no database row, so it is not refused."""
    cfg = config.load()
    monkeypatch.setattr(
        routing_pass, "read", lambda cfg: routing_pass.Ledger(intents=())
    )
    closed = []
    monkeypatch.setattr(routing_cli, "_close_if_settled", lambda cfg, one: closed.append(one))
    _exited(_drive(PENDING))
    assert closed == [PENDING_SESSION]
    assert _below(cfg, intended["genre"]) == {}


def test_a_copy_that_plans_other_placements_refuses_the_rehearsal(intended, monkeypatch):
    """The copy is held to the live plan, so a rehearsal never records a pass it did not make."""
    cfg = config.load()
    real = routing_cli.plan_pending
    monkeypatch.setattr(
        routing_cli, "plan_pending",
        lambda *a: routing_cli.PendingPlan([{**real(*a).items[0], "playlist": "Other/Place"}]),
    )
    code, out = _drive([*PENDING, "--rehearse"])
    assert code != int(ExitCode.OK)
    assert out["cause"]["reason"] == "rehearsal-copy-incomplete", out
    assert witness.areas_left(cfg) == [] and len(_outstanding(cfg)) == 1
