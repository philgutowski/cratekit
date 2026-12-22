"""Every gated database write rehearses in code or sits on a named exemption list (U1178).

The rehearsal rule (CLAUDE.md, U1092) was code for some verbs that write the
database and a session's hand procedure for the rest, and nothing told a new
verb that writes the database that it must join it. This guard reads the
registry and runs nothing: its POPULATION IS DERIVED, never listed, as every
registry entry whose ``writes`` meets ``DB_WRITE_SURFACES`` and whose
``planned_in`` is None. Each such verb is in exactly one of four tables:

* :data:`ON_THE_RULE`: its registry module holds a ``VERB`` that is an
  :class:`cratekit.intake.rehearsal_verbs.Verb`;
* :data:`OWN_PATH`: rehearsed by a path of its own, the function named;
* :data:`EXEMPT`: rehearsed by hand as CLAUDE.md says, each with its reason
  and, where one exists, the card that owes it;
* :data:`ON_PURPOSE`: never to be refused for want of a rehearsal (U1196), each
  with its reason, apart from ``EXEMPT`` so the list of what is owed can empty.

A verb in none fails, naming the verb, its module and the four tables; so
does a verb in two, a table entry the registry no longer has, a verb on the
rule whose module holds no ``VERB`` or never calls an
``assert_may_apply``, the refusal that makes the ``VERB``
bind, and a verb exempt or on its own path whose
module now holds one. So THE EXEMPTION LIST ONLY SHRINKS: each later card
takes its verbs off it as it puts them on the rule. A verb exempt on purpose
fails when its module starts demanding a rehearsal, by a ``VERB`` or the call.
"""

from __future__ import annotations

import ast
import dataclasses
import importlib
import inspect
from collections.abc import Callable, Iterable, Mapping

import pytest

from cratekit.cli import registry
from cratekit.intake import rehearsal_verbs

#: Each verb whose registry module holds a ``rehearsal_verbs.Verb`` as ``VERB``.
ON_THE_RULE: frozenset[str] = frozenset(
    {
        "sync.twins",
        "sync.pair",
        "sync.removed",
        "favorites.add",
        "adopt.apply",
        "adopt.move",
        "inbox.rotate",
        "inbox.split",
        "inbox.analyzed",
        "analyze.adopt",
        "route.resort",
        "tag.peak",
        "playlist.redate",
        "playlist.add",
    }
)

#: Each verb rehearsed by a path of its own, by the function that rehearses it.
OWN_PATH: Mapping[str, str] = {
    # The landing's rule, which sync land, sync night, label sync --go and the app's Sync reach.
    "intake.land": "cratekit.intake.land_cli:assert_rehearsed",
    # Each runs its engine's rehearsal on every run, before its gate.
    "swipe.apply": "cratekit.swipe.apply:rehearse",
    "intake.unland": "cratekit.intake.unland:rehearse",
}


@dataclasses.dataclass(frozen=True, slots=True)
class Exempt:
    """Why a verb is not on the rule in code, and the card that owes it, if any."""

    reason: str
    card: str = ""


_TAG_VERBS = "U1179, the tag verbs card"
_REPAIR_VERBS = "U1180, the repair and metadata card"
_FAVORITES = "its spine.run is given no admit, so no rehearsal verdict reaches its gate"
_NATIVE = (
    "it shares land_native.ask_then_write with the landing but not the landing's rule"
)

#: Each verb that writes the database and is rehearsed by hand, by session procedure.
EXEMPT: Mapping[str, Exempt] = {
    "tag.rows": Exempt("its gate carries no rehearsal verdict", _TAG_VERBS),
    "tag.suggest": Exempt("its gate carries no rehearsal verdict", _TAG_VERBS),
    "tag.set": Exempt("its gate carries no rehearsal verdict", _TAG_VERBS),
    "repair.numbers": Exempt("its gate carries no rehearsal verdict", _REPAIR_VERBS),
    "repair.rows": Exempt("its gate carries no rehearsal verdict", _REPAIR_VERBS),
    "repair.link": Exempt("its gate carries no rehearsal verdict", _REPAIR_VERBS),
    "metadata.mytags-vocals": Exempt("its gate carries no rehearsal verdict", _REPAIR_VERBS),
    "inbox.refill": Exempt("its gate carries no rehearsal verdict", _REPAIR_VERBS),
    "intake.inspiration": Exempt("its gate carries no rehearsal verdict", _REPAIR_VERBS),
    "tag.campaign": Exempt(
        "it shows a --rehearsed digest beside its plan but refuses nothing (R-1810)"
    ),
    "favorites.refresh": Exempt(_FAVORITES),
    "favorites.backfill": Exempt(_FAVORITES),
    "favorites.split": Exempt(_FAVORITES),
    "favorites.order": Exempt(_FAVORITES),
    "organize": Exempt(
        "it queues adopt apply's worker with no rule key, so its jobs rehearse by hand"
    ),
    "intake.file": Exempt(_NATIVE),
    "intake.shelve": Exempt(_NATIVE),
    "route.pending": Exempt("its gate carries no rehearsal verdict"),
    "route.inbox": Exempt("its gate carries no rehearsal verdict"),
}

#: Each verb the code must never refuse for want of a rehearsal (U1196). A session
#: still walks both recoveries first by hand, as CLAUDE.md says.
ON_PURPOSE: Mapping[str, Exempt] = {
    "restore.run": Exempt(
        "recovery: a refusal could leave an old capture unrestorable because the write code "
        "changed since, and a run past its steps on a copy would write the real audio files "
        "whose tags it puts back (R-1924); --dry-run walks it and performs no step"
    ),
    "rebuild": Exempt(
        "recovery: it is the only way to clear a tree a restore marked, every other write to "
        "that tree refuses until it runs, and it adds memberships and never removes one"
    ),
    "analyze.restamp": Exempt(
        "its worker writes the energy level file tag and no database row, every report "
        "saying db_written false (U58), though the registry declares db_metadata; a test "
        "in tests/test_analysis_workers.py holds the database unchanged"
    ),
}

#: The tables a refusal names, in the order it names them.
TABLES = ("ON_THE_RULE", "OWN_PATH", "EXEMPT", "ON_PURPOSE")


def population(entries: Iterable[registry.Entry]) -> dict[str, str]:
    """Every landed verb that writes the database, by name, its registry module beside it."""
    return {
        entry.name: entry.module
        for entry in entries
        if entry.writes & registry.DB_WRITE_SURFACES and entry.planned_in is None
    }


def holds_verb(module: str) -> bool:
    """Whether ``module`` holds a ``VERB`` that is a :class:`rehearsal_verbs.Verb`."""
    return isinstance(getattr(importlib.import_module(module), "VERB", None), rehearsal_verbs.Verb)


def refuses_unrehearsed(module: str) -> bool:
    """Whether ``module`` calls an ``assert_may_apply``, the refusal a ``VERB`` needs.

    A ``VERB`` alone binds nothing: the verb is on the rule only where its
    apply is refused without a matching rehearsal (U1178 review). Read as a
    call in the parsed source, so a comment or a docstring naming it is not one;
    ``rehearsal_verbs`` and ``rehearsal_scoped`` each hold one.
    """
    tree = ast.parse(inspect.getsource(importlib.import_module(module)))
    return any(
        isinstance(node, ast.Call)
        and (
            (isinstance(node.func, ast.Name) and node.func.id == "assert_may_apply")
            or (isinstance(node.func, ast.Attribute) and node.func.attr == "assert_may_apply")
        )
        for node in ast.walk(tree)
    )


def resolves(target: str) -> bool:
    """Whether ``module:function`` names a callable."""
    module, _, name = target.partition(":")
    found = importlib.import_module(module)
    for part in name.split("."):
        found = getattr(found, part, None)
        if found is None:
            return False
    return callable(found)


def problems(
    entries: Iterable[registry.Entry],
    *,
    on_rule: Iterable[str],
    own_path: Mapping[str, str],
    exempt: Mapping[str, Exempt],
    on_purpose: Mapping[str, Exempt],
    verb_of: Callable[[str], bool] = holds_verb,
    resolve: Callable[[str], bool] = resolves,
    refuses: Callable[[str], bool] = refuses_unrehearsed,
) -> list[str]:
    """Every way the four tables disagree with the registry, each naming its verb."""
    found = population(entries)
    tables: dict[str, frozenset[str]] = {
        "ON_THE_RULE": frozenset(on_rule),
        "OWN_PATH": frozenset(own_path),
        "EXEMPT": frozenset(exempt),
        "ON_PURPOSE": frozenset(on_purpose),
    }
    out: list[str] = []
    for name, module in sorted(found.items()):
        within = [table for table in TABLES if name in tables[table]]
        if not within:
            out.append(
                f"{name} ({module}) writes the database and is in none of "
                f"{', '.join(TABLES)}: put it on the rehearsal rule (a VERB that is a "
                f"rehearsal_verbs.Verb), name the function that rehearses it, or exempt it "
                f"with a reason"
            )
            continue
        if len(within) > 1:
            out.append(f"{name} ({module}) is in {' and '.join(within)}; it belongs in one")
            continue
        has_verb = verb_of(module)
        if within == ["ON_THE_RULE"] and not has_verb:
            out.append(f"{name} ({module}) is on the rule and its module holds no VERB")
        if within == ["ON_THE_RULE"] and has_verb and not refuses(module):
            out.append(
                f"{name} ({module}) is on the rule and its module never calls "
                f"an assert_may_apply, so nothing refuses an unrehearsed apply"
            )
        if within == ["EXEMPT"] and has_verb:
            out.append(
                f"{name} ({module}) is exempt and its module now holds a VERB; "
                f"take it off EXEMPT and put it ON_THE_RULE"
            )
        if within == ["OWN_PATH"] and has_verb:
            out.append(
                f"{name} ({module}) is on OWN_PATH and its module now holds a VERB; "
                f"put it ON_THE_RULE"
            )
        if within == ["EXEMPT"] and not exempt[name].reason.strip():
            out.append(f"{name} is exempt with no reason")
        if within == ["ON_PURPOSE"] and not on_purpose[name].reason.strip():
            out.append(f"{name} is exempt on purpose with no reason")
        if within == ["ON_PURPOSE"] and (has_verb or refuses(module)):
            out.append(
                f"{name} ({module}) is exempt on purpose and its module now demands a "
                f"rehearsal; take the demand out, or put it ON_THE_RULE"
            )
        if within == ["OWN_PATH"] and not resolve(own_path[name]):
            out.append(f"{name} names {own_path[name]}, which is not a function")
    for table in TABLES:
        for name in sorted(tables[table] - set(found)):
            out.append(
                f"{table} names {name}, which the registry does not hold as a landed verb "
                f"that writes the database"
            )
    return out


def _real(**tables) -> list[str]:
    return problems(
        registry.ENTRIES,
        on_rule=tables.get("on_rule", ON_THE_RULE),
        own_path=tables.get("own_path", OWN_PATH),
        exempt=tables.get("exempt", EXEMPT),
        on_purpose=tables.get("on_purpose", ON_PURPOSE),
        verb_of=tables.get("verb_of", holds_verb),
    )


def test_every_landed_database_write_is_on_the_rule_rehearsed_by_its_own_path_or_exempt():
    assert _real() == []


def test_the_population_is_the_registrys_own_and_not_empty():
    found = population(registry.ENTRIES)
    assert set(found) == set(ON_THE_RULE) | set(OWN_PATH) | set(EXEMPT) | set(ON_PURPOSE)
    # Both verbs this card put on the rule are read from the registry, not listed.
    assert found["sync.removed"] == "cratekit.sync.removed_cli"
    assert found["adopt.move"] == "cratekit.adopt.move_cli"


# Stand ins, each driven through the same checker


def _stand_in(name: str = "stand.in", *, writes=frozenset({"db_tree"}), planned_in=None, module="m.x"):
    model = registry.entry("sync.removed")
    return dataclasses.replace(
        model, name=name, handler_key=name, module=module, writes=frozenset(writes),
        planned_in=planned_in,
    )


def _check(
    *entries, on_rule=(), own_path=None, exempt=None, on_purpose=None, verbs=(),
    resolve=lambda _t: True, refusing=None,
):
    refusing = verbs if refusing is None else refusing
    return problems(
        entries,
        on_rule=on_rule,
        own_path=own_path or {},
        exempt=exempt or {},
        on_purpose=on_purpose or {},
        verb_of=lambda module: module in verbs,
        resolve=resolve,
        refuses=lambda module: module in refusing,
    )


def test_a_verb_writing_the_tree_in_no_table_fails_naming_it_its_module_and_the_tables():
    (said,) = _check(_stand_in())
    assert "stand.in (m.x)" in said
    assert all(table in said for table in TABLES)


@pytest.mark.parametrize("surface", sorted(registry.DB_WRITE_SURFACES))
def test_each_database_surface_puts_a_verb_in_the_population(surface):
    assert _check(_stand_in(writes={surface}))


def test_a_verb_in_two_tables_fails():
    (said,) = _check(_stand_in(), on_rule={"stand.in"}, exempt={"stand.in": Exempt("why")}, verbs={"m.x"})
    assert "stand.in" in said and "ON_THE_RULE and EXEMPT" in said


def test_an_exempt_verb_given_a_verb_fails_as_stale():
    (said,) = _check(_stand_in(), exempt={"stand.in": Exempt("why")}, verbs={"m.x"})
    assert "stand.in" in said and "now holds a VERB" in said


def test_an_own_path_verb_given_a_verb_fails():
    (said,) = _check(_stand_in(), own_path={"stand.in": "m.x:f"}, verbs={"m.x"})
    assert "stand.in" in said and "ON_THE_RULE" in said


def test_a_verb_on_the_rule_whose_module_holds_none_fails():
    (said,) = _check(_stand_in(), on_rule={"stand.in"})
    assert "stand.in" in said and "holds no VERB" in said


def test_a_verb_on_the_rule_whose_module_never_refuses_an_unrehearsed_apply_fails():
    (said,) = _check(_stand_in(), on_rule={"stand.in"}, verbs={"m.x"}, refusing=())
    assert "stand.in" in said and "never calls an assert_may_apply" in said


def test_a_refusal_only_named_in_a_comment_or_a_docstring_is_not_a_call(tmp_path, monkeypatch):
    (tmp_path / "named_only.py").write_text(
        '"""It would call assert_may_apply(verb) here."""\n'
        "# rehearsal_verbs.assert_may_apply(VERB, gate, found, needed, actor=actor)\n"
        "VALUE = 1\n"
    )
    (tmp_path / "calls_it.py").write_text(
        "from cratekit.intake import rehearsal_verbs\n"
        "def apply():\n"
        "    rehearsal_verbs.assert_may_apply(None, 'g', {}, None, actor='session')\n"
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    assert not refuses_unrehearsed("named_only")
    assert refuses_unrehearsed("calls_it")


def test_every_module_on_the_rule_calls_the_refusal():
    found = population(registry.ENTRIES)
    assert [name for name in sorted(ON_THE_RULE) if not refuses_unrehearsed(found[name])] == []


def test_an_own_path_function_that_does_not_resolve_fails():
    (said,) = _check(_stand_in(), own_path={"stand.in": "m.x:gone"}, resolve=lambda _t: False)
    assert "m.x:gone" in said


def test_an_exemption_with_no_reason_fails():
    (said,) = _check(_stand_in(), exempt={"stand.in": Exempt("  ")})
    assert "no reason" in said


@pytest.mark.parametrize("table", ["on_rule", "own_path", "exempt", "on_purpose"])
def test_a_table_entry_the_registry_lacks_fails(table):
    named = {
        "on_rule": {"gone.verb"},
        "own_path": {"gone.verb": "m.x:f"},
        "exempt": {"gone.verb": Exempt("why")},
        "on_purpose": {"gone.verb": Exempt("why")},
    }[table]
    (said,) = _check(**{table: named})
    assert "gone.verb" in said and "does not hold" in said


def test_planned_verbs_and_verbs_writing_only_files_or_remote_are_outside_the_population():
    assert _check(_stand_in(planned_in="U9999")) == []
    assert _check(_stand_in(writes={"files"})) == []
    assert _check(_stand_in(writes={"remote", "xml"})) == []


def test_the_real_tables_fail_when_a_verb_leaves_them():
    for name in ("sync.removed", "adopt.move", "tag.rows"):
        rule = ON_THE_RULE - {name}
        left = {key: value for key, value in EXEMPT.items() if key != name}
        said = _real(on_rule=rule, exempt=left)
        assert any(line.startswith(f"{name} (") and "in none of" in line for line in said), said


def test_the_two_verbs_this_card_put_on_the_rule_hold_their_verb():
    assert holds_verb("cratekit.sync.removed_cli")
    assert holds_verb("cratekit.adopt.move_cli")


def test_every_own_path_function_resolves():
    assert all(resolves(target) for target in OWN_PATH.values())


# Exempt on purpose (U1196)


def test_exactly_three_verbs_are_exempt_on_purpose():
    """A fourth is added here as well, on purpose, or the owed list has a way round it."""
    assert set(ON_PURPOSE) == {"restore.run", "rebuild", "analyze.restamp"}


def test_a_verb_exempt_on_purpose_with_no_reason_fails():
    (said,) = _check(_stand_in(), on_purpose={"stand.in": Exempt("  ")})
    assert "stand.in is exempt on purpose with no reason" in said


def test_a_verb_exempt_on_purpose_and_still_owed_a_rehearsal_fails():
    why = {"stand.in": Exempt("why")}
    (said,) = _check(_stand_in(), exempt=why, on_purpose=why)
    assert "stand.in" in said and "EXEMPT and ON_PURPOSE" in said


@pytest.mark.parametrize("demand", ["verbs", "refusing"])
def test_a_verb_exempt_on_purpose_whose_module_demands_a_rehearsal_fails(demand):
    (said,) = _check(
        _stand_in(), on_purpose={"stand.in": Exempt("why")}, **{"refusing": (), demand: {"m.x"}}
    )
    assert "stand.in" in said and "now demands a rehearsal" in said


def test_a_verb_exempt_on_purpose_with_its_reason_passes():
    assert _check(_stand_in(), on_purpose={"stand.in": Exempt("why")}) == []
