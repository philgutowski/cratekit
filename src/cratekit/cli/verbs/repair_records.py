"""``crate repair records``: a credential an older build wrote, out of Cratekit's own records (U1234).

A build before R-3149 kept the address of a refused request in its records, the
account's session identifier in it. Plainly it counts, for each kind of record, how
many hold one, and changes none of them; ``--apply`` takes it out and counts again. It
prints counts and kinds alone, never a value, an address, a track or a path.
:mod:`cratekit.cli.record_cleanup` says what is rewritten and what is left.
"""

from __future__ import annotations

import argparse
from typing import TYPE_CHECKING

from cratekit.cli import record_cleanup, registry
from cratekit.cli.findings import Finding, Report, Status
from cratekit.cli.output import Envelope, load_config
from cratekit.core.cause import Outcome

if TYPE_CHECKING:  # pragma: no cover - import cycle avoidance for typing only
    from cratekit.cli import Context

#: Said at the end of every run, because a clean count is not a clean backup.
BACKUPS = (
    "backups and the library's snapshots were not opened, and still hold whatever "
    "they held when they were taken"
)


def build(parser: argparse.ArgumentParser, entry: registry.Entry) -> None:
    parser.add_argument(
        "--apply",
        action="store_true",
        help="take the credentials out of the records counted, then count again; "
        "without it no record is changed",
    )
    parser.set_defaults(_handler=repair)


def _number(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


def _place(place: record_cleanup.Place, *, applied: bool) -> Finding | None:
    """What one kind of record holds, or None when there is nothing to say of it."""
    said: list[str] = []
    if place.holding:
        said.append(f"{_number(place.holding, 'record holds', 'records hold')} one")
    if place.records:
        said.append(
            f"{place.records} could not be rewritten; run it again"
            if applied else f"{place.records} can be rewritten"
        )
    if place.traces:
        said.append(
            f"{_number(place.traces, 'copy is', 'copies are')} left in space the database "
            f"no longer uses or in its log"
            + ("; close what has it open and run it again" if applied else "")
        )
    said += [
        f"{count} left as {'it is' if count == 1 else 'they are'}, since {why}"
        for why, count in sorted(place.left.items())
    ]
    if place.unread:
        said.append(
            f"{_number(place.unread, 'file', 'files')} could not be read, so what "
            f"{'it holds' if place.unread == 1 else 'they hold'} is unknown"
        )
    if not said:
        return None
    return Finding(
        key=f"records.{place.key}",
        title=place.called,
        status=Status.FAIL if place.unread or (applied and (place.records or place.traces))
        else Status.INFO,
        detail=f"{place.called}: {'; '.join(said)}",
    )


def _closing(places: tuple[record_cleanup.Place, ...], *, away: bool) -> str:
    """The count in one sentence, never clean over a file that was not read."""
    holding = sum(place.holding for place in places)
    traces = sum(place.traces for place in places)
    unread = sum(place.unread for place in places)
    said = (
        f"{_number(holding, 'record holds', 'records hold')} an account credential"
        if holding else "no record that was read holds an account credential"
    )
    if traces:
        said += f", and {_number(traces, 'copy is', 'copies are')} left in a database's unused space or log"
    if unread:
        said += f"; {_number(unread, 'file', 'files')} could not be read"
    if away:
        said += "; the library's own records were not read, since its drive is not there"
    return said


def repair(ctx: Context) -> Envelope:
    cfg = load_config(("cli.repair_records",))
    applied = bool(ctx.args.apply)
    places = record_cleanup.census(cfg)
    before = sum(place.records for place in places)
    worked = applied and any(place.targets for place in places)
    if worked:
        record_cleanup.clean(cfg, places)
        places = record_cleanup.census(cfg)
    away = record_cleanup.library_away(cfg)
    after = sum(place.records for place in places)
    rewritten = max(0, before - after) if worked else 0

    findings = [found for one in places if (found := _place(one, applied=applied)) is not None]
    if applied:
        findings.append(
            Finding(
                key="records.rewritten", title="records rewritten", status=Status.OK,
                detail=f"{_number(rewritten, 'record was', 'records were')} rewritten"
                if worked else "nothing was there to rewrite, and no record was changed",
            )
        )
    unopened = sum(place.unopened for place in places)
    if unopened:
        findings.append(
            Finding(
                key="records.unopened", title="files not opened", status=Status.INFO,
                detail=f"{_number(unopened, 'file was', 'files were')} not opened, being no "
                f"text record: music, pictures, copies of a database and the like",
            )
        )
    left_over = away or any(place.unread for place in places)
    findings.append(
        Finding(
            key="records.count", title="what is left" if applied else "the count",
            status=Status.FAIL if left_over else Status.OK
            if not any(place.holding or place.traces for place in places) else Status.INFO,
            detail=_closing(places, away=away),
        )
    )
    findings.append(
        Finding(key="records.backups", title="backups", status=Status.INFO, detail=BACKUPS)
    )
    payload = Report(tuple(findings)).payload()
    payload["summary"] |= {
        "applied": applied,
        "rewritten": rewritten,
        "holding": sum(place.holding for place in places),
        "rewritable": after,
        "left": sum(sum(place.left.values()) for place in places),
        "traces": sum(place.traces for place in places),
        "unread": sum(place.unread for place in places),
        "unopened": unopened,
        "library_read": not away,
        "places": {
            place.key: {
                "holding": place.holding, "rewritable": place.records, "traces": place.traces,
                "left": sum(place.left.values()), "unread": place.unread,
            }
            for place in places if place.holding or place.traces or place.unread
        },
    }
    return ctx.envelope(data=payload, outcome=Outcome.OK if worked or not applied else Outcome.NO_OP)


__all__ = ["BACKUPS", "build", "repair"]
