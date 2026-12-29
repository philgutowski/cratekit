"""R-3094, R-3140: what the check before the write, and the plan, say of a list served old, and the step. D1 applies."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from cratekit.core.exit_codes import ExitCode
from cratekit.modules.outbound import pairs
from cratekit.sync import (
    held_plan,
    pair_check,
    pair_model,
    pair_read,
    pair_stopped,
    pair_write,
    unavailable,
)
from tests._sync_builders import exited
from tests.cli_drive import drive
from tests.test_outbound_failed_add_read_back import lost
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import pair_cli, pair_decide
from tests.test_sync_pair import sync as gated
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
    """6 put on Tidal by a sync and taken off there seven hours on, and that plan's run waiting at its gates.

    Tidal holds 1, 2 and 5. The pair's last sync is that one with ``hours`` 7, and one a moment ago, which
    put 5 there, with 0: nearer to 6's own add than six hours, the pair is left out and no gate opens (R-3093).
    """
    _skipping(pair, "6", *(("5",) if hours else ()))
    _in(pair, 7)
    _off_tidal(pair, "6")
    if not hours:
        _skipping(pair, "5")
        # the store stamps by the real clock, and that sync ran by the one seven hours on
        pairs.PairStore(pair.world.cfg)._replace(pair.account_id, left_at=unavailable.now().isoformat())
    pair.right()
    run_id = drive(VERB)[1]["run_id"]
    exited(pair_decide([run_id, pair_cli.REKORDBOX_GATE, "apply", "--actor", "a-person"]))
    return run_id


def _puts_on_tidal(pair, *rows: str, dated: bool = True) -> None:
    for row in rows:
        pair.provider.members.append(f"t{row}")
        pair.world.dates[f"t{row}"] = datetime.now(UTC) + timedelta(hours=7) if dated else None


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


def test_seven_hours_on_a_list_that_gained_a_track_says_so_and_names_a_new_run(pair):
    """The card: it said the pair was synced lately, and to continue, which is refused in turn."""
    run_id = _waiting(pair, 7)
    _puts_on_tidal(pair, "7", "6")
    pair.serves("t1", "t2", "t5", "t7")
    cause, why = _refused(pair, run_id)
    assert why == (
        f"was served stale: its last sync on record was 7 hours ago and it served 4 track(s) "
        f"other than the plan's, and {LAST}, and it has gained 1 track(s) since the plan"
    )
    assert "1 list(s) moved since the plan" in cause["message"]
    assert cause["remediation"]["steps"] == [pair_check.AGAIN]
    assert cause["detail"]["let_go"] == [pair.account_id]
    # A continue is refused however right the list, and the new run it names is taken.
    pair.right()
    assert "has gained 2 track(s)" in _refused(pair, run_id)[1]
    _ends(pair, "1", "2", "5", "7", "6")


def test_inside_six_hours_a_list_that_gained_a_track_names_a_new_run_too(pair):
    run_id = _waiting(pair, 0)
    _puts_on_tidal(pair, "7", "6")
    pair.serves("t1", "t2", "t5", "t7")
    cause, why = _refused(pair, run_id)
    assert "it was synced lately and served 4 track(s)" in why and "gained 1 track(s)" in why
    assert cause["remediation"]["steps"] == [pair_check.AGAIN]
    _ends(pair, "1", "2", "5", "7", "6")


@pytest.mark.parametrize(
    ("hours", "said"),
    ((0, "it was synced lately and"), (7, "its last sync on record was 7 hours ago and it")),
    ids=("lately", "hours-on"),
)
@pytest.mark.parametrize("dated", (True, False), ids=("dated", "undated"))
def test_a_list_from_before_6_was_taken_off_gained_nothing_and_the_continue_finishes(pair, hours, said, dated):
    run_id = _waiting(pair, hours)
    if not dated:
        pair.world.dates["t6"] = None
    pair.serves("t1", "t2", "t5", "t6")
    cause, why = _refused(pair, run_id)
    assert why == f"was served stale: {said} served 4 track(s) other than the plan's, and {LAST}"
    assert cause["remediation"]["steps"] == _continue_of(run_id) and cause["detail"]["let_go"] == []
    pair.right()
    code, done = _continued(run_id)
    assert not code, done
    _settled_as(pair, "1", "2", "5")


@pytest.mark.parametrize(
    ("hours", "said"), ((0, ""), (7, ", 7 hours after the pair's last sync on record")), ids=("lately", "hours-on")
)
def test_the_plans_own_list_says_the_hours_once_they_are_six(pair, hours, said):
    run_id = _waiting(pair, hours)
    _puts_on_tidal(pair, "6")
    pair.serves("t1", "t2", "t5")
    cause, why = _refused(pair, run_id)
    assert why == f"was served stale: it served the 3 track(s) the plan read{said}, and {LAST}"
    assert cause["remediation"]["steps"] == _continue_of(run_id)


@pytest.mark.parametrize("hours", (0, 7))
def test_a_track_put_on_and_taken_off_before_the_plan_is_not_gained_and_the_continue_finishes(pair, hours):
    """Dated since the pair's last sync, but gone again by the plan: the list served is older than the plan."""
    run_id = _waiting(pair, hours)
    pair.world.dates["t7"] = pair_read.moment(held_plan.held_at(run_id)) - timedelta(seconds=1)
    pair.serves("t1", "t2", "t5", "t7")
    cause, why = _refused(pair, run_id)
    assert "gained" not in why and cause["remediation"]["steps"] == _continue_of(run_id)
    pair.right()
    code, done = _continued(run_id)
    assert not code, done
    _settled_as(pair, "1", "2", "5")


@pytest.mark.parametrize("hours", (0, 7))
def test_an_undated_track_is_not_said_to_be_gained(pair, hours):
    """Nothing tells it from one an older list still shows, so the wait stands."""
    run_id = _waiting(pair, hours)
    _puts_on_tidal(pair, "7", "6", dated=False)
    pair.serves("t1", "t2", "t5", "t7")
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


@pytest.mark.parametrize(("put", "gained"), ((-1, 0), (0, 0), (1, 1), (None, 0)))
def test_a_track_is_gained_only_where_its_date_is_after_the_plan(put, gained):
    planned = datetime(2026, 1, 2, tzinfo=UTC)
    # t1, which the plan read, and t3, which it added, are both dated since: neither is ever a gain
    dates = dict.fromkeys(("t1", "t3"), (planned + timedelta(hours=1)).isoformat())
    dates |= {} if put is None else {"t9": (planned + timedelta(seconds=put)).isoformat()}
    one = SimpleNamespace(account_listed=("t1", "t2"), account_adds=("t3",))
    listing = SimpleNamespace(order=("t1", "t3", "t9"), dates=dates)
    assert pair_check._gained(one, listing, planned) == gained
    assert pair_check._gained(one, listing, None) == 0, "a plan whose moment does not read tells nothing"


def test_the_moment_a_plan_was_held_reads_back_or_is_nothing(pair):
    run_id = _waiting(pair, 0)
    assert abs(datetime.now(UTC) - pair_read.moment(held_plan.held_at(run_id))) < timedelta(minutes=5)
    held_plan.path(run_id).write_text("[]")
    assert held_plan.held_at(run_id) == held_plan.held_at("never-held") == ""


@pytest.mark.parametrize(("hours", "asks"), ((0, True), (7, False)))
def test_a_runs_own_write_is_what_a_part_written_pair_is_held_to(monkeypatch, hours, asks):
    now = datetime(2026, 1, 2, tzinfo=UTC)
    monkeypatch.setattr(unavailable, "now", lambda: now)
    wrote = (now - timedelta(hours=hours)).isoformat()
    steps = SimpleNamespace(has=lambda step: step == pair_model.STEP_ACCOUNT, get=lambda step: wrote)
    one = SimpleNamespace(taken_off_there=(), unread=())
    long_ago = SimpleNamespace(left_at="", synced=(now - timedelta(days=9)).isoformat())
    assert (pair_check._as_planned(one, steps, long_ago) is not None) is asks


# ── R-3140: the plan's own sentence for a pair left out over an old list ─────────────────────────


def _left_out(pair) -> str:
    """What the next sync says of the pair, left out with nothing written or recorded and named with the step as ever."""
    before = list(pair.held), list(pair.provider.members), pair.pair()
    done = exited(gated())
    (said,) = [one["message"] for one in done["warnings"] if one["code"] == pair_cli.LEFT_OUT]
    assert done["data"]["items"] == []
    cause = exited(gated([*VERB, pair.account_id]), ExitCode.UPSTREAM_UNAVAILABLE)["cause"]
    assert (list(pair.held), list(pair.provider.members), pair.pair()) == before
    assert said == f"1 marked pair(s) were not synced: {pair.account_id}: {cause['message']}"
    assert cause["reason"] == "sync-pair-account-lagging"
    assert cause["detail"]["problem"] == "read-stale"
    assert cause["remediation"]["steps"] == [
        f"wait a few minutes for the provider to serve the playlist as it stands, "
        f"then run crate sync pair {pair.account_id}"
    ]
    return cause["message"]


def _whole(pair, served: str) -> str:
    """The whole message with ``served`` in it, every other word as before R-3140."""
    return (
        f"the account playlist GIG READY Opener {served}, and a read from further on does not agree with them, "
        f"so what it served is from before a recent change; the pair was not synced this run and nothing was "
        f"recorded for it, and crate sync pair {pair.account_id} tries it again in a few minutes"
    )


def _put_there_and_taken_off(pair) -> None:
    """The card: a sync that skipped rekordbox put 6 on Tidal, a person took it off there."""
    _skipping(pair, "6")
    _off_tidal(pair, "6")


@pytest.mark.parametrize(
    ("hours", "said"),
    (
        (0, "was synced lately and"),
        (5.9, "was synced lately and"),
        (6.5, "was served stale: its last sync on record was 6 hours ago and it"),
        (7, "was served stale: its last sync on record was 7 hours ago and it"),
        (50, "was served stale: its last sync on record was 50 hours ago and it"),
    ),
)
def test_a_pair_left_out_over_an_old_list_says_the_hours_once_they_are_six(pair, hours, said):
    """The card: it was said to be synced lately however long ago its last sync was."""
    _put_there_and_taken_off(pair)
    _in(pair, hours)
    _puts_on_tidal(pair, "7", "6")
    pair.serves("t1", "t2", "t7")
    assert _left_out(pair) == _whole(pair, f"{said} served 3 track(s) other than that sync left")
    if hours > 6:
        _ends(pair, "1", "2", "7", "6")


@pytest.mark.parametrize("hours", (0, 7))
def test_a_list_short_of_its_count_says_what_it_declares_and_served_and_no_hours(pair, hours):
    _put_there_and_taken_off(pair)
    _in(pair, hours)
    _puts_on_tidal(pair, "7", "6")
    pair.serves("t1", "t2", "t7")
    pair.provider.counted_before = False
    assert _left_out(pair) == _whole(pair, "declares 4 track(s) and served 3")


@pytest.mark.parametrize(
    ("order", "at"), ((("1", "2", "6", "5"), "add"), (("2", "1", "6"), "move")), ids=("add-alone", "order-alone")
)
@pytest.mark.parametrize(("since", "said"), ((1, "was synced lately and"), (8, "was 8 hours ago and it")))
def test_a_sync_that_stopped_since_is_the_last_one_said(pair, order, at, since, said):
    """It put 5 on Tidal, or moved a track there, and lost the answer, so the pair's own record still says the sync before it."""
    _put_there_and_taken_off(pair)
    synced = _ten_hours_back(pair)
    pair.puts(*order, add=("5",) if "5" in order else ())
    pair.stopped_by(lands=True, rekordbox="skip", **{at: 1})
    assert pair.pair().left_at == synced
    _in(pair, since)
    _puts_on_tidal(pair, "7")
    pair.serves("t1", "t2", "t7")
    assert said in _left_out(pair)


def _ten_hours_back(pair) -> str:
    """Every moment the pair keeps of its last sync, put ten hours back; when it now says that sync was."""
    held = pair.pair()
    then = {at: (pair_read.moment(at) - timedelta(hours=10)).isoformat() for at in (held.left_at, held.synced, held.marked)}
    asked = {
        one: {**row, pair_stopped.AT: (pair_read.moment(row[pair_stopped.AT]) - timedelta(hours=10)).isoformat()}
        for one, row in held.asked.items()
    }
    pairs.PairStore(pair.world.cfg)._replace(
        pair.account_id, left_at=then[held.left_at], synced=then[held.synced], marked=then[held.marked], asked=asked
    )
    return then[held.left_at]


@pytest.mark.parametrize(
    ("since", "kept", "said"),
    ((1, True, "was synced lately and"), (8, True, "was 8 hours ago and it"), (1, False, "was 8 hours ago and it")),
    ids=("lately", "hours-on", "a-record-from-before"),
)
def test_a_stopped_order_is_as_old_as_its_last_move_not_its_first(pair, since, kept, said):
    """Its second move went out seven hours after it began; a record from before R-3084 says only when that was."""
    _put_there_and_taken_off(pair)
    _ten_hours_back(pair)
    pair.puts("5", "2", "1", "6", add=("5",))
    began = lambda: datetime.now(UTC) - timedelta(hours=0 if pair.provider.asked["move"] else 7)  # noqa: E731
    step = pair_stopped.moving_step

    def moving_step(**said):
        made = step(**said)
        return made if kept else {key: one for key, one in made.items() if key != pair_stopped.SENT_AT}

    with pair.monkeypatch.context() as patched:
        patched.setattr(pair_write, "timestamp", lambda: began().isoformat())
        patched.setattr(pair_stopped, "moving_step", moving_step)
        pair.stopped_by(lands=True, rekordbox="skip", move=2)
    _in(pair, since)
    _puts_on_tidal(pair, "7")
    pair.serves("t1", "t2", "t7")
    assert said in _left_out(pair)
