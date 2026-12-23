"""U1144: a pair write refused because the account moved is planned again from the account.

The service can relink a track to a new release and keep the playlist's
count and last updated stamp, so the listing vouches for a held read that no
longer stands. The check before the write reads every list afresh and refuses
``decision-stale``; it now lets go of the held read of each list it proved
moved and says the calls it spent, so the next plan reads that list from the
account, digests to what the account holds now, and writes. Every catalogue
read goes through a real provider gate. D1 applies.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from cratekit.core import config
from cratekit.core.exit_codes import ExitCode
from cratekit.sync import held_plan, pair_check, pair_cli, pair_held, removed_kept
from tests._sync_builders import exited, pair_decide
from tests.cli_drive import drive
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import VERB
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_held import _asked, _held_doc, _made
from tests.test_sync_pair_held import later as later  # noqa: PLC0414
from tests.test_sync_pair_held import stamped as stamped  # noqa: PLC0414

STALE = int(ExitCode.DECISION_STALE)
APPLY = ("apply", "--actor", "a-person")


@pytest.fixture
def pinned(stamped, monkeypatch) -> dict[str, str]:
    """Stamps held still whatever the tracks do, as the service's relink leaves them."""
    held: dict[str, str] = {}
    real = stamped.stamp
    monkeypatch.setattr(stamped, "stamp", lambda pid: held.get(pid) or real(pid))
    return held


def _relink(stamped, pinned, account: str, old: str, new: str) -> None:
    """Swap ``old`` for ``new`` on ``account`` at the same count and the same stamp."""
    pinned.setdefault(account, stamped.stamp(account))
    tracks = stamped.account.playlists[account]
    tracks[tracks.index(old)] = new


def _digest(run_id: str) -> str:
    _plan, digest, _extra, why = held_plan.load(
        run_id,
        pair_check.HELD_KIND,
        registry=pair_check._held_classes(),
        digest_of=lambda one: one.digest,
    )
    assert why == "", why
    return digest


def _to_the_write(envelope) -> str:
    """Answer both gates of the run ``envelope`` stopped at, one command each. The run id."""
    run_id = envelope["run_id"]
    gate = envelope["cause"]["detail"]["gate"]
    assert pair_decide([run_id, gate, *APPLY])[0] == int(ExitCode.OK)
    second = exited(drive(["--run", run_id, *VERB]), ExitCode.DECISION_REQUIRED)
    gate = second["cause"]["detail"]["gate"]
    assert pair_decide([run_id, gate, *APPLY])[0] == int(ExitCode.OK)
    return run_id


def _planned(stamped) -> tuple[list[str], dict]:
    """A new run planned to its first gate: the account playlists it opened, and its envelope."""
    asked, (code, envelope) = _asked(stamped, lambda: drive(VERB))
    assert code == int(ExitCode.DECISION_REQUIRED), envelope
    return asked, envelope


@pytest.fixture
def two(stamped, later, pinned):
    """Two pairs synced and held; the first gains a track, so a plan has a write to gate."""
    made = _made(stamped, 2)
    # Past the hours an only track swapped on the account is held for (R-2964).
    later(7)
    exited(drive(VERB))
    (first_rb, first), (second_rb, second) = made.items()
    stamped.account.playlists[first].append("t3")
    return first, second, second_rb


def test_a_held_list_relinked_at_the_same_count_refuses_once_and_the_next_plan_writes(
    stamped, pinned, two, cfg
):
    first, second, second_rb = two
    asked, envelope = _planned(stamped)
    # The second pair was planned from its held read, at no read.
    assert asked == [first]
    run_id = _to_the_write(envelope)
    refused_digest = _digest(run_id)
    _relink(stamped, pinned, second, "t2", "t4")
    refused = exited(drive(["--run", run_id, *VERB]), STALE)
    cause = refused["cause"]
    assert [one["playlist_id"] for one in cause["detail"]["moved"]] == [second]
    assert cause["detail"]["let_go"] == [second]
    assert "let_go_refused" not in cause["detail"]
    assert "were let go, so the next crate sync pair reads them from the account" in (
        cause["message"]
    )
    assert cause["remediation"]["steps"] == [pair_check.AGAIN]
    # Its held read is gone; the other list's stays.
    assert set(_held_doc(cfg)) == {first}
    # The next plan reads the moved list from the account, to another digest.
    asked, again = _planned(stamped)
    assert asked == [second]
    assert _digest(again["run_id"]) != refused_digest
    final = exited(drive(["--run", _to_the_write(again), *VERB]))
    assert final["outcome"] == "ok", final
    assert "4" in stamped.held(second_rb)
    assert "2" not in stamped.held(second_rb)


def test_a_list_that_moved_twice_refuses_twice_and_each_refusal_names_it(
    stamped, pinned, two, cfg
):
    first, second, _rb = two
    _asked_first, envelope = _planned(stamped)
    run_id = _to_the_write(envelope)
    _relink(stamped, pinned, second, "t2", "t4")
    once = exited(drive(["--run", run_id, *VERB]), STALE)
    assert once["cause"]["detail"]["let_go"] == [second]
    asked, envelope = _planned(stamped)
    assert asked == [second]
    run_id = _to_the_write(envelope)
    # It moves again after the plan that read it afresh.
    _relink(stamped, pinned, second, "t4", "t5")
    twice = exited(drive(["--run", run_id, *VERB]), STALE)
    assert [one["playlist_id"] for one in twice["cause"]["detail"]["moved"]] == [second]
    assert twice["cause"]["detail"]["let_go"] == [second]
    assert second not in _held_doc(cfg)
    asked, envelope = _planned(stamped)
    assert asked == [second]
    final = exited(drive(["--run", _to_the_write(envelope), *VERB]))
    assert final["outcome"] == "ok", final


def test_a_refused_write_says_the_calls_it_spent(stamped, pinned, two):
    _first, second, _rb = two
    _asked_first, envelope = _planned(stamped)
    run_id = _to_the_write(envelope)
    _relink(stamped, pinned, second, "t2", "t4")
    spent = stamped.gated.calls
    refused = exited(drive(["--run", run_id, *VERB]), STALE)
    calls = refused["cause"]["detail"]["calls"]
    # The check opened and read both lists through the gate; nothing was written.
    assert calls["check"] == stamped.gated.calls - spent
    assert calls["check"] > 0
    assert calls["write"] == 0
    assert (
        f"provider calls: {calls['plan']} to plan (in the command that planned), "
        f"{calls['check']} to check the lists before writing, 0 to write"
    ) in refused["cause"]["message"]


def test_a_continue_of_the_refused_run_refuses_again_as_its_remedy_says(stamped, pinned, two):
    _first, second, _rb = two
    _asked_first, envelope = _planned(stamped)
    run_id = _to_the_write(envelope)
    _relink(stamped, pinned, second, "t2", "t4")
    exited(drive(["--run", run_id, *VERB]), STALE)
    again = exited(drive(["--run", run_id, *VERB]), STALE)
    assert "without --run" in again["cause"]["remediation"]["steps"][0]


def test_a_plan_with_no_moved_list_writes_and_lets_no_read_go(stamped, pinned, two, cfg):
    first, second, _rb = two
    _asked_first, envelope = _planned(stamped)
    run_id = _to_the_write(envelope)
    final = exited(drive(["--run", run_id, *VERB]))
    assert final["outcome"] == "ok", final
    assert second in _held_doc(cfg)


def test_a_store_that_refuses_the_let_go_says_so_and_names_the_file(
    stamped, pinned, two, cfg, monkeypatch
):
    _first, second, _rb = two
    _asked_first, envelope = _planned(stamped)
    run_id = _to_the_write(envelope)
    _relink(stamped, pinned, second, "t2", "t4")
    real = removed_kept.SyncedReads.flush

    def refused_flush(self) -> None:
        if self.dropped:
            self.unkept = "OSError: read-only"
            return
        real(self)

    monkeypatch.setattr(removed_kept.SyncedReads, "flush", refused_flush)
    refused = exited(drive(["--run", run_id, *VERB]), STALE)
    cause = refused["cause"]
    assert cause["detail"]["let_go_refused"] == "OSError: read-only"
    assert "could not be let go (OSError: read-only)" in cause["message"]
    store = config.state_path(removed_kept.STATE_KEY, cfg)
    assert cause["remediation"]["steps"][0] == (
        f"delete {store} so every paired playlist is read from the account"
    )
    assert second in _held_doc(cfg)



# R-2783. A list read at its pinned stamp with another shortfall or other
# unreadable tracks, on a plain pair and on one part written by this run.


#: What the check says of each, so each case is read on its own branch.
WITHHELD_SAID = "withholds a different number of tracks than the plan read"
UNREAD_SAID = "lists a different set of tracks it cannot read than the plan read"


def _withholding(stamped, pinned, account: str) -> None:
    """``account`` counts one track more than it serves, at the same stamp."""
    pinned.setdefault(account, stamped.stamp(account))
    stamped.withheld[account] = 1


def _unreadable(stamped, pinned, account: str) -> None:
    """``account`` gains a track listed with no title, at the same stamp."""
    pinned.setdefault(account, stamped.stamp(account))
    stamped.unreadable.add("t8")
    stamped.account.playlists[account].append("t8")


def _part_written(run_id: str, account: str) -> None:
    """``account``'s write begun by this run: its account step marked before the first call."""
    steps, why = held_plan.load_steps(run_id, _digest(run_id))
    assert why == "", why
    steps.mark(account, pair_cli.STEP_ACCOUNT, datetime.now(UTC).isoformat())


@pytest.mark.parametrize(
    ("moved", "said"),
    [(_withholding, WITHHELD_SAID), (_unreadable, UNREAD_SAID)],
    ids=["withheld", "unread"],
)
@pytest.mark.parametrize("part_written", [False, True], ids=["plain", "part_written"])
def test_a_list_moved_at_its_stamp_only_in_what_it_cannot_read_is_let_go(
    stamped, pinned, two, cfg, moved, said, part_written
):
    first, second, _rb = two
    _asked_first, envelope = _planned(stamped)
    run_id = _to_the_write(envelope)
    if part_written:
        _part_written(run_id, second)
    moved(stamped, pinned, second)
    refused = exited(drive(["--run", run_id, *VERB]), STALE)
    cause = refused["cause"]
    assert [one["playlist_id"] for one in cause["detail"]["moved"]] == [second]
    assert said in cause["detail"]["moved"][0]["why"], cause["detail"]["moved"]
    assert cause["detail"]["let_go"] == [second]
    assert set(_held_doc(cfg)) == {first}


# The store's drop


def test_a_let_go_read_is_not_kept_by_the_flush_and_a_later_read_stands(stamped, later, cfg):
    made = _made(stamped, 2)
    later()
    exited(drive(VERB))
    first, second = made.values()
    assert set(_held_doc(cfg)) == {first, second}
    assert pair_held.let_go(cfg, [second, second]) == ""
    assert set(_held_doc(cfg)) == {first}
    # The next plan reads it from the account and holds that read.
    later(2)
    asked, _envelope = _asked(stamped, lambda: exited(drive(VERB)))
    assert asked == [second]
    assert set(_held_doc(cfg)) == {first, second}


def test_nothing_to_let_go_opens_no_store(cfg, monkeypatch):
    def opened(*_args, **_kwargs):
        raise AssertionError("the store was opened with nothing to let go")

    monkeypatch.setattr(removed_kept, "SyncedReads", opened)
    assert pair_held.let_go(cfg, []) == ""


def test_only_a_list_read_other_than_the_plan_read_it_is_flagged_moved():
    assert pair_cli.Moved("account", "a", "n", "why").listed is False


def test_a_rekordbox_side_move_refuses_and_lets_no_account_read_go(stamped, pinned, two, cfg):
    first, second, second_rb = two
    _asked_first, envelope = _planned(stamped)
    run_id = _to_the_write(envelope)
    stamped.rekordbox_add(second_rb, "3")
    refused = exited(drive(["--run", run_id, *VERB]), STALE)
    cause = refused["cause"]
    assert [one["side"] for one in cause["detail"]["moved"]] == ["rekordbox"]
    assert cause["detail"]["let_go"] == []
    assert "let go" not in cause["message"]
    assert set(_held_doc(cfg)) == {first, second}
