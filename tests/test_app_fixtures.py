"""The menu bar app's envelope fixtures, written from the real verbs (U965).

The Swift decoders under ``app/`` are tested on a macOS runner against JSON in
``app/Tests/CrateEngineTests/Fixtures``, and this file is what keeps that JSON
true. Each fixture is driven here through the real dispatcher, its envelope
validated, the values that differ per run put in fixed form, and the text
compared with the committed file, so a verb that changes what it emits fails
the battery until the fixture is regenerated and the app workflow reads the
new one, so the engine and the app cannot drift apart silently over these
envelopes. A shape no fixture carries, a pending human action, is not held
here; the card that first reads one adds its fixture.

The status fixtures (U966) are ``crate status`` once per ``attention`` word,
each state built the way ``tests/test_status_glance.py`` builds it (backup
records, runs at a gate, a running job, a night record, the process table),
read at a held clock so every age and wait is the same on every run.

Regenerate an intended change with ``REGEN=1``, the convention
``tests/golden/`` uses, then read the diff before committing it. Never edit a
fixture by hand: the verb is the source of truth.
"""

from __future__ import annotations

import functools
import io
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

import pytest

from cratekit import cli
from cratekit.cli import gates, output, registry, status_glance, sync_night
from cratekit.core import backup_facts, config, jobs, processes, session_ack
from cratekit.core.cause import Cause, Remediation
from cratekit.core.exit_codes import ExitCode, Remedy
from cratekit.core.taxonomy import default_taxonomy
from tests import _mounts, doctor_machines
from tests.test_doctor import document_for, seed_taxonomy
from tests.test_reports_cli import _one_folder_export

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES = REPO_ROOT / "app" / "Tests" / "CrateEngineTests" / "Fixtures"

#: What a fixture holds in place of each value that differs from run to run.
RUN_ID = "run-fixture"
INSTANT = "2026-01-01T00:00:00+00:00"
ROOT = "/fixture"
STATE = "/fixture-state"
#: The account and host a gate's actor names, which the machine running the suite sets.
ACTOR = "fixture@machine"

REGENERATE_HINT = (
    "regenerate it with REGEN=1 .venv/bin/python -m pytest tests/test_app_fixtures.py "
    "tests/test_app_gate_fixtures.py, "
    "read the diff, and let the app workflow read the new fixture on the pull request"
)


@pytest.fixture
def machine(tmp_path, monkeypatch):
    """A set up machine with no database, its taxonomy seeded and its rekordbox pinned,
    so doctor on the green machine passes; every fixture's verb needs only this."""
    library = tmp_path / "library"
    (library / "Music").mkdir(parents=True)
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(library))
    monkeypatch.setenv(config.ENV_CONFIG_DIR, str(tmp_path / "config"))
    # Read by doctor's provider budget line, and exported by the provider gate
    # to a detached child, so a shell that holds it would change doctor.json.
    monkeypatch.delenv("CRATEKIT_PROVIDER_CALLS_PER_HOUR", raising=False)
    made = config.from_dict(document_for(library))
    config.save(made)
    config.reset_cache()
    seed_taxonomy(config.load())
    # A person is present (U49), so the gate is reached however pytest was launched.
    from cratekit.core import session

    monkeypatch.setattr(session, "has_controlling_terminal", lambda: True)
    from cratekit.cli import doctor

    monkeypatch.setattr(doctor, "Probes", lambda: doctor_machines.green())
    return library


def emitted(argv: list[str]) -> dict[str, Any]:
    """What ``crate --output json`` prints for ``argv``, validated as an envelope."""
    out, err = io.StringIO(), io.StringIO()
    code = cli.run(["--output", "json", *argv], stdout=out, stderr=err)
    document = json.loads(out.getvalue())
    assert output.envelope_problems(document) == [], document
    assert document["exit_code"] == code, (code, document)
    return document


@pytest.fixture
def places(tmp_path, _isolate_state_roots) -> dict[Path, str]:
    """The test's temporary roots and the fixed names a fixture gives them."""
    return {tmp_path: ROOT, _isolate_state_roots: STATE}


def fixed(document: dict[str, Any], places: dict[Path, str]) -> dict[str, Any]:
    """The envelope with its run id, its times and its temporary roots in fixed form."""
    run_id = document["run_id"]
    named = {str(path): name for path, name in places.items()}
    named |= {str(path.resolve()): name for path, name in places.items()}
    prefixes = sorted(named, key=len, reverse=True)

    def value(item: Any) -> Any:
        if isinstance(item, dict):
            return {key: value(member) for key, member in item.items()}
        if isinstance(item, list):
            return [value(member) for member in item]
        if isinstance(item, str):
            for prefix in prefixes:
                item = item.replace(prefix, named[prefix])
            return item.replace(run_id, RUN_ID)
        return item

    made = value(document)
    made["started"] = made["ended"] = INSTANT
    return made


def text_of(document: dict[str, Any]) -> str:
    return json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


# The scenarios. Each returns the envelope and asserts the one thing it is
# there to show, so broken setup fails here instead of recording a refusal
# nobody meant as the fixture.


def doctor_on_a_green_machine(library: Path) -> dict[str, Any]:
    document = emitted(["doctor"])
    assert document["outcome"] == "ok", document
    assert document["data"]["checks"], document
    return document


def gate_refusal_with_its_screen(library: Path) -> dict[str, Any]:
    document = emitted(["profile", "set", "slim"])
    assert document["exit_code"] == int(ExitCode.DECISION_REQUIRED), document
    assert document["cause"]["reason"] == "decision-required", document
    assert document["cause"]["detail"]["shown"]["items"], document
    return document


def refusal_with_steps(library: Path) -> dict[str, Any]:
    export = _one_folder_export(library / "no-tree.xml", default_taxonomy().intake.display)
    document = emitted(["audit", "coverage", str(export)])
    assert document["cause"]["reason"] == "governed-tree-absent", document
    assert len(document["cause"]["remediation"]["steps"]) == 2, document
    return document


# The status fixtures, one per attention word (U966).

#: The instant every status fixture is read at.
STATUS_NOW = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
DAY = timedelta(days=1)
LANDING_RUN = "run-fixture-landing"
PROFILE_RUN = "run-fixture-profile"
DAMAGED_RUN = "run-fixture-damaged"
RUNNING_JOB = "job-fixture-running"


def _held_clock(patch: pytest.MonkeyPatch) -> None:
    """``crate status`` reads its clock in two places; both read :data:`STATUS_NOW`."""
    from cratekit.cli import status

    patch.setattr(status, "_run_report", functools.partial(status._run_report, now=STATUS_NOW))
    real = status_glance.glance
    patch.setattr(status_glance, "glance", lambda cfg, **kw: real(cfg, now=STATUS_NOW, **kw))


def _backed_up(files: timedelta | None = DAY, database: timedelta | None = 2 * DAY) -> None:
    """Each portion completed that long before the held clock; None records nothing."""
    cfg = config.load()
    for portion, age in (
        (backup_facts.Portion.FILES, files), (backup_facts.Portion.DATABASE, database),
    ):
        if age is not None:
            backup_facts.record(
                cfg, portion, completed_at=STATUS_NOW - age, destination="/backups/fixture")


def _at_gate(run_id: str, verb: str, gate: str, *, idle: timedelta) -> None:
    state = gates.new_run(registry.entry(verb), run_id=run_id)
    state.open_gate = gate
    state.created = (STATUS_NOW - idle).isoformat()
    path = gates.save(state)
    stamp = (STATUS_NOW - idle).timestamp()
    os.utime(path, (stamp, stamp))


def _night(text: str | None = None, **fields: Any) -> None:
    """The night pass record, ``text`` written as it is when given."""
    record = {
        "schema": sync_night.STATUS_SCHEMA, "night": "2025-12-31",
        "line": "night of 2025-12-31: nothing new to land", "outcome": sync_night.NOTHING,
        **fields,
    }
    path = sync_night.status_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record) if text is None else text, encoding="utf-8")


def _rekordbox_lists(patch: pytest.MonkeyPatch, answer: Any) -> None:
    """The process table doctor and the glance both read, answering ``answer``."""

    def listed():
        if isinstance(answer, BaseException):
            raise answer
        return answer

    patch.setattr(processes, "running_process_names", listed)


def status_of(prepare: Callable[[pytest.MonkeyPatch], None], word: str) -> dict[str, Any]:
    """``crate status`` after ``prepare``, at the held clock, reading ``word``."""
    with pytest.MonkeyPatch.context() as patch:
        _held_clock(patch)
        # The backup record is on the library volume, read only while the
        # root is that volume (U980), as tests/test_status_glance.py stands it in.
        _mounts.recorded_volume(patch, config.load().library.root, doctor_machines.VOLUME)
        prepare(patch)
        document = emitted(["status"])
    assert document["exit_code"] == 0, document
    glance = document["data"]["summary"]["glance"]
    assert glance["attention"] == word, glance
    return document


def status_ok(library: Path) -> dict[str, Any]:
    return status_of(lambda patch: _backed_up(), status_glance.OK)


def status_gate(library: Path) -> dict[str, Any]:
    def prepare(patch: pytest.MonkeyPatch) -> None:
        _backed_up()
        _at_gate(LANDING_RUN, "intake.land", "intake.land.native", idle=timedelta(hours=3))
        past = timedelta(days=config.load().reports.open_gate_stale_days + 10)
        _at_gate(PROFILE_RUN, "profile.set", "profile.set.apply", idle=past)
        _night(
            outcome=sync_night.WAITING_GATE, gate_run=LANDING_RUN, pass_run="pass-fixture",
            staging="/fixture-staging", land_name="pass-fixture",
            line="night of 2025-12-31: the landing waits at its gate",
        )

    document = status_of(prepare, status_glance.GATE)
    old = {item["run_id"]: item["old"] for item in document["data"]["summary"]["glance"]["gates"]}
    assert old == {LANDING_RUN: False, PROFILE_RUN: True}, old
    return document


def status_running(library: Path) -> dict[str, Any]:
    def prepare(patch: pytest.MonkeyPatch) -> None:
        _backed_up()
        cfg = config.load()
        if not jobs.read_jobs(jobs.queue_path(cfg), states=(jobs.JobState.RUNNING,)):
            with jobs.open_store(jobs.queue_path(cfg)) as store:
                jobs.enqueue(store, handler_key="intake.tidal", payload={}, cfg=cfg,
                             job_id=RUNNING_JOB)
                jobs.transition(store, RUNNING_JOB, jobs.JobState.RUNNING)
        _rekordbox_lists(patch, ("launchd", processes.REKORDBOX_PROCESSES[0]))

    return status_of(prepare, status_glance.RUNNING)


def status_backup_due(library: Path) -> dict[str, Any]:
    def prepare(patch: pytest.MonkeyPatch) -> None:
        _backed_up(files=9 * DAY, database=None)
        _night()
        _rekordbox_lists(patch, processes.AbsenceUnconfirmed(
            Cause(reason=processes.UNCONFIRMED, message="pid 7 could not be read",
                  remediation=Remediation(remedy=Remedy.QUIT_REKORDBOX))))

    return status_of(prepare, status_glance.BACKUP_DUE)


def status_fail(library: Path) -> dict[str, Any]:
    def prepare(patch: pytest.MonkeyPatch) -> None:
        _backed_up(database=-2 * DAY)
        _at_gate(LANDING_RUN, "intake.land", "intake.land.native", idle=timedelta(hours=3))
        gates.run_path(DAMAGED_RUN).write_text("{not json", encoding="utf-8")
        _night(text="[]")
        _rekordbox_lists(patch, RuntimeError("the process table could not be read"))

    document = status_of(prepare, status_glance.FAIL)
    glance = document["data"]["summary"]["glance"]
    assert status_glance.is_unreadable(glance["rekordbox"]), glance
    assert status_glance.is_unreadable(glance["night"]), glance
    assert any(status_glance.is_unreadable(item) for item in glance["gates"]), glance
    return document


def status_swipes_waiting(library: Path) -> dict[str, Any]:
    """A phone's answers held by an unattended apply that found rekordbox open (U1009),
    and rekordbox open still, the one blocker read live (U1080)."""
    import dataclasses

    from cratekit.swipe import store as swipe_store
    from tests.test_swipe_status import answer, applied

    def prepare(patch: pytest.MonkeyPatch) -> None:
        _backed_up()
        cfg = config.load()
        if not swipe_store.store_path(cfg).exists():
            with swipe_store.open_store(cfg) as held:
                done = answer(held, "phone-1", "dislike")
                applied(held, done, "run-fixture-apply", at=(STATUS_NOW - DAY).isoformat())
                for _ in range(2):
                    answer(held, "phone-1", "dislike")
                swipe_store.record_run(
                    held, swipe_store.UnattendedRun(outcome="waiting", reason="rekordbox-running"))
        real = status_glance.swipe
        patch.setattr(status_glance, "swipe", lambda cfg, **read: real(dataclasses.replace(
            cfg, swipe=dataclasses.replace(cfg.swipe, auto_apply=True)), **read))
        _rekordbox_lists(patch, ("launchd", processes.REKORDBOX_PROCESSES[0]))

    document = status_of(prepare, status_glance.SWIPES_WAITING)
    swipe = document["data"]["summary"]["glance"]["swipe"]
    assert swipe["waiting"] == {"phone-1": 2} and swipe["last_apply"]["removed"] == 1, swipe
    assert swipe["blockers"] == [{"code": "rekordbox_open", "known": True}], swipe
    return document


# The swipe menu's fixtures (U1011): one paired phone, the service read back,
# and a pairing code, each held to fixed secrets and a fixed clock.

PAIR_CODE = "40217736"
FIXTURE_PHONE = "phone-0123456789ab"


def _held_swipe(patch: pytest.MonkeyPatch) -> None:
    """The swipe verbs' secrets and clock, fixed."""
    import secrets

    from cratekit.swipe import phones, serve_cli

    patch.setattr(serve_cli, "_now", lambda: STATUS_NOW)
    patch.setattr(secrets, "randbelow", lambda bound: int(PAIR_CODE))
    patch.setattr(secrets, "token_hex", lambda size: FIXTURE_PHONE.removeprefix("phone-"))
    patch.setattr(phones.secrets, "token_urlsafe", lambda size: "fixture-token")


def swipe_phones(library: Path) -> dict[str, Any]:
    """One live phone that synced, one revoked, as ``crate swipe phones`` lists them."""
    from cratekit.swipe import phones
    from cratekit.swipe import store as swipe_store

    with pytest.MonkeyPatch.context() as patch:
        _held_swipe(patch)
        cfg = config.load()
        with swipe_store.open_store(cfg) as held:
            if not phones.listed(held):
                code, _expires = phones.new_code(held, STATUS_NOW, cap="mark")
                phones.exchange(held, code, "Fixture phone", STATUS_NOW)
                held.conn.execute(
                    "INSERT INTO dealt (phone, content_id, dealt_at, after_arrival) "
                    "VALUES (?, '1', ?, 0)", (FIXTURE_PHONE, phones.stamp(STATUS_NOW + DAY)))
                held.conn.execute(
                    "INSERT INTO phones (phone, name, token_hash, paired_at, revoked_at, cap) "
                    "VALUES ('phone-revoked', 'Old phone', 'x', ?, ?, 'remove')",
                    (phones.stamp(STATUS_NOW - DAY), phones.stamp(STATUS_NOW)))
                held.conn.commit()
        document = emitted(["swipe", "phones"])
    assert document["outcome"] == "ok", document
    items = document["data"]["items"]
    assert [one["label"] for one in items] == ["Old phone", "Fixture phone"], items
    assert items[1]["last_synced"] == phones.stamp(STATUS_NOW + DAY), items
    return document


def swipe_pair(library: Path) -> dict[str, Any]:
    with pytest.MonkeyPatch.context() as patch:
        _held_swipe(patch)
        document = emitted(["swipe", "pair", "--cap", "mark"])
    assert document["data"]["summary"]["code"] == PAIR_CODE, document
    return document


def swipe_installed(library: Path) -> dict[str, Any]:
    """The login item installed, loaded and answering, with a Tailscale name."""
    from cratekit.cli import schedule, swipe_login

    with pytest.MonkeyPatch.context() as patch:
        agents = library.parent / "agents"
        agents.mkdir(exist_ok=True)
        crate = library.parent / "bin" / "crate"
        crate.parent.mkdir(exist_ok=True)
        crate.write_text("#!/bin/sh\n")
        crate.chmod(0o755)
        (agents / swipe_login.PLIST_NAME).write_bytes(swipe_login.plistlib.dumps(swipe_login.agent(
            crate, swipe_login.DEFAULT_PORT, library.parent / "serve.log", {}), sort_keys=True))
        patch.setattr(schedule, "platform", lambda: schedule.MACOS)
        patch.setattr(schedule, "uid", lambda: 501)
        patch.setattr(schedule, "launch_agents_dir", lambda: agents)
        patch.setattr(schedule, "loaded", lambda label: (schedule.LOADED, None))
        patch.setattr(schedule, "_domain", lambda: "gui/501")
        patch.setattr(swipe_login, "probe", lambda port: True)
        patch.setattr(swipe_login, "tailscale_status", lambda: (
            {"BackendState": "Running", "Self": {"DNSName": "fixture-mac.example.ts.net."}}, ""))
        document = emitted(["swipe", "serve", "--installed"])
    summary = document["data"]["summary"]
    assert summary["login_item"]["answering"] and summary["login_item"]["problems"] == [], summary
    return document


#: The version the schedule fixtures' night crate and the copy in use both report (U1157).
FIXTURE_VERSION = "1.0.0"

#: The clock ``schedule show`` reads the next run at: before a 13:30 firing.
SCHEDULE_NOW = datetime(2026, 1, 1, 9, 0, tzinfo=timezone.utc)


def _schedule_shown(library: Path, *, installed: bool, state: str, edit: Callable[[dict[str, Any]], None]
                    = lambda document: None, retry: bool = False) -> dict[str, Any]:
    """``crate schedule show`` over an agent written as install writes it (U1074).

    With ``retry``, a night refused for no internet has a retry pending and its
    agent installed (U1140), as ``install_retry`` leaves them (U1186).
    """
    from cratekit.cli import night_retry, schedule

    with pytest.MonkeyPatch.context() as patch:
        agents = library.parent / "agents"
        agents.mkdir(exist_ok=True)
        crate = library.parent / "bin" / "crate"
        crate.parent.mkdir(exist_ok=True)
        # The night's crate answers its version as the copy in use, both held
        # fixed so a release never moves the fixture (U1157).
        crate.write_text(f"#!/bin/sh\necho {FIXTURE_VERSION}\n")
        crate.chmod(0o755)
        home = library.parent / "agent-state"
        env = {"PATH": "/usr/bin:/bin"}
        for name in schedule.resolved_names():
            env[name] = str(home / name.lower())
        log = home / config.ENV_STATE_DIR.lower() / config.state_file(schedule.LOG_KEY).relative
        if installed:
            document = schedule.agent(crate, (13, 30), log, env)
            edit(document)
            (agents / schedule.PLIST_NAME).write_bytes(schedule.plistlib.dumps(document, sort_keys=True))
        if retry:
            kept = night_retry.new(
                "2026-01-01", SCHEDULE_NOW - timedelta(hours=6), [SCHEDULE_NOW + timedelta(hours=1)],
                "night of 2026-01-01, run at 03:17: refused, no internet")
            # The window and the hour held to UTC, so a Mac in any zone writes one fixture.
            kept["until"] = (SCHEDULE_NOW + timedelta(hours=4)).isoformat(timespec="minutes")
            patch.setattr(night_retry, "_clock_words", lambda moment: moment.astimezone(timezone.utc).strftime("%H:%M"))
            state_file = home / config.ENV_STATE_DIR.lower() / config.state_file(night_retry.STATE_KEY).relative
            state_file.parent.mkdir(parents=True, exist_ok=True)
            state_file.write_text(json.dumps(kept), encoding="utf-8")
            (agents / schedule.RETRY_PLIST_NAME).write_bytes(
                schedule.plistlib.dumps({"Label": schedule.RETRY_LABEL}, sort_keys=True))
        patch.setattr(schedule, "platform", lambda: schedule.MACOS)
        patch.setattr(schedule, "uid", lambda: 501)
        patch.setattr(schedule, "launch_agents_dir", lambda: agents)
        patch.setattr(schedule, "loaded", lambda label=schedule.LABEL: (state, schedule.Answer(0, "")))
        patch.setattr(schedule, "now", lambda: SCHEDULE_NOW)
        patch.setattr(schedule, "running_version", lambda: FIXTURE_VERSION)
        return emitted(["schedule", "show"])


def schedule_on(library: Path) -> dict[str, Any]:
    document = _schedule_shown(library, installed=True, state="loaded")
    assert document["data"]["summary"]["schedule"]["next"] == "today at 13:30", document
    return document


def schedule_not_loaded(library: Path) -> dict[str, Any]:
    document = _schedule_shown(library, installed=True, state="not loaded")
    assert document["data"]["summary"]["schedule"]["next"] == "not loaded", document
    return document


def schedule_off(library: Path) -> dict[str, Any]:
    document = _schedule_shown(library, installed=False, state="not loaded")
    assert document["data"]["summary"]["schedule"]["next"] == "off", document
    return document


def schedule_retry(library: Path) -> dict[str, Any]:
    """A night refused for no internet with its retry still to come (U1186)."""
    document = _schedule_shown(library, installed=True, state="loaded", retry=True)
    retry = document["data"]["summary"]["schedule"]["retry"]
    assert retry is not None and retry.startswith("pending: retry 1 of "), document
    return document


def schedule_unusable(library: Path) -> dict[str, Any]:
    """An agent changed by hand to run at load, which show refuses with its reading."""
    document = _schedule_shown(library, installed=True, state="loaded",
                               edit=lambda plist: plist.update(RunAtLoad=True))
    assert document["cause"]["reason"] == "schedule-agent-unusable", document
    return document


SCENARIOS: dict[str, Callable[[Path], dict[str, Any]]] = {
    "doctor": doctor_on_a_green_machine,
    "gate_refusal": gate_refusal_with_its_screen,
    "refusal_with_steps": refusal_with_steps,
    "status_ok": status_ok,
    "status_gate": status_gate,
    "status_running": status_running,
    "status_backup_due": status_backup_due,
    "status_swipes_waiting": status_swipes_waiting,
    "status_fail": status_fail,
    "swipe_phones": swipe_phones,
    "swipe_pair": swipe_pair,
    "swipe_installed": swipe_installed,
    "schedule_on": schedule_on,
    "schedule_not_loaded": schedule_not_loaded,
    "schedule_off": schedule_off,
    "schedule_unusable": schedule_unusable,
    "schedule_retry": schedule_retry,
}


# ---------------------------------------------------------------------------
# The sync pass (U967): ``crate --output json --progress json sync land`` over
# the sync land suite's fakes, each on a machine of its own, since a pass
# leaves jobs and records the next would read. The progress stream is kept as
# a JSON array, one element per line the verb wrote on standard error.
# ---------------------------------------------------------------------------

SYNC_FLAGGED = ["--output", "json", "--progress", "json", "sync", "land"]
#: The stream the app follows to the landing gate, then the envelope it ends on.
SYNC_STREAM = "sync_land_progress"
#: The fixed form of each other run or job id, numbered in the order first seen.
OTHER_ID = "id-fixture-{}"
#: A run id or a job id as :func:`cratekit.core.snapshot.new_run_id` mints it.
MINTED_ID = r"\d{4}-\d{2}-\d{2}T\d{2}:?\d{2}:?\d{2}Z-[0-9a-f]{16}"


@pytest.fixture
def sync_machine(tmp_path, monkeypatch, places):
    """The slim profile and the tail standing in, as the sync land suite builds them.

    The job watcher's own thread is stilled, so a job writes only the event
    after its drive, and the recorded stream is the same on every run.
    """
    from cratekit.cli import progress
    from cratekit.cli import tail as tail_chain
    from tests.test_sync_land import Tail, _machine

    monkeypatch.setattr(progress._Watch, "_loop", lambda self: None)
    cfg, script = _machine(tmp_path, monkeypatch, "slim")
    stand_in = Tail()
    monkeypatch.setattr(tail_chain, "dispatch", stand_in)
    return (cfg, script), stand_in


def sync_pass() -> tuple[list[Any], dict[str, Any]]:
    """The lines on standard error and the envelope one ``sync land`` writes.

    Each line through ``end`` is an event, validated; what follows ``end`` is
    the dispatcher's own closing line, kept as the text it is, since the app
    reads the stream as written.
    """
    out, err = io.StringIO(), io.StringIO()
    code = cli.run(SYNC_FLAGGED, stdout=out, stderr=err)
    document = json.loads(out.getvalue())
    assert output.envelope_problems(document) == [], document
    assert document["exit_code"] == code, (code, document)
    lines: list[Any] = []
    ended = False
    for line in err.getvalue().splitlines():
        if ended:
            lines.append(line)
            continue
        event = json.loads(line)
        assert output.progress_problems(event) == [], event
        lines.append(event)
        ended = event["kind"] == "end"
    assert ended and lines[-1] != lines[0], lines
    (end,) = [item for item in lines if isinstance(item, dict) and item["kind"] == "end"]
    assert end["exit_code"] == code, lines
    return lines, document


def sync_fixed(
    item: Any, run_id: str, places: dict[Path, str]
) -> Any:
    """``item`` in :func:`fixed`'s form, every event's instant and other minted id too."""
    import re

    wrapped = {"run_id": run_id, "item": item}
    text = json.dumps(fixed(wrapped, places)["item"])
    text = re.sub(r'"at": "[^"]*"', f'"at": "{INSTANT}"', text)
    seen: dict[str, str] = {}
    for found in re.findall(MINTED_ID, text):
        seen.setdefault(found, OTHER_ID.format(len(seen) + 1))
    for real, name in seen.items():
        text = text.replace(real, name)
    made = json.loads(text)
    if isinstance(made, dict) and "envelope" in made:
        made["started"] = made["ended"] = INSTANT
        # U1127: each step's own instants and seconds, the pass's wherever it rides.
        detail = (made.get("cause") or {}).get("detail") or {}
        summary = (detail.get("sync_land") or made.get("data") or {}).get("summary") or {}
        for timing in summary.get("timings") or ():
            timing["started"] = timing["ended"] = INSTANT
            timing["seconds"] = 0.0
    return made


def sync_to_the_gate(machine, patch, tail) -> None:
    from tests.test_sync_land import _ready

    _ready(machine, patch, "101", "102")


def sync_to_the_acknowledgment(machine, patch, tail) -> None:
    from tests.test_sync_land import _backup_missing, _ready

    _ready(machine, patch, "101")
    tail.landing = _backup_missing


def sync_with_nothing_to_land(machine, patch, tail) -> None:
    from tests.intake.test_workers import owned
    from tests.test_sync_land import _ready

    cfg, _script = _ready(machine, patch, "101")
    owned(cfg.library.root, "Artist 101 - Title 101.flac")


def sync_with_open_passes(machine, patch, tail) -> None:
    from tests.test_sync_all import bind_playlists
    from tests.test_sync_land import _enqueue

    cfg, _script = machine
    for run_id in ("run-fixture-one", "run-fixture-two"):
        _enqueue(cfg, "intake.playlist", {"source": f"pl-{run_id}", "run_id": run_id}, "101")
    bind_playlists(patch)


def sync_refused_with_rekordbox_open(machine, patch, tail) -> None:
    from cratekit.core import rb_writer
    from tests.test_sync_land import _ready

    _ready(machine, patch, "101")
    patch.setattr(rb_writer, "rekordbox_running", lambda: True)


#: Each ending the app reads, and the ``stopped_at`` its envelope carries.
SYNC_ENDINGS: dict[str, tuple[Callable[..., None], str | None]] = {
    "sync_land_gate": (sync_to_the_gate, "intake.land.native"),
    "sync_land_acknowledgment": (sync_to_the_acknowledgment, "backup-acknowledgment-missing"),
    "sync_land_nothing": (sync_with_nothing_to_land, "missing"),
    "sync_land_open_passes": (sync_with_open_passes, "sync"),
    # Refused before its first step, which it names as any stop does (U1226).
    "sync_land_refused": (sync_refused_with_rekordbox_open, "preflight"),
}


def sync_stopped_at(document: dict[str, Any]) -> str | None:
    """The summary's ``stopped_at``, or None when the envelope carries no summary."""
    detail = (document.get("cause") or {}).get("detail") or {}
    data = detail.get("sync_land") or document.get("data") or {}
    return (data.get("summary") or {}).get("stopped_at")


@pytest.mark.parametrize("name", sorted(SYNC_ENDINGS))
def test_each_sync_ending_is_what_the_pass_emits(name, sync_machine, monkeypatch, places):
    machine, tail = sync_machine
    prepare, stopped_at = SYNC_ENDINGS[name]
    prepare(machine, monkeypatch, tail)
    events, document = sync_pass()
    assert sync_stopped_at(document) == stopped_at, document
    texts = {name: text_of(sync_fixed(document, document["run_id"], places))}
    if name == "sync_land_gate":
        kept = [event for event in events if isinstance(event, dict)]
        steps = [event["index"] for event in kept if event["kind"] == "step"]
        assert steps == sorted(steps) and len(steps) > 3, events
        assert any(event["kind"] == "job" for event in kept), events
        # Each line as the app reads it: an event as one compact line of JSON.
        stream = [
            item if isinstance(item, str) else json.dumps(item, sort_keys=True)
            for item in sync_fixed(events, document["run_id"], places)
        ]
        texts[SYNC_STREAM] = json.dumps(stream, indent=2) + "\n"
    for fixture, text in texts.items():
        assert RUN_ID in text and "id-fixture" not in fixture
        for path in places:
            assert str(path) not in text, path
        if os.environ.get("REGEN") == "1":
            (FIXTURES / f"{fixture}.json").write_text(text, encoding="utf-8")
        check(fixture, text, FIXTURES)


# ---------------------------------------------------------------------------
# The gate view (U968): ``crate run show`` on a gate of another verb, a cut
# screen and a missing one, ``run decide --actor app`` refused because the
# offer moved or the continued verb found it stale, and ``session ack --as
# app`` minted and refused too old. The
# landing at each verdict is ``tests/test_app_gate_fixtures.py``'s, since the
# native landing's fixtures share this file's names.
# ---------------------------------------------------------------------------

#: A digest as a plan or a file is bound by: a plan's sixteen hex digits, a
#: file's sixty four, either under ``sha256:``, put in fixed form in order.
DIGEST = r"(?<![0-9a-f])(?:sha256:)?(?:[0-9a-f]{64}|[0-9a-f]{16})(?![0-9a-f])"
DIGEST_FIXTURE = "digest-fixture-{}"
#: The row a landing's playlist would be given, which rekordbox's ids make random.
PLAYLIST_ROW = r"\(row [0-9]+\)"
#: An instant as a verb writes one off the real clock: a record's, a screen's, an ack's.
INSTANT_TEXT = r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:\+00:00|Z)"
TO_SLIM = ["profile", "set", "slim"]


def gate_fixed(document: dict[str, Any], places: dict[Path, str]) -> dict[str, Any]:
    """``document`` in :func:`sync_fixed`'s form, its digests and every instant too.

    An age is kept to the whole day, since the ages read the real clock.
    """
    import re

    text = json.dumps(sync_fixed(document, document["run_id"], places))
    seen: dict[str, str] = {}
    for found in re.findall(DIGEST, text):
        seen.setdefault(found, DIGEST_FIXTURE.format(len(seen) + 1))
    for real, name in seen.items():
        text = text.replace(real, name)
    text = re.sub(INSTANT_TEXT, INSTANT, text)
    # An actor derived from the machine names its account and host.
    text = text.replace(json.dumps(session_ack.derive_actor()), json.dumps(ACTOR))
    # A staged file's size is the platform encoder's, so a Mac and a Linux run differ.
    text = re.sub(r'(FileSize(?:\\?": | = ))[0-9]+', r"\g<1>1000", text)
    # A playlist the plan would mint takes a random row id.
    text = re.sub(PLAYLIST_ROW, "(row 1)", text)
    text = re.sub(
        r'"age_seconds": ([0-9.]+)',
        lambda match: f'"age_seconds": {round(float(match.group(1)) / 86400) * 86400}', text)
    return json.loads(text)


def _profile_at_its_gate() -> str:
    """``profile set slim`` left at its gate, its run id."""
    document = emitted(TO_SLIM)
    assert document["cause"]["reason"] == "decision-required", document
    return document["run_id"]


def _shown(run_id: str) -> dict[str, Any]:
    document = emitted(["run", "show", run_id])
    assert document["data"]["summary"]["gate"] is not None, document
    return document


def run_show_other_verb(library: Path) -> dict[str, Any]:
    document = _shown(_profile_at_its_gate())
    gate = document["data"]["summary"]["gate"]
    assert (gate["name"], gate["explicit"], gate["writes_database"]) == (
        "profile.set.apply", False, False), gate
    return document


def run_show_missing(library: Path) -> dict[str, Any]:
    """A run kept before screens were, so ``run show`` names the command that shows it."""
    run_id = _profile_at_its_gate()
    record = json.loads(gates.run_path(run_id).read_text())
    del record["screens"]
    gates.run_path(run_id).write_text(json.dumps(record))
    document = _shown(run_id)
    assert document["data"]["summary"]["gate"]["screen_missing"], document
    return document


def run_show_cut(library: Path) -> dict[str, Any]:
    """A database writer's run left at its gate over a plan past the screen's limit."""
    from tests.test_run_show_gate import _saved_cut_run

    run_id, _owner = _saved_cut_run()
    document = _shown(run_id)
    gate = document["data"]["summary"]["gate"]
    assert gate["cut"] and gate["writes_database"] is True, gate
    return document


def decide_moved(library: Path) -> dict[str, Any]:
    """The app's answer over a digest the run no longer offers: refused, nothing recorded."""
    run_id = _profile_at_its_gate()
    document = emitted([
        "--progress", "json", "run", "decide", run_id, "profile.set.apply", "apply",
        "--actor", "app", "--expect-digest", "sha256:" + "0" * 64, "--continue",
    ])
    assert document["cause"]["reason"] == "decision-digest-mismatch", document
    assert not gates.load(run_id).decisions, "the refused answer was recorded"
    return document


def decide_stale(library: Path) -> dict[str, Any]:
    """The app's answer over the digest shown, recorded, then the continued verb finds the plan moved."""
    from tests.test_app_answers_a_gate import _switch_off_by_hand

    before = config.load().to_toml_dict()
    run_id = _profile_at_its_gate()
    shown = _shown(run_id)["data"]["summary"]["gate"]["digest"]
    _switch_off_by_hand("analysis")
    document = emitted([
        "--progress", "json", "run", "decide", run_id, "profile.set.apply", "apply",
        "--actor", "app", "--expect-digest", shown, "--continue",
    ])
    # The machine as it was, so a second run moves the plan the same way.
    config.save(config.from_dict(before))
    config.reset_cache()
    assert document["cause"]["reason"] == "decision-stale", document
    return document


def _ack(ages: timedelta) -> dict[str, Any]:
    """``session ack --as app`` with both backups that old, on the library's volume."""
    with pytest.MonkeyPatch.context() as patch:
        _mounts.recorded_volume(patch, config.load().library.root, doctor_machines.VOLUME)
        cfg = config.load()
        from cratekit.core import session

        # Each mint is a first one, never one that finds the last still valid.
        session.ack_path(cfg).unlink(missing_ok=True)
        now = datetime.now(timezone.utc)
        for portion in (backup_facts.Portion.FILES, backup_facts.Portion.DATABASE):
            backup_facts.record(
                cfg, portion, completed_at=now - ages, destination="/backups/fixture")
        return emitted(["session", "ack", "--as", "app"])


def ack_minted(library: Path) -> dict[str, Any]:
    document = _ack(DAY)
    summary = document["data"]["summary"]
    assert (summary["recorded"], summary["decided_by"]) == (True, "app"), document
    return document


def ack_too_old(library: Path) -> dict[str, Any]:
    document = _ack(9 * DAY)
    assert document["cause"]["reason"] == "backup-acknowledgment-backup-too-old", document
    assert document["cause"]["remediation"]["remedy"] == "run-backup", document
    return document


GATE_SCENARIOS: dict[str, Callable[[Path], dict[str, Any]]] = {
    "run_show_other_verb": run_show_other_verb,
    "run_show_missing": run_show_missing,
    "run_show_cut": run_show_cut,
    "decide_moved": decide_moved,
    "decide_stale": decide_stale,
    "ack_minted": ack_minted,
    "ack_too_old": ack_too_old,
}


@pytest.mark.parametrize("name", sorted(GATE_SCENARIOS))
def test_each_gate_fixture_is_what_its_verb_emits(name, machine, places):
    text = text_of(gate_fixed(GATE_SCENARIOS[name](machine), places))
    if os.environ.get("REGEN") == "1":
        (FIXTURES / f"{name}.json").write_text(text, encoding="utf-8")
    check(name, text, FIXTURES)


@pytest.mark.parametrize("name", sorted(GATE_SCENARIOS))
def test_a_gate_fixture_holds_no_value_that_differs_per_run(name, machine, places):
    """Two runs give one text, naming no temporary root, so the fixed form is whole."""
    first = text_of(gate_fixed(GATE_SCENARIOS[name](machine), places))
    second = text_of(gate_fixed(GATE_SCENARIOS[name](machine), places))
    assert first == second
    for path in places:
        assert str(path) not in first and str(path.resolve()) not in first, path


def check(name: str, text: str, directory: Path) -> None:
    """Fail unless the fixture ``name`` in ``directory`` holds exactly ``text``."""
    path = directory / f"{name}.json"
    assert path.is_file(), f"{path.name} is missing; {REGENERATE_HINT}"
    committed = path.read_text(encoding="utf-8")
    assert committed == text, (
        f"{path.name} no longer matches what its verb emits; {REGENERATE_HINT}"
    )


@pytest.mark.parametrize("name", sorted(SCENARIOS))
def test_each_fixture_is_what_its_verb_emits(name, machine, places):
    text = text_of(fixed(SCENARIOS[name](machine), places))
    if os.environ.get("REGEN") == "1":
        FIXTURES.mkdir(parents=True, exist_ok=True)
        (FIXTURES / f"{name}.json").write_text(text, encoding="utf-8")
    check(name, text, FIXTURES)


def test_the_fixtures_are_the_scenarios_and_nothing_else():
    """A fixture no scenario writes is never checked, so it may not be there.

    A hidden file, the .DS_Store Finder leaves, is no fixture and is passed over.
    """
    listed = [path for path in FIXTURES.iterdir() if not path.name.startswith(".")]
    from tests.test_app_backup_fixtures import BACKUPS
    from tests.test_app_gate_fixtures import LANDINGS
    from tests.test_app_pair_fixtures import PAIR_FIXTURES
    from tests.test_app_pair_kept_fixtures import KEPT_FIXTURES
    from tests.test_app_unland_fixtures import UNLAND_FIXTURES

    written = [
        *SCENARIOS, *SYNC_ENDINGS, SYNC_STREAM, *GATE_SCENARIOS, *LANDINGS, *BACKUPS,
        *PAIR_FIXTURES, *KEPT_FIXTURES, *UNLAND_FIXTURES,
    ]
    assert sorted(path.stem for path in listed) == sorted(written), listed
    assert all(path.suffix == ".json" for path in listed), listed


def test_there_is_a_status_fixture_for_every_attention_word():
    """A word the glance gains needs its fixture, so the app is tested on it (U966)."""
    words = {
        name.removeprefix("status_").replace("_", "-")
        for name in SCENARIOS if name.startswith("status_")
    }
    assert words == set(status_glance.ATTENTION)


def test_a_fixture_edited_away_from_its_verb_fails(machine, places, tmp_path):
    """The comparison is what fails the battery, so it must see a one value edit."""
    text = text_of(fixed(SCENARIOS["gate_refusal"](machine), places))
    edited = tmp_path / "edited"
    edited.mkdir()
    (edited / "gate_refusal.json").write_text(
        text.replace('"decision-required"', '"decision-stale"', 1), encoding="utf-8")
    with pytest.raises(AssertionError, match="no longer matches"):
        check("gate_refusal", text, edited)
    with pytest.raises(AssertionError, match="is missing"):
        check("doctor", text, edited)


@pytest.mark.parametrize("name", sorted(SCENARIOS))
def test_a_fixture_holds_no_value_that_differs_per_run(name, machine, places):
    """Two runs give one text, and it names no run and no temporary root."""
    first = fixed(SCENARIOS[name](machine), places)
    second = fixed(SCENARIOS[name](machine), places)
    assert first["run_id"] == RUN_ID, first
    assert text_of(first) == text_of(second)
    text = text_of(first)
    for path in places:
        for real in (str(path), str(path.resolve())):
            assert real not in text, real
    assert (first["started"], first["ended"]) == (INSTANT, INSTANT)
