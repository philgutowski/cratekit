"""The words the gate window's summary reads off the engine, held to the engine (U1064).

``GateSummary.swift`` says a landing's added rows and each swipe apply action
in words, and the apply result from its applied warning; it matches them by
the engine's own strings. A rename on either side would leave the window
silently saying less, so each string the Swift declares is read here and held
to the Python constant it copies.
"""

from __future__ import annotations

import re
from pathlib import Path

from cratekit.intake import native
from cratekit.swipe import apply, apply_cli, energies, favourites, genres, plan, vocals
from tests.test_swipe_apply import _gated
from tests.test_swipe_apply import on as on  # noqa: PLC0414
from tests.test_swipe_plan import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_swipe_plan import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_swipe_plan import cfg as cfg  # noqa: PLC0414
from tests.test_swipe_plan import db as db  # noqa: PLC0414
from tests.test_swipe_plan import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_swipe_plan import library as library  # noqa: PLC0414
from tests.test_swipe_plan import offline as offline  # noqa: PLC0414
from tests.test_swipe_plan import titled as titled  # noqa: PLC0414
from tests.test_swipe_plan import tree as tree  # noqa: PLC0414
from tests.test_swipe_vocals import _library, _record

SUMMARY = Path(__file__).resolve().parents[1] / "app" / "Sources" / "CrateEngine" / "GateSummary.swift"


def _source() -> str:
    return SUMMARY.read_text(encoding="utf-8")


def test_each_swipe_action_the_window_says_is_one_the_engine_emits():
    said = re.findall(r'\(action: "([^"]+)", said:', _source())
    assert said, "GateSummary.swift declares no swipeActions"
    written = {
        plan.OFFERED, apply.FINISH, favourites.FAVOURITE, genres.GENRE, vocals.VOCALS,
        energies.ENERGY, plan.MARKED,
    }
    assert set(said) == written and len(said) == len(written), said
    # What changes nothing is left to Details, never said as a change.
    assert not set(said) & {plan.KEPT, plan.LEFT, plan.NO_EFFECT}


def test_the_landing_and_the_result_match_the_engines_strings():
    text = _source()
    assert f'static let added = "{native.ADD}"' in text
    assert f'static let swipeApplied = "{apply_cli.APPLIED}"' in text


def test_each_vocals_item_reads_its_yes_or_no_off_one_vocals_line(tree, db, on, tmp_path, offline):
    """The item carries no value (``apply_cli._item``), so the app reads it off the
    ``vocals`` fact: one line per item, ``artist - title: location (value: ...)``."""
    cfg = on
    _library(tree, db, cfg)
    _record(tmp_path, cfg, ("1", "vocals", "yes"), ("2", "vocals", "no"))
    shown = _gated()["cause"]["detail"]["shown"]
    items = [item for item in shown["items"] if item["action"] == vocals.VOCALS]
    assert len(items) == 2, shown["items"]
    read = {}
    for item in items:
        assert "chosen" not in item, "the app could read the value off the item instead"
        lead = f"{item['artist'] or ''} - {item['title']}: "
        (line,) = [one for one in shown["vocals"] if one.startswith(lead)]
        word = re.split(r"[:,)]", line[line.rindex(" (") + 2:])[0]
        read[item["title"]] = word
    assert read == {"track 1": "yes", "track 2": "no"}
