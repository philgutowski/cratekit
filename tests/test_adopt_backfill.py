"""U1117: ``crate adopt backfill`` offers the moves the tag verbs never recorded.

A row the fallback folder (Electronica / Other) holds whose genre names another
folder is offered as an ``adopt move`` entry only on evidence that Cratekit wrote
that genre, and never where a person changed it by hand. Every entry is a
removal ``adopt move`` will make, so the gate refuses an apply without an equal
rehearsal. The library is ``tests/test_adopt_move.py``'s, seeded as
``tests/test_tag_set_move.py`` seeds it. D1 applies.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from cratekit.adopt import collection, genre_moves
from cratekit.cli.verbs import adopt_backfill as genre_backfill_cli
from cratekit.core import active_taxonomy, rb_writer, review, session, tag_write_log, tags
from cratekit.core.exit_codes import ExitCode
from cratekit.tagging import genre_backfill as backfill
from cratekit.tagging import retag, rows, rows_cli
from cratekit.write import row_baseline
from tests.cli_drive import drive
from tests.test_tag_rows import acts
from tests.test_tag_set_move import (
    FALLBACK,
    HIGH,
    LOW,
    NEW_BUCKET,
    NEW_GENRE,
    _held,
    _move,
    _place,
    _seed_fallback,
    _shown,
)
from tests.test_tag_set_move import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_tag_set_move import _reader_cache as _reader_cache  # noqa: PLC0414
from tests.test_tag_set_move import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_tag_set_move import library as library  # noqa: PLC0414
from tests.test_tag_set_move import machine as machine  # noqa: PLC0414
from tests.test_tag_set_move import silence as silence  # noqa: PLC0414

VERB = ["adopt", "backfill"]
GATE = genre_backfill_cli.APPROVE_GATE

#: Each row the fallback folder holds, by what it shows; ``deep`` is filed in the
#: new folder only and gives its genre a lookup row.
MARKED, ANSWERED, BY_HAND, UNMARKED, UNJUDGED, NEEDS, OWN = (
    "marked", "answered", "byhand", "unmarked", "unjudged", "needs", "own",
)


def _file(cfg, content_id: str) -> Path:
    return Path(cfg.library.root) / "Music" / f"{content_id}.flac"


def _answer_retag(cfg, content_id: str, genre_bucket: str) -> None:
    """A person's ``tag retag`` answer for the file, as the review queue keeps it."""
    declared = active_taxonomy.load(cfg)
    with review.open_store(cfg) as store:
        item = review.offer(
            store,
            queue=review.Queue.GENRE,
            kind=retag.KIND,
            identity=retag.identity_for(_file(cfg, content_id)),
            payload={"path": str(_file(cfg, content_id)), "current": "Electronica"},
            options=retag.options_for(declared),
            handler_key=retag.HANDLER_KEY,
        )
        review.resolve(
            store, item.item_id, review.Verdict.ACCEPTED, option=genre_bucket, actor="test"
        )


@pytest.fixture
def owed(machine, silence):
    """Seven rows in the fallback folder's high band and ``deep`` in the new folder."""
    tracks = [
        (MARKED, NEW_GENRE, "8"), (ANSWERED, NEW_GENRE, "8"), (BY_HAND, NEW_GENRE, "8"),
        (UNMARKED, NEW_GENRE, "8"), (UNJUDGED, NEW_GENRE, "8"), (NEEDS, "", "8"),
        (OWN, "Experimental", "8"), ("deep", NEW_GENRE, "2"),
    ]
    places = [
        *((*_place(FALLBACK, HIGH), cid) for cid, _genre, _e in tracks if cid != "deep"),
        (*_place(NEW_BUCKET, LOW), "deep"),
    ]
    cfg = _seed_fallback(machine, silence, tracks, places)
    # Tag set's and the phone's mark: a person set the genre through Cratekit.
    for content_id in (MARKED, UNJUDGED):
        assert tags.write_tags(_file(cfg, content_id), {"genrehand": "2026-12-12"})
    _answer_retag(cfg, ANSWERED, NEW_BUCKET)
    # A hand change in rekordbox: the row says Deep House, Cratekit last left Electronica.
    assert tags.write_tags(_file(cfg, BY_HAND), {"genre": "Electronica", "genrehand": "2026-12-12"})
    handle = rb_writer.open_db(
        rb_writer.live_db_path(cfg), require_closed=False, check_app_version=False, cfg=cfg
    )
    try:
        row_baseline.record(
            cfg, handle, row_baseline.GENRE,
            {MARKED: NEW_GENRE, ANSWERED: NEW_GENRE, UNMARKED: NEW_GENRE, BY_HAND: "Electronica"},
        )
    finally:
        rb_writer.close_db(handle)
    collection.reset_cache()
    return cfg


def _plan(cfg) -> backfill.Backfill:
    return genre_backfill_cli.read_plan(cfg, active_taxonomy.load(cfg))


def test_only_a_genre_cratekit_wrote_and_nobody_changed_since_is_offered(owed):
    plan = _plan(owed)
    said = {item.content_id: (item.action, item.reason, item.evidence) for item in plan.items}
    assert said == {
        MARKED: (backfill.OFFER, "", backfill.BY_HAND_MARK),
        ANSWERED: (backfill.OFFER, "", backfill.BY_RETAG_ANSWER),
        BY_HAND: (backfill.LEAVE, backfill.CHANGED_BY_HAND, ""),
        UNMARKED: (backfill.LEAVE, backfill.NO_WRITE_RECORD, ""),
        UNJUDGED: (backfill.LEAVE, backfill.NO_BASELINE, ""),
    }
    # A row still needing a genre, and one whose genre names the folder, are
    # counted and never listed.
    assert (plan.counts[backfill.NEEDS_GENRE], plan.counts[backfill.ITS_OWN_FOLDER]) == (1, 1)
    assert {item.into for item in plan.offers} == {NEW_BUCKET}


def test_a_file_that_does_not_carry_the_rows_genre_is_never_offered(owed):
    assert tags.write_tags(_file(owed, MARKED), {"genre": "Tech House"})
    (item,) = [one for one in _plan(owed).items if one.content_id == MARKED]
    assert (item.action, item.reason) == (backfill.LEAVE, backfill.FILE_DIFFERS)


def test_an_unreadable_mark_is_no_evidence(owed, monkeypatch):
    monkeypatch.setattr(backfill.hand_marks, "read_mark", lambda _path, _field: None)
    offered = {item.content_id for item in _plan(owed).offers}
    assert offered == {ANSWERED}


def test_with_no_acknowledgment_the_verb_refuses_before_the_gate(owed):
    session.ack_path(owed).unlink()
    code, refused = drive(VERB)
    assert code == int(ExitCode.ACK_REQUIRED), refused
    assert "gate" not in (refused.get("cause") or {}).get("detail", {})


def test_every_entry_is_a_change_so_the_gate_refuses_an_apply_without_a_rehearsal(owed):
    code, asked = drive(VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), asked
    shown = asked["cause"]["detail"]["shown"]
    assert shown["plan writes"] == {"adds": 0, "changes": 2}
    assert shown["rehearsal_verdict"]["verdict"] == "none"
    code, refused, _asked = acts(VERB, GATE, "approve")
    assert code != int(ExitCode.OK)
    assert refused["cause"]["reason"] == "rehearsal-required"
    assert "crate adopt backfill --rehearse" in refused["cause"]["message"]
    assert dict(genre_moves.read(owed)) == {}


def test_after_its_rehearsal_the_backfill_records_and_adopt_move_moves(owed):
    code, rehearsed = drive([*VERB, "--rehearse"])
    assert code == int(ExitCode.OK), rehearsed
    assert rehearsed["data"]["totals"]["rehearsal"]["recorded"] == 2
    # The copy took the entries; the library did not.
    assert dict(genre_moves.read(owed)) == {}

    code, recorded, asked = acts(VERB, GATE, "approve")
    assert code == int(ExitCode.OK), recorded
    assert asked["cause"]["detail"]["shown"]["rehearsal_verdict"]["verdict"] == "equal"
    assert dict(genre_moves.read(owed)) == {
        MARKED: frozenset({FALLBACK}), ANSWERED: frozenset({FALLBACK})
    }
    assert {move["content_id"] for move in _shown()["items"]} == {MARKED, ANSWERED}
    _move()
    assert _held(owed, MARKED) == {_place(NEW_BUCKET, HIGH)}
    # NOTHING ELSE MOVED: a row a person changed by hand stays where it was.
    assert _held(owed, BY_HAND) == {_place(FALLBACK, HIGH)}
    assert _held(owed, UNMARKED) == {_place(FALLBACK, HIGH)}

    # A SECOND RUN OFFERS NOTHING: each recorded row is listed already recorded.
    assert not _plan(owed).offers


def test_a_restore_of_the_backfill_session_takes_its_entries_back(owed):
    drive([*VERB, "--rehearse"])
    code, recorded, _asked = acts(VERB, GATE, "approve")
    assert code == int(ExitCode.OK), recorded
    (record,) = [one for one in session.records(owed) if one.workflow == backfill.WORKFLOW]
    code, restored, _refused = acts(
        ["restore", "run", record.session_id], "restore.run.confirm", "restore"
    )
    assert code == int(ExitCode.OK), restored
    assert dict(genre_moves.read(owed)) == {}


def test_a_plan_that_moved_since_the_approval_writes_nothing(owed):
    approved = _plan(owed)
    assert tags.write_tags(_file(owed, MARKED), {"genre": "Tech House"})
    with pytest.raises(Exception) as refused:
        genre_backfill_cli.written(owed, active_taxonomy.load(owed), approved)
    assert refused.value.cause.reason == "decision-stale"
    assert dict(genre_moves.read(owed)) == {}


def test_a_tree_that_could_not_be_read_offers_nothing_and_says_so(owed, monkeypatch):
    from cratekit.adopt import placements

    monkeypatch.setattr(placements, "read_placements", lambda *_a, **_k: placements.UNREAD)
    plan = _plan(owed)
    assert (plan.tree_read, plan.items) == (False, ())
    notes = genre_backfill_cli._notes(plan)
    assert [note["code"] for note in notes] == [genre_backfill_cli.TREE_UNREAD]


def _logged_genre(cfg, content_id: str, verb: str) -> None:
    """A genre write on the file as ``verb`` makes it, into the tag write log: a
    change, so the file is first given another word outside any verb."""
    assert tags.write_tags(_file(cfg, content_id), {"genre": "Tech House"})
    with tag_write_log.verb(verb):
        assert tags.write_tags(_file(cfg, content_id), {"genre": NEW_GENRE})


def test_a_genre_write_the_log_names_a_verb_for_is_evidence(owed):
    _logged_genre(owed, UNMARKED, "tag.retag")
    (item,) = [one for one in _plan(owed).items if one.content_id == UNMARKED]
    assert (item.action, item.evidence) == (backfill.OFFER, backfill.BY_TAG_WRITE)


def test_a_write_nobody_attributes_is_no_evidence(owed):
    assert tags.write_tags(_file(owed, UNMARKED), {"genre": "Tech House"})
    assert tags.write_tags(_file(owed, UNMARKED), {"genre": NEW_GENRE})
    (item,) = [one for one in _plan(owed).items if one.content_id == UNMARKED]
    assert item.reason == backfill.NO_WRITE_RECORD


def test_a_hand_change_tag_rows_copied_to_the_file_is_never_offered(owed):
    """``tag rows`` copies a row changed by hand in rekordbox to its file with the
    hand mark (U1026): the mark is a person's, not Cratekit's, whichever record shows it."""
    _logged_genre(owed, MARKED, "tag.rows")
    (item,) = [one for one in _plan(owed).items if one.content_id == MARKED]
    assert (item.action, item.reason) == (backfill.LEAVE, backfill.COPIED_BY_HAND)


def test_a_copy_a_tag_rows_session_records_is_never_offered(owed, monkeypatch):
    copied = SimpleNamespace(
        workflow=rows.WORKFLOW, detail={rows.RECORD_KEY: [{"content_id": MARKED}]}
    )
    monkeypatch.setattr(backfill.session, "scan_log", lambda _cfg: ((copied,), ()))
    (item,) = [one for one in _plan(owed).items if one.content_id == MARKED]
    assert (item.action, item.reason) == (backfill.LEAVE, backfill.COPIED_BY_HAND)


def test_a_session_record_that_cannot_be_read_suspends_the_mark_and_the_log(owed, monkeypatch):
    """Review round two: the unread record may hide a copy logged under any verb that
    drove ``tag rows``' engine, so neither the mark nor the log is evidence, and the
    answer says why."""
    _logged_genre(owed, UNMARKED, "tag.campaign")
    monkeypatch.setattr(backfill.session, "scan_log", lambda _cfg: ((), (Path("torn.json"),)))
    plan = _plan(owed)
    assert {item.content_id for item in plan.offers} == {ANSWERED}
    assert plan.records_unread
    codes = [note["code"] for note in genre_backfill_cli._notes(plan)]
    assert genre_backfill_cli.RECORDS_UNREAD in codes


def test_an_entry_already_recorded_is_listed_and_not_offered_again(owed):
    genre_moves.record(owed, {MARKED: frozenset({FALLBACK})}, into={MARKED: NEW_BUCKET})
    (item,) = [one for one in _plan(owed).items if one.content_id == MARKED]
    assert (item.action, item.reason) == (backfill.LEAVE, backfill.ALREADY_RECORDED)


def test_a_retag_answer_of_another_genre_is_no_evidence(owed):
    with review.open_store(owed) as store:
        for item in review.iter_items(store, include_resolved=True):
            review.clear(store, item.item_id, actor="test")
    _answer_retag(owed, ANSWERED, "tech_house")
    (item,) = [one for one in _plan(owed).items if one.content_id == ANSWERED]
    assert item.reason == backfill.NO_WRITE_RECORD


def test_the_reviewers_drive_a_hand_change_copied_by_tag_rows_stays_unoffered(owed):
    """Review round one's BLOCKING drive: the hand changed row, its mark cleared,
    copied to its file by ``tag rows``' own apply path, which writes the mark."""
    assert tags.write_tags(_file(owed, BY_HAND), {"genrehand": ""})
    declared = active_taxonomy.load(owed)
    copied = rows_cli.read_plan(owed, declared, [])
    assert [item.content_id for item in copied.copies] == [BY_HAND]
    rows_cli.apply_plan(owed, copied)
    collection.reset_cache()
    assert tags.read_tag(_file(owed, BY_HAND), "genre") == NEW_GENRE
    (item,) = [one for one in _plan(owed).items if one.content_id == BY_HAND]
    assert (item.action, item.reason) == (backfill.LEAVE, backfill.COPIED_BY_HAND)


def test_a_tag_set_session_record_is_no_copy(owed, monkeypatch):
    """``tag set`` keeps its befores under the same key as ``tag rows``' copies; only
    a ``tag rows`` session's names a copy."""
    chosen = SimpleNamespace(workflow="tag-set", detail={rows.RECORD_KEY: [{"content_id": MARKED}]})
    monkeypatch.setattr(backfill.session, "scan_log", lambda _cfg: ((chosen,), ()))
    (item,) = [one for one in _plan(owed).items if one.content_id == MARKED]
    assert (item.action, item.evidence) == (backfill.OFFER, backfill.BY_HAND_MARK)


def _log_rows(monkeypatch, *found) -> None:
    rows_read = tag_write_log.Reading(rows=tuple(found), unreadable=0)
    monkeypatch.setattr(tag_write_log, "read", lambda **_kw: rows_read)


def _row(cfg, content_id: str, *, verb="tag retag", action="write", fields=("genre",), no_op=False):
    from datetime import datetime, timezone

    return tag_write_log.Row(
        at=datetime.now(timezone.utc), path=str(_file(cfg, content_id).resolve()), verb=verb,
        action=action, fields=tuple(fields), size_before=1, size_after=1, no_op=no_op,
    )


@pytest.mark.parametrize(
    "kind", [{"no_op": True}, {"action": "clear"}, {"fields": ("energylevel",)}]
)
def test_only_a_genre_write_that_changed_the_file_is_evidence(owed, monkeypatch, kind):
    _log_rows(monkeypatch, _row(owed, UNMARKED, **kind))
    (item,) = [one for one in _plan(owed).items if one.content_id == UNMARKED]
    assert item.reason == backfill.NO_WRITE_RECORD


def test_a_logged_tag_rows_write_is_a_copy_and_a_logged_retag_write_is_evidence(owed, monkeypatch):
    _log_rows(monkeypatch, _row(owed, UNMARKED), _row(owed, MARKED, verb="tag rows"))
    said = {item.content_id: (item.reason, item.evidence) for item in _plan(owed).items}
    assert said[UNMARKED] == ("", backfill.BY_TAG_WRITE)
    assert said[MARKED] == (backfill.COPIED_BY_HAND, "")
