"""U1000: a genre chosen on the phone is planned and written by ``tag set``'s own engine.

The plan and the write of :mod:`cratekit.swipe.genres` on ``tests/test_tag_rows.py``'s
disposable database and real containers; ``tests/test_swipe_apply_genres.py`` drives the
verb. D1 applies.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

from cratekit.adopt import genre_moves
from cratekit.core import active_taxonomy, tags, tree_registry
from cratekit.swipe import answers, genres, plan
from tests.test_tag_rows import (
    DEEP,
    MELODIC,
    OLD,
    UNREADABLE,
    Track,
    _content,
    _file,
    _genres,
    build,
    moved_columns,
    opened,
)
from tests.test_tag_rows import _field_policies as _field_policies  # noqa: PLC0414
from tests.test_tag_rows import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_tag_rows import _reader_cache as _reader_cache  # noqa: PLC0414
from tests.test_tag_rows import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_tag_rows import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_tag_rows import machine as machine  # noqa: PLC0414
from tests.test_tag_rows import silence as silence  # noqa: PLC0414


def _location(cfg, content_id: str) -> str:
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        (found,) = conn.execute("SELECT FolderPath FROM djmdContent WHERE ID = ?", (content_id,)).fetchone()
    return str(found)


def _answer(cfg, content_id: str, value: str, *, arrival: int = 1,
            kind: answers.Kind = answers.Kind.GENRE, title: str | None = None,
            state: answers.State = answers.State.WAITING) -> answers.Recorded:
    """An answer about ``content_id`` as the phone was dealt it."""
    return answers.Recorded(
        arrival=arrival,
        answer=answers.Answer(
            phone="phone-a", answer_id=f"a{arrival}", content_id=content_id, artist="",
            title=f"track {content_id}" if title is None else title,
            location=_location(cfg, content_id), kind=kind, value=value,
            phone_time=f"2026-12-01T10:00:{arrival:02d}.000000Z",
        ),
        state=state,
    )


def _plan(cfg, *history, removing=()) -> genres.GenrePlan:
    with opened(cfg) as db:
        return genres.plan_genres(
            cfg, db, declared=active_taxonomy.load(cfg), registry=tree_registry.read(cfg),
            history=history, removing=removing,
        )


def _only(cfg, *history) -> plan.Planned:
    (one,) = _plan(cfg, *history).answers
    return one


def _database(cfg) -> bytes:
    return Path(cfg.library.db_path).read_bytes()


def test_a_chosen_genre_is_planned_by_tag_set_and_nothing_is_written(machine, silence):
    cfg = machine
    build(cfg, silence, Track("10", MELODIC, MELODIC))
    before, audio = _database(cfg), _file(cfg, "10").read_bytes()

    planned = _plan(cfg, _answer(cfg, "10", DEEP))

    (one,) = planned.answers
    assert (one.answer, one.why) == (genres.GENRE, "")
    assert planned.placed == (one,) and planned.writes
    (made,) = planned.sets
    assert made.genre == DEEP and [item.content_id for item in made.writes] == ["10"]
    assert genres.identity(planned)["sets"] == [{"genre": DEEP, "digest": made.digest}]
    assert _database(cfg) == before and _file(cfg, "10").read_bytes() == audio


def test_a_non_electronic_genre_is_planned_as_a_write_into_its_folder(machine, silence):
    """U1064-b: a folder under NonElectronic chosen on the phone is ``tag set``'s write,
    filing the row in that folder, as a bucket's genre is."""
    cfg = machine
    build(cfg, silence, Track("10", MELODIC, MELODIC), Track("11", MELODIC, MELODIC))
    declared = active_taxonomy.load(cfg)
    offered = {(one.parent, one.folder): one.genre for one in genres.folders(declared)}
    rock, pop = offered[("NonElectronic", "Rock")], offered[("NonElectronic", "Pop")]

    planned = _plan(cfg, _answer(cfg, "10", rock), _answer(cfg, "11", pop, arrival=2))

    assert [(one.answer, one.why) for one in planned.answers] == [(genres.GENRE, "")] * 2
    assert {made.genre: [item.content_id for item in made.writes] for made in planned.sets} == {
        rock: ["10"], pop: ["11"]}
    assert declared.named_folder(rock) == ("non_electronic", "rock")
    assert declared.named_folder(pop) == ("non_electronic", "pop")


def test_a_verified_answer_is_a_record_only_and_never_makes_a_pass(machine, silence):
    cfg = machine
    build(cfg, silence, Track("10", MELODIC, MELODIC))
    verified = _answer(cfg, "10", answers.GENRE_VERIFIED)

    planned = _plan(cfg, verified)

    assert [(one.answer, one.why) for one in planned.answers] == [(plan.NO_EFFECT, genres.VERIFIED)]
    assert planned.sets == () and not planned.writes and planned.placed == ()
    assert genres.waiting([verified]) == (verified,) and genres.to_write([verified]) == ()


def test_a_genre_the_taxonomy_no_longer_holds_is_kept_with_that_reason(machine, silence):
    cfg = machine
    build(cfg, silence, Track("10", MELODIC, MELODIC))

    one = _only(cfg, _answer(cfg, "10", "Zydeco"))

    assert (one.answer, one.why) == (plan.KEPT, genres.UNDECLARED)


def test_a_row_the_pass_removes_gets_the_removal_alone_and_a_dislike_kept_does_not(machine, silence):
    cfg = machine
    build(cfg, silence, Track("10", MELODIC, MELODIC))
    dislike = _answer(cfg, "10", "", arrival=1, kind=answers.Kind.DISLIKE)
    chosen = _answer(cfg, "10", DEEP, arrival=2)

    planned = _plan(cfg, dislike, chosen, removing=("10",))

    assert [(one.arrival, one.answer, one.why) for one in planned.answers] == [
        (2, plan.NO_EFFECT, genres.DISLIKED)
    ]
    assert planned.sets == ()
    # A dislike the swipe plan keeps or leaves removes nothing, so the genre goes ahead.
    assert [one.arrival for one in _plan(cfg, dislike, chosen).placed] == [2]


def test_a_row_not_the_track_shown_waits_and_a_gone_row_is_no_effect(machine, silence):
    cfg = machine
    build(cfg, silence, Track("10", MELODIC, MELODIC), Track("11", MELODIC, MELODIC, deleted=True))

    planned = _plan(
        cfg, _answer(cfg, "10", DEEP, title="another track"), _answer(cfg, "11", DEEP, arrival=2)
    )

    assert [(one.answer, one.why) for one in planned.answers] == [
        (plan.LEFT, plan.NOT_SHOWN), (plan.NO_EFFECT, plan.ALREADY_REMOVED)
    ]


def test_tag_sets_own_outcomes_become_the_answers(machine, silence):
    cfg = machine
    build(
        cfg, silence, Track("10", DEEP, DEEP), Track("11", OLD, UNREADABLE), Track("12", OLD, OLD)
    )
    assert tags.write_tag_values(_file(cfg, "12"), "genre", [OLD, MELODIC])
    # A GENRE A PERSON SET IS MARKED (U1025); unmarked, row 10 is written for it.
    assert tags.write_tags(_file(cfg, "10"), {"genrehand": "2026-11-30"})

    planned = _plan(
        cfg, _answer(cfg, "10", DEEP), _answer(cfg, "11", DEEP, arrival=2),
        _answer(cfg, "12", DEEP, arrival=3),
    )

    assert [(one.answer, one.why) for one in planned.answers] == [
        (plan.NO_EFFECT, genres.ALREADY),
        (plan.LEFT, f"{genres.UNREADABLE} (file-unreadable)"),
        (plan.KEPT, genres.MULTI_VALUED),
    ]
    assert not planned.writes


def test_two_rows_to_two_genres_are_two_tag_set_plans_in_one_identity(machine, silence):
    cfg = machine
    build(cfg, silence, Track("10", OLD, OLD), Track("11", OLD, OLD))
    deep, melodic = _answer(cfg, "10", DEEP), _answer(cfg, "11", MELODIC, arrival=2)

    planned = _plan(cfg, melodic, deep)

    assert [made.genre for made in planned.sets] == sorted([DEEP, MELODIC])
    assert [one.arrival for one in planned.placed] == [1, 2]
    moved = _plan(cfg, deep, _answer(cfg, "11", OLD, arrival=2))
    assert genres.identity(moved) != genres.identity(planned)


def test_the_write_is_tag_sets_on_file_and_row_and_records_the_folder_left(acknowledged, silence):
    cfg = acknowledged
    build(cfg, silence, Track("10", MELODIC, MELODIC), Track("11", OLD, OLD))
    before = _content(cfg)
    planned = _plan(cfg, _answer(cfg, "10", DEEP))

    with opened(cfg) as db:
        done = genres.apply_genres(
            cfg, db, planned, declared=active_taxonomy.load(cfg),
            analysis_roots=[Path(cfg.library.root) / "analysis"],
        )

    assert done.applied == planned.placed and done.unwritten == ()
    (written,) = done.written
    assert written.written == 1 and written.files.read_back == ("10",)
    assert _genres(cfg, "10", "11") == [DEEP, OLD]
    assert tags.read_tag(_file(cfg, "10"), "genre") == DEEP
    # A GENRE CHOSEN ON THE PHONE IS MARKED SET BY HAND (U1025), row 11 untouched.
    assert tags.read_tag(_file(cfg, "10"), "genrehand") == date.today().isoformat()
    assert tags.read_tag(_file(cfg, "11"), "genrehand") is None
    assert moved_columns(before, _content(cfg)) == {"10": {"GenreID"}}
    (item,) = planned.sets[0].writes
    assert item.leaves and genre_moves.read(cfg).get("10") == frozenset({item.leaves})


def test_a_file_that_moved_since_the_plan_leaves_its_answer_waiting(acknowledged, silence):
    cfg = acknowledged
    build(cfg, silence, Track("10", MELODIC, MELODIC), Track("11", MELODIC, MELODIC))
    planned = _plan(cfg, _answer(cfg, "10", DEEP), _answer(cfg, "11", DEEP, arrival=2))
    assert tags.write_genre(_file(cfg, "11"), OLD)

    with opened(cfg) as db:
        done = genres.apply_genres(
            cfg, db, planned, declared=active_taxonomy.load(cfg),
            analysis_roots=[Path(cfg.library.root) / "analysis"],
        )

    assert [one.arrival for one in done.applied] == [1]
    assert [one.arrival for one in done.unwritten] == [2]
    assert _genres(cfg, "10", "11") == [DEEP, MELODIC]


def test_a_genre_answer_already_settled_is_never_planned_again(machine, silence):
    cfg = machine
    build(cfg, silence, Track("10", MELODIC, MELODIC))
    applied = _answer(cfg, "10", DEEP, state=answers.State.APPLIED)

    planned = _plan(cfg, applied)

    # A genre a person changed by hand after the phone's was applied is not written back.
    assert planned.answers == () and planned.sets == ()
    assert genres.waiting([applied]) == () and genres.to_write([applied]) == ()
