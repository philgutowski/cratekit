"""U1009: the swipe facts the glance and a paired phone read, from one function.

Each waiting reason from the state that makes it, a quiet store, the last apply
and its counts, and the read through a connection that cannot write.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from cratekit.swipe import answers, auto_apply, status, store
from tests.test_swipe_deck import library  # noqa: F401 - the disposable library

ROOT = Path(__file__).resolve().parent.parent

#: A stamp each row carries; the reads order by it as text.
AT = "2026-12-01T10:00:00Z"


@pytest.fixture
def held(tmp_path):
    with store.open_store(path=tmp_path / "answers.db") as opened:
        yield opened


def answer(held, phone: str, kind: str, *, state: str = "waiting", value: str = "",
           row: str = "1") -> int:
    with held.immediate() as conn:
        made = conn.execute(
            "INSERT INTO answers (phone, answer_id, content_id, artist, title, location, kind, value, "
            "phone_time, recorded_at, state) VALUES (?, ?, ?, 'a', 't', '/x.mp3', ?, ?, ?, ?, ?)",
            (phone, f"{phone}-{kind}-{held.conn.execute('SELECT COUNT(*) FROM answers').fetchone()[0]}",
             row, kind, value, AT, AT, state),
        )
    return int(made.lastrowid)


def applied(held, arrival: int, run_id: str, at: str = AT, actor: str = "app") -> None:
    with held.immediate() as conn:
        conn.execute("UPDATE answers SET state = 'applied' WHERE arrival = ?", (arrival,))
        conn.execute("INSERT INTO applied_by (arrival, run_id, actor, applied_at) VALUES (?, ?, ?, ?)",
                     (arrival, run_id, actor, at))


def ran(held, outcome: str, reason: str = "") -> None:
    store.record_run(held, store.UnattendedRun(run_id="r", outcome=outcome, reason=reason,
                                               started_at=AT, ended_at=AT))


def facts(held, *, on: bool = True, holding=list):
    return status.facts(held.conn, cfg=None, on=on, holding=holding)


def test_no_answers_and_no_apply_read_quiet(held):
    assert facts(held) == status.quiet() == {
        "waiting": {}, "last_apply": None, "reason": "none", "blockers": [],
        "over_limit": None}


def test_the_blockers_are_not_read_with_nothing_waiting(held):
    """U1080: a quiet library probes nothing; one answer waiting reads them once."""
    asked = []

    def holding():
        asked.append(1)
        return [{"code": "rekordbox_open", "known": True}]

    answer(held, "p1", "like")
    assert facts(held, holding=holding)["blockers"] == [] and asked == []
    answer(held, "p1", "dislike")
    assert facts(held, holding=holding)["blockers"] == [{"code": "rekordbox_open", "known": True}]
    assert asked == [1]


def test_a_like_a_skip_and_an_undo_wait_for_nothing(held):
    for kind in ("like", "skip", "undo"):
        answer(held, "p1", kind)
    assert facts(held) == status.quiet()


def test_waiting_answers_are_counted_by_phone(held):
    answer(held, "p1", "dislike")
    answer(held, "p1", "favorite", row="2")
    answer(held, "p2", "dislike")
    answer(held, "p2", "dislike", state="kept", row="3")
    assert facts(held)["waiting"] == {"p1": 2, "p2": 1}


def test_answers_waiting_before_any_run_read_none(held):
    answer(held, "p1", "dislike")
    assert facts(held)["reason"] == status.NONE


@pytest.mark.parametrize("outcome", [auto_apply.WAITED, auto_apply.PARTLY])
@pytest.mark.parametrize("why,code", [
    (auto_apply.REKORDBOX, status.REKORDBOX_OPEN),
    (auto_apply.BACKUP, status.BACKUP_STALE),
    (auto_apply.VOLUME, status.NEEDS_PERSON),
    (auto_apply.REHEARSAL, status.NEEDS_PERSON),
    (auto_apply.PLAN, status.NEEDS_PERSON),
])
def test_each_wait_reads_its_code(held, outcome, why, code):
    answer(held, "p1", "dislike")
    ran(held, outcome, why)
    assert facts(held)["reason"] == code


def test_a_wait_is_said_only_while_answers_wait(held):
    ran(held, auto_apply.WAITED, auto_apply.REKORDBOX)
    assert facts(held)["reason"] == status.NONE


@pytest.mark.parametrize("outcome", [auto_apply.APPLIED, auto_apply.NOTHING])
def test_answers_after_an_applied_run_wait_for_the_next_sync(held, outcome):
    ran(held, auto_apply.WAITED, auto_apply.REKORDBOX)
    ran(held, outcome)
    answer(held, "p1", "dislike")
    assert facts(held)["reason"] == status.NONE


def test_the_setting_off_needs_a_person(held):
    answer(held, "p1", "dislike")
    assert facts(held, on=False)["reason"] == status.NEEDS_PERSON


def test_a_run_kept_as_off_needs_a_person(held):
    answer(held, "p1", "dislike")
    ran(held, auto_apply.OFF)
    assert facts(held)["reason"] == status.NEEDS_PERSON


@pytest.mark.parametrize("kind", ["vocals", "genre", "energy"])
def test_only_a_vocals_answer_a_genre_or_an_energy_band_waiting_needs_a_person(held, kind):
    """U1225: an energy answer read as nothing waiting, so the phone offered no Approve."""
    answer(held, "p1", kind)
    assert facts(held)["waiting"] == {"p1": 1}
    assert facts(held)["reason"] == status.NEEDS_PERSON
    answer(held, "p1", "dislike")
    assert facts(held)["reason"] == status.NONE


def test_the_last_apply_counts_its_own_run_only(held):
    applied(held, answer(held, "p1", "dislike"), "run-old", at="2026-11-30T09:00:00Z")
    for kind in ("dislike", "dislike", "favorite", "genre", "vocals"):
        applied(held, answer(held, "p1", kind), "run-new", at="2026-12-01T09:00:00Z", actor="session")
    assert facts(held)["last_apply"] == {
        "at": "2026-12-01T09:00:00Z", "run_id": "run-new", "actor": "session",
        "removed": 2, "favourited": 1, "genres": 1, "vocals": 1, "energy": 0,
    }


@pytest.mark.parametrize("kind,name", [("vocals", "vocals"), ("energy", "energy")])
def test_an_apply_of_one_persons_kind_alone_says_what_it_set(held, kind, name):
    """U1225: a run that set only energy, or only vocals, read as having changed nothing."""
    for _ in range(2):
        applied(held, answer(held, "p1", kind), "run-one", actor="session")
    last = facts(held)["last_apply"]
    counts = {key: last[key] for key in ("removed", "favourited", "genres", "vocals", "energy")}
    assert counts == {**dict.fromkeys(counts, 0), name: 2}


def test_every_kind_waiting_at_once_is_counted(held):
    for row, kind in enumerate(answers.Kind):
        answer(held, "p1", str(kind), row=str(row))
    assert facts(held)["waiting"] == {"p1": 5}


def test_no_kind_of_answer_is_missing_from_a_status_list():
    """U1225: every kind an apply settles is counted waiting and counted applied, and a
    new kind is either one of those or named here as one nothing applies."""
    settled = {str(kind) for kind in auto_apply.APPLIED_KINDS}
    assert set(status._COUNTED) == settled
    assert set(status._COUNTS) == settled
    assert len(set(status._COUNTS.values())) == len(settled), "two kinds share one count"
    assert {str(kind) for kind in answers.Kind} - settled == {"like", "skip", "undo"}


@pytest.mark.parametrize("reader,read", [
    ("src/cratekit/swipe/web/app.js", "if (last.{})"),
    ("app/Sources/CrateEngine/Glance.swift", 'ember("{}")'),
    ("app/Sources/CrateEngine/StatusReading.swift", "last.{}"),
])
def test_the_phone_and_the_app_read_every_count_of_the_last_apply(reader, read):
    text = (ROOT / reader).read_text(encoding="utf-8")
    assert [name for name in status._COUNTS.values() if read.format(name) not in text] == []


def test_the_read_is_quiet_and_creates_nothing_with_no_store(library):  # noqa: F811
    path = store.store_path(library)
    assert not path.exists()
    assert status.read(library) == status.quiet()
    assert not path.exists() and not path.parent.exists()


def test_the_read_cannot_write(library, monkeypatch):  # noqa: F811
    with store.open_store(library) as opened:
        answer(opened, "p1", "dislike")
    seen = []
    real = sqlite3.connect

    def connect(*args, **kwargs):
        seen.append((args, kwargs))
        return real(*args, **kwargs)

    monkeypatch.setattr(sqlite3, "connect", connect)
    assert status.read(library)["waiting"] == {"p1": 1}
    assert seen and all(str(a[0]).endswith("?mode=ro") and k.get("uri") for a, k in seen)


def test_a_store_at_another_schema_refuses(library):  # noqa: F811
    with store.open_store(library) as opened, opened.immediate() as conn:
        conn.execute("UPDATE swipe_schema SET version = 99")
    with pytest.raises(ValueError, match="schema 99"):
        status.read(library)


def test_the_spellings_kept_here_are_the_engines():
    """status.py spells U994's codes rather than import the engine (U1004's lazy load)."""
    from cratekit.swipe.apply import UNATTENDED_KINDS

    assert status._UNATTENDED == {str(kind) for kind in UNATTENDED_KINDS}
    assert (status.WAITED, status.PARTLY, status.OFF) == (auto_apply.WAITED, auto_apply.PARTLY, auto_apply.OFF)
    assert status.APPLIED == auto_apply.APPLIED
    assert (status.RUN_REKORDBOX, status.RUN_BACKUP) == (auto_apply.REKORDBOX, auto_apply.BACKUP)


def test_the_joined_reason_is_the_plans(held):
    from cratekit.swipe import plan

    assert status.JOINED == plan.JOINED_WHY


def test_a_dislike_settled_with_the_one_that_stood_is_not_counted_again(held):
    """U1058: two phones disliked one track, one removal; the last apply says one."""
    from cratekit.swipe import plan

    applied(held, answer(held, "p1", "dislike"), "run-one")
    joined = answer(held, "p2", "dislike")
    applied(held, joined, "run-one")
    assert facts(held)["last_apply"]["removed"] == 2
    with held.immediate() as conn:
        conn.execute("UPDATE answers SET reason = ? WHERE arrival = ?", (plan.JOINED_WHY, joined))
    assert facts(held)["last_apply"]["removed"] == 1
