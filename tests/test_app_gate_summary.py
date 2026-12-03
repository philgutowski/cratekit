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
