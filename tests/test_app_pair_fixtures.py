"""The approval window's pair fixtures (U1089), written from the real verbs.

The menu bar app shows the paired playlists' two gates and answers them as
``app``. Each fixture here is a real ``crate sync pair`` on the pair world of
``tests/test_sync_pair.py``, taken to a gate, then ``run show`` on its run, or
``run decide --actor app --continue`` on its first gate, whose continued run
stops at the second; and ``crate sync land --pairs`` ending with nothing new
beside pairs waiting, its ``sync pair`` standing in by the answer the pass
suite gives it. Each is put in fixed form and compared with the committed
file as ``tests/test_app_fixtures.py`` compares the rest. Regenerate with
``REGEN=1`` and read the diff.
"""

from __future__ import annotations

import json
import os
from typing import Any

from cratekit.core.exit_codes import ExitCode
from cratekit.modules.outbound import pairs
from cratekit.sync import pair_cli
from tests._sync_builders import exited, pair_decide, rehearse_pair_run
from tests.cli_drive import drive
from tests.test_app_fixtures import FIXTURES, check, gate_fixed, sync_fixed, text_of
from tests.test_app_fixtures import places as places  # noqa: PLC0414
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import ACCOUNT, VERB, paired
from tests.test_sync_pair import db as db  # noqa: PLC0414
from tests.test_sync_pair import world as world  # noqa: PLC0414

#: What a rekordbox playlist's identifier, which the database mints, is put as.
PLAYLIST_FIXTURE = "rekordbox-playlist-fixture"
#: Every fixture this file writes, which the fixture folder's census reads.
PAIR_FIXTURES = (
    "run_show_pair_rekordbox", "run_show_pair_account", "decide_pair_next_gate", "sync_land_pairs",
    "run_show_pair_order_rekordbox", "run_show_pair_order_account", "run_show_pair_rename_rekordbox",
)
#: What the pair run is put as in every fixture, so a screen and the answer on it name one run.
PAIR_RUN_FIXTURE = "run-fixture-pair"


def _changed(world):
    """A marked pair whose account gained an owned track and one the library lacks."""
    w = paired(world, ("1", "2"), ("1", "2"))
    w.account.playlists[ACCOUNT].extend(["t3", "t-missing"])
    w.codes["t-missing"] = "GBZZZ2600097"
    w.rekordbox_remove("2")
    return w


def _first_gate(w) -> dict[str, Any]:
    code, envelope = drive(VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), envelope
    assert envelope["cause"]["detail"]["gate"] == pair_cli.REKORDBOX_GATE
    return envelope


def _shown(run_id: str) -> dict[str, Any]:
    code, document = drive(["run", "show", run_id])
    assert code == int(ExitCode.OK), document
    assert document["data"]["summary"]["gate"] is not None, document
    return document


def _fixed(document: dict[str, Any], w, places, run_id: str) -> str:
    named = json.loads(json.dumps(document).replace(run_id, PAIR_RUN_FIXTURE))
    if named["run_id"] == PAIR_RUN_FIXTURE:
        # The answer's own run is the pair run: kept as the one name, not the command's.
        named["run_id"] = run_id
        fixed = gate_fixed(named, places)
        fixed["run_id"] = PAIR_RUN_FIXTURE
    else:
        fixed = gate_fixed(named, places)
    text = json.dumps(fixed).replace(w.rekordbox_id, PLAYLIST_FIXTURE)
    return text_of(json.loads(text))


def _held(name: str, text: str) -> None:
    if os.environ.get("REGEN") == "1":
        (FIXTURES / f"{name}.json").write_text(text, encoding="utf-8")
    check(name, text, FIXTURES)


def test_the_rekordbox_pair_gate_fixture_is_what_run_show_emits(world, places):
    w = _changed(world)
    run_id = _first_gate(w)["run_id"]
    document = _shown(run_id)
    gate = document["data"]["summary"]["gate"]
    assert gate["name"] == pair_cli.REKORDBOX_GATE and gate["explicit"] is True, gate
    (row,) = gate["shown"]["pairs to sync"]
    assert (row["rekordbox_adds"], row["acquire"], row["account_removes"]) == (1, 1, 1), row
    assert gate["shown"]["calls to continue"]["calls"] >= 1
    _held("run_show_pair_rekordbox", _fixed(document, w, places, run_id))


def test_an_app_answer_on_the_first_pair_gate_continues_to_the_second(world, places):
    """The continued run stops at the account gate: the envelope the window opens it from."""
    w = _changed(world)
    run_id = _first_gate(w)["run_id"]
    # U1095. THE PLAN PARKS A REMOVED ROW, A CHANGE, so it is rehearsed under
    # its run before the app answers, as the pass rehearses it.
    rehearsed = exited(rehearse_pair_run(run_id))
    assert rehearsed["data"]["totals"]["rehearsal"]["verdict"] == "rehearsed", rehearsed
    digest = _shown(run_id)["data"]["summary"]["gate"]["digest"]
    code, decided = drive([
        "run", "decide", run_id, pair_cli.REKORDBOX_GATE, "apply", "--actor", "app",
        "--expect-digest", digest, "--continue",
    ])
    assert code == int(ExitCode.DECISION_REQUIRED), decided
    detail = decided["cause"]["detail"]
    assert decided["cause"]["reason"] == "decision-required"
    assert (detail["gate"], detail["run_id"]) == (pair_cli.ACCOUNT_GATE, run_id)
    assert w.held() == ["1"], "the rekordbox side was written before the second answer"
    _held("decide_pair_next_gate", _fixed(decided, w, places, run_id))
    account = _shown(run_id)
    assert account["data"]["summary"]["gate"]["name"] == pair_cli.ACCOUNT_GATE
    _held("run_show_pair_account", _fixed(account, w, places, run_id))


def test_a_pair_gate_over_an_order_alone_fixture_is_what_run_show_emits(world, places):
    """U1224: an order made on Tidal alone, read at the rekordbox gate."""
    w = paired(world, ("1", "2", "3", "4"), ("1", "2", "3", "4"))
    w.account.playlists[ACCOUNT] = ["t2", "t1", "t4", "t3"]
    run_id = _first_gate(w)["run_id"]
    document = _shown(run_id)
    (row,) = document["data"]["summary"]["gate"]["shown"]["pairs to sync"]
    assert (row["rekordbox_moves"], row["account_moves"], row["rekordbox_adds"]) == (2, 0, 0), row
    _held("run_show_pair_order_rekordbox", _fixed(document, w, places, run_id))


def test_an_account_gate_over_an_order_alone_fixture_is_what_run_show_emits(world, places):
    """U1224: an order made in rekordbox alone, read at the account gate."""
    w = paired(world, ("1", "2", "3"), ("1", "2", "3"))
    w.rekordbox_order("3", "1", "2")
    run_id = _first_gate(w)["run_id"]
    exited(pair_decide([run_id, pair_cli.REKORDBOX_GATE, "apply", "--actor", "a-person"]))
    exited(drive(["--run", run_id, *VERB]), ExitCode.DECISION_REQUIRED)
    document = _shown(run_id)
    gate = document["data"]["summary"]["gate"]
    assert gate["name"] == pair_cli.ACCOUNT_GATE
    (row,) = gate["shown"]["pairs to sync"]
    assert (row["rekordbox_moves"], row["account_moves"], row["account_adds"]) == (0, 1, 0), row
    _held("run_show_pair_order_account", _fixed(document, w, places, run_id))


def test_a_pair_gate_over_a_rename_alone_fixture_is_what_run_show_emits(world, places):
    """U1238: a twin whose account playlist was renamed, read at the rekordbox gate."""
    w = paired(world, ("1", "2"), ("1", "2"))
    store = pairs.PairStore(w.cfg)
    store._replace(ACCOUNT, twin=True, name="My Sunset")
    run_id = _first_gate(w)["run_id"]
    document = _shown(run_id)
    (row,) = document["data"]["summary"]["gate"]["shown"]["pairs to sync"]
    assert (row["twin"], row["renamed_to"], row["rekordbox_moves"]) == ("My Sunset", "Sunset Warmup", 0), row
    _held("run_show_pair_rename_rekordbox", _fixed(document, w, places, run_id))


def test_a_pass_with_nothing_new_and_pairs_waiting_fixture_is_what_the_pass_emits(
    tmp_path, monkeypatch, places
):
    from cratekit.cli import tail as tail_chain
    from tests.test_sync_land import Tail, _nothing_new
    from tests.test_sync_land_pairs import Pairs, _waiting

    _nothing_new(tmp_path, monkeypatch)
    tail = Tail()
    monkeypatch.setattr(tail_chain, "dispatch", tail)
    Pairs(_waiting()).bind(monkeypatch, tail)
    # U1119: the pass ends with INBOX's rotation, which here has nothing to write.
    from tests.test_sync_land_rotate import Rotation, _nothing

    Rotation(monkeypatch, tail, first=_nothing())
    # U1159: and last the account mirror, which here has nothing to write either.
    from tests.test_sync_land_mirror import Mirror
    from tests.test_sync_land_mirror import _nothing as _mirrored

    Mirror(monkeypatch, tail, first=_mirrored())
    code, document = drive(["sync", "land", "--pairs"])
    assert code == int(ExitCode.OK) and document["outcome"] == "no_op", document
    assert document["data"]["summary"]["pairs"]["state"] == "waiting"
    assert document["data"]["summary"]["rotate"]["state"] == "same"
    assert document["data"]["summary"]["mirror"]["state"] == "same"
    _held("sync_land_pairs", text_of(sync_fixed(document, document["run_id"], places)))
