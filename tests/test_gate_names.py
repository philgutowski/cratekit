"""Every declared gate has a plain name for the menu bar app (U1041).

The app names a waiting gate by what it does, from ``cli.gate_names``, so a
gate declared without a name would reach the menu as its id. These fail the
build first.
"""

from __future__ import annotations

import re

from cratekit.cli import gate_names, registry


def declared() -> set[str]:
    return {spec.name for entry in registry.ENTRIES for spec in entry.gates}


def test_every_declared_gate_has_a_plain_name():
    missing = sorted(declared() - set(gate_names.PLAIN_NAMES))
    assert missing == [], f"add a plain name in cli/gate_names.py for {missing}"


def test_no_plain_name_is_kept_for_a_gate_no_verb_declares():
    stray = sorted(set(gate_names.PLAIN_NAMES) - declared())
    assert stray == [], f"remove the plain names of {stray}"


def test_no_two_gates_share_a_plain_name():
    names = list(gate_names.PLAIN_NAMES.values())
    alike = sorted({name for name in names if names.count(name) > 1})
    assert alike == [], alike


def test_a_plain_name_is_words_never_an_id():
    for gate, name in gate_names.PLAIN_NAMES.items():
        assert name and name == name.strip() and len(name) <= 32, (gate, name)
        assert not re.search(r"[._/]|--|\d", name), (gate, name)
        assert gate not in name, (gate, name)


def test_a_gate_no_verb_declares_has_no_plain_name():
    assert gate_names.plain_name("intake.land.native") == "Landing approval"
    assert gate_names.plain_name("no.such.gate") is None
