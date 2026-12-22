"""The approval window's rekordbox pair gate with rows it keeps (U1186), written from the real verb.

A paired playlist whose service swapped two entries for new releases and
withdrew a third keeps all three rows in rekordbox (U1112), and the window
says so with counts, each under its playlist (R-2651). The plan also takes
off a row a person removed on the account, a change, so it is rehearsed under
its run and shown again, as the pass does (U1095); the screen then carries
the verdict the app approves over (R-2595). Driven through ``crate sync
pair`` on the relink suite's disposable database with its catalogue faked,
then ``run show``, put in fixed form and compared with the committed file as
``tests/test_app_fixtures.py`` compares the rest. Regenerate with ``REGEN=1``
and read the diff.
"""

from __future__ import annotations

import json
import os
from typing import Any

from cratekit.core.exit_codes import ExitCode
from cratekit.sync import pair_cli
from tests._sync_builders import exited, rehearse_pair_run
from tests.cli_drive import drive
from tests.test_app_fixtures import FIXTURES, check, gate_fixed, text_of
from tests.test_app_fixtures import places as places  # noqa: PLC0414
from tests.test_app_pair_fixtures import PAIR_RUN_FIXTURE
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import VERB, sync
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import isrc
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_relink import _reissued

#: Every fixture this file writes, which the fixture folder's census reads.
KEPT_FIXTURES = ("run_show_pair_rekordbox_kept",)
#: What the pair run is put as: the pair fixtures' own name, so the window
#: reads ``decide_pair_next_gate`` as the next gate of this run.
KEPT_RUN_FIXTURE = PAIR_RUN_FIXTURE
#: What a rekordbox playlist's identifier, which the database mints, is put as.
PLAYLIST_FIXTURE = "rekordbox-playlist-fixture-{}"


def _kept(world) -> tuple[str, str]:
    """GIG READY Opener, rows 1 to 4 synced whole; then two reissued, one withdrawn, one taken off."""
    opener = world.in_gig_ready("Opener", "1", "2", "3", "4")
    assert sync()[0] == int(ExitCode.OK)
    made = world.titled("GIG READY Opener")
    assert sync()[0] == int(ExitCode.OK)
    assert world.account.playlists[made] == ["t1", "t2", "t3", "t4"]
    _reissued(world, made, "t1", "t1r", isrc("1"))
    _reissued(world, made, "t2", "t2r", isrc("2"))
    world.account.playlists[made].remove("t3")
    world.account.withdrawn.add("t3")
    # A person took t4 off; the catalogue still offers it, so its row is removed.
    world.account.playlists[made].remove("t4")
    return opener, made


def _gate(argv: list[str]) -> dict[str, Any]:
    code, envelope = drive(argv)
    assert code == int(ExitCode.DECISION_REQUIRED), envelope
    assert envelope["cause"]["detail"]["gate"] == pair_cli.REKORDBOX_GATE, envelope
    return envelope


def test_the_rekordbox_pair_gate_with_kept_rows_fixture_is_what_run_show_emits(world, places):
    opener, made = _kept(world)
    run_id = _gate(list(VERB))["run_id"]
    rehearsed = exited(rehearse_pair_run(run_id))
    assert rehearsed["data"]["totals"]["rehearsal"]["verdict"] == "rehearsed", rehearsed
    # SHOWN AGAIN, as the pass's pair step shows it, so the screen reads the verdict.
    _gate(["--run", run_id, *VERB])
    code, document = drive(["run", "show", run_id])
    assert code == int(ExitCode.OK), document
    gate = document["data"]["summary"]["gate"]
    shown = gate["shown"]
    assert gate["name"] == pair_cli.REKORDBOX_GATE, gate
    assert shown["rehearsal_verdict"]["verdict"] == "equal", shown["rehearsal_verdict"]
    actions = [(item["side"], item["action"]) for item in shown["items"]]
    assert actions.count(("rekordbox", "relinked")) == 2, actions
    assert actions.count(("rekordbox", "withdrawn")) == 1, actions
    assert actions.count(("rekordbox", "remove")) == 1, actions
    named = json.loads(json.dumps(document).replace(run_id, KEPT_RUN_FIXTURE))
    named["run_id"] = run_id
    fixed = gate_fixed(named, places)
    fixed["run_id"] = KEPT_RUN_FIXTURE
    text = json.dumps(fixed)
    for index, playlist in enumerate((opener, made), start=1):
        text = text.replace(playlist, PLAYLIST_FIXTURE.format(index))
    text = text_of(json.loads(text))
    if os.environ.get("REGEN") == "1":
        (FIXTURES / f"{KEPT_FIXTURES[0]}.json").write_text(text, encoding="utf-8")
    check(KEPT_FIXTURES[0], text, FIXTURES)
