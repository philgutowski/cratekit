"""Back up now's fixtures, ``crate backup run`` as the menu bar app runs it (U1081).

The app runs the backup a person types: ``backup run`` with no flag, which
queues the job, then the command that queue names, ``backup run --job <id>``.
Each fixture is that real verb over the backup suite's stand ins (an rclone
that answers, a process table that names nothing or names rekordbox, a library
root removed), put in fixed form and compared with the committed file as
``tests/test_app_fixtures.py`` compares the rest. Regenerate with ``REGEN=1``
and read the diff. Also here: the app's refusal words held to the verb's own
reasons, and the app's calls held to the verb's own drive line.
"""

from __future__ import annotations

import io
import json
import os
import re
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable

import pytest

from cratekit import cli
from cratekit.backup import cli as backup_cli
from cratekit.cli import jobs as cli_jobs
from cratekit.cli import output
from cratekit.core import cause, jobs
from cratekit.modules.tools import backup
from tests.test_app_fixtures import (
    FIXTURES,
    INSTANT,
    MINTED_ID,
    OTHER_ID,
    check,
    emitted,
    fixed,
    text_of,
)
from tests.test_app_fixtures import places as places  # noqa: PLC0414
from tests.test_backup_cli import _nothing_is_running as _nothing_is_running  # noqa: PLC0414
from tests.test_backup_cli import cfg as cfg  # noqa: PLC0414
from tests.test_backup_cli import rclone as rclone  # noqa: PLC0414

SWIFT = Path(__file__).resolve().parents[1] / "app" / "Sources" / "CrateEngine" / "BackupRun.swift"

#: The refusals a person settles at the Mac that the brief names: rekordbox
#: running, the library drive not connected, the destination not reachable.
SETTLED_AT_THE_MAC = {
    str(backup.Refusal.REKORDBOX_RUNNING),
    str(backup.Refusal.LIBRARY_ROOT_ABSENT),
    str(backup.Refusal.DESTINATION_UNREADABLE),
}


def _queued() -> dict[str, Any]:
    document = emitted(["backup", "run"])
    assert document["exit_code"] == 0 and document["data"]["state"] == "queued", document
    return document


def _driven(job_id: str) -> dict[str, Any]:
    """The drive's envelope, validated as ``emitted`` validates one, except
    ``ages``, the one field this verb already shipped beside its schema (see
    tests/test_backup_cli.py), which the app reads."""
    out, err = io.StringIO(), io.StringIO()
    code = cli.run(["--output", "json", "backup", "run", "--job", job_id], stdout=out, stderr=err)
    document = json.loads(out.getvalue())
    assert output.envelope_problems(document) in ([], ["undeclared field 'ages'"]), document
    assert document["exit_code"] == code, (code, document)
    return document


def backup_queued(cfg, patch) -> dict[str, Any]:
    return _queued()


def backup_done(cfg, patch) -> dict[str, Any]:
    document = _driven(_queued()["data"]["job_id"])
    assert document["data"]["state"] == "succeeded", document
    assert {age["state"] for age in document["data"]["ages"]} == {"known"}, document
    return document


def backup_refused_rekordbox(cfg, patch) -> dict[str, Any]:
    job_id = _queued()["data"]["job_id"]
    patch.setattr("cratekit.core.processes.running_process_names", lambda: ("rekordbox",))
    document = _driven(job_id)
    assert document["exit_code"] != 0, document
    assert document["cause"]["inner"]["reason"] == str(backup.Refusal.REKORDBOX_RUNNING), document
    return document


def backup_refused_drive(cfg, patch) -> dict[str, Any]:
    job_id = _queued()["data"]["job_id"]
    shutil.rmtree(cfg.library.root)
    document = _driven(job_id)
    assert document["exit_code"] != 0, document
    assert str(backup.Refusal.LIBRARY_ROOT_ABSENT) in document["cause"]["detail"]["permanent_reasons"]
    return document


def backup_no_room(cfg, patch) -> dict[str, Any]:
    """A destination with no room for the database, in rclone 1.60.1's own words over a full disk."""
    said = "Failed to copy: preallocate: file too big for remaining disk space"
    real = backup.subprocess_runner

    def full(command: backup.Command) -> backup.CommandResult:
        if command.label == backup.SNAPSHOT_DATABASE:
            return backup.CommandResult(returncode=1, stderr=said)
        return real(command)

    patch.setattr(backup, "subprocess_runner", full)
    document = _driven(_queued()["data"]["job_id"])
    inner = document["cause"]["inner"]
    assert inner["reason"] == "backup-transfer-failed" and said in inner["message"], document
    assert inner["detail"]["portions"] == ["database"], document
    return document


def backup_twin_emptied(cfg, patch) -> dict[str, Any]:
    """A person's ``backup run --library-emptied`` left queued, then the app's ask."""
    held = emitted(["backup", "run", backup.EMPTIED_FLAG])
    document = emitted(["backup", "run"])
    assert document["data"]["job_id"] == held["data"]["job_id"], document
    return document


BACKUPS: dict[str, Callable[[Any, pytest.MonkeyPatch], dict[str, Any]]] = {
    "backup_queued": backup_queued,
    "backup_done": backup_done,
    "backup_refused_rekordbox": backup_refused_rekordbox,
    "backup_refused_drive": backup_refused_drive,
    "backup_no_room": backup_no_room,
    "backup_twin_emptied": backup_twin_emptied,
}

#: Every value of a run that is its clock's: an instant, a dated stamp, a date.
_INSTANT = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?\+00:00")
_STAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{6}Z")
#: A calendar date anywhere in a string, a bare value or inside a sentence
#: (U1086), read after the instants and stamps are held, whose own dates the
#: boundaries leave alone.
_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
HELD_DATE = "2026-01-08"
_TOOK = re.compile(r"took \d+ seconds")


def backup_fixed(document: dict[str, Any], places: dict[Path, str]) -> dict[str, Any]:
    """The envelope in :func:`fixed`'s form, its job ids, instants, stamps,
    dates and durations held too, so two runs give one text."""
    made = fixed(document, places)
    seen: dict[str, str] = {}

    def value(item: Any, key: str | None = None) -> Any:
        if isinstance(item, dict):
            return {name: value(member, name) for name, member in item.items()}
        if isinstance(item, list):
            return [value(member, key) for member in item]
        if isinstance(item, float) and key is not None and key.endswith("seconds"):
            # An age a minute old, so the app reads it fresh; a duration nothing.
            return 60.0 if key == "age_seconds" else 0.0
        if isinstance(item, str):
            for found in re.findall(MINTED_ID, item):
                seen.setdefault(found, OTHER_ID.format(len(seen) + 1))
                item = item.replace(found, seen[found])
            item = _INSTANT.sub(INSTANT, item)
            item = _STAMP.sub("2026-01-01T000000Z", item)
            item = _TOOK.sub("took 0 seconds", item)
            item = _DATE.sub(HELD_DATE, item)
        return item

    return value(made)


@pytest.mark.parametrize("name", sorted(BACKUPS))
def test_each_backup_fixture_is_what_the_verb_emits(name, cfg, rclone, places, monkeypatch, tmp_path):
    """Each run is on a fresh machine, so matching the committed text is what
    shows no value differs per run; no temporary root may reach it."""
    text = text_of(backup_fixed(BACKUPS[name](cfg, monkeypatch), places))
    for real in (str(tmp_path), str(tmp_path.resolve())):
        assert real not in text, real
    if os.environ.get("REGEN") == "1":
        (FIXTURES / f"{name}.json").write_text(text, encoding="utf-8")
    check(name, text, FIXTURES)


def _pin_the_clock(patch: pytest.MonkeyPatch, moment: datetime) -> None:
    """The two clocks the backup's dates come from, the verb's and its facts', read as ``moment``."""

    class Pinned(datetime):
        @classmethod
        def now(cls, tz=None):  # type: ignore[override]
            return moment if tz is None else moment.astimezone(tz)

    for module in ("cratekit.modules.tools.backup", "cratekit.core.backup_facts"):
        patch.setattr(f"{module}.datetime", Pinned)


@pytest.mark.parametrize("day", ["2026-03-02", "2026-03-09"])
def test_backup_done_reads_the_same_on_any_day(day, cfg, rclone, places, monkeypatch, tmp_path):
    """Two days a week apart give the committed text (U1086): the next full
    check's date, in its own field and in the warning's sentence, is held."""
    moment = datetime.fromisoformat(f"{day}T12:00:00+00:00")
    _pin_the_clock(monkeypatch, moment)
    document = backup_done(cfg, monkeypatch)
    due = {row["portion"]: row.get("full_check_due") for row in document["data"]["ages"]}
    assert due["files"] == (moment + timedelta(days=7)).date().isoformat(), due  # the pin reached the verb
    assert any(due["files"] in w["message"] for w in document["warnings"]), document["warnings"]
    check("backup_done", text_of(backup_fixed(document, places)), FIXTURES)


def test_a_date_is_held_in_a_sentence_and_bare_but_not_inside_an_instant_or_stamp(places):
    document = {
        "run_id": "run-under-test",
        "started": "",
        "ended": "",
        "bare": "2031-07-04",
        "said": "The next full check is due 2031-07-04; to run one now",
        "instant": "2031-07-04T05:06:07+00:00",
        "stamp": "remote:database-snapshots/2031-07-04T050607Z/db/",
    }
    held = backup_fixed(document, places)
    assert held["bare"] == HELD_DATE
    assert held["said"] == f"The next full check is due {HELD_DATE}; to run one now"
    assert held["instant"] == INSTANT
    assert held["stamp"] == "remote:database-snapshots/2026-01-01T000000Z/db/"


def test_the_apps_drive_call_is_the_one_the_queue_names(cfg):
    """The app drives a queued job with exactly what the verb prints a person."""
    job_id = _queued()["data"]["job_id"]
    with jobs.open_store() as store:
        job = jobs.get(store, job_id)
    assert cli_jobs.argv_for(job) == ["backup", "run", "--job", job_id]
    source = SWIFT.read_text(encoding="utf-8")
    assert 'VerbCall(["backup", "run"], timeout: .infinity)' in source
    assert 'VerbCall(["backup", "run", "--job", job], timeout: .infinity)' in source


def test_the_app_never_builds_a_rehearsal_check_full_emptied_or_restore_call():
    source = SWIFT.read_text(encoding="utf-8")
    for word in ("--dry-run", "--check", "--full", backup.EMPTIED_FLAG, '"restore"'):
        assert word not in source, word


def test_the_apps_backup_words_are_reasons_the_verb_refuses_with():
    """Each refusal the app words is one the verb can give, and the ones a
    person settles at the Mac each have words (U1081), as SwipeReviewCall's are held."""
    source = SWIFT.read_text(encoding="utf-8")
    block = source.split("public static let said", 1)[1].split("]\n", 1)[0]
    said = set(re.findall(r'^\s*"([a-z-]+)": "', block, flags=re.MULTILINE))
    assert said <= {str(refusal) for refusal in backup.REFUSALS}, said
    assert SETTLED_AT_THE_MAC <= said, said
    order = source.split("public static let precedence", 1)[1].split("]\n", 1)[0]
    assert set(re.findall(r'"([a-z-]+)"', order)) == said, "every worded reason has its place in the order"


def test_the_refusals_the_app_tries_again_or_leaves_are_reasons_the_verb_gives():
    """A reason renamed in the engine would be retried for ever, or never (U1243)."""
    source = SWIFT.read_text(encoding="utf-8")
    named = {
        name: set(re.findall(r'"([a-z-]+)"', source.split(f"public static let {name}: Set<String>", 1)[1].split("]", 1)[0]))
        for name in ("driveAway", "settled")
    }
    assert named["driveAway"] and named["settled"], named
    assert 'cancelled = "cancelled"' in source
    others = {"backup-facts-unreadable", "cancelled"}
    assert 'reason == "backup-transfer-failed"' in source and "backup-transfer-failed" in cause.REASONS
    assert others <= set(cause.REASONS)
    assert named["driveAway"] | named["settled"] <= {str(refusal) for refusal in backup.REFUSALS} | others, named
    assert not named["driveAway"] & named["settled"], named


@pytest.mark.parametrize("flag", [None, "--check", "--full", backup.EMPTIED_FLAG])
def test_every_job_already_open_is_reported_with_the_warning_the_app_leaves_alone(flag, cfg):
    """A job already open may carry ``--check`` or the emptied override, which
    its envelope does not say, so the app drives none: each is reported with
    the warning the app reads (U1081, review round one)."""
    source = SWIFT.read_text(encoding="utf-8")
    assert f'alreadyQueued = "{backup_cli.ALREADY_QUEUED}"' in source
    held = emitted(["backup", "run", *([flag] if flag else [])])
    reported = emitted(["backup", "run"])
    assert reported["data"]["job_id"] == held["data"]["job_id"], reported
    assert [w["code"] for w in reported["warnings"]].count(backup_cli.ALREADY_QUEUED) == 1, reported
