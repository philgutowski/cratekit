"""``export set``'s matched rows, frozen on the run at its gate (R-2634).

The planning run freezes, beside the gate's offer, each set's matched rows (the
provider's answers), the list they were matched from by its fingerprint, the
year, and the write sets it offered by digest. A continue whose list is the
same reads the rows back and decides only the write set again, against the
ledger and the account, so a provider search that answers otherwise a minute
later cannot make the gate stale; a write set that changed still refuses, and
:func:`differences` names what moved. The model is U1111's ``setbuild
--from-sets``.

Layer: modules.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from typing import Any

from cratekit.acquire import match
from cratekit.cli.output import digest_of
from cratekit.modules.outbound import sets

#: The frozen record's shape; a record of another is planned afresh.
FROZEN_VERSION = 1

#: The screen's line naming what the write set changed since the answer, or
#: with none yet, since it was last shown.
CHANGED = "changed since it was shown"

#: U1151. A prune's two write lists, each by the verb a screen line says it with.
_TAKE_OFFS = (("take", "takes off"), ("settle", "records as already off"))
_TAKE_KEYS = tuple(key for key, _verb in _TAKE_OFFS)

#: A row's text fields, every one a string; ``position`` is the one integer.
_ROW_TEXT = ("artist", "title", "remote_id", "how", "reason")


@dataclass(frozen=True, slots=True)
class Held:
    """One set's rows as a planning run matched them, and what they were matched from."""

    rows: tuple[sets.SetRow, ...]
    year: str
    #: The fingerprint of the list the rows were matched from (:func:`listed`).
    listed: str


@dataclass(frozen=True, slots=True)
class Frozen:
    """What a planning run froze at the gate, read back off the run record."""

    sets: dict[str, Held]
    #: Each write set the gate offered that is still worth naming against, by
    #: its digest: the one last offered and the one a recorded answer binds.
    writes: dict[str, dict[str, Any]]
    #: Each provider track those write sets add or take off, by its row's (or
    #: for a take off, the account's) artist and title, so a track named against
    #: an answered write set keeps its name once its rows are matched afresh.
    named: dict[str, str]

    def rows_for(self, name: str, wanted: Sequence[match.Wanted]) -> Held | None:
        """The rows frozen for ``name``, only when matched from this very list."""
        held = self.sets.get(name)
        return held if held is not None and held.listed == listed(wanted) else None


def listed(wanted: Sequence[match.Wanted]) -> str:
    """The fingerprint of a set's list: every field of every row, in order.

    A list edited between the plan and the continue is matched afresh, never
    answered with rows another list gave.
    """
    return digest_of([asdict(one) for one in wanted])


def freeze(
    held: Mapping[str, Held],
    writes: Mapping[str, Mapping[str, Any]],
    named: Mapping[str, str],
) -> dict[str, Any]:
    """The run's record of the rows the gate's plan was decided from, as JSON."""
    adds = {
        one
        for write in writes.values()
        for set_ in _sets_of(write)
        for key in ("add", *_TAKE_KEYS)
        for one in set_.get(key) or ()
    }
    return {
        "version": FROZEN_VERSION,
        "sets": {
            name: {
                "listed": one.listed,
                "year": one.year,
                "rows": [
                    {"position": row.position, **{key: getattr(row, key) for key in _ROW_TEXT}}
                    for row in one.rows
                ],
            }
            for name, one in held.items()
        },
        "writes": {digest: dict(one) for digest, one in writes.items()},
        "named": {ref: name for ref, name in sorted(named.items()) if ref in adds},
    }


def _row(raw: Any) -> sets.SetRow | None:
    if not isinstance(raw, dict) or type(raw.get("position")) is not int:
        return None
    if not all(isinstance(raw.get(key), str) for key in _ROW_TEXT):
        return None
    return sets.SetRow(position=raw["position"], **{key: raw[key] for key in _ROW_TEXT})


def _held(raw: Any) -> Held | None:
    if not isinstance(raw, dict) or not isinstance(raw.get("rows"), list):
        return None
    if not (isinstance(raw.get("listed"), str) and isinstance(raw.get("year"), str)):
        return None
    rows = [_row(one) for one in raw["rows"]]
    if any(row is None for row in rows):
        return None
    return Held(tuple(row for row in rows if row is not None), raw["year"], raw["listed"])


def _write_set(raw: Any) -> bool:
    """Whether ``raw`` is one write set as an identity writes it: a set's, or a backfill's."""
    if not isinstance(raw, dict):
        return False
    listed_sets = raw.get("sets") if "sets" in raw else [raw]
    return isinstance(listed_sets, list) and all(
        isinstance(one, dict)
        and all(isinstance(one.get(key), str) for key in ("name", "action", "remote_id"))
        and "add" in one
        and all(_strings(one.get(key, [])) for key in ("add", *_TAKE_KEYS))
        for one in listed_sets
    )


def _strings(raw: Any) -> bool:
    return isinstance(raw, list) and all(isinstance(ref, str) for ref in raw)


def thawed(raw: Any) -> Frozen | None:
    """The frozen rows a record holds, or None for one this build cannot read as such.

    Every field is checked for the shape :func:`freeze` writes, never coerced,
    so a damaged record is planned afresh rather than read as a plan.
    """
    if not isinstance(raw, dict) or type(raw.get("version")) is not int:
        return None
    if raw["version"] != FROZEN_VERSION:
        return None
    held, writes, named = raw.get("sets"), raw.get("writes"), raw.get("named")
    if not isinstance(held, dict) or not isinstance(writes, dict):
        return None
    if not all(_write_set(one) for one in writes.values()):
        return None
    if not isinstance(named, dict) or not all(isinstance(one, str) for one in named.values()):
        return None
    thawed_sets = {str(name): _held(one) for name, one in held.items()}
    if any(one is None for one in thawed_sets.values()):
        return None
    return Frozen(
        {name: one for name, one in thawed_sets.items() if one is not None},
        {str(digest): dict(one) for digest, one in writes.items()},
        {str(ref): one for ref, one in named.items()},
    )


def _sets_of(identity: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """The set write sets an identity holds: a backfill's each, one set's, or none."""
    if "sets" in identity:
        listed_sets = identity["sets"]
    else:
        listed_sets = [identity] if "add" in identity else []
    return [one for one in listed_sets if isinstance(one, Mapping)]


def _by_name(identity: Mapping[str, Any]) -> dict[str, Mapping[str, Any]]:
    return {str(one.get("name")): one for one in _sets_of(identity)}


def _names(rows: Iterable[sets.SetRow]) -> dict[str, str]:
    return {row.remote_id: f"{row.artist} - {row.title}" for row in rows if row.remote_id}


def _tracks_moved(name: str, was: Sequence[str], now: Sequence[str], called) -> list[str]:
    """Each track one set's adds gained or lost, or that they turned round."""
    gained = [f"{name}: now adds {called(one)}" for one in now if one not in was]
    lost = [f"{name}: no longer adds {called(one)}" for one in was if one not in now]
    turned = list(was) != list(now) and sorted(was) == sorted(now)
    return gained + lost + ([f"{name}: adds the same tracks in another order"] if turned else [])




def _take_offs_moved(name: str, old: Mapping[str, Any], new: Mapping[str, Any], called) -> list[str]:
    """Each track one set's prune gained or lost since the write set answered."""
    said: list[str] = []
    for key, verb in _TAKE_OFFS:
        was, now = list(old.get(key) or ()), list(new.get(key) or ())
        said += [f"{name}: now {verb} {called(one)}" for one in now if one not in was]
        said += [f"{name}: no longer {verb} {called(one)}" for one in was if one not in now]
    return said


def differences(
    before: Mapping[str, Any], after: Mapping[str, Any], names: Mapping[str, str]
) -> list[str]:
    """Each playlist and track the write set changed, ``before`` the one answered.

    ``names`` names each provider track by its row's artist and title.
    """
    was, now = _by_name(before), _by_name(after)
    said: list[str] = []
    for name in dict.fromkeys([*was, *now]):
        old, new = was.get(name), now.get(name)
        if old is None or new is None:
            said.append(f"{name}: {'now planned' if old is None else 'no longer planned'}")
            continue
        said += [
            f"{name}: {key} was {old.get(key)!r}, now {new.get(key)!r}"
            for key in ("action", "remote_id")
            if old.get(key) != new.get(key)
        ]
        def called(one: str) -> str:
            return names.get(one, one)

        said += _tracks_moved(name, list(old.get("add") or ()), list(new.get("add") or ()), called)
        said += _take_offs_moved(name, old, new, called)
    if not said and before != after:
        said.append("the write set, in a field this build does not name")
    return said


def hold(
    run, gate: str, frozen: Frozen | None, held: Mapping[str, Held],
    identity: Mapping[str, Any], digest: str, context: dict[str, Any],
    *, taken: Mapping[str, str] | None = None,
) -> None:
    """Freeze ``held`` on ``run`` before ``gate`` is asked, naming what moved on ``context``.

    Named against the write set the answer bound, else the one last offered, so
    a second continue with no new answer still names what moved since it.
    Frozen before the gate is asked, so the record a refusal saves holds it
    beside the offer, and a stale offer's next answer binds this write set.
    ``taken`` names each track a prune takes off (U1151), which no row names.
    """
    answered = run.decisions.get(gate)
    bound = answered.digest if answered is not None else None
    kept = frozen.writes if frozen is not None else {}
    before = kept.get(bound or "") or kept.get(run.offers.get(gate, ""))
    earlier = list(frozen.sets.values()) if frozen is not None else []
    named = {
        **(frozen.named if frozen is not None else {}),
        **_names(row for one in [*earlier, *held.values()] for row in one.rows),
        **(taken or {}),
    }
    if before is not None and before != identity:
        context[CHANGED] = differences(before, identity, named)
    writes = {d: w for d, w in kept.items() if d == bound}
    writes[digest] = dict(identity)
    run.frozen[gate] = freeze(held, writes, named)
