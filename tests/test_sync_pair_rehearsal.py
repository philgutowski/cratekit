"""U1095: ``crate sync pair``'s rekordbox half on the rehearsal rule, on the pair world.

The rekordbox half is classified into adds and changes: a membership added,
and a playlist a reverse pair makes, adds; a removal and each held membership
the write moves, by the merged order or a closing up, changes. A plan that
only adds, of a verb proven, goes straight to its gate, read ``skipped``; one
that changes is refused ``rehearsal-required`` for every actor until
``sync pair --rehearse`` under its run writes the rekordbox half on a copy.
The pass rehearses before it leaves the gate waiting, so the menu bar app's
Approve reads ``equal`` or ``skipped``.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from cratekit.cli import gates, sync_pair_step
from cratekit.core import config, rb_versions, rb_writer
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import rehearsal, rehearsal_rule
from cratekit.label import catalogue
from cratekit.label.catalogue import AccountPlaylist
from cratekit.modules.outbound import account as account_module
from cratekit.sync import pair_cli
from cratekit.write import numbers, playlist_pair
from tests._sync_builders import exited, failed, pair_decide, rehearse_pair_run
from tests.cli_drive import drive
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_rehearsal_version_record import accept_off_pin, assert_refused_as_live
from tests.test_sync_pair import ACCOUNT, VERB, LivePlaylist, paired, remote, sync, writing
from tests.test_sync_pair import db as db  # noqa: PLC0414
from tests.test_sync_pair import world as world  # noqa: PLC0414
from tests.test_sync_pair_resume import CEILING, gate_the_account, write
from tests.test_sync_pair_waiting import _chain

ARGS = [*VERB, ACCOUNT]


def _gate(args=ARGS) -> dict:
    """The verb refused at its rekordbox gate: the envelope."""
    envelope = exited(drive(args), ExitCode.DECISION_REQUIRED)
    assert envelope["cause"]["detail"]["gate"] == pair_cli.REKORDBOX_GATE, envelope
    return envelope


def _shown(envelope) -> dict:
    return envelope["cause"]["detail"]["shown"]


def _as_app(run_id: str, *, gate: str = pair_cli.REKORDBOX_GATE) -> tuple[int, dict]:
    """The app's Approve: bound to the digest its window showed, continued."""
    digest = gates.waiting(gates.load(run_id)).screen.digest
    return drive([
        "run", "decide", run_id, gate, "apply", "--actor", "app", "--expect-digest", digest,
        "--continue",
    ])


def _finish(run_id: str, args=ARGS) -> dict:
    """The account gate answered by the session, and the write: its envelope."""
    exited(drive(["run", "decide", run_id, pair_cli.ACCOUNT_GATE, "apply", "--actor", "session"]))
    return exited(drive(["--run", run_id, *args]))


def _numbers(w) -> dict[str, int]:
    """Every membership of the pair's rekordbox playlist and its TrackNo, marked ones included."""
    return {
        str(row): int(number or 0)
        for row, number in w.sql(
            "SELECT ID, TrackNo FROM djmdSongPlaylist WHERE PlaylistID = ?", w.rekordbox_id
        )
    }


def _gap(w) -> None:
    """Number the pair's last live membership one past its place, a gap rekordbox leaves."""
    last = w.sql(
        "SELECT ID FROM djmdSongPlaylist WHERE PlaylistID = ? AND COALESCE(rb_local_deleted, 0) = 0 "
        "ORDER BY TrackNo DESC LIMIT 1",
        w.rekordbox_id,
    )[0][0]
    w.sql("UPDATE djmdSongPlaylist SET TrackNo = TrackNo + 1 WHERE ID = ?", last)


def _changed(run_id: str) -> list[str]:
    """Each change the rekordbox half holds, as the refusal of an unrehearsed apply names it."""
    exited(drive(["run", "decide", run_id, pair_cli.REKORDBOX_GATE, "apply", "--actor", "session"]))
    _code, refused = drive(["--run", run_id, *ARGS])
    assert refused["cause"]["reason"] == "rehearsal-required", refused
    return refused["cause"]["detail"]["rehearsal_requirement"]["changed"]


def _moves(w, after: dict[str, int]) -> list[tuple[str, int, int]]:
    """``(membership, place now, place after)`` for each live track ``after`` places elsewhere."""
    rows = w.sql(
        "SELECT ID, ContentID, TrackNo FROM djmdSongPlaylist WHERE PlaylistID = ? "
        "AND COALESCE(rb_local_deleted, 0) = 0",
        w.rekordbox_id,
    )
    return [(str(row), int(n), after[str(c)]) for row, c, n in rows if int(n) != after[str(c)]]


def _state() -> list[tuple[str, str]]:
    """Every file of the installation state but the rehearsals' own, with its digest."""
    return sorted(
        (str(path), _digest_of(path))
        for root in (config.installation_state_dir(), config.library_state_dir(config.load()))
        for path in root.rglob("*")
        if path.is_file() and "rehearsals" not in path.parts and path.suffix != ".lock"
    )


def _digest_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _no_copy(monkeypatch) -> None:
    def refused(*args, **kwargs):
        raise AssertionError("a plan that only adds was rehearsed on a copy")

    monkeypatch.setattr(rehearsal, "open_area", refused)


# The classification


def test_a_pair_plan_that_only_adds_of_a_proven_verb_is_skipped_and_the_app_applies_it(
    world, monkeypatch
):
    w = paired(world, ("1", "2"), ("1", "2"))
    w.account.playlists[ACCOUNT].append("t3")
    first = _gate()
    shown = _shown(first)
    assert shown["plan writes"] == {"adds": 1, "changes": 0}
    assert shown["rehearsal_verdict"]["verdict"] == "skipped"
    assert shown["rehearsal requirement"].startswith(rehearsal_rule.SKIPPED_WORDS)
    _no_copy(monkeypatch)
    run_id = first["run_id"]
    said = exited(rehearse_pair_run(run_id))["data"]["totals"]["rehearsal"]
    assert said["verdict"] == "skipped" and said["required"] is False
    # THE APP'S APPROVE, with no copy made.
    asked = exited(_as_app(run_id), ExitCode.DECISION_REQUIRED)
    assert asked["cause"]["detail"]["gate"] == pair_cli.ACCOUNT_GATE
    _finish(run_id)
    assert w.held() == ["1", "2", "3"]


def test_a_removal_is_refused_for_the_app_and_the_session_until_it_is_rehearsed(world):
    w = paired(world, ("1", "2", "3"), ("1", "2", "3"))
    w.account.playlists[ACCOUNT] = ["t1", "t3"]
    first = _gate()
    shown = _shown(first)
    # The removal, and the closing up that moves 3 from place 3 to 2.
    assert shown["plan writes"] == {"adds": 0, "changes": 2}
    assert shown["rehearsal_verdict"]["verdict"] == "none"
    run_id = first["run_id"]
    code, refused = _as_app(run_id)
    assert code == int(ExitCode.REFUSED_BY_POLICY), refused
    assert refused["cause"]["reason"] == "rehearsal-required"
    assert refused["cause"]["detail"]["actor"] == "app"
    assert f"crate --run {run_id} sync pair {ACCOUNT} --rehearse" in refused["cause"]["message"]
    assert w.held() == ["1", "2", "3"], "a refused apply wrote"
    # The session, on a run of its own, is refused alike.
    other = _gate()["run_id"]
    exited(drive(["run", "decide", other, pair_cli.REKORDBOX_GATE, "apply", "--actor", "session"]))
    code, again = drive(["--run", other, *ARGS])
    assert again["cause"]["reason"] == "rehearsal-required", again
    assert again["cause"]["detail"]["actor"] == "session"
    # Rehearsed under its run, then applied.
    rehearsed = exited(rehearse_pair_run(other))["data"]["totals"]["rehearsal"]
    assert rehearsed["verdict"] == "rehearsed" and rehearsed["removed"] == 1
    assert w.held() == ["1", "2", "3"], "the rehearsal wrote the live library"
    exited(drive(["--run", other, *ARGS]), ExitCode.DECISION_REQUIRED)
    _finish(other)
    assert w.held() == ["1", "3"]


@pytest.mark.rehearsal_unproven
def test_an_apply_over_an_equal_rehearsal_proves_the_verb(world):
    w = paired(world, ("1", "2", "3"), ("1", "2", "3"))
    assert rehearsal_rule.last_proven(pair_cli.VERB.name) is None
    w.account.playlists[ACCOUNT] = ["t1", "t3"]
    run_id = _gate()["run_id"]
    exited(rehearse_pair_run(run_id))
    pair_decide([run_id, pair_cli.REKORDBOX_GATE, "apply", "--actor", "session"])
    exited(drive(["--run", run_id, *ARGS]), ExitCode.DECISION_REQUIRED)
    _finish(run_id)
    proven = rehearsal_rule.last_proven(pair_cli.VERB.name)
    assert proven is not None and proven["run_id"] == run_id


def test_a_reorder_of_held_rows_is_a_change_and_each_move_is_named(world):
    w = paired(world, ("1", "2", "3"), ("1", "2", "3"))
    w.account.playlists[ACCOUNT] = ["t3", "t1", "t2"]
    first = _gate()
    assert _shown(first)["plan writes"] == {"adds": 0, "changes": 3}
    assert _changed(first["run_id"]) == [
        f"My Sunset: moves the membership {row} from place {was} to {now}"
        for row, was, now in sorted(_moves(w, {"3": 1, "1": 2, "2": 3}))
    ]


def test_a_gap_closing_up_under_an_addition_is_a_change_and_is_what_the_write_moves(world):
    w = paired(world, ("1", "2", "3"), ("1", "2", "3"))
    _gap(w)
    w.account.playlists[ACCOUNT].append("t4")
    before = _numbers(w)
    first = _gate()
    assert _shown(first)["plan writes"] == {"adds": 1, "changes": 1}
    # THE PREDICTION IS THE CLOSING UP's OWN, read from SQL.
    handle = w.open()
    try:
        predicted = playlist_pair.held_moves(
            handle,
            playlist_pair.Change(
                w.rekordbox_id, (), adds=("4",), order=("1", "2", "3", "4")
            ),
        )
        assert [(row, was, now) for row, was, now in predicted] == [
            (row, was, now) for _pl, row, was, now in numbers.held_moves(handle, [w.rekordbox_id])
        ]
    finally:
        rb_writer.close_db(handle)
    run_id = first["run_id"]
    exited(rehearse_pair_run(run_id))
    pair_decide([run_id, pair_cli.REKORDBOX_GATE, "apply", "--actor", "session"])
    exited(drive(["--run", run_id, *ARGS]), ExitCode.DECISION_REQUIRED)
    _finish(run_id)
    after = _numbers(w)
    moved = sorted((row, before[row], after[row]) for row in before if before[row] != after[row])
    assert moved == sorted(predicted), "the plan did not count what the write moved"
    assert w.held() == ["1", "2", "3", "4"]


def test_a_marked_row_an_addition_parks_at_0_is_a_change(world):
    w = paired(world, ("1", "2"), ("1", "2"))
    w.rekordbox_remove("2")
    w.account.playlists[ACCOUNT].append("t3")
    # The removal reaches the account; the addition closes the twin up, parking
    # the marked row at 0, which the guarded writer refuses on a handle marked
    # adds only (R-2585).
    first = _gate()
    assert _shown(first)["plan writes"] == {"adds": 1, "changes": 1}
    (said,) = _changed(first["run_id"])
    assert said.endswith("from place 2 to 0"), said


# What a rehearsal writes and what it may not


def test_the_rehearsal_writes_nothing_live_and_calls_no_provider(world, cfg, monkeypatch):
    w = paired(world, ("1", "2", "3"), ("1", "2", "3"))
    w.account.playlists[ACCOUNT] = ["t1", "t3"]
    run_id = _gate()["run_id"]
    database = Path(cfg.library.db_path)
    library_db = _digest_of(database)
    state = _state()

    def no_call(*args, **kwargs):
        raise AssertionError("the rehearsal called the provider")

    monkeypatch.setattr(account_module, "resolve", no_call)
    monkeypatch.setattr(catalogue, "resolve", no_call)
    rehearsed = exited(rehearse_pair_run(run_id))
    assert rehearsed["data"]["totals"]["rehearsal"]["verdict"] == "rehearsed"
    assert _digest_of(database) == library_db, "the rehearsal wrote the live database"
    assert w.on_account() == ["t1", "t3"] and w.account.taken == []
    assert _state() == state, "the rehearsal wrote a pair record, a step, a job or a held plan"
    # The run still waits at its gate, as it showed it.
    assert gates.waiting(gates.load(run_id)).gate == pair_cli.REKORDBOX_GATE


def test_an_adds_only_plan_whose_commit_moves_a_held_row_is_refused_and_rolled_back(
    world, monkeypatch
):
    w = paired(world, ("1", "2", "3"), ("1", "2", "3"))
    w.account.playlists[ACCOUNT] = ["t3", "t1", "t2"]
    before = _numbers(w)
    # A CLASSIFICATION THAT MISSED THE MOVES, so the plan went straight to its gate.
    monkeypatch.setattr(
        pair_cli, "classify", lambda planned: rehearsal_rule.Classified(adds=1, changes=0)
    )
    first = _gate()
    assert _shown(first)["rehearsal_verdict"]["verdict"] == "skipped"
    run_id = first["run_id"]
    exited(_as_app(run_id), ExitCode.DECISION_REQUIRED)
    exited(drive(["run", "decide", run_id, pair_cli.ACCOUNT_GATE, "apply", "--actor", "session"]))
    code, refused = drive(["--run", run_id, *ARGS])
    assert code != int(ExitCode.OK), refused
    assert refused["cause"]["reason"] == rb_writer.ADDS_ONLY_VIOLATED, refused
    assert _numbers(w) == before and w.held() == ["1", "2", "3"], "the refused commit landed"


# A continued run, and the pass


def test_a_continued_run_is_admitted_by_its_first_commands_rehearsal(world, monkeypatch):
    w = paired(world, ("1", "2", "3"), ("1", "2", "3"))
    gate_the_account(w.account, monkeypatch)
    # The resume suite's world: t4 added on the account, 2 swapped for 5 in rekordbox.
    w.account.playlists[ACCOUNT].append("t4")
    w.rekordbox_remove("2")
    w.rekordbox_add("5")
    first = _gate()
    assert _shown(first)["rehearsal_verdict"]["verdict"] == "none"
    run_id = first["run_id"]
    exited(rehearse_pair_run(run_id))
    pair_decide([run_id, pair_cli.REKORDBOX_GATE, "apply", "--actor", "session"])
    exited(drive(["--run", run_id, *ARGS]), ExitCode.DECISION_REQUIRED)
    exited(drive(["run", "decide", run_id, pair_cli.ACCOUNT_GATE, "apply", "--actor", "session"]))
    # STOPPED PART WAY, the rekordbox half landed: its held rows now stand moved.
    exited(write(run_id, ARGS, 1), CEILING)
    assert sorted(w.held()) == ["1", "3", "4", "5"], "rekordbox was not written first"
    done = exited(write(run_id, ARGS, 100))
    assert done["data"]["totals"]["rekordbox_added"] == 0, "rekordbox was written twice"
    assert sorted(w.on_account()) == ["t1", "t3", "t4", "t5"]


def test_a_continued_run_never_rehearsed_is_refused_as_its_first_command_was(world):
    w = paired(world, ("1", "2", "3"), ("1", "2", "3"))
    w.account.playlists[ACCOUNT] = ["t1", "t3"]
    run_id = _gate()["run_id"]
    exited(drive(["run", "decide", run_id, pair_cli.REKORDBOX_GATE, "apply", "--actor", "session"]))
    for _ in range(2):
        code, refused = drive(["--run", run_id, *ARGS])
        assert refused["cause"]["reason"] == "rehearsal-required", refused
    assert w.held() == ["1", "2", "3"]


def test_the_pass_rehearses_a_pair_plan_that_needs_one_so_the_app_reads_equal(world):
    w = paired(world, ("1", "2", "3"), ("1", "2", "3"))
    w.account.playlists[ACCOUNT] = ["t1", "t3"]
    found = sync_pair_step.plan_pairs(_chain())
    assert found["state"] == sync_pair_step.PAIRS_WAITING
    assert found["rehearsal"]["verdict"] == sync_pair_step.REHEARSAL_REHEARSED
    run_id = found["run"]
    shown = gates.waiting(gates.load(run_id)).screen.shown
    assert shown["rehearsal_verdict"]["verdict"] == "equal", "the gate's screen kept no verdict"
    assert w.held() == ["1", "2", "3"], "the pass wrote"
    asked = exited(_as_app(run_id), ExitCode.DECISION_REQUIRED)
    assert asked["cause"]["detail"]["gate"] == pair_cli.ACCOUNT_GATE
    _finish(run_id, VERB)
    assert w.held() == ["1", "3"]


def test_the_pass_reads_a_plan_that_only_adds_as_skipped_and_copies_nothing(world, monkeypatch):
    w = paired(world, ("1", "2"), ("1", "2"))
    w.account.playlists[ACCOUNT].append("t3")
    _no_copy(monkeypatch)
    found = sync_pair_step.plan_pairs(_chain())
    assert found["state"] == sync_pair_step.PAIRS_WAITING
    assert found["rehearsal"]["verdict"] == sync_pair_step.REHEARSAL_SKIPPED


def test_a_rehearsal_the_pass_could_not_make_is_said_and_the_app_is_refused(world, monkeypatch):
    w = paired(world, ("1", "2", "3"), ("1", "2", "3"))
    w.account.playlists[ACCOUNT] = ["t1", "t3"]

    def broken(*args, **kwargs):
        raise OSError("no room for the copy")

    monkeypatch.setattr(rehearsal, "open_area", broken)
    chain = _chain()
    found = sync_pair_step.plan_pairs(chain)
    assert found["rehearsal"]["verdict"] == sync_pair_step.REHEARSAL_FAILED
    named = found["message"].split("is refused until ", 1)[1]
    assert named.startswith("crate --run") and "--if-required" not in named, named
    (row,) = [one for one in chain.checks if one["title"] == sync_pair_step.PAIR]
    assert row["status"] == "warn", row
    code, refused = _as_app(found["run"])
    assert refused["cause"]["reason"] == "rehearsal-required", refused
    assert w.held() == ["1", "2", "3"]


# Round one (U1095): a continue after an upgrade, a plan held before the moves, the digest


def _stopped_after_the_rekordbox_half(w, monkeypatch) -> str:
    """The resume suite's world, rehearsed, both gates applied, stopped after rekordbox landed."""
    gate_the_account(w.account, monkeypatch)
    w.account.playlists[ACCOUNT].append("t4")
    w.rekordbox_remove("2")
    w.rekordbox_add("5")
    run_id = _gate()["run_id"]
    exited(rehearse_pair_run(run_id))
    pair_decide([run_id, pair_cli.REKORDBOX_GATE, "apply", "--actor", "session"])
    exited(drive(["--run", run_id, *ARGS]), ExitCode.DECISION_REQUIRED)
    exited(drive(["run", "decide", run_id, pair_cli.ACCOUNT_GATE, "apply", "--actor", "session"]))
    exited(write(run_id, ARGS, 1), CEILING)
    assert sorted(w.held()) == ["1", "3", "4", "5"], "rekordbox was not written first"
    return run_id


def test_a_continue_whose_rekordbox_half_landed_asks_no_rehearsal_after_an_upgrade(
    world, monkeypatch
):
    w = paired(world, ("1", "2", "3"), ("1", "2", "3"))
    run_id = _stopped_after_the_rekordbox_half(w, monkeypatch)
    # THE WRITE CODE CHANGED SINCE THE REHEARSAL, as an upgrade between the commands.
    monkeypatch.setattr(rehearsal_rule, "fingerprint", lambda sources: "0" * 64)
    said = exited(rehearse_pair_run(run_id))["data"]["totals"]["rehearsal"]
    assert said["verdict"] == "skipped" and "is left to make" in said["reason"], said
    done = exited(write(run_id, ARGS, 100))
    assert done["data"]["totals"]["rekordbox_added"] == 0, "rekordbox was written twice"
    assert sorted(w.on_account()) == ["t1", "t3", "t4", "t5"]


def test_a_plan_held_before_its_moves_were_read_is_planned_again(world):
    from cratekit.sync import held_plan, pair_check

    w = paired(world, ("1", "2", "3"), ("1", "2", "3"))
    w.account.playlists[ACCOUNT] = ["t3", "t1", "t2"]
    run_id = _gate()["run_id"]
    where = held_plan.path(run_id)
    document = json.loads(where.read_text())
    del document["extra"][pair_check.MOVES_READ]
    where.write_text(json.dumps(document))
    again = exited(drive(["--run", run_id, *ARGS]), ExitCode.DECISION_REQUIRED)
    said = _shown(again)["planned again"]
    assert "before it read what its write moves" in said, said
    assert _shown(again)["plan writes"] == {"adds": 0, "changes": 3}


def test_a_rehearsal_of_a_plan_without_a_gap_is_no_rehearsal_of_the_plan_with_one(world):
    w = paired(world, ("1", "2", "3"), ("1", "2", "3"))
    w.account.playlists[ACCOUNT] = ["t1", "t3"]
    first = _gate()
    exited(rehearse_pair_run(first["run_id"]))
    # THE SAME TRACKS, the last now numbered past a gap, so the write moves it further.
    _gap(w)
    second = _gate()
    assert _shown(second)["rehearsal_verdict"]["verdict"] == "none"
    assert (
        gates.load(second["run_id"]).offers[pair_cli.REKORDBOX_GATE]
        != gates.load(first["run_id"]).offers[pair_cli.REKORDBOX_GATE]
    )


# Round two (U1095): a continue with one of two pairs landed, and its rehearsal's key

SECOND = "acc-second"


def _two_pairs(world, monkeypatch):
    """Two marked pairs, each with a rekordbox removal; the second sorts first and owes two account writes."""
    w = paired(world, ("1", "2", "3"), ("1", "2", "3"))
    other = w.make("Other Mix", ("4", "5", "6"))
    w.account.playlists[SECOND] = [remote(one) for one in ("4", "5", "6")]
    w.catalogue.playlists[SECOND] = LivePlaylist(w, SECOND)
    w.catalogue.account.append(AccountPlaylist(playlist_id=SECOND, name="Other Mix"))
    assert sync([*VERB, SECOND, "--rekordbox", other])[0] == int(ExitCode.OK)
    gate_the_account(w.account, monkeypatch)
    w.account.playlists[ACCOUNT].remove("t2")
    w.account.playlists[SECOND].remove("t5")
    w.sql(
        "UPDATE djmdSongPlaylist SET rb_local_deleted = 1 WHERE PlaylistID = ? AND ContentID = ?",
        other, "6",
    )
    with writing(w) as handle:
        handle.add_to_playlist(handle.get_playlist(ID=other), "7")
    return w, other


def _stopped_part_way(w) -> str:
    """Every pair planned, rehearsed, both gates applied, stopped after the first pair's rekordbox half."""
    run_id = exited(drive(VERB), ExitCode.DECISION_REQUIRED)["run_id"]
    exited(rehearse_pair_run(run_id))
    pair_decide([run_id, pair_cli.REKORDBOX_GATE, "apply", "--actor", "session"])
    exited(drive(["--run", run_id, *VERB]), ExitCode.DECISION_REQUIRED)
    exited(drive(["run", "decide", run_id, pair_cli.ACCOUNT_GATE, "apply", "--actor", "session"]))
    exited(write(run_id, VERB, 1), CEILING)
    assert w.held() == ["1", "2", "3"], "the second pair's rekordbox half landed before the stop"
    return run_id


def test_a_continue_with_one_of_two_pairs_landed_rehearses_only_the_other(world, monkeypatch):
    w, other = _two_pairs(world, monkeypatch)
    run_id = _stopped_part_way(w)
    monkeypatch.setattr(rehearsal_rule, "fingerprint", lambda sources: "1" * 64)
    refused = failed(write(run_id, VERB, 100))
    assert refused["cause"]["reason"] == "rehearsal-required", refused
    said = exited(rehearse_pair_run(run_id))["data"]["totals"]["rehearsal"]
    assert (said["verdict"], said["pairs_written"]) == ("rehearsed", 1), said
    exited(write(run_id, VERB, 100))
    assert w.held() == ["1", "3"]


def test_a_rehearsal_of_part_of_a_plan_is_no_rehearsal_of_the_whole_for_another_run(
    world, monkeypatch
):
    w, other = _two_pairs(world, monkeypatch)
    database = Path(w.cfg.library.db_path)
    record = config.state_path("playlist_pairs", w.cfg)
    before, held = database.read_bytes(), record.read_bytes()
    account = {key: list(value) for key, value in w.account.playlists.items()}
    run_id = _stopped_part_way(w)
    monkeypatch.setattr(rehearsal_rule, "fingerprint", lambda sources: "1" * 64)
    exited(rehearse_pair_run(run_id))
    # THE LIBRARY, THE PAIRS AND THE ACCOUNT PUT BACK: the same plan again. The pairs too since
    # U1220, or the older database's count lets go of what they remember of the later one.
    database.write_bytes(before)
    record.write_bytes(held)
    w.account.playlists.clear()
    w.account.playlists.update(account)
    again = exited(drive(VERB), ExitCode.DECISION_REQUIRED)
    assert gates.load(again["run_id"]).offers[pair_cli.REKORDBOX_GATE] == gates.load(
        run_id
    ).offers[pair_cli.REKORDBOX_GATE], "not the same plan"
    assert _shown(again)["rehearsal_verdict"]["verdict"] == "none"


def _rows_of(w, playlist_id: str) -> list[str]:
    return [
        str(row[0])
        for row in w.sql(
            "SELECT ContentID FROM djmdSongPlaylist WHERE PlaylistID = ? AND COALESCE(rb_local_deleted, 0) = 0",
            playlist_id,
        )
    ]


def test_an_older_database_beside_newer_pair_memory_plans_no_removal_and_puts_tracks_back(
    world, monkeypatch
):
    """U1220: the test above as it was set up before, the pairs left at the later sync."""
    w, other = _two_pairs(world, monkeypatch)
    database = Path(w.cfg.library.db_path)
    before = database.read_bytes()
    account = {key: list(value) for key, value in w.account.playlists.items()}
    run_id = _stopped_part_way(w)
    monkeypatch.setattr(rehearsal_rule, "fingerprint", lambda sources: "1" * 64)
    exited(rehearse_pair_run(run_id))
    database.write_bytes(before)
    w.account.playlists.clear()
    w.account.playlists.update(account)

    envelope = exited(sync(VERB))

    assert envelope["data"]["totals"]["account_removed"] == 0
    # The pair whose rekordbox half had landed: the track the older database lacks is put back
    # there. The one a person took off the account before the copy comes back, as its warning says
    # one taken off since the last sync that database holds may: rekordbox still has it, and with
    # nothing remembered of when, neither side is taken from.
    assert sorted(w.account.playlists[SECOND]) == ["t4", "t5", "t6", "t7"]
    assert sorted(_rows_of(w, other)) == ["4", "5", "6", "7"]
    # The other was last remembered from that very database, so what was taken off it still is.
    assert (w.held(), w.on_account()) == (["1", "3"], ["t1", "t3"])


def test_a_rehearsal_under_a_run_whose_steps_cannot_be_read_says_so(world, monkeypatch):
    from cratekit.sync import held_plan

    w, other = _two_pairs(world, monkeypatch)
    run_id = exited(drive(VERB), ExitCode.DECISION_REQUIRED)["run_id"]
    held_plan.steps_path(run_id).write_text("{not json")
    code, said = rehearse_pair_run(run_id)
    assert pair_cli.STEPS_UNREAD in {one["code"] for one in said.get("warnings") or ()}, said


@pytest.mark.rehearsal_unproven
def test_a_plan_writing_nothing_in_rekordbox_needs_no_rehearsal_of_an_unproven_verb(
    world, monkeypatch
):
    """The account half alone, the verb never proven: skipped, and nothing copied."""
    w = paired(world, ("1",), ("1",))
    w.rekordbox_add("2")
    first = _gate()
    shown = _shown(first)
    assert shown["plan writes"] == {"adds": 0, "changes": 0}
    assert shown["rehearsal_verdict"]["verdict"] == "skipped", shown
    _no_copy(monkeypatch)
    said = exited(rehearse_pair_run(first["run_id"]))["data"]["totals"]["rehearsal"]
    assert said["verdict"] == "skipped", said
    assert rehearsal_rule.last_proven(pair_cli.VERB.name) is None


@pytest.mark.parametrize("accepted", [True, False], ids=["accepted", "not accepted"])
def test_a_rehearsal_off_the_pin_answers_as_the_version_record_does(world, cfg, monkeypatch, accepted):
    """U1099: off the pin, an accepted version rehearses the removal the live verb then applies."""
    w = paired(world, ("1", "2", "3"), ("1", "2", "3"))
    w.account.playlists[ACCOUNT] = ["t1", "t3"]
    run_id = _gate()["run_id"]
    live = accept_off_pin(monkeypatch, cfg, accepted=accepted)
    code, rehearsed = rehearse_pair_run(run_id)
    if not accepted:
        assert_refused_as_live(code, rehearsed, cfg)
        return
    facts = exited((code, rehearsed))["data"]["totals"]["rehearsal"]
    assert facts["verdict"] == "rehearsed" and facts["removed"] == 1
    assert rb_versions.record_path().read_bytes() == live, "the rehearsal wrote the live record"
    pair_decide([run_id, pair_cli.REKORDBOX_GATE, "apply", "--actor", "session"])
    exited(drive(["--run", run_id, *ARGS]), ExitCode.DECISION_REQUIRED)
    _finish(run_id)
    assert w.held() == ["1", "3"]
