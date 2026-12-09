"""U1089: what a sync's pair step reads off ``crate sync pair``, driven on the pair world.

The plan says, on its gate's screen, each pair's changes with both playlists
named (``pairs to sync``), how many pairs it writes (``pairs waiting``) and
the call ceiling the writing command needs (``calls to continue``); a plan
with nothing to write asks no gate. :func:`cratekit.cli.sync_pair_step.read`
reads the real refusal and the real no op into the pass's ``summary.pairs``.
"""

from __future__ import annotations

from cratekit.cli import gates, sync_pair_step
from cratekit.core import jobs
from cratekit.core.exit_codes import ExitCode
from cratekit.sync import pair_cli, pair_screen
from tests._sync_builders import exited
from tests.cli_drive import drive
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import ACCOUNT, NAME, VERB, paired, sync
from tests.test_sync_pair import db as db  # noqa: PLC0414
from tests.test_sync_pair import world as world  # noqa: PLC0414


def _at_the_gate():
    """``crate sync pair`` of every marked pair, refused at its first gate: code and envelope."""
    code, envelope = drive(VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), envelope
    assert envelope["cause"]["detail"]["gate"] == pair_cli.REKORDBOX_GATE
    return code, envelope


def _shown(envelope) -> dict:
    return envelope["cause"]["detail"]["shown"]


def _row(envelope) -> dict:
    (row,) = _shown(envelope)[pair_screen.PAIRS_FACT]
    return row


def test_a_track_added_on_the_account_and_owned_goes_into_the_twin_and_the_account_writes_nothing(
    world,
):
    w = paired(world, ("1",), ("1",))
    w.account.playlists[ACCOUNT].append("t2")
    _code, envelope = _at_the_gate()
    row = _row(envelope)
    assert (row["rekordbox_adds"], row["rekordbox_removes"]) == (1, 0)
    assert (row["account_adds"], row["account_removes"], row["acquire"]) == (0, 0, 0)
    assert row["account"] == NAME and row["twin"] == "My Sunset" and row["writes"] is True
    assert _shown(envelope)[pair_screen.WAITING_FACT] == 1
    # Approved, the twin holds it and the account holds what it held.
    assert sync(VERB)[0] == int(ExitCode.OK)
    assert w.held() == ["1", "2"] and w.on_account() == ["t1", "t2"]


def test_a_track_the_library_lacks_is_queued_once_and_a_second_plan_queues_it_not_again(world):
    w = paired(world, ("1",), ("1",))
    w.account.playlists[ACCOUNT].append("t-missing")
    w.codes["t-missing"] = "GBZZZ2600098"
    _code, envelope = _at_the_gate()
    assert _row(envelope)["acquire"] == 1 and _row(envelope)["rekordbox_adds"] == 0
    applied = exited(sync(VERB))
    assert len(applied["data"]["totals"]["queued_jobs"]) == 1
    # THE SECOND PLAN QUEUES NOTHING, and with nothing else to write asks no gate.
    code, again = drive(VERB)
    assert code == int(ExitCode.OK) and again["outcome"] == "no_op", again
    assert again["data"]["totals"]["acquire"] == 0
    assert again["data"]["totals"]["queued_jobs"] == []
    assert pair_cli.AWAITING in {one["code"] for one in again["warnings"]}
    with jobs.open_store() as store:
        queued = [job for job in jobs.list_jobs(store) if sync_pair_step.pair_download(job)]
    assert len(queued) == 1


def test_a_track_removed_in_rekordbox_is_planned_off_the_account(world):
    w = paired(world, ("1", "2"), ("1", "2"))
    w.rekordbox_remove("2")
    _code, envelope = _at_the_gate()
    row = _row(envelope)
    assert (row["account_removes"], row["account_adds"]) == (1, 0)
    assert (row["rekordbox_adds"], row["rekordbox_removes"]) == (0, 0)
    assert sync(VERB)[0] == int(ExitCode.OK)
    assert w.on_account() == ["t1"]


def test_no_marked_pair_plans_nothing_and_asks_no_gate(world):
    w = world(account=("1",), rekordbox=("1",))
    # No plain playlist of your own left in rekordbox, so discovery pairs none either.
    w.sql("UPDATE djmdPlaylist SET rb_local_deleted = 1 WHERE ID = ?", w.rekordbox_id)
    code, envelope = drive(VERB)
    assert code == int(ExitCode.OK) and envelope["outcome"] == "no_op", envelope
    assert gates.load(envelope["run_id"]).open_gate is None
    assert gates.waiting(gates.load(envelope["run_id"])) is None
    assert sync_pair_step.read(code, envelope)["state"] == sync_pair_step.PAIRS_SAME


def test_a_pair_already_the_same_list_asks_no_gate_and_says_so(world):
    paired(world, ("1", "2"), ("1", "2"))
    code, envelope = drive(VERB)
    assert code == int(ExitCode.OK) and envelope["outcome"] == "no_op", envelope
    assert gates.load(envelope["run_id"]).open_gate is None
    read = sync_pair_step.read(code, envelope)
    assert read["state"] == sync_pair_step.PAIRS_SAME and read["waiting"] == 0
    assert "already the same list" in read["message"]


def test_the_step_reads_the_real_gate_refusal_as_pairs_waiting(world):
    w = paired(world, ("1",), ("1",))
    w.account.playlists[ACCOUNT].append("t3")
    code, envelope = _at_the_gate()
    read = sync_pair_step.read(code, envelope)
    assert read["state"] == sync_pair_step.PAIRS_WAITING
    assert read["waiting"] == 1
    assert read["run"] == envelope["run_id"] and read["gate"] == pair_cli.REKORDBOX_GATE
    assert read["on_hold"] == [] and read["left_out"] == []
    # THE CEILING A CONTINUE NEEDS, named against the configured one.
    calls = read["calls"]
    assert isinstance(calls["calls"], int) and calls["calls"] >= 1
    assert read["calls"] == _shown(envelope)[pair_screen.CALLS_FACT]


def test_the_gate_names_the_ceiling_the_writing_command_needs_beside_the_configured(world):
    w = paired(world, ("1",), ("1",))
    w.account.playlists[ACCOUNT].append("t4")
    _code, envelope = _at_the_gate()
    calls = _shown(envelope)[pair_screen.CALLS_FACT]
    from cratekit.core import config as config_module
    from cratekit.core import provider_gate

    settings = provider_gate.GateSettings.from_config(config_module.load())
    assert calls["calls"] >= settings.calls_per_command
    assert calls["calls_per_hour"] == provider_gate.hour_to_name(calls["calls"], settings)


# Round one (U1089): a quiet sync still waits when the record would move, and a
# waiting run is planned afresh.


def _chain():
    from cratekit.cli import sync_land, tail

    return tail.Chain(
        progress=None, namespace="sync.land", title="sync land", steps=sync_land.PAIRED_STEPS,
        origin=("test",), again="again",
    )


def test_a_change_made_on_both_sides_still_moves_the_record_so_a_later_removal_holds(world):
    """Added on both sides alike, nothing is written, but the base must take the track."""
    w = paired(world, ("1", "2"), ("1", "2"))
    w.account.playlists[ACCOUNT].append("t5")
    w.rekordbox_add("5")
    _code, envelope = _at_the_gate()
    assert _row(envelope)["writes"] is True and _row(envelope)["rekordbox_adds"] == 0
    assert sync(VERB)[0] == int(ExitCode.OK)
    # Now quiet: the record holds both sides, so no gate.
    code, quiet = drive(VERB)
    assert code == int(ExitCode.OK) and quiet["outcome"] == "no_op", quiet
    # A removal in rekordbox reaches the account, never put back.
    w.rekordbox_remove("5")
    assert sync(VERB)[0] == int(ExitCode.OK)
    assert w.held() == ["1", "2"] and w.on_account() == ["t1", "t2"]


def test_a_waiting_pair_run_is_planned_afresh_by_the_next_pass(world):
    w = paired(world, ("1",), ("1",))
    w.account.playlists[ACCOUNT].append("t4")
    first = sync_pair_step.plan_pairs(_chain())
    assert first["state"] == sync_pair_step.PAIRS_WAITING
    w.account.playlists[ACCOUNT].append("t5")
    again = sync_pair_step.plan_pairs(_chain())
    assert again["run"] == first["run"], "a second waiting run was stacked"
    shown = gates.waiting(gates.load(first["run"])).screen.shown
    (row,) = shown[pair_screen.PAIRS_FACT]
    assert row["rekordbox_adds"] == 2, "the old plan was read back"


def test_a_waiting_pair_run_whose_pairs_were_synced_meanwhile_waits_no_more(world):
    w = paired(world, ("1",), ("1",))
    w.account.playlists[ACCOUNT].append("t4")
    first = sync_pair_step.plan_pairs(_chain())
    assert sync(VERB)[0] == int(ExitCode.OK)
    again = sync_pair_step.plan_pairs(_chain())
    assert again["state"] == sync_pair_step.PAIRS_SAME
    assert gates.waiting(gates.load(first["run"])) is None


def test_the_steps_own_spellings_are_the_pair_verbs():
    from cratekit.sync import pair_model

    assert sync_pair_step.GATES == (pair_model.REKORDBOX_GATE, pair_model.ACCOUNT_GATE)
    assert sync_pair_step.INTAKE_HANDLER == pair_model.INTAKE_HANDLER
    assert sync_pair_step.PAIR_SOURCE == pair_model.PAIR_SOURCE


def test_a_persons_own_pairing_run_is_never_taken_over_by_a_pass(world, cfg):
    """Round two: the pass reuses a run of every pair alone, never a pairing of one playlist."""
    w = world(account=("1", "2"), rekordbox=("2", "3"))
    code, envelope = drive(w.args())
    assert code == int(ExitCode.DECISION_REQUIRED), envelope
    mine = envelope["run_id"]
    found = sync_pair_step.plan_pairs(_chain())
    assert found["run"] != mine
    assert gates.waiting(gates.load(mine)) is not None, "the person's pairing stopped waiting"
