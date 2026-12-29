"""U1230: an answer still applies after its track gains, changes or loses its key and tempo head,
an earlier answer a later one replaced settles, and the count of swipes waiting names only the
answers a pass would write something for.

The comparison is held on its own, in both directions, then for every kind of answer on the
swipe plan's disposable library, a dislike above all: it is removed with no person at its gate,
so every other difference keeps the row. D1 applies."""

from __future__ import annotations

import dataclasses
import json
import os
import sqlite3
from types import SimpleNamespace

import pytest

from cratekit.core import active_taxonomy, config, session, tags, tree_registry
from cratekit.core.config_schema import PrefixMapping
from cratekit.core.exit_codes import ExitCode
from cratekit.swipe import (
    answers,
    apply_cli,
    approve,
    auto_apply,
    energies,
    favourites,
    genres,
    left,
    marks,
    plan,
    rules,
    status,
    store,
    vocals,
)
from cratekit.swipe import apply as engine
from tests.cli_drive import drive
from tests.test_genre_favorites import DEEP
from tests.test_swipe_apply import _answer as _decide
from tests.test_swipe_apply import _database, _file, _gated, _rows
from tests.test_swipe_apply import on as on  # noqa: PLC0414
from tests.test_swipe_apply_genres import TECH, _genre, _prepare, _row_genre
from tests.test_swipe_apply_genres import silence as silence  # noqa: PLC0414
from tests.test_swipe_auto_apply import FOUR_DAYS, _backed_up
from tests.test_swipe_genres import opened
from tests.test_swipe_plan import _kept_by, _sql
from tests.test_swipe_plan import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_swipe_plan import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_swipe_plan import cfg as cfg  # noqa: PLC0414
from tests.test_swipe_plan import db as db  # noqa: PLC0414
from tests.test_swipe_plan import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_swipe_plan import library as library  # noqa: PLC0414
from tests.test_swipe_plan import offline as offline  # noqa: PLC0414
from tests.test_swipe_plan import titled as titled  # noqa: PLC0414
from tests.test_swipe_plan import tree as tree  # noqa: PLC0414

K = answers.Kind
WAITING, APPLIED = answers.State.WAITING, answers.State.APPLIED

#: Titles a row and its deal may carry and still name one track, by what differs.
SAME = {
    "head added": ("Slow Lantern", "05A - 124 - Slow Lantern"),
    "head taken off": ("05A - 124 - Slow Lantern", "Slow Lantern"),
    "key changed": ("05A - 124 - Slow Lantern", "11B - 124 - Slow Lantern"),
    "tempo changed": ("05A - 124 - Slow Lantern", "05A - 98 - Slow Lantern"),
    "key padded": ("5A - 124 - Slow Lantern", "05A - 124 - Slow Lantern"),
    "head set close": ("Slow Lantern", "5A-124-Slow Lantern"),
    "accents in two forms": ("Cafe\u0301", "05A - 124 - Caf\u00e9"),
    "a title that begins with a number": ("99 Lanterns", "05A - 124 - 99 Lanterns"),
    "a marker beside the head on both": ("[lossy] Slow Lantern", "05A - 124 - [lossy] Slow Lantern"),
    "nothing": ("05A - 124 -", "05A - 124 -"),
}

#: Titles that differ by anything else, each read as another track both ways round.
OTHER = {
    "another title": ("Slow Lantern", "Quick Lantern"),
    "another title past one head": ("Slow Lantern", "05A - 124 - Quick Lantern"),
    "another version": ("05A - 124 - Slow Lantern", "05A - 124 - Slow Lantern (Dub)"),
    "case": ("Slow Lantern", "05A - 124 - slow lantern"),
    "a number that is no head": ("99 - Lantern", "98 - Lantern"),
    "a number taken off": ("99 - Lantern", "Lantern"),
    "a tempo with no key": ("Slow Lantern", "124 - Slow Lantern"),
    "a key with no tempo": ("Slow Lantern", "05A - Slow Lantern"),
    "a key off the wheel": ("Slow Lantern", "13A - 124 - Slow Lantern"),
    "a lower case key": ("Slow Lantern", "05a - 124 - Slow Lantern"),
    "a head at the end": ("Slow Lantern", "Slow Lantern - 05A - 124"),
    "a second head": ("Slow Lantern", "05A - 124 - 06A - 125 - Slow Lantern"),
    "a lossy marker": ("Slow Lantern", "05A - 124 - [lossy] Slow Lantern"),
    "a head and no title": ("", "05A - 124 -"),
    "two heads and no title": ("05A - 124 -", "06A - 125 -"),
    "no title": ("Slow Lantern", ""),
}


def _dealt(title: str, *, artist: str = "Nadir Voss", location: str = "/made-up/one.flac") -> answers.Answer:
    return answers.Answer(
        phone="phone-a", answer_id="a1", content_id="1", artist=artist, title=title,
        location=location, kind=K.DISLIKE, value="", phone_time="2026-12-01T10:00:00.000000Z",
    )


def _row(title: str | None, *, artist: str = "Nadir Voss", location: str = "/made-up/one.flac"):
    return SimpleNamespace(ArtistName=artist, Title=title, FolderPath=location)


@pytest.mark.parametrize("name", sorted(SAME))
def test_a_title_differing_by_its_key_and_tempo_head_alone_is_the_track_shown(name):
    one, two = SAME[name]
    assert plan._shown(_dealt(one), _row(two)) and plan._shown(_dealt(two), _row(one))


@pytest.mark.parametrize("name", sorted(OTHER))
def test_a_title_differing_by_anything_else_is_not_the_track_shown(name):
    one, two = OTHER[name]
    assert not plan._shown(_dealt(one), _row(two)) and not plan._shown(_dealt(two), _row(one))


@pytest.mark.parametrize("shown", ["Slow Lantern", "05A - 124 - Slow Lantern"])
def test_another_artist_or_another_file_is_not_the_track_shown_whatever_the_head(shown):
    dealt, now = _dealt(shown), "11B - 98 - Slow Lantern"
    assert plan._shown(dealt, _row(now))
    assert not plan._shown(dealt, _row(now, artist="Nadir Vos"))
    assert not plan._shown(dealt, _row(now, artist=""))
    assert not plan._shown(dealt, _row(now, location="/made-up/two.flac"))
    assert not plan._shown(dealt, _row(None))


# Each kind of answer, on the library


#: What a row's title becomes after the deal, and whether it is still the track dealt. Row 1
#: is dealt ``track 1`` by the phone, or with a head where the case says so.
SINCE = {
    "head added": ("track 1", "05A - 124 - track 1", True),
    "head changed": ("05A - 124 - track 1", "11B - 98 - track 1", True),
    "head taken off": ("05A - 124 - track 1", "track 1", True),
    "title past the head": ("track 1", "05A - 124 - track one", False),
    "a number that is no head": ("track 1", "124 - track 1", False),
}


def _recorded(cfg, kind: answers.Kind, value: str = "", *, arrival: int = 1, title: str = "track 1",
              row: str = "1", phone: str = "phone-a", state: answers.State = WAITING,
              at: int | None = None) -> answers.Recorded:
    return answers.Recorded(
        arrival=arrival,
        answer=answers.Answer(
            phone=phone, answer_id=f"a{arrival}", content_id=row, artist="", title=title,
            location=f"{cfg.library.root}/Music/track {row}.flac", kind=kind, value=value,
            phone_time=f"2026-12-01T10:00:{arrival if at is None else at:02d}.000000Z",
        ),
        state=state,
    )


def _titled(db, title: str, row: str = "1") -> None:
    db.get_content(ID=row).Title = title
    db.session.commit()


@pytest.mark.parametrize("name", sorted(SINCE))
def test_a_dislike_is_offered_after_its_head_changed_and_left_for_any_other_difference(tree, db, name):
    dealt, now, same = SINCE[name]
    tree.playlist(DEEP, "Med", "1")
    _titled(db, now)
    (one,) = plan.plan_swipe(
        tree.cfg, db, dislikes=(_recorded(tree.cfg, K.DISLIKE, title=dealt),)
    ).answers
    assert (one.answer, one.why) == ((plan.OFFERED, "") if same else (plan.LEFT, plan.NOT_SHOWN))


@pytest.mark.parametrize("column", ["ArtistName", "FolderPath"])
def test_a_dislike_whose_head_changed_with_its_artist_or_its_file_is_left(tree, db, column):
    """A looser title never excuses another artist or a moved file."""
    tree.playlist(DEEP, "Med", "1")
    _titled(db, "05A - 124 - track 1")
    row = db.get_content(ID="1")
    if column == "ArtistName":
        row.ArtistID = db.add_artist("Somebody Else").ID
    else:
        row.FolderPath = f"{tree.cfg.library.root}/Music/moved.flac"
    db.session.commit()
    (one,) = plan.plan_swipe(tree.cfg, db, dislikes=(_recorded(tree.cfg, K.DISLIKE),)).answers
    assert (one.answer, one.why) == (plan.LEFT, plan.NOT_SHOWN)


def test_a_dislike_whose_head_changed_is_still_kept_by_a_playlist_of_yours(tree, db):
    _kept_by(db, "Warmup", "1")
    _titled(db, "05A - 124 - track 1")
    (one,) = plan.plan_swipe(tree.cfg, db, dislikes=(_recorded(tree.cfg, K.DISLIKE),)).answers
    assert (one.answer, one.kept_by) == (plan.KEPT, ("Warmup",))


@pytest.fixture
def home(tree, db, on, silence):
    """Rows 1 to 3 in Deep House's Med on real containers carrying Deep House, All Favorites
    made, row 2 in a playlist of yours, and the database closed."""
    tree.source()
    return _prepare(tree, db, on, silence, yours=True)


def _retitled(cfg, title: str, row: str = "1") -> None:
    _sql(cfg, "UPDATE djmdContent SET Title = ? WHERE ID = ?", title, row)


def _planned(cfg, *history: answers.Recorded) -> engine.ApplyPlan:
    with opened(cfg) as db:
        return engine.plan_apply(
            cfg, db, declared=active_taxonomy.load(cfg), registry=tree_registry.read(cfg), records=(),
            history=history,
        )


#: Each kind of answer but the dislike: its value, and the action it gets on the track shown
#: and on another.
KINDS = {
    K.GENRE: (TECH.display, genres.GENRE, plan.LEFT),
    K.ENERGY: ("high", energies.ENERGY, plan.LEFT),
    K.VOCALS: ("yes", vocals.VOCALS, plan.NO_EFFECT),
    K.FAVORITE: ("", favourites.FAVOURITE, plan.LEFT),
}


@pytest.mark.parametrize("kind", sorted(KINDS))
@pytest.mark.parametrize("name", sorted(SINCE))
def test_every_other_kind_of_answer_reads_the_same_rule(home, kind, name):
    dealt, now, same = SINCE[name]
    value, acts, otherwise = KINDS[kind]
    _retitled(home, now)
    (one,) = _planned(home, _recorded(home, kind, value, title=dealt)).answers
    if same:
        assert one.answer == acts, one
    else:
        assert (one.answer, one.why) == (otherwise, plan.NOT_SHOWN)


def test_liked_and_metadata_mytags_vocals_read_the_same_rule(tree, db):
    cfg = tree.cfg
    likes = rules.Context(settings=rules.Settings(like=rules.LIKE_PLAYLIST))
    history = (_recorded(cfg, K.LIKE), _recorded(cfg, K.VOCALS, "no", arrival=2))
    for title, held in (("05A - 124 - track 1", True), ("05A - 124 - track one", False)):
        _titled(db, title)
        planned = marks.plan_marks(db, history=history, context=likes)
        assert [one.adds for one in planned.mirrors if one.adds] == ([("1",)] if held else [])
        assert vocals.hand_answers(db, history) == ({"1": "no"} if held else {})


# An earlier answer a later one replaced


@pytest.mark.parametrize("applied_first", [True, False])
def test_a_genre_answer_a_later_one_replaced_settles_in_either_arrival_order(home, applied_first):
    """The later answer by the phone's time stands, applied already or on this pass; the earlier
    one settles beside it, and beside an answer of another row that made the pass."""
    early = _recorded(home, K.GENRE, DEEP.display, arrival=3 if applied_first else 1, at=1)
    late = _recorded(home, K.GENRE, TECH.display, arrival=1 if applied_first else 3, at=9,
                     state=APPLIED if applied_first else WAITING)
    other = _recorded(home, K.GENRE, TECH.display, arrival=4, row="2", title="track 2")
    planned = _planned(home, early, late, other)
    assert [(one.arrival, one.answer, one.why) for one in planned.genred.replaced] == [
        (early.arrival, plan.NO_EFFECT, genres.REPLACED)
    ]
    assert [one.arrival for one in planned.genred.placed] == ([4] if applied_first else [3, 4])
    assert early.arrival in {one.arrival for one in planned.genred.settled}
    assert genres.identity(planned.genred)["replaced"][0]["arrival"] == early.arrival
    assert "replaced" not in genres.identity(_planned(home, other).genred)


def test_a_replaced_genre_settles_beside_any_work_with_no_other_genre_chosen(home):
    """The answers already stuck so: the later one applied long ago, and a pass for another kind."""
    history = (
        _recorded(home, K.GENRE, TECH.display, arrival=1, at=9, state=APPLIED),
        _recorded(home, K.GENRE, DEEP.display, arrival=2, at=1),
        _recorded(home, K.FAVORITE, arrival=3, row="3", title="track 3"),
    )
    planned = _planned(home, *history)
    assert [one.arrival for one in planned.genred.settled] == [2] and not planned.genred.placed
    assert [one.arrival for one in planned.answers] == [3, 2], "and the screen names it"


def test_only_an_answer_still_waiting_is_replaced_and_only_by_its_own_kind_and_row(cfg):
    history = [
        _recorded(cfg, K.VOCALS, "yes", arrival=1),
        _recorded(cfg, K.VOCALS, "no", arrival=2),
        _recorded(cfg, K.GENRE, DEEP.display, arrival=3),
        _recorded(cfg, K.ENERGY, "low", arrival=4, state=APPLIED),
        _recorded(cfg, K.ENERGY, "high", arrival=5),
        _recorded(cfg, K.VOCALS, "yes", arrival=6, row="2"),
    ]
    assert {kind: [one.arrival for one in answers.replaced(history, kind)] for kind in KINDS if
            kind is not K.FAVORITE} == {K.VOCALS: [1], K.GENRE: [], K.ENERGY: []}
    assert energies.replaced(history) == () and [one.arrival for one in vocals.replaced(history)] == [1]


# The answers alone: which wait on nobody


def test_each_waiting_answer_no_pass_writes_for_is_named_from_the_answers_alone(cfg):
    history = [
        # Row 1: two phones' dislikes are one removal that settles both.
        _recorded(cfg, K.DISLIKE, arrival=1), _recorded(cfg, K.DISLIKE, arrival=2, phone="phone-b"),
        # Row 2: a dislike another phone's later like stands over.
        _recorded(cfg, K.DISLIKE, arrival=3, row="2"),
        _recorded(cfg, K.LIKE, arrival=4, row="2", phone="phone-b"),
        # Row 3: a favourite of each phone, and one its own phone's later favourite stands over.
        _recorded(cfg, K.FAVORITE, arrival=5, row="3"), _recorded(cfg, K.FAVORITE, arrival=6, row="3"),
        _recorded(cfg, K.FAVORITE, arrival=7, row="3", phone="phone-b"),
        # Row 4: a favourite over a dislike, and a genre confirmed.
        _recorded(cfg, K.DISLIKE, arrival=8, row="4"), _recorded(cfg, K.FAVORITE, arrival=9, row="4"),
        _recorded(cfg, K.GENRE, answers.GENRE_VERIFIED, arrival=10, row="4"),
        # Row 5: a genre over an earlier one, and a dislike applied over an earlier one waiting.
        _recorded(cfg, K.GENRE, DEEP.display, arrival=11, row="5"),
        _recorded(cfg, K.GENRE, TECH.display, arrival=12, row="5"),
        _recorded(cfg, K.DISLIKE, arrival=13, row="5"),
        _recorded(cfg, K.DISLIKE, arrival=14, row="5", state=APPLIED),
        _recorded(cfg, K.SKIP, arrival=15, row="6"),
    ]
    assert answers.idle(history) == {
        **dict.fromkeys((3, 5, 8, 11, 13), answers.LATER_STANDS), 10: answers.RECORD_ONLY,
    }


# The count is what a pass would act on


def _send(cfg, *sent: tuple) -> None:
    """Each ``(row, kind, value, title)``, with ``phone`` and ``at`` after it when they matter,
    recorded as the phone service records a batch."""
    with store.open_store(cfg) as held:
        already = len(store.history(held))
        made = [
            dataclasses.replace(
                _recorded(cfg, kind, value, row=row, title=title, arrival=already + index + 1,
                          phone=(more[0] if more else "phone-a"),
                          at=(more[1] if len(more) > 1 else None)).answer,
            )
            for index, (row, kind, value, title, *more) in enumerate(sent)
        ]
        store.record(held, made, now="2026-12-01T11:00:00Z")


def _settled(cfg, arrival: int, state: answers.State = APPLIED) -> None:
    with store.open_store(cfg) as held:
        store.settle(held, (arrival,), state)


def _count(cfg) -> int:
    """The count the glance reads, the one Stats reads held to it."""
    found = status.read(cfg)["waiting"]
    with store.open_store(cfg) as held:
        from datetime import datetime, timezone

        from cratekit.swipe import deal_cli

        shared = status.shares(held.conn, cfg=cfg, now=datetime.now(timezone.utc), waits=deal_cli.waits(cfg))
    assert {phone: one["waiting"] for phone, one in shared["phones"].items() if one["waiting"]} == found
    assert shared["all"]["waiting"] == sum(found.values())
    return sum(found.values())


def _states(cfg) -> dict[int, tuple[str, str]]:
    with store.open_store(cfg) as held:
        return {one.arrival: (str(one.state), one.reason) for one in store.history(held)}


def _waits(cfg) -> dict[int, str | None]:
    """What ``swipe verdicts`` says beside each waiting answer."""
    code, out = drive(["swipe", "verdicts", "--state", "waiting"])
    assert code == int(ExitCode.OK), out
    return {one["arrival"]: one["waits"] for one in out["data"]["items"]}


def test_answers_stuck_by_a_head_apply_the_replaced_settle_and_nothing_is_left_waiting(
    home, tmp_path, offline
):
    """The live case: two titles headed since the deal, and a genre a later one already
    replaced, all applied or settled in one pass that writes each once."""
    cfg = home
    _retitled(cfg, "05A - 124 - track 1")
    _retitled(cfg, "11B - 98 - track 2", row="2")
    _send(cfg, ("1", K.GENRE, TECH.display, "track 1"), ("2", K.GENRE, TECH.display, "05A - 98 - track 2"),
          ("3", K.GENRE, TECH.display, "track 3", "phone-a", 9))
    _settled(cfg, 3)
    _send(cfg, ("3", K.GENRE, DEEP.display, "track 3", "phone-a", 1))
    assert _count(cfg) == 2
    refused = _gated()
    assert _count(cfg) == 2 and len(refused["cause"]["detail"]["shown"]["genres"]) == 2
    code, out = _decide(refused)
    assert code == int(ExitCode.OK), out
    assert (_genre(cfg, "1"), _row_genre(cfg, "2")) == (TECH.display, TECH.display)
    assert _genre(cfg, "3") == DEEP.display, "the answer a later one replaced is never applied"
    assert _states(cfg) == {
        1: ("applied", ""), 2: ("applied", ""), 3: ("applied", ""), 4: ("no effect", genres.REPLACED),
    }
    assert _count(cfg) == 0
    before = _database(cfg)
    code, out = drive(["swipe", "apply"])
    assert code == int(ExitCode.OK) and out["outcome"] == "no_op", out
    assert _database(cfg) == before


def test_an_answer_left_as_not_the_track_shown_is_not_counted_and_is_named_with_why(
    home, tmp_path, offline
):
    """Counted until a plan has read the library, never after, and named where a person looks;
    counted again once a plan reads the track the phone was shown."""
    cfg = home
    _retitled(cfg, "05A - 124 - another title")
    _send(cfg, ("1", K.DISLIKE, "", "track 1"), ("1", K.GENRE, TECH.display, "track 1"))
    assert _count(cfg) == 2 and set(_waits(cfg).values()) != {None}
    before = _database(cfg)
    code, out = drive(["swipe", "apply"])
    assert code == int(ExitCode.OK) and out["outcome"] == "no_op", out
    assert _count(cfg) == 0 and status.read(cfg)["reason"] == status.NONE
    assert _waits(cfg) == dict.fromkeys((1, 2), f"waits: left, {plan.NOT_SHOWN}")
    assert "track 1 (dislike): left, " + plan.NOT_SHOWN in apply_cli.left_said(cfg)
    assert {state for state, _why in _states(cfg).values()} == {"waiting"}
    assert _database(cfg) == before and _file(cfg, "1").exists()
    _retitled(cfg, "05A - 124 - track 1")
    assert apply_cli.waiting_plan(cfg).anything
    assert _count(cfg) == 2 and apply_cli.left_said(cfg) == ""


def test_the_count_is_what_the_gate_would_act_on_whatever_else_waits(home, tmp_path, offline):
    """Offered and joined, kept, left, replaced, confirmed, chosen and moved, at one gate: the
    count is the answers the gate writes for, and applying leaves only the left one waiting."""
    cfg = home
    _retitled(cfg, "05A - 124 - track 1")
    _send(
        cfg,
        ("1", K.DISLIKE, "", "track 1"), ("1", K.DISLIKE, "", "track 1", "phone-b"),   # both removed
        ("2", K.DISLIKE, "", "track 2"),                                                # kept
        ("2", K.GENRE, DEEP.display, "track 2"), ("2", K.GENRE, TECH.display, "track 2"),  # replaced, chosen
        ("3", K.GENRE, answers.GENRE_VERIFIED, "track 3"),                              # a record only
        ("3", K.FAVORITE, "", "track 3"),                                               # placed
        ("3", K.VOCALS, "no", "track 3"),                                               # applied
        ("4", K.DISLIKE, "", "another title"),                                          # left
    )
    planned = apply_cli.waiting_plan(cfg)
    acted = {one.arrival for one in planned.answers if planned.action(one) in (
        plan.OFFERED, genres.GENRE, favourites.FAVOURITE, vocals.VOCALS)}
    acted |= {arrival for one in planned.offered for arrival in one.joined}
    assert acted == {1, 2, 5, 7, 8} and _count(cfg) == len(acted)
    shown = approve.shown(cfg)["counts"]
    assert shown == {"remove": 1, "favourite": 1, "genres": 1, "vocals": 1, "energy": 0}
    code, out = _decide(_gated())
    assert code == int(ExitCode.OK), out
    states = _states(cfg)
    assert {arrival for arrival, (state, _why) in states.items() if state == "applied"} == acted
    assert [arrival for arrival, (state, _why) in states.items() if state == "waiting"] == [9]
    assert _count(cfg) == 0 and "1" not in _rows(cfg) and {"2", "3", "4"} <= _rows(cfg)


def test_an_unattended_plan_says_nothing_of_the_answers_it_did_not_read(home, tmp_path, offline):
    cfg = home
    _retitled(cfg, "another title")
    _send(cfg, ("1", K.GENRE, TECH.display, "track 1"), ("1", K.DISLIKE, "", "track 1"),
          ("3", K.DISLIKE, "", "track 3"))
    drive(["swipe", "apply", "--unattended"])
    # The genre is counted: the unattended plan never read it. Row 1's dislike is not.
    assert _count(cfg) == 2
    apply_cli.waiting_plan(cfg)
    assert _count(cfg) == 1
    code, out = drive(["swipe", "apply", "--unattended"])
    assert _count(cfg) == 1, "what the full plan said of the genre still stands"


def test_a_plan_made_with_the_volume_away_changes_no_count(home, tmp_path, offline, monkeypatch):
    """A file unread because the volume is away says nothing of its answer."""
    from cratekit.core.cause import refuse

    cfg = home
    _retitled(cfg, "another title")
    _send(cfg, ("1", K.GENRE, TECH.display, "track 1"))

    def away(*_args, **_kwargs):
        raise refuse("library-volume-unmounted", "made up")

    with monkeypatch.context() as patched:
        patched.setattr(session, "assert_volume_identity", away)
        assert not apply_cli.waiting_plan(cfg).anything
    assert _count(cfg) == 1
    apply_cli.waiting_plan(cfg)
    assert _count(cfg) == 0


# What a plan said holds only while what it read does


def _release(cfg) -> None:
    """Row 2 taken out of the playlist of yours that keeps it."""
    _sql(cfg, "UPDATE djmdSongPlaylist SET rb_local_deleted = 1 WHERE ContentID = '2' AND PlaylistID IN "
              "(SELECT ID FROM djmdPlaylist WHERE Name = 'Warmup')")


@pytest.fixture
def unattended(home, monkeypatch):
    """``home`` with a phone's sync applying on its own and both backups four days old."""
    cfg = dataclasses.replace(home, swipe=dataclasses.replace(home.swipe, auto_apply=True))
    monkeypatch.setattr(config, "load", lambda *_args, **_kwargs: cfg)
    _backed_up(cfg, files=FOUR_DAYS, database=FOUR_DAYS)
    return cfg


def test_a_genre_left_for_its_file_is_counted_again_once_the_file_is_back(home, tmp_path, offline):
    cfg = home
    _send(cfg, ("1", K.GENRE, TECH.display, "track 1"))
    aside = _file(cfg, "1").rename(_file(cfg, "1").with_suffix(".aside"))
    assert not apply_cli.waiting_plan(cfg).anything and _count(cfg) == 0
    aside.rename(_file(cfg, "1"))
    assert _count(cfg) == 1 and apply_cli.waiting_plan(cfg).anything


def test_a_kept_dislike_is_counted_again_once_no_playlist_of_yours_holds_it(home, tmp_path, offline):
    cfg = home
    _send(cfg, ("2", K.DISLIKE, "", "track 2"))
    assert not apply_cli.waiting_plan(cfg).anything and _count(cfg) == 0
    _release(cfg)
    assert _count(cfg) == 1 and _waits(cfg) != {1: None}
    assert apply_cli.waiting_plan(cfg).anything and _count(cfg) == 1


def test_a_kept_dislike_released_while_rekordbox_is_open_waits_for_it_to_quit(
    unattended, tmp_path, offline, monkeypatch
):
    """The menu bar app applies at the quit only while the count and the reason say so."""
    from cratekit.core import rb_writer

    cfg = unattended
    _send(cfg, ("2", K.DISLIKE, "", "track 2"))
    drive(["swipe", "serve", "--apply-waiting"])
    assert _count(cfg) == 0
    _release(cfg)
    with monkeypatch.context() as patched:
        patched.setattr(rb_writer, "rekordbox_running", lambda: True)
        drive(["swipe", "serve", "--apply-waiting"])
    assert _count(cfg) == 1 and status.read(cfg)["reason"] == status.REKORDBOX_OPEN


def test_an_undo_that_leaves_another_phones_dislike_standing_counts_it_again(home, tmp_path, offline):
    cfg = home
    _send(cfg, ("1", K.DISLIKE, "", "track 1", "phone-b", 1), ("1", K.DISLIKE, "", "old title", "phone-a", 2))
    assert not apply_cli.waiting_plan(cfg).anything and _count(cfg) == 0
    _send(cfg, ("1", K.UNDO, "", "track 1", "phone-a", 9))
    assert _count(cfg) == 1 and "not the track" not in str(_waits(cfg))
    assert apply_cli.waiting_plan(cfg).anything


def test_an_answer_finished_or_not_the_track_shown_stands_whatever_is_written_since(home, tmp_path, offline):
    """Else every write to the library would hand a person answers with nothing to do for them."""
    cfg = home
    _retitled(cfg, "another title")
    _sql(cfg, "UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = '2'")
    _send(cfg, ("1", K.GENRE, TECH.display, "track 1"), ("2", K.GENRE, DEEP.display, "track 2"))
    planned = apply_cli.waiting_plan(cfg)
    assert [(one.answer, one.why) for one in planned.answers] == [
        (plan.LEFT, plan.NOT_SHOWN), (plan.NO_EFFECT, plan.ALREADY_REMOVED)]
    _retitled(cfg, "a third title")
    os.utime(_file(cfg, "2"), (1, 1))
    assert _count(cfg) == 0


def test_a_reason_rests_on_no_more_than_could_change_it(home, tmp_path, offline):
    """A file holding several genres is not a matter of the database, so a write to it hands
    nobody the answer back, however often; the file rewritten does."""
    cfg = home
    assert tags.write_tag_values(_file(cfg, "1"), "genre", [DEEP.display, TECH.display])
    _send(cfg, ("1", K.GENRE, TECH.display, "track 1"))
    (one,) = apply_cli.waiting_plan(cfg).answers
    assert (one.answer, one.why) == (plan.KEPT, genres.MULTI_VALUED) and _count(cfg) == 0
    _retitled(cfg, "a title of another row", row="3")
    assert _count(cfg) == 0
    assert tags.write_tag_values(_file(cfg, "1"), "genre", [DEEP.display])
    assert _count(cfg) == 1 and apply_cli.waiting_plan(cfg).anything


def test_every_reason_an_answer_waits_for_says_what_it_rests_on():
    """One not named here rests on everything, the three whose library could not be read whole."""
    said = {
        value for module in (plan, genres, energies)
        for name, value in vars(module).items()
        if name.isupper() and isinstance(value, str) and " " in value
    }
    finished = {
        plan.NO_EFFECT, plan.ALREADY_REMOVED, plan.MARKED_WHY, plan.JOINED_WHY, genres.VERIFIED, genres.ALREADY,
        genres.REPLACED, energies.REPLACED, energies.IN_BAND, energies.IN_PEAK, *engine.THIS_PASS,
        genres.NOT_READ_BACK,
    }
    assert {one for one in said - finished if engine._rests(one) == left.EVERYTHING} == {
        energies.NO_TREE, energies.UNREACHED}
    assert engine._rests(vocals.NO_TEMPLATE) == left.EVERYTHING
    assert engine._rests(f"{genres.UNREADABLE} (made up)") == {left.FILE}


def test_a_file_is_looked_for_where_the_prefix_map_puts_it(home, tmp_path, offline, monkeypatch):
    cfg = dataclasses.replace(home, library=dataclasses.replace(
        home.library, location_prefix_map=(PrefixMapping("/Old Disk/lib", str(home.library.root)),)))
    monkeypatch.setattr(config, "load", lambda *_args, **_kwargs: cfg)
    recorded = "/Old Disk/lib/Music/track 1.flac"
    _sql(cfg, "UPDATE djmdContent SET FolderPath = ? WHERE ID = '1'", recorded)
    sent = dataclasses.replace(_recorded(cfg, K.GENRE, TECH.display).answer, location=recorded)
    with store.open_store(cfg) as held:
        store.record(held, [sent], now="2026-12-01T11:00:00Z")
    aside = _file(cfg, "1").rename(_file(cfg, "1").with_suffix(".aside"))
    apply_cli.waiting_plan(cfg)
    assert _count(cfg) == 0
    aside.rename(_file(cfg, "1"))
    assert _count(cfg) == 1


def test_a_change_still_in_the_databases_log_counts_a_kept_dislike_again(home, tmp_path, offline):
    cfg = home
    _send(cfg, ("2", K.DISLIKE, "", "track 2"))
    apply_cli.waiting_plan(cfg)
    assert _count(cfg) == 0
    database = config.state_path("rekordbox_db", cfg)
    database.with_name(f"{database.name}-wal").write_bytes(b"made up")
    assert _count(cfg) == 1


def test_a_change_made_while_the_plan_was_read_counts_the_answer_again(home, tmp_path, offline, monkeypatch):
    cfg = home
    _send(cfg, ("2", K.DISLIKE, "", "track 2"))
    planning = engine.plan_apply

    def meanwhile(*args, **kwargs):
        planned = planning(*args, **kwargs)
        os.utime(config.state_path("rekordbox_db", cfg), (1, 1))
        return planned

    monkeypatch.setattr(engine, "plan_apply", meanwhile)
    assert not apply_cli.waiting_plan(cfg).anything
    assert _count(cfg) == 1


@pytest.mark.parametrize("name", ["tree_registry", "vocal_calibration", "keep", "dislike", "cap"])
def test_what_else_a_plan_reads_counts_an_answer_again_once_it_changes(home, tmp_path, offline, name):
    cfg = home
    _send(cfg, ("2", K.DISLIKE, "", "track 2"))
    with store.open_store(cfg) as held:
        left.keep(held, store.history(held), {1: left.Left("left, made up", left.EVERYTHING)},
                  read=left.facts(held.conn, cfg), now="now")
    assert status.read(cfg)["waiting"] == {}
    if name == "keep":
        cfg = dataclasses.replace(cfg, library=dataclasses.replace(cfg.library, keep_folders=("Made Up",)))
    elif name == "dislike":
        cfg = dataclasses.replace(cfg, swipe=dataclasses.replace(cfg.swipe, dislike="mark"))
    elif name == "cap":
        with store.open_store(cfg) as held, held.immediate() as conn:
            conn.execute("INSERT INTO phones (phone, name, token_hash, paired_at, cap) "
                         "VALUES ('phone-a', 'Made Up', 'x', 'now', 'mark')")
    else:
        path = config.state_path(name, cfg)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(path.read_text() + "\n" if path.exists() else "{}")
        os.utime(path, (1, 1))
    assert status.read(cfg)["waiting"] == {"phone-a": 1}


def test_a_genre_the_taxonomy_no_longer_declares_rests_on_the_taxonomy(home, tmp_path, offline):
    cfg = home
    _send(cfg, ("1", K.GENRE, "Made Up Genre", "track 1"))
    (one,) = apply_cli.waiting_plan(cfg).answers
    assert (one.answer, one.why) == (plan.KEPT, genres.UNDECLARED) and _count(cfg) == 0
    _retitled(cfg, "a title of another row", row="3")
    assert _count(cfg) == 0
    path = config.state_path("taxonomy_active", cfg)
    path.write_text((path.read_text() if path.exists() else "") + "\n# made up\n")
    assert _count(cfg) == 1


def test_what_goes_away_counts_nothing_again(home, tmp_path, offline):
    """A volume away takes the taxonomy and the file with it, and says nothing of the answer."""
    cfg = home
    _send(cfg, ("2", K.DISLIKE, "", "track 2"))
    apply_cli.waiting_plan(cfg)
    taxonomy = config.state_path("taxonomy_active", cfg)
    for path in (_file(cfg, "2"), *([taxonomy] if taxonomy.exists() else [])):
        path.unlink()
    assert _count(cfg) == 0


@pytest.mark.parametrize("kind", [K.GENRE, K.VOCALS])
def test_an_unattended_removal_leaves_no_answer_of_its_row_for_a_person(unattended, tmp_path, offline, kind):
    cfg = unattended
    _send(cfg, ("1", kind, KINDS[kind][0], "track 1"), ("1", K.DISLIKE, "", "track 1"),
          ("3", K.GENRE, TECH.display, "track 3"))
    drive(["swipe", "serve", "--apply-waiting"])
    assert "1" not in _rows(cfg)
    assert _count(cfg) == 1, "row 3's genre alone still waits for a person"
    assert _waits(cfg)[1] == f"waits: no effect, {plan.ALREADY_REMOVED}"


def test_a_pass_that_writes_leaves_what_was_said_of_the_other_rows_standing(unattended, tmp_path, offline):
    """The pass wrote its own plan alone, so a genre left for its file is not counted again."""
    cfg = unattended
    _send(cfg, ("3", K.GENRE, TECH.display, "track 3"))
    _file(cfg, "3").unlink()
    apply_cli.waiting_plan(cfg)
    _send(cfg, ("1", K.DISLIKE, "", "track 1"))
    drive(["swipe", "serve", "--apply-waiting"])
    assert "1" not in _rows(cfg) and _count(cfg) == 0


def test_a_pass_that_settles_an_answer_beside_a_left_one_leaves_it_out(home, tmp_path, offline):
    """An earlier genre settles as replaced on the pass, the later one still not the track shown."""
    cfg = home
    _retitled(cfg, "another title")
    _send(cfg, ("1", K.GENRE, DEEP.display, "track 1"), ("1", K.GENRE, TECH.display, "track 1"),
          ("3", K.FAVORITE, "", "track 3"))
    refused = _gated()
    assert _count(cfg) == 1
    code, out = _decide(refused)
    assert code == int(ExitCode.OK), out
    assert _states(cfg)[1] == ("no effect", genres.REPLACED) and _states(cfg)[2][0] == "waiting"
    assert _count(cfg) == 0


def test_an_answer_that_reaches_a_left_row_while_a_pass_runs_counts_it_again(
    home, tmp_path, offline, monkeypatch
):
    """The pass's own write is carried, never a swipe or an undo made while it ran."""
    cfg = home
    _send(cfg, ("2", K.DISLIKE, "", "another title"), ("3", K.GENRE, TECH.display, "track 3"))
    _retitled(cfg, "track 2", row="2")
    refused, carry = _gated(), left.carry
    assert _count(cfg) == 1

    def meanwhile(*args, **kwargs):
        _send(cfg, ("2", K.DISLIKE, "", "track 2", "phone-b", 1))
        carry(*args, **kwargs)

    monkeypatch.setattr(left, "carry", meanwhile)
    _decide(refused)
    assert _states(cfg)[2][0] == "applied" and _count(cfg) == 2


def test_two_rows_claiming_one_file_stay_left_after_a_pass_writes_that_file(home, tmp_path, offline):
    cfg = home
    _sql(cfg, "UPDATE djmdContent SET FolderPath = (SELECT FolderPath FROM djmdContent WHERE ID = '1') "
              "WHERE ID = '3'")
    _send(cfg, ("1", K.DISLIKE, "", "track 1"), ("1", K.GENRE, TECH.display, "track 1"))
    code, out = _decide(_gated())
    assert code == int(ExitCode.OK), out
    assert _states(cfg)[1][0] == "waiting" and _count(cfg) == 0


def test_a_pass_that_wrote_is_never_failed_by_what_is_kept_after_it(unattended, tmp_path, offline, monkeypatch):
    cfg = unattended
    _send(cfg, ("1", K.DISLIKE, "", "track 1"))

    def locked(*_args, **_kwargs):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(left, "carry", locked)
    code, out = drive(["swipe", "serve", "--apply-waiting"])
    assert out["data"]["summary"]["outcome"] == auto_apply.APPLIED, out
    assert "1" not in _rows(cfg) and _states(cfg)[1][0] == "applied"


def test_a_removed_rows_genre_is_said_finished_though_the_genre_favorites_fail(
    unattended, tmp_path, offline, monkeypatch
):
    from cratekit.core.cause import refuse

    cfg = unattended
    _send(cfg, ("1", K.GENRE, TECH.display, "track 1"), ("1", K.DISLIKE, "", "track 1"))

    def refused(*_args, **_kwargs):
        raise refuse("library-volume-unmounted", "made up")

    monkeypatch.setattr(engine, "genre_half", refused)
    drive(["swipe", "serve", "--apply-waiting"])
    assert "1" not in _rows(cfg) and _count(cfg) == 0


def test_a_row_a_stopped_pass_took_out_has_its_other_answers_finished_too(home):
    dealt = _recorded(home, K.DISLIKE)
    gone = plan.Planned(arrival=1, dealt=dealt.answer, answer=plan.NO_EFFECT, why=plan.ALREADY_REMOVED)
    history = (dealt, _recorded(home, K.GENRE, TECH.display, arrival=2),
               _recorded(home, K.GENRE, TECH.display, arrival=3, row="2"))
    assert set(engine.left_by_removal(engine.ApplyPlan(finishing=(gone,)), history)) == {2}


def test_an_answer_settled_since_is_named_by_nothing(home, tmp_path, offline):
    cfg = home
    _retitled(cfg, "another title")
    _send(cfg, ("1", K.GENRE, TECH.display, "track 1"), ("1", K.VOCALS, "yes", "track 1"))
    apply_cli.waiting_plan(cfg)
    _settled(cfg, 1)
    with store.open_store(cfg) as held:
        assert set(left.unacted(held.conn, cfg)) == {2}


def test_an_answer_held_back_by_this_pass_alone_is_still_counted(home):
    """A band whose genre is written, a genre and a vocals answer whose row leaves: the pass
    has work for the row, and an undone dislike leaves them to the next."""
    leaves = [_recorded(home, K.DISLIKE), _recorded(home, K.GENRE, TECH.display, arrival=2),
              _recorded(home, K.VOCALS, "yes", arrival=3), _recorded(home, K.ENERGY, "high", arrival=4)]
    planned = _planned(home, *leaves)
    assert [one.arrival for one in planned.answers if one.answer == plan.NO_EFFECT] == [3, 2, 4]
    assert engine.left_waiting(planned, leaves) == {}
    history = (_recorded(home, K.GENRE, TECH.display), _recorded(home, K.ENERGY, "high", arrival=2))
    planned = _planned(home, *history)
    assert [one.why for one in planned.energised.answers] == [energies.GENRE_TOO]
    assert engine.left_waiting(planned, history) == {}


@pytest.mark.parametrize("kind", sorted(KINDS))
def test_an_answer_whose_track_was_deleted_since_is_left_out_once_a_plan_has_read_it(home, kind):
    """Its row gone, no pass writes anything for it, so it never waits on a person for good."""
    _sql(home, "UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = '1'")
    history = (_recorded(home, kind, KINDS[kind][0]),)
    planned = _planned(home, *history)
    assert not planned.anything
    assert engine.left_waiting(planned, history) == {
        1: left.Left(f"no effect, {plan.ALREADY_REMOVED}")}


def test_every_phones_dislike_of_a_left_row_is_left_with_it(home):
    _retitled(home, "another title")
    history = (_recorded(home, K.DISLIKE), _recorded(home, K.DISLIKE, arrival=2, phone="phone-b"))
    assert set(engine.left_waiting(_planned(home, *history), history)) == {1, 2}


def test_a_row_a_stopped_pass_took_out_still_has_its_dislike_counted(home):
    """Its row is gone, yet the next pass finishes it, so it is not one written nothing for."""
    dealt = _recorded(home, K.DISLIKE)
    gone = plan.Planned(
        arrival=1, dealt=dealt.answer, answer=plan.NO_EFFECT, why=plan.ALREADY_REMOVED)
    planned = engine.ApplyPlan(
        swiped=plan.SwipePlan(answers=(gone,)), finishing=(gone,), sessions={1: "made-up-session"})
    assert engine.left_waiting(planned, (dealt,)) == {}
    assert set(engine.left_waiting(engine.ApplyPlan(swiped=planned.swiped), (dealt,))) == {1}


def test_every_phones_favourite_of_a_left_row_is_left_with_it(home):
    _retitled(home, "another title")
    history = (_recorded(home, K.FAVORITE), _recorded(home, K.FAVORITE, arrival=2, phone="phone-b"),
               _recorded(home, K.FAVORITE, arrival=3, row="2", title="track 2"))
    assert engine.left_waiting(_planned(home, *history), history) == dict.fromkeys(
        (1, 2), left.Left(f"left, {plan.NOT_SHOWN}"))


def test_a_store_no_plan_has_written_reads_the_answers_alone(home):
    """An older build's store, read by the glance before this one opens it to write."""
    cfg = home
    _send(cfg, ("1", K.GENRE, DEEP.display, "track 1"), ("1", K.GENRE, TECH.display, "track 1"))
    with store.open_store(cfg) as held, held.immediate() as conn:
        conn.execute("DROP TABLE left_waiting")
    assert status.read(cfg)["waiting"] == {"phone-a": 1}


def test_a_review_that_finds_nothing_names_each_answer_left_and_why(home, tmp_path, offline):
    """``Review N swipes...`` never ends on a bare nothing while an answer waits."""
    cfg = home
    _retitled(cfg, "another title")
    _send(cfg, ("1", K.GENRE, TECH.display, "track 1"), ("2", K.GENRE, answers.GENRE_VERIFIED, "track 2"))
    _backed_up(cfg, files=FOUR_DAYS, database=FOUR_DAYS)
    code, out = drive(["swipe", "serve", "--review-waiting"])
    assert code == int(ExitCode.OK), out
    summary = out["data"]["summary"]
    assert summary["outcome"] == auto_apply.NOTHING, json.dumps(summary)
    assert summary["message"].startswith("1 answer(s) stay waiting")
    assert f"track 1 (genre): left, {plan.NOT_SHOWN}" in summary["message"]
    assert "track 2" not in summary["message"]


def test_the_answers_named_after_a_review_are_a_few_and_the_rest_counted(home):
    cfg = home
    _send(cfg, *((str(row), K.GENRE, TECH.display, f"track {row}") for row in range(1, 8)))
    with store.open_store(cfg) as held:
        left.keep(held, store.history(held), {one: left.Left("left, made up") for one in range(1, 8)},
                  read=left.facts(held.conn, cfg), now="now")
    said = apply_cli.left_said(cfg)
    assert said.startswith("7 answer(s)") and said.count("left, made up") == apply_cli.LEFT_NAMED
    assert "and 2 more" in said and "crate swipe verdicts" in said


def test_the_phones_history_says_why_an_answer_waits_on_nobody(home):
    from cratekit.swipe import service

    cfg = home
    _send(cfg, ("1", K.GENRE, DEEP.display, "track 1"), ("1", K.GENRE, TECH.display, "track 1"))
    reply = service.App(cfg)._history(phone="phone-a", query={})
    assert [one["reason"] for one in reply.json()["answers"]] == [
        auto_apply.BY_A_PERSON, f"waits: {answers.LATER_STANDS}",
    ]
    assert auto_apply.said(None, on=True, kind="like", unacted="made up") is None
