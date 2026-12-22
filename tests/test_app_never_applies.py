"""U1186, R-2793: the gates the menu bar app never applies are the gates whose verbs refuse it.

The app's ``GateScreen.appNeverApplies`` names each gate whose verb refuses
an answer the app records, so the window offers no Apply there and says who
answers it. This file reads that declaration out of the Swift source, as
``tests/test_swipe_apply_waiting.py`` reads ``swipeCountLists``, and holds it
to the engine: every call under ``src/`` that reads whether the app answered a
gate is classified below, so a new one fails here until it is, and the gates
classified as refusing the app outright are exactly the app's set. The
engine's refusal stays the authority; the app's set only spares a doomed tap.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from cratekit.cli import registry
from cratekit.intake import unland_cli

ROOT = Path(__file__).resolve().parents[1]
GATE_SCREEN = ROOT / "app" / "Sources" / "CrateEngine" / "GateScreen.swift"
SOURCE = ROOT / "src" / "cratekit"

#: The call a verb makes to ask whether the app answered its gate.
ASKS = "answered_by_app("

#: Every module under ``src/cratekit`` that asks, and what it does with the
#: answer: ``refuses`` an app answer outright, naming the gate it asks of, or
#: ``verdict``, refusing it only off the landing's rehearsal verdict, which
#: the app reads as ``RehearsalVerdict.appMayApply`` (U964).
ASKERS: dict[str, tuple[str, str | None]] = {
    "intake/unland_cli.py": ("refuses", unland_cli.CONFIRM_GATE),
    "intake/land_cli.py": ("verdict", None),
    "intake/land_native.py": ("verdict", None),
}


def never_applied(text: str | None = None) -> set[str]:
    """The gates ``GateScreen.appNeverApplies`` names, read from its source."""
    source = GATE_SCREEN.read_text(encoding="utf-8") if text is None else text
    start = source.index("appNeverApplies")
    block = source[start : source.index("]\n", start)]
    found = set(re.findall(r'\(gate: "([^"]+)"', block))
    assert found, "GateScreen.swift declares no appNeverApplies"
    return found


def askers() -> set[str]:
    """Every module under ``src/cratekit`` that asks whether the app answered a gate."""
    return {
        path.relative_to(SOURCE).as_posix()
        for path in SOURCE.rglob("*.py")
        if ASKS in path.read_text(encoding="utf-8")
        # The definition itself asks nothing of any gate.
        and "def answered_by_app" not in path.read_text(encoding="utf-8")
    }


def refusing() -> set[str]:
    return {gate for kind, gate in ASKERS.values() if kind == "refuses" and gate is not None}


def held(declared: set[str]) -> None:
    """Fail unless ``declared`` is exactly the gates whose verbs refuse the app."""
    unknown = askers() - set(ASKERS)
    assert not unknown, (
        f"{sorted(unknown)} ask whether the app answered a gate and are not classified here; "
        "add each to ASKERS, and a gate it refuses the app on to GateScreen.appNeverApplies"
    )
    assert declared == refusing(), (
        f"GateScreen.appNeverApplies names {sorted(declared)}, but the verbs refuse the app "
        f"on {sorted(refusing())}"
    )


def test_every_module_that_asks_is_classified_and_still_asks():
    assert askers() == set(ASKERS)


def test_the_apps_set_is_the_gates_whose_verbs_refuse_it():
    held(never_applied())


def test_each_gate_the_app_never_applies_is_a_declared_gate():
    declared = {gate.name for entry in registry.entries() for gate in entry.gates}
    assert never_applied() <= declared


def test_a_refusing_gate_missing_from_the_apps_set_fails():
    """The check is what fails the battery, so it must see a gate left out."""
    with pytest.raises(AssertionError, match="appNeverApplies names"):
        held(never_applied() - {unland_cli.CONFIRM_GATE})
    with pytest.raises(AssertionError, match="appNeverApplies names"):
        held(never_applied() | {"swipe.apply.confirm"})
    with pytest.raises(AssertionError, match="declares no appNeverApplies"):
        never_applied("public static let appNeverApplies: [(gate: String, what: String)] = [\n]\n")
