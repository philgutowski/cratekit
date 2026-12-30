"""U999: a Vocals or No vocals answer on the phone outranks the model and sets the ``vox`` My Tag.

Two halves, each on a disposable database. ``metadata mytags-vocals`` reads
the hand answer before the score, on the metadata suite's voiced row; ``swipe
apply`` plans each waiting vocals answer into its one plan and gate, on the
swipe apply suite's library. The model's score in the file is never written.
D1 applies."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from cratekit.core import locations, rb_writer, session, tags
from cratekit.core.exit_codes import ExitCode
from cratekit.swipe import answers, apply_cli, energies, genres, left, plan, service, store, vocals
from cratekit.swipe import apply as engine
from cratekit.vocals import mytags
from cratekit.write import metadata_cli, row_baseline, vox_tag
from tests.cli_drive import drive
from tests.test_genre_favorites import DEEP, _closed
from tests.test_metadata_cli import ready as ready  # noqa: PLC0414
from tests.test_metadata_cli import silence as silence  # noqa: PLC0414
from tests.test_metadata_cli import through_gate
from tests.test_swipe_apply import _answer, _file, _gated, _rows, _sized, _states, _trashed
from tests.test_swipe_apply import on as on  # noqa: PLC0414
from tests.test_swipe_plan import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_swipe_plan import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_swipe_plan import cfg as cfg  # noqa: PLC0414
from tests.test_swipe_plan import db as db  # noqa: PLC0414
from tests.test_swipe_plan import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_swipe_plan import library as library  # noqa: PLC0414
from tests.test_swipe_plan import offline as offline  # noqa: PLC0414
from tests.test_swipe_plan import titled as titled  # noqa: PLC0414
from tests.test_swipe_plan import tree as tree  # noqa: PLC0414

YES = metadata_cli.HAND_YES
NO = metadata_cli.HAND_NO


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _carried(db_path, content_id: str) -> set[str]:
    """The vocal My Tag values a row carries, read with SQL beside the code under test."""
    with closing(sqlite3.connect(db_path)) as conn:
        rows = conn.execute(
            "SELECT v.Name FROM djmdSongMyTag s JOIN djmdMyTag v ON v.ID = s.MyTagID "
            "JOIN djmdMyTag c ON c.ID = v.ParentID WHERE s.ContentID = ? AND c.Name = ? "
            "AND COALESCE(s.rb_local_deleted, 0) = 0",
            (content_id, metadata_cli.CATEGORY),
        )
        return {str(one[0]) for one in rows}


# The one answer: hand first, then the score


def test_a_hand_answer_outranks_the_score_and_gender_stays_the_models():
    values = metadata_cli.vocal_tag_values
    assert values(1, None, 12.0, YES) == ["vox"]
    assert values(None, "F", 12.0, YES) == ["vox", "female vox"]
    assert values(90, "M", 12.0, NO) == []
    # No hand answer, or one that is neither, is the score against the cut, as before.
    for hand in (None, "", "maybe", "YES"):
        assert values(11, "M", 12.0, hand) == []
        assert values(90, "M", 12.0, hand) == ["vox", "male vox"]


# metadata mytags-vocals reads the hand answer first


def _hand(ready, *rows: tuple[str, str], phone_time: str = "2026-12-01T10:00:0{index}Z",
          tag: str = "v", title: str = "voiced.flac") -> None:
    """Record vocals answers on the voiced row straight into the answers store, as ``swipe
    record`` would, dealt as the row is unless ``title`` says otherwise."""
    cfg, audio, _db = ready
    batch = [
        answers.Answer(
            phone="phone-a", answer_id=f"{tag}{index}", content_id=content_id,
            artist="", title=title, location=locations.location_url(audio),
            kind=answers.Kind.VOCALS, value=value,
            phone_time=answers.phone_instant(phone_time.format(index=index)),
        )
        for index, (content_id, value) in enumerate(rows)
    ]
    with store.open_store(cfg) as held:
        store.record(held, batch, now="2026-12-01T11:00:00Z")


def _decided() -> dict[str, str]:
    """Each row the plan of ``metadata mytags-vocals`` says a person decided, and how."""
    return {item["content_id"]: item["decided"] for item in _plan()["items"] if "decided" in item}


def _plan(expected: ExitCode = ExitCode.OK, *extra: str) -> dict:
    # ``--apply`` stops at its confirm gate (U1030); both acts drive it here.
    code, out = through_gate() if "--apply" in extra else drive(["metadata", "mytags-vocals", *extra])
    assert code == int(expected), out
    return out["data"]


def test_a_hand_no_on_a_high_score_is_never_tagged_and_the_screen_names_it(ready):
    cfg, audio, db_path = ready
    _hand(ready, ("3", NO))
    data = _plan()
    assert data["items"] == [{"content_id": "3", "values": [], "path": str(audio), "decided": NO}]
    assert data["totals"]["decided"] == 1
    before = _sha(audio)
    # A plan whose one item adds no value asks nothing at --apply (U1030).
    code, out = drive(["metadata", "mytags-vocals", "--apply"])
    assert code == int(ExitCode.OK), out
    applied = out["data"]
    assert applied["totals"]["written"] == 0
    assert _carried(db_path, "3") == set()
    assert _sha(audio) == before


def test_a_hand_yes_on_a_low_score_is_tagged_with_the_models_gender_and_a_rerun_changes_nothing(ready):
    cfg, audio, db_path = ready
    assert tags.write_tags(audio, {"voxlevel": 1})
    assert _plan()["items"] == []
    _hand(ready, ("3", YES))
    before = _sha(audio)
    applied = _plan(ExitCode.OK, "--apply")
    assert applied["items"] == [
        {"content_id": "3", "values": ["vox", "male vox"], "path": str(audio), "decided": YES}
    ]
    assert applied["totals"]["written"] == 2
    assert _carried(db_path, "3") == {"vox", "male vox"}
    again = _plan(ExitCode.OK, "--apply")
    assert again["totals"]["written"] == 0 and again["totals"]["already"] == 2
    assert _sha(audio) == before
    assert tags.read_vox_from_file(audio) == 1


def test_a_later_answer_replaces_an_earlier_one(ready):
    cfg, _audio, _db = ready
    _hand(ready, ("3", YES), ("3", NO))
    assert _decided() == {"3": NO}
    _hand(ready, ("3", YES), phone_time="2026-12-01T10:00:5{index}Z", tag="w")
    assert _decided() == {"3": YES}


def test_an_answer_about_a_row_no_longer_the_track_shown_is_not_read(ready):
    cfg, _audio, db_path = ready
    _hand(ready, ("3", YES), title="another title")
    assert _decided() == {}
    assert "decided" not in _plan(ExitCode.OK, "--apply")["items"][0]
    assert _carried(db_path, "3") == {"vox", "male vox"}


def test_an_answer_settled_as_of_no_effect_stands_for_nothing(ready):
    cfg, _audio, _db = ready
    _hand(ready, ("3", NO))
    with store.open_store(cfg) as held:
        (one,) = store.history(held)
        store.settle(held, [one.arrival], answers.State.NO_EFFECT, "already removed")
    assert _decided() == {}
    assert "3" in {item["content_id"] for item in _plan()["items"]}


def test_no_store_is_no_answers_and_none_is_made(ready):
    cfg, _audio, _db = ready
    path = store.store_path(cfg)
    assert not path.exists()
    assert mytags.hand_answers(cfg, None) == {}
    assert _plan()["totals"]["decided"] == 0
    assert not path.exists()


# swipe apply plans each waiting vocals answer in its one plan


def _vocals_batch(
    tmp_path, cfg, *rows: tuple[str, str, str], title: str = "track {}", first: int = 0
) -> str:
    """A batch of (row, kind, value) answers as the phone sends them, dealt as the row is.
    ``first`` numbers the answers of a later batch, since one sent twice is recorded once."""
    path = tmp_path / "vocals-batch.json"
    path.write_text(json.dumps({"version": answers.BATCH_VERSION, "answers": [
        {"phone": "phone-a", "id": f"b{index}", "content_id": content_id, "artist": "",
         "title": title.format(content_id),
         "location": f"{cfg.library.root}/Music/track {content_id}.flac",
         "kind": kind, **({"value": value} if value else {}),
         "phone_time": f"2026-12-01T10:00:0{index}Z"}
        for index, (content_id, kind, value) in enumerate(rows, start=first)
    ]}), encoding="utf-8")
    return str(path)


def _record(
    tmp_path, cfg, *rows: tuple[str, str, str], title: str = "track {}", first: int = 0
) -> None:
    code, out = drive(["swipe", "record", _vocals_batch(tmp_path, cfg, *rows, title=title, first=first)])
    assert code == int(ExitCode.OK), out


def _tag(db, content_id: str, *values: str) -> None:
    for value in values:
        rb_writer.add_my_tag(db, rb_writer.ensure_my_tag_value(db, metadata_cli.CATEGORY, value), content_id)
    db.session.commit()


def _library(tree, db, cfg, *tagged: tuple[str, str]) -> None:
    tree.playlist(DEEP, "Med", "1", "2", "3")
    for content_id, value in tagged:
        _tag(db, content_id, value)
    _closed(db)
    _sized(cfg)


def test_a_vocals_answer_is_applied_behind_the_one_gate_and_the_file_is_untouched(
    tree, db, on, tmp_path, offline
):
    cfg = on
    _library(tree, db, cfg)
    _record(tmp_path, cfg, ("1", "vocals", "yes"), ("2", "vocals", "no"))
    before = {row: _sha(_file(cfg, row)) for row in ("1", "2")}
    rows = _rows(cfg)
    refused = _gated()
    shown = refused["cause"]["detail"]["shown"]
    assert shown["vocals"] == [
        f" - track 1: {_file(cfg, '1')} (yes: vox)",
        f" - track 2: {_file(cfg, '2')} (no: no tag to add)",
    ], shown
    assert shown["rehearsal"]["rehearsed"] is True and shown["rehearsal"]["vocal tags added"] == 1
    code, out = _answer(refused)
    assert code == int(ExitCode.OK), out
    assert _carried(cfg.library.db_path, "1") == {"vox"}
    assert _carried(cfg.library.db_path, "2") == set()
    assert _states(cfg) == {"1": ("applied", ""), "2": ("applied", "")}
    assert {row: _sha(_file(cfg, row)) for row in ("1", "2")} == before
    assert _rows(cfg) == rows
    # The next pass has nothing waiting, and mytags-vocals adds nothing back.
    assert drive(["swipe", "apply"])[0] == int(ExitCode.OK)


def test_a_hand_yes_keeps_the_models_gender(tree, db, on, tmp_path, offline, monkeypatch):
    cfg = on
    _library(tree, db, cfg)
    monkeypatch.setattr(tags, "read_voxgender_from_file", lambda _path: "F")
    _record(tmp_path, cfg, ("1", "vocals", "yes"))
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert _carried(cfg.library.db_path, "1") == {"vox", "female vox"}


def _links(db_path, content_id: str) -> list[tuple[str, int]]:
    """Every vocal association row of one track, live or marked, with its marker, by SQL."""
    with closing(sqlite3.connect(db_path)) as conn:
        return sorted(
            (str(name), int(marker or 0))
            for name, marker in conn.execute(
                "SELECT v.Name, s.rb_local_deleted FROM djmdSongMyTag s "
                "JOIN djmdMyTag v ON v.ID = s.MyTagID WHERE s.ContentID = ?",
                (content_id,),
            )
        )


def test_a_hand_no_on_a_tagged_row_takes_every_vocal_tag_off_behind_the_one_gate(
    tree, db, on, tmp_path, offline
):
    """R-2277: a No takes vox and the gender off, rehearsed, read back, the file untouched."""
    cfg = on
    _library(tree, db, cfg, ("2", "vox"), ("2", "male vox"))
    _record(tmp_path, cfg, ("2", "vocals", "no"))
    before, rows = _sha(_file(cfg, "2")), _rows(cfg)
    refused = _gated()
    shown = refused["cause"]["detail"]["shown"]
    assert shown["vocals"] == [f" - track 2: {_file(cfg, '2')} (no: takes off vox, male vox)"], shown
    assert shown["vocals left"] == [], shown
    assert shown["rehearsal"]["rehearsed"] is True, shown["rehearsal"]
    assert shown["rehearsal"]["vocal tags taken off"] == 2, shown["rehearsal"]
    # The rehearsal wrote nothing live.
    assert _carried(cfg.library.db_path, "2") == {"vox", "male vox"}
    code, out = _answer(refused)
    assert code == int(ExitCode.OK), out
    assert _carried(cfg.library.db_path, "2") == set()
    # A soft delete: each association kept and marked, none hard deleted.
    assert _links(cfg.library.db_path, "2") == [("male vox", 1), ("vox", 1)]
    assert _states(cfg) == {"2": ("applied", "")}
    assert _sha(_file(cfg, "2")) == before and _rows(cfg) == rows
    # The removal alone is a commit its session record carries, so its restore is offered.
    (record,) = [one for one in session.records(cfg) if one.workflow == vocals.WORKFLOW]
    assert record.committed_sources() == (metadata_cli.CHANGE_KEY,)
    assert [(one.created, one.updated) for one in record.change.trees] == [(0, 2)]
    with rb_writer.read_only_copy(rb_writer.live_db_path(cfg), cfg=cfg) as copy:
        assert vox_tag.vox_tagged(copy) == frozenset()
    # Nothing waits, and mytags-vocals after it changes nothing.
    assert drive(["swipe", "apply"])[0] == int(ExitCode.OK)
    with store.open_store(cfg) as held:
        history = store.history(held)
    with rb_writer.read_only_copy(rb_writer.live_db_path(cfg), cfg=cfg) as copy:
        hand = vocals.hand_answers(copy, history)
        assert hand == {"2": NO}
        planned = metadata_cli.plan_mytags(cfg, copy, hand)
    assert [item["values"] for item in planned["items"] if item["content_id"] == "2"] == [[]]


def test_a_later_vocals_answer_puts_a_tag_a_no_took_off_back(tree, db, on, tmp_path, offline):
    """A marked association is not a tag, so a Yes after a No adds a fresh row (R-2277)."""
    cfg = on
    _library(tree, db, cfg, ("2", "vox"))
    _record(tmp_path, cfg, ("2", "vocals", "no"))
    assert _answer(_gated())[0] == int(ExitCode.OK)
    assert _carried(cfg.library.db_path, "2") == set()
    batch = Path(_vocals_batch(tmp_path, cfg, ("2", "vocals", "yes")))
    text = batch.read_text(encoding="utf-8").replace('"b0"', '"c0"').replace("10:00:00Z", "11:00:00Z")
    batch.write_text(text, encoding="utf-8")
    assert drive(["swipe", "record", str(batch)])[0] == int(ExitCode.OK)
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert _carried(cfg.library.db_path, "2") == {"vox"}
    assert _links(cfg.library.db_path, "2") == [("vox", 0), ("vox", 1)]


def test_a_pass_that_adds_a_tag_to_one_row_and_takes_one_off_another_applies_both(
    tree, db, on, tmp_path, offline
):
    """Review round one: a new link row beside a marked one in one flush (R-2277)."""
    cfg = on
    _library(tree, db, cfg, ("2", "vox"))
    _record(tmp_path, cfg, ("1", "vocals", "yes"), ("2", "vocals", "no"))
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert _carried(cfg.library.db_path, "1") == {"vox"}
    assert _carried(cfg.library.db_path, "2") == set()
    assert _states(cfg) == {"1": ("applied", ""), "2": ("applied", "")}


def test_a_no_takes_off_only_the_vocals_category_and_marks_no_row_twice(tree, db, on, tmp_path, offline):
    """A vox value under another category stays, and a value already taken off is not asked for."""
    cfg = on
    tree.playlist(DEEP, "Med", "1", "2", "3")
    _tag(db, "2", "vox", "male vox")
    rb_writer.add_my_tag(db, rb_writer.ensure_my_tag_value(db, "Mood", "vox"), "2")
    db.session.commit()
    _closed(db)
    _sized(cfg)
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute(
            "UPDATE djmdSongMyTag SET rb_local_deleted = 1, updated_at = '2020-01-01' "
            "WHERE ContentID = '2' AND MyTagID IN (SELECT ID FROM djmdMyTag WHERE Name = 'male vox')"
        )
        conn.commit()
    _record(tmp_path, cfg, ("2", "vocals", "no"))
    refused = _gated()
    assert refused["cause"]["detail"]["shown"]["rehearsal"]["vocal tags taken off"] == 1
    code, out = _answer(refused)
    assert code == int(ExitCode.OK), out
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        rows = sorted(
            (str(category), str(name), int(marker or 0), str(stamp))
            for category, name, marker, stamp in conn.execute(
                "SELECT c.Name, v.Name, s.rb_local_deleted, s.updated_at FROM djmdSongMyTag s "
                "JOIN djmdMyTag v ON v.ID = s.MyTagID JOIN djmdMyTag c ON c.ID = v.ParentID "
                "WHERE s.ContentID = '2'"
            )
        )
    assert [row[:3] for row in rows] == [("Mood", "vox", 0), ("Vocals", "male vox", 1), ("Vocals", "vox", 1)]
    assert rows[1][3].startswith("2020-01-01"), rows


def test_a_no_after_a_yes_after_a_no_marks_only_the_live_link(tree, db, on, tmp_path, offline):
    """Review round two: the link the first No marked keeps its stamp and is not counted again."""
    cfg = on
    _library(tree, db, cfg, ("2", "vox"))
    for index, answer in enumerate(("no", "yes", "no")):
        batch = Path(_vocals_batch(tmp_path, cfg, ("2", "vocals", answer)))
        text = batch.read_text(encoding="utf-8").replace('"b0"', f'"n{index}"')
        batch.write_text(text.replace("10:00:00Z", f"1{index}:00:00Z"), encoding="utf-8")
        assert drive(["swipe", "record", str(batch)])[0] == int(ExitCode.OK)
        refused = _gated()
        if index == 2:
            assert refused["cause"]["detail"]["shown"]["rehearsal"]["vocal tags taken off"] == 1
        code, out = _answer(refused)
        assert code == int(ExitCode.OK), out
        if index == 0:
            with closing(sqlite3.connect(cfg.library.db_path)) as conn:
                conn.execute("UPDATE djmdSongMyTag SET updated_at = '2020-01-01' WHERE ContentID = '2'")
                conn.commit()
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        stamps = sorted(
            str(one[0]) for one in conn.execute("SELECT updated_at FROM djmdSongMyTag WHERE ContentID = '2'")
        )
    assert _links(cfg.library.db_path, "2") == [("vox", 1), ("vox", 1)]
    assert stamps[0].startswith("2020-01-01"), stamps
    assert "1 taken off" in json.dumps(out["warnings"]), out["warnings"]


def test_a_tag_taken_off_that_still_reads_back_refuses_by_name_and_the_answer_waits(
    tree, db, on, tmp_path, offline, monkeypatch
):
    cfg = on
    _library(tree, db, cfg, ("2", "vox"))
    monkeypatch.setattr(metadata_cli, "remove_mytags", lambda _db, _plan: 0)
    _record(tmp_path, cfg, ("2", "vocals", "no"))
    code, out = drive(["swipe", "apply"])
    assert code != int(ExitCode.OK), out
    assert out["cause"]["reason"] == "session-committed-unverified", out["cause"]
    assert "2: vox still on it" in out["cause"]["message"], out["cause"]["message"]
    assert _carried(cfg.library.db_path, "2") == {"vox"}
    assert _states(cfg) == {"2": ("waiting", "")}


def test_a_hand_no_on_an_untagged_row_asks_its_commit_for_no_untagging(
    tree, db, on, tmp_path, offline, monkeypatch
):
    """The admission is asked only when a tag comes off, so every other vocal write stays add only."""
    cfg = on
    _library(tree, db, cfg)
    asked: list[tuple] = []
    real = rb_writer.commit_guarded

    def spy(handle, *args, **kwargs):
        asked.append(tuple(kwargs.get("untags", ())))
        return real(handle, *args, **kwargs)

    monkeypatch.setattr(metadata_cli.rb_writer, "commit_guarded", spy)
    _record(tmp_path, cfg, ("1", "vocals", "yes"), ("2", "vocals", "no"))
    assert _answer(_gated())[0] == int(ExitCode.OK)
    assert asked and set(asked) == {()}, asked


def test_a_vocals_answer_on_a_row_this_pass_removes_is_of_no_effect(tree, db, on, tmp_path, offline):
    cfg = on
    _library(tree, db, cfg)
    _record(tmp_path, cfg, ("1", "dislike", ""), ("1", "vocals", "yes"))
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert "1" not in _rows(cfg) and len(_trashed(tmp_path, cfg, "1")) == 1
    with store.open_store(cfg) as held:
        states = {str(one.answer.kind): (str(one.state), one.reason) for one in store.history(held)}
    assert states["vocals"] == ("no effect", vocals.REMOVED_HERE)
    assert states["dislike"] == ("applied", "")


def test_a_vocals_answer_on_a_removed_row_is_of_no_effect(tree, db, on, tmp_path, offline):
    cfg = on
    _library(tree, db, cfg)
    _record(tmp_path, cfg, ("2", "vocals", "yes"), ("1", "vocals", "yes"))
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute("UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = '1'")
        conn.commit()
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    states = _states(cfg)
    assert states["1"] == ("no effect", "already removed")
    assert states["2"] == ("applied", "")


def test_an_earlier_waiting_answer_a_later_one_replaced_settles_as_of_no_effect(
    tree, db, on, tmp_path, offline
):
    cfg = on
    _library(tree, db, cfg)
    _record(tmp_path, cfg, ("1", "vocals", "yes"), ("1", "vocals", "no"))
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert _carried(cfg.library.db_path, "1") == set()
    with store.open_store(cfg) as held:
        states = [(one.answer.value, str(one.state), one.reason) for one in store.history(held)]
    assert states == [("yes", "no effect", vocals.REPLACED), ("no", "applied", "")]


def test_the_vocals_plan_is_in_the_digest(tree, db, on, tmp_path, offline):
    cfg = on
    tree.playlist(DEEP, "Med", "1", "2", "3")
    _record(tmp_path, cfg, ("1", "vocals", "yes"))
    with store.open_store(cfg) as held:
        history = store.history(held)
    planned = engine.ApplyPlan(voiced=vocals.plan_vocals(cfg, db, history=history))
    assert engine.identity(planned)["vocals"]["adds"] == {"1": ["vox"]}
    assert apply_cli.payload(planned)["totals"][vocals.VOCALS] == 1


@pytest.mark.parametrize("module", ["cratekit.write.metadata_cli", "cratekit.swipe.vocals"])
def test_no_path_of_the_card_writes_a_file_tag(module):
    """The model's score in the file is never written: no tag writer is named."""
    import importlib
    import inspect

    source = inspect.getsource(importlib.import_module(module))
    assert "write_tags" not in source and "write_tag(" not in source


def test_a_vocals_answer_on_a_row_no_longer_the_track_shown_is_of_no_effect_and_not_read(
    tree, db, on, tmp_path, offline
):
    cfg = on
    _library(tree, db, cfg)
    _record(tmp_path, cfg, ("1", "vocals", "yes"), title="another {}")
    before = Path(cfg.library.db_path).read_bytes()
    code, out = drive(["swipe", "apply"])
    assert code == int(ExitCode.OK), out
    (item,) = out["data"]["items"]
    assert (item["action"], item["why"]) == ("no effect", "not the track the phone was shown")
    assert Path(cfg.library.db_path).read_bytes() == before
    with store.open_store(cfg) as held:
        history = store.history(held)
    with rb_writer.read_only_copy(rb_writer.live_db_path(cfg), cfg=cfg) as copy:
        assert vocals.hand_answers(copy, history) == {}


def test_a_library_where_no_my_tag_can_be_made_leaves_the_answer_waiting(
    tree, db, on, tmp_path, offline, monkeypatch
):
    cfg = on
    _library(tree, db, cfg)
    monkeypatch.setattr(rb_writer, "my_tag_writable", lambda _db: False)
    _record(tmp_path, cfg, ("1", "vocals", "yes"))
    before = Path(cfg.library.db_path).read_bytes()
    code, out = drive(["swipe", "apply"])
    assert code == int(ExitCode.OK), out
    (item,) = out["data"]["items"]
    assert (item["action"], item["why"]) == ("left", vocals.NO_TEMPLATE)
    assert Path(cfg.library.db_path).read_bytes() == before
    assert _states(cfg) == {"1": ("waiting", "")}


def test_a_tag_that_does_not_read_back_refuses_by_name_and_the_answer_waits(
    tree, db, on, tmp_path, offline, monkeypatch
):
    cfg = on
    _library(tree, db, cfg)
    monkeypatch.setattr(
        metadata_cli, "apply_mytags",
        lambda _cfg, _db, plan: {"written": len(plan["items"]), "already": 0},
    )
    _record(tmp_path, cfg, ("1", "vocals", "yes"))
    code, out = drive(["swipe", "apply"])
    assert code != int(ExitCode.OK), out
    assert out["cause"]["reason"] == "session-committed-unverified", out["cause"]
    assert "do not read back" in out["cause"]["message"]
    assert _carried(cfg.library.db_path, "1") == set()
    assert _states(cfg) == {"1": ("waiting", "")}


def test_a_hand_yes_on_a_row_already_tagged_adds_nothing_and_rehearses_nothing(
    tree, db, on, tmp_path, offline
):
    cfg = on
    _library(tree, db, cfg, ("1", "vox"))
    _record(tmp_path, cfg, ("1", "vocals", "yes"))
    refused = _gated()
    shown = refused["cause"]["detail"]["shown"]
    assert shown["vocals"] == [f" - track 1: {_file(cfg, '1')} (yes: no tag to add)"], shown
    assert shown["rehearsal"]["rehearsed"] is False
    code, out = _answer(refused)
    assert code == int(ExitCode.OK), out
    assert _states(cfg) == {"1": ("applied", "")}
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        (count,) = conn.execute("SELECT COUNT(*) FROM djmdSongMyTag WHERE ContentID = '1'").fetchone()
    assert count == 1


# U1026: a vocal tag changed by hand in rekordbox is a hand answer, against the baseline


def _take_off_by_hand(db_path, content_id: str, *names: str) -> None:
    """A person taking the named vocal tags, all three by default, off the row in
    rekordbox: each association marked removed."""
    names = names or metadata_cli.VALUES
    with closing(sqlite3.connect(db_path)) as conn:
        conn.execute(
            "UPDATE djmdSongMyTag SET rb_local_deleted = 1 WHERE ContentID = ? AND MyTagID IN "
            f"(SELECT ID FROM djmdMyTag WHERE Name IN ({', '.join('?' * len(names))}))",
            (content_id, *names),
        )
        conn.commit()


def _put_on_by_hand(cfg, content_id: str) -> None:
    """A person putting ``vox`` on the row in rekordbox."""
    db = rb_writer.open_db(cfg.library.db_path, unlock=False, cfg=cfg)
    try:
        _tag(db, content_id, metadata_cli.VALUE_VOX)
    finally:
        rb_writer.close_db(db)


def _vocals_baseline(cfg) -> dict[str, tuple[str, ...]]:
    return dict(row_baseline.read_recorded(cfg).values[row_baseline.VOCALS])


def _unasked() -> dict:
    """``--apply`` over a plan naming no value, which its gate never asks (U1030)."""
    code, out = drive(["metadata", "mytags-vocals", "--apply"])
    assert code == int(ExitCode.OK), out
    return out["data"]


def test_a_vox_taken_off_by_hand_after_a_run_is_never_added_back(ready):
    cfg, audio, db_path = ready
    assert _plan(ExitCode.OK, "--apply")["totals"]["written"] == 2
    assert _carried(db_path, "3") == {"vox", "male vox"}
    assert _vocals_baseline(cfg)["3"] == ("male vox", "vox")
    _take_off_by_hand(db_path, "3")
    data = _unasked()
    assert data["items"] == [{"content_id": "3", "values": [], "path": str(audio), "decided": NO}]
    assert data["totals"]["written"] == 0
    assert _carried(db_path, "3") == set()
    # Sticky: a later run still reads it as a hand No.
    assert _decided() == {"3": NO}
    assert _vocals_baseline(cfg)["3"] == ("male vox", "vox")


def test_a_gender_taken_off_by_hand_is_never_added_back(ready):
    cfg, audio, db_path = ready
    assert _plan(ExitCode.OK, "--apply")["totals"]["written"] == 2
    _take_off_by_hand(db_path, "3", metadata_cli.VALUE_MALE)
    data = _plan(ExitCode.OK, "--apply")
    # A gender alone taken off answers nothing; it is only kept off.
    assert data["items"] == [{"content_id": "3", "values": ["vox"], "path": str(audio)}]
    assert data["totals"]["written"] == 0
    assert _carried(db_path, "3") == {"vox"}


def test_a_vox_put_on_by_hand_is_kept_against_a_low_score(ready):
    cfg, audio, db_path = ready
    assert tags.write_tags(audio, {"voxlevel": 1})
    assert _plan()["items"] == []
    assert _vocals_baseline(cfg)["3"] == ()
    _put_on_by_hand(cfg, "3")
    data = _plan(ExitCode.OK, "--apply")
    assert data["items"] == [
        {"content_id": "3", "values": ["vox", "male vox"], "path": str(audio), "decided": YES}
    ]
    assert _carried(db_path, "3") == {"vox", "male vox"}
    assert _vocals_baseline(cfg)["3"] == ("male vox", "vox")


def test_a_hand_change_in_rekordbox_outranks_an_older_phone_answer(ready):
    cfg, _audio, db_path = ready
    _hand(ready, ("3", YES))
    assert _plan(ExitCode.OK, "--apply")["totals"]["written"] == 2
    _take_off_by_hand(db_path, "3")
    assert _decided() == {"3": NO}
    assert _unasked()["totals"]["written"] == 0
    assert _carried(db_path, "3") == set()


def test_the_first_run_counts_the_rows_it_could_not_judge(ready):
    cfg, _audio, _db = ready
    assert not row_baseline.path_of(cfg).exists()
    assert _plan()["totals"]["unjudged"] >= 1
    assert _plan()["totals"]["unjudged"] == 0


def test_swipe_apply_moves_the_baseline_so_its_write_is_never_a_hand_change(
    tree, db, on, tmp_path, offline
):
    """A No applied from the phone takes the tags off, and the baseline says so."""
    cfg = on
    _library(tree, db, cfg, ("2", metadata_cli.VALUE_VOX))
    _record(tmp_path, cfg, ("2", "vocals", NO))
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert _carried(cfg.library.db_path, "2") == set()
    assert _vocals_baseline(cfg)["2"] == ()


def test_an_unreadable_baseline_refuses_the_vocal_verb_before_any_write(ready):
    cfg, _audio, db_path = ready
    path = row_baseline.path_of(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("[]", encoding="utf-8")
    code, out = drive(["metadata", "mytags-vocals", "--apply"])
    assert code != int(ExitCode.OK)
    assert out["cause"]["reason"] == row_baseline.UNREADABLE
    assert _carried(db_path, "3") == set()


def test_a_gender_taken_off_by_hand_stays_off_over_two_runs(ready):
    """The writer records only the rows it changed, so the hand change is still read the second time."""
    cfg, audio, db_path = ready
    assert _plan(ExitCode.OK, "--apply")["totals"]["written"] == 2
    _take_off_by_hand(db_path, "3", metadata_cli.VALUE_MALE)
    for _ in range(2):
        data = _plan(ExitCode.OK, "--apply")
        assert data["items"][0]["values"] == ["vox"] and data["totals"]["written"] == 0
    assert _carried(db_path, "3") == {"vox"}
    assert _vocals_baseline(cfg)["3"] == ("male vox", "vox")


def test_a_gender_alone_put_on_by_hand_answers_nothing_and_stays(ready):
    cfg, audio, db_path = ready
    assert tags.write_tags(audio, {"voxlevel": 1})
    assert _plan()["items"] == []
    db = rb_writer.open_db(cfg.library.db_path, unlock=False, cfg=cfg)
    try:
        _tag(db, "3", metadata_cli.VALUE_FEMALE)
    finally:
        rb_writer.close_db(db)
    assert _decided() == {}
    assert tags.write_tags(audio, {"voxlevel": 80})
    _plan(ExitCode.OK, "--apply")
    assert metadata_cli.VALUE_FEMALE in _carried(db_path, "3")


def test_swipe_apply_never_adds_back_a_value_taken_off_by_hand(tree, db, on, tmp_path, offline):
    cfg = on
    _library(tree, db, cfg)
    _record(tmp_path, cfg, ("2", "vocals", YES))
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    carried_now = _carried(cfg.library.db_path, "2")
    assert metadata_cli.VALUE_VOX in carried_now
    gender = carried_now - {metadata_cli.VALUE_VOX}
    _take_off_by_hand(cfg.library.db_path, "2", *(gender or {metadata_cli.VALUE_VOX}))
    after_hand = _carried(cfg.library.db_path, "2")
    _record(tmp_path, cfg, ("2", "vocals", YES))
    code, out = drive(["swipe", "apply"])
    if code == int(ExitCode.DECISION_REQUIRED):
        code, out = _answer(out)
    assert code == int(ExitCode.OK), out
    assert _carried(cfg.library.db_path, "2") == after_hand


# R-3366: a Vocals answer on a row whose vox was taken off by hand says why it added nothing


def _tagged_by_cratekit(tmp_path, cfg, content_id: str) -> None:
    """The row given ``vox`` by a Vocals answer applied, so Cratekit's record holds it."""
    _record(tmp_path, cfg, (content_id, "vocals", YES))
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert "vox" in _carried(cfg.library.db_path, content_id)
    assert "vox" in _vocals_baseline(cfg)[content_id]


def _unacted(cfg) -> list[str]:
    """Why each waiting answer is one no pass writes for, as the status and the history read it."""
    with store.open_store(cfg) as held:
        return sorted(left.unacted(held.conn, cfg).values())


def _read_by_a_person(cfg, answer_id: str) -> tuple[tuple[str, str], tuple[str, str]]:
    """One answer's state and reason in ``crate swipe verdicts`` and in the phone's history."""
    code, out = drive(["swipe", "verdicts"])
    assert code == int(ExitCode.OK), out
    (verdict,) = [one for one in out["data"]["items"] if one["id"] == answer_id]
    sent = json.loads(service.App(cfg)._history(phone="phone-a", query={}).body)["answers"]
    (shown,) = [one for one in sent if one["id"] == answer_id]
    return (verdict["state"], verdict["waits"] or verdict["reason"]), (shown["state"], shown["reason"])


def test_a_vocals_answer_over_a_vox_taken_off_by_hand_settles_with_why_and_adds_nothing(
    tree, db, on, tmp_path, offline
):
    cfg = on
    _library(tree, db, cfg)
    _tagged_by_cratekit(tmp_path, cfg, "2")
    _take_off_by_hand(cfg.library.db_path, "2")
    _record(tmp_path, cfg, ("2", "vocals", YES), first=1)
    # Alone it asks nothing, and says why while it waits.
    code, out = drive(["swipe", "apply"])
    assert code == int(ExitCode.OK), out
    (item,) = out["data"]["items"]
    assert (item["action"], item["why"]) == (plan.NO_EFFECT, vocals.TAKEN_OFF)
    assert out["data"]["totals"]["vocals"] == 0
    waits = ("waiting", f"waits: no effect, {vocals.TAKEN_OFF}")
    assert _read_by_a_person(cfg, "b1") == (waits, waits)
    # A pass that writes settles it, and says it at the gate.
    _record(tmp_path, cfg, ("1", "vocals", YES), first=2)
    refused = _gated()
    shown = refused["cause"]["detail"]["shown"]
    assert shown["vocals"] == [f" - track 1: {_file(cfg, '1')} (yes: vox)"], shown
    assert shown["no effect or left"] == [
        f" - track 2: {_file(cfg, '2')} (no effect, {vocals.TAKEN_OFF})"
    ], shown
    code, out = _answer(refused)
    assert code == int(ExitCode.OK), out
    settled = ("no effect", vocals.TAKEN_OFF)
    assert _read_by_a_person(cfg, "b1") == (settled, settled)
    assert _carried(cfg.library.db_path, "1") == {"vox"}
    assert _carried(cfg.library.db_path, "2") == set()


def test_the_reason_says_the_tag_the_hand_change_and_what_to_do():
    said = vocals.TAKEN_OFF
    assert "vox" in said and "by hand in rekordbox" in said and "not put back" in said
    assert "if you want it, add vox to the track in rekordbox" in said


def test_a_vox_put_back_in_rekordbox_as_the_reason_says_makes_the_answer_apply(
    tree, db, on, tmp_path, offline
):
    cfg = on
    _library(tree, db, cfg)
    _tagged_by_cratekit(tmp_path, cfg, "2")
    _take_off_by_hand(cfg.library.db_path, "2")
    _record(tmp_path, cfg, ("2", "vocals", YES), first=1)
    assert drive(["swipe", "apply"])[1]["data"]["items"][0]["action"] == plan.NO_EFFECT
    assert _unacted(cfg) == [f"no effect, {vocals.TAKEN_OFF}"]
    _put_on_by_hand(cfg, "2")
    # The reason goes with the change, before any plan reads the library again.
    assert _unacted(cfg) == []
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert _states(cfg)["2"] == ("applied", "")
    assert _carried(cfg.library.db_path, "2") == {"vox"}


def test_only_a_vox_taken_off_by_hand_rests_on_the_database_of_the_no_effect_reasons():
    """Every other answer of no effect keeps its reason whatever changes, as before."""
    reasons = [
        vocals.TAKEN_OFF, vocals.REPLACED, plan.ALREADY_REMOVED, plan.NOT_SHOWN, plan.TWO_ROWS,
        energies.IN_BAND, energies.IN_PEAK, energies.REPLACED, genres.ALREADY, genres.VERIFIED,
        "a reason nobody named",
    ]
    dealt = answers.Answer(
        phone="phone-a", answer_id="b0", content_id="1", artist="", title="track 1",
        location="/made-up/track 1.flac", kind=answers.Kind.VOCALS, value=YES,
        phone_time="2026-12-01T10:00:00Z")
    planned = engine.ApplyPlan(voiced=vocals.VocalPlan(answers=tuple(
        plan.Planned(arrival=index, dealt=dealt, answer=plan.NO_EFFECT, why=why)
        for index, why in enumerate(reasons))))
    found = engine.left_waiting(planned, ())
    assert {why: found[index].rests for index, why in enumerate(reasons)} == {
        why: frozenset({left.DATABASE}) if why == vocals.TAKEN_OFF else frozenset() for why in reasons}


def _phone_and_standing(cfg) -> tuple[dict[str, str], dict[str, str]]:
    """The phones' answers ``mytags-vocals`` reads, and those with the hand changes over them."""
    with rb_writer.read_only_copy(cfg.library.db_path, cfg=cfg) as copy:
        return mytags.hand_answers(cfg, copy), dict(mytags.standing_answers(cfg, copy))


def test_a_vocals_answer_settled_over_a_vox_taken_off_stands_once_the_tag_is_put_back(
    tree, db, on, tmp_path, offline
):
    """``mytags-vocals`` reads the hand No while it holds and the person's Vocals after it."""
    cfg = on
    _library(tree, db, cfg)
    _tagged_by_cratekit(tmp_path, cfg, "2")
    _take_off_by_hand(cfg.library.db_path, "2")
    _record(tmp_path, cfg, ("2", "vocals", YES), ("1", "vocals", YES), first=1)
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert _states(cfg)["2"] == ("no effect", vocals.TAKEN_OFF)
    assert _phone_and_standing(cfg) == ({"1": YES, "2": YES}, {"1": YES, "2": NO})
    _put_on_by_hand(cfg, "2")
    assert _phone_and_standing(cfg)[1] == {"1": YES, "2": YES}


def test_a_vox_alone_taken_off_by_hand_settles_the_answer_and_leaves_the_gender(
    tree, db, on, tmp_path, offline, monkeypatch
):
    cfg = on
    _library(tree, db, cfg)
    monkeypatch.setattr(tags, "read_voxgender_from_file", lambda _path: "F")
    _tagged_by_cratekit(tmp_path, cfg, "2")
    _take_off_by_hand(cfg.library.db_path, "2", metadata_cli.VALUE_VOX)
    _record(tmp_path, cfg, ("2", "vocals", YES), first=1)
    code, out = drive(["swipe", "apply"])
    assert code == int(ExitCode.OK), out
    (item,) = out["data"]["items"]
    assert (item["action"], item["why"]) == (plan.NO_EFFECT, vocals.TAKEN_OFF)
    assert _carried(cfg.library.db_path, "2") == {"female vox"}


def test_a_vox_taken_off_by_hand_is_the_reason_where_no_my_tag_can_be_made(
    tree, db, on, tmp_path, offline, monkeypatch
):
    cfg = on
    _library(tree, db, cfg)
    _tagged_by_cratekit(tmp_path, cfg, "2")
    _take_off_by_hand(cfg.library.db_path, "2")
    monkeypatch.setattr(rb_writer, "my_tag_writable", lambda _db: False)
    _record(tmp_path, cfg, ("2", "vocals", YES), first=1)
    code, out = drive(["swipe", "apply"])
    assert code == int(ExitCode.OK), out
    assert [(one["action"], one["why"]) for one in out["data"]["items"]] == [
        (plan.NO_EFFECT, vocals.TAKEN_OFF)]


def test_a_vox_taken_off_by_hand_gains_no_gender_from_a_vocals_answer(
    tree, db, on, tmp_path, offline, monkeypatch
):
    cfg = on
    _library(tree, db, cfg)
    monkeypatch.setattr(tags, "read_voxgender_from_file", lambda _path: None)
    _tagged_by_cratekit(tmp_path, cfg, "2")
    _take_off_by_hand(cfg.library.db_path, "2")
    monkeypatch.setattr(tags, "read_voxgender_from_file", lambda _path: "F")
    _record(tmp_path, cfg, ("2", "vocals", YES), first=1)
    code, out = drive(["swipe", "apply"])
    assert code == int(ExitCode.OK), out
    assert out["data"]["items"][0]["why"] == vocals.TAKEN_OFF
    assert _carried(cfg.library.db_path, "2") == set()


def test_a_gender_alone_taken_off_by_hand_leaves_a_vocals_answer_applied(
    tree, db, on, tmp_path, offline, monkeypatch
):
    """The row carries ``vox``, so the answer holds, and the gender stays off."""
    cfg = on
    _library(tree, db, cfg)
    monkeypatch.setattr(tags, "read_voxgender_from_file", lambda _path: "F")
    _tagged_by_cratekit(tmp_path, cfg, "2")
    _take_off_by_hand(cfg.library.db_path, "2", metadata_cli.VALUE_FEMALE)
    _record(tmp_path, cfg, ("2", "vocals", YES), first=1)
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert _states(cfg)["2"] == ("applied", "")
    assert _carried(cfg.library.db_path, "2") == {"vox"}


def test_a_no_vocals_answer_over_a_vox_put_on_by_hand_takes_it_off(tree, db, on, tmp_path, offline):
    cfg = on
    _library(tree, db, cfg)
    _record(tmp_path, cfg, ("2", "vocals", YES), ("2", "vocals", NO))
    db = rb_writer.open_db(cfg.library.db_path, unlock=False, cfg=cfg)
    try:
        mytags.answered_and_recorded(cfg, db)  # the row seen with no tag, before the hand change
    finally:
        rb_writer.close_db(db)
    assert _vocals_baseline(cfg)["2"] == ()
    _put_on_by_hand(cfg, "2")
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert _carried(cfg.library.db_path, "2") == set()
    with store.open_store(cfg) as held:
        assert [(one.answer.value, str(one.state)) for one in store.history(held)] == [
            (YES, "no effect"), (NO, "applied")]


def test_a_vocals_answer_on_a_row_with_no_record_adds_the_tag_taken_off(
    tree, db, on, tmp_path, offline
):
    """With no record nothing says a person took the tag off, so the answer adds it."""
    cfg = on
    _library(tree, db, cfg, ("2", "vox"))
    _take_off_by_hand(cfg.library.db_path, "2")
    assert not row_baseline.path_of(cfg).exists()
    _record(tmp_path, cfg, ("2", "vocals", YES))
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert _states(cfg) == {"2": ("applied", "")}
    assert _carried(cfg.library.db_path, "2") == {"vox"}
