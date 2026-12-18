"""U1145: a pair run whose rekordbox half is approved says nothing is written until the account gate is answered.

``sync pair`` writes no side until both of its gates are answered, and that
is unchanged. What changes is what a person is told: the account gate's
screen and the stop at it say the approved rekordbox half is not written
yet, and that ``skip`` writes it alone; ``crate status`` names the run.
"""

from __future__ import annotations

from cratekit.cli import gates, status
from cratekit.cli.verbs import runs
from cratekit.core.exit_codes import ExitCode
from cratekit.modules.outbound import pairs
from cratekit.sync import pair_cli, pair_model
from tests._sync_builders import exited, pair_decide
from tests.cli_drive import drive
from tests.test_sync_pair import ACCOUNT, VERB, _codes, paired, sync
from tests.test_sync_pair import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_sync_pair import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_sync_pair import cfg as cfg  # noqa: PLC0414
from tests.test_sync_pair import db as db  # noqa: PLC0414
from tests.test_sync_pair import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_sync_pair import library as library  # noqa: PLC0414
from tests.test_sync_pair import world as world  # noqa: PLC0414

PERSON = ("--actor", "a-person")


def _at_account(w, rekordbox: str = "apply", argv=None) -> tuple[str, dict]:
    """A run of ``w`` (or of ``argv``) stopped at the account gate, its rekordbox gate answered ``rekordbox``.

    Answered as a sitting answers it, by ``run decide --continue``, so the
    envelope is the one that answer prints.
    """
    first = exited(drive(argv or w.args()), ExitCode.DECISION_REQUIRED)
    run_id = first["run_id"]
    stopped = exited(
        pair_decide([run_id, pair_cli.REKORDBOX_GATE, rekordbox, *PERSON, "--continue"]),
        ExitCode.DECISION_REQUIRED,
    )
    assert stopped["cause"]["detail"]["gate"] == pair_cli.ACCOUNT_GATE
    return run_id, stopped


def _said(envelope, code: str) -> list[str]:
    return [one["message"] for one in envelope.get("warnings") or () if one["code"] == code]


def _status_line(run_id: str) -> str:
    report = exited(drive(["--output", "json", "status"]), ExitCode.OK)
    lines = [one for one in report["data"]["checks"] if one["key"] == f"run.{run_id}"]
    assert len(lines) == 1, report["data"]["checks"]
    return lines[0]["detail"]


def test_rekordbox_approved_and_the_account_open_says_nothing_is_written_and_writes_nothing(
    world, cfg
):
    w = world(account=("1",), rekordbox=("2",))
    run_id, stopped = _at_account(w)

    said = _said(stopped, pair_model.UNWRITTEN)
    assert len(said) == 1, stopped["warnings"]
    assert "nothing has been written" in said[0] and "skip" in said[0]
    # The answer recorded is still named, first, by run decide.
    assert stopped["warnings"][0]["code"] == runs.DECISION_RECORDED
    shown = stopped["cause"]["detail"]["shown"]
    line = shown[pair_cli.UNWRITTEN_FACT]
    assert "not written yet" in line and "skip writes the rekordbox half alone" in line
    # Nothing on either side, and no pair recorded.
    assert w.held() == ["2"] and w.on_account() == ["t1"]
    assert pairs.PairStore(cfg).get(ACCOUNT) is None
    # The screen kept on the run, which the approval window reads, says it too.
    kept = gates.load(run_id).screens[pair_cli.ACCOUNT_GATE]
    assert kept.shown is not None and kept.shown[pair_cli.UNWRITTEN_FACT] == line


def test_the_same_stop_reached_by_running_the_verb_again_says_it_too(world):
    w = world(account=("1",), rekordbox=("2",))
    run_id, _ = _at_account(w)
    again = exited(drive(["--run", run_id, *w.args()]), ExitCode.DECISION_REQUIRED)
    assert len(_said(again, pair_model.UNWRITTEN)) == 1
    assert pair_cli.UNWRITTEN_FACT in again["cause"]["detail"]["shown"]


def test_the_new_line_leaves_the_gates_digest_as_it_was(world):
    w = world(account=("1",), rekordbox=("2",))
    run_id, stopped = _at_account(w)
    state = gates.load(run_id)
    digest = state.decisions[pair_cli.REKORDBOX_GATE].digest
    assert state.offers[pair_cli.ACCOUNT_GATE] == digest
    assert stopped["cause"]["detail"]["shown"]["digest"] == digest


def test_rekordbox_skipped_says_no_unwritten_half(world):
    w = world(account=("1",), rekordbox=("2",))
    run_id, stopped = _at_account(w, rekordbox="skip")
    assert _said(stopped, pair_model.UNWRITTEN) == []
    assert pair_cli.UNWRITTEN_FACT not in stopped["cause"]["detail"]["shown"]
    assert "rekordbox half" not in _status_line(run_id)


def test_the_rekordbox_gate_itself_says_no_unwritten_half(world):
    w = world(account=("1",), rekordbox=("2",))
    first = exited(drive(w.args()), ExitCode.DECISION_REQUIRED)
    assert _said(first, pair_model.UNWRITTEN) == []
    assert pair_cli.UNWRITTEN_FACT not in first["cause"]["detail"]["shown"]


def test_an_account_answer_already_recorded_is_never_said_unwritten(world):
    """An inline answer is refused at an explicit gate whatever the run holds (R34).

    Once the account answer is recorded the run may have written, so the
    refusal of an inline flag claims nothing about what was written.
    """
    w = world(account=("1",), rekordbox=("2",))
    run_id, _ = _at_account(w)
    exited(pair_decide([run_id, pair_cli.ACCOUNT_GATE, "skip", *PERSON]))
    refused = exited(
        drive(["--run", run_id, "-d", f"{pair_cli.ACCOUNT_GATE}=skip", *w.args()]),
        ExitCode.DECISION_REQUIRED,
    )
    assert refused["cause"]["detail"]["gate"] == pair_cli.ACCOUNT_GATE
    assert _said(refused, pair_model.UNWRITTEN) == []
    assert pair_cli.UNWRITTEN_FACT not in refused["cause"]["detail"]["shown"]


def test_skip_on_the_account_then_writes_rekordbox_alone_and_names_it(world, cfg):
    w = world(account=("1",), rekordbox=("2",))
    run_id, _ = _at_account(w)
    done = exited(pair_decide([run_id, pair_cli.ACCOUNT_GATE, "skip", *PERSON, "--continue"]))
    assert pair_model.UNWRITTEN not in _codes(done)
    written = _said(done, pair_model.WRITTEN)
    assert len(written) == 1
    assert "synced on rekordbox" in written[0] and "the account skipped" in written[0]
    assert set(w.held()) == {"1", "2"} and w.on_account() == ["t1"]


def test_apply_on_both_writes_both(world):
    w = world(account=("1",), rekordbox=("2",))
    done = exited(sync(w.args()))
    assert pair_model.UNWRITTEN not in _codes(done)
    assert "synced on rekordbox and the account" in _said(done, pair_model.WRITTEN)[0]
    assert set(w.held()) == {"1", "2"} and set(w.on_account()) == {"t1", "t2"}


def test_status_names_the_run_waiting_with_its_rekordbox_half_unwritten(world):
    w = world(account=("1",), rekordbox=("2",))
    run_id, _ = _at_account(w)
    line = _status_line(run_id)
    assert line.startswith(f"open gate {pair_cli.ACCOUNT_GATE}, started ")
    assert "rekordbox half is approved and not written yet" in line
    assert f"skip on {pair_cli.ACCOUNT_GATE}" in line


def test_status_spells_the_pair_names_as_the_pair_verb_does():
    """``crate status`` loads no part of the pair verb, so it spells the names itself."""
    assert status.PAIR_VERB == ".".join(pair_cli.VERB_PATH)
    assert status.PAIR_REKORDBOX_GATE == pair_model.REKORDBOX_GATE
    assert status.PAIR_ACCOUNT_GATE == pair_model.ACCOUNT_GATE
    assert status.PAIR_APPLY == pair_model.APPLY


def test_an_inline_answer_at_the_open_account_gate_still_says_nothing_is_written(world):
    """R34 refuses the inline flag at an explicit gate; the stop is the same stop, unwritten."""
    w = world(account=("1",), rekordbox=("2",))
    run_id, _ = _at_account(w)
    refused = exited(
        drive(["--run", run_id, "-d", f"{pair_cli.ACCOUNT_GATE}=skip", *w.args()]),
        ExitCode.DECISION_REQUIRED,
    )
    assert len(_said(refused, pair_model.UNWRITTEN)) == 1
    assert w.held() == ["2"] and w.on_account() == ["t1"]


def test_status_says_nothing_of_an_approval_a_replanned_run_has_made_stale(world):
    """Round one's producer: the rekordbox answer binds a plan since replaced, so it approves nothing."""
    w = paired(world)
    w.rekordbox_add("3")
    run_id, stopped = _at_account(w, argv=VERB)
    assert len(_said(stopped, pair_model.UNWRITTEN)) == 1
    assert "rekordbox half is approved" in _status_line(run_id)
    w.rekordbox_add("4")
    # The same run asked for one pair by name: its held plan was for every
    # pair, so it is planned again and the rekordbox answer refused stale.
    again = exited(drive(["--run", run_id, *VERB, ACCOUNT]), ExitCode.DECISION_STALE)
    assert again["cause"]["detail"]["gate"] == pair_cli.REKORDBOX_GATE
    state = gates.load(run_id)
    assert state.open_gate == pair_cli.ACCOUNT_GATE
    assert gates.answer_moved(state, pair_cli.REKORDBOX_GATE)
    line = _status_line(run_id)
    assert line.startswith(f"open gate {pair_cli.ACCOUNT_GATE}, started ")
    assert "rekordbox half" not in line
