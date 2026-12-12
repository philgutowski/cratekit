"""The guarded writer's adds only mark, the backstop of the rehearsal rule (U1092).

A plan classified as adds only goes to its gate without a rehearsal on a copy
(:mod:`cratekit.core.rehearsal_rule`). So a wrong classification can never
reach the library unrehearsed, the write runs on a handle marked by
:func:`adds_only`, and :func:`cratekit.core.rb_writer.commit_guarded` refuses
the commit and rolls it back when any pending statement would update, delete
or soft delete a row this run did not create, or the commit admits a removal,
a hard delete, an untagging or an unlinking. Part of :mod:`cratekit.core.rb_writer`,
which re-exports every public name here.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from contextlib import contextmanager
from typing import Any

from cratekit.core.rb_call_time import writer as _writer
from cratekit.core.rb_changes import _columns_of, _table_of, pending_objects
from cratekit.core.rb_tables import MEMBERSHIP_TABLE

#: The attribute a marked handle carries, read by the guarded commit.
ADDS_ONLY_MARK = "_cratekit_adds_only"

#: The refusal's reason, its own, so a reader tells it from the whitelist's.
ADDS_ONLY_VIOLATED = "adds-only-violated"


class AddsOnly:
    """The mark: what this run made, and every change a flush or a statement carried away.

    A flush empties the session of what the guarded commit would read, so each
    flush's modifications and deletes are kept here as it starts, and every
    statement run through the session that is not a select is kept too.
    """

    __slots__ = ("created", "flushed", "positioned", "statements")

    def __init__(self) -> None:
        #: Each object made pending since the mark, held so its identity stays its own.
        self.created: dict[int, Any] = {}
        #: Each modification or delete a flush since the mark carried, as pending_objects names one.
        self.flushed: list[tuple[Any, str, frozenset[str]]] = []
        #: Each statement run through the session since the mark that may write.
        self.statements: list[str] = []
        #: Each row a confined renumbering moved, whose position alone may change (U1119).
        self.positioned: dict[int, Any] = {}

    def admit_positions(self, rows: Iterable[Any]) -> None:
        """Admit a change of position, ``Seq`` and its time, on each row, and nothing else (U1119).

        Called by :func:`cratekit.core.rb_writer.reorder_children` alone, after
        it proved from SQL that the renumbering changed only those rows'
        positions, times and update counts; any other column still refuses.
        """
        for row in rows:
            self.positioned[id(row)] = row

    def note(self, _session: Any, instance: Any) -> None:
        self.created[id(instance)] = instance

    def before_flush(self, session: Any, _context: Any, _instances: Any) -> None:
        for obj in list(getattr(session, "dirty", ())):
            columns = frozenset(_columns_of(obj))
            if columns:
                self.flushed.append((obj, "modify", columns))
        for obj in list(getattr(session, "deleted", ())):
            self.flushed.append((obj, "delete", frozenset()))

    def executed(self, state: Any) -> None:
        if getattr(state, "is_select", False):
            return
        statement = getattr(state, "statement", None)
        said = " ".join(str(statement).split())
        if getattr(state, "is_update", False) or getattr(state, "is_delete", False):
            self.statements.append(said)
        elif said.split(" ", 1)[0].upper() in _WRITING_WORDS:
            self.statements.append(said)


#: The one column a confined renumbering may change beyond the bookkeeping (U1119).
_POSITION = frozenset({"Seq"})

#: The first words of a statement run directly through the session that writes
#: or may replace a row, which an adds only write never runs.
_WRITING_WORDS = frozenset({"UPDATE", "DELETE", "REPLACE", "INSERT", "UPSERT", "DROP", "ALTER"})

#: The session events the mark listens on, and the mark's handler for each.
_EVENTS = (("transient_to_pending", "note"), ("before_flush", "before_flush"),
           ("do_orm_execute", "executed"))


@contextmanager
def adds_only(db: Any, marked: bool = True) -> Iterator[AddsOnly | None]:
    """Mark ``db`` adds only for the body, so every guarded commit on it enforces it.

    With ``marked`` false the handle is left as it is, so a caller states the
    plan's classification rather than choosing whether to call. Every object a
    run makes pending is noted, so a field set on a row this run created after
    a flush is still the run's own.
    """
    if not marked:
        yield None
        return
    mark = AddsOnly()
    session = getattr(db, "session", None)
    listening = False
    if session is not None:
        from sqlalchemy import event

        for name, handler in _EVENTS:
            event.listen(session, name, getattr(mark, handler))
        listening = True
    setattr(db, ADDS_ONLY_MARK, mark)
    try:
        yield mark
    finally:
        if listening:
            from sqlalchemy import event

            for name, handler in _EVENTS:
                event.remove(session, name, getattr(mark, handler))
        try:
            delattr(db, ADDS_ONLY_MARK)
        except AttributeError:
            pass


def marked_adds_only(db: Any) -> AddsOnly | None:
    """The handle's adds only mark, or None for a handle written as before."""
    mark = getattr(db, ADDS_ONLY_MARK, None)
    return mark if isinstance(mark, AddsOnly) else None


def adds_only_violations(
    objects: Iterable[tuple[Any, str, frozenset[str]]],
    created: Iterable[int],
    *,
    admitted: Iterable[tuple[str, Iterable[str]]] = (),
    statements: Iterable[str] = (),
    positioned: Iterable[int] = (),
) -> list[str]:
    """Every way a pending commit is not adds only. Empty means it only adds.

    ``objects`` is :func:`pending_objects`'s answer, ``created`` the identities
    of the objects this run made, ``admitted`` each admission the commit asks
    (removals, deletions, untags, unlinks) by its verb. A creation is an add; a
    modification of a row this run created is an add; a modification of any
    other row's columns outside the binding's own bookkeeping, a soft delete
    marker anywhere, a move, a delete of a row the run did not create and any
    admission asked are not. A ROW IN ``positioned`` (U1119), the identities a
    confined renumbering moved, may change its ``Seq`` too, and nothing more.
    PURE, so every branch is tested with literals.
    """
    writer = _writer()
    mine = frozenset(created)
    moved = frozenset(positioned)
    violations: list[str] = []
    for verb, tables in admitted:
        asked = sorted(set(tables))
        if asked:
            violations.append(f"asks to {verb} rows in {asked}, which an adds only write never does")
    for said in statements:
        violations.append(f"runs a statement that writes directly, which an adds only write never does: {said[:200]}")
    seen: set[tuple[int, str, frozenset[str]]] = set()
    for obj, op, columns in objects:
        if (id(obj), op, columns) in seen:
            continue
        seen.add((id(obj), op, columns))
        if op == "create" or id(obj) in mine:
            continue
        table = _table_of(obj) or type(obj).__name__
        if op == "delete":
            violations.append(f"deletes a row of {table!r} that existed before this run")
            continue
        if writer.SOFT_DELETE_COLUMN in columns:
            violations.append(
                f"sets the soft delete marker of a row of {table!r} that existed before this run"
            )
        rewritten = sorted(
            set(columns) - writer.BOOKKEEPING_COLUMNS - (_POSITION if id(obj) in moved else frozenset())
        )
        if rewritten:
            violations.append(
                f"rewrites {rewritten} on a row of {table!r} that existed before this run"
            )
    return violations


def assert_adds_only(
    db: Any, mark: AddsOnly, asked: Iterable[tuple[str, Iterable[str]]] = ()
) -> None:
    """Refuse a commit on a handle marked adds only that would change what existed (U1092).

    ``asked`` is each admission the commit asks, by its verb, as
    :func:`adds_only_violations` reads it.
    """
    violations = adds_only_violations(
        [*mark.flushed, *pending_objects(getattr(db, "session", None), db)],
        mark.created,
        admitted=asked,
        statements=mark.statements,
        positioned=mark.positioned,
    )
    if violations:
        raise _refusal(violations)


def gap_closing_violations(
    planned: Mapping[str, tuple[str, int, int]], created: Iterable[str]
) -> list[str]:
    """Each membership the closing up moves that this run did not make (R-2585). PURE.

    ``planned`` is :func:`cratekit.core.rb_writer.contiguous_positions`'s
    answer, ``created`` the membership ids this run made. A row the run
    appended may move, since it is the run's own; any other is a row of the
    library renumbered, which an adds only write never does.
    """
    mine = {str(one) for one in created}
    return [
        f"closes the gaps of the playlist {playlist!r} by moving its membership {key!r}, "
        f"which existed before this run, from place {before} to {after}"
        for key, (playlist, before, after) in sorted(planned.items())
        if str(key) not in mine
    ]


def assert_gap_closing_adds_only(
    db: Any, mark: AddsOnly, planned: Mapping[str, tuple[str, int, int]]
) -> None:
    """Refuse and roll back a closing up, on a handle marked adds only, that moves a row there (R-2585).

    Called by :func:`cratekit.core.rb_writer.close_gaps` before it writes, so
    a playlist that held a gap the plan did not count (one made after the
    plan, or a playlist the plan did not name) is never renumbered unrehearsed.
    """
    created = [
        str(getattr(obj, "ID", ""))
        for obj in mark.created.values()
        if _table_of(obj) == MEMBERSHIP_TABLE
    ]
    violations = gap_closing_violations(planned, created)
    if violations:
        db.rollback()
        raise _refusal(violations)


def _refusal(violations: list[str]) -> Exception:
    """The adds only refusal, naming every violation."""
    return _writer()._unavailable(
        "adds-only-violated",
        "the plan was classified as adds only, so it was not rehearsed on a copy, "
        "and this commit would change what the library already held; it was rolled "
        "back and nothing was written, which is a defect in the classification, so "
        "rehearse the write and report it:\n  - " + "\n  - ".join(violations),
        detail={"violations": violations},
    )
