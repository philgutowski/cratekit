"""R-3094: what the check before the write says of a list served old, and the step it advises. D1 applies."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from cratekit.sync import pair_check, unavailable
from tests._sync_builders import exited
from tests.cli_drive import drive
from tests.test_outbound_failed_add_read_back import lost
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import pair_cli, pair_decide
from tests.test_sync_pair_continue_stale import _again, _swap
from tests.test_sync_pair_discover import VERB
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_read_back import stopping as stopping  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import _in
from tests.test_sync_pair_own_add_new_skipped import _ends, _skipping
from tests.test_sync_pair_own_add_off_on_tidal import _off_tidal
from tests.test_sync_pair_two_stops import _settled_as
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414

LAST = "a read from further on does not agree with them, so they are from before a recent change"


def _waiting(pair, hours: float) -> str:
    """6 put on Tidal by a sync, taken off there ``hours`` on, and that plan's run waiting at its gates."""
    _skipping(pair, "6")
    if hours:
        _in(pair, hours)
    _off_tidal(pair, "6")
    pair.right()
    run_id = drive(VERB)[1]["run_id"]
    exited(pair_decide([run_id, pair_cli.REKORDBOX_GATE, "apply", "--actor", "a-person"]))
    return run_id


def _puts_on_tidal(pair, *rows: str, hours: float, dated: bool = True) -> None:
    for row in rows:
        pair.provider.members.append(f"t{row}")
        pair.world.dates[f"t{row}"] = datetime.now(UTC) + timedelta(hours=hours) if dated else None


def _continued(run_id: str) -> tuple[int, dict]:
    code, said = drive(["--run", run_id, *VERB])
    if code and said["cause"]["detail"].get("gate"):
        exited(pair_decide([run_id, pair_cli.ACCOUNT_GATE, "apply", "--actor", "a-person"]))
        code, said = drive(["--run", run_id, *VERB])
    return code, said


def _refused(pair, run_id: str) -> tuple[dict, str]:
    """The refusal, with nothing written on either side, and what it says of the list."""
    before = (list(pair.provider.members), list(pair.held))
    code, said = _continued(run_id)
    assert code and said["cause"]["reason"] == "decision-stale"
    assert (list(pair.provider.members), list(pair.held)) == before
    (moved,) = said["cause"]["detail"]["moved"]
    return said["cause"], moved["why"]


def _continue_of(run_id: str) -> list[str]:
    return [
        f"wait a few minutes for the provider to serve them as they stand, then continue "
        f"the run: crate --run {run_id} sync pair"
    ]


@pytest.mark.parametrize("dated", (True, False), ids=("dated", "undated"))
def test_seven_hours_on_a_list_that_gained_a_track_says_so_and_names_a_new_run(pair, dated):
    """The card: it said the pair was synced lately, and to continue, which is refused in turn."""
    run_id = _waiting(pair, 7)
    _puts_on_tidal(pair, "7", "6", hours=7, dated=dated)
    pair.serves("t1", "t2", "t7")
    cause, why = _refused(pair, run_id)
    assert why == (
        f"was served stale: it was last synced 7 hours ago and served 3 track(s) other than "
        f"the plan's, and {LAST}, and it has gained 1 track(s) since the plan"
    )
    assert "1 list(s) moved since the plan" in cause["message"]
    assert cause["remediation"]["steps"] == [pair_check.AGAIN]
    assert cause["detail"]["let_go"] == [pair.account_id]
    # A continue is refused however right the list, and the new run it names is taken.
    pair.right()
    assert "has gained 2 track(s)" in _refused(pair, run_id)[1]
    _ends(pair, "1", "2", "7", "6")


def test_inside_six_hours_a_list_that_gained_a_track_names_a_new_run_too(pair):
    run_id = _waiting(pair, 0)
    _puts_on_tidal(pair, "7", "6", hours=0)
    pair.serves("t1", "t2", "t7")
    cause, why = _refused(pair, run_id)
    assert "this pair was written lately and it served 3 track(s)" in why and "gained 1 track(s)" in why
    assert cause["remediation"]["steps"] == [pair_check.AGAIN]
    _ends(pair, "1", "2", "7", "6")


@pytest.mark.parametrize(
    ("hours", "said"), ((0, "synced lately"), (7, "last synced 7 hours ago")), ids=("lately", "hours-on")
)
def test_a_list_from_before_6_was_taken_off_gained_nothing_and_the_continue_finishes(pair, hours, said):
    run_id = _waiting(pair, hours)
    pair.serves("t1", "t2", "t6")
    cause, why = _refused(pair, run_id)
    assert why == f"was served stale: it was {said} and served 3 track(s) other than the plan's, and {LAST}"
    assert cause["remediation"]["steps"] == _continue_of(run_id) and cause["detail"]["let_go"] == []
    pair.right()
    code, done = _continued(run_id)
    assert not code, done
    _settled_as(pair, "1", "2")


@pytest.mark.parametrize(
    ("hours", "said"), ((0, ""), (7, ", 7 hours after the pair was last synced")), ids=("lately", "hours-on")
)
def test_the_plans_own_list_says_the_hours_once_they_are_six(pair, hours, said):
    run_id = _waiting(pair, hours)
    _puts_on_tidal(pair, "6", hours=hours)
    pair.serves("t1", "t2")
    cause, why = _refused(pair, run_id)
    assert why == f"was served stale: it served the 2 track(s) the plan read{said}, and {LAST}"
    assert cause["remediation"]["steps"] == _continue_of(run_id)


def test_an_undated_track_inside_six_hours_is_not_said_to_be_gained(pair):
    """Nothing tells it from one an older list still shows, so the wait stands."""
    run_id = _waiting(pair, 0)
    _puts_on_tidal(pair, "7", "6", hours=0, dated=False)
    pair.serves("t1", "t2", "t7")
    cause, why = _refused(pair, run_id)
    assert "gained" not in why and cause["remediation"]["steps"] == _continue_of(run_id)


@pytest.mark.parametrize("gained", (False, True), ids=("its-own-add", "a-persons"))
def test_a_part_written_run_names_a_new_run_only_for_a_track_it_did_not_add(stopping, gained):
    """The run itself put 3 there since the pair was last synced."""
    run_id = _swap(stopping, lost)
    now = datetime.now(UTC) + timedelta(minutes=1)
    stopping.world.dates["t3"] = stopping.world.dates["t5"] = now
    if gained:
        stopping.provider.members.append("t5")
    stopping.provider.old = ["t5", "t1", "t3"] if gained else ["t3", "t1"]
    cause = _again(run_id)
    (moved,) = cause["detail"]["moved"]
    assert "this pair was written lately and it served" in moved["why"]
    assert ("gained 1 track(s)" in moved["why"]) is gained
    assert cause["remediation"]["steps"] == ([pair_check.AGAIN] if gained else _continue_of(run_id))


@pytest.mark.parametrize(
    ("put", "ago", "gained"),
    ((-1, 1, 0), (0, 1, 0), (1, 1, 1), (-1, 7, 0), (1, 7, 1), (None, 5.9, 0), (None, 6, 1), (1, None, 0)),
)
def test_a_track_is_gained_by_its_date_or_once_no_older_list_is_served(monkeypatch, put, ago, gained):
    now = datetime(2026, 1, 2, tzinfo=UTC)
    monkeypatch.setattr(unavailable, "now", lambda: now)
    since = None if ago is None else now - timedelta(hours=ago)
    dates = {} if put is None else {"t9": ((since or now) + timedelta(seconds=put)).isoformat()}
    one = SimpleNamespace(account_listed=("t1", "t2"), account_adds=("t3",))
    listing = SimpleNamespace(order=("t1", "t3", "t9"), dates=dates)
    assert pair_check._gained(one, listing, since) == gained
