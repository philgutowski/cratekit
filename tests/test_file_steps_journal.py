"""R-3013: the journal of the verbs that keep no session record, and what the check takes from it.

Each verb's own suite drives it beside a rehearsal; this holds the journal itself: what it keeps,
for how long, and every step that vouches for nothing. D1 applies: every name is synthesized.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from cratekit.core import config, session
from cratekit.intake import file_steps
from tests._beside_a_rehearsal import assert_said_to_have_moved, judged, watched
from tests.test_landing import cfg as cfg  # noqa: PLC0414

MOVED = "rehearsal-library-moved"
DEFECT = "internal-error"


@pytest.fixture
def music(cfg) -> Path:
    folder = Path(cfg.library.root) / cfg.library.music_dir
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "One.flac").write_bytes(b"one")
    (folder / "Two.flac").write_bytes(b"two")
    return folder


def _journal(cfg) -> Path:
    return config.state_path(file_steps.STATE_KEY, cfg)


def _bring(cfg, path: Path, target: Path) -> Path:
    with file_steps.brought(cfg, path, target):
        path.rename(target)
    return target


def _said(before) -> str | None:
    cause = judged(before)
    return cause and cause.reason


def _put(cfg, *lines: str) -> None:
    _journal(cfg).parent.mkdir(parents=True, exist_ok=True)
    _journal(cfg).write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")


def _line(path: Path, *, at: datetime | None = None, before=None, after=None) -> str:
    at = at or datetime.now(timezone.utc)
    return json.dumps({"at": at.isoformat(), "path": str(path), "before": before, "after": after})


def _at(path: Path) -> list[int]:
    found = os.lstat(path)
    return [found.st_size, found.st_mtime_ns, found.st_ino]


def test_a_verb_with_no_record_notes_in_the_journal_and_opens_no_session(cfg, music):
    before = watched(cfg)
    with file_steps.noting(cfg)(music / "One.flac"):
        (music / "One.flac").write_bytes(b"one, tagged")
    (step,) = file_steps.journal(cfg)
    assert step[1][0] == 3 and step[2][0] == 11
    assert session.records(cfg) == () and not session.log_dir(cfg).exists()
    assert not _journal(cfg).is_relative_to(config.library_state_dir(cfg))
    assert_said_to_have_moved(before, music / "One.flac")


def test_a_file_brought_is_followed_from_nothing_and_its_leaving_with_it(cfg, music):
    before = watched(cfg)
    target = _bring(cfg, music / "One.flac", music / "New.flac")
    assert [(one[1] is None, one[2] is None) for one in file_steps.journal(cfg)] == [(False, True), (True, False)]
    assert_said_to_have_moved(before, target)


@pytest.mark.parametrize("to", ["the folder", "a folder in it", "a new one, gone too", "another watched"])
def test_a_file_brought_that_goes_with_nothing_noted_is_the_defect(cfg, music, tmp_path, to):
    """Neither listing holds it, so only its notes say that it was ever there."""
    other = tmp_path / "other"
    other.mkdir()
    folder = {"the folder": music, "another watched": other}.get(to, music / "batch")
    if to == "a folder in it":
        folder.mkdir()
    before = watched(cfg, other)
    folder.mkdir(exist_ok=True)
    target = _bring(cfg, music / "One.flac", folder / "New.flac")
    assert _said(before) == MOVED
    target.rename(tmp_path / "by hand.flac")
    if to == "a new one, gone too":
        folder.rmdir()
    assert _said(before) == DEFECT
    assert f"the live folder {other if to == 'another watched' else music}" in judged(before).message


@pytest.mark.parametrize("taken", ["by a verb", "by hand"])
def test_two_files_brought_to_one_name_are_each_answered_for(cfg, music, tmp_path, taken):
    before = watched(cfg)
    target = _bring(cfg, music / "One.flac", music / "New.flac")
    if taken == "by a verb":
        with file_steps.noted(cfg, None, target):
            target.unlink()
    else:
        target.rename(tmp_path / "by hand.flac")
    _bring(cfg, music / "Two.flac", target)
    assert _said(before) == (MOVED if taken == "by a verb" else DEFECT)


def test_a_file_brought_and_taken_on_by_a_verb_is_followed_with_the_file_macos_makes(cfg, music):
    before = watched(cfg)
    with file_steps.brought(cfg, music / "One.flac", music / "New.flac"):
        (music / "One.flac").rename(music / "New.flac")
        (music / "._New.flac").write_bytes(b"beside")
    with file_steps.noted(cfg, None, music / "New.flac"):
        (music / "New.flac").unlink()
        (music / "._New.flac").unlink()
    assert _said(before) == MOVED


def test_the_file_macos_makes_beside_one_brought_is_the_defect_when_it_goes_alone(cfg, music):
    before = watched(cfg)
    with file_steps.brought(cfg, music / "One.flac", music / "New.flac"):
        (music / "One.flac").rename(music / "New.flac")
        (music / "._New.flac").write_bytes(b"beside")
    (music / "._New.flac").unlink()
    assert _said(before) == DEFECT


def test_a_verb_still_bringing_files_as_the_check_reads_is_no_defect(cfg, music, monkeypatch):
    """Two files on their way past the moment the folder was listed: one is there, one taken on."""
    from cratekit.intake import rehearsal

    before, read, more = watched(cfg), rehearsal._journal, []
    target = _bring(cfg, music / "One.flac", music / "New.flac")

    def reading(one):
        if not more:
            more.append(_bring(one, music / "Two.flac", music / "Later.flac"))
            found = read(one)
            _bring(one, target, music / "New again.flac")
            return found
        return read(one)

    monkeypatch.setattr(rehearsal, "_journal", reading)
    assert _said(before) == MOVED


def test_a_file_brought_and_written_again_by_a_verb_is_followed_through_both(cfg, music):
    before = watched(cfg)
    target = _bring(cfg, music / "One.flac", music / "New.flac")
    with file_steps.noted(cfg, None, target):
        target.write_bytes(b"one, tagged")
    assert_said_to_have_moved(before, target)


@pytest.mark.parametrize("own", ["written after", "another in its place", "written before it was brought"])
def test_a_write_of_the_rehearsals_own_to_a_file_brought_is_the_defect(cfg, music, own):
    before = watched(cfg)
    if own == "written before it was brought":
        (music / "One.flac").write_bytes(b"its own")
    target = _bring(cfg, music / "One.flac", music / "New.flac")
    if own == "written after":
        target.write_bytes(b"its own")
    elif own == "another in its place":
        target.unlink()
        target.write_bytes(b"one")
    assert _said(before) == DEFECT


def test_the_file_macos_makes_beside_a_new_name_is_brought_with_it_and_one_alone_is_nobodys(cfg, music):
    before = watched(cfg)
    with file_steps.brought(cfg, music / "One.flac", music / "New.flac"):
        (music / "One.flac").rename(music / "New.flac")
        (music / "._New.flac").write_bytes(b"beside")
    assert _said(before) == MOVED
    (music / "._Two.flac").write_bytes(b"its own")
    assert _said(before) == DEFECT


def test_the_file_beside_one_the_witness_never_listed_is_nobodys_when_it_leaves(cfg, music):
    (music / "._Ghost.flac").write_bytes(b"beside nothing")
    before = watched(cfg)
    (music / "._Ghost.flac").unlink()
    assert _said(before) == DEFECT


@pytest.mark.parametrize("held", ["what a verb brought", "a file of its own too", "a folder too", "nothing"])
def test_a_new_folder_is_another_verbs_only_where_all_in_it_is(cfg, music, held):
    before = watched(cfg)
    (music / "batch").mkdir()
    if held != "nothing":
        _bring(cfg, music / "One.flac", music / "batch" / "One.flac")
    if held == "a file of its own too":
        (music / "batch" / "its own.flac").write_bytes(b"its own")
    elif held == "a folder too":
        (music / "batch" / "deeper").mkdir()
    assert _said(before) == (MOVED if held == "what a verb brought" else DEFECT)


def test_a_file_brought_into_a_folder_nobody_watches_is_judged_by_what_is_in_it(cfg, music):
    from cratekit.intake import rehearsal

    (music / "batch").mkdir()
    before = rehearsal.witness(cfg, (music,))
    _bring(cfg, music / "One.flac", music / "batch" / "One.flac")
    assert _said(before) == MOVED
    (music / "batch" / "its own.flac").write_bytes(b"its own")
    assert _said(before) == DEFECT


def test_a_step_held_before_the_rehearsal_began_vouches_for_nothing(cfg, music):
    """The very file a verb brought and took away earlier, put back by the rehearsal's own body."""
    target = _bring(cfg, music / "One.flac", music / "New.flac")
    away = Path(cfg.library.root) / "away.flac"
    target.rename(away)
    before = watched(cfg)
    away.rename(target)
    assert _said(before) == DEFECT
    # The same step noted since does.
    target.rename(away)
    _bring(cfg, away, target)
    assert _said(before) == DEFECT, "a step like one held before is not told from it, so it stays the defect"


def test_a_journal_that_cannot_be_read_vouches_for_nothing_at_either_reading(cfg, music, monkeypatch):
    real = file_steps.journal
    monkeypatch.setattr(file_steps, "journal", lambda _cfg: None)
    unread = watched(cfg)
    monkeypatch.setattr(file_steps, "journal", real)
    read = watched(cfg)
    _bring(cfg, music / "One.flac", music / "New.flac")
    assert (_said(unread), _said(read)) == (DEFECT, MOVED)
    monkeypatch.setattr(file_steps, "journal", lambda _cfg: None)
    assert _said(read) == DEFECT


def test_an_unreadable_journal_reads_as_none_and_an_absent_one_as_empty(cfg, music):
    assert file_steps.journal(cfg) == ()
    _journal(cfg).mkdir(parents=True)
    assert file_steps.journal(cfg) is None


def test_a_line_cut_off_or_not_as_written_is_no_step_and_swallows_none_after_it(cfg, music):
    now = _at(music / "One.flac")
    _put(cfg, _line(music / "One.flac", before=now), '["a list"]', '{"path": "/x", "before": [["a"]], "after": null}',
         '{"path": "/x", "before": [Infinity], "after": null}', '{"path": "/x"}', _line(music / "Two.flac")[:30])
    with _journal(cfg).open("a", encoding="utf-8") as cut:
        cut.write('{"at": "20')
    with file_steps.noted(cfg, None, music / "Two.flac"):
        (music / "Two.flac").write_bytes(b"two, tagged")
    assert [(one[0].rsplit("/", 1)[-1].casefold(), one[2] and one[2][0]) for one in file_steps.journal(cfg)] == [
        ("one.flac", None), ("two.flac", 11)]


def test_lines_past_their_time_go_when_the_oldest_is_past_it_and_the_slack(cfg, music):
    now = datetime.now(timezone.utc)
    kept = now - file_steps.KEPT_FOR + timedelta(hours=1)
    past = now - file_steps.KEPT_FOR - timedelta(hours=1)
    slack = now - file_steps.KEPT_FOR - file_steps.SLACK

    def after(*ats) -> list[str]:
        _put(cfg, *(_line(Path(f"/music/{n}.flac"), at=at) for n, at in enumerate(ats)))
        with file_steps.noted(cfg, None, music / "One.flac"):
            (music / "One.flac").write_bytes(os.urandom(8))
        return [one[0].rsplit("/", 1)[-1].casefold() for one in file_steps.journal(cfg)]

    assert after(past, kept) == ["0.flac", "1.flac", "one.flac"], "rewritten before the slack is spent"
    assert after(slack - timedelta(hours=1), past, kept) == ["2.flac", "one.flac"]
    _put(cfg, "not a line", _line(Path("/music/9.flac"), at=kept))
    with file_steps.noted(cfg, None, music / "Two.flac"):
        (music / "Two.flac").write_bytes(b"again")
    assert "not a line" not in _journal(cfg).read_text(encoding="utf-8")
    assert len(file_steps.journal(cfg)) == 2


def test_a_step_that_cannot_be_journalled_stops_no_verb_and_vouches_for_nothing(cfg, music, monkeypatch, caplog):
    before = watched(cfg)

    def full(*_args, **_kwargs):
        raise OSError("no space left on device")

    monkeypatch.setattr(config, "atomic_write_bytes", full)
    with file_steps.noted(cfg, None, music / "One.flac"):
        (music / "One.flac").write_bytes(b"one, tagged")
    assert (music / "One.flac").read_bytes() == b"one, tagged" and "could not be noted" in caplog.text
    assert _said(before) == DEFECT


def test_a_write_that_raises_is_noted_and_its_error_stands(cfg, music):
    before = watched(cfg)
    with pytest.raises(KeyboardInterrupt), file_steps.noted(cfg, None, music / "One.flac"):
        (music / "One.flac").write_bytes(b"one, tagged")
        raise KeyboardInterrupt
    assert _said(before) == MOVED


def test_a_body_that_changed_nothing_notes_nothing(cfg, music):
    with file_steps.brought(cfg, music / "One.flac", music / "New.flac"):
        pass
    assert file_steps.journal(cfg) == () and not _journal(cfg).exists()
