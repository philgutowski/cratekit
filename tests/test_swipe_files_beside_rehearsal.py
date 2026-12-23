"""R-2987, R-3000, R-3013: a genre, an energy band or an earlier dislike the swipe service finishes beside a
rehearsal that watches the music folders is never said to be the rehearsal's own write.

Driven through the real service, a phone's answers and its Approve, on U1024's banded library,
beside ``crate repair numbers --rehearse``. A file the rehearsal's own body wrote, the very file
the service wrote included, stays the defect. ``crate tag set``, and ``crate tag second`` and
``crate name apply``, which keep no session record, beside it are read the same way;
every other verb's own suite drives it through ``tests/_beside_a_rehearsal.py``. D1 applies: every name is synthesized.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import types
from contextlib import closing
from pathlib import Path

import pytest

from cratekit.core import session, tags
from cratekit.core.exit_codes import ExitCode, Remedy
from cratekit.deletion import run as deletion_run
from cratekit.deletion import stores
from cratekit.intake import file_steps, rehearsal
from cratekit.swipe import answers
from cratekit.swipe import apply as engine
from cratekit.tagging import second_cli
from tests.cli_drive import drive
from tests.test_genre_favorites import AFRO, DEEP
from tests.test_session_ack_by_session import _backed_up
from tests.test_swipe_apply import _file, _rows, _states, _trashed
from tests.test_swipe_apply import on as on  # noqa: PLC0414
from tests.test_swipe_apply_energy import banded as banded  # noqa: PLC0414
from tests.test_swipe_apply_genres import silence as silence  # noqa: PLC0414
from tests.test_swipe_approve import _approve, _shown
from tests.test_swipe_auto_apply import (
    FOUR_DAYS,
    _app,
    _commit,
    _judged,
    _pair,
    _said_as_moved,
    _said_as_the_defect,
    _send,
    _watched,
)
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

#: What each answer writes on the row's file.
WRITES = {
    "genre": ("genre", AFRO.display), "energy": ("energy", "high"), "peak": ("energy", "peak"),
}


@pytest.fixture
def phone(banded):
    """The library, and what sends a phone's answers and approves them, as another process would."""
    cfg, _ids = banded
    _backed_up(cfg, files=FOUR_DAYS, database=FOUR_DAYS)
    session.ack_path(cfg).unlink(missing_ok=True)
    session.record_acknowledgment(cfg, decided_by="app")
    app = _app(cfg)
    named, token = _pair(app)
    sent: list[tuple] = []

    def approving(status: int = 200) -> None:
        reply = _approve(app, token, _shown(app, token)["digest"])
        assert reply.status == status, reply.body

    def sending(*rows: tuple, folder: str = "Music", status: int = 200) -> None:
        _send(app, cfg, named, token, *rows, start=len(sent), folder=folder)
        sent.extend(rows)
        approving(status)

    sending.again = approving
    return cfg, sending


def _music(cfg) -> Path:
    return _file(cfg, "1").parent


def _alone_moved(cause, folder: Path) -> None:
    """The folder moved and the database did not."""
    assert cause.reason == "rehearsal-library-moved", cause.message
    assert cause.code is ExitCode.EXTERNAL_WRITER and cause.remediation.remedy is Remedy.PLAN_AGAIN
    assert cause.detail["changed"] == [f"the live folder {folder}"]
    assert cause.message.startswith(f"the live folder {folder} moved while the rehearsal ran, so")
    assert "plan again" in cause.message and "a rehearsal changed" not in cause.message


def _stray(cfg, which: str, row: str = "1") -> None:
    """What the rehearsal's own body does to the live folder, which it must never touch."""
    if which == "another file":
        assert tags.write_tags(_file(cfg, "2"), {"energylevel": 9})
    elif which == "a new file":
        (_music(cfg) / "new.flac").write_bytes(b"audio")
    elif which == "the same file":
        assert tags.write_tags(_file(cfg, row), {"label": "a made up label"})


@pytest.mark.parametrize("stray", ["none", "another file", "a new file", "the same file before", "the same file after"])
@pytest.mark.parametrize("kind", sorted(WRITES))
def test_a_file_the_service_rewrote_beside_a_shipped_rehearsal_is_said_as_a_library_that_moved(
        phone, offline, monkeypatch, kind, stray):
    from cratekit.write import numbers

    cfg, sending = phone
    verb = ["repair", "numbers", "--rehearse"]
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute("UPDATE djmdSongPlaylist SET TrackNo = TrackNo + 5 WHERE ContentID = '3'")
        conn.commit()
    opened, written, sent = rehearsal.open_area, numbers.apply, []
    audio = _file(cfg, "1").read_bytes()

    def beside(*args, **kwargs):
        area = opened(*args, **kwargs)
        if not sent:
            sent.append(1)
            if stray == "the same file before":
                _stray(cfg, "the same file")
            # The service is another process: it acts outside the rehearsal's redirection.
            sending(("1", *WRITES[kind]))
        return area

    def stepping_out(*args, **kwargs):
        _stray(cfg, stray.removesuffix(" after"))
        return written(*args, **kwargs)

    monkeypatch.setattr(rehearsal, "open_area", beside)
    monkeypatch.setattr(numbers, "apply", stepping_out)
    code, out = drive(verb)
    assert sent and _file(cfg, "1").read_bytes() != audio
    assert _states(cfg)["1"][0] == str(answers.State.APPLIED)
    assert code != int(ExitCode.OK) and not list(rehearsal.local_root().glob("*.json"))
    message, music = out["cause"]["message"], _music(cfg)
    if stray != "none":
        assert out["cause"]["reason"] == "internal-error", message
        assert f"a rehearsal changed the live folder {music}, which" in message
        return
    assert out["cause"]["reason"] == "rehearsal-library-moved", message
    assert code == int(ExitCode.EXTERNAL_WRITER)
    assert f"{cfg.library.db_path} and the live folder {music} moved while the rehearsal ran" in message
    assert "a rehearsal changed" not in message and "plan again" in message
    # Planned again, as it says, it rehearses.
    code, out = drive(verb)
    assert code == int(ExitCode.OK), out


def test_a_hand_mark_written_alone_is_said_as_a_folder_that_moved(phone, offline):
    """The genre the row and its file carry already: the file takes the mark, the database nothing."""
    cfg, sending = phone
    before = _watched(cfg)
    sending(("1", "genre", DEEP.display))
    assert tags.read_tag(_file(cfg, "1"), "genrehand")
    _alone_moved(_judged(before), _music(cfg))
    _stray(cfg, "another file")
    _said_as_the_defect(_judged(before), cfg, _music(cfg), beside=False)


def test_two_passes_over_one_file_are_followed_one_after_the_other(phone, offline):
    cfg, sending = phone
    before = _watched(cfg)
    sending(("1", "genre", DEEP.display), ("2", "energy", "high"))
    between = _watched(cfg)
    sending(("1", "energy", "peak"))
    _said_as_moved(_judged(before), cfg, _music(cfg))
    _said_as_moved(_judged(between), cfg, _music(cfg))


def test_a_write_of_the_rehearsals_own_between_two_passes_is_the_defect(phone, offline):
    cfg, sending = phone
    before = _watched(cfg)
    sending(("1", "genre", DEEP.display))
    _stray(cfg, "the same file")
    sending(("1", "energy", "peak"))
    _said_as_the_defect(_judged(before), cfg, _music(cfg))


def _notes_taken_out(cfg) -> None:
    for one in session.log_dir(cfg).glob("*.json"):
        body = json.loads(one.read_text())
        body["detail"].pop(file_steps.KEY, None)
        one.write_text(json.dumps(body))


@pytest.mark.parametrize("answer", [("genre", AFRO.display), ("genre", DEEP.display), ("dislike",)],
                         ids=["a genre", "a mark alone", "a dislike"])
def test_a_file_no_record_names_a_step_on_stays_the_defect(phone, offline, answer):
    """The database moved or not; a removed row's file alone is named by its removal too."""
    cfg, sending = phone
    before = _watched(cfg)
    sending(("1", *answer))
    _notes_taken_out(cfg)
    if answer == ("dislike",):
        _said_as_moved(_judged(before), cfg, _music(cfg))
    else:
        _said_as_the_defect(_judged(before), cfg, _music(cfg), beside=answer[1] != DEEP.display)


# Another verb beside the rehearsal (R-3000)


def _set(row: str = "1") -> None:
    code, out, _refused = acts(["tag", "set", AFRO.display, "--row", row], SET_GATE)
    assert code == int(ExitCode.OK), out


@pytest.mark.parametrize("stray", ["none", "another file", "a new file", "the same file before", "the same file after"])
def test_a_tag_set_beside_a_shipped_rehearsal_is_said_as_a_library_that_moved(
        phone, offline, monkeypatch, stray):
    from cratekit.write import numbers

    cfg, _sending = phone
    verb = ["repair", "numbers", "--rehearse"]
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute("UPDATE djmdSongPlaylist SET TrackNo = TrackNo + 5 WHERE ContentID = '3'")
        conn.commit()
    opened, written, sent = rehearsal.open_area, numbers.apply, []

    def beside(*args, **kwargs):
        area = opened(*args, **kwargs)
        if not sent:
            sent.append(1)
            if stray == "the same file before":
                _stray(cfg, "the same file")
            # Another process sets the genre: both its acts, outside the rehearsal's redirection.
            _set()
        return area

    def stepping_out(*args, **kwargs):
        if rehearsal.running():
            _stray(cfg, stray.removesuffix(" after"))
        return written(*args, **kwargs)

    monkeypatch.setattr(rehearsal, "open_area", beside)
    monkeypatch.setattr(numbers, "apply", stepping_out)
    code, out = drive(verb)
    message, music = out["cause"]["message"], _music(cfg)
    assert tags.read_tag(_file(cfg, "1"), "genre") == AFRO.display
    assert code != int(ExitCode.OK) and out["cause"]["reason"] == (
        "rehearsal-library-moved" if stray == "none" else "internal-error"), message
    if stray == "none":
        assert f"{cfg.library.db_path} and the live folder {music} moved while the rehearsal ran" in message
        assert "a rehearsal changed" not in message and "plan again" in message
        code, out = drive(verb)
        assert code == int(ExitCode.OK), out
    else:
        assert f"a rehearsal changed the live folder {music}, which" in message


def test_a_tag_set_and_a_pass_over_one_file_are_followed_one_after_the_other(phone, offline):
    cfg, sending = phone
    before = _watched(cfg)
    _set()
    between = _watched(cfg)
    sending(("1", "energy", "high"))
    _said_as_moved(_judged(before), cfg, _music(cfg))
    _said_as_moved(_judged(between), cfg, _music(cfg))


def test_a_tag_set_no_record_names_a_step_on_stays_the_defect(phone, offline):
    cfg, _sending = phone
    before = _watched(cfg)
    _set()
    _notes_taken_out(cfg)
    _said_as_the_defect(_judged(before), cfg, _music(cfg))


# A verb that keeps no session record, or brings a file to a new name (R-3013)


def _second(cfg) -> tuple[Path, Path]:
    """``crate tag second`` on the first row: its file, before and after."""
    code, out, _refused = acts(["tag", "second", AFRO.display, "--row", "1"], second_cli.CONFIRM_GATE)
    assert code == int(ExitCode.OK), out
    assert tags.read_tag(_file(cfg, "1"), "secondgenre") == AFRO.display
    return _file(cfg, "1"), _file(cfg, "1")


def _loose(cfg) -> Path:
    """A file no row references, whose name ``crate name apply`` rewrites, in a folder of its own."""
    folder = _music(cfg) / "wave"
    folder.mkdir()
    shutil.copy2(_file(cfg, "2"), folder / "1A - 124 - Cola.flac")
    assert tags.write_tags(folder / "1A - 124 - Cola.flac", {"title": "1A - 124 - Cola"})
    return folder / "1A - 124 - Cola.flac"


def _renamed(cfg) -> tuple[Path, Path]:
    """``crate name apply`` over that folder: its file, before and after."""
    folder = _music(cfg) / "wave"
    code, out = drive(["-d", "name.apply.confirm=apply", "name", "apply", "--root", str(folder)])
    assert code == int(ExitCode.OK), out
    assert not (folder / "1A - 124 - Cola.flac").exists() and (folder / "01A - 124 - Cola.flac").is_file()
    return folder / "1A - 124 - Cola.flac", folder / "01A - 124 - Cola.flac"


STRAYS = ("none", "another file", "a new file", "the same file before", "the same file after",
          "the same file gone after")


@pytest.mark.parametrize("stray", STRAYS)
@pytest.mark.parametrize("verb", ["tag second", "name apply"])
def test_a_verb_that_keeps_no_record_beside_a_shipped_rehearsal_is_said_as_a_library_that_moved(
        phone, offline, monkeypatch, verb, stray):
    from cratekit.write import numbers

    cfg, _sending = phone
    act, file = (_second, _file(cfg, "1")) if verb == "tag second" else (_renamed, _loose(cfg))
    folder, rehearse = file.parent, ["repair", "numbers", "--rehearse"]
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute("UPDATE djmdSongPlaylist SET TrackNo = TrackNo + 5 WHERE ContentID = '3'")
        conn.commit()
    opened, written, sent = rehearsal.open_area, numbers.apply, []
    listed, logged = drive(["restore", "list"]), session.records(cfg)

    def beside(*args, **kwargs):
        area = opened(*args, **kwargs)
        if not sent:
            if stray == "the same file before":
                assert tags.write_tags(file, {"label": "a made up label"})
            # Another process runs the verb: both its acts, outside the rehearsal's redirection.
            sent.append(act(cfg)[1])
        return area

    def stepping_out(*args, **kwargs):
        if rehearsal.running():
            if stray == "another file":
                (folder / "of its own.txt").write_text("written again")
            elif stray == "a new file":
                (folder / "new.flac").write_bytes(b"audio")
            elif stray == "the same file after":
                assert tags.write_tags(sent[0], {"label": "a made up label"})
            elif stray == "the same file gone after":
                sent[0].unlink()
        return written(*args, **kwargs)

    (folder / "of its own.txt").write_text("before")
    monkeypatch.setattr(rehearsal, "open_area", beside)
    monkeypatch.setattr(numbers, "apply", stepping_out)
    code, out = drive(rehearse)
    message = out["cause"]["message"]
    assert sent and out["cause"]["reason"] == (
        "rehearsal-library-moved" if stray == "none" else "internal-error"), message
    # Nothing new to restore, by either answer.
    assert session.records(cfg) == logged
    assert _restorable(drive(["restore", "list"])) == _restorable(listed)
    if stray != "none":
        said, _rest = message.split(", which rehearsal code must never")
        assert said.startswith("a rehearsal changed the live folder ") and said.endswith(str(folder))
        return
    assert code == int(ExitCode.EXTERNAL_WRITER)
    assert f"the live folder {folder} moved while the rehearsal ran, so" in message
    assert "a rehearsal changed" not in message and "plan again" in message
    code, out = drive(rehearse)
    assert code == int(ExitCode.OK), out


def _restorable(answer: tuple[int, dict]) -> tuple:
    code, out = answer
    return code, out["outcome"], out["data"]


def test_a_write_with_no_record_and_one_with_one_over_a_file_are_followed_one_after_the_other(
        phone, offline):
    cfg, _sending = phone
    before = _watched(cfg)
    _second(cfg)
    between = _watched(cfg)
    _set()
    _said_as_moved(_judged(before), cfg, _music(cfg))
    _said_as_moved(_judged(between), cfg, _music(cfg))


def test_a_rehearsals_own_body_that_writes_or_brings_a_file_notes_nothing_and_is_the_defect(
        phone, offline, tmp_path):
    """The verbs' own writers run inside a rehearsal's redirection, on the library's own files."""
    from cratekit.tagging import second

    cfg, _sending = phone
    loose, before = _loose(cfg), _watched(cfg)
    item = second.Item(content_id="1", path=str(_file(cfg, "1")), genre=DEEP.display, current="",
                       wanted=AFRO.display, action=second.WRITE)
    plan = second.SecondPlan(genre=AFRO.display, items=(item,), counts={})
    area = types.SimpleNamespace(local=tmp_path, cfg=cfg)
    with rehearsal.redirected(area):
        assert second.apply(plan, noting=file_steps.noting(cfg)).read_back == 1
        with file_steps.brought(cfg, loose, loose.with_name("brought.flac")):
            loose.rename(loose.with_name("brought.flac"))
        assert file_steps.journal(cfg) == ()
    assert file_steps.journal(cfg) == ()
    cause = _judged(before)
    assert cause.reason == "internal-error", cause.message
    for folder in (_music(cfg), loose.parent):
        assert f"the live folder {folder}" in cause.message


def test_a_rehearsal_whose_own_body_writes_the_file_half_is_the_defect_and_notes_nothing(
        phone, offline, monkeypatch):
    """``crate tag set --rehearse`` made to write the library's own file, its guard taken away."""
    from cratekit.tagging import file_half, genre_set

    cfg, _sending = phone
    real, written = genre_set.apply_set, []

    def with_files(area_cfg, *args, **kwargs):
        assert rehearsal.running()
        done = real(area_cfg, *args, **{**kwargs, "files": True})
        written.extend(session.records(area_cfg))
        return done

    monkeypatch.setattr(file_half, "assert_free", lambda _count: None)
    monkeypatch.setattr(genre_set, "apply_set", with_files)
    code, out = drive(["tag", "set", AFRO.display, "--row", "1", "--rehearse"])
    assert tags.read_tag(_file(cfg, "1"), "genre") == AFRO.display
    assert code != int(ExitCode.OK) and out["cause"]["reason"] == "internal-error", out["cause"]
    assert f"a rehearsal changed the live folder {_music(cfg)}, which" in out["cause"]["message"]
    assert written and file_steps.taken([*written, *session.records(cfg)]) == {}


# A dislike whose row left before the rehearsal began


def _stopped(monkeypatch, sending, *rows: str) -> None:
    """A pass that took each row out and stopped before its file."""
    real = deletion_run.finish_removed

    def stops(*_args, **_kwargs):
        raise RuntimeError("stopped part way")

    monkeypatch.setattr(deletion_run, "finish_removed", stops)
    sending(*((row, "dislike") for row in rows or ("1",)), status=409)
    monkeypatch.setattr(deletion_run, "finish_removed", real)


@pytest.mark.parametrize("stray", ["none", "another file", "the same file"])
def test_a_dislike_a_later_pass_finishes_is_said_as_a_folder_that_moved(
        phone, tmp_path, offline, monkeypatch, stray):
    cfg, sending = phone
    _stopped(monkeypatch, sending)
    assert "1" not in _rows(cfg) and _file(cfg, "1").exists()
    before, logged = _watched(cfg), {one.session_id for one in session.records(cfg)}
    _stray(cfg, stray)
    sending.again()
    assert not _file(cfg, "1").exists() and len(_trashed(tmp_path, cfg, "1")) == 1
    assert {one.session_id for one in session.records(cfg)} == logged, "no session of its own"
    if stray == "none":
        _alone_moved(_judged(before), _music(cfg))
    else:
        _said_as_the_defect(_judged(before), cfg, _music(cfg), beside=False)


@pytest.mark.parametrize("stray", ["none", "another file"])
def test_a_witness_taken_once_the_row_left_and_before_its_file_did_reads_it_as_moved(
        phone, offline, monkeypatch, stray):
    """The card's own measurement: inside the service's pass, between the removal and the file."""
    cfg, sending = phone
    real, taken = deletion_run.finish_removed, []

    def witnessed(*args, **kwargs):
        taken.append(_watched(cfg))
        return real(*args, **kwargs)

    monkeypatch.setattr(deletion_run, "finish_removed", witnessed)
    sending(("1", "dislike"))
    _stray(cfg, stray)
    assert not _file(cfg, "1").exists()
    (before,) = taken
    if stray == "none":
        _alone_moved(_judged(before), _music(cfg))
    else:
        _said_as_the_defect(_judged(before), cfg, _music(cfg), beside=False)


def test_a_file_finished_before_the_rehearsal_and_landed_again_is_not_the_passs(phone, offline, monkeypatch):
    """The step names the path, and what went from it in the rehearsal's time is another file."""
    cfg, sending = phone
    audio = _file(cfg, "1").read_bytes()
    _stopped(monkeypatch, sending)
    sending.again()
    _file(cfg, "1").write_bytes(audio)
    before = _watched(cfg)
    sending(("2", "genre", DEEP.display))
    _alone_moved(_judged(before), _music(cfg))
    _file(cfg, "1").unlink()
    _said_as_the_defect(_judged(before), cfg, _music(cfg), beside=False)


def test_the_file_macos_keeps_beside_a_finished_track_leaves_with_it(phone, offline, monkeypatch):
    cfg, sending = phone
    mine, other = (_file(cfg, row).with_name(f"._track {row}.flac") for row in ("1", "2"))
    for one in (mine, other):
        one.write_bytes(b"attributes")
    _stopped(monkeypatch, sending)
    before = _watched(cfg)
    sending.again()
    mine.unlink()
    _alone_moved(_judged(before), _music(cfg))
    other.unlink()
    _said_as_the_defect(_judged(before), cfg, _music(cfg), beside=False)


@pytest.mark.parametrize("stray", ["none", "another file", "a new file", "a folder in it remade"])
def test_a_folder_nobody_watches_is_judged_by_what_left_and_what_was_rewritten_in_it(
        phone, tmp_path, offline, stray):
    """As a landing watches the year: one file of a batch disliked and the genre of another chosen."""
    cfg, sending = phone
    music = _music(cfg)
    held = music / "Made Up"
    held.mkdir()
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        for row in ("1", "2", "3"):
            at = held / f"track {row}.flac"
            _file(cfg, row).rename(at)
            conn.execute("UPDATE djmdContent SET FolderPath = ? WHERE ID = ?", (str(at), row))
        conn.commit()
    (held / "Deeper").mkdir()
    os.utime(held, ns=(1, 1))
    before = rehearsal.witness(cfg, (music,))
    sending(("1", "dislike"), ("2", "genre", AFRO.display), folder="Music/Made Up")
    assert not (held / "track 1.flac").exists()
    assert tags.read_tag(held / "track 2.flac", "genre") == AFRO.display
    if stray == "another file":
        assert tags.write_tags(held / "track 3.flac", {"energylevel": 9})
    elif stray == "a new file":
        (held / "new.flac").write_bytes(b"audio")
    elif stray == "a folder in it remade":
        (held / "Deeper").rename(tmp_path / "aside")
        (held / "Deeper").mkdir()
    if stray == "none":
        _said_as_moved(_judged(before), cfg, music)
    else:
        _said_as_the_defect(_judged(before), cfg, music)


def _unfinished(monkeypatch, cfg, row: str) -> None:
    """The Trash refuses the file of ``row`` and takes any other."""
    real = deletion_run._moved_to_trash

    def refuses(resolved, *, home):
        return "a made up refusal" if Path(resolved) == _file(cfg, row) else real(resolved, home=home)

    monkeypatch.setattr(deletion_run, "_moved_to_trash", refuses)


def test_a_removal_a_later_pass_adds_to_names_its_rows_files_no_more(phone, offline, monkeypatch):
    """Two rows left before the rehearsal; the pass finishes one file and the Trash refuses the
    other, which stays, and the database moves by a genre. That other file, gone, is nobody's."""
    cfg, sending = phone
    _stopped(monkeypatch, sending, "1", "2")
    before = _watched(cfg)
    _unfinished(monkeypatch, cfg, "2")
    sending(("3", "genre", AFRO.display))
    assert not _file(cfg, "1").exists() and _file(cfg, "2").exists()
    _said_as_moved(_judged(before), cfg, _music(cfg))
    _file(cfg, "2").unlink()
    _said_as_the_defect(_judged(before), cfg, _music(cfg))


def test_a_file_landed_where_a_finished_one_was_is_not_the_removals(phone, offline, monkeypatch):
    """Nor is the file macOS keeps beside it, with a pass adding to the same record meanwhile."""
    cfg, sending = phone
    _stopped(monkeypatch, sending, "1", "2")
    _unfinished(monkeypatch, cfg, "2")
    sending.again()
    assert not _file(cfg, "1").exists()
    beside = _file(cfg, "1").with_name("._track 1.flac")
    for one in (_file(cfg, "1"), beside):
        one.write_bytes(b"landed again")
    before = _watched(cfg)
    (record,) = [one for one in session.records(cfg) if one.workflow == engine.WORKFLOW]
    with file_steps.noted(cfg, record, _file(cfg, "2")):
        _file(cfg, "2").unlink()
    _alone_moved(_judged(before), _music(cfg))
    beside.unlink()
    _said_as_the_defect(_judged(before), cfg, _music(cfg), beside=False)
    _commit(cfg)
    _file(cfg, "1").unlink()
    _said_as_the_defect(_judged(before), cfg, _music(cfg))


# The notes


def test_a_note_that_cannot_be_written_stops_no_pass(phone, tmp_path, offline, monkeypatch):
    cfg, sending = phone

    def refuses(*_args, **_kwargs):
        raise OSError("the log is full")

    monkeypatch.setattr(
        file_steps, "session", types.SimpleNamespace(write_record=refuses, read_record=refuses))
    sending(("1", "dislike"), ("2", "genre", AFRO.display), ("3", "energy", "high"))
    assert {state for state, _why in _states(cfg).values()} == {str(answers.State.APPLIED)}
    assert len(_trashed(tmp_path, cfg, "1")) == 1
    assert tags.read_tag(_file(cfg, "2"), "genre") == AFRO.display


def test_a_file_put_back_from_the_trash_is_noted_as_going_nowhere(phone, offline, monkeypatch):
    """The move is undone where its tombstone cannot be written, so a step out would be false."""
    cfg, sending = phone

    def refuses(*_args, **_kwargs):
        raise OSError("no room for the tombstone")

    monkeypatch.setattr(stores, "record_tombstone", refuses)
    sending(("1", "dislike"), status=409)
    assert _file(cfg, "1").exists()
    assert file_steps.taken(session.records(cfg)) == {}


def test_a_step_is_noted_as_the_file_was_and_as_it_is(cfg, tmp_path):
    """The record on disk says it as soon as the body is over, one that changed nothing says none."""
    cfg_log = session.log_dir(cfg)
    cfg_log.mkdir(parents=True, exist_ok=True)
    record = session.SessionRecord(session_id="made-up", workflow=engine.WORKFLOW, started="")
    file = tmp_path / "Caf\u0065\u0301.flac"
    file.write_bytes(b"one")
    was = file.lstat()
    with file_steps.noted(cfg, record, file):
        file.read_bytes()
    assert file_steps.KEY not in record.detail
    with file_steps.noted(cfg, record, file):
        file.write_bytes(b"three")
    now = file.lstat()
    with file_steps.noted(cfg, record, file):
        file.unlink()
    read = session.read_record("made-up", cfg)
    assert file_steps.taken([read]) == {f"{tmp_path}/Caf\u00e9.flac": {
        (was.st_size, was.st_mtime_ns, was.st_ino): (now.st_size, now.st_mtime_ns, now.st_ino),
        (now.st_size, now.st_mtime_ns, now.st_ino): None,
    }}


def test_a_write_interrupted_after_its_save_is_noted_and_the_interrupt_stands(cfg, tmp_path):
    session.log_dir(cfg).mkdir(parents=True, exist_ok=True)
    record = session.SessionRecord(session_id="made-up", workflow="tag-set", started="")
    file = tmp_path / "one.flac"
    file.write_bytes(b"one")
    with pytest.raises(KeyboardInterrupt), file_steps.noting(cfg, record)(file):
        file.write_bytes(b"three")
        raise KeyboardInterrupt
    (step,) = file_steps.taken([session.read_record("made-up", cfg)]).values()
    assert [one[0] for one in step.values()] == [5]


def test_a_rehearsals_own_body_notes_nothing(phone, offline):
    """Were one to write the live library as the pass does, no record would vouch for it."""
    cfg, sending = phone
    before = _watched(cfg)
    area = rehearsal.open_area(cfg, "made-up-run")
    record = session.SessionRecord(session_id="made-up", workflow=engine.WORKFLOW, started="")
    with rehearsal.redirected(area), file_steps.noted(cfg, record, _file(cfg, "1")):
        _stray(cfg, "the same file")
    assert file_steps.KEY not in record.detail
    sending(("2", "genre", AFRO.display))
    _said_as_the_defect(_judged(before), cfg, _music(cfg))


def test_a_file_that_cannot_be_read_is_noted_as_one_no_listing_holds(cfg, tmp_path, monkeypatch):
    record = session.SessionRecord(session_id="made-up", workflow=engine.WORKFLOW, started="")
    session.log_dir(cfg).mkdir(parents=True, exist_ok=True)
    file = tmp_path / "one.flac"
    file.write_bytes(b"one")
    was = file.lstat()

    def refuses(path):
        raise PermissionError(path)

    with monkeypatch.context() as patched, file_steps.noted(cfg, record, file):
        patched.setattr(file_steps.os, "lstat", refuses)
    entry = ("one.flac", was.st_size, was.st_mtime_ns, was.st_ino, False)
    swiped = rehearsal._Swiped(steps=file_steps.taken([record]))
    assert swiped.steps and not swiped.led(str(file), entry, None)


def test_the_database_that_moved_beside_a_rewritten_file_is_named_too(phone, offline):
    cfg, sending = phone
    before = _watched(cfg)
    sending(("1", "genre", DEEP.display))
    _commit(cfg)
    _said_as_moved(_judged(before), cfg, _music(cfg))
