"""``crate report tag-writes``: which verbs rewrote which audio files, and how
often, since the last backup (U1103).

A backup sends a rewritten audio file whole, so a tag pass that touches a
file twice makes the next backup send it twice over. This verb reads the tag
write log (:mod:`cratekit.core.tag_write_log`) since the files portion's last
backup, or since a given date, and ranks the files rewritten most and the
verbs responsible. It reads two state files and writes nothing.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, datetime

from cratekit.cli import registry
from cratekit.cli.findings import Finding, Status
from cratekit.cli.output import Envelope, load_config
from cratekit.core import backup_facts, tag_write_log
from cratekit.core.cause import Outcome, refuse
from cratekit.core.exit_codes import Remedy

#: How many files the report lists by name; the summary counts every one.
FILES_LISTED = 50

#: Where the start of the window came from.
SINCE_GIVEN = "given"
SINCE_BACKUP = "last backup"
SINCE_NO_BACKUP = "no backup recorded"
SINCE_UNREADABLE = "backup record unreadable"


def logged_field_writes(field: str) -> dict[str, frozenset[str]]:
    """Each file the tag write log shows a verb's write of ``field`` changed, by
    absolute path, and the verbs that made those writes (U1117).

    Only a write that changed the file counts, never a no op, a clear or a strip,
    and never one no dispatched verb made. Read here, where the log's report
    reads it, so a feature package asks the log without a core name of its own.
    """
    found: dict[str, set[str]] = {}
    for row in _changed(tag_write_log.read(), field):
        found.setdefault(row.path, set()).add(row.verb)
    return {path: frozenset(verbs) for path, verbs in found.items()}


def last_written(
    reading: tag_write_log.Reading, field: str, verbs: frozenset[str]
) -> dict[str, date]:
    """Each file whose ``field`` one of ``verbs`` changed, by absolute path, and the
    last day it did, on this machine's clock as a hand mark's day is (U1203)."""
    found: dict[str, date] = {}
    for row in _changed(reading, field):
        if row.verb in verbs:
            day = row.at.astimezone().date()
            found[row.path] = max(day, found.get(row.path, day))
    return found


def _changed(reading: tag_write_log.Reading, field: str) -> Iterator[tag_write_log.Row]:
    """The rows of a dispatched verb's write that changed ``field``."""
    for row in reading.rows:
        if row.action != tag_write_log.WRITE or row.no_op or field not in row.fields:
            continue
        if row.verb != tag_write_log.UNATTRIBUTED:
            yield row


def build(parser, entry: registry.Entry) -> None:
    parser.add_argument(
        "--since",
        dest="since",
        default=None,
        metavar="DATE",
        help=(
            "count writes from this ISO date on, local midnight unless a time is given; "
            "the last backup of the files by default"
        ),
    )
    parser.set_defaults(_handler=report_tag_writes)


def _since(ctx) -> tuple[datetime | None, str, str | None]:
    """The window's start, where it came from, and why the backup could not say."""
    written = getattr(ctx.args, "since", None)
    if written is not None:
        try:
            day = datetime.fromisoformat(written)
        except ValueError as exc:
            raise refuse(
                "report-as-of-invalid",
                f"{written!r} is not a date; a tag write report from a day nobody can "
                f"name would count writes this shell chose",
                remedy=Remedy.FIX_COMMAND_LINE,
                steps=("pass the since flag as an ISO date, for example 2026-12-01",),
            ) from exc
        if day.tzinfo is None:
            # A date or time with no zone is this machine's local time.
            day = day.astimezone()
        return day, SINCE_GIVEN, None
    cfg = load_config(("cli.tag_writes",))
    try:
        facts = backup_facts.read_facts(cfg)
    except backup_facts.BackupFactsUnreadable as exc:
        return None, SINCE_UNREADABLE, str(exc)
    fact = facts.get(backup_facts.Portion.FILES)
    if fact is None:
        return None, SINCE_NO_BACKUP, None
    return fact.completed_at, SINCE_BACKUP, None


def report_tag_writes(ctx) -> Envelope:
    """The files rewritten since the window opened, most rewritten first."""
    since, source, why = _since(ctx)
    reading = tag_write_log.read(since=since)
    summary = tag_write_log.summarize(reading.rows)

    findings: list[Finding] = [
        Finding(
            key="window",
            title="the writes counted",
            status=Status.INFO,
            detail=(
                f"every logged write, {source}"
                if since is None
                else f"since {since.isoformat()}, the {source}"
                if source == SINCE_BACKUP
                else f"since {since.isoformat()}, as given"
            ),
        )
    ]
    if why is not None:
        findings.append(
            Finding(
                key="window.backup-record",
                title="the last backup could not be read",
                status=Status.FAIL,
                detail=f"{why}; every logged write is counted instead",
            )
        )
    if reading.unreadable:
        findings.append(
            Finding(
                key="log.unreadable",
                title="lines of the tag write log could not be read",
                status=Status.FAIL,
                detail=(
                    f"{reading.unreadable} lines did not parse, so the counts below "
                    f"leave those writes out"
                ),
            )
        )
    for tally in summary.verbs:
        findings.append(
            Finding(
                key=f"verb.{tally.verb}",
                title=tally.verb,
                status=Status.INFO,
                detail=(
                    f"{tally.rewrites} rewrites of {tally.files} files, "
                    f"{tally.no_ops} writes that changed nothing"
                ),
            )
        )
    for tally in summary.files[:FILES_LISTED]:
        findings.append(
            Finding(
                key=f"file.{tally.path}",
                title=tally.path,
                status=Status.INFO,
                detail=(
                    f"rewritten {tally.rewrites} times by {', '.join(tally.verbs)}; "
                    + (
                        "its size could not be read"
                        if tally.size is None
                        else f"the next backup sends {tally.size} bytes"
                    )
                ),
            )
        )

    data = {
        "checks": [finding.to_json() for finding in findings],
        "summary": {
            "since": since.isoformat() if since is not None else None,
            "since_source": source,
            "rows": len(reading.rows),
            "unreadable_lines": reading.unreadable,
            "files_rewritten": len(summary.files),
            "files_listed": min(len(summary.files), FILES_LISTED),
            "rewrites": summary.rewrites,
            "no_ops": summary.no_ops,
            "bytes": summary.bytes,
            "unsized_files": summary.unsized,
            "rewritten_by_several_verbs": sum(
                1 for one in summary.files if len(one.verbs) > 1
            ),
            "verbs": [
                {
                    "verb": one.verb,
                    "rewrites": one.rewrites,
                    "files": one.files,
                    "no_ops": one.no_ops,
                }
                for one in summary.verbs
            ],
            "files": [
                {
                    "path": one.path,
                    "rewrites": one.rewrites,
                    "no_ops": one.no_ops,
                    "verbs": list(one.verbs),
                    "bytes": one.size,
                }
                for one in summary.files[:FILES_LISTED]
            ],
        },
    }
    return ctx.envelope(data=data, outcome=Outcome.OK if reading.rows else Outcome.NO_OP)


__all__ = ["FILES_LISTED", "build", "logged_field_writes", "report_tag_writes"]
