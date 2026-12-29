"""The name a landing gives its batch when nobody names it (U110).

A batch is a folder under the music folder named ``<date> <source>``,
``2026-10-03 Tidal playlists``, read at a glance, and a playlist under INBOX
named with the month at the end, ``Tidal playlists oct 26`` (U1162, below).
A date Cratekit appends to a playlist name rather than puts in front is the
month and year, lower case, :func:`month_word` (U1091).
The run identifier still names the intake file, where the mark verbs find
their pass. The source is read from what was queued, never typed; the first
row that says anything decides:

==========================================  ====================================
what the landing is handed                  the words
==========================================  ====================================
a manifest whose label rows name one label  that label's name, ``Sudbeat``
a manifest whose label rows name several    ``Labels``
a pass whose jobs listed account playlists  ``Tidal playlists``
a pass whose jobs listed the hearts         ``Favorites``
a pass whose jobs listed a set              ``Set``
a pass of more than one of those            joined, ``Tidal playlists and Favorites``
nothing that says                           ``Downloads``
==========================================  ====================================

A BATCH SAYS ONLY WHAT IT HOLDS (U1121): a native landing places each heart
in All Favorites and its month and keeps it out of the batch, so when every
heart was placed its INBOX playlist takes the name ``without`` the hearts'
word, ``Tidal playlists`` (``Downloads`` when nothing else is said).

TWO BATCHES ON ONE DAY FROM ONE SOURCE NEVER SHARE A PLAYLIST: the second gets
`` 2``. A name is taken while its folder is under the music folder or a
session record keeps it (a shelve's, or a native landing's, which makes no such
folder, U164), since the native writer adds to an INBOX playlist by name and a
reused name would merge two batches silently. A Bandcamp batch is named by
:func:`bandcamp` (U179). An account playlist keeps its own name, dated at the
end (U113, U175), :func:`inbox_names`, and a later landing of it joins the INBOX
playlist it has rather than making another (U1217, ``intake.inbox_join``).

THE INBOX PLAYLIST READS THE MONTH AT THE END (U1162). The folder keeps its
date first name, while a native landing names the batch's INBOX playlist
``<source> <mon yy>``, ``Tidal playlists dec 26``, by :func:`inbox_base` from
the folder's own name and its day, then numbered `` 2`` and on past every name
INBOX holds by :func:`free_inbox`, so two batches never share a playlist. A
date first playlist made before is read back by :func:`date_first_form`, which
``crate playlist redate`` renames by.

A PASS'S LANDING IS NAMED BY THE DAY THE PASS BEGAN (U1146), read off the
pass's name by :func:`pass_day` and held by :func:`named_on` for the whole
landing, so a landing left at its gate overnight plans the next morning to the
names, and the digest, it was rehearsed and asked by. A landing of no pass
names by the calendar's day.

Layer: modules.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable, Collection, Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import date, datetime, timezone

from cratekit.acquire import listdoc
from cratekit.core import config, jobs
from cratekit.intake import cli as intake_cli
from cratekit.intake import inbox_join, ingest, landing

#: The words for each kind of pass job, in the order they are joined.
PLAYLISTS = "Tidal playlists"
FAVORITES = "Favorites"
SET = "Set"
#: More than one label in one manifest.
LABELS = "Labels"
#: What a batch of Bandcamp purchases came from, before its label (U179).
BANDCAMP = "Bandcamp"
#: A landing handed nothing that says where its files came from.
DOWNLOADS = "Downloads"

_ORDER = (PLAYLISTS, FAVORITES, SET)

#: The intake job key a set is queued under; the hearts share a playlist's key
#: and are told apart by ``source_id``.
_SET_KEY = "intake.set"

#: What a folder name on a library volume cannot carry.
_UNSAFE = re.compile(r'[/\\:*?"<>|\x00-\x1f]')


#: The shape :func:`readable` gives a name, held beside the writer so a reader
#: cannot drift from it (U111).
_DEFAULT_SHAPE = re.compile(r"^\d{4}-\d{2}-\d{2} \S")


def is_default_shape(name: str) -> bool:
    """Whether ``name`` has a default batch name's shape, which a person can type too."""
    return bool(_DEFAULT_SHAPE.match(name))


def calendar_today() -> date:
    """The local calendar's day now. A seam for the suite."""
    return date.today()


def today() -> date:
    """The landing's date: its pass's day while :func:`named_on` holds one (U1146), else the
    local calendar's. A seam for the suite."""
    held = _NAMED_ON.get()
    return held.day if held is not None else calendar_today()


@dataclass(frozen=True, slots=True)
class PassDay:
    """The day a landing of the pass ``pass_name`` names by, the day the pass began (U1146)."""

    day: date
    pass_name: str


#: The pass's day while one landing of it plans and writes (U1146), else unset.
_NAMED_ON: ContextVar[PassDay | None] = ContextVar("cratekit_batch_named_on", default=None)

#: The gate screen's line saying the names carry a day that is not today (U1146).
NAMES_DATED = "names dated"

#: A pass's run as its name spells it, colons removed (:func:`pass_started`).
_PASS_RUN = re.compile(r"(\d{4})-(\d{2})-(\d{2})T(\d{2})(\d{2})(\d{2})Z-([0-9a-f]+)")


def pass_started(pass_name: str | None) -> datetime | None:
    """The instant the pass ``pass_name`` began, read off its name, or None for no pass's name.

    A pass is named for its run, ``<run without colons>_synced``, and a run
    begins with the instant it was minted (``output.new_run_id``), so the name
    carries the pass's start on every record of it. ONLY THAT EXACT FORM READS:
    the run is rebuilt with its colons and named again, and a name that does
    not come back equal is no pass's, a label run's bare run among them, so
    its landing keeps today.
    """
    from cratekit.intake import missing_cli

    head = (pass_name or "").removesuffix(missing_cli.SYNCED_SUFFIX)
    found = _PASS_RUN.fullmatch(head)
    if found is None:
        return None
    year, month, day, hour, minute, second, tail = found.groups()
    run_id = f"{year}-{month}-{day}T{hour}:{minute}:{second}Z-{tail}"
    if missing_cli.synced_name(run_id) != pass_name:
        return None
    try:
        return datetime(
            int(year), int(month), int(day), int(hour), int(minute), int(second),
            tzinfo=timezone.utc,
        )
    except ValueError:
        return None


def pass_day(pass_name: str | None) -> date | None:
    """The day the pass ``pass_name`` began on the local calendar, or None for no pass's name (U1146).

    FIXED WHEN THE PASS BEGAN, so a landing planned on the evening and one
    planned or answered the next morning name the same batch, the same filed
    folder and the same INBOX playlists, and digest alike.
    """
    began = pass_started(pass_name)
    return began.astimezone().date() if began is not None else None


@contextmanager
def named_on(day: date | None, pass_name: str | None) -> Iterator[None]:
    """Hold ``day`` as :func:`today` while one landing of ``pass_name`` runs (U1146).

    ``None`` holds nothing, so today is the calendar's. Every name the landing
    takes from today reads it: the batch and its name without the hearts, the
    filed folder and the account playlists' month word. Whether a name is free
    is still asked, of that day's name, before the gate and at the write. The
    twins' year is the calendar's, as ``sync twins`` and the account's year
    folder read it.
    """
    token = _NAMED_ON.set(PassDay(day, pass_name or "") if day is not None else None)
    try:
        yield
    finally:
        _NAMED_ON.reset(token)


def named_on_facts() -> dict[str, str]:
    """The gate screen's line when the names carry a day that is not today, else nothing (U1146)."""
    held = _NAMED_ON.get()
    now = calendar_today()
    if held is None or held.day == now:
        return {}
    return {
        NAMES_DATED: f"{held.day.isoformat()}, the day pass {held.pass_name} began; "
        f"today is {now.isoformat()}"
    }


def _folder_safe(text: str) -> str:
    """``text`` as one plain folder name, or ``""`` when nothing of it survives."""
    said = " ".join(_UNSAFE.sub("-", text).split())
    return said.lstrip(".").strip()


def label_words(rows: Iterable[listdoc.ManifestRow]) -> str | None:
    """The words a manifest's label rows say, or None when they name no label."""
    named: dict[str, str] = {}
    for row in rows:
        label = _folder_safe(landing._label_of(row))
        if label:
            named.setdefault(label.casefold(), label)
    if not named:
        return None
    return next(iter(named.values())) if len(named) == 1 else LABELS


def job_word(job: jobs.Job) -> str | None:
    """The word one intake job of a pass says, or None for a job of no pass kind."""
    if job.handler_key == _SET_KEY:
        return SET
    if job.handler_key in intake_cli.INTAKE_KEYS:
        source_id = str((job.payload or {}).get("source_id") or "")
        return FAVORITES if source_id == intake_cli.FAVORITES_SOURCE_ID else PLAYLISTS
    return None


def joined(words: Iterable[str]) -> str | None:
    """Every distinct word, in the fixed order, as a person would say the list."""
    present = set(words)
    ordered = [word for word in _ORDER if word in present]
    return ingest.spoken(ordered) if ordered else None


def pass_jobs(cfg: config.Config, pass_name: str) -> list[jobs.Job]:
    """The intake jobs of the pass ``pass_name`` names that SUCCEEDED, on this library.

    ``sync mark``'s own comparison; only a success, since a batch is named for
    what it carries.
    """
    from cratekit.intake import missing_cli

    with jobs.open_store() as store:
        return [
            job for job in succeeded_intake_jobs(store, cfg) if missing_cli.in_pass(job, pass_name)
        ]


def succeeded_intake_jobs(store, cfg: config.Config) -> list[jobs.Job]:
    """Every intake job on this library that SUCCEEDED, newest first, of any pass or none."""
    return [
        job
        for job in jobs.list_jobs(store)
        if job.handler_key in intake_cli.INTAKE_KEYS
        and job.library_id == cfg.library.volume_id
        and job.state is jobs.JobState.SUCCEEDED
    ]


def source_words(
    cfg: config.Config,
    *,
    label_rows: Iterable[listdoc.ManifestRow] = (),
    pass_name: str | None = None,
    without: frozenset[str] = frozenset(),
) -> str:
    """What the batch came from, by the table in this module's docstring, less any word of ``without``."""
    said = label_words(label_rows)
    if said is not None:
        return said
    if pass_name:
        said = joined(
            word
            for job in pass_jobs(cfg, pass_name)
            if (word := job_word(job)) and word not in without
        )
        if said is not None:
            return said
    return DOWNLOADS


def taken(cfg: config.Config, name: str, *, recorded: frozenset[str] | None = None) -> bool:
    """Whether a batch folder of ``name`` is under the music folder, or a record keeps the name.

    A dangling link counts. Asked before the gate and again under the lock. A
    shelve (U154) or a native landing (U164) leaves no folder while its INBOX
    playlist keeps the name, so their records keep it taken. ``recorded`` is
    the set already read, for a caller asking about several names.
    """
    recorded = recorded_names(cfg) if recorded is None else recorded
    return os.path.lexists(landing.target_dir(cfg, name)) or name in recorded


def recorded_names(cfg: config.Config) -> frozenset[str]:
    """Every batch name a shelve moved out of the music folder or a native landing kept (U164)."""
    from cratekit.intake import native, shelve

    names: set[str] = set()
    for record in _records(cfg):
        if record.workflow == shelve.WORKFLOW:
            moved = record.detail.get(shelve.SHELVED_KEY)
            if isinstance(moved, list):
                names.update(
                    str(one["batch"]) for one in moved if isinstance(one, dict) and one.get("batch")
                )
        elif record.workflow == native.WORKFLOW:
            for key in (native.BATCH_PLAYLIST_KEY, native.FILED_BATCH_KEY):
                kept = record.detail.get(key)
                name = kept.get("name") or kept.get("batch") if isinstance(kept, dict) else None
                if name:
                    names.add(str(name))
    return frozenset(names)


def filed_folders(cfg: config.Config) -> dict[str, str]:
    """The folder each batch was last filed in by a native landing, by batch name (U164)."""
    from cratekit.intake import native

    folders: dict[str, str] = {}
    for record in _records(cfg):
        if record.workflow != native.WORKFLOW:
            continue
        kept = record.detail.get(native.FILED_BATCH_KEY)
        if isinstance(kept, dict) and kept.get("batch") and kept.get("folder"):
            folders[str(kept["batch"])] = str(kept["folder"])
    return folders


def joined_name(found: inbox_join.Found, account_name: str, taken: Collection[str]) -> tuple[str, str]:
    """The name a joined INBOX playlist takes (U1217), and the one the record says Cratekit gave it.

    A NAME A PERSON GAVE IT STAYS. Otherwise it changes only when the account
    playlist was renamed: the new name with the month it first landed, counted
    past every name ``taken``. What ``crate playlist redate`` made of an old
    given name is Cratekit's own.
    """
    was, given = found.name, found.recorded.given
    form = account_form(given)
    redated = old_inbox_form(given) is not None and account_form(was) == form
    if was != given and not redated:
        return was, given
    if form is not None and form[0] == account_name:
        return was, was
    if given == account_name or counted_from(given, account_name):
        return was, was
    if form is None:
        landed = inbox_join.local_moment(found.recorded.started)
        base = dated(account_name, landed.date() if landed else date.today())
    else:
        base = f"{account_name} {form[1]}"
    name = free_inbox(base, set(taken) - {was})
    return name, name


def records(cfg: config.Config) -> list:
    """Every session record, refusing as :func:`free` does when one cannot be read (U1162)."""
    return _records(cfg)


def _records(cfg: config.Config) -> list:
    """Every session record, FAILING CLOSED on an unreadable one, which would free its name."""
    from cratekit.core import session
    from cratekit.core.cause import Remedy, refuse

    parsed, unreadable = session.scan_log(cfg)
    if unreadable:
        raise refuse(
            "internal-error",
            f"{session.unread_clause(unreadable, cfg)}, so no batch name can be called "
            "free; refusing rather than naming a batch after one a shelve or a landing "
            "may have filed",
            remedy=Remedy.REPORT_DEFECT,
            detail={
                "unreadable": [str(path) for path in unreadable],
                "unlisted": session.log_unlisted(unreadable, cfg),
            },
        )
    return list(parsed)


def free(cfg: config.Config, base: str) -> str:
    """``base``, or ``base 2``, ``base 3`` and on, the first no batch folder holds."""
    recorded = recorded_names(cfg)
    candidate, count = base, 1
    while taken(cfg, candidate, recorded=recorded):
        count += 1
        candidate = f"{base} {count}"
    return candidate


#: The INBOX playlist every native landing fills with its new rows (U166),
#: RESERVED, since a batch of that name would be written into and rotated with
#: the waiting rows. A test holds it equal to :data:`cratekit.intake.native.ANALYZE`.
ANALYZE = "Analyze"


#: The month words a trailing date is written in (U1091), fixed rather than the
#: locale's, so a name reads the same on every machine and every reader finds it.
MONTH_WORDS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")


def month_word(day: date) -> str:
    """The date Cratekit appends to a playlist name, ``apr 26`` for any day of April 2026 (U1091).

    The month's three letters in lower case, a space, the year's last two
    digits zero padded (``jan 05``). Never ``strftime("%b")``, which follows the locale.
    """
    return f"{MONTH_WORDS[day.month - 1]} {day.year % 100:02d}"


def dated(account_name: str, day: date) -> str:
    """An account playlist's INBOX name, ``Lisa_10_27_26 oct 26`` (U175, U1091)."""
    return f"{account_name} {month_word(day)}"


_MONTH_END = re.compile(rf"(?s)(?P<account>.+) (?P<month>(?:{'|'.join(MONTH_WORDS)}) \d\d)")


def account_form(name: str) -> tuple[str, str] | None:
    """The account's name and the month word of an INBOX name :func:`dated` made, or None (U1217).

    ``Lisa_10_27_26 oct 26 2`` reads ``("Lisa_10_27_26", "oct 26")``, its count
    aside, and a name from before U1091 reads as the one ``playlist redate``
    gives it. A name of neither form is nobody's to take apart.
    """
    old = old_inbox_form(name)
    if old is not None:
        name = old.base
    head, _, last = name.rpartition(" ")
    for text in (name, head if count_of(last) is not None else ""):
        found = _MONTH_END.fullmatch(text)
        if found is not None:
            return found["account"], found["month"]
    return None


def counted_from(name: str, base: str) -> bool:
    """Whether ``name`` is ``base`` with a count behind it, `` 2`` and on (U1217)."""
    head, _, last = name.rpartition(" ")
    return head == base and count_of(last) is not None


def inbox_names(wanted: Iterable[str], held: Iterable[str], *, batch: str) -> tuple[str, ...]:
    """The INBOX playlist each account playlist lands as when none is joined, in order (U113, U175).

    The account's name exactly (not a path), then :func:`today`'s month word.
    A name ``held`` under INBOX, the batch's, or one taken earlier in this
    landing gets `` 2`` and on, compared exactly as the database writer finds a
    playlist, so two account playlists of one name are ``<name> dec 26`` and
    ``<name> dec 26 2``. A later landing of one account playlist joins the
    playlist it has (U1217) and takes no name here, but on the xml bridge.
    Every name ends in a month word, so none is the reserved :data:`ANALYZE`.
    """
    on = today()
    taken = {*held, batch}
    named: list[str] = []
    for account_name in wanted:
        base = dated(account_name, on)
        candidate, count = base, 1
        while candidate in taken:
            count += 1
            candidate = f"{base} {count}"
        taken.add(candidate)
        named.append(candidate)
    return tuple(named)


def readable(
    cfg: config.Config,
    *,
    label_rows: Iterable[listdoc.ManifestRow] = (),
    pass_name: str | None = None,
    without: frozenset[str] = frozenset(),
) -> str:
    """The batch name a landing takes when ``--name`` is not given, less any word of ``without``."""
    words = source_words(cfg, label_rows=label_rows, pass_name=pass_name, without=without)
    return free(cfg, f"{today().isoformat()} {words}")


def without_hearts(
    cfg: config.Config,
    batch: str,
    *,
    label_rows: Iterable[listdoc.ManifestRow] = (),
    pass_name: str | None = None,
) -> str:
    """The name a default named ``batch`` takes when it holds no heart (U1121), or empty.

    Empty when the hearts' word is not in its words, so the name stays.
    """
    if label_words(label_rows) is not None or not pass_name:
        return ""
    if FAVORITES not in {job_word(job) for job in pass_jobs(cfg, pass_name)}:
        return ""
    other = readable(
        cfg, label_rows=label_rows, pass_name=pass_name, without=frozenset({FAVORITES})
    )
    return "" if other == batch else other


def bandcamp(cfg: config.Config, labels: Iterable[str | None]) -> str:
    """The batch name a landing of Bandcamp purchases takes, one label tag per file (U179).

    ``<date> Bandcamp <Label>`` when every file names one label, compared
    without case, else ``<date> Bandcamp``. Made free as every batch name is.
    """
    named: dict[str, str] = {}
    unnamed = False
    for label in labels:
        said = _folder_safe(label or "")
        if said:
            named.setdefault(said.casefold(), said)
        else:
            unnamed = True
    words = BANDCAMP
    if len(named) == 1 and not unnamed:
        words = f"{BANDCAMP} {next(iter(named.values()))}"
    return free(cfg, f"{today().isoformat()} {words}")


def set_day_word(day: date) -> str:
    """The first word of a set playlist name: ``3_25_26`` for 2026-03-25."""
    return f"{day.month}_{day.day:02d}_{day.year % 100:02d}"


def old_set_month_word(month: date) -> str:
    """The set's month as names made before U1091 end: ``5-26`` for May 2026.

    Written by nothing; a reader tries it after :func:`month_word` so a set
    playlist made in that form is still found.
    """
    return f"{month.month}-{month.year % 100:02d}"


def set_playlist_form(day: date, *, dj: str, name: str, month: date) -> str:
    """The set playlist name, ``3_25_26 Public Service NYC Live at Signal feb 26`` (U1091).

    The day is an argument, never today, so a backfill cannot invent a twin (R-949).
    """
    return f"{set_day_word(day)} {dj} {name} {month_word(month)}"


def old_set_playlist_form(day: date, *, dj: str, name: str, month: date) -> str:
    """The set playlist name as made before U1091, ``3_25_26 ... Signal 2-26``, for readers only."""
    return f"{set_day_word(day)} {dj} {name} {old_set_month_word(month)}"


def old_dated(account_name: str, day: date) -> str:
    """An account playlist's INBOX name as made before U1091, ``Lisa_10_27_26 2026-10-27``.

    Written by nothing; :func:`old_inbox_form` rebuilds a name with it to read it back (U1097).
    """
    return f"{account_name} {day.isoformat()}"


#: What a name made before U1091 is: an account playlist's INBOX name, or a set's.
OLD_INBOX = "inbox"
OLD_SET = "set"


@dataclass(frozen=True, slots=True)
class OldName:
    """A name in a form Cratekit appended before U1091, read back by rebuilding it (U1097).

    ``base`` is the same name in the form made now, before any count; ``count``
    the `` N`` an INBOX name carried, 1 for none; ``day`` the day the old form
    names, which orders two landings of one month.
    """

    kind: str
    base: str
    day: date
    count: int = 1


def _iso_day(text: str) -> date | None:
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def count_of(text: str) -> int | None:
    """`` N`` as :func:`inbox_names` writes it, 2 and on with no leading zero, or None."""
    if text.isascii() and text.isdigit() and str(int(text)) == text and int(text) >= 2:
        return int(text)
    return None


def old_inbox_form(name: str) -> OldName | None:
    """``name`` read as an INBOX name made before U1091, ``<account name> YYYY-MM-DD [N]``, or None.

    ONLY CRATEKIT'S EXACT FORM MATCHES: the account's name and the day are
    taken off the end and the name is rebuilt with :func:`old_dated` and its
    count, and anything that does not come back equal is not this form. A date
    inside the account's own name stays part of it.
    """
    head, _, last = name.rpartition(" ")
    count = count_of(last)
    if count is not None:
        head, _, last = head.rpartition(" ")
    day = _iso_day(last)
    if day is None or not head.strip():
        return None
    if old_dated(head, day) + (f" {count}" if count else "") != name:
        return None
    return OldName(OLD_INBOX, dated(head, day), day, count or 1)


_SET_DAY = re.compile(r"(\d{1,2})_(\d{2})_(\d{2})")
_OLD_SET_MONTH = re.compile(r"(\d{1,2})-(\d{2})")


def old_set_form(name: str) -> OldName | None:
    """``name`` read as a set playlist name made before U1091, ``3_25_26 <DJ> <set> 2-26``, or None.

    Proven as :func:`old_inbox_form` is, by rebuilding it with
    :func:`old_set_playlist_form`. The years are this century's, as
    :func:`set_day_word` and :func:`old_set_month_word` wrote them.
    """
    first, _, rest = name.partition(" ")
    middle, _, last = rest.rpartition(" ")
    dj, _, words = middle.partition(" ")
    opened, closed = _SET_DAY.fullmatch(first), _OLD_SET_MONTH.fullmatch(last)
    if opened is None or closed is None or not dj or not words:
        return None
    try:
        month_of_day, day_of_month, year = (int(one) for one in opened.groups())
        day = date(2000 + year, month_of_day, day_of_month)
        month = date(2000 + int(closed.group(2)), int(closed.group(1)), 1)
    except ValueError:
        return None
    form = {"dj": dj, "name": words, "month": month}
    if old_set_playlist_form(day, **form) != name:
        return None
    return OldName(OLD_SET, set_playlist_form(day, **form), day)


def numbered(base: str, count: int) -> str:
    """``base``, or ``base N`` from 2 on, as :func:`inbox_names` numbers a name."""
    return base if count <= 1 else f"{base} {count}"


#: What a date first batch name is to :func:`date_first_form` (U1162).
OLD_BATCH = "batch"


def date_first_form(name: str, *, counted: Callable[[str], bool]) -> OldName | None:
    """``name`` read as a date first batch name, ``2026-12-18 Alex Twin crate 2``, or None (U1162).

    ``base`` is the INBOX playlist name the batch takes now, its words and the
    month word of the day the name opens with, ``Alex Twin crate dec 26``;
    ``count`` the `` N`` :func:`free` gave the folder, 1 for none. A last
    number is that count ONLY WHEN ``counted`` says the name without it is a
    batch's (its folder is there, a record keeps it, or INBOX holds it), since
    :func:`free` numbers only a taken name, so a source word that ends in a
    number, ``Sector 7``, stays whole. Rebuilt and compared, as
    :func:`old_inbox_form` is: anything that does not come back equal is not
    this form.
    """
    if not is_default_shape(name):
        return None
    opened, _, words = name.partition(" ")
    day = _iso_day(opened)
    if day is None:
        return None
    count = 1
    head, _, last = words.rpartition(" ")
    number = count_of(last)
    if number is not None and head and counted(f"{opened} {head}"):
        words, count = head, number
    if not words or " ".join(words.split()) != words:
        return None
    if numbered(f"{day.isoformat()} {words}", count) != name:
        return None
    return OldName(OLD_BATCH, dated(words, day), day, count)


def inbox_base(cfg: config.Config, batch: str) -> str:
    """The INBOX playlist name a date first ``batch`` takes before any number, or ``""`` (U1162).

    ``Tidal playlists dec 26`` for ``2026-12-18 Tidal playlists`` and for its
    ``2026-12-18 Tidal playlists 2``. Empty for a name of any other shape, a
    person's own ``--name``, which names the playlist as it is.
    """
    form = date_first_form(batch, counted=lambda head: taken(cfg, head))
    return form.base if form is not None else ""


def free_inbox(base: str, held: Iterable[str]) -> str:
    """``base``, or ``base 2``, ``base 3`` and on, the first that no name in ``held`` is (U1162).

    Compared exactly, as the database writer finds a playlist, so a second
    batch of one source in one month is ``Tidal playlists dec 26 2``.
    """
    names = set(held)
    count = 1
    while numbered(base, count) in names:
        count += 1
    return numbered(base, count)
