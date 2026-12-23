"""R-3001: the library state a swipe pass writes beside a rehearsal that lists it, the database as
it was, is never said to be the rehearsal's own write.

Driven through the real service, a phone's answers and its Approve, on its own thread as a request
has, beside ``crate tag set --rehearse`` and beside the check alone. A state file no pass's record
accounts for, and one of the pass's that anything else wrote too, stays the defect. So it is for a
pass that finishes a stopped dislike's file, adding to a record the library held already (R-3015).
D1 applies: every name is synthesized.
"""

from __future__ import annotations

import dataclasses
import json
import os
import shutil
import sqlite3
import time
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from cratekit.core import config, restore_retention, session, tag_write_log, tags
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode, Remedy
from cratekit.deletion import run as deletion_run
from cratekit.intake import file_steps, rehearsal, rehearsal_scoped
from tests.cli_drive import drive
from tests.test_genre_favorites import AFRO, DEEP
from tests.test_rehearsal_scoped import _elsewhere
from tests.test_swipe_apply import _file
from tests.test_swipe_apply import on as on  # noqa: PLC0414
from tests.test_swipe_apply_energy import banded as banded  # noqa: PLC0414
from tests.test_swipe_apply_genres import silence as silence  # noqa: PLC0414
from tests.test_swipe_files_beside_rehearsal import _rows, _stopped
from tests.test_swipe_files_beside_rehearsal import phone as phone  # noqa: PLC0414
from tests.test_swipe_plan import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_swipe_plan import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_swipe_plan import cfg as cfg  # noqa: PLC0414
from tests.test_swipe_plan import db as db  # noqa: PLC0414
from tests.test_swipe_plan import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_swipe_plan import library as library  # noqa: PLC0414
from tests.test_swipe_plan import offline as offline  # noqa: PLC0414
from tests.test_swipe_plan import titled as titled  # noqa: PLC0414
from tests.test_swipe_plan import tree as tree  # noqa: PLC0414
from tests.test_tag_rows import SET_GATE, acts

BASELINE, CONVERGENCE = "coupled/row_baseline.json", "coupled/tree_convergence.json"
TOMBSTONES = "coupled/tombstones.json"
HAND_MARK = ("1", "genre", DEEP.display)


@pytest.fixture
def swiping(phone, offline):
    """A library a pass has written before, and what sends answers as the service's thread does."""
    cfg, sending = phone

    def passing(*rows: tuple, **more) -> None:
        _elsewhere(lambda: sending(*rows, **more))

    passing(("3", "genre", DEEP.display))
    return cfg, passing


def _state(cfg) -> Path:
    return config.library_state_dir(cfg)


def _newest(cfg) -> session.SessionRecord:
    return max(session.records(cfg), key=lambda one: one.started)


def _record_name(cfg) -> str:
    return session.log_path(_newest(cfg).session_id, cfg).relative_to(_state(cfg)).as_posix()


def _snapshot(cfg) -> Path:
    return Path(_newest(cfg).snapshot_path)


def _judged(cfg, before):
    """What the check says of the live library state now: its cause, or None where it passes."""
    try:
        rehearsal_scoped.assert_state_untouched(cfg, before)
    except CratekitError as refused:
        return refused.cause
    return None


def _moved(cause) -> None:
    assert cause.reason == "rehearsal-library-moved", cause.message
    assert cause.code is ExitCode.EXTERNAL_WRITER and cause.remediation.remedy is Remedy.PLAN_AGAIN
    assert "the library state another verb wrote (" in cause.message
    assert " moved while the rehearsal ran, so what was rehearsed may no longer be what the " \
        "library holds; plan again, and report it if " in cause.message
    by_a_phone = "the phones' answers store" in cause.message
    assert ("no phone and no swipe command was using it" in cause.message) is by_a_phone
    assert ("nothing else was writing the library" in cause.message) is not by_a_phone
    assert "a rehearsal changed" not in cause.message and "defect" not in cause.message


def _defect(cause, *names: str) -> None:
    assert cause.reason == "internal-error", cause.message
    assert f"a rehearsal changed the live library state ({', '.join(sorted(names))}), which" \
        in cause.message


# Beside a shipped rehearsal


def _in_a_folder_of_its_own(cfg, row: str) -> Path:
    at = _file(cfg, row).parent / "Made Up" / f"track {row}.flac"
    at.parent.mkdir()
    _file(cfg, row).rename(at)
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute("UPDATE djmdContent SET FolderPath = ? WHERE ID = ?", (str(at), row))
        conn.commit()
    return at


#: A shipped rehearsal of row 2, which lists the library state.
REHEARSE = ["tag", "set", AFRO.display, "--row", "2", "--rehearse"]


def _rehearsed_beside(monkeypatch, passes) -> tuple[int, dict]:
    """What the rehearsal says where ``passes`` ran once, part way through it."""
    opened, ran = rehearsal.open_area, []

    def beside(*args, **kwargs):
        area = opened(*args, **kwargs)
        if not ran:
            ran.append(1)
            passes()
        return area

    monkeypatch.setattr(rehearsal, "open_area", beside)
    code, out = drive(REHEARSE)
    assert ran and not list(rehearsal.local_root().glob("*.json"))
    return code, out


STRAYS = {
    "none": lambda cfg: None,
    "a file of its own": lambda cfg: (_state(cfg) / "written.json").write_text("{}"),
    "the pass's file too": lambda cfg: (_state(cfg) / BASELINE).write_text("{}"),
}


@pytest.mark.parametrize("stray", sorted(STRAYS))
def test_a_hand_mark_in_a_folder_a_shipped_rehearsal_does_not_watch_is_a_library_that_moved(
        swiping, monkeypatch, stray):
    cfg, sending = swiping
    _in_a_folder_of_its_own(cfg, "2")

    def passes():
        sending(HAND_MARK)
        STRAYS[stray](cfg)

    code, out = _rehearsed_beside(monkeypatch, passes)
    assert tags.read_tag(_file(cfg, "1"), "genrehand")
    message = out["cause"]["message"]
    if stray != "none":
        assert out["cause"]["reason"] == "internal-error", message
        named = "written.json" if stray == "a file of its own" else BASELINE
        assert f"a rehearsal changed the live library state ({named}), which" in message
        assert "the library state another verb wrote (" in message
        assert "moved while the rehearsal ran too" in message
        return
    assert code == int(ExitCode.EXTERNAL_WRITER), out
    assert out["cause"]["reason"] == "rehearsal-library-moved", message
    assert "a rehearsal changed" not in message and "plan again" in message
    assert _record_name(cfg) in out["cause"]["detail"]["changed"]
    # Planned again, as it says, it rehearses.
    code, out = drive(REHEARSE)
    assert code == int(ExitCode.OK), out


# The check alone


def test_a_hand_marks_state_is_said_to_have_moved_each_file_named(swiping):
    cfg, sending = swiping
    before = rehearsal_scoped.state_listing(cfg)
    held = rehearsal.witness(cfg, ()).content
    sending(HAND_MARK)
    assert rehearsal.witness(cfg, ()).content == held, "the database is as it was"
    cause = _judged(cfg, before)
    _moved(cause)
    took = _snapshot(cfg)
    assert set(cause.detail["changed"]) == {
        BASELINE, CONVERGENCE, _record_name(cfg), "local/backup_ack.json", "local/swipe/answers.db",
        *(one.relative_to(_state(cfg)).as_posix() for one in took.rglob("*") if one.is_file()),
    }
    assert "and the library state another verb wrote" in cause.message
    assert f"({BASELINE}, {CONVERGENCE}, {_record_name(cfg)}, " in cause.message
    assert f" and {len(cause.detail['changed']) - 7} more)" in cause.message


def test_a_level_the_file_alone_takes_is_said_the_same(swiping):
    """The band pass's writer, the row in its band already and its file with another level."""
    cfg, sending = swiping
    sending(("1", "energy", "high"))
    assert tags.write_tags(_file(cfg, "1"), {"energylevel": 1})
    before, held = rehearsal_scoped.state_listing(cfg), rehearsal.witness(cfg, ()).content
    sending(("1", "energy", "high"))
    assert rehearsal.witness(cfg, ()).content == held
    assert _newest(cfg).workflow == "swipe-apply-energy"
    _moved(_judged(cfg, before))


@pytest.mark.parametrize("answer", [("genre", AFRO.display), ("energy", "high"), ("energy", "peak")],
                         ids=["a genre", "a band", "a mark"])
def test_the_state_files_a_pass_that_moved_the_database_wrote_are_noted_too(swiping, answer):
    """The database is said first where a rehearsal asks both; here the state is asked alone."""
    cfg, sending = swiping
    before = rehearsal_scoped.state_listing(cfg)
    sending(("1", *answer))
    if answer[0] == "genre":
        # The old bucket kept for ``adopt move``, which no step notes.
        _defect(_judged(cfg, before), "coupled/genre_moves.json")
    else:
        _moved(_judged(cfg, before))


def test_a_mark_tag_set_wrote_at_a_terminal_is_said_the_same(swiping):
    """The same writer with no phone, on a thread of its own as another process has."""
    cfg, _sending = swiping
    before, held = rehearsal_scoped.state_listing(cfg), rehearsal.witness(cfg, ()).content
    _elsewhere(lambda: acts(["tag", "set", DEEP.display, "--row", "1"], SET_GATE))
    assert tags.read_tag(_file(cfg, "1"), "genrehand")
    assert rehearsal.witness(cfg, ()).content == held
    _moved(_judged(cfg, before))


def test_two_passes_are_followed_one_after_the_other(swiping):
    cfg, sending = swiping
    before = rehearsal_scoped.state_listing(cfg)
    sending(HAND_MARK)
    between = rehearsal_scoped.state_listing(cfg)
    sending(("2", "genre", DEEP.display))
    _moved(_judged(cfg, before))
    _moved(_judged(cfg, between))


def test_a_state_file_written_between_two_passes_is_the_defect(swiping):
    cfg, sending = swiping
    before = rehearsal_scoped.state_listing(cfg)
    sending(HAND_MARK)
    os.utime(_state(cfg) / BASELINE, ns=(1, 1))
    sending(("2", "genre", DEEP.display))
    _defect(_judged(cfg, before), BASELINE)


def _again(path: Path) -> None:
    os.utime(path, ns=(1, 1))


#: What the rehearsal's own body does beside the pass, and the state file it is named by.
BODY = {
    "a file of its own": lambda cfg: (_state(cfg) / "written.json", lambda p: p.write_text("{}")),
    "a session record of its own": lambda cfg: (
        session.log_dir(cfg) / "made-up.json", lambda p: p.write_text("{}")),
    "a record nested past reading": lambda cfg: (
        session.log_dir(cfg) / "deep.json", lambda p: p.write_text("[" * 200_000)),
    "the pass's convergence again": lambda cfg: (_state(cfg) / CONVERGENCE, _again),
    "the pass's baseline gone": lambda cfg: (_state(cfg) / BASELINE, Path.unlink),
    "another state file gone": lambda cfg: (_state(cfg) / "local/volume.json", Path.unlink),
}


@pytest.mark.parametrize("did", sorted(BODY))
def test_what_the_rehearsals_own_body_wrote_beside_a_pass_is_the_defect(swiping, did):
    cfg, sending = swiping
    before = rehearsal_scoped.state_listing(cfg)
    sending(HAND_MARK)
    path, does = BODY[did](cfg)
    does(path)
    cause = _judged(cfg, before)
    _defect(cause, path.relative_to(_state(cfg)).as_posix())
    assert "; the phones' answers store" in cause.message
    assert "moved while the rehearsal ran too" in cause.message


@pytest.mark.parametrize("did", ["added", "altered", "taken out"])
def test_a_snapshot_anything_else_touched_is_not_the_passs(swiping, did):
    cfg, sending = swiping
    before = rehearsal_scoped.state_listing(cfg)
    sending(HAND_MARK)
    took = _snapshot(cfg)
    if did == "added":
        (took / "written.json").write_text("{}")
    elif did == "altered":
        os.utime(took / "capture.json", ns=(1, 1))
    else:
        (took / "capture.json").unlink()
    cause = _judged(cfg, before)
    assert cause.reason == "internal-error", cause.message
    under = took.relative_to(_state(cfg)).as_posix()
    said = cause.message.split("(", 1)[1].split(")", 1)[0].split(", ")
    assert said and all(name.startswith(f"{under}/") for name in said)


def _rewritten(cfg, change) -> None:
    """The newest record's file, rewritten as ``change`` leaves it."""
    path = session.log_path(_newest(cfg).session_id, cfg)
    body = json.loads(path.read_text())
    change(body)
    path.write_text(json.dumps(body))


@pytest.mark.parametrize("change", [
    lambda body: body["detail"].pop(file_steps.KEY),
    lambda body: body["detail"].update({file_steps.KEY: [{"path": "made up"}]}),
    lambda body: body["detail"].update({file_steps.KEY: 7}),
    lambda body: body["detail"].update({file_steps.PRUNED_KEY: 7}),
    lambda body: body.update(snapshot_path=7),
    lambda body: body.update(state="abandoned"),
    lambda body: body.update(session_id="another-id"),
    lambda body: body.update(schema_version=99),
], ids=["no step", "a step cut short", "no list", "no list of captures", "no path",
        "abandoned", "another's id",
        "another build's"])
def test_a_record_that_is_no_evidence_vouches_for_nothing(swiping, change):
    cfg, sending = swiping
    before = rehearsal_scoped.state_listing(cfg)
    sending(HAND_MARK)
    _rewritten(cfg, change)
    cause = _judged(cfg, before)
    assert cause.reason == "internal-error", cause.message
    assert BASELINE in cause.message and "another verb wrote" not in cause.message


def test_a_record_with_no_word_of_its_snapshot_leaves_the_snapshot_the_defect(swiping):
    cfg, sending = swiping
    before = rehearsal_scoped.state_listing(cfg)
    sending(HAND_MARK)
    _rewritten(cfg, lambda body: body["detail"].pop(file_steps.CAPTURE_KEY))
    cause = _judged(cfg, before)
    assert cause.reason == "internal-error"
    assert f"({BASELINE}" not in cause.message.split(";")[0] and "/capture.json" in cause.message


def test_a_record_the_library_held_before_vouches_for_nothing_new(swiping):
    """A pass's record from before the rehearsal, written again, and its state files with it."""
    cfg, sending = swiping
    sending(HAND_MARK)
    before = rehearsal_scoped.state_listing(cfg)
    name = _record_name(cfg)
    _again(_state(cfg) / name)
    _again(_state(cfg) / BASELINE)
    cause = _judged(cfg, before)
    _defect(cause, name, BASELINE)
    assert "moved while" not in cause.message


def test_a_rehearsals_own_body_that_wrote_the_live_library_is_the_defect(swiping):
    """The pass's own writer run by the rehearsal's body: it notes nothing, so nothing vouches."""
    cfg, sending = swiping
    before = rehearsal_scoped.state_listing(cfg)
    area = rehearsal.open_area(cfg, "made-up-run")
    with rehearsal.redirected(area):
        sending(HAND_MARK)
    rehearsal.remove(area)
    assert tags.read_tag(_file(cfg, "1"), "genrehand"), "the live file was written"
    cause = _judged(cfg, before)
    assert cause.reason == "internal-error" and "another verb wrote" not in cause.message
    assert BASELINE in cause.message and _record_name(cfg) in cause.message


def test_a_record_the_rehearsals_own_body_wrote_too_vouches_for_nothing(swiping):
    cfg, sending = swiping
    before = rehearsal_scoped.state_listing(cfg)
    sending(HAND_MARK)
    _moved(_judged(cfg, before))
    assert not _newest(cfg).written_here()
    session.write_record(_newest(cfg), cfg)
    assert _newest(cfg).written_here()
    cause = _judged(cfg, before)
    assert cause.reason == "internal-error" and "another verb wrote" not in cause.message
    assert _record_name(cfg) in cause.message


# A dislike stopped after its row left, its file finished beside the rehearsal (R-3015)


@pytest.fixture
def stopping(swiping, phone, monkeypatch):
    """The library, what stops a pass after each row left, and what finishes it as the service does."""
    cfg, sending = swiping

    def stops(*rows: str) -> str:
        _stopped(monkeypatch, lambda *more, status: sending(*more, status=status), *rows)
        assert not set(rows) & _rows(cfg) and all(_file(cfg, row).exists() for row in rows)
        return _removal_name(cfg)

    return cfg, stops, lambda **more: _elsewhere(lambda: phone[1].again(**more))


def _removal_name(cfg) -> str:
    """The record of the newest removal, by its name in the listing."""
    found = max(one.session_id for one in session.records(cfg) if one.workflow == "swipe-apply")
    return session.log_path(found, cfg).relative_to(_state(cfg)).as_posix()


def _changed(cfg, name: str) -> None:
    """The record rewritten with a word more, by something that keeps no note."""
    path = _state(cfg) / name
    path.write_text(json.dumps({**json.loads(path.read_text()), "ended": "made up"}))


def _written_elsewhere(cfg, name: str) -> None:
    """The record written again as it stands by Cratekit's own writer, on another thread."""
    _elsewhere(lambda: session.write_record(session.read_record(Path(name).stem, cfg), cfg))


#: What anything else does once the pass finished, and whether the record is what it wrote.
AFTER = {
    "a file of its own": (lambda cfg, record: (_state(cfg) / "written.json").write_text("{}"), "written.json"),
    "the tombstones again": (lambda cfg, record: _again(_state(cfg) / TOMBSTONES), TOMBSTONES),
    "the tombstones changed": (lambda cfg, record: (_state(cfg) / TOMBSTONES).write_text("{}"), TOMBSTONES),
    "the record's time": (lambda cfg, record: _again(_state(cfg) / record), None),
    "the record changed": (_changed, None),
    "the record written elsewhere": (_written_elsewhere, None),
    "the record gone": (lambda cfg, record: (_state(cfg) / record).unlink(), None),
}


@pytest.mark.parametrize("after", ["none", *sorted(AFTER)])
def test_a_dislike_finished_in_a_folder_a_shipped_rehearsal_does_not_watch_is_a_library_that_moved(
        stopping, monkeypatch, after):
    cfg, stops, finishes = stopping
    _in_a_folder_of_its_own(cfg, "2")
    record = stops("1")
    does, named = AFTER.get(after, (lambda cfg, record: None, None))

    def passes():
        finishes()
        does(cfg, record)

    code, out = _rehearsed_beside(monkeypatch, passes)
    message = out["cause"]["message"]
    assert not _file(cfg, "1").exists()
    if after != "none":
        assert out["cause"]["reason"] == "internal-error", message
        named = [named] if named else [TOMBSTONES, record]
        assert f"a rehearsal changed the live library state ({', '.join(named)}), which" in message
        assert ("the library state another verb wrote (" in message) is (len(named) == 1)
        return
    assert code == int(ExitCode.EXTERNAL_WRITER), out
    assert out["cause"]["reason"] == "rehearsal-library-moved", message
    assert "a rehearsal changed" not in message and "plan again" in message
    assert {record, TOMBSTONES} <= set(out["cause"]["detail"]["changed"])
    # Planned again, as it says, it rehearses.
    code, out = drive(REHEARSE)
    assert code == int(ExitCode.OK), out


def test_a_finished_dislikes_state_is_said_to_have_moved_each_file_named(stopping):
    cfg, stops, finishes = stopping
    record = stops("1")
    before, held = rehearsal_scoped.state_listing(cfg), rehearsal.witness(cfg, ()).content
    finishes()
    assert rehearsal.witness(cfg, ()).content == held, "the database is as it was"
    cause = _judged(cfg, before)
    _moved(cause)
    assert f"the library state another verb wrote ({TOMBSTONES}, {record})" in cause.message
    assert set(cause.detail["changed"]) - {"local/backup_ack.json"} == {
        record, TOMBSTONES, "local/swipe/answers.db"}


@pytest.mark.parametrize("left", ["gone", "refused"])
def test_the_tombstone_of_a_file_that_was_not_trashed_is_noted_too(stopping, monkeypatch, left):
    """A file a person moved since the stop, and one the Trash refused: the tombstone is written."""
    cfg, stops, finishes = stopping
    record = stops("1")
    if left == "gone":
        _file(cfg, "1").unlink()
    else:
        monkeypatch.setattr(deletion_run, "_moved_to_trash", lambda *_args, **_kwargs: "the Trash refused it")
    before = rehearsal_scoped.state_listing(cfg)
    finishes()
    assert _file(cfg, "1").exists() is (left == "refused")
    cause = _judged(cfg, before)
    _moved(cause)
    assert {record, TOMBSTONES} <= set(cause.detail["changed"])


def _at_the_second_file(monkeypatch, does) -> None:
    """``does`` just before a pass looks at its second file again, outside any note."""
    real, seen = deletion_run.candidate_rules.recheck, []

    def looks(*args, **kwargs):
        seen.append(1)
        if len(seen) == 2:
            does()
        return real(*args, **kwargs)

    monkeypatch.setattr(deletion_run.candidate_rules, "recheck", looks)


@pytest.mark.parametrize("between", ["none", "record", "record gone", "tombstones"])
def test_two_files_of_one_removal_are_followed_one_after_the_other(stopping, monkeypatch, between):
    cfg, stops, finishes = stopping
    record = stops("1", "2")
    before = rehearsal_scoped.state_listing(cfg)
    does = {
        "none": lambda: None, "record": lambda: _again(_state(cfg) / record),
        "record gone": (_state(cfg) / record).unlink, "tombstones": lambda: _again(_state(cfg) / TOMBSTONES),
    }
    _at_the_second_file(monkeypatch, does[between])
    finishes()
    assert not _file(cfg, "1").exists() and not _file(cfg, "2").exists()
    cause = _judged(cfg, before)
    if between == "none":
        _moved(cause)
    else:
        _defect(cause, *((TOMBSTONES,) if between == "tombstones" else (record, TOMBSTONES)))


def test_a_removal_finished_in_two_passes_is_followed_from_what_the_rehearsal_listed(
        stopping, monkeypatch):
    """The rehearsal began between them, so the first pass's step is none of what it asks after."""
    cfg, stops, finishes = stopping
    stops("1", "2")
    first = rehearsal_scoped.state_listing(cfg)
    with monkeypatch.context() as patched:
        def again():
            raise RuntimeError("stopped part way")

        _at_the_second_file(patched, again)
        finishes(status=409)
    assert _file(cfg, "1").exists() is not _file(cfg, "2").exists()
    before = rehearsal_scoped.state_listing(cfg)
    assert before != first
    finishes()
    assert not _file(cfg, "1").exists() and not _file(cfg, "2").exists()
    _moved(_judged(cfg, before))
    _moved(_judged(cfg, first))


def test_a_record_abandoned_before_the_rehearsal_is_followed_as_any_other(stopping):
    cfg, stops, finishes = stopping
    record = _state(cfg) / stops("1")
    record.write_text(json.dumps({**json.loads(record.read_text()), "state": "abandoned"}))
    before = rehearsal_scoped.state_listing(cfg)
    finishes()
    _moved(_judged(cfg, before))


def test_a_record_a_pass_added_to_vouches_for_no_snapshot_and_no_capture(stopping):
    """Both are of the pass that made it, before the rehearsal began."""
    cfg, stops, finishes = stopping
    record = _state(cfg) / stops("1")
    body = json.loads(record.read_text())
    took = Path(body["snapshot_path"])
    (old,) = _old_captures(cfg, 1)
    body["detail"].update({
        file_steps.CAPTURE_KEY: file_steps.held_in(took), file_steps.PRUNED_KEY: [str(old)]})
    record.write_text(json.dumps(body))
    kept = took / "capture.json"
    was = kept.stat()
    os.utime(kept, ns=(1, 1))
    before = rehearsal_scoped.state_listing(cfg)
    finishes()
    _moved(_judged(cfg, before))
    os.utime(kept, ns=(was.st_atime_ns, was.st_mtime_ns))
    _defect(_judged(cfg, before), kept.relative_to(_state(cfg)).as_posix())
    os.utime(kept, ns=(1, 1))
    _moved(_judged(cfg, before))
    shutil.rmtree(old)
    cause = _judged(cfg, before)
    assert cause.reason == "internal-error"
    assert f"(history/snapshots/{old.name}/" in cause.message


def test_a_removal_the_rehearsals_own_body_finished_is_the_defect(stopping):
    """It notes nothing, so the record is as it was and nothing vouches for the tombstone."""
    cfg, stops, finishes = stopping
    record = stops("1")
    before, held = rehearsal_scoped.state_listing(cfg), (_state(cfg) / record).read_bytes()
    area = rehearsal.open_area(cfg, "made-up-run")
    with rehearsal.redirected(area):
        finishes()
    rehearsal.remove(area)
    assert not _file(cfg, "1").exists(), "the live file was trashed"
    assert (_state(cfg) / record).read_bytes() == held
    cause = _judged(cfg, before)
    _defect(cause, TOMBSTONES)
    assert "another verb wrote" not in cause.message


def test_a_record_the_rehearsals_own_thread_finished_vouches_for_nothing(stopping, phone):
    cfg, stops, _finishes = stopping
    record = stops("1")
    before = rehearsal_scoped.state_listing(cfg)
    phone[1].again()
    cause = _judged(cfg, before)
    assert cause.reason == "internal-error" and "another verb wrote" not in cause.message
    assert record in cause.message and TOMBSTONES in cause.message


def test_a_record_that_cannot_be_given_its_time_leaves_the_file_trashed_and_the_defect(
        stopping, monkeypatch):
    cfg, stops, finishes = stopping
    record = stops("1")
    before = rehearsal_scoped.state_listing(cfg)
    with monkeypatch.context() as patched:
        real = os.utime

        def refuses(path, *args, **kwargs):
            if Path(path).parent == session.log_dir(cfg):
                raise PermissionError("made up")
            return real(path, *args, **kwargs)

        patched.setattr(file_steps.os, "utime", refuses)
        finishes()
    assert not _file(cfg, "1").exists()
    _defect(_judged(cfg, before), record, TOMBSTONES)


# A capture the close pruned


def _old_captures(cfg, count: int) -> list[Path]:
    """Captures made before the rehearsal and old enough for a pass's close to prune."""
    made = []
    for index in range(count):
        at = session.log_dir(cfg).parent / "snapshots" / f"2026-12-12T00000{index}Z-made-up"
        shutil.copytree(_snapshot(cfg), at)
        when = datetime(2026, 12, 12, tzinfo=UTC) + timedelta(seconds=index)
        os.utime(at, (when.timestamp(), when.timestamp()))
        made.append(at)
    return made


@pytest.fixture
def pruning(swiping, monkeypatch):
    """The close prunes every capture past the newest one, as it does once they are a month old."""
    cfg, _sending = swiping
    policy = restore_retention.RetentionPolicy(keep=1, max_age=timedelta(0))
    monkeypatch.setattr(
        restore_retention, "retention_plan",
        lambda *args, _real=restore_retention.retention_plan, **kwargs: _real(
            *args, **{**kwargs, "policy": policy}),
    )
    return swiping


def test_a_capture_a_passs_close_pruned_is_said_to_have_moved(pruning):
    cfg, sending = pruning
    old = _old_captures(cfg, 3)
    before = rehearsal_scoped.state_listing(cfg)
    sending(HAND_MARK)
    assert not any(one.exists() for one in old)
    recorded = _newest(cfg).detail[session.PRUNED_KEY]
    assert {str(one) for one in old} <= set(recorded)
    _moved(_judged(cfg, before))
    # It names its captures alone: another file gone is nobody's, and so is one put there since.
    volume = _state(cfg) / "local/volume.json"
    kept = (volume.read_bytes(), volume.stat())
    volume.unlink()
    _defect(_judged(cfg, before), "local/volume.json")
    volume.write_bytes(kept[0])
    os.utime(volume, ns=(kept[1].st_atime_ns, kept[1].st_mtime_ns))
    _moved(_judged(cfg, before))
    old[0].mkdir()
    (old[0] / "capture.json").write_text("{}")
    _defect(_judged(cfg, before), (old[0] / "capture.json").relative_to(_state(cfg)).as_posix())


def test_a_capture_gone_that_no_record_names_is_the_defect(swiping):
    cfg, sending = swiping
    (old,) = _old_captures(cfg, 1)
    before = rehearsal_scoped.state_listing(cfg)
    sending(HAND_MARK)
    assert session.PRUNED_KEY not in _newest(cfg).detail
    shutil.rmtree(old)
    cause = _judged(cfg, before)
    assert cause.reason == "internal-error"
    assert f"(history/snapshots/{old.name}/" in cause.message


def test_a_prune_that_cannot_be_recorded_leaves_the_write_as_it_landed(pruning, monkeypatch):
    cfg, sending = pruning
    (old,) = _old_captures(cfg, 1)
    real = session.write_record

    def refuses(record, cfg):
        if session.PRUNED_KEY in record.detail:
            raise OSError("the log is full")
        return real(record, cfg)

    monkeypatch.setattr(session, "write_record", refuses)
    sending(HAND_MARK)
    assert not old.exists() and tags.read_tag(_file(cfg, "1"), "genrehand")
    record = _newest(cfg)
    assert record.state is session.SessionState.CLOSED and session.PRUNED_KEY not in record.detail


# The parts


def test_the_spellings_the_steps_borrow_are_the_cores():
    assert file_steps.PRUNED_KEY == session.PRUNED_KEY


def test_the_tag_write_log_is_no_part_of_the_library_state(swiping):
    """The card names it; it is the installation's, so no listing of the library holds it."""
    cfg, _sending = swiping
    log = tag_write_log.path_for()
    assert log.is_file() and not log.is_relative_to(_state(cfg))
    assert not [one for one in rehearsal_scoped.state_listing(cfg) if log.name in str(one[0])]


def test_what_a_folder_holds_is_its_files_names_sizes_and_times(tmp_path, monkeypatch):
    held = tmp_path / "held"
    (held / "in it").mkdir(parents=True)
    assert file_steps.held_in(held) == "" == file_steps.held_in(tmp_path / "not there")
    one, two = held / "one", held / "in it" / "two"
    one.write_bytes(b"1")
    two.write_bytes(b"22")
    first = file_steps.held_in(held)
    assert first and first == file_steps.held_in(held)
    seen = {first}
    for change in (
        lambda: os.utime(two, ns=(1, 1)), lambda: one.write_bytes(b"333"),
        lambda: two.rename(held / "two"), one.unlink,
    ):
        change()
        seen.add(file_steps.held_in(held))
    assert len(seen) == 5

    (held / "three").write_bytes(b"3")
    real = os.lstat

    def refuses(path):
        if str(path).endswith("three"):
            raise PermissionError(path)
        return real(path)

    monkeypatch.setattr(file_steps.os, "lstat", refuses)
    assert file_steps.held_in(held) == ""


def test_a_name_that_is_no_text_is_read_as_the_machine_spells_it(tmp_path, monkeypatch):
    """A snapshot copies what the library state holds; not every volume takes such a name, so the
    listing is made up. A note is never a gate, so it raises over none."""
    (tmp_path / "one").write_bytes(b"1")
    real, plain = os.lstat, file_steps.held_in(tmp_path)
    odd = os.fsdecode(b"bad\xff.json")
    monkeypatch.setattr(file_steps.os, "walk", lambda folder: [(str(folder), [], ["one", odd])])
    monkeypatch.setattr(
        file_steps.os, "lstat", lambda path: real(str(path).replace(odd, "one")))
    held = file_steps.held_in(tmp_path)
    assert held and held != plain


def test_a_snapshot_is_noted_once_and_as_it_was_before_the_first_file(cfg, tmp_path):
    session.log_dir(cfg).mkdir(parents=True, exist_ok=True)
    took = tmp_path / "taken"
    took.mkdir()
    (took / "capture.json").write_text("{}")
    held = file_steps.held_in(took)
    record = session.SessionRecord(
        session_id="made-up", workflow="swipe-apply", started="", snapshot_path=str(took))
    file = tmp_path / "one.flac"
    for data in (b"one", b"three"):
        with file_steps.noted(cfg, record, file):
            file.write_bytes(data)
            (took / data.decode()).write_text("added while the pass ran")
    assert session.read_record("made-up", cfg).detail[file_steps.CAPTURE_KEY] == held
    bare = dataclasses.replace(record, snapshot_path=None, detail={})
    with file_steps.noted(cfg, bare, file):
        file.unlink()
    assert file_steps.CAPTURE_KEY not in bare.detail


def _step(record, given, *, after=(2, 2, 2)):
    return {"path": "one", "before": [1, 1, 1], "after": list(after), "record": record, "given": given}


@pytest.mark.parametrize(("steps", "now", "found"), [
    ([_step([10, 5], 20)], (11, 20), True),
    ([_step([7, 3], 5), _step([10, 5], 20), _step([11, 20], 40)], (12, 40), True),
    ([_step([10, 5], 20), _step([10, 5], 20)], (12, 20), True),
    ([_step([10, 5], 20)], (11, 21), False),
    ([_step([9, 5], 20)], (11, 20), False),
    ([_step([10, 4], 20)], (11, 20), False),
    ([_step([10, 5], 20), _step([11, 21], 40)], (12, 40), False),
    ([_step([10, 5], 20), _step([11, 20], 40)], (11, 20), False),
    ([{"path": "one", "before": [1, 1, 1], "after": [2, 2, 2]}], (11, 20), False),
    ([_step([], 20)], (11, 20), False),
    ([], (11, 20), False),
], ids=["one step", "one before it too", "two of one write", "written since", "another size",
        "another time", "written between", "the last write undone", "an older build's",
        "a record unread", "no step"])
def test_a_records_steps_since_are_read_only_where_they_account_for_every_write(steps, now, found):
    record = session.SessionRecord(session_id="made-up", workflow="swipe-apply", started="")
    record.detail[file_steps.KEY] = steps
    read = file_steps.since(record, (10, 5), now)
    assert read == ({"one": {(1, 1, 1): (2, 2, 2)}} if found else {})


def test_the_steps_before_the_listing_are_none_of_what_is_followed():
    record = session.SessionRecord(session_id="made-up", workflow="swipe-apply", started="")
    record.detail[file_steps.KEY] = [
        {**_step([7, 3], 5), "path": "two"}, _step([10, 5], 20)]
    assert list(file_steps.since(record, (10, 5), (11, 20))) == ["one"]


def test_a_path_no_file_can_have_is_no_step_and_stops_no_write(cfg):
    record = session.SessionRecord(session_id="made-up", workflow="swipe-apply", started="")
    ran = []
    with file_steps.noted(cfg, record, "/made\0up"):
        ran.append(1)
    assert ran and file_steps.KEY not in record.detail


def test_a_record_is_given_the_time_its_last_step_names(cfg, tmp_path):
    """A whole two seconds, which every volume keeps as it was given."""
    record = session.SessionRecord(session_id="made-up", workflow="swipe-apply", started="")
    at = session.write_record(record, cfg)
    file, beside = tmp_path / "one.flac", tmp_path / "two.json"
    for data in (b"one", b"three"):
        stood = at.stat()
        with file_steps.noted(cfg, record, file, beside, tmp_path / "not written"):
            file.write_bytes(data)
            beside.write_bytes(data)
        steps = session.read_record("made-up", cfg).detail[file_steps.KEY][-2:]
        assert [one["path"] for one in steps] == [str(file), str(beside)]
        for one in steps:
            assert one["record"] == [stood.st_size, stood.st_mtime_ns]
            assert one["given"] == at.stat().st_mtime_ns and one["given"] % 2_000_000_000 == 0
            assert 0 <= time.time_ns() - one["given"] < 60_000_000_000
