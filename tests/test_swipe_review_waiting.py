"""U1078: ``crate swipe serve --review-waiting``, the menu bar app's Review swipes button.

The person's ``swipe apply``, every kind of answer, brought to its gate as a
phone's Approve and the app's own apply bring it: the backup acknowledgment
minted as ``app`` by the ages rule, the plan read on a copy and rehearsed on a
scratch copy, and then nothing more. The run waits at ``swipe.apply.confirm``
and its id is handed back for the gate window to open; only an answer there,
as ``app`` bound to the digest shown, applies anything. Every refusal on the
way is said and opens no run at the gate. Driven on U990's disposable
database, never the live library. D1 applies.
"""

from __future__ import annotations

import re
from datetime import timedelta
from pathlib import Path

import pytest

from cratekit.cli import gates
from cratekit.core import rb_writer, session
from cratekit.core.exit_codes import ExitCode
from cratekit.swipe import answers, auto_apply, genres, store
from tests.cli_drive import drive
from tests.test_genre_favorites import AFRO
from tests.test_session_ack_by_session import _backed_up
from tests.test_swipe_apply import _database, _file, _record, _rows, _states
from tests.test_swipe_apply import on as on  # noqa: PLC0414
from tests.test_swipe_apply_genres import TECH, _genre, _prepare  # noqa: PLC0414
from tests.test_swipe_apply_genres import _record as _record_genres
from tests.test_swipe_apply_genres import silence as silence
from tests.test_swipe_approve import fresh as fresh  # noqa: PLC0414
from tests.test_swipe_auto_apply import FIVE_DAYS, FOUR_DAYS, _last, _ready
from tests.test_swipe_plan import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_swipe_plan import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_swipe_plan import cfg as cfg  # noqa: PLC0414
from tests.test_swipe_plan import db as db  # noqa: PLC0414
from tests.test_swipe_plan import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_swipe_plan import library as library  # noqa: PLC0414
from tests.test_swipe_plan import offline as offline  # noqa: PLC0414
from tests.test_swipe_plan import titled as titled  # noqa: PLC0414
from tests.test_swipe_plan import tree as tree  # noqa: PLC0414

VERB = ["swipe", "serve", "--review-waiting"]

#: The app's reading of what this verb prints.
SWIFT = Path(__file__).resolve().parents[1] / "app" / "Sources" / "CrateEngine" / "SwipeReview.swift"


def _reviewed() -> dict:
    code, out = drive(VERB)
    assert code == int(ExitCode.OK), out
    return out["data"]["summary"]


def _untouched(cfg, before: bytes) -> None:
    assert _database(cfg) == before
    assert _file(cfg, "1").exists()
    assert {state for state, _ in _states(cfg).values()} == {str(answers.State.WAITING)}


def test_it_stops_at_the_gate_with_the_run_and_writes_nothing(tree, db, fresh, tmp_path, offline):
    cfg = fresh
    _ready(tree, db, cfg)
    _record(tmp_path, cfg, ("1", "dislike"))
    before = _database(cfg)
    summary = _reviewed()
    assert (summary["outcome"], summary["gate"]) == (auto_apply.AT_GATE, auto_apply.GATE), summary
    run = gates.load(summary["run_id"])
    assert auto_apply.GATE in run.offers and auto_apply.GATE not in run.decisions
    _untouched(cfg, before)
    # Minted as the app by the ages rule; a person's review keeps no unattended run.
    kept = session.read_acknowledgment(cfg)
    assert (kept.rule, kept.decided_by) == (session.RULE_SESSION_AGES, session.APP_ACTOR)
    assert _last(cfg) is None


def test_the_gate_answered_as_the_app_over_the_shown_digest_applies(tree, db, fresh, tmp_path, offline):
    cfg = fresh
    _ready(tree, db, cfg)
    _record(tmp_path, cfg, ("1", "dislike"))
    run_id = _reviewed()["run_id"]
    digest = gates.load(run_id).offers[auto_apply.GATE]
    code, out = drive([
        "run", "decide", run_id, auto_apply.GATE, auto_apply.APPLY, "--actor", session.APP_ACTOR,
        "--expect-digest", digest, "--continue",
    ])
    assert code == int(ExitCode.OK), out
    assert "1" not in _rows(cfg) and not _file(cfg, "1").exists()
    with store.open_store(cfg) as held:
        assert {one.actor for one in store.applied_by(held).values()} == {session.APP_ACTOR}


@pytest.mark.parametrize(
    "minted_by", [session.APP_ACTOR, "phone-0123456789ab", session.SESSION_ACTOR],
    ids=["app", "phone", "session"],
)
def test_backups_turned_five_days_since_the_review_refuse_the_apply_and_remove_nothing(
    tree, db, fresh, tmp_path, offline, minted_by
):
    """R-2544 driven: the review minted over backups four days old, both then recorded
    five days two hours old, and the app's answer bound to the digest shown is refused
    at the write, the row in the collection, its file where it was, no session opened."""
    cfg = fresh
    _ready(tree, db, cfg)
    _record(tmp_path, cfg, ("1", "dislike"))
    before = _database(cfg)
    run_id = _reviewed()["run_id"]
    if minted_by != session.APP_ACTOR:
        session.record_acknowledgment(cfg, decided_by=minted_by)
    assert session.read_acknowledgment(cfg).decided_by == minted_by
    aged = FIVE_DAYS + timedelta(hours=2)
    _backed_up(cfg, files=aged, database=aged)
    digest = gates.load(run_id).offers[auto_apply.GATE]
    code, out = drive([
        "run", "decide", run_id, auto_apply.GATE, auto_apply.APPLY, "--actor", session.APP_ACTOR,
        "--expect-digest", digest, "--continue",
    ])
    assert code != int(ExitCode.OK)
    assert out["cause"]["reason"] == "backup-acknowledgment-backup-too-old", out
    assert out["cause"]["remediation"]["remedy"] == "run-backup", out
    _untouched(cfg, before)
    assert "1" in _rows(cfg)
    records, _unreadable = session.scan_log(cfg)
    assert records == ()


def test_a_terminal_acknowledgment_over_six_day_old_backups_writes_and_its_gate_shows_the_ages(
    tree, db, fresh, tmp_path, offline
):
    """The conservative reading of the card's open question: the terminal rule checks no
    age at the write, as before, and its gate shows both ages and the rule."""
    cfg = fresh
    _ready(tree, db, cfg)
    _record(tmp_path, cfg, ("1", "dislike"))
    six = timedelta(days=6)
    _backed_up(cfg, files=six, database=six)
    session.record_acknowledgment(cfg, terminal=lambda: True)
    code, refused = drive(["swipe", "apply"])
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    ages = refused["cause"]["detail"]["shown"]["backup_ages"]
    assert ages["acknowledgment"]["rule"] == "terminal", ages
    assert ages["acknowledgment"]["decided_by"] is None, ages
    assert "refuses_from" not in ages["acknowledgment"], ages
    assert {entry["portion"]: round(entry["age_seconds"] / 86400) for entry in ages["portions"]} == {
        "files": 6, "database": 6}
    run_id = refused["run_id"]
    digest = gates.load(run_id).offers[auto_apply.GATE]
    code, out = drive([
        "run", "decide", run_id, auto_apply.GATE, auto_apply.APPLY, "--actor", "a-person",
        "--expect-digest", digest, "--continue",
    ])
    assert code == int(ExitCode.OK), out
    assert "1" not in _rows(cfg) and not _file(cfg, "1").exists()


def test_a_digest_moved_since_the_screen_answers_nothing(tree, db, fresh, tmp_path, offline):
    cfg = fresh
    _ready(tree, db, cfg)
    _record(tmp_path, cfg, ("1", "dislike"))
    before = _database(cfg)
    run_id = _reviewed()["run_id"]
    code, out = drive([
        "run", "decide", run_id, auto_apply.GATE, auto_apply.APPLY, "--actor", session.APP_ACTOR,
        "--expect-digest", "sha256:not-the-shown-one", "--continue",
    ])
    assert code != int(ExitCode.OK)
    assert out["cause"]["reason"] == "decision-digest-mismatch", out
    _untouched(cfg, before)


@pytest.fixture
def genred(tree, db, on, silence, gates_pass, monkeypatch):
    """Rows carrying Deep House on real containers, both backups four days old, no acknowledgment."""
    import dataclasses

    from cratekit.core import config

    cfg = _prepare(tree, db, on, silence)
    turned = dataclasses.replace(cfg, swipe=dataclasses.replace(cfg.swipe, auto_apply=False))
    monkeypatch.setattr(config, "load", lambda *args, **kwargs: turned)
    _backed_up(turned, files=FOUR_DAYS, database=FOUR_DAYS)
    session.ack_path(turned).unlink()
    return turned


def test_genre_answers_alone_reach_the_gate_naming_the_genres(genred, tmp_path, offline):
    """The live case: answers no unattended run applies, brought to a person's gate."""
    cfg = genred
    _record_genres(tmp_path, cfg, ("1", "genre", AFRO.display), ("2", "genre", TECH.display))
    summary = _reviewed()
    assert summary["outcome"] == auto_apply.AT_GATE, summary
    code, out = drive(["run", "show", summary["run_id"]])
    assert code == int(ExitCode.OK), out
    gate = out["data"]["summary"]["gate"]
    items = {item["content_id"]: item for item in gate["shown"]["items"]}
    assert {one["action"] for one in items.values()} == {genres.GENRE}, items
    assert (items["1"]["chosen"], items["2"]["chosen"]) == (AFRO.display, TECH.display)
    assert gate["shown"]["offered"] == [] and len(gate["shown"]["genres"]) == 2
    assert _genre(cfg, "1") != AFRO.display, "nothing is written before the answer"


def _rekordbox(monkeypatch, cfg):
    monkeypatch.setattr(rb_writer, "rekordbox_running", lambda: True)


def _five_days(monkeypatch, cfg):
    _backed_up(cfg, database=FIVE_DAYS)


REFUSALS = {
    "rekordbox": (_rekordbox, auto_apply.REKORDBOX),
    "five days": (_five_days, auto_apply.BACKUP),
}


@pytest.mark.parametrize("name", sorted(REFUSALS))
def test_a_refusal_after_the_click_is_said_and_leaves_no_run_at_the_gate(
    tree, db, fresh, tmp_path, offline, monkeypatch, name
):
    cfg = fresh
    plant, reason = REFUSALS[name]
    _ready(tree, db, cfg)
    _record(tmp_path, cfg, ("1", "dislike"))
    before = _database(cfg)
    plant(monkeypatch, cfg)
    summary = _reviewed()
    assert (summary["outcome"], summary["reason"]) == (auto_apply.WAITED, reason), summary
    assert summary["message"] and "gate" not in summary
    _untouched(cfg, before)
    assert _last(cfg) is None


def test_nothing_waiting_is_said_and_opens_nothing(tree, db, fresh, offline):
    _ready(tree, db, fresh)
    summary = _reviewed()
    assert summary["outcome"] == auto_apply.NOTHING and "gate" not in summary, summary


def test_the_apps_words_cover_every_wait_and_outcome_the_engine_names():
    source = SWIFT.read_text(encoding="utf-8")
    said = set(re.findall(r'^\s*"([a-z-]+)": "', source, flags=re.MULTILINE))
    assert set(said) == set(auto_apply.SAID), "each wait the engine names has the app's words, and no other"
    assert f'atGate = "{auto_apply.AT_GATE}"' in source
    assert f'nothing = "{auto_apply.NOTHING}"' in source
    watch = SWIFT.with_name("SwipeWatch.swift").read_text(encoding="utf-8")
    assert f'overLimit = "{auto_apply.OVER_LIMIT}"' in watch
    assert '"--review-waiting"' in source
