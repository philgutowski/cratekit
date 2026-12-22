"""The approval window's false match removal fixture (U1186), written from the real verb.

``crate intake unland`` refuses an answer the menu bar app records (R-2793),
so the app offers only its no answer there and says who answers it. Its
fixture is a real ``intake unland`` on the disposable library of
``tests/test_intake_unland.py``, taken to its gate, then ``run show`` on its
run, put in fixed form and compared with the committed file as
``tests/test_app_fixtures.py`` compares the rest. Regenerate with ``REGEN=1``
and read the diff.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

from cratekit.core.exit_codes import ExitCode
from cratekit.intake import unland_cli
from tests.cli_drive import drive
from tests.test_app_fixtures import FIXTURES, check, gate_fixed, text_of
from tests.test_app_fixtures import places as places  # noqa: PLC0414
from tests.test_intake_unland import _gated, _row, _rows_file
from tests.test_intake_unland import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_intake_unland import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_intake_unland import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_intake_unland import landed as landed  # noqa: PLC0414
from tests.test_intake_unland import library as library  # noqa: PLC0414
from tests.test_intake_unland import machine as machine  # noqa: PLC0414
from tests.test_intake_unland import native_library as native_library  # noqa: PLC0414
from tests.test_intake_unland import silence as silence  # noqa: PLC0414

#: Every fixture this file writes, which the fixture folder's census reads.
UNLAND_FIXTURES = ("run_show_unland",)
#: What the unland run is put as, so the screen names one run.
UNLAND_RUN_FIXTURE = "run-fixture-unland"
#: What a rekordbox content id, which the database mints, is put as.
CONTENT_FIXTURE = "content-fixture-{}"
#: What the landing's dated year and day folders are put as.
DATED_FOLDER = "2026/01_01_26 "


def _fixed(document: dict[str, Any], places, run_id: str, ids: list[str]) -> str:
    named = json.loads(json.dumps(document).replace(run_id, UNLAND_RUN_FIXTURE))
    named["run_id"] = run_id
    fixed = gate_fixed(named, places)
    fixed["run_id"] = UNLAND_RUN_FIXTURE
    text = json.dumps(fixed)
    # The landing's folder is dated by the day the test ran.
    text = re.sub(r"\d{4}/\d{2}_\d{2}_\d{2} ", DATED_FOLDER, text)
    for index, content_id in enumerate(ids, start=1):
        text = re.sub(rf'(?<![0-9]){re.escape(content_id)}(?![0-9])', CONTENT_FIXTURE.format(index), text)
    return text_of(json.loads(text))


def test_the_unland_gate_fixture_is_what_run_show_emits(landed, tmp_path, places):
    cfg, _folders = landed
    one, _music = _row(cfg, "One")
    run_id = _gated(_rows_file(tmp_path, one))["run_id"]
    code, document = drive(["run", "show", run_id])
    assert code == int(ExitCode.OK), document
    gate = document["data"]["summary"]["gate"]
    assert gate["name"] == unland_cli.CONFIRM_GATE and gate["explicit"] is True, gate
    assert gate["options"] == ["apply", "abort"], gate
    text = _fixed(document, places, run_id, [one])
    if os.environ.get("REGEN") == "1":
        (FIXTURES / f"{UNLAND_FIXTURES[0]}.json").write_text(text, encoding="utf-8")
    check(UNLAND_FIXTURES[0], text, FIXTURES)
