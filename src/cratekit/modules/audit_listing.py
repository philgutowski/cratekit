"""The listing both whole library audits print, in ``audit coverage``'s shape (U1017).

``crate audit titles`` and ``crate audit vocals`` each sort every active row
into a kind and list the rows of the kinds a person acts on. This builds their
one ``diagnostic/1`` payload: a check per listed row, a line saying when the
limit cut the list, and a summary counting every kind whatever the limit, so a
limit never hides a total. Each check's detail opens with the row's artist
and title, since the human renderer prints a check's key and detail only, and
a closing note counts every kind on that surface too.

Layer: modules, in no toggle's home, so both toggles' engines may import it;
it reads nothing and writes nothing.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

#: The doctor's statuses, as strings: a row to act on, and a note.
FAIL = "fail"
INFO = "info"

#: What a listed row asks of a person: settle it with the verb its detail names.
REMEDY = "complete-pending-action"


@dataclass(frozen=True, slots=True)
class Sorted:
    """One row of an audit, as the listing reads it; each engine's row extends it."""

    content_id: str
    artist: str
    title: str
    kind: str

    @property
    def name(self) -> str:
        """Artist and title as a person finds the track, or its content id."""
        return f"{self.artist} - {self.title}".strip(" -") or self.content_id


def by_name(row: Sorted) -> tuple[str, str, str]:
    """Artist, then title, then content id, so two runs of one library agree."""
    return (row.artist.casefold(), row.title.casefold(), row.content_id)


def counts(rows: Sequence[Sorted], kinds: Sequence[str]) -> dict[str, int]:
    """How many rows each kind holds, every kind named, zero included."""
    found = dict.fromkeys(kinds, 0)
    for row in rows:
        found[row.kind] += 1
    return found


def payload(
    rows: Sequence[Sorted],
    *,
    kinds: Sequence[str],
    listed: Sequence[str],
    limit: int,
    describe: Callable[[Any], str],
    noun: str,
    summary: Mapping[str, Any],
) -> tuple[dict[str, Any], int]:
    """The ``diagnostic/1`` data and how many rows a person has to act on.

    ``listed`` are the kinds shown, in that order, each sorted by name. The
    count of rows to act on is read off the rows, never off the list.
    """
    wanted = [row for kind in listed for row in sorted(
        (row for row in rows if row.kind == kind), key=by_name
    )]
    shown = wanted[: max(0, int(limit))]
    checks = [
        {
            "key": f"{row.kind}.{row.content_id}",
            "title": row.name,
            "status": FAIL,
            "detail": f"{row.name}: {describe(row)}",
            "remedy": REMEDY,
        }
        for row in shown
    ]
    if len(shown) < len(wanted):
        checks.append(
            {
                "key": f"{noun}.truncated",
                "title": "the list above is not the whole answer",
                "status": INFO,
                "detail": (
                    f"{len(shown)} of {len(wanted)} rows to act on are listed; "
                    f"raise the limit to see the rest"
                ),
                "remedy": None,
            }
        )
    found = counts(rows, kinds)
    checks.append(
        {
            "key": f"{noun}.counts",
            "title": "every row, by kind",
            "status": INFO,
            "detail": ", ".join(f"{kind} {count}" for kind, count in found.items()),
            "remedy": None,
        }
    )
    data = {
        "checks": checks,
        "summary": {
            **summary,
            "rows": len(rows),
            "kinds": found,
            "to_act_on": len(wanted),
            "listed": len(shown),
        },
    }
    return data, len(wanted)


def add_limit(parser: Any, default: int) -> None:
    """The one ``--limit`` both audits take, worded as ``audit coverage``'s."""
    parser.add_argument(
        "--limit",
        type=int,
        default=default,
        help=(
            "how many rows to list; the summary reports the true totals either "
            "way, and zero lists none"
        ),
    )


__all__ = ["FAIL", "INFO", "REMEDY", "add_limit", "by_name", "counts", "payload"]
