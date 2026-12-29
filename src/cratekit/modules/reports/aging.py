"""Feature Inventory row 20: the intake aging report.

Intake is a listening queue, and what goes wrong is that nothing in it ever
LOOKS old. This report bands every intake grouping by the date in its own name.

- The thresholds come from configuration only; ``AgingThresholds`` has no
  defaults, so there is no hardcoded policy to fall back on.
- No folder is named here. Every grouping under the declared intake display,
  at any depth, is aged the same way, so a two stage workflow is two
  thresholds; the one exception is a folder the caller names as kept, below.
- An intake flow that is absent refuses rather than reading as one that is
  empty, since both would otherwise render as "nothing to do".
- A grouping under a folder the caller names as kept, directly below
  the intake display (INBOX's Archive and its years since U1120), is banded ``kept``: never stale, expired or failed, since the
  rotation put it there and removes it by its own rule (U1232), so no action on it remains.
- There is no ledger: the report is a pure function of the names, the
  thresholds and today's date, and writes nothing. A decision that must outlive
  a process belongs in the review queue.

Layer note: MODULES. Gated by the ``reports`` toggle (R5).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from cratekit.core import config, taxonomy
from cratekit.core.cause import Scope, refuse
from cratekit.modules.reports.export import LibraryView, Playlist

#: ISO first, then the month first shapes intake names use (``lisa_06_19_2026``,
#: ``3_9_26_phil``, ``02_19_26 lisa``), anchored on digits rather than position.
_ISO_IN_NAME = re.compile(r"(20\d{2})-(\d{1,2})-(\d{1,2})")
_MONTH_FIRST_IN_NAME = re.compile(r"(\d{1,2})[_-](\d{1,2})[_-](\d{2,4})")

#: The month word a landing appends (U1091), ``Melodic and Deep dec 26``, or with
#: the second landing's counter, ``Melodic and Deep dec 26 2``: only at the end and
#: only in lower case, as ``intake.batch_name.MONTH_WORDS`` writes it (a test holds
#: the two equal). It dates the name ahead of a date the account's own name carries.
_MONTH_WORDS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
_MONTH_WORD_AT_END = re.compile(rf"(?:^|\s)({'|'.join(_MONTH_WORDS)}) (\d{{2}})(?: \d+)?$")

#: The window a two digit year is read into, so ``_99_`` is 2099 rather than
#: 1999. It bounds the year, not the age; a future date is caught in ``_grouping``.
_CENTURY = 2000
_YEAR_FLOOR = 2000
_YEAR_CEILING = 2099


class AgingPolicyInvalid(ValueError):
    """Thresholds built wrongly in code; a config FILE is caught by ``config.validate``."""


@dataclass(frozen=True, slots=True)
class AgingThresholds:
    """When an intake grouping is stale, and when expired. NEITHER HAS A DEFAULT."""

    stale_days: int
    expired_days: int

    def __post_init__(self) -> None:
        if self.stale_days < 1:
            raise AgingPolicyInvalid(
                f"stale_days is {self.stale_days}; a grouping cannot be stale "
                f"before it exists, and a threshold of zero reports every intake "
                f"list as stale on the day it is created"
            )
        if self.expired_days < self.stale_days:
            raise AgingPolicyInvalid(
                f"expired_days is {self.expired_days} and stale_days is "
                f"{self.stale_days}; expiry that arrives before staleness makes "
                f"the two bands overlap, and a grouping would be reported in both"
            )


def thresholds_from(cfg: config.Config) -> AgingThresholds:
    """The declared policy, read from configuration and from nowhere else."""
    return AgingThresholds(
        stale_days=cfg.reports.intake_stale_days,
        expired_days=cfg.reports.intake_expired_days,
    )


@dataclass(frozen=True, slots=True)
class Grouping:
    """One intake grouping and its date and age; None is UNKNOWN, never zero."""

    path: tuple[str, ...]
    track_count: int
    intake_date: date | None = None
    age_days: int | None = None
    #: Dated by a month word alone (U1091): ``intake_date`` is the month's first
    #: day, so ``age_days`` is the most the grouping can be, never its exact age.
    month_only: bool = False

    @property
    def display(self) -> str:
        return self.path[-1] if self.path else ""


@dataclass(frozen=True, slots=True)
class AgingReport:
    """Every intake grouping, in exactly one band."""

    as_of: date
    thresholds: AgingThresholds
    expired: tuple[Grouping, ...] = ()
    stale: tuple[Grouping, ...] = ()
    current: tuple[Grouping, ...] = ()
    undated: tuple[Grouping, ...] = ()
    #: Under a folder the caller names as kept (INBOX / Archive and its years), dated or not.
    kept: tuple[Grouping, ...] = ()

    @property
    def groupings(self) -> tuple[Grouping, ...]:
        return (*self.expired, *self.stale, *self.current, *self.undated, *self.kept)


def parse_intake_date(name: str) -> date | None:
    """The FIRST plausible date in a grouping's name, or None, as :func:`intake_dating` reads it."""
    return intake_dating(name)[0]


def intake_dating(name: str) -> tuple[date | None, bool]:
    """The date a grouping's name gives, and whether it gives only the month.

    An ISO date anywhere first. Then the month word a landing appends (U1091),
    which outranks a date the account playlist's own name carries
    (``Phil 9-30-26 dec 26``, ``3_9_26_phil dec 26``): the name is that month's
    first day with the second half True, so the age is the most it can be and
    is said so. A month first date at the very front wins over it only when it
    falls on or after that day, as a set's posted day does after its set's
    month (``3_25_26 ... feb 26``), since a landing is never before the day
    its name opens with. Without a month word, a month first date at the front,
    where a renamed list carries its intake date, then the first anywhere. An
    impossible day returns None, so the name is shown undated and gets fixed.
    """
    iso = _ISO_IN_NAME.search(name)
    if iso is not None:
        return _date_or_none(int(iso.group(1)), int(iso.group(2)), int(iso.group(3))), False
    front = _MONTH_FIRST_IN_NAME.match(name)
    opens = _month_first(front) if front is not None else None
    worded = _MONTH_WORD_AT_END.search(name)
    if worded is not None:
        month = date(_CENTURY + int(worded.group(2)), _MONTH_WORDS.index(worded.group(1)) + 1, 1)
        if opens is not None and opens >= month:
            return opens, False
        return month, True
    if opens is not None:
        return opens, False
    for match in _MONTH_FIRST_IN_NAME.finditer(name):
        if (found := _month_first(match)) is not None:
            return found, False
    return None, False


def _month_first(match: re.Match[str]) -> date | None:
    """The date a month first match names, its two digit year read into the window, or None."""
    month, day, year = (int(match.group(index)) for index in (1, 2, 3))
    if year < 100:
        year += _CENTURY
    if not (_YEAR_FLOOR <= year <= _YEAR_CEILING):
        return None
    return _date_or_none(year, month, day)


def _date_or_none(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def intake_groupings(
    view: LibraryView, *, intake: taxonomy.Node, today: date
) -> tuple[Grouping, ...]:
    """Every playlist under the DECLARED intake flow, dated and aged.

    A grouping is any playlist with the intake display ANYWHERE above it, so an
    intake folder filed inside another is still aged, and two such folders both
    yield groupings. A tree with no such folder REFUSES, since returning nothing
    would read as a clear intake. Unreadable node kinds are refused once, in
    ``export``, so no view reaching here holds one.
    """
    wanted = intake.display
    if not view.has_folder(wanted):
        raise refuse(
            "intake-flow-absent",
            f"no folder named {wanted!r} appears anywhere in the exported tree, "
            f"so this report never found the intake flow it was asked about; "
            f"reporting nothing would read as an intake queue with nothing "
            f"waiting in it, which is the opposite conclusion",
            steps=(
                "check that the exported tree really holds the intake flow the "
                "taxonomy declares, and that the export is the current one",
                "if the flow is called something else in this library, change "
                "the declared display in the taxonomy template rather than "
                "renaming folders to match the software",
            ),
            scope=Scope.RUN,
            origin=("reports",),
            detail={"declared": wanted},
        )
    return tuple(
        _grouping(playlist, today=today)
        for playlist in view.playlists
        if wanted in playlist.path[:-1]
    )


def _grouping(playlist: Playlist, *, today: date) -> Grouping:
    """One playlist as a dated grouping. A future date is UNDATED, not current,
    because a typo in a year must not make a grouping permanently young.
    """
    intake_date, month_only = intake_dating(playlist.display)
    if intake_date is not None and intake_date > today:
        intake_date = None
    return Grouping(
        path=playlist.path,
        track_count=len(playlist.track_ids),
        intake_date=intake_date,
        age_days=None if intake_date is None else (today - intake_date).days,
        month_only=intake_date is not None and month_only,
    )


def is_kept(path: tuple[str, ...], *, intake: str, kept: frozenset[str]) -> bool:
    """Whether a playlist's path runs through a kept folder directly under the intake flow.

    The folder must sit IMMEDIATELY below an intake display and above the
    playlist, so ``INBOX / Archive / 2026 / batch`` and ``INBOX / Archive /
    batch`` are kept, while a playlist itself named ``Archive``, or an
    ``Archive`` folder anywhere else, is not.
    """
    folders = path[:-1]
    return any(
        folders[index] == intake and folders[index + 1] in kept
        for index in range(len(folders) - 1)
    )


def intake_aging(
    view: LibraryView,
    *,
    intake: taxonomy.Node,
    thresholds: AgingThresholds,
    today: date,
    kept: frozenset[str] = frozenset(),
) -> AgingReport:
    """Band every intake grouping by age. Reads a document, writes nothing.

    ``today`` has no default, so the answer never depends on the wall clock.
    ``kept`` names the folders under the intake flow whose groupings are the
    rotation's to keep or remove (Archive, U1120, U1232), each banded ``kept``
    whatever its age or date.
    """
    expired, stale, current, undated, kept_here = [], [], [], [], []
    for grouping in intake_groupings(view, intake=intake, today=today):
        if is_kept(grouping.path, intake=intake.display, kept=kept):
            kept_here.append(grouping)
        elif grouping.age_days is None:
            undated.append(grouping)
        elif grouping.age_days > thresholds.expired_days:
            expired.append(grouping)
        elif grouping.age_days > thresholds.stale_days:
            stale.append(grouping)
        else:
            current.append(grouping)
    return AgingReport(
        as_of=today,
        thresholds=thresholds,
        expired=_oldest_first(expired),
        stale=_oldest_first(stale),
        current=_oldest_first(current),
        undated=tuple(sorted(undated, key=lambda item: item.path)),
        kept=_oldest_first(kept_here),
    )


def _oldest_first(groupings: list[Grouping]) -> tuple[Grouping, ...]:
    """Oldest first, then by path, so ties keep one order across runs."""
    return tuple(sorted(groupings, key=lambda item: (-(item.age_days or 0), item.path)))
